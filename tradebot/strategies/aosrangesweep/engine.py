"""Engine AOS 020 Range Liquidity Sweep Pro 1.0 — model; filtre, vstup, cieľ, stop, trailing a výstupy sú v `aosbbrev.range.RangeEngine`."""

from __future__ import annotations

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosbbrev.range import Model, RangeEngine
from .config import AosRangeSweepConfig

__all__ = ["AosRangeSweepEngine"]



class AosRangeSweepEngine(RangeEngine):
    """AOS 020 Range Liquidity Sweep Pro 1.0."""

    PREFIX = "aosrangesweep"

    def __init__(self, cfg: AosRangeSweepConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.hi = Rolling(int(cfg.n))
        self.lo = Rolling(int(cfg.n))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _model(self, bar: Bar, idx: int, atr: float | None, prev_atr: float | None) -> Model:
        cfg = self.cfg
        up = max(self.hi.q) if self.hi.full else None
        lo = min(self.lo.q) if self.lo.full else None
        self.hi.push(bar.high)
        self.lo.push(bar.low)
        if up is None or lo is None or prev_atr is None:
            return Model()
        mid = (up + lo) / 2
        wide = up - lo >= prev_atr * float(cfg.widthATR)
        sw = int(cfg.sweep) * self.inst.tick_size
        return Model(wide and bar.low <= lo - sw and bar.close > lo and bar.close < mid,
                     wide and bar.high >= up + sw and bar.close < up and bar.close > mid, mid, up, lo, why="sweep okraja rozsahu")
