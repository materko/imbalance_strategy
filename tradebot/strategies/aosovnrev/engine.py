"""Engine AOS 060 Overnight Reversal Research 1.0 — signál; vstup, výstup časom a riziko sú v `aosfirsthalf.research.ResearchEngine`."""

from __future__ import annotations

from ..aosfirsthalf.research import NyRefs

from tradebot.core.types import Bar, InstrumentSpec

from ..aosfirsthalf.research import ResearchEngine
from .config import AosOvnRevConfig

__all__ = ["AosOvnRevEngine"]



class AosOvnRevEngine(ResearchEngine):
    """AOS 060 Overnight Reversal Research 1.0."""

    PREFIX = "aosovnrev"

    def __init__(self, cfg: AosOvnRevConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.r = NyRefs()
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signal(self, bar: Bar, m: int, day, pos: float) -> tuple[bool, bool, bool, str]:
        self.r.before(bar.close, m, day)
        ref = self.r.ref if self.r.ref_day == day else None
        sig = bar.close / ref - 1 if ref else None
        th = float(self.cfg.threshold) / 100
        self.r.after(bar.close, m)
        exit_time = m >= 600 or m < 570
        if sig is None or m != 570:
            return False, False, exit_time, ""
        return sig < -th, sig > th, exit_time, "obrat nočného pohybu"
