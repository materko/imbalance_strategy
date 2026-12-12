"""Engine AOS 041 Correlation Divergence Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import Hist

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosCorrDivConfig

__all__ = ["AosCorrDivEngine"]



class AosCorrDivEngine(FrameEngine):
    """AOS 041 Correlation Divergence Pro 1.0."""

    PREFIX = "aoscorrdiv"

    def __init__(self, cfg: AosCorrDivConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.closes = Hist(int(cfg.n) + 2)
        self.refs = Hist(int(cfg.n) + 2)
        self.dc = Hist(int(cfg.n))
        self.dr = Hist(int(cfg.n))
        self.pcorr: float | None = None
        self.pb: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"ROC {self.cfg.n}", int(self.cfg.n) + 3)

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        n = int(self.cfg.n)
        self.closes.push(bar.close)
        self.refs.push(self.ref)
        c0, cn, r0, rn = self.closes[0], self.closes[n], self.refs[0], self.refs[n]
        a = 100 * (c0 - cn) / cn if cn else None
        b = 100 * (r0 - rn) / rn if r0 is not None and rn else None
        import math

        c1, r1 = self.closes[1], self.refs[1]
        self.dc.push(None if c1 is None else bar.close - c1)
        self.dr.push(None if r0 is None or r1 is None else r0 - r1)
        xs, ys = list(self.dc.q), list(self.dr.q)
        corr = None
        if len(xs) == n and None not in xs and None not in ys:
            mx, my = sum(xs) / n, sum(ys) / n
            sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
            sxx, syy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
            corr = sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else None
        pc, self.pcorr = self.pcorr, corr
        pb, self.pb = self.pb, b
        if pc is None or a is None or b is None or pb is None or pc <= float(self.cfg.m):
            return False, False, ""
        return a < 0 and b > 0 and pb <= 0, a > 0 and b < 0 and pb >= 0, "divergencia korelovaných trhov"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
