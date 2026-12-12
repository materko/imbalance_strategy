"""Engine AOS 008 Opening Range Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosOrbConfig

__all__ = ["AosOrbEngine"]

NEW_YORK = ZoneInfo("America/New_York")


class AosOrbEngine(FrameEngine):
    """AOS 008 Opening Range Pro 1.0."""

    PREFIX = "aosorb"

    def __init__(self, cfg: AosOrbConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.upper: float | None = None
        self.lower: float | None = None
        self.ready = False
        self.prev_in = False
        self.prev_day = None
        self.prev_close: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        t = datetime.fromtimestamp(bar.time / 1000, tz=NEW_YORK)
        hm = t.hour * 100 + t.minute
        in_range = int(cfg.rngStartHHMM) <= hm < int(cfg.rngEndHHMM)
        new_day = self.prev_day is not None and t.date() != self.prev_day
        self.prev_day = t.date()
        if new_day:
            self.upper = self.lower = None
            self.ready = False
        if in_range:
            self.upper = bar.high if self.upper is None else max(self.upper, bar.high)
            self.lower = bar.low if self.lower is None else min(self.lower, bar.low)
        if not in_range and self.prev_in and not new_day:
            self.ready = True
        self.prev_in = in_range
        pc, self.prev_close = self.prev_close, bar.close
        if not self.ready or pc is None or self.upper is None:
            return False, False, ""
        long_sig = bar.close > self.upper and pc <= self.upper
        short_sig = bar.close < self.lower and pc >= self.lower
        return long_sig, short_sig, "prerazenie opening range"

    def _lines(self) -> tuple[float | None, ...]:
        return self.upper, self.lower
