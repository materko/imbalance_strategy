"""Audit seedov všetkých výskumných fáz (pokyn zo 16. 12. 2026, bod 4) → 40_AUDIT_SEEDOV_report.md
a 40_audit_seedov.json. Len čítanie `calibration_work/*/runs.jsonl` a dymových súborov v scratchpade.

Dve úrovne kolízie:
* **svet** — rovnaký náhodný prúd sveta: `world.World` hashuje (identita scenára bez nákladu, seed, rozpätie, mierka),
  `e2.DegradedWorld` má navyše vlastné rozpätie (L … B + 12 mesiacov); kľúč = (scenár, seed, rozpätie);
* **optimalizátor** — Optuna a WF dostávajú holý seed (krok 4 `seed`, kúsky WF `seed + i`, i < 8); rovnaký holý seed
  v rôznych svetoch = rovnaký počiatočný náhodný výber parametrov (slabá väzba, nie rovnaký svet).
Fázy E1, E1H a E1R majú vlastné prúdy `SeedSequence([koreň, časť, …])` so samostatnými koreňmi.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/40_audit_seedov.py [scratchpad]
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

OUT = HERE / "40_AUDIT_SEEDOV_report.md"
JS = HERE / "40_audit_seedov.json"
SPAN_STAGES = ("e2", "e2rt", "e3", "e5", "e5c")          # DegradedWorld: vlastné rozpätie sveta
SEQ_STAGES = {"e1": 3_200_000, "e1h": 3_700_000, "e1r": 3_600_000}
WF_MAX = 8
REGISTRY = ROOT / "tester" / "calibration" / "seed_registry.json"
#: pridelené rozsahy a korene (ručne; účel a párovanie). Rozsahy sú uzavreté [od, do].
ALLOCATIONS: dict[str, dict[str, Any]] = {
    "pilot": {"ranges": [[0, 99_999]], "purpose": "vývojové piloty; kalibračné seedy 0–39 zdieľané úmyselne"},
    "pilot2": {"ranges": [[0, 99_999]], "purpose": "vývojové piloty 2", "paired_with": ["pilot", "alt1", "alt2"]},
    "alt1": {"ranges": [[0, 99]], "purpose": "pilot alternatív na kalibračných seedoch", "paired_with": ["pilot", "pilot2"]},
    "alt2": {"ranges": [[0, 99]], "purpose": "pilot ALT2 na kalibračných seedoch", "paired_with": ["pilot", "pilot2", "alt1"]},
    "pilot_ac": {"ranges": [[800_000, 999_999]], "purpose": "pilot δ a q pre E2-AC (výsledky mimo calibration_work)"},
    "confirm_alt": {"ranges": [[2_000_000, 4_200_099]], "purpose": "potvrdenie; skupiny po 100 000"},
    "e0": {"ranges": [[2_000_000, 4_200_099]], "purpose": "prepočet trezoru svetov potvrdenia (úmyselné párovanie) "
           "+ 400 nových svetov 3 000 000+ (iné scenáre, rovnaké holé seedy ako potvrdenie)",
           "paired_with": ["confirm_alt"]},
    "e1": {"ranges": [[2_000_000, 4_200_099]], "root": 3_200_000, "purpose": "SeedSequence koreň 3 200 000; e1mix "
           "používa seedy kandidátov E0 ako index (úmyselné párovanie)", "paired_with": ["confirm_alt", "e0"]},
    "e2": {"ranges": [[3_400_000, 3_506_169], [3_590_000, 3_590_039]], "purpose": "E2 a E2-AC, overenie úrovní 3 590 000+"},
    "e2rt": {"ranges": [[3_580_000, 3_580_699]], "purpose": "nezávislé doplnenie regime_trans"},
    "e1r": {"ranges": [], "root": 3_600_000, "purpose": "SeedSequence koreň 3 600 000"},
    "e1h": {"ranges": [], "root": 3_700_000, "purpose": "SeedSequence koreň 3 700 000"},
    "e3": {"ranges": [[4_300_000, 4_499_999]], "purpose": "E3-A a E3-B"},
    "e5": {"ranges": [[4_500_000, 4_619_999]], "purpose": "E5 sady vývoj a výber (stage e5)"},
    "e5c": {"ranges": [[4_620_000, 4_699_999]], "purpose": "E5 potvrdzovacia sada (stage e5c, až po commite výberu)"},
    "e4": {"ranges": [[4_700_000, 4_899_999]], "purpose": "rezervované pre E4"},
    "smoke": {"ranges": [[4_900_000, 4_999_999]], "smoke": True, "purpose": "len dymové a technické testy (od 16. 12. 2026)"},
    "kalibracia": {"ranges": [], "purpose": "CALIBRATION_SAMPLE_SEED 9 000 000 001 a VERIFY_SAMPLE_SEED 9 000 000 002 "
                   "(hashované so značkou „sample“, zdieľané úmyselne všetkými fázami)"},
    "zapecatene": {"ranges": [[10_000_000, 9_999_999_999]], "purpose": "zapečatené pre finálne nezávislé potvrdenie; "
                   "výnimka: dve kalibračné hodnoty vyššie (iná doména hashu)"},
}


def scen_id(r: dict[str, Any]) -> str | None:
    if isinstance(r.get("scenario"), str):
        return r["scenario"]
    s = r.get("scn") or (r.get("scenario") if isinstance(r.get("scenario"), dict) else None)
    if s:
        pf = "0" if s.get("pf") is None else f"{s['pf']:.2f}"
        return f"{s.get('kind')}-{s.get('family')}-pf{pf}-n{s.get('trades_L')}-{s.get('market')}"
    return None


def scan(path: Path, stage: str) -> dict[str, Any]:
    seeds: set[int] = set()
    worlds: set[tuple] = set()
    kinds: dict[str, int] = defaultdict(int)
    roots: set[tuple] = set()
    with path.open(encoding="utf-8") as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            kinds[r.get("kind") or r.get("job_kind") or "?"] += 1
            for fld in ("seed", "world_seed", "opt_seed"):
                v = r.get(fld)
                if isinstance(v, int):
                    seeds.add(v)
                    if fld != "opt_seed":
                        sc = scen_id(r)
                        if sc and r.get("kind") != "vault_re":
                            worlds.add((sc, v, "span" if stage in SPAN_STAGES else "-"))
                elif isinstance(v, list):
                    roots.add(tuple(v[:2]))
    return {"seeds": seeds, "worlds": worlds, "kinds": dict(kinds), "roots": roots}


def ranges(xs: set[int]) -> str:
    if not xs:
        return "—"
    s = sorted(xs)
    blocks, a, b = [], s[0], s[0]
    for x in s[1:]:
        if x == b + 1:
            b = x
        else:
            blocks.append((a, b))
            a = b = x
    blocks.append((a, b))
    txt = ", ".join(f"{a:,}–{b:,}".replace(",", " ") if a != b else f"{a:,}".replace(",", " ") for a, b in blocks[:6])
    return txt + (f" … (+{len(blocks) - 6} blokov)" if len(blocks) > 6 else "")


def main() -> None:
    work = Path(CALIBRATION_WORK)
    S: dict[str, dict[str, Any]] = {}
    for p in sorted(work.glob("*/runs.jsonl")):
        S[p.parent.name] = scan(p, p.parent.name)
    if len(sys.argv) > 1:                       # dymové a technické súbory v scratchpade
        for p in sorted(Path(sys.argv[1]).rglob("runs.jsonl")):
            S[f"dym:{p.parent.relative_to(sys.argv[1])}"] = scan(p, p.parent.name)
    names = list(S)
    L: list[str] = []
    w = L.append
    out: dict[str, Any] = {"stages": {}, "seed_overlap": [], "world_overlap": [], "opt_overlap": []}
    w("# 40 — Audit seedov (výstup 40_audit_seedov.py)")
    w("")
    w("## 1. Skutočne použité seedy podľa fázy")
    w("")
    w("| fáza | riadkov podľa druhu | skalárnych seedov | rozsahy | svetov (scenár × seed × rozpätie) | korene SeedSequence |")
    w("|---|---|---|---|---|---|")
    for n in names:
        s = S[n]
        out["stages"][n] = {"n_seeds": len(s["seeds"]), "min": min(s["seeds"], default=None),
                            "max": max(s["seeds"], default=None), "n_worlds": len(s["worlds"]),
                            "kinds": s["kinds"], "roots": sorted(map(list, s["roots"]))}
        w(f"| {n} | {', '.join(f'{k} {v}' for k, v in s['kinds'].items())} | {len(s['seeds'])} | {ranges(s['seeds'])} | "
          f"{len(s['worlds'])} | {', '.join(str(r) for r in sorted(s['roots'])) or '—'} |")
    w("")
    w("## 2. Prekrytia medzi fázami")
    w("")
    w("| fáza A | fáza B | spoločné holé seedy | **spoločné svety** (rovnaký scenár, seed a rozpätie) | prekrytie prúdov optimalizátora (seed A ∈ seed B + 0…8) |")
    w("|---|---|---|---|---|")
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            sa, sb = S[a]["seeds"], S[b]["seeds"]
            com = sa & sb
            cw = S[a]["worlds"] & S[b]["worlds"]
            shifted = {x + d for x in sb for d in range(WF_MAX + 1)}
            opt = sa & shifted
            if com or cw or opt:
                out["seed_overlap"].append({"a": a, "b": b, "n": len(com)})
                out["world_overlap"].append({"a": a, "b": b, "n": len(cw),
                                             "examples": [list(x) for x in sorted(cw)[:5]]})
                out["opt_overlap"].append({"a": a, "b": b, "n": len(opt)})
                ex = "; ".join(f"{x[0]} s {x[1]}" for x in sorted(cw)[:3])
                w(f"| {a} | {b} | {len(com)} ({ranges(com)}) | **{len(cw)}**{(' — ' + ex) if cw else ''} | {len(opt)} |")
    w("")
    # korene SeedSequence
    allroots = defaultdict(list)
    for n in names:
        for r in S[n]["roots"]:
            allroots[r[0]].append(n)
    w("## 3. Korene SeedSequence")
    w("")
    for root, st in sorted(allroots.items()):
        w(f"- koreň {root}: {', '.join(sorted(set(st)))}")
    w("")
    JS.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=list), encoding="utf-8")
    used = {}
    for n in names:
        if n.startswith("dym:") or not S[n]["seeds"]:
            continue
        xs = sorted(S[n]["seeds"])
        rr, a0, b0 = [], xs[0], xs[0]
        for x in xs[1:]:
            if x == b0 + 1:
                b0 = x
            else:
                rr.append([a0, b0])
                a0 = b0 = x
        rr.append([a0, b0])
        used[n] = rr
    REGISTRY.write_text(json.dumps({"allocations": ALLOCATIONS, "used": used}, indent=1, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
