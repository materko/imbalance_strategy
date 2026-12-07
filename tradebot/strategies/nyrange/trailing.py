"""Posun stopu cez MA — stop, ktorý engine počíta bar po bare, platný od nasledujúcej sviečky.

Pine `strategy.exit(stop=stopPx)` s novým `stopPx` na zavretí baru platí od ďalšej sviečky. Engine preto po
každom bare otvoreného obchodu zapíše posunutý stop do série s časom **konca** baru a adaptéry sa pýtajú
`stop_price_at(čas sviečky)` — vo Freqtrade backteste engine prebehne celé dáta skôr, než sa obchoduje, takže
„aktuálna hodnota" by bola posledná, nie tá z času sviečky (rovnako ako `vwaporb.trailing`).
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import dataclass, field

from tradebot.core.risk import TrailingPlan
from tradebot.core.types import Direction

__all__ = ["StopSeries", "MaStopTrailing"]


class StopSeries:
    """Stop obchodu v čase (čas = koniec baru, od ktorého platí)."""

    __slots__ = ("times", "values")

    def __init__(self) -> None:
        self.times: list[int] = []
        self.values: list[float] = []

    def add(self, known_ms: int, value: float) -> None:
        if self.times and known_ms <= self.times[-1]:
            if known_ms == self.times[-1]:
                self.values[-1] = value
            return
        self.times.append(known_ms)
        self.values.append(value)

    def at(self, ts_ms: int | None) -> float | None:
        if not self.values:
            return None
        i = len(self.values) - 1 if ts_ms is None else bisect_right(self.times, ts_ms) - 1
        return self.values[i] if i >= 0 else None


@dataclass(frozen=True, slots=True)
class MaStopTrailing(TrailingPlan):
    """Stop zo série enginu; nikdy horší než pôvodný stop."""

    series: StopSeries = field(default_factory=StopSeries, compare=False, repr=False)

    @classmethod
    def following(cls, series: StopSeries) -> "MaStopTrailing":
        return cls(activation_price_distance=0.0, offset_price_distance=0.0, activation_ticks=0.0,
                   offset_ticks=0.0, series=series)

    def stop_price(self, direction: Direction, entry: float, base_stop: float, extreme: float) -> float:
        return self.stop_price_at(None, direction, entry, base_stop, extreme)

    def stop_price_at(self, ts_ms: int | None, direction: Direction, entry: float, base_stop: float,
                      extreme: float) -> float:
        v = self.series.at(ts_ms)
        if v is None:
            return base_stop
        return max(base_stop, v) if direction is Direction.LONG else min(base_stop, v)

    def scaled(self, factor: float) -> "MaStopTrailing":
        """Stop je úroveň na grafe (MA), nie násobok rizika — posunutý stop ho nemení."""
        return self
