"""Engine AOS 052 Fibonacci Pullback Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import EMA

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosFiboConfig

__all__ = ["AosFiboEngine"]



class AosFiboEngine(FrameEngine):
    """AOS 052 Fibonacci Pullback Pro 1.0."""

    PREFIX = "aosfibo"

    def __init__(self, cfg: AosFiboConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ema = EMA(int(cfg.n))
        self.pe: float | None = None
        self.lo = Rolling(int(cfg.n))
        self.hi = Rolling(int(cfg.n))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        pe, e = self.pe, self.ema.push(bar.close)
        self.pe = e
        lo = min(self.lo.q) if self.lo.full else None
        hi = max(self.hi.q) if self.hi.full else None
        self.lo.push(bar.low)
        self.hi.push(bar.high)
        if None in (pe, e, lo, hi):
            return False, False, ""
        f = float(self.cfg.f)
        ll, sl = hi - (hi - lo) * f, lo + (hi - lo) * f
        return (e > pe and bar.low <= ll and bar.close > ll, e < pe and bar.high >= sl and bar.close < sl,
                "Fibonacci pullback")

    def _lines(self) -> tuple[float | None, ...]:
        return ()
