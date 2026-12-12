"""Engine AOS 046 Opening Volatility Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aossupertrend.trend import Atr
from ..aosdonchian.blocks import NEW_YORK, SessionRange

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosOpenVolConfig

__all__ = ["AosOpenVolEngine"]



class AosOpenVolEngine(FrameEngine):
    """AOS 046 Opening Volatility Pro 1.0."""

    PREFIX = "aosopenvol"

    def __init__(self, cfg: AosOpenVolConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.sr = SessionRange(NEW_YORK, (int(cfg.rngStart), int(cfg.rngEnd)), (int(cfg.tradeStart), int(cfg.tradeEnd)))
        self.pc: float | None = None
        self.atr = Atr(14)
        self.pa: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        pa, self.pa = self.pa, self.atr.push(bar)
        self.sr.push(bar)
        pc, self.pc = self.pc, bar.close
        if not self.sr.armed or pc is None:
            return False, False, ""
        top, bot = self.sr.top, self.sr.bot
        if pa is None or bar.high - bar.low <= pa * float(self.cfg.m):
            return False, False, ""
        return bar.close > top and pc <= top, bar.close < bot and pc >= bot, "prerazenie otvorenia s expanziou"

    def _lines(self) -> tuple[float | None, ...]:
        return self.sr.top, self.sr.bot
