"""Engine AOS 029 Absorption Proxy Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import SMA
from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosAbsorbConfig

__all__ = ["AosAbsorbEngine"]



class AosAbsorbEngine(FrameEngine):
    """AOS 029 Absorption Proxy Pro 1.0."""

    PREFIX = "aosabsorb"

    def __init__(self, cfg: AosAbsorbConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.vol = SMA(int(cfg.n))
        self.lo = Rolling(int(cfg.n))
        self.hi = Rolling(int(cfg.n))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        rng = bar.high - bar.low
        delta = bar.volume * (2 * bar.close - bar.high - bar.low) / rng if rng > 0 else 0.0
        v = self.vol.value
        self.vol.push(bar.volume)
        lo = min(self.lo.q) if self.lo.full else None
        hi = max(self.hi.q) if self.hi.full else None
        self.lo.push(bar.low)
        self.hi.push(bar.high)
        if v is None or lo is None:
            return False, False, ""
        big = bar.volume > v * float(self.cfg.m)
        return (big and bar.low < lo and bar.close > bar.open and delta > 0,
                big and bar.high > hi and bar.close < bar.open and delta < 0, "absorpcia na extréme")

    def _lines(self) -> tuple[float | None, ...]:
        return ()
