"""Config AOS 025 Double Top Bottom Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `025_Double_Top_Bottom_Pro_SK_v1_0.pine` (len lokálne). Vstup: potvrdený pivot low (5 / 5) do `tol` = 0,5 × ATR(14) od predošlého pivotu low a close nad close spred `k` sviečok → long; zrkadlovo short.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosDoubleTopConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosDoubleTopConfig(StrategyConfig, FrameFields):
    """Config AOS 025 Double Top Bottom Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "k": (1, 50), "tol": (0.01, 10.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    k: int = 5
    tol: float = 0.5
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
