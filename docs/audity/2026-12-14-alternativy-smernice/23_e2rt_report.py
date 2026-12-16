"""Tabuľky E2-RT (metodika 22_METODIKA_E2RT.md) z `calibration_work/e2rt/runs.jsonl` → 23_E2RT_report.md
a 23_E2RT_cells.json. Štatistiku a rozhodnutia krokov berie zo zamrznutého 17_e2_report.py (tie isté funkcie ako E2).

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/23_e2rt_report.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

from tester.calibration import e2rt  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

WORK = Path(CALIBRATION_WORK) / "e2rt"
OUT = HERE / "23_E2RT_report.md"
CELLS = HERE / "23_E2RT_cells.json"
#: vopred (22_METODIKA_E2RT.md § 3): podiel nulových svetov v E2 (242/400) — kontrola, nie rozhodnutie
E2_NULL_K, E2_NULL_N = 242, 400


RUN_OK = True


def verdict(k: int, n: int, *, alpha: float = 0.05) -> str:
    """H2a s pravidlom schválenia 16. 12. 2026: pri nedostatočnom počte nulových svetov **nerozhodnuté**; neúplný
    alebo neizolovaný beh je nerozhodnutý bez ohľadu na čísla."""
    if not RUN_OK:
        return "nerozhodnuté (beh neplatný)"
    if n == 0:
        return "nerozhodnuté (bez nulových svetov)"
    v = rep.verdict(k, n, alpha=alpha, need=rep.N_IND)
    return "nerozhodnuté (málo nulových svetov)" if v.startswith("orientačné") else v


def main() -> None:
    rep.WORK = WORK
    rows, meta = rep.load()
    plan = e2rt.plan()
    keys = {j["key"] for j in plan}
    extra = [r for r in rows if r.get("key") not in keys]
    rows = [r for r in rows if r.get("key") in keys]
    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    missing = len(plan) - len(rows)
    inputs_ok = len({json.dumps(r.get("inputs"), sort_keys=True) for r in rows}) <= 1
    ends = sorted((WORK.parent / "e2").glob("meta-*-end.json"))   # vstupy = presne tie, s ktorými počítal E2
    want = {Path(k).name: v for k, v in (json.loads(ends[-1].read_text(encoding="utf-8")).get("inputs") or {}).items()} \
        if ends else {}
    got = {Path(k).name: v for k, v in ((rows[0].get("inputs") or {}) if rows else {}).items()}
    inputs_e2 = bool(want) and all(got.get(x) == want.get(x) for x in ("calibration.json", "verify.json", "vaults.json"))
    inputs_ok = inputs_ok and inputs_e2
    run_ok = bool(meta.get("isolation_ok")) and not meta.get("interrupted_last") and missing + len(errs) == 0 \
        and bool(meta.get("rows_code_ok")) and inputs_ok and not extra
    global RUN_OK
    RUN_OK = run_ok
    ds = []
    for r in ok:
        d = rep.decisions(r)
        d["seed"] = r["seed"]
        ds.append(d)
    cand = [d for d in ds if d["has"]]
    nul = [d for d in cand if d["pfB"] is not None and d["pfB"] <= 1.0]
    nule = [d for d in cand if d["pfEnd"] is not None and d["pfEnd"] <= 1.0]
    n = len(nul)
    k = {v: int(rep.arr(nul, v).sum()) if nul else 0 for v in rep.VARIANTS}
    ke = {v: int(rep.arr(nule, v).sum()) if nule else 0 for v in rep.VARIANTS}
    L: list[str] = []
    w = L.append
    w("# 23 — E2-RT: nezávislé doplnenie `regime_trans` T 1,00 (výstup skriptu 23_e2rt_report.py)")
    w("")
    w("*Generované z `calibration_work/e2rt/runs.jsonl`; metodika [22_METODIKA_E2RT.md](22_METODIKA_E2RT.md). "
      "Intervaly Clopper–Pearson 95 % obojstranné; štatistika a rozhodnutia krokov zo zamrznutého "
      "[17_e2_report.py](17_e2_report.py). Pôvodná bunka E2 sa sem nezlučuje.*")
    w("")
    w("## 1. Beh a platnosť")
    w("")
    w(f"- plán {len(plan)} svetov (seedy {plan[0]['seed']} – {plan[-1]['seed']}); unikátnych riadkov {len(rows)}, "
      f"trvalých chýb {len(errs)}, chýbajúcich {missing}, mimo plánu {len(extra)}; izolácia {meta.get('isolation_ok')}, "
      f"jeden odtlačok kódu {meta.get('rows_code_ok')}, jedny vstupy {inputs_ok}, čas {meta.get('seconds', 0) / 60:.1f} min "
      f"→ {'**úplný a izolovaný**' if run_ok else '**NEÚPLNÝ alebo NEIZOLOVANÝ → výsledok nerozhodnutý**'}")
    for r in errs[:20]:
        w(f"  - trvalá chyba: seed {r.get('seed')} — {str(r.get('error'))[:160]}")
    w(f"- svetov s kandidátom kroku 4: {len(cand)} z {len(ok)}")
    w(f"- vstupy (amplitúda, overenie úrovní, snapshot registra) zhodné s E2 podľa sha z jeho meta: {inputs_e2}")
    d0, lo0, hi0 = rep.indep(n, max(len(ok), 1), E2_NULL_K, E2_NULL_N)
    w(f"- **nulových svetov (PF_B ≤ 1,00) zo všetkých svetov: {rep.ci_s(n, len(ok))}**; E2 {rep.ci_s(E2_NULL_K, E2_NULL_N)}; "
      f"rozdiel {rep.pct(d0)} b. b. ({rep.pct(lo0)} až {rep.pct(hi0)}) → "
      f"{'zhoda s E2' if lo0 <= 0 <= hi0 else '**odchýlka od E2 (hlási sa, výsledok nemení)**'}")
    w(f"- potrebných pri 0 FP: {rep.N_IND} → {'dosť' if n >= rep.N_IND else '**málo → pri 0 FP nerozhodnuté**'}")
    w(f"- PF_B kandidáta: medián {rep.med([d['pfB'] for d in cand])}, nulových {rep.med([d['pfB'] for d in nul])}; "
      f"PF optima v B medián {rep.med([d['optB'] for d in ds])}")
    w("")
    w("## 2. Primárny výsledok — H2a (pravda PF_B)")
    w("")
    w("| variant | FP / nulových | MCSE | rozhodnutie (individuálne 95 %) | simultánne 0,05/9 (len popis) |")
    w("|---|---|---|---|---|")
    for v in ("prod", "k8diag"):
        w(f"| **{rep.VNAME[v]}** | {rep.ci_s(k[v], n, d=2)} | {rep.mcse(k[v], n)} | **{verdict(k[v], n)}** | "
          f"{rep.verdict(k[v], n, alpha=0.05 / 9, need=rep.N_SIM)} |")
    w("")
    w("## 3. Sekundárne (vopred, nerozhodujú o H2a)")
    w("")
    w("| variant | FP_B / nulových PF_B | rozhodnutie | FP_end / nulových PF_end |")
    w("|---|---|---|---|")
    for v in rep.VARIANTS:
        w(f"| {rep.VNAME[v]} | {rep.ci_s(k[v], n, d=2)} | {verdict(k[v], n)} | {rep.ci_s(ke[v], len(nule), d=2)} |")
    w("")
    gains = {}
    for v in ("prod", "k8diag"):
        dd, lo, hi = rep.nested(rep.arr(nul, "nowf"), rep.arr(nul, v)) if nul else (float("nan"),) * 3
        gains[v] = (dd, lo, hi)
        w(f"- **H2b otázka B ({rep.VNAME[v]} proti bez WF):** D = {rep.pct(dd, 2)} b. b. ({rep.pct(lo, 2)} až "
          f"{rep.pct(hi, 2)}) → {rep.wf_gain(dd, lo, hi)}")
    w(f"- **🟡 na všetkých svetoch bunky:** produkcia {rep.ci_s(int(rep.arr(cand, 'prod').sum()), len(cand))}, "
      f"K8 · diag {rep.ci_s(int(rep.arr(cand, 'k8diag').sum()), len(cand))}")
    fp_seeds = sorted(d["seed"] for d in nul if d["prod"] or d["k8diag"])
    w(f"- seedy falošných schválení (prod alebo K8 · diag): {fp_seeds or 'žiadne'}")
    w("")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    CELLS.write_text(json.dumps({"run_ok": run_ok, "n_worlds": len(ok), "n_cand": len(cand), "n_null": n,
                                 "fp": k, "n_null_end": len(nule), "fp_end": ke,
                                 "verdict": {v: verdict(k[v], n) for v in ("prod", "k8diag")},
                                 "wf_gain": {v: [float(x) for x in g] for v, g in gains.items()},
                                 "fp_seeds": fp_seeds, "errors": len(errs), "missing": missing},
                                indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
