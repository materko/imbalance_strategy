"""Data Guard výskumu (P0): výskum číta len obdobie L trhu.

- Povolené trhy sú trhy §1 SMERNICE V2 (`tester.register.MARKETS`).
- Obdobie experimentu musí ležať celé v L; kontrolu robí `tester.register.check_search`.
- Trezor B, rok A, C a dáta pred L sa odmietnu s výnimkou `GuardError`.
- Načítanie zahodí riadky mimo obdobia hneď po čítaní ročného súboru, pred akýmkoľvek výpočtom.
- To isté orezanie platí pre sviečky z vlastného načítača (testy, pluginy).
- Výsledok nikdy nesiaha za koniec L: horizont za hranicou je neúplné pozorovanie.
- Verzia dát je SHA-1 prečítaných ročných súborov.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from tradebot.core.paths import DATA_ARCHIVE, FILL_V2_FILE, TESTER_DATA

from .. import register as rg

__all__ = ["GuardError", "Instrument", "check", "span", "bounds", "clip", "instrument", "archive_files", "load_1m",
           "data_version"]


class GuardError(rg.RegisterError):
    """Výskum chce dáta, ktoré smernica nedovolí."""


@dataclass(frozen=True)
class Instrument:
    """Vlastnosti trhu, ktoré výskum potrebuje na normalizáciu a náklady."""

    market: str
    key: str
    tick_size: float
    point_value: float
    #: náklad na jednu stranu v cene (poplatok + polovica spreadu + sklz market príkazu), z `fill_v2.json`
    cost_side: float
    #: náklad na stranu v percentách ceny (krypto); 0 pri futures
    cost_side_pct: float
    series: str
    #: o koľko musí cena prejsť cez limit, aby sa naplnil (fill v2 `pass_ticks` × tick), v cene
    pass_pts: float = 0.0


def _market(market: str) -> str:
    m = (market or "").strip().upper()
    if m not in rg.MARKETS:
        raise GuardError(f"výskum pozná len trhy §1 ({', '.join(rg.MARKETS)}), nie {market!r}")
    return m


def check(market: str, timerange: str | None = None) -> str:
    """Obdobie experimentu (predvolene celé L). Mimo L zdvihne `GuardError`."""
    m = _market(market)
    tr = timerange or rg.l_timerange(m)
    try:
        rg.check_search(tr, m, "výskum")
    except rg.RegisterError as e:
        raise GuardError(str(e)) from None
    if rg.zones(tr, m) != ["L"]:          # check_search to už odmietne; poistka pre zmenu jeho pravidiel
        raise GuardError(f"výskum {tr} na {m} siaha mimo L")
    return tr


def span(timerange: str) -> tuple[date, date]:
    """`YYYYMMDD-YYYYMMDD` (koniec bez) -> (od, do) vrátane."""
    return rg._span(timerange)


def bounds(timerange: str):
    """(začiatok, koniec bez) ako `pandas.Timestamp` v UTC."""
    import pandas as pd

    od, do = span(timerange)
    return pd.Timestamp(od, tz="UTC"), pd.Timestamp(do + timedelta(days=1), tz="UTC")


def clip(df, market: str, timerange: str | None = None):
    """Riadky sviečok len z povoleného obdobia; zvyšok sa zahodí. Vstup sa nemení."""
    tr = check(market, timerange)
    a, b = bounds(tr)
    d = df["date"]
    out = df.loc[(d >= a) & (d < b)].reset_index(drop=True)
    if len(out) and (out["date"].iloc[0] < a or out["date"].iloc[-1] >= b):
        raise GuardError("orezanie dát zlyhalo")
    return out


def _fill_v2() -> dict[str, Any]:
    return json.loads(Path(FILL_V2_FILE).read_text(encoding="utf-8"))


def instrument(market: str) -> Instrument:
    """Tick, hodnota bodu a náklad na stranu trhu (fill v2)."""
    from tradebot.core.types import INSTRUMENTS

    m = _market(market)
    key = rg.MARKET_INSTRUMENT[m]
    spec = INSTRUMENTS[key]
    fv = (_fill_v2().get("futures") or {}).get(key)
    if fv is None:
        raise GuardError(f"{key}: fill_v2.json nemá náklady — výsledok po nákladoch sa nedá spočítať")
    if "cost_ticks" in fv:
        tick = float(fv.get("tick") or spec.tick_size)
        side = (float(fv["cost_ticks"]) + float(fv.get("slip_ticks") or 0)) * tick
        pct = 0.0
    else:
        side = 0.0
        pct = (float(fv.get("cost_pct_taker") or 0) + float(fv.get("slip_pct") or 0)) * 100
    series = "front_month_unadjusted" if spec.source == "databento" else spec.source or "spot"
    pass_pts = float(fv.get("pass_ticks") or 0) * float(fv.get("tick") or spec.tick_size)
    return Instrument(m, key, float(spec.tick_size), float(spec.point_value), side, pct, series, pass_pts)


def archive_files(market: str, timerange: str) -> list[Path]:
    """Ročné 1m súbory archívu, ktoré obdobie potrebuje (rok súboru je rok v UTC)."""
    from tradebot.core.types import INSTRUMENTS

    from .. import engines

    m = _market(market)
    inst = INSTRUMENTS[rg.MARKET_INSTRUMENT[m]]
    rel = engines.one_minute_file(inst).relative_to(TESTER_DATA)
    base = DATA_ARCHIVE / "tester" / rel
    od, do = span(timerange)
    out = []
    for y in range(od.year, do.year + 1):
        p = base.with_name(f"{base.stem}.{y}.feather")
        if p.exists():
            out.append(p)
    if not out:
        raise GuardError(f"{m}: v archíve {base.parent} nie sú 1m súbory pre {timerange}")
    return out


def data_version(files: list[Path]) -> str:
    h = hashlib.sha1()
    for p in files:
        h.update(p.name.encode())
        h.update(hashlib.sha1(p.read_bytes()).digest())
    return h.hexdigest()[:16]


def _extra_files(market: str) -> list[Path]:
    """Súbory, ktoré menia výsledok bez zmeny sviečok: náklady a rolovanie (audit A1.15)."""
    from tradebot.core import rolls as rl
    from tradebot.core.types import INSTRUMENTS

    out = [FILL_V2_FILE]
    rp = rl.rolls_path(INSTRUMENTS[rg.MARKET_INSTRUMENT[market]])
    if rp is not None and rp.exists():
        out.append(rp)
    return [p for p in out if p.exists()]


def load_1m(market: str, timerange: str | None = None) -> tuple[Any, dict[str, Any]]:
    """1m sviečky trhu len z povoleného obdobia a informácia o zdroji (súbory, verzia dát)."""
    import pandas as pd

    tr = check(market, timerange)
    files = archive_files(market, tr)
    parts = [clip(pd.read_feather(p), market, tr) for p in files]     # orezanie hneď po čítaní
    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()   # poradie nechá kontrole kvality
    return df, {"timerange": tr, "files": [p.name for p in files],
                "data_version": data_version(files + _extra_files(market))}
