"""Engine AOS 053 FVG Pullback Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import EMA

from ..aosdonchian.blocks import Hist

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosFvgPullConfig

__all__ = ["AosFvgPullEngine"]



class AosFvgPullEngine(FrameEngine):
    """AOS 053 FVG Pullback Pro 1.0."""

    PREFIX = "aosfvgpull"

    def __init__(self, cfg: AosFvgPullConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ema = EMA(int(cfg.n))
        self.h = Hist(3)
        self.bull: float | None = None
        self.bear: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        e = self.ema.push(bar.close)
        self.h.push(bar)
        b2 = self.h[2]
        bull, bear = self.bull, self.bear
        long_sig = bull is not None and e is not None and bar.low <= bull and bar.close > bull and bar.close > e
        short_sig = bear is not None and e is not None and bar.high >= bear and bar.close < bear and bar.close < e
        if long_sig or (bull is not None and bar.close < bull):
            self.bull = None
        if short_sig or (bear is not None and bar.close > bear):
            self.bear = None
        if b2 is not None and bar.low > b2.high:
            self.bull = bar.low
        if b2 is not None and bar.high < b2.low:
            self.bear = bar.high
        return long_sig, short_sig, "pullback do FVG"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
