"""Config ORB GAP & GO 1.0 — 30-min opening range, prieraz zavretím 15m sviečky len v smere gapu.

Zadanie používateľa 3. 11. 2026: „najlepšia stratégia na ORB, sústreď sa na win rate, RR a profit factor“ (MNQ,
cieľ PF nad 1,6 a WR nad 65 %). Pravidlá vyšli z výskumu na MNQ 1m 2019–2026 (výber na 2019–2023, kontrola
na 2024–2026, `docs/VYSKUM.md`):

  * **OR** — high / low barov s otvorením `orStart` ≤ t < `orStart` + `orMinutes` (New York),
  * **prvý prieraz dňa** — prvé zavretie baru grafu za OR o viac než `breakBuffer` × šírka OR; jeden pokus za
    deň: keď ho filter odmietne, deň sa neobchoduje,
  * **filter gapu** (`gapFilter`) — otvorenie 9:30 voči zavretiu predošlej RTH seansy (16:00 NY) v smere
    prierazu, gap aspoň `gapMinAtr` × priemerný denný RTH rozsah za `atrDays` dní,
  * **filter tela OR** (`orBodyFilter`) — zavretie posledného baru OR voči otvoreniu prvého v smere prierazu,
  * **vstup** — market na zavretí baru prierazu, nie od `lastEntry`,
  * **stop / cieľ** — stred OR (`stopMode` 0), druhá strana (1) alebo `stopWidth` × šírka OR (2); cieľ `rr` × stop,
  * **koniec** — `exitTime` všetko von.
"""

from __future__ import annotations

from dataclasses import dataclass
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

__all__ = ["OrbGapConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"

SIZE_FIELDS: dict[str, SizeUnit] = {}
ENUM_FIELDS: dict[str, type] = {}
CONSTRAINTS: dict[str, tuple[float, float]] = {
    "orStart": (0, 2359), "orMinutes": (5, 120), "lastEntry": (0, 2359), "exitTime": (0, 2359),
    "breakBuffer": (0.0, 2.0), "gapFilter": (0, 2), "gapMinAtr": (0.0, 5.0), "atrDays": (1, 60),
    "orBodyFilter": (0, 2), "stopMode": (0, 2), "stopWidth": (0.05, 3.0), "rr": (0.1, 10.0),
    "minStopPct": (0.0, 5.0), "riskDollar": (0, 100000), "leverage": (1, 125),
}
PORT_ONLY_FIELDS: frozenset[str] = frozenset({"leverage"})


@dataclass
class OrbGapConfig(StrategyConfig, EntryOrderFields, EntryConfirmFields, EntryFilterFields):
    """30-min OR, prvý prieraz zavretím v smere gapu a tela OR, stop v strede OR, malý cieľ."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = SIZE_FIELDS
    ENUM_FIELDS: ClassVar[dict[str, type]] = {**ENUM_FIELDS, **ENTRY_ORDER_ENUMS, **ENTRY_CONFIRM_ENUMS, **ENTRY_FILTER_ENUMS}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**CONSTRAINTS, **ENTRY_ORDER_CONSTRAINTS,
                                                              **ENTRY_CONFIRM_CONSTRAINTS, **ENTRY_FILTER_CONSTRAINTS}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = (PORT_ONLY_FIELDS | ENTRY_ORDER_FIELD_NAMES | ENTRY_CONFIRM_FIELD_NAMES
                                                  | ENTRY_FILTER_FIELD_NAMES)

    # ---- 🕘 Opening range a čas (New York, HHMM) ---------------------------------- #
    orStart: int = 930
    orMinutes: int = 30
    #: bar s otvorením od tohto času už prieraz nehľadá
    lastEntry: int = 1330
    #: bar s koncom od tohto času zavrie pozíciu
    exitTime: int = 1545
    # ---- 🎯 Prieraz a filtre ----------------------------------------------------------- #
    allowLong: bool = True
    allowShort: bool = True
    #: zavretie musí byť za OR aspoň o toľko šírok OR
    breakBuffer: float = 0.1
    #: 0 = vypnutý, 1 = v smere gapu, 2 = proti gapu
    gapFilter: int = 1
    #: najmenší gap v násobkoch priemerného denného RTH rozsahu
    gapMinAtr: float = 0.1
    atrDays: int = 14
    #: 0 = vypnutý, 1 = v smere tela OR, 2 = proti telu OR
    orBodyFilter: int = 1
    # ---- 🛡️ Stop, cieľ a koniec -------------------------------------------------------- #
    #: 0 = stred OR, 1 = druhá strana OR, 2 = `stopWidth` × šírka OR od vstupu
    stopMode: int = 0
    stopWidth: float = 0.75
    rr: float = 0.33
    #: stop bližšie než toľko % ceny = bez obchodu (náklady by zjedli cieľ)
    minStopPct: float = 0.05
    # ---- 💰 Veľkosť ---------------------------------------------------------------------- #
    riskDollar: float = 500.0
    # ---- 🎨 Vizualizácia ----------------------------------------------------------------- #
    drawRange: bool = True
    # ---- rozšírenia portu ----------------------------------------------------------------- #
    leverage: float = 1.0

    def _problems(self) -> Iterable[str]:
        for name in ("orStart", "lastEntry", "exitTime"):
            v = int(getattr(self, name))
            if v % 100 > 59:
                yield f"{name}={v}: minúty musia byť 00–59 (HHMM)"
        if int(self.lastEntry) <= int(self.orStart):
            yield f"lastEntry={self.lastEntry} musí byť po začiatku OR {self.orStart}"
        if int(self.exitTime) <= int(self.lastEntry):
            yield f"exitTime={self.exitTime} musí byť po poslednom vstupe {self.lastEntry}"
        if not (self.allowLong or self.allowShort):
            yield "zapni aspoň jeden smer (allowLong / allowShort)"
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"
