"""Engine AOS 043 NR7 Breakout Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..aosdonchian.frame import Rolling

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosNr7Config

__all__ = ["AosNr7Engine"]



class AosNr7Engine(FrameEngine):
    """AOS 043 NR7 Breakout Pro 1.0."""

    PREFIX = "aosnr7"

    def __init__(self, cfg: AosNr7Config, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.r = Rolling(int(cfg.n))
        self.prev = None
        self.prev_nr = False
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        self.r.push(bar.high - bar.low)
        nr = self.r.full and bar.high - bar.low == min(self.r.q)
        p, pnr = self.prev, self.prev_nr
        self.prev, self.prev_nr = bar, nr
        if p is None or not pnr:
            return False, False, ""
        return bar.close > p.high, bar.close < p.low, f"prerazenie NR{self.cfg.n}"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
