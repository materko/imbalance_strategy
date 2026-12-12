"""Engine AOS 035 Overnight Drift Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from tradebot.core.ma import EMA

from ..aosdonchian.blocks import NEW_YORK, in_window

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosOvernightConfig

__all__ = ["AosOvernightEngine"]



class AosOvernightEngine(FrameEngine):
    """AOS 035 Overnight Drift Pro 1.0."""

    PREFIX = "aosovernight"

    def __init__(self, cfg: AosOvernightConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ema = EMA(int(cfg.n))
        self.prev_x = False
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        e = self.ema.push(bar.close)
        x = in_window(bar, NEW_YORK, int(self.cfg.winStart), int(self.cfg.winEnd))
        first, self.prev_x = x and not self.prev_x, x
        if not first or e is None:
            return False, False, ""
        return bar.close > e, bar.close < e, "nočný drift"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
