"""Popisy parametrov EMA 8 / 21 CROSS 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from tradebot.core.entry_confirm import entry_confirm_params
from tradebot.core.entry_filter import entry_filter_params
from tradebot.core.entry_order import entry_order_params

__all__ = ["GROUPS", "PARAMS"]

_G0 = "📈 Signál"
_G1 = "🛡️ Stop a cieľ"
_G2 = "🕒 Obchodné okno (New York)"
_G3 = "💰 Veľkosť"
_G4 = "🎨 Graf"
_GP = "🧩 Rozšírenia portu"
_GE = "🧾 Typ vstupu (market / limit)"

GROUPS: tuple[str, ...] = (_G0, _G1, _G2, _G3, _G4, _GP, _GE)

PARAMS: dict[str, dict[str, Any]] = {
    "fastLen": dict(group=_G0, title="EMA vstupu", inline="ma",
                    tooltip="Sviečka musí zavrieť cez túto EMA (predošlá zavrela na nej alebo na druhej strane)."),
    "slowLen": dict(group=_G0, title="EMA stopu", inline="ma",
                    tooltip="Stop sa dá na hodnotu tejto EMA v momente vstupu a ďalej sa nehýbe."),
    "tradeLong": dict(group=_G0, title="Longy", inline="dir", tooltip="Zavretie nad EMA vstupu."),
    "tradeShort": dict(group=_G0, title="Shorty", inline="dir", tooltip="Zavretie pod EMA vstupu."),
    "slMode": dict(group=_G1, title="Typ stopu", inline="slm",
                   tooltip="ema = na EMA stopu v momente vstupu (zadanie); swing = za low / high posledných N barov."),
    "slLookback": dict(group=_G1, title="Lookback swingu (bary)", inline="slm",
                       tooltip="Pri stope swing: koľko posledných barov (vrátane signálneho) hľadá low / high."),
    "rrRatio": dict(group=_G1, title="Cieľ (R)", step=0.1, tooltip="Pevný cieľ v násobkoch vzdialenosti stopu."),
    "slBufferAtr": dict(group=_G1, title="Rezerva stopu za EMA (ATR)", step=0.05,
                        tooltip="Stop o toľko ATR ďalej za EMA stopu. 0 = presne na EMA."),
    "minSlAtr": dict(group=_G1, title="Min. stop (ATR)", inline="sl", step=0.05,
                     tooltip="Obchod nie, keď je stop bližšie (EMA tesne pri cene = obrovská pozícia). 0 = vypnuté."),
    "maxSlAtr": dict(group=_G1, title="Max. stop (ATR)", inline="sl", step=0.1,
                     tooltip="Obchod nie, keď je stop ďalej. 0 = vypnuté."),
    "atrLen": dict(group=_G1, title="ATR dĺžka", tooltip="Pre rezervu a limity stopu."),
    "useSession": dict(group=_G2, title="Len v okne", tooltip="Vypnuté = signály celý deň (aj noc futures)."),
    "sessStartMin": dict(group=_G2, title="Od (min po polnoci NY)", inline="ss", tooltip="570 = 9:30."),
    "sessEndMin": dict(group=_G2, title="Do (min po polnoci NY)", inline="ss", tooltip="960 = 16:00."),
    "riskDollar": dict(group=_G3, title="Riziko na obchod ($)",
                       tooltip="Počet kontraktov z rizika a vzdialenosti stopu (pri vypnutom pevnom počte)."),
    "showEma": dict(group=_G4, title="Kresliť EMA", tooltip="EMA vstupu (oranžová) a stopu (modrá)."),
    "leverage": dict(group=_GP, title="Páka", tooltip="Páka pre Freqtrade futures."),
}
PARAMS.update(entry_order_params(_GE))
PARAMS.update(entry_confirm_params(_GE))
PARAMS.update(entry_filter_params(_GE))
