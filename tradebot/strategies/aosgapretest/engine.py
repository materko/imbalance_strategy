"""Engine AOS 051 Gap Retest Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import RthGap

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosGapRetestConfig

__all__ = ["AosGapRetestEngine"]



class AosGapRetestEngine(FrameEngine):
    """AOS 051 Gap Retest Pro 1.0."""

    PREFIX = "aosgapretest"

    def __init__(self, cfg: AosGapRetestConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.g = RthGap()
        self.pc: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        self.g.push(bar)
        pc, self.pc = self.pc, bar.close
        g, go, m = self.g.gap, self.g.gap_open, float(self.cfg.m)
        if not self.g.x or g is None or pc is None:
            return False, False, ""
        long_sig = g > m and bar.low <= go and bar.close > go and pc > go
        short_sig = g < -m and bar.high >= go and bar.close < go and pc < go
        return long_sig, short_sig, "retest otvorenia gapu"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
