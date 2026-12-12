"""Engine AOS 024 Trend Exhaustion Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.frame import Rolling
from ..aossupertrend.trend import Atr
from tradebot.core.ma import EMA
from ..aosdonchian.blocks import Hist

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosExhaustConfig

__all__ = ["AosExhaustEngine"]



class AosExhaustEngine(FrameEngine):
    """AOS 024 Trend Exhaustion Pro 1.0."""

    PREFIX = "aosexhaust"

    def __init__(self, cfg: AosExhaustConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ema = EMA(int(cfg.n))
        self.eh = Hist(3)
        self.atr = Atr(14)
        self.prev_atr: float | None = None
        self.lo = Rolling(int(cfg.n))
        self.hi = Rolling(int(cfg.n))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        self.eh.push(self.ema.push(bar.close))
        pa, self.prev_atr = self.prev_atr, self.atr.push(bar)
        lo = min(self.lo.q) if self.lo.full else None
        hi = max(self.hi.q) if self.hi.full else None
        self.lo.push(bar.low)
        self.hi.push(bar.high)
        e1, e2 = self.eh[1], self.eh[2]
        rng = bar.high - bar.low
        if None in (e1, e2, lo, hi, pa):
            return False, False, ""
        big = rng > pa * float(cfg.m)
        long_sig = e1 < e2 and bar.low < lo and big and bar.close > bar.low + rng * 0.7
        short_sig = e1 > e2 and bar.high > hi and big and bar.close < bar.high - rng * 0.7
        return long_sig, short_sig, "vyčerpanie trendu"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
