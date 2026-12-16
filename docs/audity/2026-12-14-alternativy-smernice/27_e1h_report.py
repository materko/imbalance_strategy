"""Tabuľky E1H (metodika 26_METODIKA_E1H.md) z `calibration_work/e1h/runs.jsonl` → 27_E1H_report.md
a 27_E1H_cells.json.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/27_e1h_report.py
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
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tester.calibration import e1h  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

WORK = Path(CALIBRATION_WORK) / "e1h"
OUT = HERE / "27_E1H_report.md"
CELLS = HERE / "27_E1H_cells.json"
#: veľkosť testu (vopred, 26_METODIKA_E1H.md § 6): pri 10⁻² a 10⁻³ „v tolerancii“ = pomer ≤ 1,25 bodovo a horná
#: simultánna ≤ 1,5; pri t_req (≈ 165 očakávaných prekročení) = pomer ≤ 1,25 bodovo a nie preukázane liberálny;
#: preukázane liberálny = dolná simultánna > 1,25; simultánne cez 130 kontrol (65 buniek × 2 primárne hladiny)
TOL_POINT, TOL_UPPER, LIBERAL = 1.25, 1.5, 1.25
SIM_CHECKS = 130
POWER_LOSS = 0.05                   # najviac 5 b. b. sily proti produkcii pri PF 1,42, N 690, b15, prah t_req
REALISTIC_LRV = 1.5                 # realistická rodina: pomer dlhodobého rozptylu pri N 690 ≤ 1,5 (L: n_eff/n p5 0,68)
LAYERS = {"L1": {"a01": "a01", "a001": "a001", "treq": "treq", "both": "both_prod"},
          "L2": {"a01": "p_a01", "a001": "p_a001", "treq": "p_treq", "both": "p_both_prod"}}
LNAME = {"L1": "vrstva 1 — normálny prah (ako produkcia)", "L2": "vrstva 2 — vlastné referenčné rozdelenie"}
NAMES = {"tr": "obchodné t", "mon": "mesačné t", "prod": "**produkcia** min(obch., mes.)", "nw": "HAC NW (pravidlo)",
         "andrews": "HAC Andrews AR(1)", "daily": "HAC denné súčty", "neff": "t·√(n_eff/n)",
         "sb": "SB rozptyl, blok PW", "cbb": "CBB rozptyl, blok PW", "ewc": "EWC (fixed-b)",
         "ewc_daily": "EWC denné súčty", "sb5": "SB blok 5 (citl.)", "sb20": "SB blok 20 (citl.)",
         "nw5": "HAC L 5 (citl.)", "nw20": "HAC L 20 (citl.)", "min_and_mon": "min(Andrews, mes.)",
         "min_sb_mon": "min(SB, mes.)", "min_ewc_mon": "min(EWC, mes.)", "prod_raw": "produkcia bez pravidla šikmosti"}
SENS = ("sb5", "sb20", "nw5", "nw20", "prod_raw")


def f2(x: float | None, d: int = 2) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}".replace(".", ",")


def load() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rep.WORK = WORK
    return rep.load()


def main() -> None:
    rows, meta = load()
    plan = e1h.plan()
    keys = {j["key"] for j in plan}
    extra = [r for r in rows if r.get("key") not in keys]
    rows = [r for r in rows if r.get("key") in keys]
    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    missing = len(plan) - len(rows)
    inputs_ok = len({json.dumps(r.get("inputs"), sort_keys=True) for r in rows}) <= 1
    run_ok = bool(meta.get("isolation_ok")) and not meta.get("interrupted_last") and missing + len(errs) == 0 \
        and bool(meta.get("rows_code_ok")) and inputs_ok and not extra
    t_req = ok[0]["t_req"] if ok else float("nan")
    nominal = {"a01": 0.01, "a001": 0.001, "treq": float(stats.norm.sf(t_req))}
    N: dict[tuple, dict[str, Any]] = {}
    P: dict[tuple, dict[str, Any]] = {}
    B: dict[str, dict[str, int]] = defaultdict(lambda: {"n": 0, "a05": 0, "a01": 0})
    diag: dict[tuple, list] = defaultdict(list)

    def add(store: dict, key: tuple, r: dict[str, Any]) -> None:
        c = r["counts"]
        cur = store.setdefault(key, {"n": 0, **{s: None for s in e1h.STATS}})
        cur["n"] += r["size"]
        for s in e1h.STATS:
            if cur[s] is None:
                cur[s] = {k: (list(v) if isinstance(v, list) else v) for k, v in c[s].items()}
            else:
                cur[s]["grid"] = [a + b for a, b in zip(cur[s]["grid"], c[s]["grid"])]
                for k in c[s]:
                    if k != "grid":
                        cur[s][k] += c[s][k]
        diag[key].append((r["size"], c["_diag"]))

    for r in ok:
        if r["kind"] == "e1hnull":
            add(N, (r["fam"], r["n"]), r)
        elif r["kind"] == "e1hpow":
            add(P, (r["fam"], r["pf"], r["n"]), r)
        else:
            b = B[r["fam"]]
            b["n"] += r["size"]
            b["a05"] += r["boot"]["a05"]
            b["a01"] += r["boot"]["a01"]
    dg = {k: {kk: sum(sz * d[kk] for sz, d in v) / sum(sz for sz, _ in v) for kk in v[0][1]}
          for k, v in diag.items() if len(k) == 2}
    lrv = {f: dg.get((f, 690), {}).get("lrv_ratio") for f in e1h.FAM_ORDER}
    realistic = [f for f in e1h.FAM_ORDER if lrv[f] is not None and lrv[f] <= REALISTIC_LRV]
    a_sim = 0.05 / SIM_CHECKS
    L: list[str] = []
    w = L.append
    w("# 27 — E1H: odolné t-štatistiky (výstup skriptu 27_e1h_report.py)")
    w("")
    w("*Generované z `calibration_work/e1h/runs.jsonl`; metodika [26_METODIKA_E1H.md](26_METODIKA_E1H.md). Veľkosť = "
      "podiel prekročení pri PF 1,00 (jednostranne, s produkčným pravidlom šikmosti); pomer = veľkosť / nominál; "
      f"intervaly Clopper–Pearson simultánne cez {SIM_CHECKS} kontrol na štatistiku (0,05/{SIM_CHECKS}).*")
    w("")
    w("## 1. Beh a rodiny")
    w("")
    w(f"- plán {len(plan)} úloh; unikátnych {len(rows)}, trvalých chýb {len(errs)}, chýbajúcich {missing}, mimo plánu "
      f"{len(extra)}; izolácia {meta.get('isolation_ok')}, jeden odtlačok {meta.get('rows_code_ok')}, jedny vstupy "
      f"{inputs_ok}, čas {meta.get('seconds', 0) / 3600:.2f} h → {'**úplný a izolovaný**' if run_ok else '**NEÚPLNÝ alebo NEIZOLOVANÝ → nič sa nerozhoduje**'}")
    w(f"- t_req (snapshot) = {f2(t_req, 3)}, nominálna jednostranná hladina {nominal['treq']:.2e}")
    w("- pomer dlhodobého rozptylu pri N 690: " + ", ".join(f"{f} {f2(lrv[f])}" for f in e1h.FAM_ORDER))
    w(f"- **realistické rodiny** (pomer ≤ {f2(REALISTIC_LRV, 1)}): {', '.join(realistic)}; stresové: "
      f"{', '.join(f for f in e1h.FAM_ORDER if f not in realistic)}")
    w("")
    # ---- veľkosť
    def size_cell(key: tuple, s: str, lv: str, layer: str) -> dict[str, Any]:
        c = N.get(key)
        if not c:
            return {}
        k, n = c[s][LAYERS[layer][lv]], c["n"]
        lo, hi = rep.cp(k, n, a_sim)
        nom = nominal[lv]
        ratio, rlo, rhi = k / n / nom, lo / nom, hi / nom
        if rlo > LIBERAL:
            st = "lib"
        elif ratio <= TOL_POINT and (rhi <= TOL_UPPER if lv != "treq" else True):
            st = "ok"
        else:
            st = "?"
        return {"k": k, "n": n, "ratio": ratio, "lo": rlo, "hi": rhi, "state": st}

    out: dict[str, Any] = {"run_ok": run_ok, "t_req": t_req, "lrv": lrv, "realistic": realistic, "size": {},
                           "power": {}, "boot": {}, "verdict": {}, "diag": {f"{k[0]}|{k[1]}": v for k, v in dg.items()}}
    mark = {"ok": "✓", "lib": "✗", "?": "?"}
    for sec, layer in enumerate(("L1", "L2"), 2):
        w(f"## {sec}. Veľkosť testu — {LNAME[layer]}")
        w("")
        w("Pomer k nominálu; ✓ v tolerancii, ✗ preukázane liberálne, ? nerozhodnuté; v bunke N = "
          f"{', '.join(map(str, e1h.N_GRID))}. Pomer < 1 = konzervatívny test.")
        w("")
        for lv in ("a01", "a001", "treq"):
            w(f"### {'10⁻² (sekundárne)' if lv == 'a01' else '10⁻³' if lv == 'a001' else 't_req'}")
            w("")
            w("| štatistika | " + " | ".join(e1h.FAM_ORDER) + " |")
            w("|---|" + "---|" * len(e1h.FAM_ORDER))
            for s in e1h.STATS:
                row = []
                for f in e1h.FAM_ORDER:
                    vals = [size_cell((f, n), s, lv, layer) for n in e1h.N_GRID]
                    out["size"].setdefault(layer, {}).setdefault(s, {}).setdefault(lv, {})[f] = vals
                    row.append(" ".join(f"{f2(v.get('ratio'), 1)}{mark.get(v.get('state'), '')}" for v in vals))
                w(f"| {NAMES[s]} | " + " | ".join(row) + " |")
            w("")

    # ---- sila
    w("## 4. Sila pri PF 1,42 a 1,22")
    w("")
    w("Sila pri prahu t_req vo vrstve 1 / vrstve 2; Δ = párový rozdiel proti produkcii v tej istej vrstve (Newcombe "
      "95 %); emp. = sila pri prahu so zhodnou empirickou veľkosťou v tej istej rodine a N (10⁻³ a α_req); najhoršia = "
      "sila pri prahu kalibrovanom na najhoršiu rodinu daného N (α_req).")
    w("")

    def emp_thr(s: str, n: int, alpha: float, fams: list[str]) -> int | None:
        ixs = []
        for f in fams:
            cn = N.get((f, n))
            if not cn:
                return None
            g = np.array(cn[s]["grid"]) / cn["n"]
            if not (g <= alpha).any():
                return None
            ixs.append(int(np.argmax(g <= alpha)))
        return max(ixs) if ixs else None

    def paired_d(c: dict[str, Any], s: str, layer: str) -> tuple[float, float, float]:
        m = c["n"]
        kk, kb = LAYERS[layer]["treq"], LAYERS[layer]["both"]
        both = c[s][kb]
        n10, n01 = c[s][kk] - both, c["prod"][kk] - both
        a = np.array([True] * (both + n10) + [False] * (n01 + m - both - n10 - n01))
        b = np.array([True] * both + [False] * n10 + [True] * n01 + [False] * (m - both - n10 - n01))
        return rep.paired(a, b)

    for pf in e1h.POW_PF:
        w(f"### PF {f2(pf)}")
        w("")
        w("| štatistika | rodina | " + " | ".join(f"N {n}: sila L1 / L2; Δ L1 (95 %); emp. 10⁻³ / α_req; najhoršia" for n in e1h.POW_N) + " |")
        w("|---|---|" + "---|" * len(e1h.POW_N))
        for s in e1h.STATS:
            if s in SENS:
                continue
            for f in e1h.FAM_ORDER:
                cs = []
                for n in e1h.POW_N:
                    c = P.get((f, pf, n))
                    if not c:
                        cs.append("—")
                        continue
                    m = c["n"]
                    res = {}
                    for layer in LAYERS:
                        d, lo, hi = paired_d(c, s, layer)
                        res[layer] = {"power": c[s][LAYERS[layer]["treq"]] / m, "d": d, "lo": lo, "hi": hi}
                    e3 = emp_thr(s, n, 0.001, [f])
                    er = emp_thr(s, n, nominal["treq"], [f])
                    ew = emp_thr(s, n, nominal["treq"], list(e1h.FAM_ORDER))
                    adj = {"e3": c[s]["grid"][e3] / m if e3 is not None else None,
                           "er": c[s]["grid"][er] / m if er is not None else None,
                           "worst": c[s]["grid"][ew] / m if ew is not None else None,
                           "worst_thr": float(e1h.X_GRID[ew]) if ew is not None else None}
                    out["power"].setdefault(s, {}).setdefault(f"{pf:.2f}", {}).setdefault(f, {})[n] = {**res, **adj}
                    cs.append(f"{rep.pct(res['L1']['power'])} / {rep.pct(res['L2']['power'])}; {rep.pct(res['L1']['d'])} "
                              f"({rep.pct(res['L1']['lo'])}–{rep.pct(res['L1']['hi'])}); {rep.pct(adj['e3'])} / "
                              f"{rep.pct(adj['er'])}; {rep.pct(adj['worst'])} (prah {f2(adj['worst_thr'])})")
                w(f"| {NAMES[s]} | {f} | " + " | ".join(cs) + " |")
        w("")

    # ---- bootstrap
    w("## 5. Percentilový-t stacionárny bootstrap (orientačne, N 690, B 499)")
    w("")
    w("| rodina | vzoriek | α 0,05: veľkosť (95 %) | α 0,01: veľkosť (95 %) |")
    w("|---|---|---|---|")
    for f in e1h.BOOT_FAMS:
        b = B.get(f)
        if not b or not b["n"]:
            continue
        out["boot"][f] = dict(b)
        w(f"| {f} | {b['n']} | {rep.ci_s(b['a05'], b['n'], d=2)} | {rep.ci_s(b['a01'], b['n'], d=2)} |")
    w("")

    # ---- rozhodnutie
    w("## 6. Rozhodovacie pravidlo (vopred)")
    w("")
    w("Kandidát na náhradu produkčného t: (i) na hladinách 10⁻³ a t_req v tolerancii vo **všetkých** rodinách a všetkých "
      "N (130 kontrol), v danej vrstve; (ii) strata sily proti produkcii pri PF 1,42, N 690, rodina b15, prah t_req "
      "najviac 5 b. b. (bodovo) v tej istej vrstve. Sekundárne to isté len na realistických rodinách. Citlivostné "
      "varianty a produkcia kandidátmi nie sú.")
    w("")
    w("| štatistika | vrstva | všetky: ✓ / ✗ / ? | ✗ v rodinách | realistické: ✓ / ✗ / ? | Δ sily b15 PF 1,42 N 690 | "
      "kandidát (všetky) | kandidát (realistické) |")
    w("|---|---|---|---|---|---|---|---|")
    for s in e1h.STATS:
        for layer in LAYERS:
            def states(fams: list[str]) -> list[str]:
                return [v.get("state") for lv in ("a001", "treq") for f in fams
                        for v in out["size"][layer][s][lv][f]]
            sa, sr = states(list(e1h.FAM_ORDER)), states(realistic)
            bad = sorted({f for lv in ("a001", "treq") for f in e1h.FAM_ORDER
                          for v in out["size"][layer][s][lv][f] if v.get("state") == "lib"})
            pw = ((out["power"].get(s, {}).get("1.42", {}).get("b15", {}) or {}).get(690) or {}).get(layer)
            d = pw["d"] if pw else None
            elig = run_ok and s not in SENS and s != "prod" and d is not None and -d <= POWER_LOSS
            ca = elig and sa.count("ok") == len(sa)
            cr = elig and bool(sr) and sr.count("ok") == len(sr)
            out["verdict"][f"{layer}|{s}"] = {"all": [sa.count("ok"), sa.count("lib"), sa.count("?")],
                                              "real": [sr.count("ok"), sr.count("lib"), sr.count("?")],
                                              "bad": bad, "d": d, "cand_all": ca, "cand_real": cr}
            w(f"| {NAMES[s]} | {layer} | {sa.count('ok')}/{sa.count('lib')}/{sa.count('?')} | {', '.join(bad) or '—'} | "
              f"{sr.count('ok')}/{sr.count('lib')}/{sr.count('?')} | {rep.pct(d)} b. b. | {'**áno**' if ca else 'nie'} | "
              f"{'**áno**' if cr else 'nie'} |")
    w("")
    # spúšťač doplnku E1R (29_METODIKA_E1R.md § 9): realistická rodina mimo E1 (dmkp je stresová, nemá ho),
    # produkcia vo vrstve 1 pri t_req preukázane liberálna a dolná simultánna hranica pomeru > horná hranica mk30
    # pri tom istom N; výsledkom je návrh doplnkového behu E1R používateľovi, nie zastavenie E1R
    trig = []
    for f in ("mkn10", "clus", "dayre", "dmkn", "dvol"):
        if f not in realistic:
            continue
        for n in (150, 690, 3000):
            v = size_cell((f, n), "prod", "treq", "L1")
            ref = size_cell(("mk30", n), "prod", "treq", "L1")
            if v.get("state") == "lib" and ref and v["lo"] > ref["hi"]:
                trig.append(f"{f} N {n} (dolná hranica pomeru {f2(v['lo'])} > horná mk30 {f2(ref['hi'])})")
    out["e1r_trigger"] = trig if run_ok else None
    if not run_ok:
        w("**Spúšťač doplnku E1R (29 § 9):** nevyhodnotený — beh je neúplný alebo neizolovaný.")
    elif trig:
        w(f"**Spúšťač doplnku E1R (29 § 9):** nastal — {'; '.join(trig)}. Používateľovi sa navrhne doplnkový beh E1R "
          "s touto rodinou ako ďalším marginálom (bez súhlasu sa nespustí); hlavný beh E1R ide bez zmeny.")
    else:
        w("**Spúšťač doplnku E1R (29 § 9):** nenastal — doplnok E1R sa nenavrhuje.")
    w("")
    w("*Diagnostika generátora (priemer ρ₁, medián bloku PW a šírky Andrews) je v 27_E1H_cells.json.*")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    CELLS.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
