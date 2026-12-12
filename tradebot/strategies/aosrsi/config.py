"""Config AOS 002 RSI Momentum Pro 1.1 (katalóg AOS 11. 12. 2026).

Pine predloha `RSI_Momentum_Pro_SK_v1_1.pine` (len lokálne):
  * **vstup** — RSI(`len`) prekríži `mid` (50) nahor a je pod `upper` → long; nadol a nad `lower` → short,
  * **stop** — ATR × `atrMult` (alebo pevne `slPts` bodov, alebo za posledný pivot + tick),
  * **výstup** (`exitMode`, predvolene RSI trailing) — po dosiahnutí `upper` (short `lower`) sa sleduje extrém RSI
    a pozícia sa zavrie, keď RSI klesne o `trailGap` pod extrém; ďalej RSI cieľ, pevné RR, ATR cieľ a kombinácie,
  * **ochrana zisku** — posun stopu na vstup pri `beAt` R a postupné uzamykanie od `lockAt` R (zisk zo zavretí).
Trailing a ochrana zisku sú výnimkou z predvolieb testov „bez trailingu“ (rozhodnutie používateľa 12. 12. 2026)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

__all__ = ["AosRsiConfig", "ExitMode", "RsiSl", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


class RsiSl(str, Enum):
    OFF = "Vypnutý"
    FIXED = "Fixný"
    ATR = "ATR"
    SWING = "Swing"


class ExitMode(str, Enum):
    RSI_TARGET = "RSI cieľ"
    RSI_TRAIL = "RSI trailing"
    RR = "Fixný RR"
    ATR = "ATR cieľ"
    RSI_TARGET_RR = "RSI cieľ + RR"
    RSI_TRAIL_RR = "RSI trailing + RR"


@dataclass
class AosRsiConfig(StrategyConfig):
    """Config AOS 002 RSI Momentum Pro 1.1."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"slMode": RsiSl, "exitMode": ExitMode}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {
        "len": (1, 200), "mid": (1, 99), "upper": (1, 100), "lower": (0, 99), "atrLen": (1, 200),
        "atrMult": (0.1, 20.0), "swingLen": (1, 50), "trailGap": (0.1, 50.0), "rr": (0.1, 20.0), "tpAtr": (0.1, 50.0),
        "beAt": (0.1, 20.0), "beTicks": (0, 1000), "lockAt": (0.1, 50.0), "lockFirst": (0.0, 50.0),
        "lockStep": (0.1, 20.0), "timeBars": (1, 10000), "slPts": (0.01, 100000.0),
        "sessStartHHMM": (0, 2359), "sessEndHHMM": (0, 2400), "riskDollar": (0, 100000), "leverage": (1, 125)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar"})

    len: int = 14
    mid: float = 50.0
    upper: float = 70.0
    lower: float = 30.0
    allowL: bool = True
    allowS: bool = True
    useSession: bool = False
    sessStartHHMM: int = 800
    sessEndHHMM: int = 2345
    opp: bool = False
    fixedQty: bool = True             # Pine `qty` = 1 kontrakt; test smernice (§17) ho vypne a ráta z `riskDollar`
    slMode: RsiSl = RsiSl.ATR
    atrLen: int = 14
    atrMult: float = 1.5
    swingLen: int = 3
    slPts: float = 50.0
    exitMode: ExitMode = ExitMode.RSI_TRAIL
    trailGap: float = 5.0
    rr: float = 2.0
    tpAtr: float = 3.0
    beOn: bool = True
    beAt: float = 1.0
    beTicks: int = 0
    lockOn: bool = True
    lockAt: float = 2.0
    lockFirst: float = 1.0
    lockStep: float = 1.0
    timeOn: bool = False
    timeBars: int = 20
    riskDollar: float = 500.0
    leverage: float = 1.0

    def _problems(self) -> Iterable[str]:
        if not (self.lower < self.mid < self.upper):
            yield f"musí platiť lower < mid < upper ({self.lower:g} < {self.mid:g} < {self.upper:g})"
        if RsiSl(self.slMode) is RsiSl.OFF:
            yield "slMode Vypnutý port nemá — naživo je SL u brokera povinný (DAILY_STOP)"
        if not (self.allowL or self.allowS):
            yield "zapni aspoň jeden smer (long alebo short)"
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"
