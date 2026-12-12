"""Engine AOS 058 Rest of Day Momentum Research 1.0 — signál; vstup, výstup časom a riziko sú v `aosfirsthalf.research.ResearchEngine`."""

from __future__ import annotations

from ..aosfirsthalf.research import NyRefs

from tradebot.core.types import Bar, InstrumentSpec

from ..aosfirsthalf.research import ResearchEngine
from .config import AosRestOfDayConfig

__all__ = ["AosRestOfDayEngine"]



class AosRestOfDayEngine(ResearchEngine):
    """AOS 058 Rest of Day Momentum Research 1.0."""

    PREFIX = "aosrestofday"

    def __init__(self, cfg: AosRestOfDayConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.r = NyRefs()
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signal(self, bar: Bar, m: int, day, pos: float) -> tuple[bool, bool, bool, str]:
        self.r.before(bar.close, m, day)
        sig = bar.close / self.r.prev - 1 if self.r.prev else None
        th = float(self.cfg.threshold) / 100
        self.r.after(bar.close, m)
        exit_time = m == 960 or m < 930
        if sig is None or m != 930:
            return False, False, exit_time, ""
        return sig > th, sig < -th, exit_time, "výnos dňa určí poslednú polhodinu"
