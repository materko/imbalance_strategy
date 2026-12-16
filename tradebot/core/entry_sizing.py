"""Veľkosť pozície a strop straty — spoločné pre všetky stratégie.

Stratégia počíta počet kontraktov sama z rizika v $ (`riskDollar`, pri Pine mene `maxLossDollar`):
``qty = riziko / (vzdialenosť SL × hodnota bodu)``, zaokrúhlené nadol na `qty_step`. Strata na stope je
tak rovnaká pri SL 30 aj 50 tickov. Dve veci sa tým ale nedajú vyjadriť a tie robí tento obal:

* ``fixedQty`` — pevný počet kontraktov ``qty`` namiesto rizika (stratégie, ktoré prepínač majú vlastný,
  dávajú to isté; obal je pre ne no-op),
* ``skipOverRisk`` — strop straty: počet sa zaokrúhli nadol na celý krok (ako ho pošle broker) a keď by
  strata na stope aj tak bola väčšia než riziko, obchod sa vynechá. Stáva sa to pri širokom stope, keď
  aj najmenšia pozícia (`min_qty`, na futures 1 kontrakt) stojí viac než riziko, alebo pri pevnom
  počte. Pri veľkosti z rizika (`fixedQty` vypnutý) platí strop vždy — riziko na obchod je strop, nie
  odhad (audit N-LIVE-20: podlaha 1 kontrakt ho prebíjala aj naživo); pri pevnom počte len so
  `skipOverRisk`, inak sa obchoduje `qty` a strata riziko prekročiť smie.

Obal počíta vynechané vstupy: `skipped_risk_orders` = vstupné ordery, `skipped_risk` = signály (bar s vynechaným
vstupom, pred ktorým bar bez neho — sigma pošle nové `order_id` každý bar mimo pásma). Emulátor ich dá do súhrnu
behu; C# zrkadlo `SkippedRisk`, `SkippedRiskOrders`.

Polia sú v `SizingFields`, predkovi `StrategyConfig`, takže ich má každá stratégia; kto ich deklaruje
sám (Pine vstup `fixedQty`), má vlastný default. Obal je generický, nasadzujú ho adaptéry ako vonkajší
(nad typ orderu — riziko sa počíta z konečnej ceny vstupu); C# zrkadlo je `EntrySizingEngine`
v `EntryLayers.cs`.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from .engine import EngineOutput
from .entry_draw import trade_drawings, with_ids
from .orders import MarketContext, OrderAction
from .types import Bar

__all__ = ["SizingFields", "SIZING_FIELD_NAMES", "SIZING_CONSTRAINTS", "sizing_params", "risk_limit", "caps_risk",
           "EntrySizingEngine", "wrap_entry_sizing", "TEST_RISK_DOLLAR", "with_test_risk", "test_risk_config"]

#: Mená poľa s rizikom na obchod v $ — prvé, ktoré config má.
RISK_FIELDS = ("riskDollar", "maxLossDollar")
#: Prepínače pevného počtu kontraktov — spoločný `fixedQty` a Pine mena (`legacyPineSizing`, `StrategySpec.fixed_size_field`).
FIXED_SIZE_FIELDS = ("fixedQty", "legacyPineSizing")


#: Riziko na obchod pri **každom teste** s fill v2 (backtest, hyperopt, automat smernice) — rozhodnutie používateľa
#: 7. 12. 2026 („natvrdo nastav SL pri testovaní na 1000“, „všade“). Pevný počet kontraktov sa pri teste vypne, veľkosť
#: je vždy z rizika. Naživo (NinjaTrader, MT5, nasadenia) a golden testy s fill v1 to neplatí — tam rozhoduje profil.
TEST_RISK_DOLLAR = 1000.0


def with_test_risk(data: dict[str, Any], field_names: Any) -> dict[str, Any]:
    """Dict configu s rizikom testu: polia z `RISK_FIELDS` = `TEST_RISK_DOLLAR`, `FIXED_SIZE_FIELDS` = False.

    Mení len polia, ktoré stratégia má (`field_names`); ostatné nechá. Vracia nový dict."""
    names = set(field_names)
    out = dict(data)
    for name in RISK_FIELDS:
        if name in names:
            out[name] = TEST_RISK_DOLLAR
    for name in FIXED_SIZE_FIELDS:
        if name in names:
            out[name] = False
    return out


def test_risk_config(cfg: Any) -> Any:
    """Config s rizikom testu (`with_test_risk`); ten istý objekt, keď už sedí."""
    from dataclasses import fields as _fields

    names = [f.name for f in _fields(cfg)]
    cur = {n: getattr(cfg, n) for n in names}
    new = with_test_risk(cur, names)
    if new == cur:
        return cfg
    return replace(cfg, **{k: v for k, v in new.items() if cur[k] != v})


@dataclass
class SizingFields:
    """Mixin polí configu — predok `StrategyConfig`, takže ho má každá stratégia."""

    fixedQty: bool = False
    qty: float = 1.0
    skipOverRisk: bool = False


SIZING_FIELD_NAMES: frozenset[str] = frozenset({"fixedQty", "qty", "skipOverRisk"})
SIZING_CONSTRAINTS: dict[str, tuple[float, float]] = {"qty": (0.001, 1000)}
#: Prepínač → podnastavenia pre formulár (`StrategySpec.features`).
SIZING_FEATURE: dict[str, Any] = {"switches": ["fixedQty"], "params": ["qty"]}


def sizing_params(group: str) -> dict[str, dict[str, Any]]:
    """Popisy polí pre formulár webapp; `StrategySpec` ich doplní k tým, ktoré stratégia nepopísala."""
    return {
        "fixedQty": dict(group=group, title="Pevný počet kontraktov",
                         tooltip="Zapnuté = vždy `Počet kontraktov`. Vypnuté = počet z rizika na obchod: "
                                 "strata na stope je rovnaká pri krátkom aj dlhom SL."),
        "qty": dict(group=group, title="Počet kontraktov", step=1.0,
                    tooltip="Pri pevnom počte kontraktov (loty, mince)."),
        "skipOverRisk": dict(group=group, title="Vynechať obchod nad riziko",
                             tooltip="Strop straty: keď by strata na stope bola väčšia než riziko na obchod "
                                     "(široký SL, pri ktorom aj 1 kontrakt stojí viac, alebo pevný počet), "
                                     "obchod sa nespraví. Pri počte z rizika platí vždy; tu sa zapína pre "
                                     "pevný počet kontraktov."),
    }


def caps_risk(cfg: Any) -> bool:
    """Strop straty platí: veľkosť z rizika vždy, pevný počet (`fixedQty`, `legacyPineSizing`) len so `skipOverRisk`."""
    if getattr(cfg, "skipOverRisk", False):
        return True
    return not any(getattr(cfg, name, False) for name in FIXED_SIZE_FIELDS)


def risk_limit(cfg: Any) -> float:
    """Riziko na obchod v $ z configu; 0 = stratégia ho nemá alebo je vypnuté."""
    for name in RISK_FIELDS:
        v = getattr(cfg, name, None)
        if v is not None:
            return float(v)
    return 0.0


class EntrySizingEngine:
    """Obal enginu: pevný počet kontraktov a strop straty (viď hlavičku modulu)."""

    def __init__(self, engine: Any, cfg: Any) -> None:
        self.engine = engine
        self.cfg = cfg
        self._dropped: set[str] = set()
        #: vstupy vynechané stropom straty (strata na stope > riziko) — emulátor ich dá do súhrnu: ordery a signály
        #: (prvý bar súvislého radu barov s vynechaným vstupom, ako `rejected` a `rejected_windows`)
        self.skipped_risk_orders = 0
        self.skipped_risk = 0
        self._skipped_prev_bar = False

    def __getattr__(self, name: str) -> Any:   # inst, required_history, warmup, final_drawings…
        if name == "engine" or name.startswith("__"):
            raise AttributeError(name)   # pri unpickle ešte `engine` nie je — bez tohto nekonečná rekurzia
        return getattr(self.engine, name)

    def _size(self, plan: Any) -> Any | None:
        """Plán s konečnou veľkosťou, alebo `None`, keď by strata na stope prekročila riziko."""
        cfg = self.cfg
        qty = float(cfg.qty) if cfg.fixedQty else plan.qty
        if not caps_risk(cfg):
            return plan if qty == plan.qty else replace(plan, qty=qty)
        inst = getattr(self.engine, "inst", None)
        risk = risk_limit(cfg)
        if inst is None or risk <= 0 or qty != qty:
            return plan if qty == plan.qty else replace(plan, qty=qty)
        qty = inst.round_qty(qty)   # broker berie len celé kroky (NinjaTrader by 2,7 zaokrúhlil na 3)
        if qty * plan.sl_distance * inst.point_value > risk * (1.0 + 1e-9):
            return None
        return plan if qty == plan.qty else replace(plan, qty=qty)

    def on_bar(self, bar: Bar, htf: Any = None, ctx: MarketContext | None = None) -> EngineOutput:
        out = self.engine.on_bar(bar, htf, with_ids(ctx, frozenset(), self._dropped))
        self._dropped = set()
        orders = []
        skipped = False
        for o in out.orders:
            if o.action is OrderAction.ENTRY and o.plan is not None:
                plan = self._size(o.plan)
                if plan is None:
                    # obchod nebude — kresba jeho boxov preč, vnútorné obaly sa to dozvedia na ďalšom bare
                    objs = trade_drawings(out.drawings, bar.time)
                    out.drawings = [d for d in out.drawings if not any(d is x for x in objs)]
                    self._dropped.add(o.order_id)
                    self.skipped_risk_orders += 1
                    if not skipped and not self._skipped_prev_bar:
                        self.skipped_risk += 1
                    skipped = True
                    continue
                if plan is not o.plan:
                    o = replace(o, plan=plan)
            orders.append(o)
        out.orders = orders
        self._skipped_prev_bar = skipped
        return out


def wrap_entry_sizing(engine: Any, cfg: Any) -> Any:
    """Engine obalený veľkosťou pozície, keď to config chce; inak ten istý engine."""
    if getattr(engine, "native_entry_layers", False):   # C# engine má obaly vstupov v sebe
        return engine
    if not (getattr(cfg, "fixedQty", False) or (caps_risk(cfg) and risk_limit(cfg) > 0)):
        return engine
    return EntrySizingEngine(engine, cfg)
