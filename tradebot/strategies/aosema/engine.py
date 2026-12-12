"""Engine AOS 003 EMA Trend Pro 1.1 (a spoločný základ AOS 004 VWAP Trend Pro 1.0).

Na každom uzavretom bare (Pine `process_orders_on_close`, vstup trhom na zavretí → u nás na otvorení ďalšieho baru):

  1. čiara 1 a 2 (EMA `len` / `len2`, pri VWAP ukotvené VWAP), ATR `atrLen`, pivoty `pivotLen`,
  2. modely A–D presne ako Pine (`la/lb/lc/ld`), retest čaká `retestBars` barov po crosse,
  3. signál: `mode` ANY = aspoň jeden zapnutý model, ALL = všetky; long aj short naraz = nič,
  4. vstup len bez pozície, v okne `sessStartHHMM`–`sessEndHHMM` (Bratislava, čas otvorenia baru) a nie na bare,
     na ktorom sa obchod zavrel (Pine `not closed`),
  5. riziko: ATR × `atrMult`, pevne `fixedSL` bodov, alebo k poslednému pivotu (ak je na správnej strane, inak ATR);
     zaokrúhlené nahor na tick; cieľ `rr` R (`useTP`), inak bez cieľa,
  6. `opp` / `oppMA` zavrú pozíciu trhom pri opačnom prerazení čiary / crosse čiar.
"""

from __future__ import annotations

import math
from collections import deque
from datetime import datetime
from zoneinfo import ZoneInfo

from tradebot.core.drawing import DrawCommand, DrawLine
from tradebot.core.engine import EngineOutput
from tradebot.core.history import BarHistory
from tradebot.core.ma import EMA
from tradebot.core.orders import MarketContext
from tradebot.core.types import Bar, InstrumentSpec
from tradebot.core.warmup import Warmup, ema_bars

from ..divergence.ta import Pivots
from ..rqport import TradeDraw, close_all, market_entry
from .config import AosEmaConfig, Combine, SlMode
from .drawing import AOS_ENTRY, AOS_LINE

__all__ = ["AosEmaEngine", "TrendLineEngine"]

BRATISLAVA = ZoneInfo("Europe/Bratislava")
_LINE_EVERY = 2
_COLORS = ("#f59e0b", "#3b82f6")


class TrendLineEngine:
    """Spoločná logika modelov A–D nad dvoma čiarami; podtrieda dodá `_lines`."""

    PREFIX = "aos"
    LINE_NAME = "čiara"

    def __init__(self, cfg, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = max(1, int(chart_tf_minutes))
        self.step_ms = self.chart_tf_minutes * 60_000
        self.history = BarHistory(maxlen=4, atr_len=int(cfg.atrLen))
        self.pivots = Pivots(int(cfg.pivotLen))
        self.last_low: float | None = None
        self.last_high: float | None = None
        self.v1_hist: deque = deque(maxlen=int(cfg.slopeBars) + 1)
        self.prev: tuple | None = None          # (close, v1, v2) predošlého baru
        self.age = 0                            # Pine `ta.barssince(reset1)`
        self.pending_long: int | None = None
        self.pending_short: int | None = None
        self.prev_pos = 0.0
        self.draw = TradeDraw(self.step_ms)
        self._points: list[tuple[int, float] | None] = [None, None]
        self.warmup = Warmup(self.chart_tf_minutes).add(f"ATR {cfg.atrLen}", self.history.atr_warmup_bars)
        self._add_warmup()
        self.required_history = self.warmup.chart_bars

    # --- podtrieda ------------------------------------------------------------------------------------------------ #
    def _add_warmup(self) -> None:
        pass

    def _lines(self, bar: Bar) -> tuple[float | None, float | None, bool, bool]:
        """(čiara 1, čiara 2, reset1, reset2) po tomto bare."""
        raise NotImplementedError

    def _second_line_ok(self) -> bool:
        return True

    # --------------------------------------------------------------------------------------------------------------- #
    def _in_session(self, bar: Bar) -> bool:
        cfg = self.cfg
        if not cfg.useSession:
            return True
        t = datetime.fromtimestamp(bar.time / 1000, tz=BRATISLAVA)
        hm = t.hour * 100 + t.minute
        a, b = int(cfg.sessStartHHMM), int(cfg.sessEndHHMM)
        return a <= hm < b if a < b else (hm >= a or hm < b)

    def _draw_lines(self, out: EngineOutput, bar: Bar, idx: int, v1, v2) -> None:
        if not self.cfg.showLine or idx % _LINE_EVERY:
            return
        end = bar.time + self.step_ms
        for k, v in enumerate((v1, v2)):
            if v is None:
                continue
            prev = self._points[k]
            self._points[k] = (end, v)
            if prev is not None:
                out.drawings.append(DrawLine(AOS_LINE, prev[0], prev[1], end, v, _COLORS[k],
                                             obj_id=f"{self.PREFIX}.l{k}.{end}", text=f"{self.LINE_NAME} {k + 1}"))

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
        v1, v2, reset1, reset2 = self._lines(bar)
        self.age = 0 if reset1 else self.age + 1
        pos = ctx.position_size
        closed = self.prev_pos != 0.0 and pos == 0.0
        self.prev_pos = pos
        self.draw.tick(out, bar, pos)
        self._draw_lines(out, bar, idx, v1, v2)

        prev = self.prev
        old = self.v1_hist[0] if len(self.v1_hist) == self.v1_hist.maxlen else None
        self.v1_hist.append(v1)
        self.prev = (bar.close, v1, v2)
        if reset1:
            self.pending_long = self.pending_short = None
        if v1 is None or prev is None or prev[1] is None:
            return out
        pc, pv1, pv2 = prev
        valid1 = not reset1
        valid2 = valid1 and not reset2 and v2 is not None and pv2 is not None and self._second_line_ok()
        ld = valid2 and v1 > v2 and pv1 <= pv2
        sd = valid2 and v1 < v2 and pv1 >= pv2
        up = self.age >= int(cfg.slopeBars) and old is not None and v1 > old
        dn = self.age >= int(cfg.slopeBars) and old is not None and v1 < old
        cross_up = valid1 and bar.close > v1 and pc <= pv1
        cross_dn = valid1 and bar.close < v1 and pc >= pv1
        if cross_up:
            self.pending_long, self.pending_short = idx, None
        if cross_dn:
            self.pending_short, self.pending_long = idx, None
        if self.pending_long is not None and idx - self.pending_long > int(cfg.retestBars):
            self.pending_long = None
        if self.pending_short is not None and idx - self.pending_short > int(cfg.retestBars):
            self.pending_short = None
        bull, bear = bar.close > bar.open, bar.close < bar.open
        lb = valid1 and up and pc > pv1 and bar.low <= v1 and bar.close > v1 and bull
        sb = valid1 and dn and pc < pv1 and bar.high >= v1 and bar.close < v1 and bear
        lc = (valid1 and self.pending_long is not None and idx > self.pending_long and bar.low <= v1
              and bar.close > v1 and bull)
        sc = (valid1 and self.pending_short is not None and idx > self.pending_short and bar.high >= v1
              and bar.close < v1 and bear)
        if lc:
            self.pending_long = None
        if sc:
            self.pending_short = None
        lf = not cfg.lineFilter or (v2 is not None and v1 > v2)
        sf = not cfg.lineFilter or (v2 is not None and v1 < v2)
        n = sum((cfg.a, cfg.b, cfg.c, cfg.d))
        ln = sum((cfg.a and cross_up and lf, cfg.b and lb and lf, cfg.c and lc and lf, cfg.d and ld))
        sn = sum((cfg.a and cross_dn and sf, cfg.b and sb and sf, cfg.c and sc and sf, cfg.d and sd))
        anyone = Combine(cfg.mode) is Combine.ANY
        long_sig = n > 0 and (ln > 0 if anyone else ln == n)
        short_sig = n > 0 and (sn > 0 if anyone else sn == n)

        if pos != 0.0:
            if (cfg.opp and (cross_dn if pos > 0 else cross_up)) or (cfg.oppMA and (sd if pos > 0 else ld)):
                close_all(out, ctx, idx, "opačný signál")
            return out
        if closed or not atr or atr <= 0 or not self._in_session(bar):
            return out
        go_long = cfg.longOn and long_sig and not short_sig
        go_short = cfg.shortOn and short_sig and not long_sig
        if not (go_long or go_short):
            return out
        side = 1 if go_long else -1
        entry = bar.close
        mode = SlMode(cfg.slMode)
        swing = (entry - self.last_low) if go_long and self.last_low is not None else (
            (self.last_high - entry) if go_short and self.last_high is not None else None)
        if mode is SlMode.FIXED:
            raw = float(cfg.fixedSL)
        elif mode is SlMode.SWING and swing is not None and swing > 0:
            raw = swing
        else:
            raw = atr * float(cfg.atrMult)
        tick = self.inst.tick_size
        risk = max(tick, math.ceil(raw / tick - 1e-9) * tick)
        stop = entry - side * risk
        take = entry + side * risk * float(cfg.rr) if cfg.useTP else None
        models = "".join(m for m, on in zip("ABCD", ((cross_up, lb, lc, ld) if go_long else (cross_dn, sb, sc, sd)))
                         if on and getattr(cfg, m.lower()))
        why = f"{self.LINE_NAME} model {models}, stop {mode.value}, " + (f"cieľ {cfg.rr:g} R" if cfg.useTP else "bez cieľa")
        plan = market_entry(out, cfg, self.inst, bar, idx, self.PREFIX, go_long, stop, take, why)
        if plan:
            self.draw.start(out, bar, self.PREFIX, plan.entry, plan.stop_loss, plan.take_profit, AOS_ENTRY,
                            f"{models} {'▲' if go_long else '▼'}", go_long, show_tp=cfg.useTP)
        return out

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []


class AosEmaEngine(TrendLineEngine):
    """AOS 003 EMA Trend Pro 1.1."""

    PREFIX = "aosema"
    LINE_NAME = "EMA"

    def __init__(self, cfg: AosEmaConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.e1 = EMA(int(cfg.len))
        self.e2 = EMA(int(cfg.len2))
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        n = max(int(self.cfg.len), int(self.cfg.len2) if self.cfg.d or self.cfg.lineFilter or self.cfg.oppMA else 1)
        self.warmup.add(f"EMA {n}", ema_bars(n))

    def _lines(self, bar: Bar):
        return self.e1.push(bar.close), self.e2.push(bar.close), False, False

    def _second_line_ok(self) -> bool:
        return int(self.cfg.len) != int(self.cfg.len2)
