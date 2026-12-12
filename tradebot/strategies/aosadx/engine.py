"""Engine AOS 014 ADX DMI Trend Pro 1.0 — signál; filtre, vstup, stop, trailing a výstup pri strate trendu sú v `aossupertrend.trend.TrendEngine`."""

from __future__ import annotations

from tradebot.core.warmup import rma_bars

from ..aossupertrend.trend import Dmi

from tradebot.core.types import Bar, InstrumentSpec

from ..aossupertrend.trend import TrendEngine
from .config import AosAdxConfig

__all__ = ["AosAdxEngine"]



class AosAdxEngine(TrendEngine):
    """AOS 014 ADX DMI Trend Pro 1.0."""

    PREFIX = "aosadx"

    def __init__(self, cfg: AosAdxConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.dmi = Dmi(int(cfg.diLen), int(cfg.adxLen))
        self.prev: tuple = (None, None, None)
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"ADX {self.cfg.diLen}/{self.cfg.adxLen}", rma_bars(int(self.cfg.diLen)) + rma_bars(int(self.cfg.adxLen)))

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        pp, pm, pa = self.prev
        p, m, adx = self.dmi.push(bar)
        self.prev = (p, m, adx)
        if p is None or m is None or adx is None or pp is None or pm is None:
            return False, False, ""
        strong = adx >= float(cfg.threshold) and (not cfg.rising or (pa is not None and adx > pa))
        return strong and p > m and pp <= pm, strong and p < m and pp >= pm, "cross DMI pri silnom ADX"

    def _lines(self) -> tuple[float | None, ...]:
        return ()

    def _native(self, d: int) -> float | None:
        return None

    def _trend_lost(self, d: int) -> bool:
        p, m, _ = self.prev
        if p is None or m is None:
            return False
        return p < m if d == 1 else m < p
