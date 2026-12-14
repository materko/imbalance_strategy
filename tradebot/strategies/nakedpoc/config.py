"""Config stratégie Naked POC & MSS Pro v2.1 SK — port Pine skriptu používateľa (11. 12. 2026).

Defaulty sú presne defaulty Pine. Mimo portu ostali vizuálne vstupy (farby, panel, štítky) a break-even
(`be`, v Pine predvolene vypnutý). Z v2.0 port nemá voliteľné modely D–G, kombinovanie modelov, limitné
spôsoby vstupu a filtre 07 — v Pine sú predvolene vypnuté a v nastaveniach používateľa tiež. Footprint POC: Pine `request.footprint(ticks)` vyššieho TF; port skladá
profil objemu z barov grafu (objem baru rovnomerne do riadkov `ticks × tick` medzi low a high).
"""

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

__all__ = ["NakedPocConfig", "PocTF", "SlMode", "SizingMode", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


class AgeUnit(str, Enum):
    AUTO = "Automaticky podľa POC"     # v2.1: M15 → hodiny, ostatné → obchodné dni
    DAYS = "Obchodné dni"
    HOURS = "Hodiny"
    MINUTES = "Minúty"
    BARS = "Počet POC sviečok"


class PocTF(str, Enum):
    D = "D"
    H4 = "240"
    H1 = "60"
    M30 = "30"
    M15 = "15"


class SlMode(str, Enum):
    REACTION = "Reaction extreme"
    SWING = "Nearest swing"
    POC_MID = "POC midpoint"
    POC_EDGE = "POC outer edge"


class SizingMode(str, Enum):
    FIXED = "Fixed Contracts"
    DOLLAR = "Fixed Dollar Risk"
    PCT = "Percentage Risk"


SIZE_FIELDS: dict[str, SizeUnit] = {}
ENUM_FIELDS: dict[str, type] = {"htf": PocTF, "ageUnit": AgeUnit, "slMode": SlMode, "sizingMode": SizingMode}
CONSTRAINTS: dict[str, tuple[float, float]] = {
    "ticksD": (1, 100000), "ticksH": (1, 100000), "ticksH1": (1, 100000), "ticksM30": (1, 100000),
    "ticksM15": (1, 100000), "zoneLimit": (1, 100), "minDays": (0, 30), "minHours": (0, 1000), "minMinutes": (0, 100000), "minPOCBars": (0, 10000), "lenA": (1, 30), "lenB": (2, 100),
    "atrLen": (1, 500), "disp": (0.1, 100), "expiry": (0, 100000), "dailyMax": (0, 1000),
    "sessStartHHMM": (0, 2359), "sessEndHHMM": (0, 2359), "rr": (0.1, 100), "buffer": (0, 1000),
    "minSL": (0, 100000), "maxSL": (0, 100000), "qty": (1, 100000), "riskDollar": (0.01, 1e9),
    "pctRisk": (0.01, 100), "maxContracts": (1, 100000), "leverage": (1, 125),
}
PORT_ONLY_FIELDS: frozenset[str] = frozenset({"leverage", "pocFromTicks"})


@dataclass
class NakedPocConfig(StrategyConfig, EntryOrderFields, EntryConfirmFields, EntryFilterFields):
    """Defaulty = Pine defaulty."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = SIZE_FIELDS
    ENUM_FIELDS: ClassVar[dict[str, type]] = {**ENUM_FIELDS, **ENTRY_ORDER_ENUMS, **ENTRY_CONFIRM_ENUMS, **ENTRY_FILTER_ENUMS}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**CONSTRAINTS, **ENTRY_ORDER_CONSTRAINTS,
                                                             **ENTRY_CONFIRM_CONSTRAINTS, **ENTRY_FILTER_CONSTRAINTS}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = (PORT_ONLY_FIELDS | ENTRY_ORDER_FIELD_NAMES | ENTRY_CONFIRM_FIELD_NAMES
                                                  | ENTRY_FILTER_FIELD_NAMES)

    # ---- 01 Footprint ---- #
    htf: PocTF = PocTF.M15
    ticksD: int = 800
    ticksH: int = 200
    ticksH1: int = 80
    ticksM30: int = 40
    ticksM15: int = 20
    zoneLimit: int = 100
    ageUnit: AgeUnit = AgeUnit.AUTO
    minDays: int = 2
    minHours: float = 4.0
    minMinutes: int = 90
    minPOCBars: int = 8
    # ---- 02 Entry ---- #
    useA: bool = True
    useB: bool = True
    useC: bool = True
    lenA: int = 3
    lenB: int = 10
    atrLen: int = 14
    disp: float = 1.5
    expiry: int = 0
    allowLong: bool = True
    allowShort: bool = True
    #: Pine `sess` "0800-2345" (Europe/Bratislava); rovnaký začiatok a koniec = celý deň
    sessStartHHMM: int = 800
    sessEndHHMM: int = 2345
    dailyMax: int = 0
    localBreak: bool = True
    # ---- 03 Risk ---- #
    rr: float = 1.5
    slMode: SlMode = SlMode.REACTION
    buffer: int = 2
    minSL: float = 0.0
    maxSL: float = 0.0
    sizingMode: SizingMode = SizingMode.FIXED
    qty: float = 1.0
    #: Pine `cashRisk`
    riskDollar: float = 200.0
    pctRisk: float = 0.5
    maxContracts: int = 50
    # ---- rozšírenia portu ---- #
    leverage: float = 1.0
    #: footprint POC zo skutočných tickov archívu (`databento/ticks/NQ_USD-trades.*`); vypnuté = z barov grafu
    pocFromTicks: bool = False

    @property
    def row_ticks(self) -> int:
        return {PocTF.D: self.ticksD, PocTF.H4: self.ticksH, PocTF.H1: self.ticksH1,
                PocTF.M30: self.ticksM30, PocTF.M15: self.ticksM15}[self.htf]

    @property
    def htf_minutes(self) -> int:
        return 1440 if self.htf is PocTF.D else int(self.htf.value)

    @property
    def age_unit(self) -> AgeUnit:
        """Jednotka veku po rozhodnutí „automaticky“ (Pine `effectiveAgeUnit`)."""
        if AgeUnit(self.ageUnit) is not AgeUnit.AUTO:
            return AgeUnit(self.ageUnit)
        return AgeUnit.HOURS if PocTF(self.htf) is PocTF.M15 else AgeUnit.DAYS

    def _problems(self) -> Iterable[str]:
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"
