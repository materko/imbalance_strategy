"""Centrálna evidencia seedov výskumných fáz a predštartová kontrola kolízií (audit 16. 12. 2026,
`docs/audity/2026-12-14-alternativy-smernice/40_AUDIT_SEEDOV.md`).

`seed_registry.json` (vedľa tohto modulu) drží:
* `allocations` — pridelené rozsahy skalárnych seedov a korene SeedSequence po fázach (ručne, s účelom);
* `used` — skutočne použité skalárne seedy po fázach ako rozsahy (generuje `40_audit_seedov.py` z `runs.jsonl`).

`preflight(stage, jobs)` pred štartom izolovanej fázy overí, že skalárne seedy plánu
1. ležia v pridelenom rozsahu fázy (ak ho má),
2. sa neprekrývajú so skutočne použitými seedmi iných fáz, okrem vopred deklarovaného párovania (`paired_with`) —
   rovnaký holý seed znamená rovnaký prúd optimalizátora aj pri inom svete,
3. nie sú v rozsahu dymových testov ani v zapečatenom rozsahu 10 000 000+.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REGISTRY = Path(__file__).with_name("seed_registry.json")
SMOKE = (4_900_000, 4_999_999)
SEALED_FROM = 10_000_000


def load() -> dict[str, Any]:
    return json.loads(REGISTRY.read_text(encoding="utf-8")) if REGISTRY.exists() else {"allocations": {}, "used": {}}


def _in(x: int, ranges: list[list[int]]) -> bool:
    return any(a <= x <= b for a, b in ranges)


def preflight(stage: str, jobs: list[dict[str, Any]]) -> list[str]:
    """Zoznam problémov (prázdny = v poriadku). Kontroluje len skalárne seedy úloh (`seed` typu int)."""
    reg = load()
    alloc = (reg.get("allocations") or {}).get(stage) or {}
    seeds = sorted({j["seed"] for j in jobs if isinstance(j.get("seed"), int)})
    if not seeds:
        return []
    probs: list[str] = []
    own = alloc.get("ranges")
    if own:
        out = [s for s in seeds if not _in(s, own)]
        if out:
            probs.append(f"{len(out)} seedov mimo prideleného rozsahu fázy {stage} (napr. {out[:3]})")
    else:
        probs.append(f"fáza {stage} nemá pridelený rozsah v {REGISTRY.name}")
    paired = set(alloc.get("paired_with") or [])
    for other, ranges in (reg.get("used") or {}).items():
        if other == stage or other in paired:
            continue
        hit = [s for s in seeds if _in(s, ranges)]
        if hit:
            probs.append(f"{len(hit)} seedov už použila fáza {other} (napr. {hit[:3]})")
    smoke = [s for s in seeds if SMOKE[0] <= s <= SMOKE[1]]
    if smoke and not alloc.get("smoke"):
        probs.append(f"{len(smoke)} seedov v rozsahu dymových testov")
    sealed = [s for s in seeds if s >= SEALED_FROM]
    if sealed:
        probs.append(f"{len(sealed)} seedov v zapečatenom rozsahu 10 000 000+")
    return probs
