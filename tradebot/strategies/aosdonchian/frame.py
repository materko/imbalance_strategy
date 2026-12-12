"""Spoločný rámec AOS 007–011 (Donchian, Opening Range, Volatility Squeeze, Volume a ROC Momentum Pro 1.0).

Pine predlohy `00x_…_Pro_SK_v1_0.pine` (katalóg AOS 12. 12. 2026, len lokálne) majú rovnakú časť „Spoločné filtre“
a riadenie pozície; líši sa len signál (`longSignal` / `shortSignal`), ktorý dodá podtrieda (`_signals`).

Na každom uzavretom bare (Pine `barstate.isconfirmed`, `process_orders_on_close` → u nás vstup na otvorení ďalšieho):

  * **v pozícii** (od baru po vstupe) — `peakR` = najlepšie zavretie v R; keď trailing nie je vypnutý, `peakR` ≥
    `activate` a (pri `dirOnly`) sviečka ide v smere obchodu, kandidát stopu je low (high) posledných `trailN` sviečok
    ∓ `buffer` tickov, alebo close ∓ `trailATR` × ATR; stop sa len uťahuje a ostane aspoň tick od close; `be` pri
    `peakR` ≥ `beR` posunie stop na vstup; nový stop platí od ďalšej sviečky (`aoscandle.trailing.CandleTrailing`),
  * **bez pozície** — nie na bare, na ktorom sa obchod zavrel, v okne `sessStartHHMM`–`sessEndHHMM` (Bratislava, čas
    otvorenia baru), filter tela (`bodyOn`, `bodyMin` % rozsahu) a rozsahu (`atrOn`, rozsah ≥ `atrMult` × ATR
    predošlého baru); long aj short naraz = nič; stop za low (high) signálnej sviečky ∓ `buffer` tickov, alebo
    `slATR` × ATR; cieľ `rr` R len pri `useTP`.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from tradebot.core.drawing import DrawCommand, DrawLine
from tradebot.core.engine import EngineOutput
from tradebot.core.history import BarHistory
from tradebot.core.orders import MarketContext
from tradebot.core.types import Bar, InstrumentSpec
from tradebot.core.warmup import Warmup

from ..aoscandle.trailing import CandleTrailing, StopSeries
from ..aosema.drawing import AOS_ENTRY, AOS_LINE
from ..base import ChartLayer
from ..rqport import TradeDraw, market_entry

__all__ = ["FrameFields", "FrameEngine", "TrailKind", "InitSl", "FRAME_CONSTRAINTS", "frame_params", "GROUPS",
           "FRAME_FEATURES", "FRAME_REMOVED", "FRAME_NOTES", "LAYERS", "KIND_TITLES"]

BRATISLAVA = ZoneInfo("Europe/Bratislava")
_LINE_EVERY = 2
_COLORS = ("#14b8a6", "#ef4444", "#f59e0b")


class TrailKind(str, Enum):
    OFF = "Vypnutý"
    CANDLES = "Sviečky"
    ATR = "ATR"


class InitSl(str, Enum):
    CANDLE = "Sviečka"
    ATR = "ATR"


FRAME_CONSTRAINTS: dict[str, tuple[float, float]] = {
    "bodyMin": (0, 100), "atrLen": (1, 500), "atrMult": (0.1, 20.0), "sessStartHHMM": (0, 2359),
    "sessEndHHMM": (0, 2400), "buffer": (0, 1000), "slATR": (0.1, 20.0), "trailATR": (0.1, 20.0),
    "trailN": (1, 100), "activate": (0, 100.0), "rr": (0.1, 20.0), "beR": (0.1, 100.0),
    "riskDollar": (0, 100000), "leverage": (1, 125),
}


@dataclass
class FrameFields:
    """Polia „Spoločné filtre“, „Exekúcia“ a „Riziko“ — názvy a defaulty z Pine (`bodyOn` mení podtrieda)."""

    bodyOn: bool = False
    bodyMin: float = 60.0
    atrOn: bool = False
    atrLen: int = 14
    atrMult: float = 1.2
    allowL: bool = True
    allowS: bool = True
    useSession: bool = True           # Pine `sess` platí vždy; prepínač je len v porte (predvolene ako Pine)
    sessStartHHMM: int = 800          # Pine `sess` "0800-2345", Europe/Bratislava
    sessEndHHMM: int = 2345
    mode: TrailKind = TrailKind.CANDLES
    slMode: InitSl = InitSl.CANDLE
    buffer: int = 1
    slATR: float = 1.5
    trailATR: float = 2.0
    trailN: int = 1
    dirOnly: bool = False
    activate: float = 0.0
    useTP: bool = False
    rr: float = 2.0
    be: bool = False
    beR: float = 1.0
    fixedQty: bool = True             # Pine `qty` = 1 kontrakt; test smernice (§17) ho vypne a ráta z `riskDollar`
    riskDollar: float = 500.0
    leverage: float = 1.0

    def _frame_problems(self) -> Iterable[str]:
        if not (self.allowL or self.allowS):
            yield "zapni aspoň jeden smer (long alebo short)"
        if self.useSession and self.sessEndHHMM == self.sessStartHHMM:
            yield "obchodné okno má nulovú dĺžku"
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"


def _val(x: Any) -> str:
    """Hodnota voľby (enum alebo reťazec) — AOS 012–016 majú voľby navyše vo vlastných enumoch."""
    return str(getattr(x, "value", x))


class FrameEngine:
    """Spoločné filtre, vstup, stop, trailing a BE; podtrieda dodá `_signals` a čiary (`_lines`)."""

    PREFIX = "aosf"
    #: AOS 012–016: kandidát trailingu len na správnej strane close (Pine `d*(close-candidate)>0`)
    STRICT_SIDE = False

    def __init__(self, cfg, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = max(1, int(chart_tf_minutes))
        self.step_ms = self.chart_tf_minutes * 60_000
        self.history = BarHistory(maxlen=int(cfg.trailN) + 2, atr_len=int(cfg.atrLen))
        self.draw = TradeDraw(self.step_ms)
        self.prev_atr: float | None = None
        self.prev_pos = 0.0
        self.entry_idx: int | None = None
        self.ep = self.sl = self.risk = 0.0
        self.peak = 0.0
        self.series: StopSeries | None = None
        self._points: list[tuple[int, float] | None] = [None, None, None]
        self.warmup = Warmup(self.chart_tf_minutes).add(f"ATR {cfg.atrLen}", self.history.atr_warmup_bars)
        self._add_warmup()
        self.required_history = self.warmup.chart_bars

    # --- podtrieda ------------------------------------------------------------------------------------------------ #
    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        """(long, short, popis) na tomto zavretom bare; indikátory sa musia posunúť na každom bare."""
        raise NotImplementedError

    def _lines(self) -> tuple[float | None, ...]:
        """Hodnoty čiar na graf po tomto bare (najviac tri)."""
        return ()

    # --------------------------------------------------------------------------------------------------------------- #
    def _in_session(self, bar: Bar) -> bool:
        cfg = self.cfg
        if not cfg.useSession:
            return True
        t = datetime.fromtimestamp(bar.time / 1000, tz=BRATISLAVA)
        hm = t.hour * 100 + t.minute
        a, b = int(cfg.sessStartHHMM), int(cfg.sessEndHHMM)
        return a <= hm < b if a < b else (hm >= a or hm < b)

    def _draw_lines(self, out: EngineOutput, bar: Bar, idx: int) -> None:
        if idx % _LINE_EVERY:
            return
        end = bar.time + self.step_ms
        for k, v in enumerate(self._lines()[:3]):
            if v is None:
                self._points[k] = None
                continue
            p, self._points[k] = self._points[k], (end, v)
            if p is not None:
                out.drawings.append(DrawLine(AOS_LINE, p[0], p[1], end, v, _COLORS[k], obj_id=f"{self.PREFIX}.l{k}.{end}"))

    def _trail_candidate(self, bar: Bar, d: int, atr: float | None) -> float | None:
        """Kandidát trailingu (Pine `candidate`): close ∓ ATR, alebo low / high posledných `trailN` sviečok ∓ odstup."""
        cfg = self.cfg
        if _val(cfg.mode) == TrailKind.ATR.value:
            return bar.close - d * atr * float(cfg.trailATR) if atr else None
        pad = int(cfg.buffer) * self.inst.tick_size
        n = min(int(cfg.trailN), len(self.history))
        if d == 1:
            return min(self.history[i].low for i in range(n)) - pad
        return max(self.history[i].high for i in range(n)) + pad

    def _raw_stop(self, bar: Bar, d: int, atr: float | None) -> float | None:
        """Prvotný stop pred zaokrúhlením (Pine `proposed`); None = obchod sa nespraví."""
        if _val(self.cfg.slMode) == InitSl.ATR.value:
            return bar.close - d * atr * float(self.cfg.slATR) if atr else None
        pad = int(self.cfg.buffer) * self.inst.tick_size
        return bar.low - pad if d == 1 else bar.high + pad

    def _after_manage(self, out: EngineOutput, ctx: MarketContext, bar: Bar, idx: int, d: int) -> None:
        """Po posune stopu (AOS 012–016: výstup pri strate trendu)."""

    def _manage(self, bar: Bar, pos: float, atr: float | None) -> None:
        cfg = self.cfg
        tick = self.inst.tick_size
        d = 1 if pos > 0 else -1
        self.peak = max(self.peak, d * (bar.close - self.ep) / self.risk)
        sl = self.sl
        if (_val(cfg.mode) != TrailKind.OFF.value and self.peak >= float(cfg.activate)
                and (not cfg.dirOnly or d * (bar.close - bar.open) > 0)):
            cand = self._trail_candidate(bar, d, atr)
            if cand is not None and (not self.STRICT_SIDE or d * (bar.close - cand) > 0):
                sl = max(sl, min(cand, bar.close - tick)) if d == 1 else min(sl, max(cand, bar.close + tick))
        if cfg.be and self.peak >= float(cfg.beR):
            sl = max(sl, self.ep) if d == 1 else min(sl, self.ep)
        self.sl = self.inst.round_price(sl)
        self.series.add(bar.time + self.step_ms, self.sl)

    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ctx = ctx or MarketContext(in_trade_window=True)
        out = EngineOutput()
        cfg = self.cfg
        self.history.append(bar)
        idx = self.history.bar_index
        atr = self.history.atr or None
        prev_atr, self.prev_atr = self.prev_atr, atr
        pos = ctx.position_size
        closed = self.prev_pos != 0.0 and pos == 0.0
        self.prev_pos = pos
        self.draw.tick(out, bar, pos)
        self.ref = htf                    # intermarket AOS 037–041: zavretie referenčného trhu (`ref.RefFeeder`)
        long_sig, short_sig, why = self._signals(bar, idx)
        self._draw_lines(out, bar, idx)

        if pos != 0.0:
            if self.series is not None and self.entry_idx is not None and idx > self.entry_idx and self.risk > 0:
                self._manage(bar, pos, atr)
                self._after_manage(out, ctx, bar, idx, 1 if pos > 0 else -1)
            return out
        self.series = None
        if closed or not self._in_session(bar):
            return out
        span = bar.high - bar.low
        if span <= 0:
            return out
        if cfg.bodyOn and abs(bar.close - bar.open) / span * 100 < float(cfg.bodyMin):
            return out
        if cfg.atrOn and (prev_atr is None or span < prev_atr * float(cfg.atrMult)):
            return out
        go_long = bool(cfg.allowL and long_sig)
        go_short = bool(cfg.allowS and short_sig)
        if go_long == go_short:
            return out
        d = 1 if go_long else -1
        tick = self.inst.tick_size
        stop = self._raw_stop(bar, d, atr)
        if stop is None:
            return out
        stop = self.inst.round_price(stop)
        r = d * (bar.close - stop)
        if r < tick:
            return out
        take = self.inst.round_price(bar.close + d * r * float(cfg.rr)) if cfg.useTP else None
        series = StopSeries()
        plan = market_entry(out, cfg, self.inst, bar, idx, self.PREFIX, go_long, stop, take,
                            f"{why}, stop {_val(cfg.slMode)}, trailing {_val(cfg.mode)}"
                            + (f", cieľ {cfg.rr:g} R" if cfg.useTP else ""),
                            trailing=CandleTrailing.following(series))
        if plan:
            self.entry_idx, self.ep, self.sl, self.risk, self.peak = idx, plan.entry, plan.stop_loss, r, 0.0
            self.series = series
            self.draw.start(out, bar, self.PREFIX, plan.entry, plan.stop_loss, plan.take_profit, AOS_ENTRY,
                            "▲" if go_long else "▼", go_long, show_tp=cfg.useTP)
        return out

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []


class Rolling:
    """Posledných `n` hodnôt (Pine `ta.highest/lowest/sma/stdev` nad oknom)."""

    __slots__ = ("q",)

    def __init__(self, n: int) -> None:
        self.q: deque = deque(maxlen=max(1, int(n)))

    def push(self, v: float) -> None:
        self.q.append(v)

    @property
    def full(self) -> bool:
        return len(self.q) == self.q.maxlen


# --- webapp -------------------------------------------------------------------------------------------------------- #
_G1 = "02 – Filtre"
_G2 = "03 – Exekúcia"
_G3 = "04 – Riziko"
_GP = "🧩 Rozšírenia portu"
GROUPS: tuple[str, ...] = ("01 – Signál", _G1, _G2, _G3, _GP)


def frame_params() -> dict[str, dict[str, Any]]:
    return {
        "bodyOn": dict(group=_G1, title="Filter tela", inline="b"),
        "bodyMin": dict(group=_G1, title="Min. telo (%)", inline="b", step=5),
        "atrOn": dict(group=_G1, title="Filter rozsahu ATR", inline="a"),
        "atrLen": dict(group=_G1, title="ATR dĺžka", inline="a"),
        "atrMult": dict(group=_G1, title="Min. rozsah / ATR", step=0.1, tooltip="ATR predošlej sviečky."),
        "allowL": dict(group=_G2, title="LONG", inline="dir"),
        "allowS": dict(group=_G2, title="SHORT", inline="dir"),
        "useSession": dict(group=_G2, title="Filter obchodných hodín"),
        "sessStartHHMM": dict(group=_G2, title="Od (HHMM, SR)", inline="ss", tooltip="800 = 8:00 Bratislava."),
        "sessEndHHMM": dict(group=_G2, title="Do (HHMM, SR)", inline="ss", tooltip="2345 = 23:45 Bratislava."),
        "fixedQty": dict(group=_G2, title="Pevný počet kontraktov", inline="q",
                         tooltip="Pine obchoduje vždy `qty` kontraktov; vypnuté = počet z rizika na obchod."),
        "qty": dict(group=_G2, title="Kontrakty", inline="q"),
        "mode": dict(group=_G3, title="Trailing", tooltip="Za low / high posledných sviečok, alebo close ∓ ATR."),
        "slMode": dict(group=_G3, title="Prvotný SL"),
        "buffer": dict(group=_G3, title="Odstup SL (tick)"),
        "slATR": dict(group=_G3, title="Prvotný SL ATR", step=0.1),
        "trailATR": dict(group=_G3, title="Trailing ATR", step=0.1),
        "trailN": dict(group=_G3, title="Trailing počet sviečok"),
        "dirOnly": dict(group=_G3, title="Trailing iba sviečky v smere"),
        "activate": dict(group=_G3, title="Aktivácia trailing (R)", step=0.1),
        "useTP": dict(group=_G3, title="Fixný TP", inline="tp"),
        "rr": dict(group=_G3, title="RR", inline="tp", step=0.1),
        "be": dict(group=_G3, title="Break-even", inline="be"),
        "beR": dict(group=_G3, title="Aktivácia BE (R)", inline="be", step=0.1),
        "riskDollar": dict(group=_GP, title="Riziko na obchod ($)", tooltip="Pri vypnutom pevnom počte kontraktov."),
        "leverage": dict(group=_GP, title="Páka", tooltip="Páka pre Freqtrade futures."),
    }


FRAME_REMOVED: frozenset[str] = frozenset({"sess", "entryAlerts", "exitAlerts", "showBoxes", "showPanel"})
FRAME_NOTES: dict[str, str] = {
    "mode": "Výnimka z predvolieb testov „bez trailingu“ (12. 12. 2026): trailing za sviečky je predvolený v Pine.",
    "sessStartHHMM": "Pine `sess` \"0800-2345\" v čase Europe/Bratislava; rozhoduje čas otvorenia baru.",
}
FRAME_FEATURES: list[dict[str, Any]] = [
    {"switches": ["bodyOn"], "params": ["bodyMin"]},
    {"switches": ["atrOn"], "params": ["atrMult"]},
    {"switches": ["useSession"], "params": ["sessStartHHMM", "sessEndHHMM"]},
    {"switches": ["fixedQty"], "params": ["qty"]},
    {"switches": ["useTP"], "params": ["rr"]},
    {"switches": ["be"], "params": ["beR"]},
]
LAYERS: tuple[ChartLayer, ...] = (
    ChartLayer("aos_line", "Hranice", ("aos_line",), "#14b8a6"),
    ChartLayer("aos_entry", "Vstup", ("aos_entry",), "#22c55e"),
    ChartLayer("tpsl", "TP / SL", ("tp_box", "sl_box", "entry", "exit"), "#10b981"),
)
KIND_TITLES: dict[str, str] = {"aos_line": "Hranica", "aos_entry": "Vstup", "tp_box": "Cieľ", "sl_box": "Stop",
                               "entry": "Vstup", "exit": "Výstup"}
