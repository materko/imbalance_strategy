"""Spoločný rámec AOS 012–016 (Supertrend, Triple EMA, ADX/DMI, Parabolic SAR a Keltner Channel Trend Pro 1.0).

Rámec AOS 007–011 (`aosdonchian.frame`) a navyše podľa Pine predlôh `01x_…_Trend_Pro_SK_v1_0.pine` (len lokálne):

  * prvotný stop aj **Swing** (posledný potvrdený pivot `swingLen` ∓ odstup) a **Indikátor** (úroveň indikátora, napr.
    Supertrend, SAR, stred Keltnera); neplatná úroveň (chýba alebo je bližšie než tick) → stop za sviečku,
  * trailing aj **Indikátor**; kandidát trailingu sa berie len na správnej strane close,
  * **výstup pri strate trendu** (`exitTrend`, predvolene zapnutý) — zavretie trhom, keď indikátor trend stratí.

Indikátory sú prepisy Pine `ta.supertrend`, `ta.dmi`, `ta.sar` a `ta.atr` (RMA true range)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from tradebot.core.engine import EngineOutput
from tradebot.core.ma import RMA
from tradebot.core.orders import MarketContext
from tradebot.core.types import Bar

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FRAME_FEATURES, FRAME_NOTES, FrameEngine, FrameFields, frame_params
from ..divergence.ta import Pivots
from ..rqport import close_all

__all__ = ["TrendFields", "TrendEngine", "TrailKindT", "InitSlT", "TREND_CONSTRAINTS", "trend_params",
           "TREND_FEATURES", "TREND_NOTES", "Atr", "Supertrend", "Dmi", "Sar"]


class TrailKindT(str, Enum):
    OFF = "Vypnutý"
    CANDLES = "Sviečky"
    ATR = "ATR"
    INDICATOR = "Indikátor"


class InitSlT(str, Enum):
    CANDLE = "Sviečka"
    ATR = "ATR"
    SWING = "Swing"
    INDICATOR = "Indikátor"


TREND_CONSTRAINTS: dict[str, tuple[float, float]] = {**FRAME_CONSTRAINTS, "swingLen": (1, 50)}


@dataclass
class TrendFields(FrameFields):
    """Polia rámca AOS 012–016 (defaulty `mode` / `slMode` mení stratégia podľa svojej predlohy)."""

    exitTrend: bool = True
    swingLen: int = 3


class TrendEngine(FrameEngine):
    """Rámec AOS 007–011 + stop a trailing z indikátora, swing stop a výstup pri strate trendu."""

    STRICT_SIDE = True

    def __init__(self, cfg, inst, chart_tf_minutes: int) -> None:
        self.pivots = Pivots(int(cfg.swingLen))
        self.last_high: float | None = None
        self.last_low: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    # --- podtrieda ------------------------------------------------------------------------------------------------ #
    def _native(self, d: int) -> float | None:
        """Úroveň indikátora pre stop / trailing (Pine `nativeLong` / `nativeShort`); None = indikátor ju nemá."""
        return None

    def _trend_lost(self, d: int) -> bool:
        """Pine `longEnd` / `shortEnd` na tomto bare."""
        return False

    # --------------------------------------------------------------------------------------------------------------- #
    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ph, pl = self.pivots.push(bar.high, bar.low, bar.time)
        if ph is not None:
            self.last_high = ph[1]
        if pl is not None:
            self.last_low = pl[1]
        return super().on_bar(bar, htf, ctx)

    def _trail_candidate(self, bar: Bar, d: int, atr: float | None) -> float | None:
        if str(getattr(self.cfg.mode, "value", self.cfg.mode)) == TrailKindT.INDICATOR.value:
            return self._native(d)
        return super()._trail_candidate(bar, d, atr)

    def _raw_stop(self, bar: Bar, d: int, atr: float | None) -> float | None:
        cfg = self.cfg
        pad = int(cfg.buffer) * self.inst.tick_size
        candle = bar.low - pad if d == 1 else bar.high + pad
        mode = str(getattr(cfg.slMode, "value", cfg.slMode))
        if mode == InitSlT.INDICATOR.value:
            raw = self._native(d)
        elif mode == InitSlT.SWING.value:
            lvl = self.last_low if d == 1 else self.last_high
            raw = None if lvl is None else (lvl - pad if d == 1 else lvl + pad)
        elif mode == InitSlT.ATR.value:
            raw = bar.close - d * atr * float(cfg.slATR) if atr else None
        else:
            raw = candle
        if raw is None or d * (bar.close - raw) < self.inst.tick_size:
            return candle
        return raw

    def _after_manage(self, out: EngineOutput, ctx: MarketContext, bar: Bar, idx: int, d: int) -> None:
        if self.cfg.exitTrend and self._trend_lost(d):
            close_all(out, ctx, idx, "strata trendu")


# --- indikátory (Pine) --------------------------------------------------------------------------------------------- #
class Atr:
    """Pine `ta.atr(n)` = RMA true range (prvý bar high − low)."""

    def __init__(self, n: int) -> None:
        self.rma = RMA(int(n))
        self.prev_close: float | None = None
        self.value: float | None = None

    def push(self, bar: Bar) -> float | None:
        pc = self.prev_close
        tr = bar.high - bar.low if pc is None else max(bar.high - bar.low, abs(bar.high - pc), abs(bar.low - pc))
        self.prev_close = bar.close
        self.value = self.rma.push(tr)
        return self.value


class Supertrend:
    """Pine `ta.supertrend(factor, atrPeriod)` → (úroveň, smer); smer −1 = rastúci trend, 1 = klesajúci."""

    def __init__(self, factor: float, n: int) -> None:
        self.factor = float(factor)
        self.atr = Atr(n)
        self.prev_lower = self.prev_upper = 0.0
        self.prev_st: float | None = None
        self.prev_close: float | None = None
        self.prev_atr: float | None = None
        self.value: float | None = None
        self.dir: int | None = None

    def push(self, bar: Bar) -> tuple[float | None, int | None]:
        atr = self.atr.push(bar)
        src = (bar.high + bar.low) / 2
        pc = self.prev_close
        if atr is None:
            self.prev_close = bar.close
            self.prev_atr = None
            self.prev_lower = self.prev_upper = 0.0
            self.prev_st, self.value, self.dir = None, None, None
            return None, None
        lower, upper = src - self.factor * atr, src + self.factor * atr
        lower = lower if lower > self.prev_lower or (pc is not None and pc < self.prev_lower) else self.prev_lower
        upper = upper if upper < self.prev_upper or (pc is not None and pc > self.prev_upper) else self.prev_upper
        if self.prev_atr is None:
            d = 1
        elif self.prev_st == self.prev_upper:
            d = -1 if bar.close > upper else 1
        else:
            d = 1 if bar.close < lower else -1
        st = lower if d == -1 else upper
        self.prev_lower, self.prev_upper, self.prev_st = lower, upper, st
        self.prev_close, self.prev_atr = bar.close, atr
        self.value, self.dir = st, d
        return st, d


class Dmi:
    """Pine `ta.dmi(diLength, adxSmoothing)` → (+DI, −DI, ADX)."""

    def __init__(self, di_len: int, adx_len: int) -> None:
        self.tr, self.pdm, self.mdm = RMA(int(di_len)), RMA(int(di_len)), RMA(int(di_len))
        self.adx_rma = RMA(int(adx_len))
        self.prev: Bar | None = None
        self.plus = self.minus = self.adx = None

    def push(self, bar: Bar) -> tuple[float | None, float | None, float | None]:
        p, self.prev = self.prev, bar
        if p is None:
            return None, None, None
        up, down = bar.high - p.high, p.low - bar.low
        pdm = up if up > down and up > 0 else 0.0
        mdm = down if down > up and down > 0 else 0.0
        tr = max(bar.high - bar.low, abs(bar.high - p.close), abs(bar.low - p.close))
        trur, sp, sm = self.tr.push(tr), self.pdm.push(pdm), self.mdm.push(mdm)
        if trur:                                          # fixnan: pri nulovom TR ostane posledná hodnota
            self.plus, self.minus = 100 * sp / trur, 100 * sm / trur
        if self.plus is None:
            return None, None, None
        s = self.plus + self.minus
        self.adx = self.adx_rma.push(abs(self.plus - self.minus) / (s if s else 1))
        self.adx = None if self.adx is None else 100 * self.adx
        return self.plus, self.minus, self.adx


class Sar:
    """Pine `ta.sar(start, inc, max)`."""

    def __init__(self, start: float, inc: float, maximum: float) -> None:
        self.start, self.inc, self.max = float(start), float(inc), float(maximum)
        self.bars: list[Bar] = []
        self.result: float | None = None
        self.max_min = 0.0
        self.acc = 0.0
        self.below = False

    def push(self, bar: Bar) -> float | None:
        self.bars = (self.bars + [bar])[-3:]
        n = len(self.bars)
        if n == 1 and self.result is None:
            return None
        first = False
        if self.result is None:                                     # Pine bar_index == 1
            prev = self.bars[-2]
            if bar.close > prev.close:
                self.below, self.max_min, self.result = True, bar.high, prev.low
            else:
                self.below, self.max_min, self.result = False, bar.low, prev.high
            first = True
            self.acc = self.start
        r = self.result + self.acc * (self.max_min - self.result)
        if self.below:
            if r > bar.low:
                first, self.below = True, False
                r = max(bar.high, self.max_min)
                self.max_min, self.acc = bar.low, self.start
        elif r < bar.high:
            first, self.below = True, True
            r = min(bar.low, self.max_min)
            self.max_min, self.acc = bar.high, self.start
        if not first:
            if self.below:
                if bar.high > self.max_min:
                    self.max_min, self.acc = bar.high, min(self.acc + self.inc, self.max)
            elif bar.low < self.max_min:
                self.max_min, self.acc = bar.low, min(self.acc + self.inc, self.max)
        if self.below:
            r = min(r, self.bars[-2].low)
            if n >= 3:
                r = min(r, self.bars[-3].low)
        else:
            r = max(r, self.bars[-2].high)
            if n >= 3:
                r = max(r, self.bars[-3].high)
        self.result = r
        return r


# --- webapp -------------------------------------------------------------------------------------------------------- #
def trend_params() -> dict[str, dict[str, Any]]:
    p = frame_params()
    g = p["mode"]["group"]
    p["mode"] = dict(group=g, title="Trailing", tooltip="Za low / high posledných sviečok, close ∓ ATR, alebo úroveň indikátora.")
    p["slMode"] = dict(group=g, title="Prvotný SL", tooltip="Neplatná úroveň swingu / indikátora → stop za sviečku.")
    p["exitTrend"] = dict(group=g, title="Výstup pri strate trendu")
    p["swingLen"] = dict(group=g, title="Dĺžka swingu", tooltip="Pivot s toľkými sviečkami na každej strane.")
    return p


TREND_FEATURES = FRAME_FEATURES
TREND_NOTES: dict[str, str] = {
    **FRAME_NOTES,
    "mode": "Výnimka z predvolieb testov „bez trailingu“ (12. 12. 2026): trailing je predvolený v Pine.",
    "exitTrend": "Pine predvolene zapnuté: pozícia sa zavrie trhom, keď indikátor stratí trend.",
}
