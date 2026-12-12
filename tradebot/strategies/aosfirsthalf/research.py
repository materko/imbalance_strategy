"""Spoločný rámec AOS 057–062 (Research Pack: intradenné momentum, nočný drift a reverzia, volatility ORB, TSMOM).

Pine predlohy `05x/06x_…_SK_v1_0.pine` (katalóg AOS 12. 12. 2026, len lokálne; zdroje štúdií v hlavičkách hypotéz):
čas je **čas zatvorenia sviečky** v New Yorku (`m` = minúty od polnoci, `day` = dátum), signál dodá podtrieda
(`_signal`) a obchod sa zavrie časom (`exit_time`). Riziko podľa predlohy:

  * bez stopu a cieľa predvolene (`useSL`, `useTP` = false) — port dá technický stop `NO_SL_R` × R, aby ho emulátor
    vedel ukázať; veľkosť pri teste je z R = `mult` × ATR (Pine „hypotetická vzdialenosť ATR“),
  * `useSL` → stop R pod vstupom, `useTP` → cieľ `rr` R, `trail` → stop za low (high) každej sviečky, `be` → pri 1 R
    na vstup; nový stop platí od ďalšej sviečky.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from tradebot.core.drawing import DrawCommand, DrawLine
from tradebot.core.engine import EngineOutput
from tradebot.core.history import BarHistory
from tradebot.core.orders import MarketContext, OrderAction, OrderIntent
from tradebot.core.risk import TradePlan
from tradebot.core.types import Bar, Direction, InstrumentSpec, OrderType
from tradebot.core.warmup import Warmup

from ..aoscandle.trailing import CandleTrailing, StopSeries
from ..aosema.drawing import AOS_ENTRY, AOS_LINE
from ..base import ChartLayer
from ..rqport import NO_TP_R, TradeDraw, close_all

__all__ = ["ResearchFields", "ResearchEngine", "RESEARCH_CONSTRAINTS", "research_params", "RESEARCH_FEATURES",
           "RESEARCH_NOTES", "RESEARCH_REMOVED", "LAYERS", "KIND_TITLES", "GROUPS", "NEW_YORK", "NO_SL_R", "NyRefs"]

NEW_YORK = ZoneInfo("America/New_York")
#: technický stop „bez stopu“ (Pine `useSL` = false) v R — v praxi sa netrafí, výstup je časom
NO_SL_R = 50.0

RESEARCH_CONSTRAINTS: dict[str, tuple[float, float]] = {
    "atrLen": (1, 500), "mult": (0.1, 50.0), "rr": (0.1, 20.0), "riskDollar": (0, 100000), "leverage": (1, 125),
}


@dataclass
class ResearchFields:
    """Polia „Exekúcia“ a „Riziko“ — názvy a defaulty z Pine."""

    allowL: bool = True
    allowS: bool = True
    useSL: bool = False
    useTP: bool = False
    atrLen: int = 14
    mult: float = 1.5
    rr: float = 2.0
    trail: bool = False
    be: bool = False
    fixedQty: bool = True             # Pine `qty` = 1 kontrakt; test smernice (§17) ho vypne a ráta z `riskDollar`
    riskDollar: float = 500.0
    leverage: float = 1.0

    def _research_problems(self) -> Iterable[str]:
        if not (self.allowL or self.allowS):
            yield "zapni aspoň jeden smer (long alebo short)"
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"


class ResearchEngine:
    """Vstup na zavretí sviečky v čase signálu, výstup časom; podtrieda dodá `_signal`."""

    PREFIX = "aosx"

    def __init__(self, cfg, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = max(1, int(chart_tf_minutes))
        self.step_ms = self.chart_tf_minutes * 60_000
        self.history = BarHistory(maxlen=4, atr_len=int(cfg.atrLen))
        self.draw = TradeDraw(self.step_ms)
        self.prev_pos = 0.0
        self.entry_idx: int | None = None
        self.ep = self.sl = self.risk = 0.0
        self.has_sl = False
        self.series: StopSeries | None = None
        self.levels: tuple[float | None, ...] = ()
        self._points: list[tuple[int, float] | None] = [None, None]
        self.warmup = Warmup(self.chart_tf_minutes).add(f"ATR {cfg.atrLen}", self.history.atr_warmup_bars)
        self._add_warmup()
        self.required_history = self.warmup.chart_bars

    def _add_warmup(self) -> None:
        pass

    def _signal(self, bar: Bar, m: int, day: date, pos: float) -> tuple[bool, bool, bool, str]:
        """(long, short, exit_time, popis) na zavretí sviečky; `m` a `day` = čas zatvorenia v New Yorku."""
        raise NotImplementedError

    def _entered(self, day: date) -> None:
        """Po vstupe (061: jeden obchod za deň)."""

    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ctx = ctx or MarketContext(in_trade_window=True)
        out = EngineOutput()
        cfg = self.cfg
        tick = self.inst.tick_size
        self.history.append(bar)
        idx = self.history.bar_index
        atr = self.history.atr or None
        pos = ctx.position_size
        closed = self.prev_pos != 0.0 and pos == 0.0
        self.prev_pos = pos
        self.draw.tick(out, bar, pos)
        t = datetime.fromtimestamp((bar.time + self.step_ms) / 1000, tz=NEW_YORK)
        m, day = t.hour * 60 + t.minute, t.date()
        long_sig, short_sig, exit_time, why = self._signal(bar, m, day, pos)
        self._draw_levels(out, bar, idx)

        if pos != 0.0:
            if self.entry_idx is None or idx <= self.entry_idx:
                return out
            d = 1 if pos > 0 else -1
            sl, moved = self.sl, False
            if cfg.trail:
                cand = bar.low - tick if d == 1 else bar.high + tick
                sl = cand if not self.has_sl else (max(sl, cand) if d == 1 else min(sl, cand))
                moved = True
            if cfg.be and self.risk and d * (bar.close - self.ep) >= self.risk:
                sl = self.ep if not (self.has_sl or moved) else (max(sl, self.ep) if d == 1 else min(sl, self.ep))
                moved = True
            if moved and self.series is not None:
                self.sl, self.has_sl = self.inst.round_price(sl), True
                self.series.add(bar.time + self.step_ms, self.sl)
            if exit_time:
                close_all(out, ctx, idx, "časový výstup")
            return out
        self.series = None
        if closed or exit_time:
            return out
        go_long, go_short = bool(cfg.allowL and long_sig), bool(cfg.allowS and short_sig)
        if go_long == go_short or not atr:            # R = násobok × ATR (Pine: hypotetická vzdialenosť) je aj veľkosť
            return out
        d = 1 if go_long else -1
        risk = max(tick, self.inst.round_price(atr * float(cfg.mult)))
        stop = bar.close - d * risk * (1.0 if cfg.useSL else NO_SL_R)
        take = bar.close + d * risk * float(cfg.rr) if cfg.useTP else None
        series = StopSeries()
        plan = self._enter(out, bar, idx, go_long, stop, take, risk, series,
                           f"{why}, " + ("stop ATR" if cfg.useSL else "bez stopu") + (f", cieľ {cfg.rr:g} R" if cfg.useTP else ""))
        if plan:
            self.entry_idx, self.ep, self.sl, self.risk = idx, plan.entry, plan.stop_loss, risk
            self.has_sl = bool(cfg.useSL)
            self.series = series
            self._entered(day)
            self.draw.start(out, bar, self.PREFIX, plan.entry, plan.stop_loss, plan.take_profit, AOS_ENTRY,
                            "▲" if go_long else "▼", go_long, show_tp=cfg.useTP)
        return out

    def _enter(self, out: EngineOutput, bar: Bar, idx: int, long: bool, stop: float, take: float | None, risk: float,
               series: StopSeries, reason: str) -> TradePlan | None:
        """Ako `rqport.market_entry`, ale veľkosť z R = `mult` × ATR aj pri technickom stope (Pine bez stopu)."""
        cfg = self.cfg
        entry = bar.close
        stop = self.inst.round_price(stop)
        if take is None:
            take = entry + risk * NO_TP_R if long else entry - risk * NO_TP_R
        take = self.inst.round_price(take)
        if (long and not stop < entry < take) or (not long and not take < entry < stop):
            return None
        qty = cfg.qty if cfg.fixedQty else self.inst.qty_for_risk(cfg.riskDollar, risk)
        if qty <= 0:
            return None
        plan = TradePlan(direction=Direction.LONG if long else Direction.SHORT, entry=entry, stop_loss=stop,
                         take_profit=take, qty=qty, sl_distance=risk, trailing=CandleTrailing.following(series))
        out.orders.append(OrderIntent(OrderAction.ENTRY, f"{self.PREFIX}:{idx}", idx, direction=plan.direction, plan=plan,
                                      order_type=OrderType.MARKET, reason=reason))
        return plan

    def _draw_levels(self, out: EngineOutput, bar: Bar, idx: int) -> None:
        end = bar.time + self.step_ms
        for k, v in enumerate(self.levels[:2]):
            if v is None:
                self._points[k] = None
                continue
            p, self._points[k] = self._points[k], (end, v)
            if p is not None:
                out.drawings.append(DrawLine(AOS_LINE, p[0], p[1], end, v, "#14b8a6" if k == 0 else "#ef4444",
                                             obj_id=f"{self.PREFIX}.l{k}.{end}"))

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []


# --- webapp -------------------------------------------------------------------------------------------------------- #
GROUPS: tuple[str, ...] = ("01 – Signál", "02 – Exekúcia", "03 – Riziko", "🧩 Rozšírenia portu")


def research_params() -> dict[str, dict[str, Any]]:
    g1, g2, gp = GROUPS[1], GROUPS[2], GROUPS[3]
    return {
        "allowL": dict(group=g1, title="LONG", inline="dir"),
        "allowS": dict(group=g1, title="SHORT", inline="dir"),
        "fixedQty": dict(group=g1, title="Pevný počet kontraktov", inline="q",
                         tooltip="Pine obchoduje vždy `qty` kontraktov; vypnuté = počet z rizika na obchod."),
        "qty": dict(group=g1, title="Kontrakty", inline="q"),
        "useSL": dict(group=g2, title="ATR stop loss", tooltip="Vypnuté = bez stopu ako Pine (technický stop 50 R)."),
        "useTP": dict(group=g2, title="Fixný TP podľa R", inline="tp"),
        "rr": dict(group=g2, title="RR", inline="tp", step=0.1),
        "atrLen": dict(group=g2, title="ATR perióda", inline="a"),
        "mult": dict(group=g2, title="ATR násobok", inline="a", step=0.1, tooltip="R = násobok × ATR (aj veľkosť pri teste)."),
        "trail": dict(group=g2, title="Sviečkový trailing"),
        "be": dict(group=g2, title="Break-even pri 1R"),
        "riskDollar": dict(group=gp, title="Riziko na obchod ($)", tooltip="Pri vypnutom pevnom počte kontraktov; R = násobok × ATR."),
        "leverage": dict(group=gp, title="Páka", tooltip="Páka pre Freqtrade futures."),
    }


RESEARCH_REMOVED: frozenset[str] = frozenset({"alerts", "exitAlerts", "boxes"})
RESEARCH_NOTES: dict[str, str] = {
    "useSL": "Pine predvolene bez stopu; port dá technický stop 50 R a veľkosť pri teste z R = násobok × ATR.",
}
RESEARCH_FEATURES: list[dict[str, Any]] = [
    {"switches": ["fixedQty"], "params": ["qty"]},
    {"switches": ["useTP"], "params": ["rr"]},
]
LAYERS: tuple[ChartLayer, ...] = (
    ChartLayer("aos_line", "Prahy", ("aos_line",), "#14b8a6"),
    ChartLayer("aos_entry", "Vstup", ("aos_entry",), "#22c55e"),
    ChartLayer("tpsl", "TP / SL", ("tp_box", "sl_box", "entry", "exit"), "#10b981"),
)
KIND_TITLES: dict[str, str] = {"aos_line": "Prah", "aos_entry": "Vstup", "tp_box": "Cieľ", "sl_box": "Stop",
                               "entry": "Vstup", "exit": "Výstup"}


class NyRefs:
    """Referenčné zavretia AOS 057, 058, 060 v poradí Pine: `prev` = close sviečky končiacej 16:00 NY (posledný),
    na sviečke končiacej 9:30 `ref` = `prev` (dnešná referencia nočného výnosu), na 10:00 ranný výnos `morning`."""

    def __init__(self) -> None:
        self.prev: float | None = None
        self.ref: float | None = None
        self.ref_day: date | None = None
        self.morning: float | None = None
        self.morning_day: date | None = None

    def before(self, close: float, m: int, day: date) -> None:
        if m == 570:
            self.ref, self.ref_day = self.prev, day
        if m == 600:
            self.morning = close / self.prev - 1 if self.prev else None
            self.morning_day = day

    def after(self, close: float, m: int) -> None:
        if m == 960:
            self.prev = close

