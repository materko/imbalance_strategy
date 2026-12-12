"""Engine AOS 031 Volume Exhaustion Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import SMA
from ..aosdonchian.blocks import Hist

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosVolExhConfig

__all__ = ["AosVolExhEngine"]



class AosVolExhEngine(FrameEngine):
    """AOS 031 Volume Exhaustion Pro 1.0."""

    PREFIX = "aosvolexh"

    def __init__(self, cfg: AosVolExhConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.vol = SMA(int(cfg.n))
        self.v = Hist(2)
        self.prev = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        self.v.push(self.vol.value)                  # Pine v = ta.sma(volume, n)[1]
        self.vol.push(bar.volume)
        p, self.prev = self.prev, bar
        v0, v1 = self.v[0], self.v[1]
        if p is None or v0 is None or v1 is None:
            return False, False, ""
        climax = p.volume > v1 * float(self.cfg.m)
        quiet = bar.volume < v0
        return (climax and p.close < p.open and bar.close > p.high and quiet,
                climax and p.close > p.open and bar.close < p.low and quiet, "vyčerpanie objemu")

    def _lines(self) -> tuple[float | None, ...]:
        return ()
