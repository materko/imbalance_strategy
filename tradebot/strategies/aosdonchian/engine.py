"""Engine AOS 007 Donchian Momentum Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosDonchianConfig

__all__ = ["AosDonchianEngine"]



class AosDonchianEngine(FrameEngine):
    """AOS 007 Donchian Momentum Pro 1.0."""

    PREFIX = "aosdonchian"

    def __init__(self, cfg: AosDonchianConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.hi = Rolling(int(cfg.n))
        self.lo = Rolling(int(cfg.n))
        self.upper: float | None = None
        self.lower: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"Donchian {self.cfg.n}", int(self.cfg.n) + 1)

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        self.upper = max(self.hi.q) if self.hi.full else None    # Pine ta.highest(high, n)[1]
        self.lower = min(self.lo.q) if self.lo.full else None
        self.hi.push(bar.high)
        self.lo.push(bar.low)
        long_sig = self.upper is not None and bar.close > self.upper
        short_sig = self.lower is not None and bar.close < self.lower
        return long_sig, short_sig, f"Donchian {self.cfg.n}"

    def _lines(self) -> tuple[float | None, ...]:
        return self.upper, self.lower
