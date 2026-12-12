"""Engine AOS 055 Structure Retest Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosRetestConfig

__all__ = ["AosRetestEngine"]



class AosRetestEngine(FrameEngine):
    """AOS 055 Structure Retest Pro 1.0."""

    PREFIX = "aosretest"

    def __init__(self, cfg: AosRetestConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.lo = Rolling(int(cfg.n))
        self.hi = Rolling(int(cfg.n))
        self.bull: float | None = None
        self.bear: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        lo = min(self.lo.q) if self.lo.full else None
        hi = max(self.hi.q) if self.hi.full else None
        self.lo.push(bar.low)
        self.hi.push(bar.high)
        bull, bear = self.bull, self.bear
        long_sig = bull is not None and bar.low <= bull and bar.close > bull
        short_sig = bear is not None and bar.high >= bear and bar.close < bear
        if long_sig or (bull is not None and bar.close < bull):
            self.bull = None
        if short_sig or (bear is not None and bar.close > bear):
            self.bear = None
        if hi is not None and bar.close > hi:
            self.bull = hi
        if lo is not None and bar.close < lo:
            self.bear = lo
        return long_sig, short_sig, "retest prerazenej úrovne"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
