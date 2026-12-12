"""Engine AOS 010 Volume Momentum Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import SMA

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosVolumeConfig

__all__ = ["AosVolumeEngine"]



class AosVolumeEngine(FrameEngine):
    """AOS 010 Volume Momentum Pro 1.0."""

    PREFIX = "aosvolume"

    def __init__(self, cfg: AosVolumeConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.vol = SMA(int(cfg.n))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"objem {self.cfg.n}", int(self.cfg.n) + 1)

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        prev = self.vol.value                                       # Pine ta.sma(volume, n)[1]
        self.vol.push(bar.volume)
        vol_ok = prev is not None and bar.volume >= prev * float(self.cfg.mult)
        return vol_ok and bar.close > bar.open, vol_ok and bar.close < bar.open, "objem nad priemerom"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
