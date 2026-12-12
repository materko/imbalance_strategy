"""Engine AOS 044 Inside Bar Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import Hist

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosInsideConfig

__all__ = ["AosInsideEngine"]



class AosInsideEngine(FrameEngine):
    """AOS 044 Inside Bar Pro 1.0."""

    PREFIX = "aosinside"

    def __init__(self, cfg: AosInsideConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.h = Hist(3)
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        self.h.push(bar)
        b1, b2 = self.h[1], self.h[2]
        if b1 is None or b2 is None:
            return False, False, ""
        ib = b1.high < b2.high and b1.low > b2.low
        return ib and bar.close > b2.high, ib and bar.close < b2.low, "prerazenie inside baru"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
