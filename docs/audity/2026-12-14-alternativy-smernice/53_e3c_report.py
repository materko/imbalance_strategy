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

STAGE = sys.argv[1] if len(sys.argv) > 1 else "e3c"     # `e3c_smoke` = dymový beh (len test reportu)
WORK = Path(CALIBRATION_WORK) / STAGE
OUT = HERE / ("53_E3C_report.md" if STAGE == "e3c" else f"53_E3C_report_{STAGE}.md")
CELLS = HERE / ("53_E3C_cells.json" if STAGE == "e3c" else f"53_E3C_cells_{STAGE}.json")
LIMIT = 0.01
EDGE_MIN = 1.10
TARGETS = (0.5, 0.8)
PFS = (1.50, 1.75, 2.00)
PROCS = {"A": "produkcia", "C": "K8 · diag", "E": "bez WF (výsk.)", "T": "min(EWC, mes.) (výsk.)",
         "X": "výnimka § 16", "XC": "výnimka · K8 · diag"}
CLASSES = ("úspešné schválenie", "nedostatok dát", "preukázaná absencia kladnej výhody",
           "preukázaná absencia ekonomicky dostatočnej výhody", "štatisticky nerozhodnuté")
ACTUAL_BINS = (150, 200, 300, 400, 500, 750, 1000)
F1_THR = {int(n): t["F1_30"] for n, t in json.loads((HERE / "44_E5_VYBER.json").read_text(encoding="utf-8"))
          ["thresholds"].items()}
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


N_LOGIT = 15        # (C, E) × 3 PF × L + (C, E, X) × 3 PF × trezor; X v osi L neodhadnuteľné, A popisne


def perm_hom(tbl: np.ndarray, reps: int = 100_000) -> float:
    """Presný (Monte Carlo permutačný) test homogenity FP podielov cez bunky: štatistika χ² na tabuľke 2 × K, nulové
    rozdelenie náhodným rozdelením všetkých FP medzi svety (pevný seed; 52 § 5.2)."""
    k, n = tbl[:, 0].astype(int), tbl.sum(axis=1).astype(int)
    tot, N = int(k.sum()), int(n.sum())
    exp = n * tot / N

    def chi(x: np.ndarray) -> np.ndarray:
        e = np.where(exp > 0, exp, 1.0)
        return (((x - exp) ** 2) / e).sum(axis=-1)

    rng = np.random.default_rng(20261218)
    sim = rng.multivariate_hypergeometric(n, tot, size=reps)
    return float((chi(sim) >= chi(k) - 1e-12).mean())


def medf(ds: list[dict[str, Any]], key: str) -> str:
    v = [d[key] for d in ds if d.get(key) is not None]
    return f"{np.median(v):.3f}".replace(".", ",") if v else "—"


def pfpair(ds: list[dict[str, Any]]) -> str:
    """Populačný PF optima v B po nákladoch / pred nákladmi (medián svetov bunky; 52 § 5.4)."""
    return f"{medf(ds, 'optB')} / {medf(ds, 'optB_gross')}"


def admissible(p: str, f: float) -> bool:
    """Kandidát procesu je pri frekvencii pravidlom prípustný (A a C: dno 50/rok; X a XC: dno 20/rok)."""
    return f >= (20 if p in ("X", "XC") else 50)


def free_floor(p: str, f: float) -> bool:
    """Bunka bez väzby na dno frekvencie (pre regresiu kalendára): A, C, E nad 50/rok, X a XC nad 20/rok."""
    return f > (20 if p in ("X", "XC") else 50)


def nearest_direct(tf: str) -> str:
    """Najbližší priamy profil v log minút TF; pri zhode (30m, 2h) nižší TF (vopred, 52 § 5.5)."""
    return min(e3c.DIRECT.values(), key=lambda t: (round(abs(math.log(TF_MIN[t]) - math.log(TF_MIN[tf])), 9), TF_MIN[t]))


def need_s(x: dict[str, Any], unit: str) -> str:
    if x.get("rule"):
        return "neprípustné pravidlom (dno 50/rok)"
    return f"{x['point']:g} {unit}" if x.get("point") else "nedosiahnuté v rozsahu"


def sep_flag(fit: dict[str, Any]) -> str:
    """Značka (kvázi)separácie: veľké koeficienty alebo chyby z IRLS."""
    big = any(abs(c) > 15 for c in fit["coef"]) or any((not math.isfinite(e)) or e > 10 for e in fit["se"])
    return " — **separácia, koeficienty nespoľahlivé**" if big else ""


def pw(k: int, n: int) -> str:
    """Sila s CP 95 % a MCSE (52 § 5.1)."""
    if not n:
        return "—"
    return f"{cis(k, n)} ± {pct(math.sqrt(k / n * (1 - k / n) / n), 1)}"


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


def hold_from(pts: list[float], target: float, grid: tuple[Any, ...]) -> Any:
    """Najmenší bod mriežky, od ktorého bodová sila ≥ cieľ pri ňom aj všetkých väčších (bez vyhladenia)."""
    for i in range(len(pts)):
        if all(x >= target for x in pts[i:]):
            return grid[i]
    return None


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
    if len(y) < 30:
        return {"none": "menej ako 30 pozorovaní"}
    if y.min() == y.max():
        return {"none": "len jedna trieda výsledku"}
    A = np.column_stack([np.ones(len(y)), X])
    if np.linalg.matrix_rank(A) < A.shape[1]:
        return {"none": "kolineárne stĺpce"}
    b = np.zeros(A.shape[1])
    for _ in range(50):
        eta = np.clip(A @ b, -30, 30)
        p = 1 / (1 + np.exp(-eta))
        W = np.maximum(p * (1 - p), 1e-9)
        H = A.T @ (A * W[:, None])
        try:
            step = np.linalg.solve(H, A.T @ (y - p))
        except np.linalg.LinAlgError:
            return {"none": "singulárna matica"}
        b = b + step
        if np.max(np.abs(step)) < 1e-8:
            break
    try:
        Hi = np.linalg.inv(H)
    except np.linalg.LinAlgError:
        return {"none": "singulárna matica"}
    if groups is not None:
        sc = A * (y - p)[:, None]
        _u, inv = np.unique(groups, return_inverse=True)
        G = np.zeros((int(inv.max()) + 1, A.shape[1]))
        np.add.at(G, inv, sc)
        se = np.sqrt(np.diag(Hi @ (G.T @ G) @ Hi))
    else:
        se = np.sqrt(np.diag(Hi))
    if not all(math.isfinite(x) for x in (*b, *se)):
        return {"none": "nekonečné alebo neurčené chyby"}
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
    d["pre_E"] = f["k4"] and f["k5"] and f["k9"]
    d["nL"] = (ex.get("L") or {}).get("n")
    d["nB"] = (ex.get("B") or {}).get("n")
    d["rho1_L"] = ex.get("rho1_L")
    d["shape_L"] = ex.get("shape_L") or {}
    tr = r.get("truth_e2") or {}
    d["candB"] = (tr.get("B") or {}).get("pf")
    d["candB_gross"] = tr.get("gross_B")
    d["optB_gross"] = tr.get("opt_gross_B")
    t0 = r.get("truth") or {}
    d["dead"] = (d["candB"] <= 1.00) if d["candB"] is not None else (
        (t0.get("cand_net_B") or 0) <= 0 if t0.get("cand_net_B") is not None else None)
    d["optB"] = (tr.get("opt_B") or {}).get("pf")
    d["optL"] = (tr.get("opt_L") or {}).get("pf")
    d["hz"] = {h: v for h, v in (r.get("horizons") or {}).items()}
    d["trades_B"] = r.get("trades_B")
    x = r.get("exception")
    if x is not None:
        fx = _steps_flags(x.get("steps") or {})
        exx = x.get("e3") or {}
        d["hasX"] = fx["has"]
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
    meta["ends"] = ends
    return rows, meta, ends


def run_gate(meta: dict[str, Any], rows: list[dict[str, Any]]) -> list[str]:
    want = {j["key"] for j in (e3c.plan() if STAGE == "e3c" else e3c.smoke_plan())}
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
    import subprocess

    commits = {m.get("commit") for m in meta.get("ends", [])}
    meta["run_commits"] = sorted(c for c in commits if c)
    for c in meta["run_commits"]:      # report a metodika presne v stave commitu behu (52 § 6)
        d = subprocess.run(["git", "diff", "--quiet", c, "--", str(HERE / "53_e3c_report.py"),
                            str(HERE / "52_METODIKA_E3C.md")], capture_output=True)
        if d.returncode != 0:
            probs.append(f"report alebo metodika sa od commitu behu {c[:9]} zmenili")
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
        if x["optB"] is not None and x["family"] != "garch" and not (x["part"] == "C5" and x["c5"] == "hruba"):
            groups[(x["part"], x["cell"], x["pf_target"], x.get("c5"), x.get("profile"))].append(x["optB"])
    for (part, cell, pf, _c5, _pr), v in sorted(groups.items(), key=lambda kv: str(kv[0])):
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
    hk = "hasX" if proc in ("X", "XC") else "has"
    has = sum(bool(d.get(hk)) for d in v) / n if n else None
    lo, hi = cp(k, n) if n else (math.nan, math.nan)
    return {"k": k, "n": n, "lo": lo, "hi": hi, "has": has, "verdict": fa_verdict(k, n, has)}


def group_verdict(cells_all: list[dict[str, Any]]) -> dict[str, Any]:
    """Skupina z otestovaných buniek (bunky „netestované“ sa vynechajú z čitateľa aj menovateľa a vypíšu sa, aby
    agregát nezakryl scenár, kde proces kandidáta nemá)."""
    cells = [c for c in cells_all if not c["verdict"].startswith("netestované")]
    untested = len(cells_all) - len(cells)
    k, n = sum(c["k"] for c in cells), sum(c["n"] for c in cells)
    lo, hi = cp(k, n) if n else (math.nan, math.nan)
    worst = max(cells, key=lambda c: (c["k"] / c["n"]) if c["n"] else 0.0) if cells else None
    exceeded = any(c["verdict"] == "preukázane prekročené" for c in cells)
    over2 = any(c["n"] and c["k"] / c["n"] > 0.02 for c in cells)
    tbl = np.array([[c["k"], c["n"] - c["k"]] for c in cells if c["n"]])
    p_hom = None
    if len(tbl) > 1 and tbl[:, 0].sum() > 0:
        p_hom = perm_hom(tbl)
    ok = n and hi < LIMIT and not exceeded and not over2
    v = "< 1 % splnené" if ok else ("preukázane prekročené" if n and lo > LIMIT else
                                    ("problém v scenári" if exceeded or over2 else
                                     ("netestované" if not n else "nerozhodnuté")))
    if untested and n:
        v += f" (bez {untested} netestovaných buniek z {len(cells_all)})"
    return {"k": k, "n": n, "lo": lo, "hi": hi, "verdict": v, "worst": worst, "p_hom": p_hom, "untested": untested}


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
      f"kód {meta['codes']}, commit behu {[c[:9] for c in meta.get('run_commits', [])]}, "
      f"čas jadra {meta['seconds'] / 3600:.1f} h.*")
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
    w("| profil | závislosť | PF čistý / hrubý optima v B | svety | A produkcia (± MCSE) | C K8 · diag | E bez WF | T min(EWC, mes.) | stavy A (schv. / dáta / abs. / abs. ek. / nerozh.) | N L / B medián | ρ₁ L medián |")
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
                w(f"| {prof} | {dep} | {pfpair(cell)} | {len(cell)} | {pw(*res['A'])} | {cis(*res['C'])} | {cis(*res['E'])} | "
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
                w(f"| {fam} | {n} | {pf:.2f} | {len(cell)} | {pw(*res['A'])} | {cis(*res['C'])} | {cls_row(cell, 'clsA')} |")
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
    w("| obch./rok | PF čistý / hrubý optima v B | svety | A produkcia (± MCSE) | C K8 · diag | X výnimka | XC výnimka · K8 | stavy A | stavy X | N L / B medián (A) |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for f in e3c.FREQ_C3:
        for pf in (1.00, *PFS):
            cell = [d for d in c3 if d["per_year"] == f and d["pf_target"] == pf]
            res = {p: rate(cell, p) for p in ("A", "C", "X", "XC", "E", "T")}
            out["C3"][f"{f}|{pf:.2f}"] = {**res, "cls": {k: cls_row(cell, k) for k in ("clsA", "clsX")}}
            nl = [d["nL"] for d in cell if d["nL"]]
            nb = [d["nB"] for d in cell if d["nB"]]
            w(f"| {f} | {pfpair(cell)} | {len(cell)} | {pw(*res['A'])} | {cis(*res['C'])} | "
              f"{pw(*res['X']) if res['X'][1] else '—'} | {cis(*res['XC']) if res['XC'][1] else '—'} | "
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
    w("| L rokov | obch./rok | N na L | PF čistý / hrubý optima v B | svety | A (± MCSE) | C | X | stavy A |")
    w("|---|---|---|---|---|---|---|---|---|")
    for ly in e3c.L_YEARS_C4:
        for f in e3c.FREQ_C4:
            for pf in (1.00, *PFS):
                cell = [d for d in c4 if d["l_years"] == ly and d["per_year"] == f and d["pf_target"] == pf]
                res = {p: rate(cell, p) for p in ("A", "C", "X", "XC")}
                out["C4"][f"{ly}|{f}|{pf:.2f}"] = res
                w(f"| {ly:g} | {f} | {f * ly:.0f} | {pfpair(cell)} | {len(cell)} | {pw(*res['A'])} | {cis(*res['C'])} | "
                  f"{pw(*res['X']) if res['X'][1] else '—'} | {cls_row(cell, 'clsA')} |")
    w("")
    w("**Potrebné roky vývojových dát L (B = 0,86 L) pri frekvencii** — bez izotonickej regresie (sila v L nemusí "
      "byť monotónna: počet okien WF prod rastie s L a dno platí v každom roku); bod = najmenšie L, od ktorého bodová "
      "sila drží cieľ pri všetkých väčších L, potvrdené = to isté s dolnou CP; pri poklese sily s L „nemonotónne“:")
    w("")
    out["C4_need_L"] = {}
    grid_l = e3c.L_YEARS_C4
    for p in ("A", "C", "E", "X", "XC"):
        for f in e3c.FREQ_C4:
            if p in ("X", "XC") and f > e3c.FREQ_EXC["C4"]:
                continue
            for pf in PFS:
                if not admissible(p, f):
                    for tgt in TARGETS:
                        out["C4_need_L"][f"{p}|{f}|{pf:.2f}|{tgt}"] = {"point": None, "rule": True}
                    continue
                ks, ns = zip(*[rate([d for d in c4 if d["l_years"] == ly and d["per_year"] == f and d["pf_target"] == pf], p)
                               for ly in grid_l])
                pts = [k / n if n else 0.0 for k, n in zip(ks, ns)]
                drop = any(pts[i + 1] < pts[i] - 0.10 for i in range(len(pts) - 1))
                for tgt in TARGETS:
                    a_ = hold_from(pts, tgt, grid_l)
                    b_ = confirmed(list(ks), list(ns), tgt, grid_l)
                    out["C4_need_L"][f"{p}|{f}|{pf:.2f}|{tgt}"] = {"point": a_, "confirmed": b_, "nonmono": drop,
                                                                   "raw": pts}
                w(f"- {PROCS[p]}, {f}/rok, PF {pf:.2f}: sila po L {' / '.join(pct(x, 0) for x in pts)} %"
                  f"{' — **nemonotónne**' if drop else ''}; 50 % → {need_s(out['C4_need_L'][f'{p}|{f}|{pf:.2f}|0.5'], 'r.')}, "
                  f"80 % → {need_s(out['C4_need_L'][f'{p}|{f}|{pf:.2f}|0.8'], 'r.')}")
    w("")
    w("**Zamietajúci krok po bunkách (produkcia, K8 · diag, výnimka; podiel svetov; E nemá WF, jeho krok = A bez k6):**")
    w("")
    w("| obch./rok | proces | PF | L | k4 | k5 | k6 (WF) | k9 | k8 (trezor) | schválené |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    out["C4_steps"] = {}
    for f in e3c.FREQ_C4:
        for p, key in (("A", "stepA"), ("C", "stepC"), ("X", "stepX")):
            if p == "X" and f > e3c.FREQ_EXC["C4"]:
                continue
            for pf in PFS:
                for ly in grid_l:
                    cell = [d for d in c4 if d["l_years"] == ly and d["per_year"] == f and d["pf_target"] == pf
                            and key in d]
                    n = len(cell)
                    cnt = defaultdict(int)
                    for d in cell:
                        cnt[d[key] or "ok"] += 1
                    out["C4_steps"][f"{f}|{p}|{pf:.2f}|{ly}"] = dict(cnt)
                    w(f"| {f} | {PROCS[p]} | {pf:.2f} | {ly:g} | " + " | ".join(pct(cnt[k] / n if n else None, 0)
                                                                         for k in ("k4", "k5", "k6", "k9", "k8", "ok")) + " |")
    w("")
    w("*Produkcia a K8 · diag pri < 50 obchodoch za rok: „neprípustné pravidlom (dno 50/rok)“ — kandidát nemôže prejsť "
      "krokom 4 z definície, nie pre nedostatok sily.*")
    w("")
    w("**Potrebné roky trezoru** — primárne **podmienená sila trezoru** (menovateľ = svety, ktorých kandidát prešiel "
      "krokmi 4–9 procesu; ten istý kandidát, horizonty za L), vedľa nepodmienená sila celého procesu:")
    w("")
    hz_grid = tuple(str(h) for h in e3c.VAULT_YEARS)
    out["C4_need_B"] = {}
    out["C4_hz_adj"] = {}
    w("| L | obch./rok | PF | proces | prešlo 4–9 | podmienená sila 1 / 2 / 3 / 5 / 7 / 10 r. | 50 % (potvrdené) | 80 % (potvrdené) | nepodmienená 1 / … / 10 r. | susedné horizonty p (McNemar) |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for ly in e3c.L_YEARS_C4:
        for f in e3c.FREQ_C4:
            for pf in PFS:
                cell = [d for d in c4 if d["l_years"] == ly and d["per_year"] == f and d["pf_target"] == pf]
                for p, pre, hzk in (("A", "pre_A", "hz"), ("C", "pre_C", "hz"), ("E", "pre_E", "hz"),
                                    ("X", "pre_X", "hzX"), ("XC", "pre_XC", "hzX")):
                    if p in ("X", "XC") and f > e3c.FREQ_EXC["C4"]:
                        continue
                    if not admissible(p, f):
                        out["C4_need_B"][f"{ly}|{f}|{pf:.2f}|{p}"] = {"rule": True, "need": {t: None for t in TARGETS}}
                        continue
                    cond = [d for d in cell if d.get(pre)]
                    flags = [[bool(((d.get(hzk) or {}).get(h) or {}).get("passed")) for d in cond] for h in hz_grid]
                    ks = [sum(x) for x in flags]
                    nc = len(cond)
                    pts = [k / nc if nc else 0.0 for k in ks]
                    a_ = {t: hold_from(pts, t, tuple(e3c.VAULT_YEARS)) if nc else None for t in TARGETS}
                    conf = {t: confirmed(ks, [nc] * len(ks), t, tuple(e3c.VAULT_YEARS)) if nc else None for t in TARGETS}
                    unc = [k / len(cell) if cell else None for k in ks]
                    adj = [mcnemar(np.array(flags[i + 1]), np.array(flags[i]), 0.05)["p"] for i in range(len(hz_grid) - 1)] \
                        if nc else []
                    out["C4_need_B"][f"{ly}|{f}|{pf:.2f}|{p}"] = {"k": ks, "n_cond": nc, "n": len(cell), "need": a_,
                                                                  "confirmed": conf, "uncond": unc}
                    out["C4_hz_adj"][f"{ly}|{f}|{pf:.2f}|{p}"] = adj
                    w(f"| {ly:g} | {f} | {pf:.2f} | {PROCS[p]} | {nc}/{len(cell)} | "
                      + " / ".join(pct(x, 0) for x in pts) + f" | {a_[0.5] or '—'} ({conf[0.5] or '—'}) | "
                      f"{a_[0.8] or '—'} ({conf[0.8] or '—'}) | "
                      + " / ".join(pct(x, 0) for x in unc) + " | " + " / ".join(f"{x:.2g}" for x in adj) + " |")
    w("")
    w(f"**Obchody proti kalendáru (logistická regresia, 52 § 5.3).** Primárne K8 · diag (K = 8 okien stále), bez WF "
      f"a výnimka (rodina {N_LOGIT}, interval {100 - 5 / N_LOGIT:.2f} %); produkcia len popisne (počet okien WF rastie "
      "s L). Len bunky, kde je kandidát pravidlom prípustný a dno nevynucuje zamietnutie (bez 50/rok pri A, C, E a "
      "20/rok pri X), a horizonty trezoru nad minimom vzorky:")
    w("")
    out["C4_logit"] = {}
    zl = float(stats.norm.ppf(1 - 0.05 / N_LOGIT / 2))
    for p in ("C", "E", "X", "A"):
        for pf in PFS:
            sub = [d for d in c4 if d["pf_target"] == pf and free_floor(p, d["per_year"]) and p in d]
            fit = None
            if p == "X":       # jediná frekvencia bez väzby na dno (50/rok): log N a log rokov kolineárne
                w(f"- L, {PROCS[p]}, PF {pf:.2f}: neodhadnuteľné (jedna frekvencia, kolineárne) — len mapa rokov L")
            elif sub:
                X = np.array([[math.log(d["per_year"] * d["l_years"]), math.log(d["l_years"])] for d in sub])
                y = np.array([float(d[p]) for d in sub])
                fit = logit_fit(X, y)
            out["C4_logit"][f"L|{p}|{pf:.2f}"] = fit
            z_ = zl if p != "A" else 1.959964
            lab = "" if p != "A" else " (popisne, 95 %)"
            if fit and fit.get("none"):
                w(f"- L, {PROCS[p]}, PF {pf:.2f}: neodhadnuteľné ({fit['none']})")
            elif fit:
                b_, se = fit["coef"][2], fit["se"][2]
                w(f"- L, {PROCS[p]}, PF {pf:.2f}{lab}: log N {fit['coef'][1]:+.2f}, log rokov L {b_:+.2f} "
                  f"({b_ - z_ * se:+.2f} až {b_ + z_ * se:+.2f}){sep_flag(fit)}")
            pre, hzk = ("pre_X", "hzX") if p == "X" else ("pre_" + p, "hz")
            Xv, yv, gv = [], [], []
            for d in sub:
                if not d.get(pre):
                    continue
                for h in hz_grid:
                    v = (d.get(hzk) or {}).get(h) or {}
                    if v.get("trades") and v.get("status") != "⏳":       # nad minimom vzorky trezoru (150 / 250)
                        Xv.append([math.log(v["trades"]), math.log(float(h))])
                        yv.append(float(bool(v.get("passed"))))
                        gv.append(d["seed"])
            fitv = logit_fit(np.array(Xv), np.array(yv), np.array(gv)) if Xv else {"none": "žiadny kandidát po krokoch 4–9"}
            out["C4_logit"][f"B|{p}|{pf:.2f}"] = fitv
            if fitv and fitv.get("none"):
                w(f"- trezor, {PROCS[p]}, PF {pf:.2f}: neodhadnuteľné ({fitv['none']})")
            elif fitv:
                b_, se = fitv["coef"][2], fitv["se"][2]
                w(f"- trezor, {PROCS[p]}, PF {pf:.2f}{lab}: log N v trezore {fitv['coef'][1]:+.2f}, log rokov trezoru "
                  f"{b_:+.2f} ({b_ - z_ * se:+.2f} až {b_ + z_ * se:+.2f}), chyby robustné po svetoch{sep_flag(fitv)}")
    w("")
    w("**Rovnaké N na L, iná dĺžka (priame dvojice):**")
    w("")
    pairs = [((225, 2.5), (100, 5.0)), ((225, 5.0), (100, 10.0)), ((225, 3.4), (100, 7.0))]
    for (fa, la), (fb, lb) in pairs:          # bez 50/rok (dno viaže); K8 · diag a bez WF (počet okien WF prod rastie s L)
        for pf in PFS:
            parts_ = []
            for p in ("C", "E"):
                xa = np.array([d[p] for d in c4 if d["per_year"] == fa and d["l_years"] == la and d["pf_target"] == pf])
                xb = np.array([d[p] for d in c4 if d["per_year"] == fb and d["l_years"] == lb and d["pf_target"] == pf])
                parts_.append(f"{PROCS[p]} {dfmt(indep(xa, xb, 0.05))}")
            w(f"- N ≈ {fa * la:.0f} / {fb * lb:.0f}: {fa}/rok × {la:g} r. − {fb}/rok × {lb:g} r., PF {pf:.2f}: "
              + "; ".join(parts_))
    w("")

    # ---------------- C5
    w("## 5. C5 — náklady podľa TF (párovo na svetoch C1 `nez`)")
    w("")
    c5 = by["C5"]
    out["C5"] = {}
    w("| profil | náklad TF (R) | PF (čistý pri 0,0329) | variant | A: s nákladom TF / základ / rozdiel | C: s nákladom TF / základ / rozdiel | PF kandidáta v B po / pred nákladmi (medián) | PF optima v B po / pred nákladmi |")
    w("|---|---|---|---|---|---|---|---|")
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
                vl = [vv[x] for x in sd]
                cost = vv[sd[0]]["cost"] if sd else None
                lab = "rovnaká hrubá výhoda" if var == "hruba" else "rovnaký čistý PF po nákladoch TF"
                w(f"| {prof} | {cost:.4f} | {pf:.2f} | {lab} | {cells[0]} | {cells[1]} | "
                  f"{medf(vl, 'candB')} / {medf(vl, 'candB_gross')} | {pfpair(vl)} |" if cost is not None
                  else f"| {prof} | — | {pf:.2f} | {lab} | — | — | — | — |")
    w("")

    # ---------------- ochrana
    w("## 6. Ochrana — falošné schválenia na PF 1,00 (52 § 5.2)")
    w("")
    out["FA"] = {"cells": {}, "groups": {}}
    cells_fa: dict[str, dict[str, Any]] = {}

    def add(name: str, ds_: list[dict[str, Any]], procs: tuple[str, ...], f: float | None = None) -> None:
        for p in procs:
            c = fa_cell(ds_, p)
            if c["n"]:
                if f is not None and not admissible(p, f) and c["k"] == 0:    # štrukturálna nula, nie test
                    c["verdict"] = "netestované (neprípustné pravidlom)"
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
        add(f"C3 {f}/rok", [d for d in c3 if d["per_year"] == f and d["pf_target"] == 1.00], ("A", "C", "X", "XC"), f)
    for ly in e3c.L_YEARS_C4:
        for f in e3c.FREQ_C4:
            add(f"C4 L{ly:g} {f}/rok", [d for d in c4 if d["l_years"] == ly and d["per_year"] == f and d["pf_target"] == 1.00],
                ("A", "C", "X", "XC"), f)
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
        if d["pf_target"] > 1.00 and d["dead"] is not None:
            for p in ("A", "C"):
                if d[p]:
                    dead[p][1] += 1
                    dead[p][0] += bool(d["dead"])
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
    # ---------------- C-H7
    w("## 8. C-H7 — min(EWC, mesačné) s t-referenciou proti produkčnému t (párovo, výskumné, bez Bonferroniho)")
    w("")
    out["CH7"] = {}
    for part, sel in (("C1 (nez)", lambda d: d["part"] == "C1" and d["dep"] == "nez"), ("C3", lambda d: d["part"] == "C3"),
                      ("C4", lambda d: d["part"] == "C4")):
        for pf in (1.00, *PFS):
            v = [d for d in ds if sel(d) and d["pf_target"] == pf]
            if not v:
                continue
            m = mcnemar(np.array([d["T"] for d in v]), np.array([d["A"] for d in v]), 0.05)
            out["CH7"][f"{part}|{pf:.2f}"] = m
            w(f"- {part}, PF {pf:.2f}: T {pct(m['a'] / m['n'])} %, A {pct(m['b'] / m['n'])} %, rozdiel {dfmt(m)} b. b. "
              f"(nesúhlasné {m['n10']} / {m['n01']}, p {m['p']:.3g})")
    w("")

    # ---------------- TF tabuľka
    w("## 9. TF 2m–4h: priame a odvodené (52 § 5.5)")
    w("")
    prof_tf = e3c.profiles()["tf"]
    direct_tf = {v: k for k, v in e3c.DIRECT.items()}
    grid3 = list(e3c.FREQ_C3)

    def c3pow(f: float, pf: float, p: str = "A") -> float | None:
        """Sila frekvenčného radu C3 (profil 1h) interpolovaná v log frekvencii; mimo radu None (bez extrapolácie)."""
        if f < grid3[0] or f > grid3[-1]:
            return None
        i = max(j for j, g in enumerate(grid3) if g <= f)
        j2 = min(i + 1, len(grid3) - 1)
        ra = rate([d for d in c3 if d["per_year"] == grid3[i] and d["pf_target"] == pf], p)
        rb = rate([d for d in c3 if d["per_year"] == grid3[j2] and d["pf_target"] == pf], p)
        if not ra[1] or not rb[1]:
            return None
        t = 0.0 if j2 == i else (math.log(f) - math.log(grid3[i])) / (math.log(grid3[j2]) - math.log(grid3[i]))
        return (1 - t) * ra[0] / ra[1] + t * rb[0] / rb[1]

    def direct_pow(prof: str, pf: float) -> float | None:
        k, n = rate([d for d in c1 if d["profile"] == prof and d["dep"] == "nez" and d["pf_target"] == pf], "A")
        return k / n if n else None

    corr: dict[tuple[str, float], float | None] = {}
    noise: dict[tuple[str, float], float | None] = {}
    cost_d: dict[tuple[str, float], float | None] = {}
    for prof, tf in e3c.DIRECT.items():
        f0 = e3c.profile_of(prof)["per_year"]
        for pf in (1.50, 1.75):
            dp, cp3 = direct_pow(prof, pf), c3pow(f0, pf)
            noise[(prof, pf)] = (dp - cp3) if dp is not None and cp3 is not None else None
            # profil 1h je ten istý generátor ako rad C3: korekcia = 0, odhad je len kontrola Monte Carlo šumu
            corr[(prof, pf)] = 0.0 if prof == e3c.C3_PROFILE else noise[(prof, pf)]
            m = out["C5"].get(f"{prof}|{pf:.2f}|hruba|A")
            cost_d[(prof, pf)] = m["d"] if m and m.get("n") else None
    out["TF"] = {"profile_correction": {f"{k[0]}|{k[1]:.2f}": v for k, v in corr.items()},
                 "cost_effect": {f"{k[0]}|{k[1]:.2f}": v for k, v in cost_d.items()}, "rows": {}}
    w("**Korekcia profilu** = sila priameho profilu (C1) − sila radu C3 (profil 1h) pri tej istej frekvencii; "
      "**efekt nákladu** = C5 (a) pri priamom profile:")
    w("")
    for (prof, pf), v in corr.items():
        ns_ = f" (rozdiel C1 − C3 {pct(noise[(prof, pf)])} b. b. = kontrola šumu)" if prof == e3c.C3_PROFILE else ""
        w(f"- {prof} ({e3c.DIRECT[prof]}, {e3c.profile_of(prof)['per_year']:.0f}/rok), PF {pf:.2f}: korekcia profilu "
          f"{pct(v) if v is not None else 'nedá sa oddeliť (frekvencia mimo radu C3)'} b. b.{ns_}, efekt nákladu TF "
          f"{pct(cost_d[(prof, pf)]) if cost_d[(prof, pf)] is not None else '—'} b. b.")
    w("")
    w("| TF | parametre z L | frekvencia p10 / p50 / p90 | držanie med. / p90 | overnight | deň ≥ 2 | náklad R | "
      "A PF 1,50: p10 / p50 / p90 frekvencie (bez nákladu TF) | A PF 1,50 pri p50 s nákladom TF | A PF 1,75 p50 (s nákladom TF) | zdroj |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for tf in TF_MIN:
        prm = prof_tf[tf]
        fr = prm["per_year_p10_50_90"]
        near = nearest_direct(tf)
        nprof = direct_tf[near]
        cr = prm.get("cost_r_p25_50_75")
        c_tf = cr[1] if cr else None
        cells_ = []
        src = []
        row: dict[str, Any] = {}
        for pf in (1.50, 1.75):
            if tf in direct_tf:
                base = direct_pow(direct_tf[tf], pf)
                src_ = "priamo simulované (C1)"
            else:
                b3 = c3pow(fr[1], pf)
                cc = corr.get((nprof, pf))
                if b3 is not None:
                    base = min(1.0, max(0.0, b3 + (cc or 0.0)))
                    src_ = f"odvodené: rad C3 + korekcia profilu {near}" + ("" if cc is not None else " (korekcia nedostupná)")
                else:
                    base = direct_pow(nprof, pf)
                    src_ = f"odvodené: frekvencia mimo radu C3, priamy profil {near}"
            cd = cost_d.get((nprof, pf))
            cdir = e3c.tf_cost(near)
            if tf in direct_tf:
                withc = (base + cd) if base is not None and cd is not None else None
            elif base is not None and cd is not None and c_tf is not None and abs(cdir - e3c.BASE_COST) > 0.005:
                withc = min(1.0, max(0.0, base + cd * (c_tf - e3c.BASE_COST) / (cdir - e3c.BASE_COST)))
            else:
                withc = None          # efekt nákladu sa nedá odvodiť (priamy profil s nákladom ≈ 0,0329 R)
                src_ += "; efekt nákladu nedá sa odvodiť"
            row[f"{pf:.2f}"] = {"base": base, "with_cost": withc}
            cells_.append((base, withc))
            src.append(src_)
        spread = [c3pow(x, 1.50) for x in (fr[0], fr[1], fr[2])]
        row["spread_150"] = spread
        out["TF"]["rows"][tf] = {**row, "source": src[0], "params": prm["source"]}
        w(f"| {tf} | {prm['source']} | {' / '.join(f'{x:.0f}' for x in fr)} | {prm['hold_med']:.0f} / {prm['hold_p90']:.0f} | "
          f"{pct(prm['overnight'], 0)} % | {pct(prm['multi_day'], 0)} % | {f'{c_tf:.3f}' if c_tf else '—'} | "
          + " / ".join("mimo radu" if x is None else f"{pct(x, 0)} %" for x in spread)
          + f" | {'nedá sa odvodiť' if cells_[0][1] is None else pct(cells_[0][1], 0) + ' %'} | "
          f"{'nedá sa odvodiť' if cells_[1][1] is None else pct(cells_[1][1], 0) + ' %'} | {src[0]} |")
    w("")
    w("*Náklad TF je odhad z L bez stopu (zmes trhov; v TF nie je monotónny) — C5 sa vykladá ako citlivosť na úroveň "
      "nákladu. Rad p10 / p90 je bez korekcie profilu (profil 1h). Pre odvodené TF sa efekt nákladu škáluje lineárne "
      "v náklade z najbližšieho priameho profilu; pri priamom profile s nákladom blízko 0,0329 R (swing) sa neškáluje.*")
    w("")

    # ---------------- praktická tabuľka
    w("## 10. Praktická tabuľka (52 § 5.6)")
    w("")
    w("| PF | sila | proces | potrebná frekvencia pri L 3,4 r. (C3) | potrebné roky L pri 20 / 50 / 100 / 225 obch./rok (C4) | potrebné roky trezoru pri L 3,4 r. a 20 / 50 / 100 / 225 (C4) | to isté pri L 5 r. |")
    w("|---|---|---|---|---|---|---|")
    out["practical"] = {}
    for pf in PFS:
        for tgt in TARGETS:
            for p in ("A", "C", "X"):
                a_ = out["C3_need"].get(f"{p}|{pf:.2f}|{tgt}", {}).get("point")
                ly = [out["C4_need_L"].get(f"{p}|{f}|{pf:.2f}|{tgt}") for f in e3c.FREQ_C4]
                byl = {L_: [out["C4_need_B"].get(f"{L_}|{f}|{pf:.2f}|{p}") for f in e3c.FREQ_C4] for L_ in (3.4, 5.0)}

                def fmt(x: dict[str, Any] | None, key: str | None = None) -> str:
                    if x is None:
                        return "·"
                    if x.get("rule"):
                        return "pravidlo"
                    v = x["need"].get(tgt) if key == "need" else x.get("point")
                    return f"{v:g}" if v else "—"

                out["practical"][f"{pf:.2f}|{tgt}|{p}"] = {"freq": a_, "L": ly, "B": byl}
                w(f"| {pf:.2f} | {int(tgt * 100)} % | {PROCS[p]} | "
                  f"{f'{a_}/rok (N ≈ {a_ * e3c.mnq_l_years():.0f})' if a_ else 'nedosiahnuté v rade'} | "
                  f"{' / '.join(fmt(x) for x in ly)} | {' / '.join(fmt(x, 'need') for x in byl[3.4])} | "
                  f"{' / '.join(fmt(x, 'need') for x in byl[5.0])} |")
    w("")
    w("*„—“ = nedosiahnuté v rozsahu (L do 10 r., trezor do 10 r.; neextrapoluje sa); „pravidlo“ = proces pri tejto "
      "frekvencii kandidáta nepustí z definície (produkcia a K8 · diag pod 50/rok); „·“ = nemerané (výnimka nad 50/rok v C4).*")
    w("")
    w("**Podľa TF** (L 3,4 r., trezor 2,9 r.): potrebná frekvencia a N z radu C3 posunutého o korekciu profilu a efekt "
      "nákladu TF (§ 9; pri PF 2,00 korekcia profilu nemeraná = 0); priamo simulované TF majú korekciu z vlastného "
      "profilu. Či typická frekvencia TF (p50) stačí:")
    w("")
    w("| TF | zdroj | p50 / rok | proces | PF | 50 %: frekvencia (N) | 80 %: frekvencia (N) | p50 stačí na 50 / 80 % |")
    w("|---|---|---|---|---|---|---|---|")
    out["practical_tf"] = {}
    for tf in TF_MIN:
        prm = prof_tf[tf]
        f50 = prm["per_year_p10_50_90"][1]
        near = nearest_direct(tf)
        nprof = direct_tf[near]
        cr = prm.get("cost_r_p25_50_75")
        c_tf = cr[1] if cr else None
        srcl = "priamo simulované (profil)" if tf in direct_tf else f"odvodené (profil {near})"
        for p in ("A", "C"):
            for pf in PFS:
                cc = corr.get((nprof, pf)) or 0.0
                cd = cost_d.get((nprof, pf))
                cdir = e3c.tf_cost(near)
                flag = ""
                if pf not in (1.50, 1.75):
                    ce, flag = 0.0, "korekcia profilu a nákladu nemeraná (PF 2,00)"
                elif tf in direct_tf and cd is not None:
                    ce = cd                                   # priamy profil: nameraný efekt C5 (a)
                elif cd is not None and c_tf is not None and abs(cdir - e3c.BASE_COST) > 0.005:
                    ce = cd * (c_tf - e3c.BASE_COST) / (cdir - e3c.BASE_COST)
                else:
                    ce, flag = 0.0, "efekt nákladu nedá sa odvodiť"
                ys, ns_ = [], []
                for f in grid3:
                    k, n = rate([d for d in c3 if d["per_year"] == f and d["pf_target"] == pf], p)
                    ys.append(min(1.0, max(0.0, (k / n if n else 0.0) + cc + ce)))
                    ns_.append(n)
                need = {t: hold_from(ys, t, tuple(grid3)) for t in TARGETS}
                ok = {t: (need[t] is not None and f50 >= need[t]) for t in TARGETS}
                out["practical_tf"][f"{tf}|{p}|{pf:.2f}"] = {"need": need, "p50_ok": ok, "corr": cc, "cost": ce,
                                                             "flag": flag}
                w(f"| {tf} | {srcl} | {f50:.0f} | {PROCS[p]} | {pf:.2f} | "
                  + " | ".join(f"{need[t]}/rok (N ≈ {need[t] * e3c.mnq_l_years():.0f})" if need[t] else "nedosiahnuté v rade"
                               for t in TARGETS)
                  + f" | {'áno' if ok[0.5] else 'nie'} / {'áno' if ok[0.8] else 'nie'}{' (' + flag + ')' if flag else ''} |")
    w("")

    w("## 11. Diagnostické upozornenie F1_30 (bez vplyvu na rozhodnutie)")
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
