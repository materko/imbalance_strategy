"""Rolovanie futures (SMERNICA V2 U5): dni rolovania a okná bez vstupov (`skipRoll`).

Archív Databento nie je back-adjustovaný — v deň rolovania je v rade skok ceny (rozdiel kontraktov). Indikátory
naprieč dňami (PDH/PDL, predošlé zatvorenie, overnight, gap, denné ATR) ho vidia ako pohyb trhu. Kým nebežia na
back-adjustovanom rade (U5.2), emulátor stratégii, ktorá číta predošlú seansu (`StrategySpec.prior_session`),
**neplní vstupy v deň rolovania a 1 seansu po ňom** (`blocked_ranges`). Obchod a fill zostávajú na surovom rade.

`rolls.json` vedľa archívu (`tester.bento_import`): `{"date", "contract", "from", "jump"}` — `jump` = close nového
kontraktu / close starého v poslednej spoločnej minúte pred rolovaním.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any, Sequence
from zoneinfo import ZoneInfo

from .atomic import read_json

__all__ = ["rolls_path", "load_rolls", "blocked_ranges", "merge", "resolve", "in_blocked", "MODES"]

MODES = ("auto", "on", "off")
_NY = ZoneInfo("America/New_York")
#: seansa CME Globex (ES, MNQ, MYM, MGC, 6E) v čase New York: obchodný deň D od 18:00 predošlého kalendárneho dňa
#: do 17:00 dňa D (34_A A10 — okno v čase burzy, nie v UTC dňoch)
_SESSION_OPEN_NY = 18
_SESSION_CLOSE_NY = 17


def rolls_path(inst: Any) -> Path | None:
    """`rolls.json` nástroja v archíve (len futures zo zdroja s rollmi), inak None."""
    from .paths import rolls_file

    try:
        source, stem = inst.data_source, inst.data_stem
    except AttributeError:
        return None
    p = rolls_file(source, stem)
    return p if p.exists() else None


def load_rolls(inst: Any) -> list[dict[str, Any]]:
    p = rolls_path(inst)
    return list(read_json(p, []) or []) if p else []


def _easter(y: int) -> date:
    """Veľkonočná nedeľa (gregoriánsky výpočet, anonymný algoritmus)."""
    a, b, c = y % 19, y // 100, y % 100
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mo, da = divmod(h + l_ - 7 * m + 114, 31)
    return date(y, mo, da + 1)


def _nth(y: int, month: int, weekday: int, n: int) -> date:
    """n-tý (n = -1 posledný) deň v týždni `weekday` v mesiaci."""
    if n > 0:
        d = date(y, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    d = date(y + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def _observed(d: date) -> date:
    return d - timedelta(days=1) if d.weekday() == 5 else d + timedelta(days=1) if d.weekday() == 6 else d


@lru_cache(maxsize=64)
def _holidays(year: int) -> frozenset[date]:
    """Dni bez **plnej** seansy CME Globex (ES, MNQ, MYM, MGC, 6E) — za seansu okna rolovania sa nepočítajú.

    Zatvorené: Nový rok, Veľký piatok, Vianoce. Skrátená seansa bez vlastného zúčtovania (obchodný deň sa spojí
    s nasledujúcim; equity a kovy končia 12:00 CT): Deň M. L. Kinga, prezidentov, pamiatky, Juneteenth (od 2022),
    nezávislosti, práce, Vďakyvzdania. Pravidlá, nie tabuľka — platia aj dozadu; v jadre, bez závislosti od testera
    (40_C2 C2-4). Dni sú tie isté ako sviatky NYSE (`tester.calendar.us_holidays`); rozdiel CME je len v tom, či je
    seansa skrátená alebo žiadna — pre okno bez vstupov sa obe berú ako „nie plná seansa“, okno sa tým len predĺži."""
    out = {
        _observed(date(year, 1, 1)), _nth(year, 1, 0, 3), _nth(year, 2, 0, 3), _easter(year) - timedelta(days=2),
        _nth(year, 5, 0, -1), _observed(date(year, 7, 4)), _nth(year, 9, 0, 1), _nth(year, 11, 3, 4),
        _observed(date(year, 12, 25)),
    }
    if year >= 2022:
        out.add(_observed(date(year, 6, 19)))
    return frozenset(out)


def _trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in _holidays(d.year)


def _next_trading_day(d: date) -> date:
    d = d + timedelta(days=1)
    while not _trading_day(d):
        d += timedelta(days=1)
    return d


def _ny_ms(d: date, hour: int) -> int:
    return int(datetime(d.year, d.month, d.day, hour, tzinfo=_NY).timestamp() * 1000)


def merge(ranges: Sequence[Sequence[int]]) -> list[tuple[int, int]]:
    """Zoradí a zlúči prekrývajúce sa (aj dotýkajúce sa) okná `[od, do)` — bisect podľa začiatku potom nič
    neminie (dva rolly tesne za sebou, MGC 1/2011; 34_A A10)."""
    out: list[tuple[int, int]] = []
    for a, b in sorted((int(a), int(b)) for a, b in ranges):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def blocked_ranges(rolls: Sequence[dict[str, Any]], sessions: int = 1) -> list[tuple[int, int]]:
    """UTC ms okná `[od, do)` bez vstupov: seansa dňa rolovania a `sessions` ďalších obchodných seáns, v čase burzy —
    od 18:00 New York predošlého kalendárneho dňa do 17:00 New York posledného dňa okna; víkendy a sviatky burzy sa za
    seansu nepočítajú. Dátum rollu na víkend alebo sviatok (UTC deň nedeľného otvorenia) sa posunie na najbližší
    obchodný deň; začiatok ostáva 18:00 NY dňa pred dátumom. Prvý záznam (začiatok archívu, žiadny skok) sa preskočí; prekrývajúce sa okná sa zlúčia."""
    out = []
    for r in list(rolls)[1:]:
        try:
            d = date.fromisoformat(str(r["date"]))
        except (KeyError, ValueError):
            continue
        start = d - timedelta(days=1)          # seansa dňa D začína 18:00 NY predošlého kalendárneho dňa
        if not _trading_day(d):
            # dátum rollu je UTC deň prvej minúty nového kontraktu: nedeľa 22:00 UTC = otvorenie pondelkovej seansy
            # (aj sviatok) -> deň rolovania je najbližší obchodný deň (40_C2 C2-1)
            d = _next_trading_day(d)
        end = d
        for _ in range(max(0, sessions)):
            end = _next_trading_day(end)
        out.append((_ny_ms(start, _SESSION_OPEN_NY), _ny_ms(end, _SESSION_CLOSE_NY)))
    return merge(out)


def in_blocked(ranges: Sequence[tuple[int, int]], ms: int) -> bool:
    """Leží `ms` v niektorom okne `[od, do)`? `ranges` zlúčené a zoradené (`merge`)."""
    import bisect

    i = bisect.bisect_right([a for a, _b in ranges], ms) - 1
    return i >= 0 and ms < ranges[i][1]


def resolve(mode: str | None, strategy: str, inst: Any, cfg: Any = None) -> list[tuple[int, int]]:
    """Okná pre beh: `auto` (predvolené) = zapnuté pre stratégiu, ktorá číta predošlú seansu (aj podľa configu, napr.
    filter špičky — `reads_prior_session(key, cfg)`), `on` / `off` vždy."""
    m = mode or "auto"
    if m not in MODES:
        raise ValueError(f"skip_roll {mode!r}: {', '.join(MODES)}")
    if m == "off":
        return []
    if m == "auto":
        from tradebot.strategies import reads_prior_session

        if not reads_prior_session(strategy, cfg):
            return []
    return blocked_ranges(load_rolls(inst))
