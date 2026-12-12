"""Engine AOS Average Price Trend Pro 1.0 — signál; filtre, vstup, stop a trailing sú v `aosdonchian.frame.FrameEngine`."""

from __future__ import annotations

from collections import deque

from tradebot.core.ma import EMA, RMA, SMA
from tradebot.core.types import Bar, InstrumentSpec
from tradebot.core.warmup import ema_bars, rma_bars, sma_bars

from ..aosdonchian.frame import FrameEngine, _val
from .config import AosAptConfig, MaKind, Source

__all__ = ["AosAptEngine", "WMA"]


class WMA:
    """Pine `ta.wma`: váhy 1..n, najnovšia hodnota najťažšia."""

    __slots__ = ("n", "q")

    def __init__(self, n: int) -> None:
        self.n = max(1, int(n))
        self.q: deque = deque(maxlen=self.n)

    def push(self, v: float) -> float | None:
        self.q.append(v)
        if len(self.q) < self.n:
            return None
        return sum(w * x for w, x in enumerate(self.q, 1)) / (self.n * (self.n + 1) / 2)


_MA = {MaKind.SMA.value: (SMA, sma_bars), MaKind.EMA.value: (EMA, ema_bars), MaKind.WMA.value: (WMA, sma_bars),
       MaKind.RMA.value: (RMA, rma_bars)}


def _price(bar: Bar, src: str) -> float:
    if src == Source.HLC3.value:
        return (bar.high + bar.low + bar.close) / 3
    if src == Source.HL2.value:
        return (bar.high + bar.low) / 2
    if src == Source.CLOSE.value:
        return bar.close
    return (bar.open + bar.high + bar.low + bar.close) / 4


class AosAptEngine(FrameEngine):
    """AOS Average Price Trend Pro 1.0."""

    PREFIX = "aosapt"

    def __init__(self, cfg: AosAptConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ma = _MA[_val(cfg.kind)][0](int(cfg.len))
        self.aps: deque = deque(maxlen=int(cfg.slopeLen) + 1)
        self.ap: float | None = None
        self.prev: tuple[float, float] | None = None          # (close, ap) predošlej sviečky
        self.atr_prev: float | None = None                     # Pine `atr[1]`
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"{_val(self.cfg.kind)} {self.cfg.len}", _MA[_val(self.cfg.kind)][1](int(self.cfg.len)) + int(self.cfg.slopeLen))

    def _signals(self, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        ap = self.ap = self.ma.push(_price(bar, _val(cfg.src)))
        atr_prev, self.atr_prev = self.atr_prev, (self.history.atr or None)
        prev, self.prev = self.prev, ((bar.close, ap) if ap is not None else None)
        if ap is None:
            self.aps.clear()
            return False, False, ""
        self.aps.append(ap)
        if prev is None:
            return False, False, ""
        pc, pap = prev
        cross_l = bar.close > ap and pc <= pap
        cross_s = bar.close < ap and pc >= pap
        bull, bear = bar.close > bar.open, bar.close < bar.open
        pull_l = pc > pap and bar.low <= ap and bar.close > ap and bull
        pull_s = pc < pap and bar.high >= ap and bar.close < ap and bear
        span = bar.high - bar.low
        mom = (span > 0 and abs(bar.close - bar.open) / span * 100 >= float(cfg.bodyMin)
               and atr_prev is not None and span >= atr_prev * float(cfg.atrMult))
        sig_l = (cfg.a and cross_l) or (cfg.b and pull_l) or (cfg.c and cross_l and mom and bull)
        sig_s = (cfg.a and cross_s) or (cfg.b and pull_s) or (cfg.c and cross_s and mom and bear)
        if cfg.slopeFilter:
            old = self.aps[0] if len(self.aps) == self.aps.maxlen else None
            sig_l = sig_l and old is not None and ap > old
            sig_s = sig_s and old is not None and ap < old
        models = "".join(m for m, on in zip("ABC", (cfg.a and (cross_l or cross_s), cfg.b and (pull_l or pull_s),
                                                     cfg.c and mom and (cross_l or cross_s))) if on)
        return bool(sig_l), bool(sig_s), f"{_val(cfg.kind)} {cfg.len} model {models}"

    def _lines(self) -> tuple[float | None, ...]:
        return (self.ap,)
