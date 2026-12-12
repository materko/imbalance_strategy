"""Engine AOS 050 Overnight Gap Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import cme_day

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosOvnGapConfig

__all__ = ["AosOvnGapEngine"]



class AosOvnGapEngine(FrameEngine):
    """AOS 050 Overnight Gap Pro 1.0."""

    PREFIX = "aosovngap"

    def __init__(self, cfg: AosOvnGapConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.day = None
        self.pc: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        d, pc = cme_day(bar), self.pc
        new_d = self.day is not None and d != self.day
        self.day, self.pc = d, bar.close
        if not new_d or pc is None:
            return False, False, ""
        g, m = bar.open - pc, float(self.cfg.m)
        return g < -m and bar.close > bar.open, g > m and bar.close < bar.open, "nočný gap"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
