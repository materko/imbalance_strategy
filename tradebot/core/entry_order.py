"""Typ vstupného orderu — market alebo limit — pre stratégie, ktoré vstupujú market orderom.

Stratégia (engine) rozhodne, **kedy** vstúpiť, a pošle market vstup na zavretí signálnej sviečky.
Keď má config `entryOrderType = limit`, obal `EntryOrderEngine` ten vstup zmení na limitku:

* cena: `limitOffsetPct` % rozsahu signálnej sviečky späť od zavretia (long nižšie, short vyššie;
  0 = na cene zavretia, 50 = stred sviečky, 100 = na jej low / high),
* platí `limitValidBars` barov grafu, potom sa zruší,
* stop ostáva tam, kde ho dala stratégia; cieľ sa pri `limitKeepRR` prepočíta tak, aby RR
  ostal rovnaký (inak ostane tam, kde bol), a veľkosť pozície sa prepočíta na rovnaké riziko,
* kým limitka čaká, ďalšie vstupy stratégie sa zahodia,
* na prvom bare nového kontraktu (`MarketContext.roll_jump != 1`, SMERNICA V2 U5.2) sa čakajúca limitka bez pozície
  zruší ako po `limitValidBars`: broker ju pri rolle zrušil (emulátor `roll_cancelled`),
* keď by limitka bola za stopom alebo tak blízko neho, že stop klesne pod 1/4 pôvodného, vstup sa
  vynechá (inak by z tesného stopu vznikla obrovská pozícia).

Obal je generický (nepozná stratégiu menom) a nasadzujú ho adaptéry (Freqtrade aj MultiCharts
runner) — logika stratégií ani ich parita s Pine / C# sa nemení. Pri `market` sa engine nebalí.
IBS a jej odnože ho nemajú (majú vlastné vstupné modely).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from typing import Any

from .engine import EngineOutput
from .orders import MarketContext, OrderAction, OrderIntent, entry_fills
from .types import Bar, Direction, OrderType
from .entry_draw import deleted, moved, relevel, trade_drawings, with_ids

__all__ = ["EntryOrderType", "EntryOrderFields", "ENTRY_ORDER_ENUMS", "ENTRY_ORDER_CONSTRAINTS",
           "ENTRY_ORDER_FIELD_NAMES", "entry_order_params", "EntryOrderEngine", "wrap_entry_order"]


class EntryOrderType(str, Enum):
    MARKET = "market"  # na zavretí signálnej sviečky (správanie stratégie)
    LIMIT = "limit"    # limitka späť do signálnej sviečky, platí N barov


@dataclass
class EntryOrderFields:
    """Mixin polí configu. Pridáva sa ako druhý predok configu stratégie."""

    entryOrderType: EntryOrderType = EntryOrderType.MARKET
    limitOffsetPct: int = 50
    limitValidBars: int = 3
    limitKeepRR: bool = True


ENTRY_ORDER_FIELD_NAMES: frozenset[str] = frozenset({"entryOrderType", "limitOffsetPct", "limitValidBars", "limitKeepRR"})
ENTRY_ORDER_ENUMS: dict[str, type] = {"entryOrderType": EntryOrderType}
ENTRY_ORDER_CONSTRAINTS: dict[str, tuple[float, float]] = {"limitOffsetPct": (0, 100), "limitValidBars": (1, 100)}


def entry_order_params(group: str) -> dict[str, dict[str, Any]]:
    """Popisy polí pre formulár webapp (do `params.py` stratégie)."""
    return {
        "entryOrderType": dict(group=group, title="Typ vstupu",
                               tooltip="market = na zavreti signalnej sviecky; limit = limitka spat do signalnej "
                                       "sviecky, plati N barov."),
        "limitOffsetPct": dict(group=group, title="Limitka: % sviecky spat",
                               tooltip="0 = na cene zavretia, 50 = stred signalnej sviecky, 100 = jej low (long) / high (short)."),
        "limitValidBars": dict(group=group, title="Limitka plati (bary)", tooltip="Potom sa nevyplnena limitka zrusi."),
        "limitKeepRR": dict(group=group, title="Limitka: zachovat RR",
                            tooltip="Ciel sa posunie s lepsou cenou vstupu, aby RR ostal rovnaky. Vypnute = ciel ostane."),
    }


class EntryOrderEngine:
    """Obal enginu: market vstupy stratégie mení na limitky (viď hlavičku modulu)."""

    def __init__(self, engine: Any, cfg: Any) -> None:
        self.engine = engine
        self.cfg = cfg
        self._pending: tuple[str, int, float, list, Direction] | None = None   #: (id, index, cena limitky, kresba obchodu, smer)
        self._dropped: set[str] = set()
        self._idx = -1

    def __getattr__(self, name: str) -> Any:   # inst, required_history, warmup, final_drawings…
        if name == "engine" or name.startswith("__"):
            raise AttributeError(name)   # pri unpickle ešte `engine` nie je — bez tohto nekonečná rekurzia
        return getattr(self.engine, name)

    def _round(self, price: float) -> float:
        inst = getattr(self.engine, "inst", None)
        return inst.round_price(price) if inst is not None else price

    def _limit(self, intent: OrderIntent, bar: Bar) -> OrderIntent | None:
        cfg = self.cfg
        plan = intent.plan
        long = plan.direction is Direction.LONG
        k = float(cfg.limitOffsetPct) / 100.0
        rng = bar.high - bar.low
        price = self._round(plan.entry - k * rng if long else plan.entry + k * rng)
        sl = price - plan.stop_loss if long else plan.stop_loss - price
        old_sl = plan.entry - plan.stop_loss if long else plan.stop_loss - plan.entry
        if sl <= 0 or old_sl <= 0 or sl < 0.25 * old_sl:
            return None   # limitka za stopom alebo tesne pri ňom (stop by bol pod 1/4 pôvodného) — vstup sa vynechá
        take = plan.take_profit
        if cfg.limitKeepRR:
            rr = (plan.take_profit - plan.entry if long else plan.entry - plan.take_profit) / old_sl
            take = self._round(price + rr * sl if long else price - rr * sl)
        qty = plan.qty * old_sl / sl if plan.qty and plan.qty == plan.qty else plan.qty
        new = replace(plan, entry=price, take_profit=take, qty=qty, sl_distance=sl)
        return replace(intent, plan=new, order_type=OrderType.LIMIT)

    def on_bar(self, bar: Bar, htf: Any = None, ctx: MarketContext | None = None) -> EngineOutput:
        self._idx += 1
        gone: list = []
        if self._pending is not None and ctx is not None and self._pending[0] in ctx.dropped_entry_ids:
            gone = deleted(self._pending[3])    # limitku zrušil obal nad nami (C# EOD) — obchod nebude, kresba preč
            self._pending = None
        pend = {self._pending[0]} if self._pending is not None else set()
        out = self.engine.on_bar(bar, htf, with_ids(ctx, pend, self._dropped))
        self._dropped = set()
        out.drawings += gone
        pos = ctx.position_size if ctx is not None else 0.0
        orders: list[OrderIntent] = []
        if self._pending is not None:
            oid, at, price, objs, smer = self._pending
            # to isté pravidlo ako adaptéry (`entry_fills`): bar, ktorý limitku preskočí gapom, ju vyplní
            # tiež — inak by obal limitku po vyplnení zrušil a zmazal kresbu (audit N-CORE-5)
            # prvý bar nového kontraktu (`roll_jump`): limitku zo starého kontraktu broker zrušil (emulátor, U5.2 bod 5)
            rolled = ctx is not None and ctx.roll_jump != 1.0
            if pos != 0.0 or (not rolled and entry_fills(OrderType.LIMIT, smer, price, bar.low, bar.high)):
                out.drawings += moved(objs, bar.time)    # vyplnila sa — kresba začína na bare vyplnenia
                self._pending = None
            elif rolled or self._idx - at >= int(self.cfg.limitValidBars):
                orders.append(OrderIntent(OrderAction.CANCEL, oid, at, reason="limitka nevyplnená"))
                out.drawings += deleted(objs)            # obchod nebol — boxy a štítok preč
                self._dropped.add(oid)
                self._pending = None
        for o in out.orders:
            if o.action is OrderAction.ENTRY and o.order_type is OrderType.MARKET and o.plan is not None:
                objs = trade_drawings(out.drawings, bar.time)
                lim = None if (self._pending is not None or pos != 0.0) else self._limit(o, bar)
                if lim is None:
                    # kým limitka čaká, ďalší vstup sa neposiela; alebo by bola za stopom
                    out.drawings = [d for d in out.drawings if not any(d is x for x in objs)]
                    self._dropped.add(o.order_id)
                    continue
                relevel(objs, lim.plan)
                self._pending = (lim.order_id, self._idx, lim.plan.entry, objs, lim.plan.direction)
                orders.append(lim)
                continue
            if o.action is OrderAction.CANCEL and self._pending is not None and o.order_id == self._pending[0]:
                self._pending = None
            orders.append(o)
        out.orders = orders
        return out


def wrap_entry_order(engine: Any, cfg: Any) -> Any:
    """Engine obalený limitkami, keď to config chce; inak ten istý engine."""
    if getattr(engine, "native_entry_layers", False):   # C# engine má obaly vstupov v sebe
        return engine
    t = getattr(cfg, "entryOrderType", None)
    if t is None or EntryOrderType(t) is EntryOrderType.MARKET:
        return engine
    return EntryOrderEngine(engine, cfg)
