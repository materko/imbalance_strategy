"""Engine AOS 061 Volatility ORB Research 1.0 — signál; vstup, výstup časom a riziko sú v `aosfirsthalf.research.ResearchEngine`."""

from __future__ import annotations

import math

from ..aosdonchian.blocks import NEW_YORK, cme_day

from tradebot.core.types import Bar, InstrumentSpec

from ..aosfirsthalf.research import ResearchEngine
from .config import AosVolOrbConfig

__all__ = ["AosVolOrbEngine"]



class AosVolOrbEngine(ResearchEngine):
    """AOS 061 Volatility ORB Research 1.0."""

    PREFIX = "aosvolorb"

    def __init__(self, cfg: AosVolOrbConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.dkey = None
        self.dclose: float | None = None
        self.closes: list[float] = []
        self.sigmas: list[float] = []
        self.sigma: float | None = None
        self.rank: float | None = None
        self.opening: float | None = None
        self.opening_day = None
        self.traded_day = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add("denná σ 20", 30 * 24 * 60 // self.chart_tf_minutes)

    def _signal(self, bar: Bar, m: int, day, pos: float) -> tuple[bool, bool, bool, str]:
        from datetime import datetime

        cfg = self.cfg
        key = cme_day(bar)
        if self.dkey is not None and key != self.dkey and self.dclose is not None:   # deň skončil: denný close
            self.closes.append(self.dclose)
            n = int(cfg.len)
            if len(self.closes) > n:
                r = [math.log(b / a) for a, b in zip(self.closes[-n - 1:-1], self.closes[-n:])]
                mu = sum(r) / n
                sg = math.sqrt(max(0.0, sum(x * x for x in r) / n - mu * mu))
                prev = self.sigmas[-100:]
                self.rank = 100.0 * sum(1 for x in prev if x <= sg) / len(prev) if prev else None
                self.sigmas.append(sg)
                self.sigma = sg                      # Pine ta.stdev(...)[1] s lookahead_on = včerajšia hodnota
        self.dkey, self.dclose = key, bar.close
        t = datetime.fromtimestamp(bar.time / 1000, tz=NEW_YORK)
        if t.hour * 60 + t.minute == 570:
            self.opening, self.opening_day = bar.open, day
        exit_time = m >= 960 or m <= 570
        if self.opening is None or self.sigma is None or self.opening_day != day:
            self.levels = ()
            return False, False, exit_time, ""
        up = self.opening * math.exp(float(cfg.k) * self.sigma)
        lo = self.opening * math.exp(-float(cfg.k) * self.sigma)
        self.levels = (up, lo)
        valid = self.traded_day != day and 570 < m < 960 and (not cfg.filter or (self.rank is not None and self.rank >= float(cfg.pct)))
        return valid and bar.close > up, valid and bar.close < lo, exit_time, "prerazenie prahu volatility od otvorenia"

    def _entered(self, day) -> None:
        self.traded_day = day
