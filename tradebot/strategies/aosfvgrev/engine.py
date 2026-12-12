"""Engine AOS 049 FVG Reversion Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import Hist

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosFvgRevConfig

__all__ = ["AosFvgRevEngine"]



class AosFvgRevEngine(FrameEngine):
    """AOS 049 FVG Reversion Pro 1.0."""

    PREFIX = "aosfvgrev"

    def __init__(self, cfg: AosFvgRevConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.h = Hist(3)
        self.bull: float | None = None
        self.bear: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        self.h.push(bar)
        p, b2 = self.h[1], self.h[2]
        bull, bear = self.bull, self.bear
        long_sig = bear is not None and p is not None and bar.low <= bear and bar.close > bear and p.close <= bear
        short_sig = bull is not None and p is not None and bar.high >= bull and bar.close < bull and p.close >= bull
        if long_sig:
            self.bear = None
        if short_sig:
            self.bull = None
        if b2 is not None and bar.low > b2.high:
            self.bull = bar.low
        if b2 is not None and bar.high < b2.low:
            self.bear = bar.high
        return long_sig, short_sig, "návrat cez FVG"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
