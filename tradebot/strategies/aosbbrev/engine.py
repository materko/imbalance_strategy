"""Engine AOS 017 Bollinger Mean Reversion Pro 1.0 — model; filtre, vstup, cieľ, stop, trailing a výstupy sú v `aosbbrev.range.RangeEngine`."""

from __future__ import annotations

import math

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosbbrev.range import Model, RangeEngine
from .config import AosBbRevConfig

__all__ = ["AosBbRevEngine"]



class AosBbRevEngine(RangeEngine):
    """AOS 017 Bollinger Mean Reversion Pro 1.0."""

    PREFIX = "aosbbrev"

    def __init__(self, cfg: AosBbRevConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.closes = Rolling(int(cfg.n))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _model(self, bar: Bar, idx: int, atr: float | None, prev_atr: float | None) -> Model:
        self.closes.push(bar.close)
        if not self.closes.full:
            return Model()
        q = self.closes.q
        mid = sum(q) / len(q)
        dev = math.sqrt(max(0.0, sum(x * x for x in q) / len(q) - mid * mid)) * float(self.cfg.k)
        up, lo = mid + dev, mid - dev
        return Model(bar.low < lo and bar.close > lo and bar.close < mid, bar.high > up and bar.close < up and bar.close > mid,
                     mid, up, lo, why="návrat z Bollingerovho pásma")
