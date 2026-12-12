"""Engine AOS 004 VWAP Trend Pro 1.0 — logika modelov je v `aosema.engine.TrendLineEngine`, tu len VWAP čiary.

`ta.vwap(hlc3, reset)`: súčet `hlc3 × objem` / súčet objemu od baru resetu vrátane; na bare resetu je čiara
neplatná pre signály (Pine `valid1 = not reset1`), retest sa zruší a sklon čaká `slopeBars` barov od resetu.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from tradebot.core.types import Bar, InstrumentSpec

from ..aosema.engine import TrendLineEngine
from .config import Anchor, AosVwapConfig

__all__ = ["AosVwapEngine"]

NY = ZoneInfo("America/New_York")


def _period(bar: Bar, anchor: Anchor) -> tuple:
    """Kľúč obdobia ukotvenia: obchodný deň CME začína 18:00 New York."""
    d = (datetime.fromtimestamp(bar.time / 1000, tz=NY) + timedelta(hours=6)).date()
    if anchor is Anchor.DAY:
        return (d,)
    if anchor is Anchor.WEEK:
        return tuple(d.isocalendar()[:2])
    return (d.year, d.month)


class _Vwap:
    __slots__ = ("anchor", "key", "pv", "v", "value")

    def __init__(self, anchor: Anchor) -> None:
        self.anchor, self.key, self.pv, self.v, self.value = anchor, None, 0.0, 0.0, None

    def push(self, bar: Bar) -> bool:
        k = _period(bar, self.anchor)
        reset = self.key is not None and k != self.key
        if reset or self.key is None:
            self.pv = self.v = 0.0
        self.key = k
        src = (bar.high + bar.low + bar.close) / 3.0
        self.pv += src * bar.volume
        self.v += bar.volume
        self.value = self.pv / self.v if self.v > 0 else self.value
        return reset


class AosVwapEngine(TrendLineEngine):
    """AOS 004 VWAP Trend Pro 1.0."""

    PREFIX = "aosvwap"
    LINE_NAME = "VWAP"

    def __init__(self, cfg: AosVwapConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.w1 = _Vwap(Anchor(cfg.anchor1))
        self.w2 = _Vwap(Anchor(cfg.anchor2))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add("VWAP (obdobie ukotvenia)", max(1, 1440 // self.chart_tf_minutes))

    def _lines(self, bar: Bar):
        r1 = self.w1.push(bar)
        r2 = self.w2.push(bar)
        return self.w1.value, self.w2.value, r1, r2

    def _second_line_ok(self) -> bool:
        return Anchor(self.cfg.anchor1) is not Anchor(self.cfg.anchor2)
