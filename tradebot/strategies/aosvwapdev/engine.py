"""Engine AOS 019 VWAP Deviation Mean Reversion Pro 1.0 — model; filtre, vstup, cieľ, stop, trailing a výstupy sú v `aosbbrev.range.RangeEngine`."""

from __future__ import annotations

import math

from ..aosdonchian.blocks import cme_day
from .config import VAnchor

from tradebot.core.types import Bar, InstrumentSpec

from ..aosbbrev.range import Model, RangeEngine
from .config import AosVwapDevConfig

__all__ = ["AosVwapDevEngine"]



class AosVwapDevEngine(RangeEngine):
    """AOS 019 VWAP Deviation Mean Reversion Pro 1.0."""

    PREFIX = "aosvwapdev"

    def __init__(self, cfg: AosVwapDevConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.key = None
        self.sv = self.sp = self.sp2 = 0.0
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _model(self, bar: Bar, idx: int, atr: float | None, prev_atr: float | None) -> Model:
        cfg = self.cfg
        day = cme_day(bar)
        key = day if VAnchor(cfg.anchor) is VAnchor.D else day.isocalendar()[:2]
        reset = key != self.key                                # Pine timeframe.change(anchor) or barstate.isfirst
        self.key = key
        if reset:
            self.sv = self.sp = self.sp2 = 0.0
        src = (bar.high + bar.low + bar.close) / 3
        self.sv += bar.volume
        self.sp += bar.volume * src
        self.sp2 += bar.volume * src * src
        if self.sv <= 0:
            return Model()
        mid = self.sp / self.sv
        dev = math.sqrt(max(0.0, self.sp2 / self.sv - mid * mid))
        up, lo = mid + float(cfg.k) * dev, mid - float(cfg.k) * dev
        long_sig = not reset and bar.low < lo and bar.close > lo and bar.close < mid
        short_sig = not reset and bar.high > up and bar.close < up and bar.close > mid
        sl = mid - float(cfg.sk) * dev if long_sig else mid + float(cfg.sk) * dev
        return Model(long_sig, short_sig, mid, up, lo, sl, why="návrat z odchýlky VWAP")
