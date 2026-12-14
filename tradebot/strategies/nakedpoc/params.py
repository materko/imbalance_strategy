"""Popisy parametrov Naked POC & MSS pre formulár webapp (z Pine vstupov používateľa, v2.1 SK)."""

from __future__ import annotations

from typing import Any

__all__ = ["GROUPS", "PARAMS"]

GROUPS: tuple[str, ...] = ("01 Footprint", "02 Entry", "03 Risk")

_F, _E, _R = GROUPS

PARAMS: dict[str, dict[str, Any]] = {
    "htf": dict(group=_F, title="POC timeframe", tooltip="Vyšší TF, z ktorého uzavretých barov sa berie naked POC."),
    "ticksD": dict(group=_F, title="D1 ticks per row", tooltip="Výška riadku footprintu pre D (v tickoch)."),
    "ticksH": dict(group=_F, title="H4 ticks per row", tooltip="Výška riadku pre 240."),
    "ticksH1": dict(group=_F, title="H1 ticks per row", tooltip="Výška riadku pre 60."),
    "ticksM30": dict(group=_F, title="M30 ticks per row", tooltip="Výška riadku pre 30."),
    "ticksM15": dict(group=_F, title="M15 ticks per row", tooltip="Výška riadku pre 15."),
    "zoneLimit": dict(group=_F, title="Maximum active zones", tooltip="Najviac aktívnych zón; najstaršia vypadne."),
    "ageUnit": dict(group=_F, title="Jednotka minimálneho veku POC",
                    tooltip="Automaticky: M15 v hodinách, ostatné TF v obchodných dňoch (v2.1)."),
    "minDays": dict(group=_F, title="Minimum obchodných dní bez dotyku", tooltip="Zóna je zrelá po toľkých obchodných dňoch."),
    "minHours": dict(group=_F, title="Minimum hodín bez dotyku", step=0.25, tooltip="Od zavretia baru vyššieho TF."),
    "minMinutes": dict(group=_F, title="Minimum minút bez dotyku"),
    "minPOCBars": dict(group=_F, title="Minimum uzavretých POC sviečok bez dotyku"),
    "useA": dict(group=_E, title="A: Internal MSS", tooltip="Vstup na prerazenie interného pivotu."),
    "useB": dict(group=_E, title="B: External MSS", tooltip="Vstup na prerazenie externého pivotu."),
    "useC": dict(group=_E, title="C: Internal MSS + displacement", tooltip="A so silnou sviečkou v smere."),
    "lenA": dict(group=_E, title="Internal pivot length", tooltip="Bary vľavo aj vpravo interného pivotu."),
    "lenB": dict(group=_E, title="External pivot length", tooltip="Bary vľavo aj vpravo externého pivotu."),
    "atrLen": dict(group=_E, title="ATR length", tooltip="ATR pre displacement."),
    "disp": dict(group=_E, title="C: body / previous ATR", step=0.1, tooltip="Telo sviečky ≥ disp × ATR predošlého baru."),
    "expiry": dict(group=_E, title="Setup expiry (0 = unlimited)", tooltip="Po koľkých baroch setup zanikne."),
    "allowLong": dict(group=_E, title="Allow long", tooltip="Povoliť long."),
    "allowShort": dict(group=_E, title="Allow short", tooltip="Povoliť short."),
    "sessStartHHMM": dict(group=_E, title="Entry session od (HHMM, Bratislava)", tooltip="Rovnaké od a do = celý deň."),
    "sessEndHHMM": dict(group=_E, title="Entry session do (HHMM, Bratislava)", tooltip="Rovnaké od a do = celý deň."),
    "dailyMax": dict(group=_E, title="Daily trade limit (0 = unlimited)", tooltip="Najviac obchodov za deň."),
    "localBreak": dict(group=_E, title="Accept directional structure break after POC (including BOS)",
                       tooltip="Zapnuté = stačí BOS v smere; vypnuté = len zmena štruktúry (MSS)."),
    "rr": dict(group=_R, title="Reward / risk", step=0.1, tooltip="Cieľ = rr × riziko."),
    "slMode": dict(group=_R, title="Stop loss", tooltip="Odkiaľ sa berie stop."),
    "buffer": dict(group=_R, title="SL buffer ticks", tooltip="Ticky za úrovňou stopu."),
    "minSL": dict(group=_R, title="Minimum SL points (0 = off)", tooltip="Menší stop = bez obchodu."),
    "maxSL": dict(group=_R, title="Maximum SL points (0 = off)", tooltip="Väčší stop = bez obchodu."),
    "sizingMode": dict(group=_R, title="Position sizing", tooltip="Pevný počet alebo pevné riziko v $."),
    "qty": dict(group=_R, title="Contracts", tooltip="Počet pri Fixed Contracts."),
    "riskDollar": dict(group=_R, title="Fixed risk (account currency)", step=10.0, tooltip="Pine cashRisk."),
    "pctRisk": dict(group=_R, title="Equity risk (%)", tooltip="Port nepoužíva (engine nevidí equity)."),
    "maxContracts": dict(group=_R, title="Maximum contracts (risk sizing)", tooltip="Strop kontraktov."),
    "leverage": dict(title="Páka", tooltip="Páka vo Freqtrade futures."),
    "pocFromTicks": dict(group=_F, title="POC z tickov (footprint)",
                         tooltip="POC z tickových obchodov NQ v archíve (len obdobie, kde sú); vypnuté = z barov grafu."),
}

# ---- spoločné polia vstupu (typ príkazu, potvrdenie sviečkou, filter trendu a volatility; docs/STRATEGIE.md) ---- #
from tradebot.core.entry_confirm import entry_confirm_params  # noqa: E402
from tradebot.core.entry_filter import entry_filter_params  # noqa: E402
from tradebot.core.entry_order import entry_order_params  # noqa: E402

_GE = "🧾 Typ vstupu (market / limit)"
GROUPS = GROUPS + (_GE,)
PARAMS.update(entry_order_params(_GE))
PARAMS.update(entry_confirm_params(_GE))
PARAMS.update(entry_filter_params(_GE))
