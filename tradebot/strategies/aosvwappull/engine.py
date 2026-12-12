"""Engine AOS 056 VWAP Pullback Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import EMA

from ..aosvwap.config import Anchor
from ..aosvwap.engine import _Vwap

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosVwapPullConfig

__all__ = ["AosVwapPullEngine"]



class AosVwapPullEngine(FrameEngine):
    """AOS 056 VWAP Pullback Pro 1.0."""

    PREFIX = "aosvwappull"

    def __init__(self, cfg: AosVwapPullConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ema = EMA(int(cfg.n))
        self.vwap = _Vwap(Anchor.DAY)
        self.pe: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        pe, e = self.pe, self.ema.push(bar.close)
        self.pe = e
        self.vwap.push(bar)
        v = self.vwap.value
        if None in (pe, e, v):
            return False, False, ""
        return (bar.close > e and e > pe and bar.low <= v and bar.close > v,
                bar.close < e and e < pe and bar.high >= v and bar.close < v, "pullback k VWAP")

    def _lines(self) -> tuple[float | None, ...]:
        return (self.vwap.value,)
