"""Engine AOS 005 EMA / VWAP Candle Trailing Pro 1.0 (a spoločný základ AOS 006 Momentum Candle Trailing Pro).

Na každom uzavretom bare (Pine `barstate.isconfirmed`, vstup na zavretí → u nás na otvorení ďalšieho baru):

  * **bez pozície** — signál podtriedy (`_signals`), v okne `sessStartHHMM`–`sessEndHHMM` (Bratislava) a len keď
    nie sú long aj short naraz; stop = min(low − `buffer` tickov, close − tick), short zrkadlovo; cieľ `rr` R alebo
    žiadny,
  * **v pozícii** od ďalšieho baru po signálnom — pri longu sviečka (všetky alebo len rastové, `trailMode`) posunie stop
    na max(stop, min(low − buffer, close − tick)); nový stop platí od ďalšej sviečky (`trailing.CandleTrailing`).
"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from tradebot.core.drawing import DrawCommand, DrawLine
from tradebot.core.engine import EngineOutput
from tradebot.core.history import BarHistory
from tradebot.core.ma import EMA
from tradebot.core.orders import MarketContext
from tradebot.core.types import Bar, InstrumentSpec
from tradebot.core.warmup import Warmup, ema_bars

from ..aosema.drawing import AOS_ENTRY, AOS_LINE
from ..aosvwap.config import Anchor
from ..aosvwap.engine import _Vwap
from ..rqport import TradeDraw, market_entry
from .config import AosCandleConfig, LineMode, TrailMode
from .trailing import CandleTrailing, StopSeries

__all__ = ["AosCandleEngine", "CandleTrailEngine"]

BRATISLAVA = ZoneInfo("Europe/Bratislava")
_LINE_EVERY = 2
_COLORS = ("#f59e0b", "#3b82f6")


class CandleTrailEngine:
    """Vstup na signál podtriedy, stop za sviečku a sviečkový trailing."""

    PREFIX = "aosc"

    def __init__(self, cfg, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = max(1, int(chart_tf_minutes))
        self.step_ms = self.chart_tf_minutes * 60_000
        self.history = BarHistory(maxlen=4, atr_len=int(getattr(cfg, "atrLen", 14)))
        self.draw = TradeDraw(self.step_ms)
        self.entry_idx: int | None = None
        self.long = True
        self.sl: float | None = None
        self.series: StopSeries | None = None
        self.warmup = Warmup(self.chart_tf_minutes)
        self._add_warmup()
        self.required_history = self.warmup.chart_bars

    def _add_warmup(self) -> None:
        pass

    def _signals(self, out: EngineOutput, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        """(long, short, popis) na tomto zavretom bare."""
        raise NotImplementedError

    def _in_session(self, bar: Bar) -> bool:
        cfg = self.cfg
        if not cfg.useSession:
            return True
        t = datetime.fromtimestamp(bar.time / 1000, tz=BRATISLAVA)
        hm = t.hour * 100 + t.minute
        a, b = int(cfg.sessStartHHMM), int(cfg.sessEndHHMM)
        return a <= hm < b if a < b else (hm >= a or hm < b)

    def _stop_for(self, bar: Bar, long: bool) -> float:
        pad = int(self.cfg.buffer) * self.inst.tick_size
        tick = self.inst.tick_size
        level = min(bar.low - pad, bar.close - tick) if long else max(bar.high + pad, bar.close + tick)
        return self.inst.round_price(level)

    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ctx = ctx or MarketContext(in_trade_window=True)
        out = EngineOutput()
        cfg = self.cfg
        self.history.append(bar)
        idx = self.history.bar_index
        pos = ctx.position_size
        self.draw.tick(out, bar, pos)
        long_sig, short_sig, why = self._signals(out, bar, idx)

        if pos != 0.0:
            if self.series is not None and self.entry_idx is not None and idx > self.entry_idx:
                long = pos > 0
                if TrailMode(cfg.trailMode) is TrailMode.EVERY or (bar.close > bar.open if long else bar.close < bar.open):
                    new = self._stop_for(bar, long)
                    self.sl = max(self.sl, new) if long else min(self.sl, new)
                    self.series.add(bar.time + self.step_ms, self.sl)
            return out
        self.series = None
        if not self._in_session(bar) or long_sig == short_sig:
            return out
        go_long = cfg.allowL and long_sig
        go_short = (not go_long) and cfg.allowS and short_sig
        if not (go_long or go_short):
            return out
        stop = self._stop_for(bar, go_long)
        take = (bar.close + (bar.close - stop) * float(cfg.rr) if go_long
                else bar.close - (stop - bar.close) * float(cfg.rr)) if cfg.useTP else None
        series = StopSeries()
        plan = market_entry(out, cfg, self.inst, bar, idx, self.PREFIX, go_long, stop, take,
                            f"{why}, stop za sviečku, sviečkový trailing" + (f", cieľ {cfg.rr:g} R" if cfg.useTP else ""),
                            trailing=CandleTrailing.following(series))
        if plan:
            self.entry_idx, self.sl, self.series = idx, plan.stop_loss, series
            self.draw.start(out, bar, self.PREFIX, plan.entry, plan.stop_loss, plan.take_profit, AOS_ENTRY,
                            "▲" if go_long else "▼", go_long, show_tp=cfg.useTP)
        return out

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []


class AosCandleEngine(CandleTrailEngine):
    """AOS 005 EMA / VWAP Candle Trailing Pro 1.0."""

    PREFIX = "aoscandle"

    def __init__(self, cfg: AosCandleConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.ema = EMA(int(cfg.len))
        self.vwap = _Vwap(Anchor(cfg.anchor))
        self.prev: tuple | None = None
        self._points: list[tuple[int, float] | None] = [None, None]
        super().__init__(cfg, inst, chart_tf_minutes)

    def _add_warmup(self) -> None:
        self.warmup.add(f"EMA {self.cfg.len}", ema_bars(int(self.cfg.len)))

    def _signals(self, out: EngineOutput, bar: Bar, idx: int) -> tuple[bool, bool, str]:
        cfg = self.cfg
        e = self.ema.push(bar.close)
        reset = self.vwap.push(bar)
        w = self.vwap.value
        if cfg.showLine and idx % _LINE_EVERY == 0:
            end = bar.time + self.step_ms
            for k, v in enumerate((e, w)):
                if v is None:
                    continue
                p, self._points[k] = self._points[k], (end, v)
                if p is not None:
                    out.drawings.append(DrawLine(AOS_LINE, p[0], p[1], end, v, _COLORS[k], obj_id=f"aoscandle.l{k}.{end}",
                                                 text="EMA" if k == 0 else "VWAP"))
        prev, self.prev = self.prev, (bar.close, e, w)
        if prev is None or e is None or w is None or prev[1] is None or prev[2] is None:
            return False, False, ""
        pc, pe, pw = prev
        el = bar.close > e and pc <= pe
        es = bar.close < e and pc >= pe
        vl = bar.close > w and pc <= pw and not reset
        vs = bar.close < w and pc >= pw and not reset
        m = LineMode(cfg.mode)
        if m is LineMode.EMA:
            return el, es, "cross EMA"
        if m is LineMode.VWAP:
            return vl, vs, "cross VWAP"
        if m is LineMode.EITHER:
            return el or vl, es or vs, "cross EMA alebo VWAP"
        above, below = bar.close > e and bar.close > w, bar.close < e and bar.close < w
        return (above and (el or vl) and not reset, below and (es or vs) and not reset, "cross a nad / pod oboma")
