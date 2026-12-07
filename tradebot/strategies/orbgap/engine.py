"""Engine ORB GAP & GO 1.0 — 30-min OR, prvý prieraz zavretím v smere gapu, stop v strede OR, malý cieľ.

Poradie krokov na každom uzavretom bare (čas = otvorenie baru v New Yorku):

  1. **RTH seansa** (9:30–16:00 NY) — high / low dňa do priemerného denného rozsahu, zavretie do „predošlého
     zavretia“; prvý bar seansy dá otvorenie dňa a gap,
  2. **nový deň** (dátum NY) — vynulovať OR a pokus dňa,
  3. **OR** — bary `orStart` ≤ t < koniec OR rozšíria high / low,
  4. **koniec** — bar končiaci od `exitTime` zavrie pozíciu,
  5. **prvý prieraz** — bez pokusu dňa, pred `lastEntry`: zavretie za OR o `breakBuffer` šírky = pokus dňa;
     filtre gapu a tela OR ho pustia alebo deň skončí bez obchodu,
  6. **vstup** — market na zavretí, stop podľa `stopMode`, cieľ `rr` × stop.

Engine je čistý: žiadne I/O, žiadny globálny stav.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime
from zoneinfo import ZoneInfo

from tradebot.core.drawing import DrawBox, DrawCommand, DrawKind, DrawLabel, DrawUpdate, LabelStyle, with_alpha
from tradebot.core.engine import EngineOutput
from tradebot.core.history import BarHistory
from tradebot.core.orders import MarketContext, OrderAction, OrderIntent
from tradebot.core.risk import TradePlan
from tradebot.core.types import Bar, Direction, InstrumentSpec, OrderType
from tradebot.core.warmup import Warmup

from .config import OrbGapConfig
from .drawing import ORBGAP_ENTRY, ORBGAP_ZONE

__all__ = ["OrbGapEngine"]

NY = ZoneInfo("America/New_York")
_LONG = "#22c55e"
_SHORT = "#ef4444"
_ZONE = "#2196f3"
_RTH_START = 9 * 60 + 30
_RTH_END = 16 * 60
#: najmenej toľko hotových dní, kým sa dá priemerný denný rozsah použiť
_ATR_MIN_DAYS = 5


def _hm(v: int) -> int:
    return (int(v) // 100) * 60 + int(v) % 100


class OrbGapEngine:
    """Bar-by-bar engine. Volaj ``on_bar`` presne raz na každý uzavretý bar grafu."""

    def __init__(self, cfg: OrbGapConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = max(1, int(chart_tf_minutes))
        self.step_ms = self.chart_tf_minutes * 60_000
        self.history = BarHistory(maxlen=4, atr_len=14)
        self.warmup = Warmup(self.chart_tf_minutes)
        self.required_history = 1
        # RTH seansa: rozsahy hotových dní, rozpracovaný deň a zavretie predošlého
        self.ranges: deque[float] = deque(maxlen=max(1, int(cfg.atrDays)))
        self.rth_day = None
        self.rth_hl: tuple[float, float] | None = None
        self.rth_close: float | None = None
        self.prev_close: float | None = None
        self.day_open: float | None = None
        self.day_atr: float | None = None
        # deň a OR
        self.day = None
        self.or_high = float("-inf")
        self.or_low = float("inf")
        self.or_open: float | None = None
        self.or_close: float | None = None
        self.or_ready = False
        self.or_start_ms = 0
        self.attempted = False
        self.boxes: list[str] = []
        self.was_in = False

    # ------------------------------------------------------------------ #

    def _track_rth(self, bar: Bar, t: datetime, mins: int) -> None:
        # bar bez objemu je výplň Freqtrade (sviatok, prestávka) — nie je to seansa, rozsah ani zavretie dňa
        if not (_RTH_START <= mins < _RTH_END) or bar.volume <= 0:
            return
        d = t.date()
        if d != self.rth_day:
            if self.rth_hl is not None:
                self.ranges.append(self.rth_hl[0] - self.rth_hl[1])
                self.prev_close = self.rth_close
            self.rth_day, self.rth_hl = d, (bar.high, bar.low)
            self.day_open = bar.open
            self.day_atr = sum(self.ranges) / len(self.ranges) if len(self.ranges) >= _ATR_MIN_DAYS else None
        else:
            h, lo = self.rth_hl
            self.rth_hl = (max(h, bar.high), min(lo, bar.low))
        self.rth_close = bar.close

    def _close(self, out: EngineOutput, ctx: MarketContext, idx: int, reason: str) -> None:
        out.close_session = True
        for order_id in ctx.open_order_ids:
            out.orders.append(OrderIntent(OrderAction.CLOSE, order_id, idx, reason=reason))

    def _filter_reason(self, long: bool) -> str | None:
        """Prečo filter prvý prieraz dňa odmietol (None = pustí)."""
        cfg = self.cfg
        if long and not cfg.allowLong:
            return "long vypnutý"
        if not long and not cfg.allowShort:
            return "short vypnutý"
        gf = int(cfg.gapFilter)
        if gf:
            if self.prev_close is None or self.day_open is None or self.day_atr is None:
                return "bez predošlej seansy alebo rozsahu"
            gap = self.day_open - self.prev_close
            if gap == 0:
                return "bez gapu"
            with_gap = (gap > 0) == long
            if with_gap != (gf == 1):
                return f"gap {gap:+g} nie je {'v smere' if gf == 1 else 'proti smeru'} prierazu"
            if abs(gap) < cfg.gapMinAtr * self.day_atr:
                return f"gap {abs(gap):g} < {cfg.gapMinAtr:g} × rozsah {self.day_atr:.1f}"
        bf = int(cfg.orBodyFilter)
        if bf and self.or_open is not None and self.or_close is not None:
            up = self.or_close > self.or_open
            if (up == long) != (bf == 1):
                return f"telo OR {'hore' if up else 'dole'} {'proti' if bf == 1 else 'v smere'} prierazu"
        return None

    def _enter(self, out: EngineOutput, bar: Bar, idx: int, long: bool) -> None:
        cfg, inst = self.cfg, self.inst
        entry = bar.close
        width = self.or_high - self.or_low
        mode = int(cfg.stopMode)
        if mode == 0:
            stop = (self.or_high + self.or_low) / 2
        elif mode == 1:
            stop = self.or_low if long else self.or_high
        else:
            stop = entry - cfg.stopWidth * width if long else entry + cfg.stopWidth * width
        stop = inst.round_price(stop)
        risk = entry - stop if long else stop - entry
        if risk < inst.tick_size or risk < cfg.minStopPct / 100.0 * entry:
            return                                       # stop príliš tesný: náklady by zjedli malý cieľ
        take = inst.round_price(entry + risk * cfg.rr if long else entry - risk * cfg.rr)
        qty = inst.qty_for_risk(cfg.riskDollar, risk)
        if qty <= 0:
            return
        plan = TradePlan(direction=Direction.LONG if long else Direction.SHORT, entry=entry, stop_loss=stop,
                         take_profit=take, qty=qty, sl_distance=risk)
        gap = (self.day_open - self.prev_close) if self.day_open is not None and self.prev_close is not None else 0.0
        out.orders.append(OrderIntent(OrderAction.ENTRY, f"orbgap:{idx}", idx, direction=plan.direction, plan=plan,
                                      order_type=OrderType.MARKET,
                                      reason=f"ORB gap & go {'long' if long else 'short'}: OR {self.or_low:g}–"
                                             f"{self.or_high:g}, gap {gap:+g}"))
        end = bar.time + self.step_ms
        self.boxes, self.was_in = [], False
        for kind, level, color in ((DrawKind.TP_BOX, take, _LONG), (DrawKind.SL_BOX, stop, _SHORT)):
            bid = f"orbgap.{kind[:2]}.{bar.time}"
            out.drawings.append(DrawBox(kind, bar.time, max(entry, level), end, min(entry, level), color,
                                        fill_color=with_alpha(color, 60), obj_id=bid,
                                        text=f"{'TP' if kind == DrawKind.TP_BOX else 'SL'} {level:g}"))
            self.boxes.append(bid)
        out.drawings.append(DrawLabel(ORBGAP_ENTRY, bar.time, entry, "GAP&GO long" if long else "GAP&GO short",
                                      "#ffffff", style=LabelStyle.UP if long else LabelStyle.DOWN, above=not long,
                                      bg_color=_LONG if long else _SHORT, obj_id=f"orbgap.e.{bar.time}"))

    # ------------------------------------------------------------------ #

    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ctx = ctx or MarketContext(in_trade_window=True)
        out = EngineOutput()
        cfg = self.cfg
        self.history.append(bar)
        idx = self.history.bar_index
        pos = ctx.position_size
        t = datetime.fromtimestamp(bar.time / 1000, tz=NY)
        mins = t.hour * 60 + t.minute
        self._track_rth(bar, t, mins)

        if self.boxes:
            for oid in self.boxes:
                out.drawings.append(DrawUpdate(oid, "x2_ms", bar.time + self.step_ms))
            if pos != 0.0:
                self.was_in = True
            elif self.was_in:
                self.boxes, self.was_in = [], False

        # ---- 2. nový deň ------------------------------------------------------ #
        if t.date() != self.day:
            self.day = t.date()
            self.or_high, self.or_low = float("-inf"), float("inf")
            self.or_open = self.or_close = None
            self.or_ready = False
            self.attempted = False

        or_start = _hm(cfg.orStart)
        or_end = or_start + int(cfg.orMinutes)

        # ---- 3. OR ---------------------------------------------------------------- #
        if not self.or_ready and or_start <= mins < or_end:
            if self.or_high == float("-inf"):
                self.or_start_ms = bar.time
                self.or_open = bar.open
            self.or_high = max(self.or_high, bar.high)
            self.or_low = min(self.or_low, bar.low)
            self.or_close = bar.close
            if cfg.drawRange:
                out.drawings.append(DrawBox(ORBGAP_ZONE, self.or_start_ms, self.or_high,
                                            self.or_start_ms + int(cfg.orMinutes) * 60_000, self.or_low, _ZONE,
                                            fill_color=with_alpha(_ZONE, 38), obj_id=f"orbgap.z.{self.or_start_ms}",
                                            text="OR"))
            return out
        if not self.or_ready and mins >= or_end and self.or_high != float("-inf"):
            self.or_ready = True
        if not self.or_ready:
            return out

        # ---- 4. koniec ---------------------------------------------------------------- #
        if mins + self.chart_tf_minutes >= _hm(cfg.exitTime):
            if pos != 0.0:
                self._close(out, ctx, idx, f"koniec {int(cfg.exitTime):04d} NY")
            return out
        if pos != 0.0 or self.attempted or mins >= _hm(cfg.lastEntry):
            return out

        # ---- 5. prvý prieraz dňa ---------------------------------------------------------- #
        width = self.or_high - self.or_low
        if width <= 0:
            return out
        buf = cfg.breakBuffer * width
        if bar.close > self.or_high + buf:
            long = True
        elif bar.close < self.or_low - buf:
            long = False
        else:
            return out
        self.attempted = True
        if self._filter_reason(long) is not None:
            return out                                   # prvý prieraz dňa filter odmietol: deň bez obchodu

        # ---- 6. vstup ------------------------------------------------------------------------ #
        self._enter(out, bar, idx, long)
        return out

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []
