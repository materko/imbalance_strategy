"""Engine AOS 045 ATR Expansion Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aossupertrend.trend import Atr

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosAtrExpConfig

__all__ = ["AosAtrExpEngine"]



class AosAtrExpEngine(FrameEngine):
    """AOS 045 ATR Expansion Pro 1.0."""

    PREFIX = "aosatrexp"

    def __init__(self, cfg: AosAtrExpConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.atr = Atr(int(cfg.n))
        self.pa: float | None = None
        self.prev = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        pa, self.pa = self.pa, self.atr.push(bar)
        p, self.prev = self.prev, bar
        if pa is None or p is None:
            return False, False, ""
        big = bar.high - bar.low > pa * float(self.cfg.m)
        return big and bar.close > p.high, big and bar.close < p.low, "expanzia ATR"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
