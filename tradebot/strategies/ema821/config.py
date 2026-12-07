"""Config EMA 8 / 21 CROSS 1.0 — zavretie 15m sviečky cez EMA 8, stop za EMA 21, cieľ 2 R.

Zadanie používateľa 25. 11. 2026 (po meraní odrazov kĺzavých priemerov na MNQ 15m, EMA 8 vyšla najlepšie):
  * **vstup** — sviečka zavrie nad EMA `fastLen` (predošlá zavrela na nej alebo pod ňou) → long trhom na zavretí;
    zavrie pod ňou (predošlá na nej alebo nad ňou) → short,
  * **stop** — `slMode` ema: hodnota EMA `slowLen` na bare signálu; swing: za low / high posledných `slLookback` barov (± `slBufferAtr` × ATR), potom sa už nehýbe;
    keď EMA 21 nie je na ochrannej strane (pri longu nad vstupom), obchod nie,
  * **cieľ** — pevne `rrRatio` × vzdialenosť stopu (2 R),
  * kým beží obchod, nové signály nie."""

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

__all__ = ["Ema821Config", "SlMode", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"



class SlMode(str, Enum):
    EMA = "ema"        # stop na EMA `slowLen` baru signálu (zadanie)
    SWING = "swing"    # stop za najnižším low / najvyšším high posledných `slLookback` barov


SIZE_FIELDS: dict[str, SizeUnit] = {}
ENUM_FIELDS: dict[str, type] = {"slMode": SlMode}
CONSTRAINTS: dict[str, tuple[float, float]] = {
    "fastLen": (2, 200),
    "slowLen": (2, 500),
    "rrRatio": (0.1, 20.0),
    "slBufferAtr": (0.0, 5.0),
    "slLookback": (1, 100),
    "minSlAtr": (0.0, 10.0),
    "maxSlAtr": (0.0, 50.0),
    "atrLen": (1, 200),
    "sessStartMin": (0, 1439),
    "sessEndMin": (1, 1440),
    "riskDollar": (0, 100000),
    "leverage": (1, 125),
}
PORT_ONLY_FIELDS: frozenset[str] = frozenset({"leverage"})


@dataclass
class Ema821Config(StrategyConfig, EntryOrderFields, EntryConfirmFields, EntryFilterFields):
    """Config EMA 8 / 21 CROSS 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = SIZE_FIELDS
    ENUM_FIELDS: ClassVar[dict[str, type]] = {**ENUM_FIELDS, **ENTRY_ORDER_ENUMS, **ENTRY_CONFIRM_ENUMS, **ENTRY_FILTER_ENUMS}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**CONSTRAINTS, **ENTRY_ORDER_CONSTRAINTS,
                                                              **ENTRY_CONFIRM_CONSTRAINTS, **ENTRY_FILTER_CONSTRAINTS}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = (PORT_ONLY_FIELDS | ENTRY_ORDER_FIELD_NAMES | ENTRY_CONFIRM_FIELD_NAMES
                                                  | ENTRY_FILTER_FIELD_NAMES)

    # ---- 📈 Signál ----------------------------------------------------------- #
    fastLen: int = 8
    slowLen: int = 21
    tradeLong: bool = True
    tradeShort: bool = True
    # ---- 🛡️ Stop a cieľ ------------------------------------------------------ #
    slMode: SlMode = SlMode.EMA
    slLookback: int = 5
    rrRatio: float = 2.0
    slBufferAtr: float = 0.0
    minSlAtr: float = 0.0
    maxSlAtr: float = 0.0
    atrLen: int = 14
    # ---- 🕒 Obchodné okno (New York) ---------------------------------------- #
    useSession: bool = False
    sessStartMin: int = 570
    sessEndMin: int = 960
    # ---- 💰 Veľkosť ---------------------------------------------------------- #
    riskDollar: float = 500.0
    # ---- 🎨 Graf ------------------------------------------------------------- #
    showEma: bool = True
    # ---- rozšírenia portu ---------------------------------------------------- #
    leverage: float = 1.0

    def _problems(self) -> Iterable[str]:
        if self.fastLen >= self.slowLen:
            yield f"fastLen={self.fastLen} musí byť menšie než slowLen={self.slowLen}"
        if self.maxSlAtr and self.maxSlAtr <= self.minSlAtr:
            yield f"maxSlAtr={self.maxSlAtr} musí byť väčšie než minSlAtr={self.minSlAtr} (alebo 0 = bez stropu)"
        if self.useSession and self.sessEndMin <= self.sessStartMin:
            yield "koniec obchodného okna musí byť za začiatkom"
        if not (self.tradeLong or self.tradeShort):
            yield "zapni aspoň jeden smer (long alebo short)"
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"
