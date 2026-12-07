"""Popisy parametrov NY RANGE (Pine „NY Channel Breakout“) pre formulár webapp."""

from __future__ import annotations

from typing import Any

from tradebot.core.entry_confirm import entry_confirm_params
from tradebot.core.entry_filter import entry_filter_params
from tradebot.core.entry_order import entry_order_params

__all__ = ["GROUPS", "PARAMS"]

_G0 = "🕘 Session (New York)"
_G1 = "📐 Kanál"
_G2 = "🎯 Vstup"
_G3 = "📊 Objem breakout sviečky"
_G4 = "🛡️ Stop-loss"
_G5 = "🏁 Take-profit"
_G6 = "〰️ Posúvanie SL cez MA"
_G7 = "💰 Veľkosť"
_G8 = "🎨 Vizualizácia"
_G9 = "🧩 Rozšírenia portu"
_GE = "🧾 Typ vstupu (market / limit)"

GROUPS: tuple[str, ...] = (_G0, _G1, _G2, _G3, _G4, _G5, _G6, _G7, _G8, _G9, _GE)

PARAMS: dict[str, dict[str, Any]] = {
    "openH": dict(group=_G0, title="Open NY – hodina", inline="open", tooltip="9:30 New York = 15:30 u nás; letný / zimný čas sa rieši sám."),
    "openM": dict(group=_G0, title="minúta", inline="open", tooltip="Minúta otvorenia okna."),
    "endH": dict(group=_G0, title="Koniec obchodovania – hodina", inline="end", tooltip="Od tohto času sa nevstupuje (New York)."),
    "endM": dict(group=_G0, title="minúta", inline="end", tooltip="Minúta konca okna."),
    "closeEnd": dict(group=_G0, title="Zavrieť pozíciu na konci obchodovania",
                     tooltip="Bar s otvorením od konca okna zavrie otvorenú pozíciu."),
    "pivLen": dict(group=_G1, title="Pivot dĺžka (sviečky)",
                   tooltip="Swing high = high vyšší ako X sviečok vľavo aj vpravo. Väčšie číslo = menej, ale výraznejšie "
                           "body kanála. Pivot je potvrdený až X sviečok po ňom."),
    "maxAge": dict(group=_G1, title="Max. sviečok od posledného bodu kanála",
                   tooltip="Starší kanál sa neobchoduje. 0 = vypnuté."),
    "dirMode": dict(group=_G1, title="Smer obchodu",
                    tooltip="Proti sklonu = z klesajúceho kanála len long, zo stúpajúceho len short. V smere sklonu = "
                            "naopak. Pri jednom smere musia mať obe čiary rovnaký sklon."),
    "allowLong": dict(group=_G2, title="Povoliť long", inline="dir", tooltip="Prieraz nad hornú čiaru."),
    "allowShort": dict(group=_G2, title="Povoliť short", inline="dir", tooltip="Prieraz pod dolnú čiaru."),
    "maxTrades": dict(group=_G2, title="Max. obchodov za deň", tooltip="Po každom vstupe sa kanál zmaže a hľadá sa nový."),
    "volMode": dict(group=_G3, title="Objem musí byť vyšší ako",
                    tooltip="Objem sviečky prierazu voči predošlej sviečke, každej z X predošlých, ich priemeru × "
                            "násobok alebo každej sviečke od open NY."),
    "volN": dict(group=_G3, title="X sviečok", inline="vol", tooltip="Pre „každá z X“ a „priemer X“."),
    "volMult": dict(group=_G3, title="Násobok (len pre priemer)", inline="vol", step=0.1, tooltip="Priemer X sviečok × násobok."),
    "slLook": dict(group=_G4, title="Lookback (sviečky)",
                   tooltip="1 = SL pod low / nad high breakout sviečky. 3 = najnižšie low / najvyššie high z posledných 3 sviečok."),
    "slBuf": dict(group=_G4, title="Rezerva SL (body)", tooltip="O toľko cenových bodov ďalej od vstupu."),
    "useTP": dict(group=_G5, title="Použiť TP", tooltip="Bez TP končí obchod na stope (aj posúvanom cez MA) alebo na konci okna."),
    "rr": dict(group=_G5, title="TP v násobkoch R (R:R)", step=0.1, tooltip="Cieľ = vstup ± R:R × riziko."),
    "useMA": dict(group=_G6, title="Posúvať SL cez MA", tooltip="Stop ide za kĺzavý priemer, len smerom k zisku."),
    "maType": dict(group=_G6, title="Typ MA", inline="ma", tooltip="SMA, EMA, WMA alebo VWMA zo zavretí grafu."),
    "maLen": dict(group=_G6, title="Dĺžka MA", inline="ma", tooltip="Počet sviečok."),
    "maBuf": dict(group=_G6, title="Rezerva od MA (body)", tooltip="Stop = MA − rezerva (long), MA + rezerva (short)."),
    "maAct": dict(group=_G6, title="Aktivácia", inline="act", tooltip="Hneď po vstupe, alebo až keď zisk dosiahne X R."),
    "actR": dict(group=_G6, title="X R (pre aktiváciu)", inline="act", step=0.1, tooltip="Zisk v násobkoch rizika (high / low baru)."),
    "riskDollar": dict(group=_G7, title="Riziko na obchod ($)",
                       tooltip="Počet kontraktov sa ráta zo stopu tak, aby strata na SL bola najviac toľko. "
                               "Pine obchoduje pevne 1 kontrakt — to je „Pevný počet kontraktov“."),
    "drawChannel": dict(group=_G8, title="Kresliť kanál", tooltip="Hornú a dolnú čiaru kanála."),
    "leverage": dict(group=_G9, title="Páka", tooltip="Páka pre Freqtrade futures."),
}
PARAMS.update(entry_order_params(_GE))
PARAMS.update(entry_confirm_params(_GE))
PARAMS.update(entry_filter_params(_GE))
