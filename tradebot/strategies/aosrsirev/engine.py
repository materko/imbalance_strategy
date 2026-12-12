"""Engine AOS 018 RSI Mean Reversion Pro 1.0 — model; filtre, vstup, cieľ, stop, trailing a výstupy sú v `aosbbrev.range.RangeEngine`."""

from __future__ import annotations

from ..aosdonchian.blocks import Rsi

from tradebot.core.types import Bar, InstrumentSpec

from ..aosbbrev.range import Model, RangeEngine
from .config import AosRsiRevConfig

__all__ = ["AosRsiRevEngine"]



class AosRsiRevEngine(RangeEngine):
    """AOS 018 RSI Mean Reversion Pro 1.0."""

    PREFIX = "aosrsirev"

    def __init__(self, cfg: AosRsiRevConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.rsi = Rsi(int(cfg.n))
        self.pr: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _model(self, bar: Bar, idx: int, atr: float | None, prev_atr: float | None) -> Model:
        cfg = self.cfg
        pr, r = self.pr, self.rsi.push(bar.close)
        self.pr = r
        if r is None or pr is None:
            return Model()
        lo, hi, ex = float(cfg.lowR), float(cfg.highR), float(cfg.exitR)
        return Model(r > lo and pr <= lo, r < hi and pr >= hi, exit_long=r >= (hi if cfg.farExit else ex),
                     exit_short=r <= (lo if cfg.farExit else ex), why="RSI z extrému")
