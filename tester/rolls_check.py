"""Kontrola prepínania kontraktov v `rolls.json` archívu (SMERNICA V2 §1 a U5.4) — oprava detektora `dq_night_rolls`.

Pôvodný detektor bral za „návrat“ každý kontrakt, ktorého **symbol** už raz videl. Jednociferný rok kódu (`ESH0`) sa ale
po 10 rokoch opakuje, takže ES, 6E a MGC hlásili falošné návraty. Tu sa rok kontraktu určí z dátumu rollu
(`tester.bento_import.contract_order`, najbližší rok ≥ roku rollu s tou číslicou) a návrat je roll na kontrakt, ktorý je
v čase **pred** tým, na ktorom rada už bola. Správny výsledok na archíve: návrat len v MGC 1/2011.

    PY -m tester.rolls_check            # všetky trhy Databento; kód 1, keď je návrat alebo rok s iným počtom rollov
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from tradebot.core.paths import TESTER_ARCHIVE

from .bento_import import contract_order

__all__ = ["returns", "check", "main"]


def returns(rolls: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rolly, ktoré sa vrátili k staršiemu kontraktu (podľa roku a mesiaca expirácie, nie podľa symbolu)."""
    out = []
    prev = None
    for r in rolls:
        order = contract_order(str(r.get("contract")), int(str(r.get("date"))[:4]))
        if order is None:
            continue
        if prev is not None and order < prev[0]:
            out.append({**r, "after": prev[1]})
        prev = (order, r.get("contract"))
    return out


#: rolov za celý rok: štvrťročné kontrakty 4, MGC podľa aktívnych mesiacov zlata (front podľa objemu dáva 5, GC 6)
EXPECTED_PER_YEAR = {"MGC": (5, 6)}
_DEFAULT_PER_YEAR = (4, 4)


def bad_years(sym: str, per_year: dict[str, int]) -> list[tuple[str, int]]:
    """Celé roky (nie prvý a posledný v archíve) s iným počtom rollov, než trh mať má."""
    lo, hi = EXPECTED_PER_YEAR.get(sym, _DEFAULT_PER_YEAR)
    years = sorted(per_year)
    return [(y, per_year[y]) for y in years[1:-1] if not lo <= per_year[y] <= hi]


def check(folder: Path | None = None) -> dict[str, Any]:
    d = Path(folder or TESTER_ARCHIVE / "databento" / "futures")
    out = {}
    for p in sorted(d.glob("*-1m.rolls.json")):
        rolls = json.loads(p.read_text(encoding="utf-8"))
        sym = p.name.split("_")[0]
        out[sym] = {"rolls": len(rolls), "per_year": dict(sorted(Counter(str(r["date"])[:4] for r in rolls).items())),
                    "returns": returns(rolls), "jumps": sum(1 for r in rolls if "jump" in r)}
        out[sym]["bad_years"] = bad_years(sym, out[sym]["per_year"])
        out[sym]["missing_jumps"] = max(len(rolls) - 1, 0) - out[sym]["jumps"]
    return out


def main(argv: list[str] | None = None) -> int:
    res = check(Path(argv[0]) if argv else None)
    problems = 0
    for sym, v in res.items():
        problems += len(v["returns"]) + len(v["bad_years"])
        print(f"{sym}: {v['rolls']} rollov, so skokom {v['jumps']}, návratov {len(v['returns'])}"
              + "".join(f"\n   návrat {r['date']} {r['after']} -> {r['contract']}" for r in v["returns"])
              + "".join(f"\n   rok {y}: {n} rollov (čaká sa {'–'.join(map(str, sorted(set(EXPECTED_PER_YEAR.get(sym, _DEFAULT_PER_YEAR)))))})"
                        for y, n in v["bad_years"])
              + (f"\n   bez skoku: {v['missing_jumps']} rollov (U5.1; `bento_import --rolls-only` zo surového exportu)"
                 if v["missing_jumps"] else ""))
    print(f"spolu problémov: {problems} (návraty kontraktu a roky s iným počtom rollov)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
