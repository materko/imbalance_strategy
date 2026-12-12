"""Engine AOS 027 Delta Divergence Proxy Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosDeltaDivConfig

__all__ = ["AosDeltaDivEngine"]



class AosDeltaDivEngine(FrameEngine):
    """AOS 027 Delta Divergence Proxy Pro 1.0."""

    PREFIX = "aosdeltadiv"

    def __init__(self, cfg: AosDeltaDivConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.lo = Rolling(int(cfg.n))
        self.hi = Rolling(int(cfg.n))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        rng = bar.high - bar.low
        delta = bar.volume * (2 * bar.close - bar.high - bar.low) / rng if rng > 0 else 0.0
        lo = min(self.lo.q) if self.lo.full else None
        hi = max(self.hi.q) if self.hi.full else None
        self.lo.push(bar.low)
        self.hi.push(bar.high)
        return (lo is not None and bar.low < lo and delta > 0, hi is not None and bar.high > hi and delta < 0,
                "nové minimum s kladnou deltou")

    def _lines(self) -> tuple[float | None, ...]:
        return ()
