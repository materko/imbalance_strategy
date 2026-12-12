"""Engine AOS 059 European Overnight Drift Research 1.0 — signál; vstup, výstup časom a riziko sú v `aosfirsthalf.research.ResearchEngine`."""

from __future__ import annotations


from tradebot.core.types import Bar, InstrumentSpec

from ..aosfirsthalf.research import ResearchEngine
from .config import AosEuroNightConfig

__all__ = ["AosEuroNightEngine"]



class AosEuroNightEngine(ResearchEngine):
    """AOS 059 European Overnight Drift Research 1.0."""

    PREFIX = "aoseuronight"

    def __init__(self, cfg: AosEuroNightConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signal(self, bar: Bar, m: int, day, pos: float) -> tuple[bool, bool, bool, str]:
        return m == 120, False, m >= 180 or m < 120, "nočný drift 2:00–3:00 NY"
