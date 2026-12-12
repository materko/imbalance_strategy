"""Config AOS 003 EMA Trend Pro 1.1 — cross, pullback, retest a cross dvoch EMA (katalóg AOS 11. 12. 2026).

Pine predloha `EMA_Trend_Pro_SK_v1_1.pine` (len lokálne, do repozitára nejde). Modely:
  * **A cross** — zavretie cez EMA `len`,
  * **B pullback** (predvolený) — EMA stúpa (oproti `slopeBars` barom späť), predošlé zavretie nad EMA, bar sa EMA
    dotkne a zavrie nad ňou ako rastová sviečka; short zrkadlovo,
  * **C retest** — po crosse do `retestBars` barov dotyk EMA a zavretie na správnej strane rastovou sviečkou,
  * **D cross dvoch EMA** — EMA `len` cez EMA `len2`.
Stop ATR × `atrMult` (alebo pevný v bodoch, alebo za posledný pivot), cieľ `rr` R; posun na vstup, uzamykanie zisku
a trailing predloha má predvolene vypnuté — port ich nemá (`meta.REMOVED_INPUTS`).

Spoločné polia s AOS 004 VWAP Trend Pro sú v `AosTrendFields`; VWAP config ich dedí."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

__all__ = ["AosEmaConfig", "AosTrendFields", "Combine", "SlMode", "CONFIG_DIR", "TREND_CONSTRAINTS"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


class Combine(str, Enum):
    ANY = "Stačí jeden model"
    ALL = "Všetky zapnuté modely"


class SlMode(str, Enum):
    ATR = "ATR"
    FIXED = "Fixný v bodoch"
    SWING = "Swing"


TREND_CONSTRAINTS: dict[str, tuple[float, float]] = {
    "slopeBars": (1, 100),
    "retestBars": (1, 200),
    "sessStartHHMM": (0, 2359),
    "sessEndHHMM": (0, 2400),
    "atrLen": (1, 200),
    "atrMult": (0.1, 20.0),
    "fixedSL": (0.01, 10000.0),
    "pivotLen": (1, 50),
    "rr": (0.1, 20.0),
    "riskDollar": (0, 100000),
    "leverage": (1, 125),
}


@dataclass
class AosTrendFields:
    """Polia spoločné pre AOS 003 (EMA) a 004 (VWAP) — názvy a defaulty z Pine."""

    a: bool = False
    b: bool = True
    c: bool = False
    d: bool = False
    lineFilter: bool = False          # Pine `emaFilter` / `vwapFilter`
    mode: Combine = Combine.ANY
    slopeBars: int = 3
    retestBars: int = 10
    longOn: bool = True
    shortOn: bool = True
    useSession: bool = True
    sessStartHHMM: int = 800          # Pine `sess` "0800-2345", Europe/Bratislava
    sessEndHHMM: int = 2345
    slMode: SlMode = SlMode.ATR
    atrLen: int = 14
    atrMult: float = 1.5
    fixedSL: float = 30.0
    pivotLen: int = 3
    useTP: bool = True
    rr: float = 2.0
    opp: bool = False                 # výstup pri opačnom prerazení čiary
    oppMA: bool = False               # výstup pri opačnom crosse dvoch čiar
    fixedQty: bool = True             # Pine `qty` = 1 kontrakt; test smernice (§17) ho vypne a ráta z `riskDollar`
    riskDollar: float = 500.0
    showLine: bool = True
    leverage: float = 1.0

    def _trend_problems(self) -> Iterable[str]:
        if not (self.a or self.b or self.c or self.d):
            yield "zapni aspoň jeden model (A, B, C alebo D)"
        if not (self.longOn or self.shortOn):
            yield "zapni aspoň jeden smer (long alebo short)"
        if self.useSession and self.sessEndHHMM == self.sessStartHHMM:
            yield "obchodné okno má nulovú dĺžku"
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"


@dataclass
class AosEmaConfig(StrategyConfig, AosTrendFields):
    """Config AOS 003 EMA Trend Pro 1.1."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": Combine, "slMode": SlMode}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**TREND_CONSTRAINTS, "len": (1, 500), "len2": (1, 1000)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar"})

    len: int = 50
    len2: int = 200

    def _problems(self) -> Iterable[str]:
        yield from self._trend_problems()
        if self.d and self.len == self.len2:
            yield "model D potrebuje dve rôzne EMA (len ≠ len2)"
