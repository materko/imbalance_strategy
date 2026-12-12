"""Engine AOS 013 Triple EMA Trend Pro 1.0 — signál; filtre, vstup, stop, trailing a výstup pri strate trendu sú v `aossupertrend.trend.TrendEngine`."""

from __future__ import annotations

from tradebot.core.ma import EMA
from tradebot.core.warmup import ema_bars

from tradebot.core.types import Bar, InstrumentSpec

from ..aossupertrend.trend import TrendEngine
from .config import AosTripleConfig

__all__ = ["AosTripleEngine"]



class AosTripleEngine(TrendEngine):
    """AOS 013 Triple EMA Trend Pro 1.0."""

    PREFIX = "aostriple"

    def __init__(self, cfg: AosTripleConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.fast, self.mid, self.slow = EMA(int(cfg.fastLen)), EMA(int(cfg.midLen)), EMA(int(cfg.slowLen))
        self.prev_up = self.prev_dn = False
        self.v: tuple = (None, None, None)
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"EMA {self.cfg.slowLen}", ema_bars(max(int(self.cfg.slowLen), int(self.cfg.midLen), int(self.cfg.fastLen))))

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        f, m, s = self.fast.push(bar.close), self.mid.push(bar.close), self.slow.push(bar.close)
        self.v = (f, m, s)
        pu, pdn = self.prev_up, self.prev_dn
        if f is None or m is None or s is None:
            self.prev_up = self.prev_dn = False
            return False, False, ""
        up, dn = f > m > s, f < m < s
        self.prev_up, self.prev_dn = up, dn
        bull, bear = bar.close > bar.open, bar.close < bar.open
        long_sig = up and ((cfg.a and not pu) or (cfg.b and bar.low <= f and bar.close > f and bull)
                           or (cfg.c and bar.low <= m and bar.close > m and bull))
        short_sig = dn and ((cfg.a and not pdn) or (cfg.b and bar.high >= f and bar.close < f and bear)
                            or (cfg.c and bar.high >= m and bar.close < m and bear))
        return long_sig, short_sig, "trojitá EMA"

    def _lines(self) -> tuple[float | None, ...]:
        return self.v

    def _native(self, d: int) -> float | None:
        return self.v[1]

    def _trend_lost(self, d: int) -> bool:
        f, m, s = self.v
        if f is None or m is None or s is None:
            return False
        return not (f > m > s) if d == 1 else not (f < m < s)
