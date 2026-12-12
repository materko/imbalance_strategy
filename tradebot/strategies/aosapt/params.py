"""Popisy parametrov AOS Average Price Trend Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from tradebot.core.entry_confirm import entry_confirm_params
from tradebot.core.entry_filter import entry_filter_params
from tradebot.core.entry_order import entry_order_params

from ..aosdonchian.frame import GROUPS as _FG
from ..aosdonchian.frame import frame_params

_GE = "05 – Vstupné vrstvy"
GROUPS: tuple[str, ...] = (*_FG, _GE)

__all__ = ["GROUPS", "PARAMS"]

_F = frame_params()
_F["bodyMin"] = dict(group=GROUPS[0], title="Model C – min. telo (%)", step=5)
_F["atrLen"] = dict(group=GROUPS[0], title="Model C – ATR perióda")
_F["atrMult"] = dict(group=GROUPS[0], title="Model C – min. rozsah × ATR", step=0.1, tooltip="ATR predošlej sviečky.")
_F["bodyOn"] = dict(group=GROUPS[1], title="Filter tela pre všetky modely (len port)", inline="b")
_F["atrOn"] = dict(group=GROUPS[1], title="Filter rozsahu pre všetky modely (len port)", inline="a")

PARAMS: dict[str, dict[str, Any]] = {
    "src": dict(group=GROUPS[0], title="Zdroj ceny"),
    "len": dict(group=GROUPS[0], title="Dĺžka priemeru", inline="ma"),
    "kind": dict(group=GROUPS[0], title="Typ priemeru", inline="ma"),
    "a": dict(group=GROUPS[0], title="A – Cross", inline="m"),
    "b": dict(group=GROUPS[0], title="B – Pullback", inline="m"),
    "c": dict(group=GROUPS[0], title="C – Momentum Cross", inline="m"),
    "slopeFilter": dict(group=GROUPS[0], title="Filter sklonu", inline="sl"),
    "slopeLen": dict(group=GROUPS[0], title="Sklon – počet sviečok", inline="sl"),
    **_F,
}
PARAMS.update(entry_order_params(_GE))
PARAMS.update(entry_confirm_params(_GE))
PARAMS.update(entry_filter_params(_GE))
