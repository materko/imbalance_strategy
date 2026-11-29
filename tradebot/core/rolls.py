"""Rolovanie futures (SMERNICA V2 U5): dni rolovania a okná bez vstupov (`skipRoll`).

Archív Databento nie je back-adjustovaný — v deň rolovania je v rade skok ceny (rozdiel kontraktov). Indikátory
naprieč dňami (PDH/PDL, predošlé zatvorenie, overnight, gap, denné ATR) ho vidia ako pohyb trhu. Kým nebežia na
back-adjustovanom rade (U5.2), emulátor stratégii, ktorá číta predošlú seansu (`StrategySpec.prior_session`),
**neplní vstupy v deň rolovania a 1 seansu po ňom** (`blocked_ranges`). Obchod a fill zostávajú na surovom rade.

`rolls.json` vedľa archívu (`tester.bento_import`): `{"date", "contract", "from", "jump"}` — `jump` = close nového
kontraktu / close starého v poslednej spoločnej minúte pred rolovaním.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Sequence

from .atomic import read_json

__all__ = ["rolls_path", "load_rolls", "blocked_ranges", "resolve", "in_blocked", "MODES"]

MODES = ("auto", "on", "off")
_DAY = 86_400_000


def rolls_path(inst: Any) -> Path | None:
    """`rolls.json` nástroja v archíve (len futures zo zdroja s rollmi), inak None."""
    from .paths import TESTER_ARCHIVE

    try:
        source, stem = inst.data_source, inst.data_stem
    except AttributeError:
        return None
    p = TESTER_ARCHIVE / source / "futures" / f"{stem}-1m.rolls.json"
    return p if p.exists() else None


def load_rolls(inst: Any) -> list[dict[str, Any]]:
    p = rolls_path(inst)
    return list(read_json(p, []) or []) if p else []


def _next_weekday(d: date) -> date:
    d = d + timedelta(days=1)
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


def blocked_ranges(rolls: Sequence[dict[str, Any]], sessions: int = 1) -> list[tuple[int, int]]:
    """UTC ms okná `[od, do)` bez vstupov: deň rolovania a `sessions` obchodných dní po ňom. Prvý záznam (začiatok
    archívu, žiadny skok) sa preskočí."""
    out = []
    for r in list(rolls)[1:]:
        try:
            d = date.fromisoformat(str(r["date"]))
        except (KeyError, ValueError):
            continue
        end = d
        for _ in range(max(0, sessions)):
            end = _next_weekday(end)
        a = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp() * 1000)
        b = int(datetime(end.year, end.month, end.day, tzinfo=timezone.utc).timestamp() * 1000) + _DAY
        out.append((a, b))
    return out


def in_blocked(ranges: Sequence[tuple[int, int]], ms: int) -> bool:
    """Leží `ms` v niektorom okne `[od, do)`? `ranges` zoradené podľa začiatku."""
    import bisect

    i = bisect.bisect_right([a for a, _b in ranges], ms) - 1
    return i >= 0 and ms < ranges[i][1]


def resolve(mode: str | None, strategy: str, inst: Any) -> list[tuple[int, int]]:
    """Okná pre beh: `auto` (predvolené) = zapnuté pre stratégiu, ktorá číta predošlú seansu, `on` / `off` vždy."""
    m = mode or "auto"
    if m not in MODES:
        raise ValueError(f"skip_roll {mode!r}: {', '.join(MODES)}")
    if m == "off":
        return []
    if m == "auto":
        from tradebot.strategies import reads_prior_session

        if not reads_prior_session(strategy):
            return []
    return blocked_ranges(load_rolls(inst))
