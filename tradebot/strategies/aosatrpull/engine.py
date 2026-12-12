"""Engine AOS 054 ATR Pullback Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import EMA

from ..aossupertrend.trend import Atr

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosAtrPullConfig

__all__ = ["AosAtrPullEngine"]



class AosAtrPullEngine(FrameEngine):
    """AOS 054 ATR Pullback Pro 1.0."""

    PREFIX = "aosatrpull"

    def __init__(self, cfg: AosAtrPullConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ema = EMA(int(cfg.n))
        self.atr = Atr(14)
        self.pe: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        pe, e = self.pe, self.ema.push(bar.close)
        self.pe = e
        a = self.atr.push(bar)
        if None in (pe, e, a):
            return False, False, ""
        lo, hi = e - a * float(self.cfg.m), e + a * float(self.cfg.m)
        return e > pe and bar.low <= lo and bar.close > lo, e < pe and bar.high >= hi and bar.close < hi, "ATR pullback"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
