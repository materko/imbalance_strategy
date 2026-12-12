"""Engine AOS 012 Supertrend Trend Pro 1.0 — signál; filtre, vstup, stop, trailing a výstup pri strate trendu sú v `aossupertrend.trend.TrendEngine`."""

from __future__ import annotations

from ..aossupertrend.trend import Supertrend

from tradebot.core.types import Bar, InstrumentSpec

from ..aossupertrend.trend import TrendEngine
from .config import AosSupertrendConfig

__all__ = ["AosSupertrendEngine"]



class AosSupertrendEngine(TrendEngine):
    """AOS 012 Supertrend Trend Pro 1.0."""

    PREFIX = "aossupertrend"

    def __init__(self, cfg: AosSupertrendConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.st = Supertrend(float(cfg.stFactor), int(cfg.stLen))
        self.prev_dir: int | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"Supertrend ATR {self.cfg.stLen}", self.history.atr_warmup_bars)

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        pd_ = self.prev_dir
        _, d = self.st.push(bar)
        self.prev_dir = d
        if d is None or pd_ is None:
            return False, False, ""
        return d < 0 and pd_ >= 0, d > 0 and pd_ <= 0, "obrat Supertrendu"

    def _lines(self) -> tuple[float | None, ...]:
        return (self.st.value,)

    def _native(self, d: int) -> float | None:
        return self.st.value

    def _trend_lost(self, d: int) -> bool:
        return self.st.dir is not None and (self.st.dir > 0 if d == 1 else self.st.dir < 0)
