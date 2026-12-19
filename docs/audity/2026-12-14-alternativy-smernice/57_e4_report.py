"""Analýza E4 (metodika 56_METODIKA_E4.md v2, § 4) z `calibration_work/<stage>/runs.jsonl`.

    TRADEBOT_CALIBRATION_WORK=… .venv/bin/python 57_e4_report.py [e4 | e4c | e4_smoke]

- `e4` (výberová sada) → 57_E4_report.md, 57_E4_cells.json a 57_E4_VYBER.json (víťaz výberu kandidáta a korekcie).
- `e4c` (potvrdenie) → 57_E4C_report.md, 57_E4C_cells.json; číta commitnutý 57_E4_VYBER.json.
- `e4_smoke` → 57_E4_report_e4_smoke.md (len test reportu; výber sa zapíše do `57_E4_VYBER_e4_smoke.json` vždy,
  aj pri neplatnosti s `valid: false`, a nič neznamená).

Registrovaná pred behom (FROZEN v `tester.calibration.cli`). Platnosť a izolácia sa overia pred výpočtom; pri
neplatnosti stage `e4` sa report zapíše s označením „NEPLATNÉ“ a `57_E4_VYBER.json` sa nezapíše.
"""

from __future__ import annotations

import importlib.util
import json
import math
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

import numpy as np
from scipy import optimize, stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tester.calibration import e4  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
sys.modules["e2rep"] = rep
_spec.loader.exec_module(rep)

STAGE = sys.argv[1] if len(sys.argv) > 1 else "e4"
WORK = Path(CALIBRATION_WORK) / STAGE
SUF = {"e4": "", "e4c": "C"}.get(STAGE, f"_{STAGE}")
OUT = HERE / (f"57_E4{SUF}_report.md" if STAGE in ("e4", "e4c") else f"57_E4_report{SUF}.md")
CELLS = HERE / (f"57_E4{SUF}_cells.json" if STAGE in ("e4", "e4c") else f"57_E4_cells{SUF}.json")
VYBER = HERE / ("57_E4_VYBER.json" if STAGE == "e4" else f"57_E4_VYBER{SUF}.json")
RR, COST = 1.5, e4.BASE_COST
Z90 = float(stats.norm.ppf(0.95))
BOOT = 2000
BOOT_BONF = 20_000            # Q3/Q4: percentil 0,05/48 potrebuje viac opakovaní (N9)
RNG_SEED = 20261219
SELS = ("best", "smooth", "top10")
CORR = ("K0", "K0B", "K1", "K2", "K3", "K4", "K3+K4", "K2+K4")
BIAS_MAX, COVER = 0.02, (0.85, 0.95)
MIN_APPROVED = 60
Z95 = float(stats.norm.ppf(0.975))
ORACLE_REPS, ORACLE_MIN = 1000, 0.80     # 56 § 4.4: orákulum musí pravidlom prejsť s pravdepodobnosťou ≥ 80 %


# ------------------------------------------------------------------------------------------------ prevod PF ↔ μ
def p_of_pf(pf: float) -> float:
    return pf * (1 + COST) / ((RR - COST) + pf * (1 + COST))


def mu_of_pf(pf: float) -> float:
    return (RR + 1) * p_of_pf(pf) - 1 - COST


def sd_of_pf(pf: float) -> float:
    p = p_of_pf(pf)
    return (RR + 1) * math.sqrt(max(p * (1 - p), 1e-12))


def pf_of_mu(mu: float) -> float:
    p = min(max((mu + 1 + COST) / (RR + 1), 1e-9), 1 - 1e-9)
    return p * (RR - COST) / ((1 - p) * (1 + COST))


def pf_of_mu_v(mu: np.ndarray) -> np.ndarray:
    p = np.clip((mu + 1 + COST) / (RR + 1), 1e-9, 1 - 1e-9)
    return p * (RR - COST) / ((1 - p) * (1 + COST))


def e_max(k: int) -> float:
    """E[max k N(0,1)] (Blomova aproximácia)."""
    return float(stats.norm.ppf((k - 0.375) / (k + 0.25))) if k > 1 else 0.0


# ------------------------------------------------------------------------------------------------ korekcie (56 § 3.2)
def _est(mu: float, se: float, lo: float | None = None, hi: float | None = None) -> dict[str, float]:
    lo = mu - Z90 * se if lo is None else lo
    hi = mu + Z90 * se if hi is None else hi
    return {"mu": mu, "se": se, "pf": pf_of_mu(mu), "lo": pf_of_mu(lo), "hi": pf_of_mu(hi)}


def _from(pf: float | None, n: int | None) -> tuple[float, float] | None:
    if pf is None or not n or not math.isfinite(pf) or pf <= 0:
        return None
    return mu_of_pf(pf), sd_of_pf(pf) / math.sqrt(n)


def k4(pf_b: float | None, n_b: int | None, t_req: float | None,
       t_vault: float | None = None) -> dict[str, float] | None:
    """56 § 3.2: t_obs = rozhodujúce t trezoru (`steps.k8.t` = min(t obchodov, t mesačné)), se_v = μ̂_B / t_obs, takže
    bez výberu (t ≫ t_req) vráti μ̂_B; pri t ≤ 0, μ̂_B ≤ 0 alebo bez zapísaného t binárne se_B = sd/√n_B."""
    x = _from(pf_b, n_b)
    if x is None or t_req is None:
        return None
    mu, se = x
    t_obs = mu / se
    if t_vault is not None and math.isfinite(t_vault) and t_vault > 0 and mu > 0:
        t_obs, se = float(t_vault), mu / float(t_vault)   # se zladené s rozhodujúcim t (kontrola C, C1)
    a = min(t_req, t_obs - 1e-3)

    def F(th: float) -> float:    # 1 − P(T > t_obs) / P(T > a) v logaritmoch (presné aj ďaleko v chvoste)
        return float(-math.expm1(stats.norm.logsf(t_obs - th) - stats.norm.logsf(a - th)))

    def solve(q: float) -> float:   # F klesá v θ; dolnú hranicu rozširuj, kým F(lo) > q (t tesne nad t_req, C4)
        lo, hi, step = a - 15.0, t_obs + 15.0, 15.0
        while F(lo) <= q and step < 1e7:
            step *= 2
            lo = a - step
        return float(optimize.brentq(lambda th: F(th) - q, lo, hi))

    try:
        th, th_lo, th_hi = solve(0.5), solve(0.95), solve(0.05)
    except ValueError:
        return None
    return _est(th * se, (th_hi - th_lo) * se / (2 * Z90), th_lo * se, th_hi * se)


def corrections(r: dict[str, Any]) -> dict[str, dict[str, float] | None]:
    st = r.get("steps") or {}
    k6, k8 = (st.get("k6") or {}).get("prod") or {}, st.get("k8") or {}
    real = r.get("realized") or {}
    sea = r.get("search") or {}
    out: dict[str, dict[str, float] | None] = {}
    L = _from((real.get("L") or {}).get("pf"), (real.get("L") or {}).get("n"))
    out["K0"] = _est(*L) if L else None
    B = _from((real.get("B") or {}).get("pf"), (real.get("B") or {}).get("n"))
    out["K0B"] = _est(*B) if B else None
    out["K1"] = _est(L[0] - L[1] * e_max(int(sea.get("distinct") or 1)), L[1]) if L else None
    nb = [_from(pf, n) for pf, n in (sea.get("neighbours") or [])]
    nb = [x for x in nb if x]
    if L and len(nb) >= 2:
        mus = np.array([L[0]] + [x[0] for x in nb])
        noise = float(np.mean([L[1] ** 2] + [x[1] ** 2 for x in nb]))
        tau2 = max(0.0, float(np.var(mus, ddof=1)) - noise)
        w = tau2 / (tau2 + L[1] ** 2) if tau2 + L[1] ** 2 > 0 else 0.0
        m_bar = float(np.mean([x[0] for x in nb]))
        out["K2"] = _est(w * L[0] + (1 - w) * m_bar, math.sqrt(max(w, 1e-12)) * L[1])
    else:
        out["K2"] = None
    W = _from(k6.get("pf_oos"), k6.get("oos_trades"))
    out["K3"] = _est(*W) if W else None
    out["K4"] = k4((real.get("B") or {}).get("pf"), (real.get("B") or {}).get("n"), k8.get("t_req"), k8.get("t"))
    for a, b in (("K3", "K4"), ("K2", "K4")):
        x, y = out[a], out[b]
        if x and y and x["se"] > 0 and y["se"] > 0:
            wa, wb = 1 / x["se"] ** 2, 1 / y["se"] ** 2
            out[f"{a}+{b}"] = _est((wa * x["mu"] + wb * y["mu"]) / (wa + wb), 1 / math.sqrt(wa + wb))
        else:
            out[f"{a}+{b}"] = None
    return out


# ------------------------------------------------------------------------------------------------ rozhodnutia
def flags(r: dict[str, Any]) -> dict[str, Any]:
    st = r.get("steps") or {}
    k6 = (st.get("k6") or {}).get("prod") or {}
    k4p = bool((st.get("k4") or {}).get("passed"))
    k5p = bool(((st.get("k5") or {}).get("prod") or {}).get("passed"))
    k9p = bool((st.get("k9") or {}).get("passed"))
    k8p = bool((st.get("k8") or {}).get("passed"))
    tr = r.get("truth_e2") or {}
    return {"has": bool((st.get("k4") or {}).get("params")),
            "A": k4p and k5p and bool(k6.get("hard")) and k9p and k8p,
            "A1": k4p and k5p and bool(k6.get("diag")) and k9p and k8p,
            "true_B": (tr.get("B") or {}).get("pf"), "true_L": (tr.get("L") or {}).get("pf"),
            "true_WF": (tr.get("WF") or {}).get("pf"), "opt_B": (tr.get("opt_B") or {}).get("pf"),
            "gross_B": tr.get("gross_B"), "opt_gross_B": tr.get("opt_gross_B")}


def load() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rep.WORK = WORK
    rows, meta = rep.load()
    ends = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(WORK.glob("meta-*-end.json"))]
    meta["inputs_all"] = [{Path(k).name: v for k, v in (m.get("inputs") or {}).items()} for m in ends]
    meta["errors"] = sum("error" in r for r in rows)
    meta["ends"] = ends
    return rows, meta


def want_plan() -> list[dict[str, Any]]:
    if STAGE == "e4":
        return e4.plan()
    if STAGE == "e4c":
        return e4.conf_plan(json.loads((HERE / "57_E4_VYBER.json").read_text(encoding="utf-8")))
    return e4.smoke_plan()


def run_gate(meta: dict[str, Any], rows: list[dict[str, Any]]) -> list[str]:
    want = {j["key"] for j in want_plan()}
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
    if meta["errors"] > 0.001 * len(want):
        probs.append(f"{meta['errors']} chýb")
    if len({json.dumps(i, sort_keys=True) for i in meta["inputs_all"]}) != 1:
        probs.append("vstupy sa medzi segmentmi líšia")
    files = [str(HERE / "57_e4_report.py"), str(HERE / "56_METODIKA_E4.md")]
    if STAGE == "e4c":
        files.append(str(HERE / "57_E4_VYBER.json"))
    for c in sorted({m.get("commit") for m in meta.get("ends", []) if m.get("commit")}):
        if subprocess.run(["git", "diff", "--quiet", c, "--", *files], capture_output=True).returncode != 0:
            probs.append(f"report, metodika alebo výber sa od commitu behu {c[:9]} zmenili")
    return probs


# ------------------------------------------------------------------------------------------------ štatistika
def f(x: float | None, d: int = 3) -> str:
    return "—" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.{d}f}".replace(".", ",")


def mean_ci(v: list[float], rng: np.random.Generator) -> tuple[float, float, float]:
    a = np.asarray([x for x in v if x is not None and math.isfinite(x)], float)
    if len(a) < 2:
        return (float(a.mean()) if len(a) else math.nan), math.nan, math.nan
    b = rng.choice(a, size=(BOOT, len(a)), replace=True).mean(axis=1)
    return float(a.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def strat_ci(groups: list[list[float]], rng: np.random.Generator) -> tuple[float, float, float]:
    """Priemer cez všetky svety (každý svet rovnakou váhou) s bootstrapom svetov v rámci buniek."""
    gs = [np.asarray(g, float) for g in groups if len(g)]
    if not gs:
        return math.nan, math.nan, math.nan
    tot = sum(len(g) for g in gs)
    m = float(sum(g.sum() for g in gs) / tot)
    bs = np.zeros(BOOT)
    for g in gs:
        bs += rng.choice(g, size=(BOOT, len(g)), replace=True).sum(axis=1)
    bs /= tot
    return m, float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def mci(m: tuple[float, float, float], d: int = 3) -> str:
    return f"{f(m[0], d)} ({f(m[1], d)} až {f(m[2], d)})"


def cis(k: int, n: int) -> str:
    return rep.ci_s(k, n)


def mcnemar(a: np.ndarray, b: np.ndarray, alpha: float) -> dict[str, Any]:
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    n10, n01 = int((a & ~b).sum()), int((~a & b).sum())
    d, lo, hi = rep.paired(a, b, float(stats.norm.ppf(1 - alpha / 2))) if len(a) else (math.nan,) * 3
    p = float(stats.binomtest(n10, n10 + n01, 0.5).pvalue) if n10 + n01 else 1.0
    return {"n": len(a), "d": d, "lo": lo, "hi": hi, "p": p, "n10": n10, "n01": n01, "sig": p < alpha}


def dpp(x: dict[str, Any]) -> str:
    if x is None or not math.isfinite(x.get("d", math.nan)):
        return "—"
    s = f"{rep.pct(x['d'])} ({rep.pct(x['lo'])} až {rep.pct(x['hi'])})"
    return f"**{s}**" if x.get("sig") else s


# ------------------------------------------------------------------------------------------------ zostavenie
def ds_of(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        if "error" in r:
            continue
        d = {k: r.get(k) for k in ("part", "shape", "pf_target", "per_year", "variant", "free", "epochs4", "select",
                                    "world_seed")}
        if r.get("job_kind") == "e4boot":
            d["boot"] = r.get("boot")
            d["truth_B_boot"] = r.get("truth_B")
            out.append(d)
            continue
        d.update(flags(r))
        st = r.get("steps") or {}
        k6 = (st.get("k6") or {}).get("prod") or {}
        real = r.get("realized") or {}
        d["real_L"] = (real.get("L") or {}).get("pf")
        d["real_WF_oos"] = k6.get("pf_oos")
        d["n_oos"] = k6.get("oos_trades")
        d["real_B"] = (real.get("B") or {}).get("pf")
        d["n_L"] = (real.get("L") or {}).get("n")
        d["n_B"] = (real.get("B") or {}).get("n")
        xb = _from(d["real_B"], d["n_B"])
        tv = (st.get("k8") or {}).get("t")
        d["t_gap"] = (xb[0] / xb[1] - tv) if xb and tv is not None and math.isfinite(tv) else None
        tq = (st.get("k8") or {}).get("t_req")
        d["t_margin"] = (tv - tq) if tv is not None and tq is not None and math.isfinite(tv) else None
        d["sel"] = ((r.get("search") or {}).get("selectors")) or {}
        d["corr"] = corrections(r) if d["has"] else {}
        out.append(d)
    return out


def cell_of(d: dict[str, Any]) -> tuple:
    return (d["shape"], d["pf_target"], d["per_year"])


def cname(c: tuple) -> str:
    return f"{c[0]} PF {c[1]:.2f} {c[2]}/r"


def by_cell(ds: list[dict[str, Any]], part: str, **kw: Any) -> dict[tuple, list[dict[str, Any]]]:
    g: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for d in ds:
        if d.get("part") == part and all(d.get(k) == v for k, v in kw.items()) and "boot" not in d:
            g[cell_of(d)].append(d)
    return dict(sorted(g.items()))


def sec_q12(w: Callable[[str], None], ds: list[dict[str, Any]], part: str, rng: np.random.Generator) -> list[dict]:
    w("## Q1, Q2, Q5, Q8 — strata výberom a optimizmus (popisné, 56 § 4.1)")
    w("")
    w("*Bunka: tvar × PF optima × frekvencia (časť `main`, rozpočet 200, 5 parametrov). Strata = populačný PF optima "
      "v B − populačný PF kandidáta v B; optimizmus = realizovaný − populačný PF kandidáta (L, WF OOS, B). Priemer "
      "(95 % bootstrap). Sila A / A' ako kontrola s E3-C. N L / B = medián obchodov.*")
    w("")
    w("*Svet je stabilný (g sa v čase nemení), preto je populačný PF kandidáta na L, vo WF aj v B ten istý a hlási sa "
      "raz (B). Optimizmus WF OOS porovnáva OOS obchody parametrov preladených v oknách s pravdou kandidáta — sú to "
      "dve rôzne konfigurácie, takže to nie je optimizmus kandidáta, len odchýlka WF od neho (56 § 4.1).*")
    w("")
    w("| bunka | svety | s kandidátom | N L / B | PF optima B (čistý / hrubý) | PF kandidáta B (čistý / hrubý) | "
      "strata výberom | optimizmus L | optimizmus WF OOS | optimizmus B | A | A' | strata u schválených A | "
      "optimizmus B u schválených A | strata u schválených A' | optimizmus B u schválených A' |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    cells = []
    for c, g in by_cell(ds, part).items():
        h = [d for d in g if d["has"] and d["true_B"] is not None and d["opt_B"] is not None]
        loss = [d["opt_B"] - d["true_B"] for d in h]
        oL = [d["real_L"] - d["true_L"] for d in h if d["real_L"] is not None and d["true_L"] is not None]
        oW = [d["real_WF_oos"] - d["true_WF"] for d in h if d["real_WF_oos"] is not None and d["true_WF"] is not None
              and math.isfinite(d["real_WF_oos"])]
        oB = [d["real_B"] - d["true_B"] for d in h if d["real_B"] is not None]
        ha = [d for d in h if d["A"]]
        ha1 = [d for d in h if d["A1"]]
        x = {"cell": cname(c), "shape": c[0], "pf": c[1], "freq": c[2], "n": len(g), "has": len(h),
             "loss": mean_ci(loss, rng), "opt_L": mean_ci(oL, rng), "opt_W": mean_ci(oW, rng),
             "opt_B": mean_ci(oB, rng), "A": sum(d["A"] for d in g), "A1": sum(d["A1"] for d in g),
             "loss_A": mean_ci([d["opt_B"] - d["true_B"] for d in ha], rng),
             "optB_A": mean_ci([d["real_B"] - d["true_B"] for d in ha if d["real_B"] is not None], rng),
             "loss_A1": mean_ci([d["opt_B"] - d["true_B"] for d in ha1], rng),
             "optB_A1": mean_ci([d["real_B"] - d["true_B"] for d in ha1 if d["real_B"] is not None], rng),
             "pfopt": float(np.median([d["opt_B"] for d in h])) if h else math.nan,
             "pfcand": float(np.median([d["true_B"] for d in h])) if h else math.nan}
        cells.append(x)
        nl = np.median([d["n_L"] for d in h if d["n_L"]]) if h else math.nan
        nb = np.median([d["n_B"] for d in h if d["n_B"]]) if h else math.nan
        gopt = np.median([d["opt_gross_B"] for d in h if d["opt_gross_B"]]) if h else math.nan
        gc = np.median([d["gross_B"] for d in h if d["gross_B"]]) if h else math.nan
        w(f"| {cname(c)} | {len(g)} | {len(h)} | {f(nl, 0)} / {f(nb, 0)} | {f(x['pfopt'])} / {f(gopt)} | "
          f"{f(x['pfcand'])} / {f(gc)} | {mci(x['loss'])} | {mci(x['opt_L'])} | {mci(x['opt_W'])} | "
          f"{mci(x['opt_B'])} | {cis(x['A'], len(g))} | {cis(x['A1'], len(g))} | {mci(x['loss_A'])} | "
          f"{mci(x['optB_A'])} | {mci(x['loss_A1'])} | {mci(x['optB_A1'])} |")
    w("")
    w("*Frekvencie nie sú párové (iný index frekvencie = iný seed sveta), porovnávajú sa len riadky tabuľky.*")
    w("")
    return cells


def sec_shapes(w: Callable[[str], None], ds: list[dict[str, Any]], rng: np.random.Generator) -> list[dict]:
    w("### Tvar optima párovo proti `siroke` (tie isté svety a udalosti; Q5)")
    w("")
    w("| PF | frekvencia | tvar | páry | Δ strata výberom | Δ optimizmus L | Δ sila A (McNemar 95 %) |")
    w("|---|---|---|---|---|---|---|")
    base = {(d["pf_target"], d["per_year"], d["world_seed"]): d for d in ds
            if d.get("part") == "main" and d["shape"] == "siroke" and "boot" not in d}
    out = []
    for shape in ("uzke", "dvojvrchol"):
        for pf in e4.PFS[1:]:
            for fr in e4.FREQS:
                pr = [(d, base.get((pf, fr, d["world_seed"]))) for d in ds if d.get("part") == "main"
                      and d["shape"] == shape and d["pf_target"] == pf and d["per_year"] == fr and "boot" not in d]
                pr = [(a, b) for a, b in pr if b is not None]
                hl = [(a["opt_B"] - a["true_B"]) - (b["opt_B"] - b["true_B"]) for a, b in pr
                      if a["has"] and b["has"] and a["true_B"] is not None and b["true_B"] is not None]
                ho = [(a["real_L"] - a["true_L"]) - (b["real_L"] - b["true_L"]) for a, b in pr
                      if a["has"] and b["has"] and a["real_L"] is not None and b["real_L"] is not None]
                mc = mcnemar(np.array([a["A"] for a, _ in pr]), np.array([b["A"] for _, b in pr]), 0.05)
                x = {"shape": shape, "pf": pf, "freq": fr, "loss": mean_ci(hl, rng), "opt": mean_ci(ho, rng),
                     "A": mc}
                out.append(x)
                w(f"| {pf:.2f} | {fr} | {shape} | {len(pr)} | {mci(x['loss'])} | {mci(x['opt'])} | {dpp(mc)} |")
    w("")
    return out


def sec_variants(w: Callable[[str], None], ds: list[dict[str, Any]], rng: np.random.Generator) -> list[dict]:
    w("## Q3, Q4 — počet pokusov a počet parametrov (párovo proti `main`, 56 § 4.2)")
    w("")
    w("*Rozdiel = variant − `main` na tom istom svete a tvare. Tučné = významné po Bonferronim 0,05/48 (pri sile "
      "McNemar; pri PF bootstrap interval na hladine 0,05/48 z 20 000 opakovaní nepokrýva 0). Sila A = `passed` "
      "krokov; `b50`/`b800` menia aj počet pokusov v DSR kroku 9, ktorý do `k9.passed` nevstupuje — DSR sa tu "
      "nečíta.*")
    w("")
    w("| variant | tvar | PF | frekvencia | páry | Δ strata výberom | Δ optimizmus L | Δ PF kandidáta B | Δ sila A |")
    w("|---|---|---|---|---|---|---|---|---|")
    base = {(d["shape"], d["pf_target"], d["per_year"], d["world_seed"]): d for d in ds
            if d.get("part") == "main" and "boot" not in d}
    alpha = 0.05 / 48
    out = []
    for v in e4.VARIANTS:
        for shape in e4.SHAPES:
            for pf in e4.VAR_PFS:
                for fr in e4.VAR_FREQS:
                    pr = [(d, base.get((shape, pf, fr, d["world_seed"]))) for d in ds if d.get("part") == "var"
                          and d["variant"] == v and d["shape"] == shape and d["pf_target"] == pf
                          and d["per_year"] == fr]
                    pr = [(a, b) for a, b in pr if b is not None]
                    both = [(a, b) for a, b in pr if a["has"] and b["has"] and a["true_B"] is not None
                            and b["true_B"] is not None]

                    def dci(vals: list[float]) -> dict[str, Any]:
                        a = np.asarray(vals, float)
                        if len(a) < 2:
                            return {"d": math.nan, "lo": math.nan, "hi": math.nan, "sig": False}
                        bs = rng.choice(a, size=(BOOT_BONF, len(a)), replace=True).mean(axis=1)
                        lo, hi = np.percentile(bs, [100 * alpha / 2, 100 * (1 - alpha / 2)])
                        return {"d": float(a.mean()), "lo": float(lo), "hi": float(hi), "sig": lo > 0 or hi < 0}

                    dl = dci([(a["opt_B"] - a["true_B"]) - (b["opt_B"] - b["true_B"]) for a, b in both])
                    do = dci([(a["real_L"] - a["true_L"]) - (b["real_L"] - b["true_L"]) for a, b in both
                              if a["real_L"] is not None and b["real_L"] is not None])
                    dc = dci([a["true_B"] - b["true_B"] for a, b in both])
                    mc = mcnemar(np.array([a["A"] for a, _ in pr]), np.array([b["A"] for _, b in pr]), alpha)
                    out.append({"variant": v, "shape": shape, "pf": pf, "freq": fr, "n": len(pr), "loss": dl,
                                "opt_L": do, "cand_B": dc, "A": mc})

                    def s3(x: dict[str, Any]) -> str:
                        t = f"{f(x['d'])} ({f(x['lo'])} až {f(x['hi'])})"
                        return f"**{t}**" if x["sig"] else t

                    w(f"| {v} | {shape} | {pf:.2f} | {fr} | {len(pr)} | {s3(dl)} | {s3(do)} | {s3(dc)} | {dpp(mc)} |")
    w("")
    return out


def sec_selectors(w: Callable[[str], None], ds: list[dict[str, Any]], part: str,
                  rng: np.random.Generator) -> dict[str, Any]:
    w("## Q6, Q7 — výber kandidáta z toho istého hľadania (56 § 4.3)")
    w("")
    w("*D = populačný PF v B výberu − `prod`, svety s produkčným kandidátom, PF optima ≥ 1,50; výber bez kandidáta "
      "(`smooth` bez okolia) = `prod`, teda D = 0 (56 § 3.1). Bunka: priemer D a jednostranné p (párový t-test, "
      "H₀: D ≥ 0) proti 0,05/36. g = skutočný tvar vybranej konfigurácie.*")
    w("")
    cells = {c: g for c, g in by_cell(ds, part).items() if c[1] >= 1.5}
    res: dict[str, Any] = {}
    w("| výber | priemer D (95 %) | medián g výberu / `prod` | náhrady `prod` | bunky so záporným D významne | "
      "prípustný |")
    w("|---|---|---|---|---|---|")
    for s in SELS:
        groups, bad, gs, gp = [], [], [], []
        per_cell = {}
        n_sub = 0
        for c, g in cells.items():
            v = []
            for d in g:
                pr = d["sel"].get("prod")
                if not pr or pr.get("true_B") is None:
                    continue
                x = d["sel"].get(s)
                if x is None:                 # výber bez kandidáta → produkčný kandidát (D = 0, 56 § 3.1)
                    n_sub += 1
                    x = pr
                if x.get("true_B") is None:
                    continue
                v.append(x["true_B"] - pr["true_B"])
                gs.append(x["g"])
                gp.append(pr["g"])
            groups.append(v)
            if len(v) >= 2 and np.std(v, ddof=1) > 0:
                t = float(np.mean(v)) / (np.std(v, ddof=1) / math.sqrt(len(v)))
                p = float(stats.t.cdf(t, len(v) - 1))
            else:
                p = 1.0
            per_cell[cname(c)] = {"n": len(v), "mean": float(np.mean(v)) if v else None, "p_neg": p}
            if p < 0.05 / max(1, len(cells)):
                bad.append(cname(c))
        m = strat_ci(groups, rng)
        ok = bool(m[0] >= 0.01 and m[1] > 0 and not bad)
        res[s] = {"mean": m, "bad": bad, "ok": ok, "cells": per_cell, "substituted": n_sub}
        w(f"| {s} | {mci(m)} | {f(float(np.median(gs)) if gs else None, 2)} / {f(float(np.median(gp)) if gp else None, 2)}"
          f" | {n_sub} | {', '.join(bad) or '—'} | {'áno' if ok else 'nie'} |")
    ok = [s for s in SELS if res[s]["ok"]]
    win = max(ok, key=lambda s: res[s]["mean"][0]) if ok else None
    w("")
    w(f"- **Víťaz Q6 (výberová sada): {win or 'žiadny — lepší výber sa nenašiel'}.**")
    w("")
    w("*Po bunkách (priemer D):*")
    w("")
    w("| bunka | " + " | ".join(SELS) + " |")
    w("|---|" + "---|" * len(SELS))
    for c in cells:
        w(f"| {cname(c)} | " + " | ".join(f(res[s]['cells'][cname(c)]['mean']) for s in SELS) + " |")
    w("")
    return {"winner": win, "detail": {s: {"mean": res[s]["mean"], "bad": res[s]["bad"], "ok": res[s]["ok"],
                                          "substituted": res[s]["substituted"]} for s in SELS}}


def cell_viol(err: np.ndarray, cov: np.ndarray) -> dict[str, Any]:
    """56 § 4.4: bunka porušuje, ak 95 % interval skreslenia leží celý mimo ±BIAS_MAX alebo CP 95 % interval pokrytia
    celý mimo COVER (nepretína ho)."""
    n = len(err)
    bias = float(err.mean())
    se = float(err.std(ddof=1)) / math.sqrt(n) if n > 1 else math.inf
    blo, bhi = bias - Z95 * se, bias + Z95 * se
    lo, hi = rep.cp(int(cov.sum()), n)
    return {"bias": bias, "bias_ci": [blo, bhi], "cover": float(cov.mean()), "cover_ci": [lo, hi],
            "viol": blo > BIAS_MAX or bhi < -BIAS_MAX or hi < COVER[0] or lo > COVER[1]}


def rule_ok(cells: list[tuple[np.ndarray, np.ndarray]]) -> tuple[bool, float, float]:
    """Celé pravidlo 56 § 4.4: žiadna bunka neporušuje a súhrnne (každý svet rovnakou váhou) |skreslenie| ≤ BIAS_MAX
    a pokrytie v COVER."""
    if not cells:
        return False, math.nan, math.nan
    e = np.concatenate([x for x, _ in cells])
    c = np.concatenate([y for _, y in cells])
    ok = not any(cell_viol(x, y)["viol"] for x, y in cells) and abs(float(e.mean())) <= BIAS_MAX \
        and COVER[0] <= float(c.mean()) <= COVER[1]
    return ok, float(e.mean()), float(c.mean())


def oracle(truths: list[list[float]], n_of: list[list[int]], bias: float = 0.0, seed: int = RNG_SEED) -> float:
    """Pravdepodobnosť, že pravidlom prejde odhad pravda + kalibrovaný šum (μ-priestor, se = sd/√n trezoru sveta,
    interval ± 1,645 se; `bias` = posun odhadu aj intervalu v PF) na tých istých bunkách a svetoch (56 § 4.4)."""
    rng = np.random.default_rng([seed, 44])
    tm = [np.array([mu_of_pf(t) for t in g]) for g in truths]
    ts = [np.array([sd_of_pf(t) / math.sqrt(max(n, 1)) for t, n in zip(g, ns)]) for g, ns in zip(truths, n_of)]
    tv = [np.asarray(g, float) for g in truths]
    vf = pf_of_mu_v
    ok = 0
    for _ in range(ORACLE_REPS):
        cells = []
        for m, se, t in zip(tm, ts, tv):
            est = m + rng.normal(0.0, se)
            pe, lo, hi = vf(est) + bias, vf(est - Z90 * se) + bias, vf(est + Z90 * se) + bias
            cells.append((pe - t, (lo <= t) & (t <= hi)))
        ok += rule_ok(cells)[0]
    return ok / ORACLE_REPS


def corr_table(w: Callable[[str], None], ds: list[dict[str, Any]], part: str, who: str,
               title: str) -> dict[str, Any]:
    w(title)
    w("")
    w("*Cieľ = populačný PF kandidáta v B. Skreslenie a RMSE v PF; pokrytie 90 % intervalu (CP 95 %). Prípustná bunka "
      f"má ≥ {MIN_APPROVED} schválených. Tučné = bunka korekciu porušuje: 95 % interval skreslenia leží celý mimo "
      "±0,02 alebo CP interval pokrytia celý mimo 85–95 % (56 § 4.4).*")
    w("")
    w("| bunka | n | " + " | ".join(CORR) + " |")
    w("|---|---|" + "---|" * len(CORR))
    cells = by_cell(ds, part)
    per: dict[str, dict[str, Any]] = {k: {"cells": {}, "rmse": [], "raw": []} for k in CORR}
    elig, truths, nbs = 0, [], []
    for c, g in cells.items():
        if c[1] < 1.5:
            continue
        sub = [d for d in g if d.get(who) and d["true_B"] is not None]
        e = len(sub) >= MIN_APPROVED
        elig += e
        if e:
            truths.append([d["true_B"] for d in sub])
            nbs.append([int(d["n_B"] or 0) for d in sub])
        parts = []
        for k in CORR:
            v = [(d["corr"].get(k), d["true_B"]) for d in sub if d["corr"].get(k)]
            if len(v) < 2:
                parts.append("—")
                continue
            err = np.array([x["pf"] - t for x, t in v])
            cov = np.array([x["lo"] <= t <= x["hi"] for x, t in v])
            cv = cell_viol(err, cov)
            rmse = float(np.sqrt((err ** 2).mean()))
            if e:
                per[k]["cells"][cname(c)] = {**cv, "rmse": rmse, "n": len(v), "n_cell": len(sub)}
                per[k]["rmse"].append(rmse)
                per[k]["raw"].append((err, cov))
            lo, hi = cv["cover_ci"]
            s = f"{f(cv['bias'])} / {f(rmse)} / {rep.pct(cv['cover'], 0)} % ({rep.pct(lo, 0)}–{rep.pct(hi, 0)})"
            parts.append(f"**{s}**" if cv["viol"] and e else s)
        w(f"| {cname(c)}{'' if e else ' (neprípustná)'} | {len(sub)} | " + " | ".join(parts) + " |")
    w("")
    w("*Bunka: skreslenie / RMSE / pokrytie (CP). Korekcia musí mať odhad pre každého schváleného v bunke.*")
    w("")
    adm, summ = [], {}
    for k in CORR:
        full = len(per[k]["cells"]) == elig and elig > 0 and all(x["n"] == x["n_cell"] for x in per[k]["cells"].values())
        ok, b, cvr = rule_ok(per[k]["raw"])
        summ[k] = {"bias": b, "cover": cvr, "ok": ok and full}
        if ok and full:
            adm.append(k)
        del per[k]["raw"]
    w("| korekcia | súhrnné skreslenie | súhrnné pokrytie | porušené bunky | prípustná |")
    w("|---|---|---|---|---|")
    for k in CORR:
        nv = sum(x["viol"] for x in per[k]["cells"].values())
        w(f"| {k} | {f(summ[k]['bias'])} | {rep.pct(summ[k]['cover'], 0) if math.isfinite(summ[k]['cover']) else '—'} % "
          f"| {nv} z {elig} | {'áno' if k in adm else 'nie'} |")
    w("")
    p0 = oracle(truths, nbs) if truths else math.nan
    p5 = oracle(truths, nbs, bias=0.05) if truths else math.nan
    w(f"- Orákulum (pravda + kalibrovaný šum, se trezoru sveta) na týchto bunkách prejde s pravdepodobnosťou "
      f"{rep.pct(p0, 0) if math.isfinite(p0) else '—'} %, korekcia so skreslením +0,05 s "
      f"{rep.pct(p5, 0) if math.isfinite(p5) else '—'} % (podmienka ≥ {rep.pct(ORACLE_MIN, 0)} % a ≤ 5 %).")
    w("")
    gaps = [d["t_gap"] for c, g in cells.items() if c[1] >= 1.5 for d in g
            if d.get(who) and d.get("t_gap") is not None]
    if gaps:
        big = sum(abs(x) > 0.1 for x in gaps)
        w(f"- K4 podmieňuje rozhodujúcim t trezoru (`k8.t`); binárne t sa od neho líši o > 0,1 u {big} z {len(gaps)} "
          f"({rep.pct(big / len(gaps), 0)} %), medián rozdielu binárne − trezor {f(float(np.median(gaps)), 2)}.")
        mg = [d["t_margin"] for c, g in cells.items() if c[1] >= 1.5 for d in g
              if d.get(who) and d.get("t_margin") is not None]
        k4n = sum(1 for c, g in cells.items() if c[1] >= 1.5 for d in g if d.get(who) and not d["corr"].get("K4"))
        w(f"- Schválených s t trezoru − t_req < 0,2: {sum(x < 0.2 for x in mg)} z {len(mg)}; bez odhadu K4: {k4n}.")
        w("")
    return {"per": per, "eligible": elig, "admissible": adm, "summary": summ, "oracle": p0, "oracle_bad": p5,
            "oracle_ok": bool(math.isfinite(p0) and p0 >= ORACLE_MIN and p5 <= 0.05)}


def sec_k5(w: Callable[[str], None], ds: list[dict[str, Any]]) -> dict[str, Any]:
    w("### K5 — bootstrap hľadania (popisné, 56 § 3.2)")
    w("")
    w("| tvar | PF | svety | optimizmus bootstrapu (medián) | skreslenie K5 | RMSE K5 | skreslenie K0 | RMSE K0 |")
    w("|---|---|---|---|---|---|---|---|")
    out = {}
    for shape in e4.SHAPES:
        for pf in e4.BOOT_PFS:
            g = [d for d in ds if "boot" in d and d.get("shape") == shape and d.get("pf_target") == pf
                 and d["boot"] and d["boot"].get("k5") is not None and d.get("truth_B_boot") is not None]
            if not g:
                w(f"| {shape} | {pf:.2f} | 0 | — | — | — | — | — |")
                continue
            e5 = np.array([d["boot"]["k5"] - d["truth_B_boot"] for d in g])
            e0 = np.array([d["boot"]["pf_L"] - d["truth_B_boot"] for d in g])
            opt = [np.mean([o for o in d["boot"]["optimism"] if o is not None]) for d in g]
            out[f"{shape}-{pf}"] = {"n": len(g), "bias5": float(e5.mean()), "rmse5": float(np.sqrt((e5 ** 2).mean())),
                                    "bias0": float(e0.mean()), "rmse0": float(np.sqrt((e0 ** 2).mean()))}
            w(f"| {shape} | {pf:.2f} | {len(g)} | {f(float(np.median(opt)))} | {f(float(e5.mean()))} | "
              f"{f(float(np.sqrt((e5 ** 2).mean())))} | {f(float(e0.mean()))} | {f(float(np.sqrt((e0 ** 2).mean())))} |")
    w("")
    return out


def sec_q10(w: Callable[[str], None], ds: list[dict[str, Any]], part: str, corr_win: str | None) -> list[dict]:
    w("## Q10 — dopad na schválených A (popisné, 56 § 4.5)")
    w("")
    w("*r = očakávaný R na obchod (populačný) / realizovaný R v B; r_K = populačný / korigovaný (víťaz Q9). Pri pevnom "
      "riziku na obchod je očakávaný zisk r-krát taký, ako ukazuje trezor.*")
    w("")
    w("| bunka | schválení A | pop. PF B < 1,10 | pop. PF B ≤ 1,00 | medián r | medián r_K |")
    w("|---|---|---|---|---|---|")
    out = []
    for c, g in by_cell(ds, part).items():
        a = [d for d in g if d["A"] and d["true_B"] is not None]
        if not a:
            continue
        r = [mu_of_pf(d["true_B"]) / mu_of_pf(d["real_B"]) for d in a if d["real_B"] and mu_of_pf(d["real_B"]) > 0]
        rk = [mu_of_pf(d["true_B"]) / d["corr"][corr_win]["mu"] for d in a
              if corr_win and d["corr"].get(corr_win) and d["corr"][corr_win]["mu"] > 0]
        x = {"cell": cname(c), "n": len(a), "lt110": sum(d["true_B"] < 1.10 for d in a),
             "le100": sum(d["true_B"] <= 1.00 for d in a), "r": float(np.median(r)) if r else None,
             "rK": float(np.median(rk)) if rk else None}
        out.append(x)
        w(f"| {cname(c)} | {len(a)} | {cis(x['lt110'], len(a))} | {cis(x['le100'], len(a))} | {f(x['r'], 2)} | "
          f"{f(x['rK'], 2)} |")
    w("")
    return out


def sec_protect(w: Callable[[str], None], ds: list[dict[str, Any]], part: str, select: str = "prod") -> list[dict]:
    w(f"## Ochrana — schválenia na PF 1,00 (časť `{part}`, výber `{select}`)")
    w("")
    w("| bunka | svety | A | A' | verdikt A (CP 95 %) |")
    w("|---|---|---|---|---|")
    out = []
    for c, g in by_cell(ds, part, select=select).items():
        if c[1] != 1.00:
            continue
        k, k1, n = sum(d["A"] for d in g), sum(d["A1"] for d in g), len(g)
        lo, hi = rep.cp(k, n)
        v = "< 1 % splnené" if hi < 0.01 else ("preukázane prekročené" if lo > 0.01 else "nerozhodnuté")
        out.append({"cell": cname(c), "n": n, "A": k, "A1": k1, "hi": hi, "verdict": v})
        w(f"| {cname(c)} | {n} | {k} | {k1} | {v} (horná {rep.pct(hi, 2)} %) |")
    w("")
    return out


# ------------------------------------------------------------------------------------------------ hlavné
def main() -> None:  # noqa: C901 — jeden lineárny report
    rows, meta = load()
    probs = run_gate(meta, rows)
    lines: list[str] = []
    w = lines.append
    title = {"e4": "výberová sada", "e4c": "potvrdzovacia sada"}.get(STAGE, f"dymový beh {STAGE}")
    w(f"# 57 — E4: optimizmus výberu parametrov, {title} (výstup 57_e4_report.py)")
    w("")
    core = sum(float(r.get("wall") or 0) for r in rows)
    w(f"- Riadkov: {len(rows)}, chýb: {meta['errors']}, segmentov: {meta['segments']}, čas behu "
      f"{(meta.get('seconds') or 0) / 60:.1f} min, súčet časov úloh {core / 3600:.2f} h, odtlačok kódu: "
      f"{', '.join(meta.get('codes') or ['—'])}.")
    if probs:
        w(f"- **NEPLATNÉ:** {'; '.join(probs)}. Výsledky sa nevykladajú"
          + (" a výber sa nezapíše." if STAGE == "e4" else f"; {VYBER.name} sa zapíše s `valid: false`."))
    else:
        w("- Platnosť: plán, izolácia, kód, vstupy a report bez zmeny od commitu behu — v poriadku.")
    w("")
    ds = ds_of(rows)
    rng = np.random.default_rng(RNG_SEED)
    res: dict[str, Any] = {"stage": STAGE, "problems": probs}
    if STAGE != "e4c":
        res["protect"] = sec_protect(w, ds, "main")
        res["q12"] = sec_q12(w, ds, "main", rng)
        res["shapes"] = sec_shapes(w, ds, rng)
        res["variants"] = sec_variants(w, ds, rng)
        res["selectors"] = sec_selectors(w, ds, "main", rng)
        w("## Q9 — korekcie odhadu PF (56 § 4.4)")
        w("")
        cA = corr_table(w, ds, "main", "A", "### Schválení A (rozhoduje)")
        cA1 = corr_table(w, ds, "main", "A1", "### Schválení A' (popisné)")
        call = corr_table(w, ds, "main", "has", "### Všetci kandidáti (popisné)")
        adm = cA["admissible"] if cA["eligible"] >= 3 and cA["oracle_ok"] else []
        cwin = min(adm, key=lambda k: float(np.mean(cA["per"][k]["rmse"]))) if adm else None
        why = (" (menej ako 3 prípustné bunky → nerozhodnuté)" if cA["eligible"] < 3 else
               " (orákulum pravidlom neprejde dosť spoľahlivo → nerozhodnuté)" if not cA["oracle_ok"] else "")
        w(f"- Prípustné bunky: {cA['eligible']}; prípustné korekcie: {', '.join(cA['admissible']) or '—'}{why}.")
        w(f"- **Víťaz Q9 (výberová sada): {cwin or 'žiadny'}.**")
        w("")
        res["corr"] = {"A": cA, "A1": cA1, "all": call, "winner": cwin}
        res["k5"] = sec_k5(w, ds)
        res["q10"] = sec_q10(w, ds, "main", cwin)
        w("## Malé vzorky (Q8)")
        w("")
        w("Bunky s frekvenciou 100 a 150 za rok (trezor ≈ 290 a 440 obchodov) sú v tabuľkách vyššie riadky „100/r“ "
          "a „150/r“. Pre Q9 sú popisné, kým nemajú ≥ 60 schválených A (56 § 1, Q8); Q7 pri 100/r rozhoduje "
          "ochranou a D, sila je pri nich len popisná.")
        w("")
        if not probs or STAGE != "e4":
            ins = meta["inputs_all"][0] if meta["inputs_all"] else {}
            vy = {"stage": STAGE, "code": (meta.get("codes") or [None])[0], "inputs": ins,
                  "selector": res["selectors"]["winner"], "correction": cwin,
                  "selector_detail": res["selectors"]["detail"],
                  "correction_admissible": cA["admissible"], "correction_eligible_cells": cA["eligible"],
                  "correction_oracle": cA["oracle"], "correction_oracle_bad": cA["oracle_bad"],
                  "valid": not probs}
            VYBER.write_text(json.dumps(vy, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    else:
        sel = json.loads((HERE / "57_E4_VYBER.json").read_text(encoding="utf-8"))
        cwin, swin = sel.get("correction"), sel.get("selector")
        w(f"- Výber z výberovej sady: korekcia {cwin or '—'}, výber kandidáta {swin or '—'}.")
        w("")
        w("## Q9 — potvrdenie korekcie (časť `conf`)")
        w("")
        cA = corr_table(w, ds, "conf", "A", "### Schválení A")
        if cwin:
            ok = cwin in cA["admissible"] and cA["eligible"] >= 3 and cA["oracle_ok"]
            w(f"- **Korekcia {cwin}: {'potvrdená' if ok else 'nepotvrdená'}** (prípustných buniek {cA['eligible']}, "
              f"orákulum {f(cA['oracle'], 2)}).")
        else:
            ok = False
            w("- Výberová sada nedala víťaza korekcie — potvrdzuje sa len popis.")
        w("")
        res["corr"] = {"A": cA, "winner": cwin, "confirmed": ok}
        res["q12"] = sec_q12(w, ds, "conf", rng)
        res["q10"] = sec_q10(w, ds, "conf", cwin if ok else None)
        if swin:
            w(f"## Q7 — potvrdenie výberu `{swin}` celou cestou (56 § 4.3)")
            w("")
            pn = sec_protect(w, ds, "selnull", swin)
            pp = sec_protect(w, ds, "selnull", "prod")
            prot = bool(pn) and all(x["hi"] < 0.01 for x in pn)
            scells = by_cell(ds, "sel")
            nsc = max(1, len(scells))
            w(f"| bunka | páry | sila prod | sila výberu | rozdiel (McNemar, 0,05/{nsc}) | D populačný PF B (95 %) | "
              "schválení výberu s pop. PF B ≤ 1,00 | schválení prod s pop. PF B ≤ 1,00 |")
            w("|---|---|---|---|---|---|---|---|")
            base = {(d["shape"], d["pf_target"], d["per_year"], d["world_seed"]): d for d in ds
                    if d.get("part") in ("conf", "selprod") and "boot" not in d}
            worse, tot_a, tot_b, Dg = False, 0, 0, []
            cells_out = []
            for c, g in scells.items():
                pr = [(d, base.get((c[0], c[1], c[2], d["world_seed"]))) for d in g]
                pr = [(a, b) for a, b in pr if b is not None]
                mc = mcnemar(np.array([a["A"] for a, _ in pr]), np.array([b["A"] for _, b in pr]), 0.05 / nsc)
                worse |= mc["sig"] and mc["d"] < 0
                tot_a += sum(a["A"] for a, _ in pr)
                tot_b += sum(b["A"] for _, b in pr)
                D = [a["true_B"] - b["true_B"] for a, b in pr if a["has"] and b["has"] and a["true_B"] is not None
                     and b["true_B"] is not None]
                Dg.append(D)
                sa = [a for a, _ in pr if a["A"] and a["true_B"] is not None]
                sb = [b for _, b in pr if b["A"] and b["true_B"] is not None]
                la, lb = sum(x["true_B"] <= 1.00 for x in sa), sum(x["true_B"] <= 1.00 for x in sb)
                Dc = mean_ci(D, rng)
                cells_out.append({"cell": cname(c), "mc": mc, "D": Dc, "le100_sel": [la, len(sa)],
                                  "le100_prod": [lb, len(sb)]})
                w(f"| {cname(c)} | {len(pr)} | {cis(sum(b['A'] for _, b in pr), len(pr))} | "
                  f"{cis(sum(a['A'] for a, _ in pr), len(pr))} | {dpp(mc)} | {mci(Dc)} | {la} z {len(sa)} | "
                  f"{lb} z {len(sb)} |")
            Dm = strat_ci(Dg, rng)
            ok_s = prot and not worse and tot_a >= tot_b and Dm[1] > 0
            w("")
            w(f"- Ochrana výberu: {'v každej nulovej bunke horná CP < 1 %' if prot else '**nesplnená**'}; sila: "
              f"{'nie je významne nižšia v žiadnej bunke' if not worse else '**významne nižšia v niektorej bunke**'}, "
              f"súhrn {tot_a} proti {tot_b} schváleniam; D súhrnne {mci(Dm)}.")
            w(f"- **Výber `{swin}`: {'potvrdený' if ok_s else 'nepotvrdený'}.**")
            w("")
            res["selector"] = {"winner": swin, "protect": pn, "protect_prod": pp, "cells": cells_out, "D": Dm,
                               "confirmed": ok_s}
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    CELLS.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
