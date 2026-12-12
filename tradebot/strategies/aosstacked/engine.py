"""Engine AOS 028 Stacked Imbalance Proxy Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosStackedConfig

__all__ = ["AosStackedEngine"]



class AosStackedEngine(FrameEngine):
    """AOS 028 Stacked Imbalance Proxy Pro 1.0."""

    PREFIX = "aosstacked"

    def __init__(self, cfg: AosStackedConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ratio = Rolling(int(cfg.k))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        rng = bar.high - bar.low
        delta = bar.volume * (2 * bar.close - bar.high - bar.low) / rng if rng > 0 else 0.0
        self.ratio.push(delta / bar.volume if bar.volume > 0 else 0.0)
        if not self.ratio.full:
            return False, False, ""
        m = float(self.cfg.m)
        return min(self.ratio.q) > m, max(self.ratio.q) < -m, "naskladaná nerovnováha"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
