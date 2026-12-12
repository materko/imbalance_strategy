"""Engine AOS 016 Keltner Channel Trend Pro 1.0 — signál; filtre, vstup, stop, trailing a výstup pri strate trendu sú v `aossupertrend.trend.TrendEngine`."""

from __future__ import annotations

from tradebot.core.ma import EMA
from tradebot.core.warmup import ema_bars

from ..aossupertrend.trend import Atr
from .config import NativeMode

from tradebot.core.types import Bar, InstrumentSpec

from ..aossupertrend.trend import TrendEngine
from .config import AosKeltnerConfig

__all__ = ["AosKeltnerEngine"]



class AosKeltnerEngine(TrendEngine):
    """AOS 016 Keltner Channel Trend Pro 1.0."""

    PREFIX = "aoskeltner"

    def __init__(self, cfg: AosKeltnerConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ema = EMA(int(cfg.kcLen))
        self.atr = Atr(int(cfg.kcAtr))
        self.v: tuple = (None, None, None)
        self.close = 0.0
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"EMA {self.cfg.kcLen}", ema_bars(int(self.cfg.kcLen)))

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        pu, pl, _ = self.v
        pc = self.close
        c, w = self.ema.push(bar.close), self.atr.push(bar)
        self.close = bar.close
        if c is None or w is None:
            self.v = (None, None, None)
            return False, False, ""
        w *= float(self.cfg.kcMult)
        self.v = (c + w, c - w, c)
        if pu is None or pl is None:
            return False, False, ""
        return bar.close > c + w and pc <= pu, bar.close < c - w and pc >= pl, "prerazenie Keltnera"

    def _lines(self) -> tuple[float | None, ...]:
        return self.v

    def _native(self, d: int) -> float | None:
        u, lo, c = self.v
        if c is None:
            return None
        if NativeMode(self.cfg.nativeMode) is NativeMode.CENTER:
            return c
        return lo if d == 1 else u

    def _trend_lost(self, d: int) -> bool:
        c = self.v[2]
        if c is None:
            return False
        return self.close < c if d == 1 else self.close > c
