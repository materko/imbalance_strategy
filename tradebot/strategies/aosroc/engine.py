"""Engine AOS 011 ROC Momentum Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from collections import deque

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosRocConfig

__all__ = ["AosRocEngine"]



class AosRocEngine(FrameEngine):
    """AOS 011 ROC Momentum Pro 1.0."""

    PREFIX = "aosroc"

    def __init__(self, cfg: AosRocConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.closes: deque = deque(maxlen=int(cfg.n) + 1)
        self.roc: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"ROC {self.cfg.n}", int(self.cfg.n) + 2)

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        thr = float(self.cfg.threshold)
        self.closes.append(bar.close)
        prev, self.roc = self.roc, None
        if len(self.closes) == self.closes.maxlen and self.closes[0]:
            self.roc = 100.0 * (bar.close - self.closes[0]) / self.closes[0]
        if self.roc is None or prev is None:
            return False, False, ""
        return self.roc > thr and prev <= thr, self.roc < -thr and prev >= -thr, f"ROC {self.cfg.n} cez ±{thr:g} %"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
