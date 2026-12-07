"""Config NY RANGE 1.0 (Pine „NY Channel Breakout“, NY-CH) — prieraz kanála z pivotov po otvorení New Yorku.

Zadanie používateľa 16. 11. 2026 (Pine skript „NY Channel Breakout“, v repozitári pod menom RANGE; kľúč `range`
už nesie Range Breakout, preto `nyrange`). Pravidlá:

  * **okno** — bary s otvorením `openH:openM` ≤ t < `endH:endM` (New York); prvý bar okna je nový deň,
  * **kanál** — posledné dva potvrdené pivot high a dva pivot low (`pivLen` barov vľavo aj vpravo) s pivotom od
    otvorenia okna a po poslednom resete; horná / dolná čiara cez ne, premietnutá na aktuálny bar; platí, keď je
    horná nad dolnou a od posledného bodu neuplynulo viac než `maxAge` barov,
  * **smer** (`dirMode`) — oba, len proti sklonu kanála (z klesajúceho long, zo stúpajúceho short) alebo len v smere,
  * **prieraz** — prvé zavretie baru nad hornou / pod dolnou čiarou (predošlé zavretie bolo vnútri),
  * **objem** (`volMode`) — objem baru prierazu nad predošlým barom, nad každým z `volN` predošlých, nad priemerom
    `volN` × `volMult`, nad každým barom od otvorenia okna, alebo vypnutý,
  * **vstup** — market na zavretí, najviac `maxTrades` za deň, len bez pozície; po vstupe sa kanál zmaže,
  * **stop** — najnižšie low / najvyššie high `slLook` barov − / + `slBuf` bodov; **cieľ** `rr` × riziko (`useTP`),
  * **posun stopu cez MA** (`useMA`) — stop ide za MA (`maType`, `maLen`) − / + `maBuf`, len smerom k zisku, hneď
    alebo po zisku `actR` × riziko,
  * **koniec okna** (`closeEnd`) — bar s otvorením od `endH:endM` zavrie pozíciu.

Pine vstup `tz` (časové pásmo) port nemá — okno je vždy New York (`REMOVED_INPUTS`). Rezervy `slBuf`, `maBuf` sú
v cenových bodoch ako v Pine.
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

__all__ = ["NyRangeConfig", "DirMode", "VolMode", "MaType", "MaAct", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


class DirMode(str, Enum):
    BOTH = "Oba smery"
    AGAINST = "Len proti sklonu kanála"
    WITH = "Len v smere sklonu kanála"


class VolMode(str, Enum):
    PREV = "Predošlá sviečka"
    EACH_N = "Každá z X predošlých sviečok"
    AVG_N = "Priemer X sviečok × násobok"
    SESSION = "Každá sviečka od open NY"
    OFF = "Vypnuté"


class MaType(str, Enum):
    SMA = "SMA"
    EMA = "EMA"
    WMA = "WMA"
    VWMA = "VWMA"


class MaAct(str, Enum):
    NOW = "Hneď po vstupe"
    AFTER_R = "Po dosiahnutí X R"


SIZE_FIELDS: dict[str, SizeUnit] = {}
ENUM_FIELDS: dict[str, type] = {"dirMode": DirMode, "volMode": VolMode, "maType": MaType, "maAct": MaAct}
CONSTRAINTS: dict[str, tuple[float, float]] = {
    "openH": (0, 23), "openM": (0, 59), "endH": (0, 23), "endM": (0, 59),
    "pivLen": (1, 50), "maxAge": (0, 1000), "maxTrades": (1, 50),
    "volN": (1, 200), "volMult": (0.1, 20.0), "slLook": (1, 100), "slBuf": (0.0, 100000.0),
    "rr": (0.1, 50.0), "maLen": (1, 500), "maBuf": (0.0, 100000.0), "actR": (0.1, 50.0),
    "riskDollar": (0, 100000), "leverage": (1, 125),
}
PORT_ONLY_FIELDS: frozenset[str] = frozenset({"riskDollar", "leverage", "drawChannel"})


@dataclass
class NyRangeConfig(StrategyConfig, EntryOrderFields, EntryConfirmFields, EntryFilterFields):
    """Prieraz kanála z pivotov po otvorení New Yorku, stop za sviečkami prierazu, cieľ v R, voliteľne stop cez MA."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = SIZE_FIELDS
    ENUM_FIELDS: ClassVar[dict[str, type]] = {**ENUM_FIELDS, **ENTRY_ORDER_ENUMS, **ENTRY_CONFIRM_ENUMS, **ENTRY_FILTER_ENUMS}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**CONSTRAINTS, **ENTRY_ORDER_CONSTRAINTS,
                                                              **ENTRY_CONFIRM_CONSTRAINTS, **ENTRY_FILTER_CONSTRAINTS}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = (PORT_ONLY_FIELDS | ENTRY_ORDER_FIELD_NAMES | ENTRY_CONFIRM_FIELD_NAMES
                                                  | ENTRY_FILTER_FIELD_NAMES)

    # ---- 🕘 Session (New York) ------------------------------------------------------- #
    openH: int = 9
    openM: int = 30
    endH: int = 12
    endM: int = 0
    closeEnd: bool = True
    # ---- 📐 Kanál ------------------------------------------------------------------------- #
    pivLen: int = 3
    #: max. barov od posledného bodu kanála (0 = vypnuté)
    maxAge: int = 60
    dirMode: DirMode = DirMode.BOTH
    # ---- 🎯 Vstup ------------------------------------------------------------------------- #
    allowLong: bool = True
    allowShort: bool = True
    maxTrades: int = 3
    # ---- 📊 Objem breakout sviečky ------------------------------------------------------ #
    volMode: VolMode = VolMode.PREV
    volN: int = 5
    volMult: float = 1.0
    # ---- 🛡️ Stop-loss --------------------------------------------------------------------- #
    slLook: int = 1
    #: rezerva SL v cenových bodoch
    slBuf: float = 0.0
    # ---- 🏁 Take-profit ------------------------------------------------------------------- #
    useTP: bool = True
    rr: float = 2.0
    # ---- 〰️ Posúvanie SL cez MA ----------------------------------------------------------- #
    useMA: bool = False
    maType: MaType = MaType.EMA
    maLen: int = 20
    maBuf: float = 0.0
    maAct: MaAct = MaAct.NOW
    actR: float = 1.0
    # ---- 💰 Veľkosť (rozšírenie portu; Pine obchoduje 1 kontrakt) ------------------------ #
    riskDollar: float = 500.0
    # ---- 🎨 Vizualizácia ------------------------------------------------------------------ #
    drawChannel: bool = True
    # ---- rozšírenia portu ----------------------------------------------------------------- #
    leverage: float = 1.0

    def _problems(self) -> Iterable[str]:
        if int(self.endH) * 60 + int(self.endM) <= int(self.openH) * 60 + int(self.openM):
            yield f"koniec obchodovania {self.endH}:{int(self.endM):02d} musí byť po open {self.openH}:{int(self.openM):02d}"
        if not (self.allowLong or self.allowShort):
            yield "zapni aspoň jeden smer (allowLong / allowShort)"
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"
