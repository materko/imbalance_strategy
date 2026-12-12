"""Engine AOS 037 NQ ES Relative Strength Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import Hist

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosRelStrConfig

__all__ = ["AosRelStrEngine"]



class AosRelStrEngine(FrameEngine):
    """AOS 037 NQ ES Relative Strength Pro 1.0."""

    PREFIX = "aosrelstr"

    def __init__(self, cfg: AosRelStrConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.closes = Hist(int(cfg.n) + 2)
        self.refs = Hist(int(cfg.n) + 2)
        self.pd: float | None = None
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
        d = None if a is None or b is None else a - b
        pd_, self.pd = self.pd, d
        if d is None or pd_ is None:
            return False, False, ""
        m = float(self.cfg.m)
        return d > m and pd_ <= m and a > 0, d < -m and pd_ >= -m and a < 0, "relatívna sila proti referencii"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
