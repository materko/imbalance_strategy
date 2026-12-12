"""Engine AOS 026 Engulfing Reversal Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import EMA

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosEngulfConfig

__all__ = ["AosEngulfEngine"]



class AosEngulfEngine(FrameEngine):
    """AOS 026 Engulfing Reversal Pro 1.0."""

    PREFIX = "aosengulf"

    def __init__(self, cfg: AosEngulfConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ema = EMA(int(cfg.n))
        self.prev = None
        self.prev_e: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        p, pe = self.prev, self.prev_e
        self.prev, self.prev_e = bar, self.ema.push(bar.close)
        if p is None or pe is None:
            return False, False, ""
        long_sig = p.close < p.open and bar.close > bar.open and bar.open <= p.close and bar.close >= p.open and p.close < pe
        short_sig = p.close > p.open and bar.close < bar.open and bar.open >= p.close and bar.close <= p.open and p.close > pe
        return long_sig, short_sig, "pohlcujúca sviečka"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
