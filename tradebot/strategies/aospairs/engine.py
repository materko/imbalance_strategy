"""Engine AOS 040 Pairs Spread Signal Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import Hist

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosPairsConfig

__all__ = ["AosPairsEngine"]



class AosPairsEngine(FrameEngine):
    """AOS 040 Pairs Spread Signal Pro 1.0."""

    PREFIX = "aospairs"

    def __init__(self, cfg: AosPairsConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.closes = Hist(int(cfg.n) + 2)
        self.refs = Hist(int(cfg.n) + 2)
        self.ratios = Hist(int(cfg.n))
        self.pz: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"ROC {self.cfg.n}", int(self.cfg.n) + 3)

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        import math

        n = int(self.cfg.n)
        self.closes.push(bar.close)
        self.refs.push(self.ref)
        r0 = self.refs[0]
        self.ratios.push(math.log(bar.close / r0) if r0 and r0 > 0 and bar.close > 0 else None)
        q = list(self.ratios.q)
        z = None
        if len(q) == n and None not in q:
            mu = sum(q) / n
            sd = math.sqrt(max(0.0, sum(x * x for x in q) / n - mu * mu))
            z = (q[-1] - mu) / sd if sd > 0 else None
        pz, self.pz = self.pz, z
        if z is None or pz is None:
            return False, False, ""
        m = float(self.cfg.m)
        return z > -m and pz <= -m, z < m and pz >= m, "spread k referencii z extrému"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
