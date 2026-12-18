"""Analýza E3-C (metodika 52_METODIKA_E3C.md § 4–6) z `calibration_work/e3c/runs.jsonl`
→ 53_E3C_report.md a 53_E3C_cells.json.

    TRADEBOT_CALIBRATION_WORK=… .venv/bin/python 53_e3c_report.py

Registrovaná pred behom (FROZEN v `tester.calibration.cli`). Platnosť a izolácia sa overia pred výpočtom; pri
neplatnosti sa report zapíše s označením „NEPLATNÉ“ a mapy sa nevykladajú.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tester.calibration import e3c  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
sys.modules["e2rep"] = rep
_spec.loader.exec_module(rep)

WORK = Path(CALIBRATION_WORK) / "e3c"
OUT = HERE / "53_E3C_report.md"
CELLS = HERE / "53_E3C_cells.json"
LIMIT = 0.01
EDGE_MIN = 1.10
TARGETS = (0.5, 0.8)
PFS = (1.50, 1.75, 2.00)
PROCS = {"A": "produkcia", "C": "K8 · diag", "E": "bez WF (výsk.)", "T": "min(EWC, mes.) (výsk.)",
         "X": "výnimka § 16", "XC": "výnimka · K8 · diag"}
CLASSES = ("úspešné schválenie", "nedostatok dát", "preukázaná absencia kladnej výhody",
           "preukázaná absencia ekonomicky dostatočnej výhody", "štatisticky nerozhodnuté")
ACTUAL_BINS = (150, 200, 300, 400, 500, 750, 1000)
F1_THR = {750: -1.1810645711908836, 1000: -0.27053024699449857, 2000: -1.434653091880261, 3000: -2.086957154826221}
E3_K8_VALID = (374, 800)
TF_MIN = {"2m": 2, "3m": 3, "5m": 5, "10m": 10, "15m": 15, "20m": 20, "30m": 30, "45m": 45, "1h": 60, "2h": 120,
          "3h": 180, "4h": 240}


# ------------------------------------------------------------------------------------------------ štatistika
def cp(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    return rep.cp(k, n, alpha)


def pct(x: float | None, d: int = 1) -> str:
    return rep.pct(x, d)


def cis(k: int, n: int, alpha: float = 0.05) -> str:
    return rep.ci_s(k, n, alpha)


def fa_verdict(k: int, n: int, has_share: float | None = None) -> str:
    """H3c (52 § 5.2): splnené / preukázane prekročené / nerozhodnuté (vrátane malej vzorky) / netestované."""
    if n == 0:
        return "bez nulových svetov"
    lo, hi = cp(k, n)
    if lo > LIMIT:
        return "preukázane prekročené"
    if k == 0 and has_share is not None and has_share < 0.5:
        return "netestované (< 50 % svetov s kandidátom)"
    if hi < LIMIT:
        return "< 1 % splnené"
    if k == 0:
        return "nerozhodnuté (malá vzorka)"
    return "nerozhodnuté"


def mcnemar(a: np.ndarray, b: np.ndarray, alpha: float) -> dict[str, Any]:
    """Párové porovnanie podielov a − b: rozdiel, Newcombe interval na hladine `alpha` a presný test nesúhlasných."""
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    n10, n01 = int((a & ~b).sum()), int((~a & b).sum())
    d, lo, hi = rep.paired(a, b, float(stats.norm.ppf(1 - alpha / 2))) if len(a) else (math.nan,) * 3
    p = float(stats.binomtest(n10, n10 + n01, 0.5).pvalue) if n10 + n01 else 1.0
    return {"n": len(a), "a": int(a.sum()), "b": int(b.sum()), "n10": n10, "n01": n01, "d": d, "lo": lo, "hi": hi,
            "p": p, "sig": p < alpha}


def indep(a: np.ndarray, b: np.ndarray, alpha: float) -> dict[str, Any]:
    k1, n1, k2, n2 = int(np.sum(a)), len(a), int(np.sum(b)), len(b)
    if not n1 or not n2:
        return {"d": math.nan, "lo": math.nan, "hi": math.nan, "sig": False}
    d, lo, hi = rep.indep(k1, n1, k2, n2, float(stats.norm.ppf(1 - alpha / 2)))
    return {"k1": k1, "n1": n1, "k2": k2, "n2": n2, "d": d, "lo": lo, "hi": hi, "sig": lo > 0 or hi < 0}


def dfmt(x: dict[str, Any]) -> str:
    if x is None or (isinstance(x.get("d"), float) and math.isnan(x["d"])):
        return "—"
    s = f"{pct(x['d'])} ({pct(x['lo'])} až {pct(x['hi'])})"
    return f"**{s}**" if x.get("sig") else s


def iso(y: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Izotonická (neklesajúca) regresia PAVA s váhami (ako 38_e3_report)."""
    yy, ww, n = list(y), list(w), [1] * len(y)
    i = 0
    while i < len(yy) - 1:
        if yy[i] > yy[i + 1]:
            tw = ww[i] + ww[i + 1]
            yy[i] = (yy[i] * ww[i] + yy[i + 1] * ww[i + 1]) / tw if tw else yy[i]
            ww[i] = tw
            n[i] += n[i + 1]
            del yy[i + 1], ww[i + 1], n[i + 1]
            i = max(i - 1, 0)
        else:
            i += 1
    return np.repeat(yy, n)


def n_star(ks: list[int], ns: list[int], target: float, grid: tuple[Any, ...]) -> Any:
    if not ks:
        return None
    y = np.array([k / n if n else 0.0 for k, n in zip(ks, ns)])
    fit = iso(y, np.array(ns, dtype=float))
    for i, v in enumerate(fit):
        if v >= target:
            return grid[i]
    return None


def confirmed(ks: list[int], ns: list[int], target: float, grid: tuple[Any, ...]) -> Any:
    ok = [n > 0 and cp(k, n)[0] >= target for k, n in zip(ks, ns)]
    for i in range(len(ok)):
        if all(ok[i:]):
            return grid[i]
    return None


def logit_fit(X: np.ndarray, y: np.ndarray, groups: np.ndarray | None = None) -> dict[str, Any] | None:
    """Logistická regresia (IRLS) s Waldovými 95 % CI; X bez konštanty (pridá sa). `groups` = zhluky (svet):
    chyby sendvičom robustným voči závislosti pozorovaní toho istého sveta."""
    if len(y) < 30 or y.min() == y.max():
        return None
    A = np.column_stack([np.ones(len(y)), X])
    b = np.zeros(A.shape[1])
    for _ in range(50):
        eta = np.clip(A @ b, -30, 30)
        p = 1 / (1 + np.exp(-eta))
        W = np.maximum(p * (1 - p), 1e-9)
        H = A.T @ (A * W[:, None])
        try:
            step = np.linalg.solve(H, A.T @ (y - p))
        except np.linalg.LinAlgError:
            return None
        b = b + step
        if np.max(np.abs(step)) < 1e-8:
            break
    try:
        Hi = np.linalg.inv(H)
    except np.linalg.LinAlgError:
        return None
    if groups is not None:
        sc = A * (y - p)[:, None]
        _u, inv = np.unique(groups, return_inverse=True)
        G = np.zeros((int(inv.max()) + 1, A.shape[1]))
        np.add.at(G, inv, sc)
        se = np.sqrt(np.diag(Hi @ (G.T @ G) @ Hi))
    else:
        se = np.sqrt(np.diag(Hi))
    return {"coef": b.tolist(), "se": se.tolist(), "n": int(len(y))}


# ------------------------------------------------------------------------------------------------ rozhodnutia
def _steps_flags(st: dict[str, Any]) -> dict[str, bool]:
    k6 = st.get("k6") or {}
    return {"has": bool((st.get("k4") or {}).get("params")), "k4": bool((st.get("k4") or {}).get("passed")),
            "k5": bool(((st.get("k5") or {}).get("prod") or {}).get("passed")),
            "k6p": bool((k6.get("prod") or {}).get("hard")), "k6k": bool((k6.get("K8") or {}).get("diag")),
            "k6p_min": (k6.get("prod") or {}).get("oos_trades_min") or 0,
            "k6k_min": (k6.get("K8") or {}).get("oos_trades_min") or 0,
            "k9": bool((st.get("k9") or {}).get("passed")), "k8": bool((st.get("k8") or {}).get("passed")),
            "k8status": (st.get("k8") or {}).get("status"), "k9d": st.get("k9") or {}}


def classify(f: dict[str, bool], ex: dict[str, Any], wf: str, few: bool) -> tuple[str, str | None, list[str]]:
    """Štyri stavy (52 § 4) pre jeden proces: zamietajúci krok = prvý neúspešný v poradí 4 → 5 → 6 → 9 → 8."""
    k6 = f["k6p"] if wf == "prod" else f["k6k"]
    if f["k4"] and f["k5"] and k6 and f["k9"] and f["k8"]:
        return CLASSES[0], None, []
    yok = ex.get("years_ok_L_few" if few else "years_ok_L")
    why: list[str] = []
    if not f["has"]:
        return CLASSES[1], "k4", ["krok 4: hľadanie bez víťaza"]
    if not f["k4"]:
        step, ok = "k4", bool(yok)
        if not yok:
            why.append(f"krok 4: obchody za rok na L < {20 if few else 50}")
        if not ex.get("k4_years_positive", True):
            why.append("krok 4: rokov L s PF > 1 < 2/3")
        if yok and ex.get("k4_years_positive", True):
            why.append("krok 4: PF na L < 1,25")
    elif not f["k5"]:
        step, ok = "k5", bool(yok)
        why.append("plató")
    elif not k6:
        step = "k6"
        ok = (f["k6p_min"] if wf == "prod" else f["k6k_min"]) >= 10
        why.append("WF")
    elif not f["k9"]:
        step, ok = "k9", bool(yok)
        k9 = f["k9d"]
        why += [x for x, k in (("náklady 2×", "fee2"), ("oneskorenie", "delay"), ("volatilita", "atr")) if not k9.get(k, True)]
    else:
        step, ok = "k8", f["k8status"] != "⏳"
        why.append("trezor < 150" if f["k8status"] == "⏳" else "trezor t / PF / roky")
    if not ok:
        return CLASSES[1], step, why
    ci = ex.get("pf_ci_B") if step == "k8" else ex.get("pf_ci_L")
    hi = (ci or [None, None])[1]
    if hi is not None and hi <= 1.00:
        return CLASSES[2], step, why
    if hi is not None and hi <= EDGE_MIN:
        return CLASSES[3], step, why
    return CLASSES[4], step, why


def decide(r: dict[str, Any]) -> dict[str, Any]:
    st = r.get("steps") or {}
    f = _steps_flags(st)
    ex = r.get("e3") or {}
    d: dict[str, Any] = {k: r.get(k) for k in ("part", "cell", "profile", "per_year", "pf_target", "family", "l_years",
                                              "dep", "c5", "cost", "seed")}
    d["key"] = r.get("key")
    d["has"] = f["has"]
    d["A"] = f["k4"] and f["k5"] and f["k6p"] and f["k9"] and f["k8"]
    d["C"] = f["k4"] and f["k5"] and f["k6k"] and f["k9"] and f["k8"]
    d["E"] = f["k4"] and f["k5"] and f["k9"] and f["k8"]
    alt = r.get("k8_alt") or {}
    d["T"] = f["k4"] and f["k5"] and f["k6p"] and f["k9"] and bool(alt.get("passed"))
    d["clsA"], d["stepA"], d["whyA"] = classify(f, ex, "prod", False)
    d["clsC"], d["stepC"], _ = classify(f, ex, "K8", False)
    d["pre_A"] = f["k4"] and f["k5"] and f["k6p"] and f["k9"]
    d["pre_C"] = f["k4"] and f["k5"] and f["k6k"] and f["k9"]
    d["nL"] = (ex.get("L") or {}).get("n")
    d["nB"] = (ex.get("B") or {}).get("n")
    d["rho1_L"] = ex.get("rho1_L")
    d["shape_L"] = ex.get("shape_L") or {}
    tr = r.get("truth_e2") or {}
    d["candB"] = (tr.get("B") or {}).get("pf")
    d["optB"] = (tr.get("opt_B") or {}).get("pf")
    d["optL"] = (tr.get("opt_L") or {}).get("pf")
    d["hz"] = {h: v for h, v in (r.get("horizons") or {}).items()}
    d["trades_B"] = r.get("trades_B")
    x = r.get("exception")
    if x is not None:
        fx = _steps_flags(x.get("steps") or {})
        exx = x.get("e3") or {}
        d["X"] = fx["k4"] and fx["k5"] and fx["k6p"] and fx["k9"] and fx["k8"]
        d["XC"] = fx["k4"] and fx["k5"] and fx["k6k"] and fx["k9"] and fx["k8"]
        d["clsX"], d["stepX"], _ = classify(fx, exx, "prod", True)
        d["pre_X"] = fx["k4"] and fx["k5"] and fx["k6p"] and fx["k9"]
        d["pre_XC"] = fx["k4"] and fx["k5"] and fx["k6k"] and fx["k9"]
        d["hzX"] = x.get("horizons") or {}
        d["nB_X"] = (exx.get("B") or {}).get("n")
        d["nL_X"] = (exx.get("L") or {}).get("n")
        d["candB_X"] = ((x.get("truth_e2") or {}).get("B") or {}).get("pf")
    return d


# ------------------------------------------------------------------------------------------------ dáta a platnosť
def load() -> tuple[list[dict[str, Any]], dict[str, Any], list[dict[str, Any]]]:
    rep.WORK = WORK
    rows, meta = rep.load()
    ends = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(WORK.glob("meta-*-end.json"))]
    meta["inputs_all"] = [{Path(k).name: v for k, v in (m.get("inputs") or {}).items()} for m in ends]
    meta["errors"] = sum("error" in r for r in rows)
    return rows, meta, ends


def run_gate(meta: dict[str, Any], rows: list[dict[str, Any]]) -> list[str]:
    want = {j["key"] for j in e3c.plan()}
    have = {r["key"] for r in rows}
    probs = []
    if have != want:
        probs.append(f"riadky nesedia s plánom ({len(have & want)} z {len(want)}, navyše {len(have - want)})")
    if not meta["isolation_ok"]:
        probs.append("izolácia")
    if not meta.get("rows_code_ok"):
        probs.append("viac odtlačkov kódu")
    if meta.get("interrupted_last"):
        probs.append("posledný segment prerušený")
    if meta["errors"]:
        cells = {(r.get("job_kind"), json.loads(r["key"]).get("part"), json.loads(r["key"]).get("cell"))
                 for r in rows if "error" in r}
        if meta["errors"] > 0.001 * len(want) or len(cells) == 1:
            probs.append(f"{meta['errors']} chýb")
    if len({json.dumps(i, sort_keys=True) for i in meta["inputs_all"]}) != 1:
        probs.append("vstupy sa medzi segmentmi líšia")
    return probs


def validity(w: Callable[[str], None], c0: list[dict[str, Any]], ds: list[dict[str, Any]]) -> dict[str, Any]:
    """52 § 6: C0 proti E3 (99 % Newcombe; neplatné len ak interval vylučuje 0 a |Δ| ≥ 5 b. b.) a PF optima v B."""
    k1, n1 = sum(bool(rep.decisions(r)["k8diag"]) for r in c0), len(c0)
    k2, n2 = E3_K8_VALID
    d, lo, hi = rep.indep(k1, n1, k2, n2, float(stats.norm.ppf(0.995))) if n1 else (math.nan,) * 3
    ok_c0 = bool(n1) and not ((lo > 0 or hi < 0) and abs(d) >= 0.05)
    w(f"- C0 (replika E3, N 1 000, PF 1,50): 🟡 K8 · diag {cis(k1, n1)}, E3 {cis(k2, n2)}; rozdiel "
      f"{dfmt({'d': d, 'lo': lo, 'hi': hi})} b. b. (99 %) → {'bez preukázanej nezhody' if ok_c0 else '**nezhoda**'}.")
    bad = []
    groups: dict[tuple, list[float]] = defaultdict(list)
    for x in ds:
        if x["optB"] is not None and x["family"] != "garch" and x["part"] != "C5":
            groups[(x["part"], x["cell"], x["pf_target"])].append(x["optB"])
    for (part, cell, pf), v in sorted(groups.items()):
        m = float(np.median(v))
        if abs(m - pf) > 0.03:
            bad.append(f"{part} bunka {cell} PF {pf:.2f}: medián {m:.3f}")
    w(f"- PF optima v B (medián bunky, binárna a režimy) v tolerancii 0,03: "
      f"{'áno vo všetkých bunkách' if not bad else 'NIE — ' + '; '.join(bad[:10])}.")
    return {"c0": {"k": k1, "n": n1, "d": d, "lo": lo, "hi": hi, "ok": ok_c0}, "optB_bad": bad, "ok": ok_c0 and not bad}


# ------------------------------------------------------------------------------------------------ tabuľky
def rate(ds: list[dict[str, Any]], proc: str) -> tuple[int, int]:
    v = [d for d in ds if proc in d]
    return sum(bool(d[proc]) for d in v), len(v)


def cls_row(ds: list[dict[str, Any]], key: str) -> str:
    n = len(ds)
    c = defaultdict(int)
    for d in ds:
        if key in d:
            c[d[key]] += 1
    return " / ".join(pct(c[x] / n if n else None, 0) for x in CLASSES)


def fa_cell(ds: list[dict[str, Any]], proc: str) -> dict[str, Any]:
    v = [d for d in ds if proc in d]
    k, n = sum(bool(d[proc]) for d in v), len(v)
    has = sum(d["has"] for d in v) / n if n else None
    lo, hi = cp(k, n) if n else (math.nan, math.nan)
    return {"k": k, "n": n, "lo": lo, "hi": hi, "has": has, "verdict": fa_verdict(k, n, has)}


def group_verdict(cells: list[dict[str, Any]]) -> dict[str, Any]:
    k, n = sum(c["k"] for c in cells), sum(c["n"] for c in cells)
    lo, hi = cp(k, n) if n else (math.nan, math.nan)
    worst = max(cells, key=lambda c: (c["k"] / c["n"]) if c["n"] else 0.0) if cells else None
    exceeded = any(c["verdict"] == "preukázane prekročené" for c in cells)
    over2 = any(c["n"] and c["k"] / c["n"] > 0.02 for c in cells)
    tbl = np.array([[c["k"], c["n"] - c["k"]] for c in cells if c["n"]])
    p_hom = None
    if len(tbl) > 1 and tbl[:, 0].sum() > 0:
        p_hom = float(stats.chi2_contingency(tbl)[1])
    ok = n and hi < LIMIT and not exceeded and not over2
    v = "< 1 % splnené" if ok else ("preukázane prekročené" if n and lo > LIMIT else
                                    ("problém v scenári" if exceeded or over2 else "nerozhodnuté"))
    return {"k": k, "n": n, "lo": lo, "hi": hi, "verdict": v, "worst": worst, "p_hom": p_hom}


def main() -> None:  # noqa: C901 — jeden lineárny report
    rows, meta, ends = load()
    L: list[str] = []
    w = L.append
    gate = run_gate(meta, rows)
    ok_rows = [r for r in rows if "error" not in r]
    c0 = [r for r in ok_rows if r.get("job_kind") == "e3"]
    ds = [decide(r) for r in ok_rows if r.get("job_kind") == "e3c"]
    w("# 53 — E3-C: report (výstup 53_e3c_report.py)")
    w("")
    w(f"*{len(rows)} riadkov, chýb {meta['errors']}, segmentov {meta['segments']}, izolácia {meta['isolation_ok']}, "
      f"kód {meta['codes']}, čas jadra {meta['seconds'] / 3600:.1f} h.*")
    w("")
    w("## 0. Platnosť a izolácia")
    w("")
    val = validity(w, c0, ds)
    valid = not gate and val["ok"]
    if gate:
        w(f"- **Beh: {'; '.join(gate)}**")
    w(f"- **Výsledok: {'platné' if valid else 'NEPLATNÉ — mapy sa nevykladajú (52 § 6)'}.**")
    w("")
    out: dict[str, Any] = {"valid": valid, "gate": gate, "validity": val}
    by = defaultdict(list)
    for d in ds:
        by[d["part"]].append(d)

    # ---------------- C1
    w("## 1. C1 — profily TF × závislosť (MNQ, frekvencia profilu, binárna)")
    w("")
    c1 = by["C1"]
    out["C1"] = {}
    w("| profil | závislosť | PF | svety | A produkcia | C K8 · diag | E bez WF | T min(EWC, mes.) | stavy A (schv. / dáta / abs. / abs. ek. / nerozh.) | N L / B medián | ρ₁ L medián |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for prof in e3c.DIRECT:
        for dep in e3c.DEP:
            for pf in (1.00, 1.50, 1.75):
                cell = [d for d in c1 if d["profile"] == prof and d["dep"] == dep and d["pf_target"] == pf]
                if not cell:
                    continue
                res = {p: rate(cell, p) for p in ("A", "C", "E", "T")}
                out["C1"][f"{prof}|{dep}|{pf:.2f}"] = res
                nl = [d["nL"] for d in cell if d["nL"]]
                nb = [d["nB"] for d in cell if d["nB"]]
                rr = [d["rho1_L"] for d in cell if d["rho1_L"] is not None]
                w(f"| {prof} | {dep} | {pf:.2f} | {len(cell)} | {cis(*res['A'])} | {cis(*res['C'])} | {cis(*res['E'])} | "
                  f"{cis(*res['T'])} | {cls_row(cell, 'clsA')} | {np.median(nl) if nl else '—'} / "
                  f"{np.median(nb) if nb else '—'} | {f'{np.median(rr):.3f}' if rr else '—'} |")
    w("")
    w("**Závislosť proti `nez` (párovo, tie isté svety; Bonferroni 0,05/48):**")
    w("")
    w("| profil | závislosť | PF | A: rozdiel (CI) | C: rozdiel (CI) |")
    w("|---|---|---|---|---|")
    out["C1_dep"] = {}
    for prof in e3c.DIRECT:
        for dep in [x for x in e3c.DEP if x != "nez"]:
            for pf in (1.50, 1.75):
                row = []
                for p in ("A", "C"):
                    base = {d["seed"]: d[p] for d in c1 if d["profile"] == prof and d["dep"] == "nez" and d["pf_target"] == pf}
                    var = {d["seed"]: d[p] for d in c1 if d["profile"] == prof and d["dep"] == dep and d["pf_target"] == pf}
                    sd = sorted(set(base) & set(var))
                    m = mcnemar(np.array([var[s] for s in sd]), np.array([base[s] for s in sd]), 0.05 / 48)
                    out["C1_dep"][f"{prof}|{dep}|{pf:.2f}|{p}"] = m
                    row.append(dfmt(m))
                w(f"| {prof} | {dep} | {pf:.2f} | {row[0]} | {row[1]} |")
    w("")
    w("**Profily navzájom (`nez`, nepárovo; Bonferroni 0,05/24):**")
    w("")
    profs = list(e3c.DIRECT)
    out["C1_prof"] = {}
    for pf in (1.50, 1.75):
        for p in ("A", "C"):
            parts = []
            for i, a in enumerate(profs):
                for b in profs[i + 1:]:
                    xa = np.array([d[p] for d in c1 if d["profile"] == a and d["dep"] == "nez" and d["pf_target"] == pf])
                    xb = np.array([d[p] for d in c1 if d["profile"] == b and d["dep"] == "nez" and d["pf_target"] == pf])
                    m = indep(xa, xb, 0.05 / 24)
                    out["C1_prof"][f"{a}-{b}|{pf:.2f}|{p}"] = m
                    parts.append(f"{a} − {b} {dfmt(m)}")
            w(f"- PF {pf:.2f}, {PROCS[p]}: " + "; ".join(parts))
    w("")

    # ---------------- C2
    w("## 2. C2 — rodiny výsledkov (rýchly profil, MNQ)")
    w("")
    c2 = by["C2"]
    out["C2"] = {}
    w("| rodina | N na L (cieľ) | PF | svety | A | C | stavy A |")
    w("|---|---|---|---|---|---|---|")
    for fam in e3c.FAMILIES_C2:
        for n in e3c.N_C2:
            for pf in (1.00, 1.50, 1.75):
                cell = [d for d in c2 if d["family"] == fam and abs(d["per_year"] - round(n / e3c.mnq_l_years())) < 1
                        and d["pf_target"] == pf]
                res = {p: rate(cell, p) for p in ("A", "C")}
                out["C2"][f"{fam}|{n}|{pf:.2f}"] = res
                w(f"| {fam} | {n} | {pf:.2f} | {len(cell)} | {cis(*res['A'])} | {cis(*res['C'])} | {cls_row(cell, 'clsA')} |")
    w("")
    w("**GARCH a režimy proti binárnej (nepárovo, Bonferroni 0,05/16):**")
    w("")
    out["C2_cmp"] = {}
    for fam in ("garch", "regime"):
        for n in e3c.N_C2:
            f0 = round(n / e3c.mnq_l_years())
            for pf in (1.50, 1.75):
                parts = []
                for p in ("A", "C"):
                    xa = np.array([d[p] for d in c2 if d["family"] == fam and abs(d["per_year"] - f0) < 1 and d["pf_target"] == pf])
                    xb = np.array([d[p] for d in c2 if d["family"] == "binary" and abs(d["per_year"] - f0) < 1 and d["pf_target"] == pf])
                    m = indep(xa, xb, 0.05 / 16)
                    out["C2_cmp"][f"{fam}|{n}|{pf:.2f}|{p}"] = m
                    parts.append(f"{PROCS[p]} {dfmt(m)}")
                w(f"- {fam} − binárna, N {n}, PF {pf:.2f}: " + "; ".join(parts))
    w("")

    # ---------------- C3
    w("## 3. C3 — nízka frekvencia (MNQ, L 3,4 r., trezor 2,9 r., profil 1h)")
    w("")
    c3 = by["C3"]
    out["C3"] = {}
    w("| obch./rok | PF | svety | A produkcia | C K8 · diag | X výnimka | XC výnimka · K8 | stavy A | stavy X | N L / B medián (A) |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for f in e3c.FREQ_C3:
        for pf in (1.00, *PFS):
            cell = [d for d in c3 if d["per_year"] == f and d["pf_target"] == pf]
            res = {p: rate(cell, p) for p in ("A", "C", "X", "XC", "E", "T")}
            out["C3"][f"{f}|{pf:.2f}"] = {**res, "cls": {k: cls_row(cell, k) for k in ("clsA", "clsX")}}
            nl = [d["nL"] for d in cell if d["nL"]]
            nb = [d["nB"] for d in cell if d["nB"]]
            w(f"| {f} | {pf:.2f} | {len(cell)} | {cis(*res['A'])} | {cis(*res['C'])} | "
              f"{cis(*res['X']) if res['X'][1] else '—'} | {cis(*res['XC']) if res['XC'][1] else '—'} | "
              f"{cls_row(cell, 'clsA')} | {cls_row(cell, 'clsX') if res['X'][1] else '—'} | "
              f"{np.median(nl) if nl else '—'} / {np.median(nb) if nb else '—'} |")
    w("")
    w("*Stavy: úspešné schválenie / nedostatok dát / preukázaná absencia kladnej / … ekonomicky dostatočnej / "
      "štatisticky nerozhodnuté (% svetov).*")
    w("")
    w("**Výnimka X proti produkcii A (párovo, Bonferroni 0,05/15):**")
    w("")
    out["C3_exc"] = {}
    for f in [x for x in e3c.FREQ_C3 if x <= e3c.FREQ_EXC["C3"]]:
        parts = []
        for pf in PFS:
            cell = [d for d in c3 if d["per_year"] == f and d["pf_target"] == pf and "X" in d]
            m = mcnemar(np.array([d["X"] for d in cell]), np.array([d["A"] for d in cell]), 0.05 / 15)
            out["C3_exc"][f"{f}|{pf:.2f}"] = m
            parts.append(f"PF {pf:.2f} {dfmt(m)}")
        w(f"- {f}/rok: " + "; ".join(parts))
    w("")
    w("**Potrebná frekvencia pri L MNQ (N = frekvencia × 3,41; izotonicky; „potvrdené“ = dolná CP ≥ cieľ):**")
    w("")
    out["C3_need"] = {}
    for p in ("A", "C", "X"):
        for pf in PFS:
            ks, ns = [], []
            grid = tuple(x for x in e3c.FREQ_C3 if p != "X" or x <= e3c.FREQ_EXC["C3"])
            for f in grid:
                k, n = rate([d for d in c3 if d["per_year"] == f and d["pf_target"] == pf], p)
                ks.append(k)
                ns.append(n)
            for tgt in TARGETS:
                a = n_star(ks, ns, tgt, grid)
                b = confirmed(ks, ns, tgt, grid)
                out["C3_need"][f"{p}|{pf:.2f}|{tgt}"] = {"point": a, "confirmed": b}
                w(f"- {PROCS[p]}, PF {pf:.2f}, sila {int(tgt * 100)} %: bod {a if a else 'nedosiahnuté'} / rok"
                  f"{'' if not a else f' (N ≈ {a * e3c.mnq_l_years():.0f})'}, potvrdené {b if b else 'nie'}")
    w("")

    # ---------------- C4
    w("## 4. C4 — dĺžka histórie a trezoru (syntetický trh, profil 1h, k a t_req MNQ)")
    w("")
    c4 = by["C4"]
    out["C4"] = {}
    w("| L rokov | obch./rok | N na L | PF | svety | A | C | X | stavy A |")
    w("|---|---|---|---|---|---|---|---|---|")
    for ly in e3c.L_YEARS_C4:
        for f in e3c.FREQ_C4:
            for pf in (1.00, *PFS):
                cell = [d for d in c4 if d["l_years"] == ly and d["per_year"] == f and d["pf_target"] == pf]
                res = {p: rate(cell, p) for p in ("A", "C", "X", "XC")}
                out["C4"][f"{ly}|{f}|{pf:.2f}"] = res
                w(f"| {ly:g} | {f} | {f * ly:.0f} | {pf:.2f} | {len(cell)} | {cis(*res['A'])} | {cis(*res['C'])} | "
                  f"{cis(*res['X']) if res['X'][1] else '—'} | {cls_row(cell, 'clsA')} |")
    w("")
    w("**Potrebné roky vývojových dát L (B = 0,86 L) pri frekvencii:**")
    w("")
    out["C4_need_L"] = {}
    grid_l = e3c.L_YEARS_C4
    for p in ("A", "C"):
        for f in e3c.FREQ_C4:
            for pf in PFS:
                ks, ns = zip(*[rate([d for d in c4 if d["l_years"] == ly and d["per_year"] == f and d["pf_target"] == pf], p)
                               for ly in grid_l])
                for tgt in TARGETS:
                    a, b = n_star(list(ks), list(ns), tgt, grid_l), confirmed(list(ks), list(ns), tgt, grid_l)
                    out["C4_need_L"][f"{p}|{f}|{pf:.2f}|{tgt}"] = {"point": a, "confirmed": b}
                w(f"- {PROCS[p]}, {f}/rok, PF {pf:.2f}: 50 % → "
                  f"{out['C4_need_L'][f'{p}|{f}|{pf:.2f}|0.5']['point'] or 'nedosiahnuté'} r., 80 % → "
                  f"{out['C4_need_L'][f'{p}|{f}|{pf:.2f}|0.8']['point'] or 'nedosiahnuté'} r.")
    w("")
    w("**Potrebné roky trezoru (horizonty za L; ten istý kandidát; celý proces s trezorom h rokov):**")
    w("")
    hz_grid = tuple(str(h) for h in e3c.VAULT_YEARS)
    out["C4_need_B"] = {}
    w("| L | obch./rok | PF | proces | sila podľa rokov trezoru 1 / 2 / 3 / 5 / 7 / 10 | 50 % | 80 % |")
    w("|---|---|---|---|---|---|---|")
    for ly in e3c.L_YEARS_C4:
        for f in e3c.FREQ_C4:
            for pf in PFS:
                cell = [d for d in c4 if d["l_years"] == ly and d["per_year"] == f and d["pf_target"] == pf]
                for p, pre in (("A", "pre_A"), ("C", "pre_C")):
                    ks = [sum(bool(d[pre] and (d["hz"].get(h) or {}).get("passed")) for d in cell) for h in hz_grid]
                    ns = [len(cell)] * len(hz_grid)
                    a = {t: n_star(ks, ns, t, tuple(e3c.VAULT_YEARS)) for t in TARGETS}
                    out["C4_need_B"][f"{ly}|{f}|{pf:.2f}|{p}"] = {"k": ks, "n": len(cell), "need": a}
                    w(f"| {ly:g} | {f} | {pf:.2f} | {PROCS[p]} | " + " / ".join(pct(k / len(cell) if cell else None, 0)
                                                                              for k in ks)
                      + f" | {a[0.5] or '—'} | {a[0.8] or '—'} |")
    w("")
    w("**Obchody proti kalendáru (logistická regresia; koeficient log rokov pri pevnom log N, 95 % CI):**")
    w("")
    out["C4_logit"] = {}
    for p in ("A", "C"):
        for pf in PFS:
            sub = [d for d in c4 if d["pf_target"] == pf]
            X = np.array([[math.log(d["per_year"] * d["l_years"]), math.log(d["l_years"])] for d in sub])
            y = np.array([float(d[p]) for d in sub])
            fit = logit_fit(X, y)
            out["C4_logit"][f"L|{p}|{pf:.2f}"] = fit
            if fit:
                b, se = fit["coef"][2], fit["se"][2]
                w(f"- L, {PROCS[p]}, PF {pf:.2f}: log N {fit['coef'][1]:+.2f} (± {1.96 * fit['se'][1]:.2f}), "
                  f"log rokov L {b:+.2f} ({b - 1.96 * se:+.2f} až {b + 1.96 * se:+.2f})")
            # trezor: úspech trezoru na horizonte medzi kandidátmi, ktorí prešli 4–9 (log N v trezore, log rokov)
            Xv, yv, gv = [], [], []
            for d in sub:
                if not d["pre_" + p]:
                    continue
                for h in hz_grid:
                    v = d["hz"].get(h) or {}
                    if v.get("trades"):
                        Xv.append([math.log(v["trades"]), math.log(float(h))])
                        yv.append(float(bool(v.get("passed"))))
                        gv.append(d["seed"])
            fitv = logit_fit(np.array(Xv), np.array(yv), np.array(gv)) if Xv else None
            out["C4_logit"][f"B|{p}|{pf:.2f}"] = fitv
            if fitv:
                b, se = fitv["coef"][2], fitv["se"][2]
                w(f"- trezor, {PROCS[p]}, PF {pf:.2f}: log N v trezore {fitv['coef'][1]:+.2f}, log rokov trezoru "
                  f"{b:+.2f} ({b - 1.96 * se:+.2f} až {b + 1.96 * se:+.2f}) (chyby robustné po svetoch)")
    w("")
    w("**Rovnaké N na L, iná dĺžka (priame dvojice):**")
    w("")
    pairs = [((100, 5.0), (50, 10.0)), ((225, 2.5), (100, 5.0)), ((100, 2.5), (50, 5.0)), ((225, 10.0), (100, 10.0))]
    for (fa, la), (fb, lb) in pairs[:3]:
        for pf in PFS:
            xa = np.array([d["A"] for d in c4 if d["per_year"] == fa and d["l_years"] == la and d["pf_target"] == pf])
            xb = np.array([d["A"] for d in c4 if d["per_year"] == fb and d["l_years"] == lb and d["pf_target"] == pf])
            m = indep(xa, xb, 0.05)
            w(f"- N ≈ {fa * la:.0f}: {fa}/rok × {la:g} r. − {fb}/rok × {lb:g} r., PF {pf:.2f}, produkcia {dfmt(m)}")
    w("")

    # ---------------- C5
    w("## 5. C5 — náklady podľa TF (párovo na svetoch C1 `nez`)")
    w("")
    c5 = by["C5"]
    out["C5"] = {}
    w("| profil | náklad TF (R) | PF (čistý pri 0,0329) | variant | A: s nákladom TF / základ / rozdiel | C: s nákladom TF / základ / rozdiel | čistý populačný PF kandidáta v B (medián) |")
    w("|---|---|---|---|---|---|---|")
    for prof in e3c.DIRECT:
        for pf in (1.50, 1.75):
            base = {d["seed"]: d for d in c1 if d["profile"] == prof and d["dep"] == "nez" and d["pf_target"] == pf}
            for var in ("hruba", "cista"):
                vv = {d["seed"]: d for d in c5 if d["profile"] == prof and d["pf_target"] == pf and d["c5"] == var}
                sd = sorted(set(base) & set(vv))
                cells = []
                for p in ("A", "C"):
                    m = mcnemar(np.array([vv[s][p] for s in sd]), np.array([base[s][p] for s in sd]), 0.05 / 32)
                    out["C5"][f"{prof}|{pf:.2f}|{var}|{p}"] = m
                    cells.append(f"{pct(m['a'] / m['n'] if m['n'] else None)} / {pct(m['b'] / m['n'] if m['n'] else None)} / {dfmt(m)}")
                pb = [vv[s]["candB"] for s in sd if vv[s]["candB"] is not None]
                cost = vv[sd[0]]["cost"] if sd else None
                lab = "rovnaká hrubá výhoda" if var == "hruba" else "rovnaký čistý PF po nákladoch TF"
                w(f"| {prof} | {cost:.4f} | {pf:.2f} | {lab} | {cells[0]} | {cells[1]} | "
                  f"{f'{np.median(pb):.3f}' if pb else '—'} |" if cost is not None else f"| {prof} | — | {pf:.2f} | {lab} | — | — | — |")
    w("")

    # ---------------- ochrana
    w("## 6. Ochrana — falošné schválenia na PF 1,00 (52 § 5.2)")
    w("")
    out["FA"] = {"cells": {}, "groups": {}}
    cells_fa: dict[str, dict[str, Any]] = {}

    def add(name: str, ds_: list[dict[str, Any]], procs: tuple[str, ...]) -> None:
        for p in procs:
            c = fa_cell(ds_, p)
            if c["n"]:
                cells_fa[f"{name}|{p}"] = c

    for prof in e3c.DIRECT:
        for dep in e3c.DEP:
            add(f"C1 {prof} {dep}", [d for d in c1 if d["profile"] == prof and d["dep"] == dep and d["pf_target"] == 1.00],
                ("A", "C"))
    for fam in e3c.FAMILIES_C2:
        for n in e3c.N_C2:
            f0 = round(n / e3c.mnq_l_years())
            add(f"C2 {fam} N{n}", [d for d in c2 if d["family"] == fam and abs(d["per_year"] - f0) < 1
                                    and d["pf_target"] == 1.00], ("A", "C"))
    for f in e3c.FREQ_C3:
        add(f"C3 {f}/rok", [d for d in c3 if d["per_year"] == f and d["pf_target"] == 1.00], ("A", "C", "X", "XC"))
    for ly in e3c.L_YEARS_C4:
        for f in e3c.FREQ_C4:
            add(f"C4 L{ly:g} {f}/rok", [d for d in c4 if d["l_years"] == ly and d["per_year"] == f and d["pf_target"] == 1.00],
                ("A", "C", "X", "XC"))
    out["FA"]["cells"] = cells_fa
    w("**Jednotlivé scenáre:**")
    w("")
    w("| scenár | proces | FP / svety (CP 95 %) | svety s kandidátom | výrok |")
    w("|---|---|---|---|---|")
    for name, c in cells_fa.items():
        sc, p = name.rsplit("|", 1)
        w(f"| {sc} | {PROCS[p]} | {cis(c['k'], c['n'], 0.05)} | {pct(c['has'], 0)} % | {c['verdict']} |")
    w("")

    def grp(name: str, pred: Callable[[str], bool], procs: tuple[str, ...]) -> None:
        for p in procs:
            mem = [c for k, c in cells_fa.items() if k.endswith(f"|{p}") and pred(k.rsplit("|", 1)[0])]
            if mem:
                out["FA"]["groups"][f"{name}|{p}"] = group_verdict(mem)

    for dep in e3c.DEP:
        grp(f"C1 závislosť {dep}", lambda s, dep=dep: s.startswith("C1 ") and s.endswith(f" {dep}"), ("A", "C"))
    for prof in e3c.DIRECT:
        grp(f"C1 profil {prof} (nez)", lambda s, prof=prof: s == f"C1 {prof} nez", ("A", "C"))
    for fam in e3c.FAMILIES_C2:
        grp(f"C2 rodina {fam}", lambda s, fam=fam: s.startswith(f"C2 {fam} "), ("A", "C"))
    grp("C3 nízka frekvencia ≤ 75", lambda s: s.startswith("C3 ") and int(s.split()[1].split("/")[0]) <= 75, ("A", "C", "X", "XC"))
    grp("C3 všetky", lambda s: s.startswith("C3 "), ("A", "C", "X", "XC"))
    for f in e3c.FREQ_C4:
        grp(f"C4 frekvencia {f}/rok", lambda s, f=f: s.startswith("C4 ") and s.endswith(f" {f}/rok"), ("A", "C", "X", "XC"))
    for ly in e3c.L_YEARS_C4:
        grp(f"C4 L {ly:g} r.", lambda s, ly=ly: s.startswith(f"C4 L{ly:g} "), ("A", "C", "X", "XC"))
    grp("C4 spolu", lambda s: s.startswith("C4 "), ("A", "C", "X", "XC"))
    grp("celý E3-C (nez)", lambda s: (s.startswith("C1 ") and s.endswith(" nez")) or s.startswith(("C2 ", "C3 ", "C4 ")),
        ("A", "C"))
    w("**Agregované skupiny (splnené len bez prekročenej bunky a bez bunky nad 2 %):**")
    w("")
    w("| skupina | proces | FP / svety (CP 95 %) | výrok | najhoršia bunka | homogenita p |")
    w("|---|---|---|---|---|---|")
    for name, g in out["FA"]["groups"].items():
        sc, p = name.rsplit("|", 1)
        wc = g["worst"]
        wn = next((k for k, c in cells_fa.items() if c is wc), "—")
        ph = "—" if g["p_hom"] is None else f"{g['p_hom']:.3f}"
        w(f"| {sc} | {PROCS[p]} | {cis(g['k'], g['n'])} | {g['verdict']} | {wn.rsplit('|', 1)[0]} "
          f"{cis(wc['k'], wc['n']) if wc else ''} | {ph} |")
    w("")
    w("- Dostatočnosť: horná CP < 1 % vyžaduje pri 0 FP ≥ 368 svetov, pri 1 FP ≥ 556, pri 2 FP ≥ 722; menšie bunky s 0 FP "
      "sú „nerozhodnuté (malá vzorka)“.")
    dead = defaultdict(lambda: [0, 0])
    for d in ds:
        if d["pf_target"] > 1.00 and d["candB"] is not None:
            for p in ("A", "C"):
                if d[p]:
                    dead[p][1] += 1
                    dead[p][0] += d["candB"] <= 1.00
    for p in ("A", "C"):
        k, n = dead[p]
        w(f"- Diagnosticky, {PROCS[p]}: schválení kandidáti s populačným čistým PF v B ≤ 1,00 vo svetoch s výhodou "
          f"{cis(k, n)}.")
    out["FA"]["dead_candidates"] = dict(dead)
    w("")

    # ---------------- skutočné N (diagnostické)
    w("## 7. Skutočné N kandidáta (DIAGNOSTICKÉ — výberové skreslenie, 52 § 5.1)")
    w("")
    out["actual"] = {}
    pool = [d for d in ds if d["part"] in ("C1", "C3", "C4") and d["dep"] in ("nez", None) and d["has"]]
    for basis, key in (("trezor (B)", "nB"), ("L", "nL")):
        w(f"**Podľa skutočného N {basis}:**")
        w("")
        w("| N (najbližší) | PF | svety s kandidátom | A | C | stavy A |")
        w("|---|---|---|---|---|---|")
        for b in ACTUAL_BINS:
            for pf in PFS:
                cell = [d for d in pool if d[key] and d["pf_target"] == pf
                        and min(ACTUAL_BINS, key=lambda x: abs(math.log(x) - math.log(d[key]))) == b
                        and 0.8 * b <= d[key] <= 1.25 * b]
                ra, rc = rate(cell, "A"), rate(cell, "C")
                out["actual"][f"{key}|{b}|{pf:.2f}"] = {"A": ra, "C": rc}
                w(f"| {b} | {pf:.2f} | {len(cell)} | {cis(*ra)} | {cis(*rc)} | {cls_row(cell, 'clsA')} |")
        w("")

    # ---------------- TF tabuľka
    w("## 8. TF 2m–4h: priame a odvodené")
    w("")
    prof_tf = e3c.profiles()["tf"]
    direct_tf = {v: k for k, v in e3c.DIRECT.items()}
    out["TF"] = {}
    w("| TF | parametre | frekvencia p10 / p50 / p90 | držanie med. / p90 | overnight | deň ≥ 2 | náklad R | A pri PF 1,50 / 1,75 (p50 frekvencia) | zdroj sily |")
    w("|---|---|---|---|---|---|---|---|---|")
    for tf in ("2m", "3m", "5m", "10m", "15m", "20m", "30m", "45m", "1h", "2h", "3h", "4h"):
        p = prof_tf[tf]
        f50 = p["per_year_p10_50_90"][1]
        vals, src = [], ""
        for pf in (1.50, 1.75):
            if tf in direct_tf:
                k, n = rate([d for d in c1 if d["profile"] == direct_tf[tf] and d["dep"] == "nez" and d["pf_target"] == pf], "A")
                vals.append(k / n if n else None)
                src = "priamo simulované (C1)"
            else:
                grid = [f for f in e3c.FREQ_C3]
                if f50 < grid[0] or f50 > grid[-1]:
                    near = min(e3c.DIRECT.values(), key=lambda t: abs(math.log(TF_MIN[t]) - math.log(TF_MIN[tf])))
                    k, n = rate([d for d in c1 if d["profile"] == direct_tf[near] and d["dep"] == "nez" and d["pf_target"] == pf], "A")
                    vals.append(k / n if n else None)
                    src = f"odvodené: frekvencia mimo radu C3, najbližší priamy profil {near}"
                else:
                    i = max(j for j, f in enumerate(grid) if f <= f50)
                    j2 = min(i + 1, len(grid) - 1)
                    ra = rate([d for d in c3 if d["per_year"] == grid[i] and d["pf_target"] == pf], "A")
                    rb = rate([d for d in c3 if d["per_year"] == grid[j2] and d["pf_target"] == pf], "A")
                    pa, pb = (ra[0] / ra[1] if ra[1] else 0.0), (rb[0] / rb[1] if rb[1] else 0.0)
                    t = 0.0 if j2 == i else (math.log(f50) - math.log(grid[i])) / (math.log(grid[j2]) - math.log(grid[i]))
                    vals.append((1 - t) * pa + t * pb)
                    src = "odvodené: frekvenčný rad C3 (profil 1h)"
        cr = p.get("cost_r_p25_50_75")
        out["TF"][tf] = {"freq": p["per_year_p10_50_90"], "A": vals, "source": src, "params": p["source"]}
        w(f"| {tf} | {p['source']} | {' / '.join(f'{x:.0f}' for x in p['per_year_p10_50_90'])} | "
          f"{p['hold_med']:.0f} / {p['hold_p90']:.0f} | {pct(p['overnight'], 0)} % | {pct(p['multi_day'], 0)} % | "
          f"{f'{cr[1]:.3f}' if cr else '—'} | {' / '.join(pct(v, 0) for v in vals)} % | {src} |")
    w("")
    w("*Náklad TF je odhad z L bez stopu. Sila pri nákladoch TF: C5 (priame profily); pre ostatné TF sa náklad "
      "interpoluje a efekt sa berie z najbližšieho priameho profilu.*")
    w("")

    # ---------------- praktická tabuľka
    w("## 9. Praktická tabuľka (52 § 5.6)")
    w("")
    w("| PF | sila | proces | potrebná frekvencia pri L 3,4 r. (C3) | potrebné roky L pri 20 / 50 / 100 / 225 obch./rok (C4) | potrebné roky trezoru pri L 3,4 r. a 20 / 50 / 100 / 225 (C4) |")
    w("|---|---|---|---|---|---|")
    for pf in PFS:
        for tgt in TARGETS:
            for p in ("A", "C"):
                a = out["C3_need"].get(f"{p}|{pf:.2f}|{tgt}", {}).get("point")
                ly = [out["C4_need_L"].get(f"{p}|{f}|{pf:.2f}|{tgt}", {}).get("point") for f in e3c.FREQ_C4]
                by_ = [out["C4_need_B"].get(f"3.4|{f}|{pf:.2f}|{p}", {}).get("need", {}).get(tgt) for f in e3c.FREQ_C4]
                w(f"| {pf:.2f} | {int(tgt * 100)} % | {PROCS[p]} | {f'{a}/rok (N ≈ {a * e3c.mnq_l_years():.0f})' if a else 'nedosiahnuté (≤ 250/rok)'} | "
                  f"{' / '.join(f'{x:g}' if x else '—' for x in ly)} | {' / '.join(f'{x:g}' if x else '—' for x in by_)} |")
    w("")
    w("*„—“ = nedosiahnuté v rozsahu (L do 10 r., trezor do 10 r.); neextrapoluje sa.*")
    w("")

    # ---------------- F1_30 diagnostika
    w("## 10. Diagnostické upozornenie F1_30 (bez vplyvu na rozhodnutie)")
    w("")
    n_f, n_a = 0, 0
    for d in ds:
        if d["A"] and d.get("trades_B"):
            x = np.array(d["trades_B"], dtype=float) / 10.0
            nb = len(x)
            nl = d["nL"] or 0
            if nl < 750 or nl > 3000:
                continue
            grid = sorted(F1_THR)
            lo_ = max(g for g in grid if g <= nl)
            hi_ = min(g for g in grid if g >= nl)
            t = 0.0 if lo_ == hi_ else (math.log(nl) - math.log(lo_)) / (math.log(hi_) - math.log(lo_))
            thr = (1 - t) * F1_THR[lo_] + t * F1_THR[hi_]
            tail = x[int(nb * 0.7):]
            if len(tail) < 10:
                continue
            m = tail.mean()
            e = tail - m
            lag = int(math.floor(4 * (len(tail) / 100) ** (2 / 9)))
            s = float(e @ e) / len(tail)
            for k in range(1, lag + 1):
                s += 2 * (1 - k / (lag + 1)) * float(e[k:] @ e[:-k]) / len(tail)
            tstat = m / math.sqrt(max(s, 1e-12) / len(tail))
            n_a += 1
            n_f += -tstat > thr
    out["F1_30"] = {"flagged": n_f, "approved_with_threshold": n_a}
    w(f"- Schválenia produkcie s N na L 750–3 000 (prahy E5 interpolované v log N): F1_30 by označil {cis(n_f, n_a)}. "
      "Len informácia; nie je súčasťou žiadneho procesu.")
    w("")
    CELLS.write_text(json.dumps(out, indent=1, default=float, ensure_ascii=False), encoding="utf-8")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
