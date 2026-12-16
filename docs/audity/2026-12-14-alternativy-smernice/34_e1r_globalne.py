"""Dodatočná analýza E1R mimo preregistrácie (pokyn zo 16. 12. 2026): globálne FWER cez trhy — FWER jednotlivých
trhov, globálne pri nezávislosti, horná hranica cez union bound bez predpokladu závislosti (s neistotou odhadov)
a konzistencia medzitrhovej korelačnej matice. Len z hotových riadkov `calibration_work/e1r/runs.jsonl` a zo
snapshotu vstupov → 34_E1R_GLOBALNE_report.md a 34_e1r_globalne.json.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/34_e1r_globalne.py
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tester.calibration import e1r  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

WORK = Path(CALIBRATION_WORK) / "e1r"
OUT = HERE / "34_E1R_GLOBALNE_report.md"
JS = HERE / "34_e1r_globalne.json"
PROCS = ("prod", "keff_only", "by_k")


def fmt(x: float, d: int = 2) -> str:
    return f"{100 * x:.{d}f}".replace(".", ",")


def main() -> None:
    rep.WORK = WORK
    rows, meta = rep.load()
    ok = [r for r in rows if "error" not in r]
    # FWER trhov: jednorazovo, závislosť real, marginál exact (nezávislé úlohy od glob)
    fw: dict[tuple, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    glob: dict[float, dict[str, Any]] = defaultdict(lambda: {"n": 0, "g": defaultdict(int),
                                                             "m": defaultdict(lambda: defaultdict(int))})
    for r in ok:
        if r["kind"] == "e1rbatch" and r["dep"] == "real" and r["marg"] == "exact":
            c = fw[(r["market"], r["pi1"])]
            c["n"] += r["size"]
            for s in PROCS:
                c[s] += int(r["proc"][s]["fw"])
        elif r["kind"] == "e1rglob":
            g = glob[r["pi1"]]
            g["n"] += r["size"]
            for s, v in r["global_fw"].items():
                g["g"][s] += v
            for mk, d in r["markets"].items():
                for s, v in d.items():
                    g["m"][mk][s] += v
    inp_p = WORK / "inputs" / "e1r_inputs.json"
    inp = json.loads(inp_p.read_text(encoding="utf-8")) if inp_p.exists() else None
    out: dict[str, Any] = {"run_isolation": meta.get("isolation_ok"), "markets": {}, "global": {}}
    L: list[str] = []
    w = L.append
    w("# 34 — E1R: globálne FWER cez trhy (výstup 34_e1r_globalne.py)")
    w("")
    w("*Dodatočná analýza mimo preregistrácie (pokyn zo 16. 12. 2026), len z hotových riadkov E1R. FWER trhu = "
      "P(aspoň jedno falošné schválenie v trezore trhu) pri π₁ = 0 a 0,10, marginál exact, závislosť real, jednorazovo "
      "(všetky kľúče k0 otvoria trezor). Intervaly CP 95 %; pri union bound simultánne cez 5 trhov (0,05/5).*")
    w("")
    for pi1 in (0.0, 0.10):
        w(f"## π₁ = {pi1:.2f}".replace(".", ","))
        w("")
        w("| trh | n | " + " | ".join(f"FWER {s} (95 %)" for s in PROCS) + " |")
        w("|---|---|" + "---|" * len(PROCS))
        est: dict[str, list[tuple[float, float, float]]] = defaultdict(list)
        for mk in e1r.MARKETS:
            c = fw.get((mk, pi1))
            if not c:
                continue
            cells = []
            for s in PROCS:
                k, n = c[s], c["n"]
                lo, hi = rep.cp(k, n)
                _lo5, hi5 = rep.cp(k, n, 0.05 / len(e1r.MARKETS))
                est[s].append((k / n, hi, hi5))
                out["markets"].setdefault(f"{pi1}", {}).setdefault(mk, {})[s] = {"k": k, "n": n, "p": k / n,
                                                                                 "lo": lo, "hi": hi, "hi_sim5": hi5}
                cells.append(f"{fmt(k / n)} ({fmt(lo)}–{fmt(hi)})")
            w(f"| {mk} | {c['n']} | " + " | ".join(cells) + " |")
        w("")
        w("| postup | nezávislosť: 1 − Π(1 − p_m) (bod / z horných CP) | union bound Σ p_m (bod / Σ horných CP pri 0,05/5) "
          "| simulácia so spoločnou maticou (λ ≈ 0,0015) |")
        w("|---|---|---|---|")
        g = glob.get(pi1)
        for s in PROCS:
            e = est[s]
            if len(e) != len(e1r.MARKETS):
                continue
            ind = 1 - math.prod(1 - x[0] for x in e)
            ind_hi = 1 - math.prod(1 - x[1] for x in e)
            ub = sum(x[0] for x in e)
            ub_hi = min(1.0, sum(x[2] for x in e))
            sim = (g["g"][s] / g["n"], *rep.cp(g["g"][s], g["n"])) if g and g["n"] else (math.nan,) * 3
            out["global"].setdefault(f"{pi1}", {})[s] = {"indep": ind, "indep_hi": ind_hi, "union": ub,
                                                        "union_hi_sim": ub_hi, "sim": sim[0], "sim_lo": sim[1],
                                                        "sim_hi": sim[2]}
            w(f"| {s} | {fmt(ind)} / {fmt(ind_hi)} | {fmt(ub)} / **{fmt(ub_hi)}** | {fmt(sim[0])} ({fmt(sim[1])}–{fmt(sim[2])}) |")
        w("")
    # konzistencia medzitrhovej matice
    w("## Konzistencia medzitrhovej korelačnej matice")
    w("")
    if inp:
        g = inp["global"]
        w(f"- λ (zmenšenie medzitrhových blokov, aby spojená matica bola PSD): **{g.get('cross_scale', float('nan')):.4f}**")
        for mk in e1r.MARKETS:
            C = np.array(inp["markets"][mk]["corr"])
            ev = np.linalg.eigvalsh(C)
            w(f"- {mk}: kľúčov {C.shape[0]}, vlastné čísla matice trhu ≤ 10⁻⁴: {int((ev <= 1e-4).sum())} "
              f"(hodnosť ≈ {int((ev > 1e-4).sum())}); najmenšie {ev.min():.2e}")
            out.setdefault("rank", {})[mk] = {"keys": int(C.shape[0]), "rank": int((ev > 1e-4).sum())}
    w("")
    JS.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
