"""Popisy parametrov AOS 006 Momentum Candle Trailing Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aoscandle.params import GROUPS, candle_params

__all__ = ["GROUPS", "PARAMS"]

_G0 = "01 – Momentum"

PARAMS: dict[str, dict[str, Any]] = {
    "useBody": dict(group=GROUPS[0], title="Filter veľkosti tela", inline="b"),
    "bodyMin": dict(group=GROUPS[0], title="Min. telo (% rozsahu)", inline="b", step=5),
    "useATR": dict(group=GROUPS[0], title="Filter rozsahu ATR", inline="a"),
    "atrLen": dict(group=GROUPS[0], title="Dĺžka ATR", inline="a"),
    "atrMult": dict(group=GROUPS[0], title="Min. rozsah × ATR", step=0.1, tooltip="ATR predošlej sviečky."),
    "useClose": dict(group=GROUPS[0], title="Filter polohy close", inline="c"),
    "closePct": dict(group=GROUPS[0], title="Close v krajnej časti (%)", inline="c", step=5),
    **candle_params(),
}
