"""Config AOS Average Price Trend Pro 1.0 (používateľ 12. 12. 2026, vstupný TF 4h).

Pine predloha `Average_Price_Trend_Pro_SK_v1_0.pine` (len lokálne). Priemer `kind` (SMA, EMA, WMA, RMA) dĺžky `len`
zo zdroja `src` (predvolene OHLC/4). Modely:
  * **A cross** (predvolený) — close prekríži priemer,
  * **B pullback** — predošlé zavretie nad priemerom, low sa ho dotkne, zavretie nad ním rastovou sviečkou; short zrkadlovo,
  * **C momentum cross** — cross A a zároveň sviečka v smere s telom ≥ `bodyMin` % rozsahu a rozsahom ≥ `atrMult` ×
    ATR(`atrLen`) predošlej sviečky.
`slopeFilter`: long len pri priemere nad hodnotou pred `slopeLen` sviečkami, short zrkadlovo.
Stop `buffer` tickov za signálnu sviečku, trailing za každú (`mode` Sviečky) alebo len smerovú sviečku (`dirOnly`),
cieľ `rr` R len pri `useTP` — spoločný rámec AOS 007–011 (`aosdonchian.frame`). Filtre rámca `bodyOn` / `atrOn` platia
pre všetky modely a Pine ich nemá (predvolene vypnuté); `bodyMin` / `atrMult` tu patria modelu C."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.entry_confirm import (ENTRY_CONFIRM_CONSTRAINTS, ENTRY_CONFIRM_ENUMS, ENTRY_CONFIRM_FIELD_NAMES,
                                         EntryConfirmFields)
from tradebot.core.entry_filter import (ENTRY_FILTER_CONSTRAINTS, ENTRY_FILTER_ENUMS, ENTRY_FILTER_FIELD_NAMES,
                                        EntryFilterFields)
from tradebot.core.entry_order import (ENTRY_ORDER_CONSTRAINTS, ENTRY_ORDER_ENUMS, ENTRY_ORDER_FIELD_NAMES,
                                       EntryOrderFields)
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosAptConfig", "CONFIG_DIR", "MaKind", "Source"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


class MaKind(str, Enum):
    SMA = "SMA"
    EMA = "EMA"
    WMA = "WMA"
    RMA = "RMA"


class Source(str, Enum):
    OHLC4 = "ohlc4"
    HLC3 = "hlc3"
    HL2 = "hl2"
    CLOSE = "close"


@dataclass
class AosAptConfig(StrategyConfig, FrameFields, EntryOrderFields, EntryConfirmFields, EntryFilterFields):
    """Config AOS Average Price Trend Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl, "kind": MaKind, "src": Source,
                                             **ENTRY_ORDER_ENUMS, **ENTRY_CONFIRM_ENUMS, **ENTRY_FILTER_ENUMS}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "len": (1, 1000), "slopeLen": (1, 200),
                                                              **ENTRY_ORDER_CONSTRAINTS, **ENTRY_CONFIRM_CONSTRAINTS,
                                                              **ENTRY_FILTER_CONSTRAINTS}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession", "bodyOn", "atrOn",
                                                            "slMode", "slATR", "trailATR", "trailN", "activate",
                                                            "be", "beR"}) | ENTRY_ORDER_FIELD_NAMES | ENTRY_CONFIRM_FIELD_NAMES | ENTRY_FILTER_FIELD_NAMES

    src: Source = Source.OHLC4
    len: int = 20
    kind: MaKind = MaKind.SMA
    a: bool = True
    b: bool = False
    c: bool = False
    slopeFilter: bool = False
    slopeLen: int = 3
    bodyMin: float = 70.0
    atrMult: float = 1.5

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
        if not (self.a or self.b or self.c):
            yield "zapni aspoň jeden model (A, B alebo C)"
