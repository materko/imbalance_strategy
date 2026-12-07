"""Popisy parametrov ORB GAP & GO pre formulár webapp."""

from __future__ import annotations

from typing import Any

from tradebot.core.entry_confirm import entry_confirm_params
from tradebot.core.entry_filter import entry_filter_params
from tradebot.core.entry_order import entry_order_params

__all__ = ["GROUPS", "PARAMS"]

_G0 = "🕘 Opening range a čas (New York, HHMM)"
_G1 = "🎯 Prieraz a filtre"
_G2 = "🛡️ Stop, cieľ a koniec"
_G3 = "💰 Veľkosť"
_G4 = "🎨 Vizualizácia"
_G5 = "🧩 Rozšírenia portu"
_GE = "🧾 Typ vstupu (market / limit)"

GROUPS: tuple[str, ...] = (_G0, _G1, _G2, _G3, _G4, _G5, _GE)

PARAMS: dict[str, dict[str, Any]] = {
    "orStart": dict(group=_G0, title="Začiatok OR (HHMM)", inline="or", tooltip="930 = 9:30 New York (15:30 SEČ)."),
    "orMinutes": dict(group=_G0, title="Dĺžka OR (min)", inline="or",
                      tooltip="30 = 9:30–10:00. Výskum: 30 min držalo najlepšie, 20–25 min slabšie."),
    "lastEntry": dict(group=_G0, title="Prieraz najneskôr (HHMM)", inline="t",
                      tooltip="Bar s otvorením od tohto času už prieraz nehľadá (1330 = posledný 15m bar 13:15)."),
    "exitTime": dict(group=_G0, title="Všetko von (HHMM)", inline="t",
                     tooltip="Bar, ktorý končí od tohto času, zavrie pozíciu (1545 na 15m = zavretie o 15:45)."),
    "allowLong": dict(group=_G1, title="Long", inline="dir", tooltip="Obchodovať prieraz nad OR."),
    "allowShort": dict(group=_G1, title="Short", inline="dir", tooltip="Obchodovať prieraz pod OR."),
    "breakBuffer": dict(group=_G1, title="Rezerva prierazu (× šírka OR)", step=0.05,
                        tooltip="Zavretie musí byť za OR aspoň o toľko šírok OR. Prvé také zavretie je pokus dňa."),
    "gapFilter": dict(group=_G1, title="Filter gapu", inline="gap", options=[0, 1, 2],
                      tooltip="0 = vypnutý, 1 = len v smere gapu (otvorenie 9:30 voči zavretiu predošlého dňa 16:00), "
                              "2 = len proti gapu. Výskum: smer gapu je najsilnejší filter ORB na MNQ."),
    "gapMinAtr": dict(group=_G1, title="Gap aspoň (× denný rozsah)", inline="gap", step=0.05,
                      tooltip="Najmenší gap v násobkoch priemerného denného rozsahu seansy 9:30–16:00."),
    "atrDays": dict(group=_G1, title="Denný rozsah: dní", tooltip="Z koľkých hotových seáns sa ráta priemerný rozsah."),
    "orBodyFilter": dict(group=_G1, title="Filter tela OR", options=[0, 1, 2],
                         tooltip="0 = vypnutý, 1 = OR zavrel v smere prierazu (zavretie posledného baru OR voči "
                                 "otvoreniu prvého), 2 = proti."),
    "stopMode": dict(group=_G2, title="Stop", options=[0, 1, 2], inline="sl",
                     tooltip="0 = stred OR, 1 = druhá strana OR, 2 = šírka OR × násobok od vstupu."),
    "stopWidth": dict(group=_G2, title="Násobok šírky OR", inline="sl", step=0.05, tooltip="Len pri stope 2."),
    "rr": dict(group=_G2, title="RR (cieľ × stop)", step=0.05,
               tooltip="0,33 = cieľ tretina stopu: vysoká úspešnosť, malý zisk na obchod."),
    "minStopPct": dict(group=_G2, title="Stop aspoň (% ceny)", step=0.01,
                       tooltip="Tesnejší stop = bez obchodu: náklady a sklz by zjedli malý cieľ."),
    "riskDollar": dict(group=_G3, title="Riziko na obchod ($)", tooltip="Počet kontraktov sa ráta zo stopu tak, aby strata na SL bola najviac toľko."),
    "drawRange": dict(group=_G4, title="Kresliť OR", tooltip="Box opening range."),
    "leverage": dict(group=_G5, title="Páka", tooltip="Páka pre Freqtrade futures."),
}
PARAMS.update(entry_order_params(_GE))
PARAMS.update(entry_confirm_params(_GE))
PARAMS.update(entry_filter_params(_GE))
