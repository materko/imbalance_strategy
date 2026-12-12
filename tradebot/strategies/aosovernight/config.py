"""Config AOS 035 Overnight Drift Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `035_Overnight_Drift_Pro_SK_v1_0.pine` (len lokálne). Vstup: prvá sviečka okna 18:00–20:00 NY: close nad EMA(20) → long, pod ňou → short. Obchodné hodiny portu sú predvolene vypnuté (Pine README).
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosOvernightConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosOvernightConfig(StrategyConfig, FrameFields):
    """Config AOS 035 Overnight Drift Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "winStart": (0, 2359), "winEnd": (0, 2400), "n": (2, 500)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    winStart: int = 1800              # Pine `s` "1800-2000", America/New_York
    winEnd: int = 2000
    n: int = 20
    useSession: bool = False          # Pine README: pri Overnight Drift upraviť spoločné obchodné hodiny
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
