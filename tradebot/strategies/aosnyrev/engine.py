"""Engine AOS 034 NY Reversal Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import NEW_YORK, SessionRange

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosNyRevConfig

__all__ = ["AosNyRevEngine"]



class AosNyRevEngine(FrameEngine):
    """AOS 034 NY Reversal Pro 1.0."""

    PREFIX = "aosnyrev"

    def __init__(self, cfg: AosNyRevConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.sr = SessionRange(NEW_YORK, (int(cfg.rngStart), int(cfg.rngEnd)), (int(cfg.tradeStart), int(cfg.tradeEnd)))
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
        return bar.low < bot and bar.close > bot, bar.high > top and bar.close < top, "sweep prvej hodiny NY"

    def _lines(self) -> tuple[float | None, ...]:
        return self.sr.top, self.sr.bot
