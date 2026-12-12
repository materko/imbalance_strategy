"""Engine AOS 002 RSI Momentum Pro 1.1.

Na každom uzavretom bare (Pine `barstate.isconfirmed`, vstup trhom na zavretí → u nás na otvorení ďalšieho baru):

  * **bez pozície** — RSI cez `mid` (long pod `upper`, short nad `lower`), v okne (`useSession`); stop ATR / pevný /
    swing, cieľ podľa `exitMode`,
  * **v pozícii** — najvyšší zisk v R zo zavretí (`peakR`); posun stopu na vstup (`beOn`) a uzamykanie zisku
    (`lockOn`) uťahujú stop (`aoscandle.trailing.CandleTrailing`, platí od ďalšej sviečky); RSI cieľ, RSI trailing,
    opačný signál a časový výstup zavrú pozíciu trhom.
"""

from __future__ import annotations

import math
from datetime import datetime
from zoneinfo import ZoneInfo

from tradebot.core.drawing import DrawCommand
from tradebot.core.engine import EngineOutput
from tradebot.core.history import BarHistory
from tradebot.core.ma import RMA
from tradebot.core.orders import MarketContext
from tradebot.core.types import Bar, InstrumentSpec
from tradebot.core.warmup import Warmup, rma_bars

from ..aoscandle.trailing import CandleTrailing, StopSeries
from ..aosema.drawing import AOS_ENTRY
from ..divergence.ta import Pivots
from ..rqport import TradeDraw, close_all, market_entry
from .config import AosRsiConfig, ExitMode, RsiSl

__all__ = ["AosRsiEngine"]

BRATISLAVA = ZoneInfo("Europe/Bratislava")
_TRAIL = (ExitMode.RSI_TRAIL, ExitMode.RSI_TRAIL_RR)
_RSI = (ExitMode.RSI_TARGET, ExitMode.RSI_TARGET_RR)
_RR = (ExitMode.RR, ExitMode.RSI_TARGET_RR, ExitMode.RSI_TRAIL_RR)


class AosRsiEngine:
    """AOS 002 RSI Momentum Pro 1.1."""

    def __init__(self, cfg: AosRsiConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = max(1, int(chart_tf_minutes))
        self.step_ms = self.chart_tf_minutes * 60_000
        self.history = BarHistory(maxlen=4, atr_len=int(cfg.atrLen))
        self.up = RMA(int(cfg.len))
        self.down = RMA(int(cfg.len))
        self.prev_src: float | None = None
        self.prev_rsi: float | None = None
        self.pivots = Pivots(int(cfg.swingLen))
        self.last_low: float | None = None
        self.last_high: float | None = None
        self.draw = TradeDraw(self.step_ms)
        self.warmup = (Warmup(self.chart_tf_minutes).add(f"RSI {cfg.len}", rma_bars(int(cfg.len)))
                       .add(f"ATR {cfg.atrLen}", self.history.atr_warmup_bars))
        self.required_history = self.warmup.chart_bars
        self._reset_trade()

    def _reset_trade(self) -> None:
        self.entry_idx: int | None = None
        self.ep = self.risk = 0.0
        self.stop: float | None = None
        self.series: StopSeries | None = None
        self.peak_r = 0.0
        self.armed = False
        self.extreme = 0.0

    def _rsi(self, close: float) -> float | None:
        if self.prev_src is None:
            self.prev_src = close
            return None
        ch = close - self.prev_src
        self.prev_src = close
        up = self.up.push(max(ch, 0.0))
        dn = self.down.push(-min(ch, 0.0))
        if up is None or dn is None:
            return None
        return 100.0 if dn == 0 else 0.0 if up == 0 else 100.0 - 100.0 / (1.0 + up / dn)

    def _in_session(self, bar: Bar) -> bool:
        cfg = self.cfg
        if not cfg.useSession:
            return True
        t = datetime.fromtimestamp(bar.time / 1000, tz=BRATISLAVA)
        hm = t.hour * 100 + t.minute
        a, b = int(cfg.sessStartHHMM), int(cfg.sessEndHHMM)
        return a <= hm < b if a < b else (hm >= a or hm < b)

    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ctx = ctx or MarketContext(in_trade_window=True)
        out = EngineOutput()
        cfg = self.cfg
        self.history.append(bar)
        idx = self.history.bar_index
        atr = self.history.atr
        ph, pl = self.pivots.push(bar.high, bar.low, bar.time)
        if ph is not None:
            self.last_high = ph[1]
        if pl is not None:
            self.last_low = pl[1]
        rsi = self._rsi(bar.close)
        prev_rsi, self.prev_rsi = self.prev_rsi, rsi
        pos = ctx.position_size
        self.draw.tick(out, bar, pos)
        if rsi is None or prev_rsi is None:
            return out
        long_sig = prev_rsi <= cfg.mid < rsi
        short_sig = prev_rsi >= cfg.mid > rsi
        ex = ExitMode(cfg.exitMode)

        if pos != 0.0:
            if self.entry_idx is None or idx <= self.entry_idx:
                return out
            is_long = pos > 0
            d = 1.0 if is_long else -1.0
            tick = self.inst.tick_size
            if self.risk > 0:
                self.peak_r = max(self.peak_r, d * (bar.close - self.ep) / self.risk)
                new = self.stop
                if cfg.beOn and self.peak_r >= cfg.beAt:
                    c = self.ep + d * int(cfg.beTicks) * tick
                    new = max(new, c) if is_long else min(new, c)
                if cfg.lockOn and self.peak_r >= cfg.lockAt:
                    locked = min(cfg.lockFirst + math.floor((self.peak_r - cfg.lockAt) / cfg.lockStep) * cfg.lockStep,
                                 self.peak_r - cfg.lockStep * 0.01)
                    c = self.ep + d * locked * self.risk
                    new = max(new, c) if is_long else min(new, c)
                new = self.inst.round_price(new)
                if new != self.stop:
                    self.stop = new
                    if self.series is not None:
                        self.series.add(bar.time + self.step_ms, new)
            reached = rsi >= cfg.upper if is_long else rsi <= cfg.lower
            if ex in _TRAIL:
                if not self.armed and reached:
                    self.armed, self.extreme = True, rsi
                if self.armed:
                    self.extreme = max(self.extreme, rsi) if is_long else min(self.extreme, rsi)
            trail_exit = ex in _TRAIL and self.armed and (rsi <= self.extreme - cfg.trailGap if is_long
                                                         else rsi >= self.extreme + cfg.trailGap)
            opposite = cfg.opp and (short_sig if is_long else long_sig)
            timed = cfg.timeOn and idx - self.entry_idx >= int(cfg.timeBars)
            if (ex in _RSI and reached) or trail_exit or opposite or timed:
                why = "RSI trailing" if trail_exit else "RSI cieľ" if ex in _RSI and reached else (
                    "opačný signál" if opposite else "časový výstup")
                close_all(out, ctx, idx, why)
            return out

        self._reset_trade()
        if not self._in_session(bar) or not atr or atr <= 0:
            return out
        go_long = cfg.allowL and long_sig and rsi < cfg.upper
        go_short = cfg.allowS and short_sig and rsi > cfg.lower
        if not (go_long or go_short):
            return out
        d = 1.0 if go_long else -1.0
        sl = RsiSl(cfg.slMode)
        swing = (bar.close - self.last_low) if go_long and self.last_low is not None else (
            (self.last_high - bar.close) if go_short and self.last_high is not None else None)
        if sl is RsiSl.FIXED:
            raw = float(cfg.slPts)
        elif sl is RsiSl.SWING and swing is not None and swing > 0:
            raw = swing + self.inst.tick_size
        else:
            raw = atr * float(cfg.atrMult)
        risk = max(self.inst.tick_size, self.inst.round_price(raw))
        stop = bar.close - d * risk
        if ex in _RR:
            take = bar.close + d * max(self.inst.tick_size, risk * float(cfg.rr))
        elif ex is ExitMode.ATR:
            take = bar.close + d * max(self.inst.tick_size, atr * float(cfg.tpAtr))
        else:
            take = None
        series = StopSeries()
        plan = market_entry(out, cfg, self.inst, bar, idx, "aosrsi", go_long, stop, take,
                            f"RSI cez {cfg.mid:g}, stop {sl.value}, výstup {ex.value}",
                            trailing=CandleTrailing.following(series))
        if plan:
            self.entry_idx, self.ep, self.risk = idx, plan.entry, plan.sl_distance
            self.stop, self.series = plan.stop_loss, series
            self.draw.start(out, bar, "aosrsi", plan.entry, plan.stop_loss, plan.take_profit, AOS_ENTRY,
                            "RSI ▲" if go_long else "RSI ▼", go_long, show_tp=take is not None)
        return out

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []
