"""Engine AOS 022 RSI Divergence Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..divergence.ta import Pivots
from ..aosdonchian.blocks import Hist, Rsi

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosRsiDivConfig

__all__ = ["AosRsiDivEngine"]



class AosRsiDivEngine(FrameEngine):
    """AOS 022 RSI Divergence Pro 1.0."""

    PREFIX = "aosrsidiv"

    def __init__(self, cfg: AosRsiDivConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.rsi = Rsi(int(cfg.n))
        self.osc = Hist(int(cfg.k) + 1)
        self.piv = Pivots(int(cfg.k))
        self.pl = self.ph = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        val = self.rsi.push(bar.close)
        self.osc.push(val)
        ph, pl = self.piv.push(bar.high, bar.low, bar.time)
        k = int(cfg.k)
        ok = self.osc[k]
        long_sig = short_sig = False
        if pl is not None:
            long_sig = self.pl is not None and ok is not None and self.pl[1] is not None and pl[1] < self.pl[0] and ok > self.pl[1]
            self.pl = (pl[1], ok)
        if ph is not None:
            short_sig = self.ph is not None and ok is not None and self.ph[1] is not None and ph[1] > self.ph[0] and ok < self.ph[1]
            self.ph = (ph[1], ok)
        return long_sig, short_sig, "RSI divergencia"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
