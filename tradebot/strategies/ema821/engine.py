"""Engine EMA 8 / 21 CROSS 1.0 — zavretie sviečky cez EMA 8, stop na EMA 21, cieľ 2 R.

Na každom uzavretom bare:

  1. EMA `fastLen` a EMA `slowLen` zo zavretí, ATR `atrLen`,
  2. **signál** — long: predošlé zavretie ≤ predošlá EMA 8 a toto zavretie > EMA 8; short zrkadlovo,
  3. **filtre** — bez pozície, v obchodnom okne (`useSession`, čas otvorenia baru v New Yorku),
  4. **stop** — `slMode` ema: EMA `slowLen` tohto baru; swing: najnižšie low (short: najvyššie high) posledných
     `slLookback` barov vrátane baru signálu. Pri ema (pri longu ešte o `slBufferAtr` × ATR nižšie); musí ležať na ochrannej strane
     vstupu, inak obchod nie; voliteľne len so stopom medzi `minSlAtr` a `maxSlAtr` × ATR,
  5. **vstup** trhom na zavretí, cieľ `rrRatio` × vzdialenosť stopu; stop aj cieľ sú od tej chvíle pevné.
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

from ..rqport import TradeDraw, market_entry
from .config import Ema821Config, SlMode
from .drawing import EMA821_ENTRY, EMA821_LINE

__all__ = ["Ema821Engine"]

NY = ZoneInfo("America/New_York")
_LINE_EVERY = 2          #: EMA sa kreslí ako lomená čiara s bodom každé toľko barov
_COLORS = ("#f59e0b", "#3b82f6")


class Ema821Engine:
    """Bar-by-bar engine. Volaj ``on_bar`` presne raz na každý uzavretý bar grafu."""

    def __init__(self, cfg: Ema821Config, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = max(1, int(chart_tf_minutes))
        self.step_ms = self.chart_tf_minutes * 60_000
        self.history = BarHistory(maxlen=max(4, int(cfg.slLookback) + 1), atr_len=int(cfg.atrLen))
        self._lows: list[float] = []
        self._highs: list[float] = []
        self.fast = EMA(int(cfg.fastLen))
        self.slow = EMA(int(cfg.slowLen))
        self.warmup = (Warmup(self.chart_tf_minutes)
                       .add(f"EMA {cfg.slowLen}", ema_bars(int(cfg.slowLen)))
                       .add(f"ATR {cfg.atrLen}", self.history.atr_warmup_bars))
        self.required_history = self.warmup.chart_bars
        self.prev_close: float | None = None
        self.prev_fast: float | None = None
        self._points: list[tuple[int, float] | None] = [None, None]
        self.draw = TradeDraw(self.step_ms)

    def _in_session(self, bar: Bar) -> bool:
        if not self.cfg.useSession:
            return True
        t = datetime.fromtimestamp(bar.time / 1000, tz=NY)
        m = t.hour * 60 + t.minute
        return int(self.cfg.sessStartMin) <= m < int(self.cfg.sessEndMin)

    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ctx = ctx or MarketContext(in_trade_window=True)
        out = EngineOutput()
        cfg = self.cfg
        self.history.append(bar)
        idx = self.history.bar_index
        atr = self.history.atr
        fast = self.fast.push(bar.close)
        slow = self.slow.push(bar.close)
        pos = ctx.position_size
        n = int(cfg.slLookback)
        self._lows = (self._lows + [bar.low])[-n:]
        self._highs = (self._highs + [bar.high])[-n:]
        self.draw.tick(out, bar, pos)

        if cfg.showEma and idx % _LINE_EVERY == 0:
            end = bar.time + self.step_ms
            for k, (v, n) in enumerate(((fast, cfg.fastLen), (slow, cfg.slowLen))):
                if v is None:
                    continue
                prev = self._points[k]
                self._points[k] = (end, v)
                if prev is not None:
                    out.drawings.append(DrawLine(EMA821_LINE, prev[0], prev[1], end, v, _COLORS[k],
                                                 obj_id=f"e821.ma{k}.{end}", text=f"EMA {n}"))

        prev_close, prev_fast = self.prev_close, self.prev_fast
        self.prev_close, self.prev_fast = bar.close, fast
        if fast is None or slow is None or prev_fast is None or prev_close is None or not atr or atr <= 0:
            return out
        if pos != 0.0 or not self._in_session(bar):
            return out

        long = cfg.tradeLong and prev_close <= prev_fast and bar.close > fast
        short = cfg.tradeShort and prev_close >= prev_fast and bar.close < fast
        if not (long or short):
            return out
        buf = cfg.slBufferAtr * atr
        if SlMode(cfg.slMode) is SlMode.SWING:
            if len(self._lows) < n:
                return out
            level = min(self._lows) if long else max(self._highs)
        else:
            level = slow
        stop = level - buf if long else level + buf
        dist = (bar.close - stop) if long else (stop - bar.close)
        if dist <= 0:
            return out                      # úroveň stopu je na zlej strane vstupu — stop by nechránil
        if cfg.minSlAtr > 0 and dist < cfg.minSlAtr * atr:
            return out
        if cfg.maxSlAtr > 0 and dist > cfg.maxSlAtr * atr:
            return out
        take = bar.close + cfg.rrRatio * dist if long else bar.close - cfg.rrRatio * dist
        kde = f"EMA {cfg.slowLen}" if SlMode(cfg.slMode) is SlMode.EMA else f"swingu {n} barov"
        why = (f"zavretie {'nad' if long else 'pod'} EMA {cfg.fastLen}, stop za {kde}, "
               f"cieľ {cfg.rrRatio:g} R")
        plan = market_entry(out, cfg, self.inst, bar, idx, "e821", long, stop, take, why)
        if plan:
            self.draw.start(out, bar, "e821", plan.entry, plan.stop_loss, plan.take_profit, EMA821_ENTRY,
                            "EMA 8 ▲" if long else "EMA 8 ▼", long)
        return out

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []
