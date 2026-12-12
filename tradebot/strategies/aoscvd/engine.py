"""Engine AOS 030 CVD Proxy Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import EMA

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosCvdConfig

__all__ = ["AosCvdEngine"]



class AosCvdEngine(FrameEngine):
    """AOS 030 CVD Proxy Pro 1.0."""

    PREFIX = "aoscvd"

    def __init__(self, cfg: AosCvdConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cvd = 0.0
        self.ema = EMA(int(cfg.n))
        self.prev = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        rng = bar.high - bar.low
        self.cvd += bar.volume * (2 * bar.close - bar.high - bar.low) / rng if rng > 0 else 0.0
        e = self.ema.push(self.cvd)
        p, self.prev = self.prev, (self.cvd, e)
        if e is None or p is None or p[1] is None:
            return False, False, ""
        return self.cvd > e and p[0] <= p[1], self.cvd < e and p[0] >= p[1], "CVD cez EMA"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
