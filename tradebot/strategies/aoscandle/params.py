"""Popisy parametrov AOS 005 a AOS 006 (sviečkový trailing) pre formulár webapp."""

from __future__ import annotations

from typing import Any

__all__ = ["GROUPS", "PARAMS", "candle_params"]

_G1 = "01 – Vstup"
_G2 = "02 – Riadenie pozície"
_G3 = "03 – Čas"
_G4 = "04 – Zobrazenie"
_GP = "🧩 Rozšírenia portu"

GROUPS: tuple[str, ...] = (_G1, _G2, _G3, _G4, _GP)


def candle_params() -> dict[str, dict[str, Any]]:
    return {
        "allowL": dict(group=_G1, title="LONG", inline="dir"),
        "allowS": dict(group=_G1, title="SHORT", inline="dir"),
        "fixedQty": dict(group=_G2, title="Pevný počet kontraktov", inline="q",
                         tooltip="Pine obchoduje vždy `qty` kontraktov; vypnuté = počet z rizika na obchod."),
        "qty": dict(group=_G2, title="Počet kontraktov", inline="q"),
        "buffer": dict(group=_G2, title="Odstup SL v tickoch", tooltip="Stop o toľko tickov za low / high sviečky."),
        "trailMode": dict(group=_G2, title="Trailing",
                          tooltip="Stop sa posunie za každú uzavretú sviečku, alebo len za sviečky v smere obchodu."),
        "useTP": dict(group=_G2, title="Fixný TP", inline="tp"),
        "rr": dict(group=_G2, title="RR", inline="tp", step=0.1),
        "useSession": dict(group=_G3, title="Filter obchodných hodín"),
        "sessStartHHMM": dict(group=_G3, title="Od (HHMM, SR)", inline="ss", tooltip="800 = 8:00 Bratislava."),
        "sessEndHHMM": dict(group=_G3, title="Do (HHMM, SR)", inline="ss", tooltip="2345 = 23:45 Bratislava."),
        "riskDollar": dict(group=_GP, title="Riziko na obchod ($)", tooltip="Pri vypnutom pevnom počte kontraktov."),
        "leverage": dict(group=_GP, title="Páka", tooltip="Páka pre Freqtrade futures."),
    }


PARAMS: dict[str, dict[str, Any]] = {
    "mode": dict(group=_G1, title="Vstupná línia", tooltip="Zavretie cez EMA, cez VWAP, cez jednu z nich, alebo cez jednu a nad oboma."),
    "len": dict(group=_G1, title="Dĺžka EMA"),
    "anchor": dict(group=_G1, title="Ukotvenie VWAP", tooltip="Denný = od 18:00 New York (obchodný deň CME)."),
    **candle_params(),
    "showLine": dict(group=_G4, title="Kresliť EMA a VWAP"),
}
