"""Popisy parametrov AOS 003 EMA Trend Pro 1.1 a AOS 004 VWAP Trend Pro 1.0 pre formulár webapp (skupiny ako v Pine)."""

from __future__ import annotations

from typing import Any

__all__ = ["GROUPS", "PARAMS", "trend_params"]

_G1 = "01 Signál"
_G2 = "02 Obchodovanie"
_G3 = "03 Riziko a výstupy"
_G4 = "04 Zobrazenie"
_GP = "🧩 Rozšírenia portu"

GROUPS: tuple[str, ...] = (_G1, _G2, _G3, _G4, _GP)


def trend_params(line: str) -> dict[str, dict[str, Any]]:
    """Spoločné polia; `line` = „EMA“ alebo „VWAP“."""
    return {
        "a": dict(group=_G1, title="A – Cross", inline="m1", tooltip=f"Zavretie cez {line} 1."),
        "b": dict(group=_G1, title="B – Pullback", inline="m1",
                  tooltip=f"{line} 1 stúpa, predošlé zavretie nad ňou, bar sa jej dotkne a zavrie nad ňou rastovou sviečkou."),
        "c": dict(group=_G1, title="C – Retest", inline="m2", tooltip="Po crosse do N barov dotyk a zavretie na správnej strane."),
        "d": dict(group=_G1, title=f"D – Cross dvoch {line}", inline="m2", tooltip=f"{line} 1 cez {line} 2."),
        "lineFilter": dict(group=_G1, title=f"Filter smeru {line} 1 / {line} 2 pre A–C",
                           tooltip=f"Long len pri {line} 1 nad {line} 2, short zrkadlovo."),
        "mode": dict(group=_G1, title="Kombinácia", tooltip="Stačí jeden zapnutý model, alebo všetky naraz."),
        "slopeBars": dict(group=_G1, title=f"Sklon {line} – počet sviečok", tooltip="Pullback chce čiaru vyššie / nižšie ako pred N sviečkami."),
        "retestBars": dict(group=_G1, title="Platnosť retestu (sviečky)"),
        "longOn": dict(group=_G2, title="Povoliť LONG", inline="dir"),
        "shortOn": dict(group=_G2, title="Povoliť SHORT", inline="dir"),
        "useSession": dict(group=_G2, title="Obmedziť obchodné hodiny"),
        "sessStartHHMM": dict(group=_G2, title="Od (HHMM, SEČ/SELČ)", inline="ss", tooltip="800 = 8:00 Bratislava."),
        "sessEndHHMM": dict(group=_G2, title="Do (HHMM, SEČ/SELČ)", inline="ss", tooltip="2345 = 23:45 Bratislava."),
        "fixedQty": dict(group=_G2, title="Pevný počet kontraktov", inline="q",
                         tooltip="Pine obchoduje vždy `qty` kontraktov; vypnuté = počet z rizika na obchod."),
        "qty": dict(group=_G2, title="Počet kontraktov", inline="q"),
        "slMode": dict(group=_G3, title="Typ SL", tooltip="ATR × násobok, pevne v bodoch, alebo k poslednému pivotu."),
        "atrLen": dict(group=_G3, title="ATR perióda", inline="atr"),
        "atrMult": dict(group=_G3, title="ATR násobok SL", inline="atr", step=0.1),
        "fixedSL": dict(group=_G3, title="Fixný SL (body)"),
        "pivotLen": dict(group=_G3, title="Swing pivot"),
        "useTP": dict(group=_G3, title="Použiť fixný TP", inline="tp"),
        "rr": dict(group=_G3, title="RR", inline="tp", step=0.1),
        "opp": dict(group=_G3, title=f"Výstup pri opačnom prerazení {line}"),
        "oppMA": dict(group=_G3, title=f"Výstup pri opačnom crosse dvoch {line}"),
        "showLine": dict(group=_G4, title=f"Kresliť {line}"),
        "riskDollar": dict(group=_GP, title="Riziko na obchod ($)", tooltip="Pri vypnutom pevnom počte kontraktov."),
        "leverage": dict(group=_GP, title="Páka", tooltip="Páka pre Freqtrade futures."),
    }


PARAMS: dict[str, dict[str, Any]] = {
    "len": dict(group=_G1, title="Dĺžka EMA", inline="len"),
    "len2": dict(group=_G1, title="Dĺžka druhej EMA", inline="len"),
    **trend_params("EMA"),
}
