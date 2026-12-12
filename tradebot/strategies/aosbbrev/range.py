"""Spoločný rámec AOS 017–021 (Bollinger, RSI, VWAP Deviation, Range Liquidity Sweep a Z-Score Mean Reversion Pro 1.0).

Pine predlohy `01x/02x_…_Pro_SK_v1_0.pine` (katalóg AOS 12. 12. 2026, len lokálne) majú rovnakú časť „Filtre
a exekúcia“; model dodá podtrieda (`_model`): signály, priemer a okraje, stop modelu a výstup na signál.

Na každom uzavretom bare (vstup na close → u nás na otvorení ďalšieho baru):

  * **v pozícii** (od baru po vstupe) — trailing (predvolene vypnutý) za low / high `trailN` sviečok alebo close ∓
    `trailATR` × ATR, keď `peakR` ≥ `activate`; break-even; výstup na signál modelu (`tpMode` Signál indikátora)
    alebo po `timeBars` sviečkach (`timeOn`) zavretím trhom,
  * **bez pozície** — nie na bare zavretia obchodu, v obchodných hodinách a cez filtre (ADX pod `adxMax`,
    Choppiness nad `chopMin`, sklon EMA, percentil ATR); stop za sviečku, ATR, swing (extrém `swingN` sviečok) alebo
    odchýlka modelu; cieľ sa **fixuje pri vstupe** — priemer, opačný okraj, `rr` R, alebo žiadny (signál modelu).
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from enum import Enum
from typing import Any, Iterable, NamedTuple

from tradebot.core.drawing import DrawCommand, DrawLine
from tradebot.core.engine import EngineOutput
from tradebot.core.history import BarHistory
from tradebot.core.ma import EMA
from tradebot.core.orders import MarketContext
from tradebot.core.types import Bar, InstrumentSpec
from tradebot.core.warmup import Warmup

from ..aoscandle.trailing import CandleTrailing, StopSeries
from ..aosdonchian.frame import BRATISLAVA, Rolling
from ..aosema.drawing import AOS_ENTRY, AOS_LINE
from ..aossupertrend.trend import Atr, Dmi
from ..rqport import TradeDraw, close_all, market_entry

__all__ = ["RangeFields", "RangeEngine", "Model", "RTrail", "RSl", "RTp", "RANGE_CONSTRAINTS", "range_params",
           "RANGE_FEATURES", "RANGE_NOTES", "RANGE_REMOVED"]

_LINE_EVERY = 2
_COLORS = ("#14b8a6", "#ef4444", "#f59e0b")


class RTrail(str, Enum):
    OFF = "Vypnutý"
    CANDLES = "Sviečky"
    ATR = "ATR"


class RSl(str, Enum):
    CANDLE = "Sviečka"
    ATR = "ATR"
    SWING = "Swing"
    MODEL = "Odchýlka"


class RTp(str, Enum):
    MID = "Priemer"
    EDGE = "Opačný okraj"
    RR = "RR"
    SIGNAL = "Signál indikátora"


class Model(NamedTuple):
    """Výstup modelu na bare (Pine `longSignal`, `shortSignal`, `mid`, `upper`, `lower`, `modelSL`, `modelExit*`)."""

    long: bool = False
    short: bool = False
    mid: float | None = None
    upper: float | None = None
    lower: float | None = None
    sl: float | None = None
    exit_long: bool = False
    exit_short: bool = False
    why: str = ""


RANGE_CONSTRAINTS: dict[str, tuple[float, float]] = {
    "atrLen": (1, 500), "adxMax": (0, 100), "chopLen": (2, 500), "chopMin": (0, 100), "emaLen": (1, 1000),
    "slopeBars": (1, 500), "slopeMax": (0, 100.0), "volLen": (2, 1000), "volMax": (0, 100),
    "sessStartHHMM": (0, 2359), "sessEndHHMM": (0, 2400), "slATR": (0.1, 20.0), "swingN": (1, 500),
    "buffer": (0, 1000), "rr": (0.1, 20.0), "trailN": (1, 100), "trailATR": (0.1, 20.0), "activate": (0, 100.0),
    "beR": (0.1, 100.0), "timeBars": (1, 10000), "riskDollar": (0, 100000), "leverage": (1, 125),
}


@dataclass
class RangeFields:
    """Polia „Filtre a exekúcia“ a „Riziko“ — názvy a defaulty z Pine (`slMode`, `tpMode` mení stratégia)."""

    atrLen: int = 14
    adxOn: bool = False
    adxMax: float = 25.0
    chopOn: bool = False
    chopLen: int = 14
    chopMin: float = 61.8
    slopeOn: bool = False
    emaLen: int = 50
    slopeBars: int = 5
    slopeMax: float = 0.5
    volOn: bool = False
    volLen: int = 100
    volMax: float = 70.0
    allowL: bool = True
    allowS: bool = True
    useSession: bool = True           # Pine `sess` platí vždy; prepínač je len v porte (predvolene ako Pine)
    sessStartHHMM: int = 800          # Pine `sess` "0800-2345", Europe/Bratislava
    sessEndHHMM: int = 2345
    slATR: float = 1.5
    swingN: int = 5
    buffer: int = 1
    rr: float = 2.0
    trail: RTrail = RTrail.OFF
    trailN: int = 2
    trailATR: float = 2.0
    activate: float = 1.0
    be: bool = False
    beR: float = 1.0
    timeOn: bool = False
    timeBars: int = 20
    fixedQty: bool = True             # Pine `qty` = 1 kontrakt; test smernice (§17) ho vypne a ráta z `riskDollar`
    riskDollar: float = 500.0
    leverage: float = 1.0

    def _range_problems(self) -> Iterable[str]:
        if not (self.allowL or self.allowS):
            yield "zapni aspoň jeden smer (long alebo short)"
        if self.useSession and self.sessEndHHMM == self.sessStartHHMM:
            yield "obchodné okno má nulovú dĺžku"
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"


def _val(x: Any) -> str:
    return str(getattr(x, "value", x))


class RangeEngine:
    """Filtre, vstup, fixný cieľ, trailing, BE a výstupy AOS 017–021; podtrieda dodá `_model`."""

    PREFIX = "aosr"

    def __init__(self, cfg, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = max(1, int(chart_tf_minutes))
        self.step_ms = self.chart_tf_minutes * 60_000
        n = max(int(cfg.trailN), int(cfg.swingN), int(cfg.chopLen)) + 2
        self.history = BarHistory(maxlen=n, atr_len=int(cfg.atrLen))
        self.draw = TradeDraw(self.step_ms)
        self.dmi = Dmi(14, 14)
        self.tr = Atr(1)                                     # len true range pre Choppiness
        self.trs = Rolling(int(cfg.chopLen))
        self.ema = EMA(int(cfg.emaLen))
        self.emas: deque = deque(maxlen=int(cfg.slopeBars) + 1)
        self.atrs: deque = deque(maxlen=int(cfg.volLen))
        self.prev_pos = 0.0
        self.entry_idx: int | None = None
        self.ep = self.sl = self.risk = 0.0
        self.peak = 0.0
        self.series: StopSeries | None = None
        self.model = Model()
        self._points: list[tuple[int, float] | None] = [None, None, None]
        self.warmup = Warmup(self.chart_tf_minutes).add(f"ATR {cfg.atrLen}", self.history.atr_warmup_bars)
        self._add_warmup()
        self.required_history = self.warmup.chart_bars

    def _add_warmup(self) -> None:
        pass

    def _model(self, bar: Bar, idx: int, atr: float | None, prev_atr: float | None) -> Model:
        raise NotImplementedError

    # --------------------------------------------------------------------------------------------------------------- #
    def _in_session(self, bar: Bar) -> bool:
        from datetime import datetime

        cfg = self.cfg
        if not cfg.useSession:
            return True
        t = datetime.fromtimestamp(bar.time / 1000, tz=BRATISLAVA)
        hm = t.hour * 100 + t.minute
        a, b = int(cfg.sessStartHHMM), int(cfg.sessEndHHMM)
        return a <= hm < b if a < b else (hm >= a or hm < b)

    def _filters(self, bar: Bar, atr: float | None) -> bool:
        """Pine `filters`; indikátory sa počítajú na každom bare."""
        cfg = self.cfg
        _, _, adx = self.dmi.push(bar)
        self.trs.push(self.tr.push(bar) or 0.0)
        e = self.ema.push(bar.close)
        self.emas.append(e)
        prev_atrs = list(self.atrs)
        if atr is not None:
            self.atrs.append(atr)
        ok = True
        if cfg.adxOn:
            ok = ok and adx is not None and adx < float(cfg.adxMax)
        if cfg.chopOn:
            n = int(cfg.chopLen)
            hist = [self.history[i] for i in range(min(n, len(self.history)))]
            rng = max(b.high for b in hist) - min(b.low for b in hist)
            chop = (100 * math.log10(sum(self.trs.q) / rng) / math.log10(n)
                    if rng > 0 and self.trs.full and len(hist) == n else None)
            ok = ok and chop is not None and chop > float(cfg.chopMin)
        if cfg.slopeOn:
            old = self.emas[0] if len(self.emas) == self.emas.maxlen else None
            ok = ok and e is not None and old is not None and atr is not None and abs(e - old) <= atr * float(cfg.slopeMax)
        if cfg.volOn:
            # Pine ta.percentrank: podiel predošlých `volLen` hodnôt ≤ aktuálnej
            ok = ok and atr is not None and len(prev_atrs) == int(cfg.volLen) and (
                100.0 * sum(1 for x in prev_atrs if x <= atr) / len(prev_atrs) < float(cfg.volMax))
        return ok

    def _draw_lines(self, out: EngineOutput, bar: Bar, idx: int) -> None:
        if idx % _LINE_EVERY:
            return
        end = bar.time + self.step_ms
        for k, v in enumerate((self.model.upper, self.model.lower, self.model.mid)):
            if v is None:
                self._points[k] = None
                continue
            p, self._points[k] = self._points[k], (end, v)
            if p is not None:
                out.drawings.append(DrawLine(AOS_LINE, p[0], p[1], end, v, _COLORS[k], obj_id=f"{self.PREFIX}.l{k}.{end}"))

    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ctx = ctx or MarketContext(in_trade_window=True)
        out = EngineOutput()
        cfg = self.cfg
        tick = self.inst.tick_size
        prev_atr = self.history.atr or None
        self.history.append(bar)
        idx = self.history.bar_index
        atr = self.history.atr or None
        pos = ctx.position_size
        closed = self.prev_pos != 0.0 and pos == 0.0
        self.prev_pos = pos
        self.draw.tick(out, bar, pos)
        filters = self._filters(bar, atr)
        m = self.model = self._model(bar, idx, atr, prev_atr)
        self._draw_lines(out, bar, idx)

        if pos != 0.0:
            if self.series is None or self.entry_idx is None or idx <= self.entry_idx or self.risk <= 0:
                return out
            d = 1 if pos > 0 else -1
            self.peak = max(self.peak, d * (bar.close - self.ep) / self.risk)
            sl = self.sl
            mode = _val(cfg.trail)
            if mode != RTrail.OFF.value and self.peak >= float(cfg.activate):
                cand = None
                if mode == RTrail.ATR.value:
                    cand = bar.close - d * atr * float(cfg.trailATR) if atr else None
                else:
                    n = min(int(cfg.trailN), len(self.history))
                    pad = int(cfg.buffer) * tick
                    cand = (min(self.history[i].low for i in range(n)) - pad if d == 1
                            else max(self.history[i].high for i in range(n)) + pad)
                if cand is not None:
                    sl = max(sl, min(cand, bar.close - tick)) if d == 1 else min(sl, max(cand, bar.close + tick))
            if cfg.be and self.peak >= float(cfg.beR):
                sl = max(sl, self.ep) if d == 1 else min(sl, self.ep)
            self.sl = self.inst.round_price(sl)
            self.series.add(bar.time + self.step_ms, self.sl)
            signal_exit = _val(self._tp_mode()) == RTp.SIGNAL.value and (m.exit_long if d == 1 else m.exit_short)
            if signal_exit or (cfg.timeOn and idx - self.entry_idx >= int(cfg.timeBars)):
                close_all(out, ctx, idx, "výstup modelu" if signal_exit else "časový výstup")
            return out
        self.series = None
        if closed or not self._in_session(bar) or not filters:
            return out
        go_long = bool(cfg.allowL and m.long)
        go_short = bool(cfg.allowS and m.short)
        if go_long == go_short:
            return out
        d = 1 if go_long else -1
        pad = int(cfg.buffer) * tick
        candle = bar.low - pad if go_long else bar.high + pad
        sm = _val(cfg.slMode)
        if sm == RSl.ATR.value:
            if not atr:
                return out
            stop = bar.close - d * atr * float(cfg.slATR)
        elif sm == RSl.SWING.value:
            n = min(int(cfg.swingN), len(self.history))
            stop = (min(self.history[i].low for i in range(n)) - pad if go_long
                    else max(self.history[i].high for i in range(n)) + pad)
        elif sm == RSl.MODEL.value and m.sl is not None:
            stop = m.sl
        else:
            stop = candle
        stop = self.inst.round_price(stop)
        r = d * (bar.close - stop)
        if r < tick:
            return out
        tpm = _val(self._tp_mode())
        if tpm == RTp.SIGNAL.value:
            take = None
        else:
            raw = (m.mid if tpm == RTp.MID.value else (m.upper if go_long else m.lower) if tpm == RTp.EDGE.value
                   else bar.close + d * r * float(cfg.rr))
            if raw is None:
                return out
            take = self.inst.round_price(raw)
            if d * (take - bar.close) < tick:
                return out
        series = StopSeries()
        plan = market_entry(out, cfg, self.inst, bar, idx, self.PREFIX, go_long, stop, take,
                            f"{m.why}, stop {_val(cfg.slMode)}, výstup {tpm}", trailing=CandleTrailing.following(series))
        if plan:
            self.entry_idx, self.ep, self.sl, self.risk, self.peak = idx, plan.entry, plan.stop_loss, r, 0.0
            self.series = series
            self.draw.start(out, bar, self.PREFIX, plan.entry, plan.stop_loss, plan.take_profit, AOS_ENTRY,
                            "▲" if go_long else "▼", go_long, show_tp=take is not None)
        return out

    def _tp_mode(self):
        return self.cfg.tpMode

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []


# --- webapp -------------------------------------------------------------------------------------------------------- #
_GF = "02 – Filtre"
_GE = "03 – Exekúcia"
_GR = "04 – Riziko"
_GP = "🧩 Rozšírenia portu"


def range_params() -> dict[str, dict[str, Any]]:
    return {
        "adxOn": dict(group=_GF, title="Filter ADX", inline="adx"),
        "adxMax": dict(group=_GF, title="Maximum ADX", inline="adx"),
        "chopOn": dict(group=_GF, title="Filter Choppiness", inline="ch"),
        "chopLen": dict(group=_GF, title="Choppiness perióda", inline="ch"),
        "chopMin": dict(group=_GF, title="Minimum Choppiness", step=0.1),
        "slopeOn": dict(group=_GF, title="Filter sklonu EMA", inline="sl"),
        "emaLen": dict(group=_GF, title="EMA perióda", inline="sl"),
        "slopeBars": dict(group=_GF, title="Sklon za N sviečok"),
        "slopeMax": dict(group=_GF, title="Max. zmena EMA / ATR", step=0.1),
        "volOn": dict(group=_GF, title="Filter volatility", inline="v"),
        "volLen": dict(group=_GF, title="ATR percentil perióda", inline="v"),
        "volMax": dict(group=_GF, title="Max. ATR percentil"),
        "allowL": dict(group=_GE, title="LONG", inline="dir"),
        "allowS": dict(group=_GE, title="SHORT", inline="dir"),
        "useSession": dict(group=_GE, title="Filter obchodných hodín"),
        "sessStartHHMM": dict(group=_GE, title="Od (HHMM, SR)", inline="ss", tooltip="800 = 8:00 Bratislava."),
        "sessEndHHMM": dict(group=_GE, title="Do (HHMM, SR)", inline="ss", tooltip="2345 = 23:45 Bratislava."),
        "fixedQty": dict(group=_GE, title="Pevný počet kontraktov", inline="q",
                         tooltip="Pine obchoduje vždy `qty` kontraktov; vypnuté = počet z rizika na obchod."),
        "qty": dict(group=_GE, title="Kontrakty", inline="q"),
        "atrLen": dict(group=_GR, title="ATR perióda"),
        "slMode": dict(group=_GR, title="Prvotný SL"),
        "slATR": dict(group=_GR, title="SL ATR násobok", step=0.1),
        "swingN": dict(group=_GR, title="Swing lookback"),
        "buffer": dict(group=_GR, title="Odstup SL (tick)"),
        "tpMode": dict(group=_GR, title="Výstup", tooltip="Cieľ sa fixuje pri vstupe; Signál indikátora = výstup modelu na close."),
        "rr": dict(group=_GR, title="RR", step=0.1),
        "trail": dict(group=_GR, title="Trailing"),
        "trailN": dict(group=_GR, title="Trailing sviečky", inline="t"),
        "trailATR": dict(group=_GR, title="Trailing ATR", inline="t", step=0.1),
        "activate": dict(group=_GR, title="Aktivácia trailing (R)", step=0.1),
        "be": dict(group=_GR, title="Break-even", inline="be"),
        "beR": dict(group=_GR, title="Aktivácia BE (R)", inline="be", step=0.1),
        "timeOn": dict(group=_GR, title="Časový výstup", inline="tm"),
        "timeBars": dict(group=_GR, title="Maximum sviečok v pozícii", inline="tm"),
        "riskDollar": dict(group=_GP, title="Riziko na obchod ($)", tooltip="Pri vypnutom pevnom počte kontraktov."),
        "leverage": dict(group=_GP, title="Páka", tooltip="Páka pre Freqtrade futures."),
    }


RANGE_REMOVED: frozenset[str] = frozenset({"sess", "entryAlerts", "exitAlerts", "showBoxes", "showPanel"})
RANGE_NOTES: dict[str, str] = {
    "sessStartHHMM": "Pine `sess` \"0800-2345\" v čase Europe/Bratislava; rozhoduje čas otvorenia baru.",
    "tpMode": "Cieľ sa fixuje pri vstupe (Pine); výstup na signál modelu je zavretie trhom na close.",
}
RANGE_FEATURES: list[dict[str, Any]] = [
    {"switches": ["adxOn"], "params": ["adxMax"]},
    {"switches": ["chopOn"], "params": ["chopLen", "chopMin"]},
    {"switches": ["slopeOn"], "params": ["emaLen", "slopeBars", "slopeMax"]},
    {"switches": ["volOn"], "params": ["volLen", "volMax"]},
    {"switches": ["useSession"], "params": ["sessStartHHMM", "sessEndHHMM"]},
    {"switches": ["fixedQty"], "params": ["qty"]},
    {"switches": ["be"], "params": ["beR"]},
    {"switches": ["timeOn"], "params": ["timeBars"]},
]
