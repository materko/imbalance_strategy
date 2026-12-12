"""Config AOS 005 EMA / VWAP Candle Trailing Pro 1.0 (katalóg AOS 11. 12. 2026).

Pine predloha `EMA_VWAP_Candle_Trailing_Pro_SK_v1_0.pine` (len lokálne):
  * **vstup** — zavretie cez EMA `len` (`mode` EMA), cez VWAP (VWAP), cez jednu z nich, alebo cez jednu z nich
    a nad oboma (EMA aj VWAP); na bare resetu VWAP sa VWAP signál neráta,
  * **stop** — za low (short: high) signálnej sviečky o `buffer` tickov, aspoň tick pod zavretím,
  * **trailing** — po každej ďalšej uzavretej sviečke (predvolene len rastovej pri longu) sa stop posunie za jej low;
    len uťahuje (výnimka z predvolieb testov „bez trailingu“: trailing je jadro stratégie, rozhodnutie 12. 12. 2026),
  * **cieľ** — predvolene žiadny (`useTP` = false), inak `rr` R.

Spoločné polia s AOS 006 Momentum Candle Trailing Pro sú v `CandleFields`."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosvwap.config import Anchor

__all__ = ["AosCandleConfig", "CandleFields", "LineMode", "TrailMode", "CONFIG_DIR", "CANDLE_CONSTRAINTS"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


class LineMode(str, Enum):
    EMA = "EMA"
    VWAP = "VWAP"
    EITHER = "EMA alebo VWAP"
    BOTH = "EMA aj VWAP"


class TrailMode(str, Enum):
    WITH = "Sviečky v smere"
    EVERY = "Každá sviečka"


CANDLE_CONSTRAINTS: dict[str, tuple[float, float]] = {
    "buffer": (0, 1000),
    "rr": (0.1, 20.0),
    "sessStartHHMM": (0, 2359),
    "sessEndHHMM": (0, 2400),
    "riskDollar": (0, 100000),
    "leverage": (1, 125),
}


@dataclass
class CandleFields:
    """Polia spoločné pre AOS 005 a 006 — názvy a defaulty z Pine."""

    allowL: bool = True
    allowS: bool = True
    buffer: int = 1
    trailMode: TrailMode = TrailMode.WITH
    useTP: bool = False
    rr: float = 2.0
    useSession: bool = False
    sessStartHHMM: int = 800          # Pine `sess` "0800-2345", Europe/Bratislava
    sessEndHHMM: int = 2345
    fixedQty: bool = True             # Pine `qty` = 1 kontrakt; test smernice (§17) ho vypne a ráta z `riskDollar`
    riskDollar: float = 500.0
    leverage: float = 1.0

    def _candle_problems(self) -> Iterable[str]:
        if not (self.allowL or self.allowS):
            yield "zapni aspoň jeden smer (long alebo short)"
        if self.useSession and self.sessEndHHMM == self.sessStartHHMM:
            yield "obchodné okno má nulovú dĺžku"
        if self.leverage < 1:
            yield f"leverage={self.leverage} musí byť >= 1"


@dataclass
class AosCandleConfig(StrategyConfig, CandleFields):
    """Config AOS 005 EMA / VWAP Candle Trailing Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": LineMode, "anchor": Anchor, "trailMode": TrailMode}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**CANDLE_CONSTRAINTS, "len": (1, 1000)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar"})

    mode: LineMode = LineMode.EMA
    len: int = 50
    anchor: Anchor = Anchor.DAY
    showLine: bool = True

    def _problems(self) -> Iterable[str]:
        yield from self._candle_problems()
