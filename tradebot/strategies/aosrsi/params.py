"""Popisy parametrov AOS 002 RSI Momentum Pro 1.1 pre formulár webapp (skupiny ako v Pine)."""

from __future__ import annotations

from typing import Any

__all__ = ["GROUPS", "PARAMS"]

_G1 = "01 RSI"
_G2 = "02 Obchodovanie"
_G3 = "03 Riziko"
_G5 = "05 Výstupy"
_G6 = "06 Ochrana zisku"
_GP = "🧩 Rozšírenia portu"

GROUPS: tuple[str, ...] = (_G1, _G2, _G3, _G5, _G6, _GP)

PARAMS: dict[str, dict[str, Any]] = {
    "len": dict(group=_G1, title="Dĺžka RSI"),
    "mid": dict(group=_G1, title="Vstupná hranica RSI"),
    "upper": dict(group=_G1, title="Výstup LONG", inline="ul"),
    "lower": dict(group=_G1, title="Výstup SHORT", inline="ul"),
    "allowL": dict(group=_G2, title="Povoliť LONG", inline="dir"),
    "allowS": dict(group=_G2, title="Povoliť SHORT", inline="dir"),
    "useSession": dict(group=_G2, title="Obmedziť obchodné hodiny"),
    "sessStartHHMM": dict(group=_G2, title="Od (HHMM, SEČ/SELČ)", inline="ss"),
    "sessEndHHMM": dict(group=_G2, title="Do (HHMM, SEČ/SELČ)", inline="ss"),
    "opp": dict(group=_G2, title="Zatvoriť pri opačnom signále"),
    "fixedQty": dict(group=_G3, title="Pevný počet kontraktov", inline="q"),
    "qty": dict(group=_G3, title="Počet kontraktov", inline="q"),
    "slMode": dict(group=_G3, title="Typ stop lossu"),
    "atrLen": dict(group=_G3, title="ATR perióda", inline="atr"),
    "atrMult": dict(group=_G3, title="ATR násobok SL", inline="atr", step=0.1),
    "swingLen": dict(group=_G3, title="Swing pivot"),
    "slPts": dict(group=_G3, title="Stop loss v bodoch"),
    "exitMode": dict(group=_G5, title="Typ výstupu"),
    "trailGap": dict(group=_G5, title="Odstup RSI trailing", step=0.5),
    "rr": dict(group=_G5, title="Fixný RR", inline="t", step=0.1),
    "tpAtr": dict(group=_G5, title="ATR násobok TP", inline="t", step=0.1),
    "timeOn": dict(group=_G5, title="Časový výstup", inline="tm"),
    "timeBars": dict(group=_G5, title="Max. počet sviečok", inline="tm"),
    "beOn": dict(group=_G6, title="Break-even", inline="be"),
    "beAt": dict(group=_G6, title="Aktivácia BE (R)", inline="be", step=0.1),
    "beTicks": dict(group=_G6, title="BE posun v tickoch"),
    "lockOn": dict(group=_G6, title="Postupné uzamykanie zisku"),
    "lockAt": dict(group=_G6, title="Prvé uzamknutie pri R", inline="lk", step=0.1),
    "lockFirst": dict(group=_G6, title="Prvý uzamknutý zisk R", inline="lk", step=0.1),
    "lockStep": dict(group=_G6, title="Krok uzamykania R", step=0.1),
    "riskDollar": dict(group=_GP, title="Riziko na obchod ($)", tooltip="Pri vypnutom pevnom počte kontraktov."),
    "leverage": dict(group=_GP, title="Páka", tooltip="Páka pre Freqtrade futures."),
}
