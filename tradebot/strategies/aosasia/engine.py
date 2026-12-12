"""Engine AOS 032 Asia Range Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from zoneinfo import ZoneInfo

from ..aosdonchian.blocks import SessionRange

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosAsiaConfig

__all__ = ["AosAsiaEngine"]



class AosAsiaEngine(FrameEngine):
    """AOS 032 Asia Range Pro 1.0."""

    PREFIX = "aosasia"

    def __init__(self, cfg: AosAsiaConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.sr = SessionRange(ZoneInfo("Europe/London"), (int(cfg.rngStart), int(cfg.rngEnd)), (int(cfg.tradeStart), int(cfg.tradeEnd)))
        self.pc: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        self.sr.push(bar)
        pc, self.pc = self.pc, bar.close
        if not self.sr.armed or pc is None:
            return False, False, ""
        top, bot = self.sr.top, self.sr.bot
        return bar.close > top and pc <= top, bar.close < bot and pc >= bot, "prerazenie ázijského rozsahu"

    def _lines(self) -> tuple[float | None, ...]:
        return self.sr.top, self.sr.bot
