"""Stavebné bloky signálov AOS 022–056 (prepisy Pine bar po bare): RSI, MACD, rozsah seansy, RTH gap a obchodný deň.

Signály katalógu stoja na rámci `frame.FrameEngine`; tu sú len kúsky, ktoré opakuje viac stratégií."""

from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from tradebot.core.ma import EMA, RMA
from tradebot.core.types import Bar

__all__ = ["Rsi", "Macd", "SessionRange", "RthGap", "Hist", "in_window", "cme_day", "NEW_YORK"]

NEW_YORK = ZoneInfo("America/New_York")


def in_window(bar: Bar, tz: ZoneInfo, start: int, end: int) -> bool:
    """Pine `not na(time(timeframe.period, "HHMM-HHMM", tz))` — čas otvorenia sviečky v okne (cez polnoc aj)."""
    t = datetime.fromtimestamp(bar.time / 1000, tz=tz)
    hm = t.hour * 100 + t.minute
    return start <= hm < end if start < end else (hm >= start or hm < end)


def cme_day(bar: Bar):
    """Obchodný deň CME (začína 18:00 New York) — Pine `timeframe.change("D")` na futures."""
    return (datetime.fromtimestamp(bar.time / 1000, tz=NEW_YORK) + timedelta(hours=6)).date()


class Hist:
    """Posledných `n` hodnôt série; `[k]` = Pine `x[k]` (0 = aktuálna), None mimo histórie."""

    __slots__ = ("q",)

    def __init__(self, n: int) -> None:
        self.q: deque = deque(maxlen=max(1, int(n)))

    def push(self, v) -> None:
        self.q.append(v)

    def __getitem__(self, k: int):
        return self.q[-1 - k] if k < len(self.q) else None


class Rsi:
    """Pine `ta.rsi(close, n)` (RMA ziskov a strát)."""

    def __init__(self, n: int) -> None:
        self.up, self.dn = RMA(int(n)), RMA(int(n))
        self.prev: float | None = None
        self.value: float | None = None

    def push(self, close: float) -> float | None:
        p, self.prev = self.prev, close
        if p is None:
            return None
        u, d = self.up.push(max(close - p, 0.0)), self.dn.push(max(p - close, 0.0))
        if u is None or d is None:
            self.value = None
        else:
            self.value = 100.0 if d == 0 else (0.0 if u == 0 else 100 - 100 / (1 + u / d))
        return self.value


class Macd:
    """Pine `ta.macd(close, fast, slow, signal)` → (MACD, signál, histogram)."""

    def __init__(self, fast: int, slow: int, sig: int) -> None:
        self.f, self.s, self.sig = EMA(int(fast)), EMA(int(slow)), EMA(int(sig))

    def push(self, close: float) -> tuple[float | None, float | None, float | None]:
        f, s = self.f.push(close), self.s.push(close)
        if f is None or s is None:
            return None, None, None
        m = f - s
        g = self.sig.push(m)
        return m, g, None if g is None else m - g


class SessionRange:
    """Pine blok „Referenčné pásmo / Čas signálu“ (AOS 032–036, 046): rozsah high / low sviečok v pásme, `ready` po
    jeho skončení; `in_trade` = sviečka v čase signálu."""

    def __init__(self, tz: ZoneInfo, rng: tuple[int, int], trade: tuple[int, int]) -> None:
        self.tz, self.rng, self.trade = tz, rng, trade
        self.top: float | None = None
        self.bot: float | None = None
        self.ready = False
        self.prev_in = False
        self.in_range = self.in_trade = False

    def push(self, bar: Bar) -> None:
        in_r = in_window(bar, self.tz, *self.rng)
        self.in_trade = in_window(bar, self.tz, *self.trade)
        if in_r and not self.prev_in:
            self.top, self.bot, self.ready = bar.high, bar.low, False
        if in_r:
            self.top = bar.high if self.top is None else max(self.top, bar.high)
            self.bot = bar.low if self.bot is None else min(self.bot, bar.low)
        if not in_r and self.prev_in:
            self.ready = True
        self.prev_in = self.in_range = in_r

    @property
    def armed(self) -> bool:
        """Pine `ready and inT and not inR`."""
        return self.ready and self.in_trade and not self.in_range and self.top is not None


class RthGap:
    """Pine blok gapu RTH (AOS 047, 048, 051): `gapOpen` = open prvej sviečky RTH, `gapBase` = posledný close RTH
    predošlého dňa; `first` = prvá sviečka RTH."""

    def __init__(self, start: int = 930, end: int = 1600) -> None:
        self.start, self.end = start, end
        self.prev_x = False
        self.last_close: float | None = None
        self.gap_open: float | None = None
        self.gap_base: float | None = None
        self.x = self.first = False

    def push(self, bar: Bar) -> None:
        x = in_window(bar, NEW_YORK, self.start, self.end)
        self.first = x and not self.prev_x
        if self.first:
            self.gap_open, self.gap_base = bar.open, self.last_close
        if x:
            self.last_close = bar.close
        self.prev_x = self.x = x

    @property
    def gap(self) -> float | None:
        return None if self.gap_open is None or self.gap_base is None else self.gap_open - self.gap_base
