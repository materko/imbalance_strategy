"""Engine AOS 009 Volatility Squeeze Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

import math

from tradebot.core.ma import EMA, RMA
from tradebot.core.warmup import ema_bars

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosSqueezeConfig

__all__ = ["AosSqueezeEngine"]



class AosSqueezeEngine(FrameEngine):
    """AOS 009 Volatility Squeeze Pro 1.0."""

    PREFIX = "aossqueeze"

    def __init__(self, cfg: AosSqueezeConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.closes = Rolling(int(cfg.n))
        self.kc = EMA(int(cfg.n))
        self.tr = RMA(int(cfg.n))
        self.last_close: float | None = None
        self.age: int | None = None
        self.upper: float | None = None
        self.lower: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"BB/KC {self.cfg.n}", ema_bars(int(self.cfg.n)))

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        pc, pu, pl = self.last_close, self.upper, self.lower
        tr = bar.high - bar.low if pc is None else max(bar.high - bar.low, abs(bar.high - pc), abs(bar.low - pc))
        self.last_close = bar.close
        self.closes.push(bar.close)
        kc, kr = self.kc.push(bar.close), self.tr.push(tr)
        if not self.closes.full or kc is None or kr is None:
            self.upper = self.lower = None
            return False, False, ""
        q = self.closes.q
        basis = sum(q) / len(q)
        dev = math.sqrt(max(0.0, sum(x * x for x in q) / len(q) - basis * basis)) * float(cfg.bbMult)  # ta.stdev (populačná)
        self.upper, self.lower = basis + dev, basis - dev
        kr *= float(cfg.kcMult)
        sq = self.upper < kc + kr and self.lower > kc - kr
        self.age = 0 if sq else (None if self.age is None else self.age + 1)
        recent = self.age is not None and self.age <= int(cfg.window) and not sq
        if not recent or pc is None or pu is None:
            return False, False, ""
        long_sig = bar.close > self.upper and pc <= pu
        short_sig = bar.close < self.lower and pc >= pl
        return long_sig, short_sig, "prerazenie po squeeze"

    def _lines(self) -> tuple[float | None, ...]:
        return self.upper, self.lower
