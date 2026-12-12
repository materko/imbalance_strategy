"""Engine AOS 006 Momentum Candle Trailing Pro 1.0 — signál silnej sviečky; vstup, stop a sviečkový trailing
sú v `aoscandle.engine.CandleTrailEngine`."""

from __future__ import annotations

from tradebot.core.engine import EngineOutput
from tradebot.core.types import Bar, InstrumentSpec

from ..aoscandle.engine import CandleTrailEngine
from .config import AosMomentumConfig

__all__ = ["AosMomentumEngine"]


class AosMomentumEngine(CandleTrailEngine):
    """AOS 006 Momentum Candle Trailing Pro 1.0."""

    PREFIX = "aosmom"

    def __init__(self, cfg: AosMomentumConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.prev_atr: float | None = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"ATR {self.cfg.atrLen}", self.history.atr_warmup_bars)

    def _signals(self, out: EngineOutput, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        prev_atr, self.prev_atr = self.prev_atr, (self.history.atr or None)
        rng = bar.high - bar.low
        if rng <= 0:
            return False, False, ""
        body = abs(bar.close - bar.open)
        body_ok = not cfg.useBody or body / rng * 100 >= float(cfg.bodyMin)
        atr_ok = not cfg.useATR or (prev_atr is not None and rng >= prev_atr * float(cfg.atrMult))
        long_close = not cfg.useClose or (bar.high - bar.close) / rng * 100 <= float(cfg.closePct)
        short_close = not cfg.useClose or (bar.close - bar.low) / rng * 100 <= float(cfg.closePct)
        long_sig = bar.close > bar.open and body_ok and atr_ok and long_close
        short_sig = bar.close < bar.open and body_ok and atr_ok and short_close
        return long_sig, short_sig, "momentum sviečka"
