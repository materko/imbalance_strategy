"""Engine AOS 025 Double Top Bottom Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from ..divergence.ta import Pivots
from ..aossupertrend.trend import Atr
from ..aosdonchian.blocks import Hist

from tradebot.core.types import Bar, InstrumentSpec

from ..aosdonchian.frame import FrameEngine
from .config import AosDoubleTopConfig

__all__ = ["AosDoubleTopEngine"]



class AosDoubleTopEngine(FrameEngine):
    """AOS 025 Double Top Bottom Pro 1.0."""

    PREFIX = "aosdoubletop"

    def __init__(self, cfg: AosDoubleTopConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.piv = Pivots(int(cfg.k))
        self.atr = Atr(14)
        self.closes = Hist(int(cfg.k) + 1)
        self.pl = self.ph = None
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        pass

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        atr = self.atr.push(bar)
        self.closes.push(bar.close)
        ph, pl = self.piv.push(bar.high, bar.low, bar.time)
        ck = self.closes[int(cfg.k)]
        tol = None if atr is None else float(cfg.tol) * atr
        long_sig = short_sig = False
        if pl is not None:
            long_sig = self.pl is not None and tol is not None and ck is not None and abs(pl[1] - self.pl) <= tol and bar.close > ck
            self.pl = pl[1]
        if ph is not None:
            short_sig = self.ph is not None and tol is not None and ck is not None and abs(ph[1] - self.ph) <= tol and bar.close < ck
            self.ph = ph[1]
        return long_sig, short_sig, "dvojité dno / vrchol"

    def _lines(self) -> tuple[float | None, ...]:
        return ()
