"""Engine NY RANGE 1.0 (Pine „NY Channel Breakout“) — prieraz kanála z pivotov po otvorení New Yorku.

Poradie krokov na každom uzavretom bare (čas = otvorenie baru v New Yorku), ako v Pine:

  1. **okno** `open` ≤ t < `end`; prvý bar okna = nový deň: vynulovať obchody dňa, max. objem okna a kanál,
  2. **pivoty** — `ta.pivothigh / pivotlow(pivLen, pivLen)`: bar `pivLen` späť má high vyšší ako všetky
     `pivLen` vľavo a aspoň taký ako `pivLen` vpravo (pri rovnosti vyhráva ľavý); v okne, s pivotom od open
     a po poslednom resete posunie dvojicu bodov kanála,
  3. **kanál** — čiary cez posledné dva pivot high / low premietnuté na aktuálny bar; platí, keď je horná nad
     dolnou a posledný bod nie je starší než `maxAge`,
  4. **prieraz** — zavretie nad hornou čiarou, keď predošlé zavretie bolo pod (alebo na) jej predošlej hodnote
     (a zrkadlovo dole), objem podľa `volMode`, smer podľa `dirMode`, bez pozície, menej než `maxTrades` dnes,
  5. **vstup** — market na zavretí; stop za `slLook` sviečkami ± `slBuf`, cieľ `rr` × riziko; kanál sa zmaže,
  6. **otvorená pozícia** — pri `useMA` stop za MA (len k zisku), platí od ďalšej sviečky,
  7. **koniec okna** — bar s otvorením od `end` zavrie pozíciu (`closeEnd`).

Engine je čistý: žiadne I/O, žiadny globálny stav.
"""

from __future__ import annotations

from collections import deque
from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from tradebot.core.drawing import DrawBox, DrawCommand, DrawKind, DrawLabel, DrawLine, DrawUpdate, LabelStyle, with_alpha
from tradebot.core.engine import EngineOutput
from tradebot.core.history import BarHistory
from tradebot.core.ma import EMA, SMA
from tradebot.core.orders import MarketContext, OrderAction, OrderIntent
from tradebot.core.risk import TradePlan
from tradebot.core.types import Bar, Direction, InstrumentSpec, OrderType
from tradebot.core.warmup import Warmup, ema_bars

from .config import DirMode, MaAct, MaType, NyRangeConfig, VolMode
from .drawing import NYRANGE_CHANNEL, NYRANGE_ENTRY
from .trailing import MaStopTrailing, StopSeries

__all__ = ["NyRangeEngine"]

NY = ZoneInfo("America/New_York")
_LONG = "#22c55e"
_SHORT = "#ef4444"
_CHANNEL = "#e5e7eb"


class _Wma:
    """Pine `ta.wma` — váhy n, n−1, … 1 od najnovšej hodnoty."""

    def __init__(self, n: int) -> None:
        self.n = max(1, int(n))
        self.q: deque[float] = deque(maxlen=self.n)
        self.value: float | None = None

    def push(self, v: float) -> float | None:
        self.q.append(v)
        if len(self.q) < self.n:
            return None
        self.value = sum(x * (i + 1) for i, x in enumerate(self.q)) / (self.n * (self.n + 1) / 2)
        return self.value


class _Vwma:
    """Pine `ta.vwma` — sma(close × volume) / sma(volume)."""

    def __init__(self, n: int) -> None:
        self.pv = SMA(n)
        self.v = SMA(n)
        self.value: float | None = None

    def push(self, close: float, volume: float) -> float | None:
        a, b = self.pv.push(close * volume), self.v.push(volume)
        self.value = a / b if a is not None and b else None
        return self.value


class NyRangeEngine:
    """Bar-by-bar engine. Volaj ``on_bar`` presne raz na každý uzavretý bar grafu."""

    def __init__(self, cfg: NyRangeConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = max(1, int(chart_tf_minutes))
        self.step_ms = self.chart_tf_minutes * 60_000
        self.history = BarHistory(maxlen=4, atr_len=14)
        p = int(cfg.pivLen)
        keep = max(2 * p + 1, int(cfg.volN) + 2, int(cfg.slLook) + 1, 3)
        self.bars: deque[Bar] = deque(maxlen=keep)
        self.i = -1
        # MA na posun stopu
        n = int(cfg.maLen)
        self.ma_type = MaType(cfg.maType)
        self.ma = {MaType.SMA: SMA(n), MaType.EMA: EMA(n), MaType.WMA: _Wma(n), MaType.VWMA: _Vwma(n)}[self.ma_type]
        self.ma_value: float | None = None
        ma_need = ema_bars(n) if self.ma_type is MaType.EMA else n
        self.warmup = Warmup(self.chart_tf_minutes).add(f"pivot {p}/{p}", 2 * p + 1)
        if cfg.useMA:
            self.warmup = self.warmup.add(f"{self.ma_type.value} {n}", ma_need)
        self.required_history = self.warmup.chart_bars
        # okno a deň
        self.in_sess_prev = False
        self.open_ms = 0
        self.trades_today = 0
        self.sess_vol_max: float | None = None
        # kanál: (cena, index baru, čas baru)
        self.reset_bar = 0
        self.ph: list[tuple[float, int, int]] = []
        self.pl: list[tuple[float, int, int]] = []
        self.prev_upper: float | None = None
        self.prev_lower: float | None = None
        self.prev_close: float | None = None
        self.line_ids: tuple[str, str] | None = None
        # obchod
        self.stop_px: float | None = None
        self.init_stop: float | None = None
        self.entry_px: float | None = None
        self.long: bool = True
        self.ma_on = False
        self.series: StopSeries | None = None
        self.boxes: list[str] = []
        self.was_in = False

    # ------------------------------------------------------------------ #

    def _session(self, t: datetime) -> tuple[bool, int, int]:
        cfg = self.cfg
        day = t.replace(hour=0, minute=0, second=0, microsecond=0)
        open_t = day + timedelta(hours=int(cfg.openH), minutes=int(cfg.openM))
        end_t = day + timedelta(hours=int(cfg.endH), minutes=int(cfg.endM))
        o, e = int(open_t.timestamp() * 1000), int(end_t.timestamp() * 1000)
        return o <= int(t.timestamp() * 1000) < e, o, e

    def _pivot(self) -> tuple[float | None, float | None]:
        """Pine `ta.pivothigh / pivotlow(src, p, p)` na bare `p` späť."""
        p = int(self.cfg.pivLen)
        if len(self.bars) < 2 * p + 1:
            return None, None
        w = list(self.bars)[-(2 * p + 1):]
        c = w[p]
        left, right = w[:p], w[p + 1:]
        ph = c.high if all(b.high < c.high for b in left) and all(b.high <= c.high for b in right) else None
        pl = c.low if all(b.low > c.low for b in left) and all(b.low >= c.low for b in right) else None
        return ph, pl

    def _channel(self) -> tuple[float, float, float, float] | None:
        """(horná, dolná, sklon hornej, sklon dolnej) na aktuálnom bare, alebo None."""
        if len(self.ph) < 2 or len(self.pl) < 2:
            return None
        (h1, hb1, _), (h2, hb2, _) = self.ph[-2], self.ph[-1]
        (l1, lb1, _), (l2, lb2, _) = self.pl[-2], self.pl[-1]
        su = (h2 - h1) / (hb2 - hb1)
        sl = (l2 - l1) / (lb2 - lb1)
        return h2 + su * (self.i - hb2), l2 + sl * (self.i - lb2), su, sl

    def _reset_channel(self, at: int) -> None:
        self.reset_bar = at
        self.ph, self.pl = [], []
        self.line_ids = None

    def _vol_ok(self, bar: Bar, prev_sess_max: float | None) -> bool:
        cfg = self.cfg
        mode = VolMode(cfg.volMode)
        prev = list(self.bars)[:-1]
        if mode is VolMode.OFF:
            return True
        if mode is VolMode.PREV:
            return bool(prev) and bar.volume > prev[-1].volume
        n = int(cfg.volN)
        if len(prev) < n:
            return False
        last = prev[-n:]
        if mode is VolMode.EACH_N:
            return bar.volume > max(b.volume for b in last)
        if mode is VolMode.AVG_N:
            return bar.volume > sum(b.volume for b in last) / n * cfg.volMult
        return prev_sess_max is not None and bar.volume > prev_sess_max

    def _close(self, out: EngineOutput, ctx: MarketContext, idx: int, reason: str) -> None:
        out.close_session = True
        for order_id in ctx.open_order_ids:
            out.orders.append(OrderIntent(OrderAction.CLOSE, order_id, idx, reason=reason))

    def _enter(self, out: EngineOutput, bar: Bar, idx: int, long: bool, chan) -> bool:
        cfg, inst = self.cfg, self.inst
        look = list(self.bars)[-int(cfg.slLook):]
        entry = bar.close
        stop = (min(b.low for b in look) - cfg.slBuf) if long else (max(b.high for b in look) + cfg.slBuf)
        risk = entry - stop if long else stop - entry
        if risk <= 0:
            return False
        stop = inst.round_price(stop)
        risk = entry - stop if long else stop - entry
        if risk < inst.tick_size:
            return False
        take = entry + cfg.rr * risk if long else entry - cfg.rr * risk
        if not cfg.useTP:
            take = entry + 1000.0 * risk if long else entry - 1000.0 * risk
        qty = inst.qty_for_risk(cfg.riskDollar, risk)
        if qty <= 0:
            return False
        plan = TradePlan(direction=Direction.LONG if long else Direction.SHORT, entry=entry, stop_loss=stop,
                         take_profit=inst.round_price(take), qty=qty, sl_distance=risk)
        if cfg.useMA:
            self.series = StopSeries()
            plan = replace(plan, trailing=MaStopTrailing.following(self.series))
        else:
            self.series = None
        upper, lower, su, sl = chan
        out.orders.append(OrderIntent(OrderAction.ENTRY, f"nyrange:{idx}", idx, direction=plan.direction, plan=plan,
                                      order_type=OrderType.MARKET,
                                      reason=f"NY range {'long' if long else 'short'}: prieraz kanála "
                                             f"{lower:.2f}–{upper:.2f} (sklon {su:+.3f} / {sl:+.3f} na bar)"))
        self.stop_px = self.init_stop = stop
        self.entry_px, self.long, self.ma_on = entry, long, False
        end = bar.time + self.step_ms
        self.boxes, self.was_in = [], False
        levels = [(DrawKind.SL_BOX, stop, _SHORT)]
        if cfg.useTP:
            levels.insert(0, (DrawKind.TP_BOX, plan.take_profit, _LONG))
        for kind, level, color in levels:
            bid = f"nyrange.{kind[:2]}.{bar.time}"
            out.drawings.append(DrawBox(kind, bar.time, max(entry, level), end, min(entry, level), color,
                                        fill_color=with_alpha(color, 60), obj_id=bid,
                                        text=f"{'TP' if kind == DrawKind.TP_BOX else 'SL'} {level:g}"))
            self.boxes.append(bid)
        out.drawings.append(DrawLabel(NYRANGE_ENTRY, bar.time, entry, "NY-CH long" if long else "NY-CH short",
                                      "#ffffff", style=LabelStyle.UP if long else LabelStyle.DOWN, above=not long,
                                      bg_color=_LONG if long else _SHORT, obj_id=f"nyrange.e.{bar.time}"))
        return True

    def _manage(self, bar: Bar) -> None:
        """Pine „Riadenie otvorenej pozície“: stop za MA, len k zisku; platí od ďalšej sviečky."""
        cfg = self.cfg
        if not cfg.useMA or self.series is None or self.entry_px is None or self.init_stop is None:
            return
        risk = max(abs(self.entry_px - self.init_stop), self.inst.tick_size)
        if not self.ma_on:
            if MaAct(cfg.maAct) is MaAct.NOW:
                self.ma_on = True
            elif self.long and bar.high - self.entry_px >= cfg.actR * risk:
                self.ma_on = True
            elif not self.long and self.entry_px - bar.low >= cfg.actR * risk:
                self.ma_on = True
        if self.ma_on and self.ma_value is not None:
            if self.long:
                self.stop_px = max(self.stop_px, self.ma_value - cfg.maBuf)
            else:
                self.stop_px = min(self.stop_px, self.ma_value + cfg.maBuf)
            self.series.add(bar.time + self.step_ms, self.stop_px)

    def _draw_channel(self, out: EngineOutput, bar: Bar, upper: float, lower: float) -> None:
        if not self.cfg.drawChannel:
            return
        (h1, _, ht1), (l1, _, lt1) = self.ph[-2], self.pl[-2]
        if self.line_ids is None or self.line_ids[0] != f"nyrange.u.{ht1}.{lt1}":
            self.line_ids = (f"nyrange.u.{ht1}.{lt1}", f"nyrange.l.{ht1}.{lt1}")
        uid, lid = self.line_ids
        out.drawings.append(DrawLine(NYRANGE_CHANNEL, ht1, h1, bar.time, upper, _CHANNEL, obj_id=uid))
        out.drawings.append(DrawLine(NYRANGE_CHANNEL, lt1, l1, bar.time, lower, _CHANNEL, obj_id=lid))

    # ------------------------------------------------------------------ #

    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ctx = ctx or MarketContext(in_trade_window=True)
        out = EngineOutput()
        cfg = self.cfg
        self.history.append(bar)
        idx = self.history.bar_index
        self.i += 1
        self.bars.append(bar)
        pos = ctx.position_size
        if self.ma_type is MaType.VWMA:
            self.ma_value = self.ma.push(bar.close, bar.volume)
        else:
            self.ma_value = self.ma.push(bar.close)

        if self.boxes:
            for oid in self.boxes:
                out.drawings.append(DrawUpdate(oid, "x2_ms", bar.time + self.step_ms))
            if pos != 0.0:
                self.was_in = True
            elif self.was_in:
                self.boxes, self.was_in = [], False

        t = datetime.fromtimestamp(bar.time / 1000, tz=NY)
        in_sess, open_ms, end_ms = self._session(t)
        new_day = in_sess and not self.in_sess_prev
        self.in_sess_prev = in_sess

        # ---- 1. nový deň / max. objem okna ------------------------------------------------ #
        prev_sess_max = self.sess_vol_max
        if new_day:
            self.trades_today = 0
            self.sess_vol_max = bar.volume
            self.open_ms = open_ms
            self._reset_channel(self.i - 1)
            self.prev_upper = self.prev_lower = None
        elif in_sess and self.sess_vol_max is not None:
            self.sess_vol_max = max(self.sess_vol_max, bar.volume)

        # ---- 2. pivoty ------------------------------------------------------------------------ #
        ph, pl = self._pivot()
        p = int(cfg.pivLen)
        p_bar = self.i - p
        p_time = self.bars[-(p + 1)].time if len(self.bars) > p else 0
        if in_sess and p_time >= open_ms and p_bar > self.reset_bar:
            if ph is not None:
                self.ph = (self.ph + [(ph, p_bar, p_time)])[-2:]
            if pl is not None:
                self.pl = (self.pl + [(pl, p_bar, p_time)])[-2:]

        # ---- 3. kanál --------------------------------------------------------------------------- #
        chan = self._channel()
        upper = lower = None
        chan_ok = False
        if chan is not None:
            upper, lower, su, sl = chan
            last = max(self.ph[-1][1], self.pl[-1][1])
            age_ok = int(cfg.maxAge) == 0 or self.i - last <= int(cfg.maxAge)
            chan_ok = in_sess and upper > lower and age_ok
        prev_upper, prev_lower, prev_close = self.prev_upper, self.prev_lower, self.prev_close
        self.prev_upper, self.prev_lower, self.prev_close = upper, lower, bar.close

        # ---- 6. otvorená pozícia (stop cez MA) ---------------------------------------------- #
        if pos != 0.0:
            self._manage(bar)

        # ---- 7. koniec okna -------------------------------------------------------------------- #
        if cfg.closeEnd and pos != 0.0 and bar.time >= end_ms and t.hour * 60 + t.minute >= int(cfg.endH) * 60 + int(cfg.endM):
            self._close(out, ctx, idx, f"koniec okna {int(cfg.endH)}:{int(cfg.endM):02d} NY")

        if not chan_ok:
            return out
        self._draw_channel(out, bar, upper, lower)

        # ---- 4. prieraz --------------------------------------------------------------------------- #
        up_brk = bar.close > upper and prev_upper is not None and prev_close is not None and prev_close <= prev_upper
        dn_brk = bar.close < lower and prev_lower is not None and prev_close is not None and prev_close >= prev_lower
        if not (up_brk or dn_brk):
            return out
        if pos != 0.0 or self.trades_today >= int(cfg.maxTrades):
            return out
        if not self._vol_ok(bar, prev_sess_max):
            return out
        su, sl = chan[2], chan[3]
        down, up = su < 0 and sl < 0, su > 0 and sl > 0
        mode = DirMode(cfg.dirMode)
        long_ok = mode is DirMode.BOTH or (mode is DirMode.AGAINST and down) or (mode is DirMode.WITH and up)
        short_ok = mode is DirMode.BOTH or (mode is DirMode.AGAINST and up) or (mode is DirMode.WITH and down)

        # ---- 5. vstup ------------------------------------------------------------------------------ #
        fired = False
        if up_brk and cfg.allowLong and long_ok:
            fired = self._enter(out, bar, idx, True, chan)
        elif dn_brk and cfg.allowShort and short_ok:
            fired = self._enter(out, bar, idx, False, chan)
        if fired:
            self.trades_today += 1
            self._reset_channel(self.i)
        return out

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []
