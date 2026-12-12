"""Engine AOS 015 Parabolic SAR Trend Pro 1.0 — signál; filtre, vstup, stop, trailing a výstup pri strate trendu sú v `aossupertrend.trend.TrendEngine`."""

from __future__ import annotations

from ..aossupertrend.trend import Sar

from tradebot.core.types import Bar, InstrumentSpec

from ..aossupertrend.trend import TrendEngine
from .config import AosSarConfig

__all__ = ["AosSarEngine"]



class AosSarEngine(TrendEngine):
    """AOS 015 Parabolic SAR Trend Pro 1.0."""

    PREFIX = "aossar"

    def __init__(self, cfg: AosSarConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.sar = Sar(float(cfg.start), float(cfg.inc), float(cfg.maximum))
        self.value: float | None = None
        self.close = 0.0
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add("SAR", 50)

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        pv, pc = self.value, self.close if self.value is not None else None
        self.value = self.sar.push(bar)
        self.close = bar.close
        if self.value is None or pv is None or pc is None:
            return False, False, ""
        return bar.close > self.value and pc <= pv, bar.close < self.value and pc >= pv, "cross Parabolic SAR"

    def _lines(self) -> tuple[float | None, ...]:
        return (self.value,)

    def _native(self, d: int) -> float | None:
        return self.value

    def _trend_lost(self, d: int) -> bool:
        if self.value is None:
            return False
        return self.close < self.value if d == 1 else self.close > self.value
