"""Engine AOS 047 Opening Gap Fill Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import RthGap

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosGapFillConfig

__all__ = ["AosGapFillEngine"]



class AosGapFillEngine(FrameEngine):
    """AOS 047 Opening Gap Fill Pro 1.0."""

    PREFIX = "aosgapfill"

    def __init__(self, cfg: AosGapFillConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.g = RthGap()
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        self.g.push(bar)
        g, m = self.g.gap, float(self.cfg.m)
        if not self.g.first or g is None:
            return False, False, ""
        return g < -m and bar.close > bar.open, g > m and bar.close < bar.open, "návrat do gapu"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
