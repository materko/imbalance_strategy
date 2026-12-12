"""Engine AOS 021 ZScore Mean Reversion Pro 1.0 — model; filtre, vstup, cieľ, stop, trailing a výstupy sú v `aosbbrev.range.RangeEngine`."""

from __future__ import annotations

import math

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosbbrev.range import Model, RangeEngine
from .config import AosZScoreConfig

__all__ = ["AosZScoreEngine"]



class AosZScoreEngine(RangeEngine):
    """AOS 021 ZScore Mean Reversion Pro 1.0."""

    PREFIX = "aoszscore"

    def __init__(self, cfg: AosZScoreConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.closes = Rolling(int(cfg.n))
        self.pz: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _model(self, bar: Bar, idx: int, atr: float | None, prev_atr: float | None) -> Model:
        cfg = self.cfg
        self.closes.push(bar.close)
        pz, self.pz = self.pz, None
        if not self.closes.full:
            return Model()
        q = self.closes.q
        mid = sum(q) / len(q)
        dev = math.sqrt(max(0.0, sum(x * x for x in q) / len(q) - mid * mid))
        if dev <= 0:
            return Model()
        z = self.pz = (bar.close - mid) / dev
        k, zk, ze = float(cfg.k), float(cfg.zk), float(cfg.ze)
        long_sig = pz is not None and z > -k and pz <= -k and z < -ze
        short_sig = pz is not None and z < k and pz >= k and z > ze
        return Model(long_sig, short_sig, mid, mid + k * dev, mid - k * dev,
                     mid - zk * dev if long_sig else mid + zk * dev, z >= -ze, z <= ze, "Z-score z extrému")
