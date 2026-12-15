"""Tabuľky E1 (metodika 10_METODIKA_E1.md) z `calibration_work/e1/runs.jsonl` → 12_E1_report.md.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/12_e1_report.py
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy import optimize, stats

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tester.calibration import e1  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

WORK = Path(CALIBRATION_WORK) / "e1"            # rešpektuje TRADEBOT_CALIBRATION_WORK (beh z worktree)
OUT = Path(__file__).with_name("12_E1_report.md")
M_GRID = e1.M_GRID
Q = (0.5, 0.6, 0.7, 0.8, 0.9)
T_PROD = 3.7678                    # BHY m = 64 (snapshot); overí sa proti záznamom (assert)
TOL_POINT, TOL_UPPER = 1.25, 1.5   # H1d: „v tolerancii“ = bodový pomer ≤ 1,25 a horná simultánna hranica ≤ 1,5
BOOT = 1000
RNG = np.random.default_rng(20261215)


def clopper_pearson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    lo = 0.0 if k == 0 else float(stats.beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(1 - alpha / 2, k + 1, n - k))
    return lo, hi


def wilson(k: float, n: int, z: float = 1.959964) -> tuple[float, float]:
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def newcombe_indep(k1: int, n1: int, k2: int, n2: int, z: float = 1.959964) -> tuple[float, float, float]:
    """Rozdiel nezávislých podielov s Newcombovým CI (metóda 10)."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1, z)
    l2, u2 = wilson(k2, n2, z)
    d = p1 - p2
    return d, d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def pct(x: float | None, d: int = 1) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{d}f}"


def ci_s(k: int, n: int, alpha: float = 0.05) -> str:
    lo, hi = clopper_pearson(k, n, alpha)
    return f"{pct(k / n)} ({pct(lo)}–{pct(hi)})" if n else "—"


def newcombe_paired(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """Rozdiel párových podielov P(a) − P(b) s Newcombovým CI (metóda 10, Wilsonove intervaly)."""
    n = len(a)
    p1, p2 = a.mean(), b.mean()

    def wilson(p: float) -> tuple[float, float]:
        z = 1.959964
        c = (p + z * z / (2 * n)) / (1 + z * z / n)
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        return c - h, c + h

    l1, u1 = wilson(p1)
    l2, u2 = wilson(p2)
    n11 = float(np.sum(a & b))
    n00 = float(np.sum(~a & ~b))
    n10 = float(np.sum(a & ~b))
    n01 = float(np.sum(~a & b))
    den = math.sqrt(max((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00), 0.0))
    phi = (n11 * n00 - n10 * n01) / den if den > 0 else 0.0
    d = p1 - p2
    lo = d - math.sqrt(max((p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2, 0))
    hi = d + math.sqrt(max((u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2, 0))
    return d, lo, hi


def load() -> tuple[dict, dict, list, list, dict]:
    main: dict[tuple, list] = defaultdict(list)
    null: dict[tuple, dict] = {}
    mix: list = []
    errors: list = []
    fields = None
    for line in (WORK / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if "error" in r:
            errors.append(r)
            continue
        kind = r["kind"]
        if kind == "e1main":
            fields = r["fields"]
            main[(r["fam"], r["pf"], r["n"], r["D"])] += r["rec"]
        elif kind == "e1null":
            key = (r["fam"], r["n"], r["D"])
            c = null.setdefault(key, {"size": 0, "skew_bad": 0, "empty": 0.0, "thresholds": r["thresholds"],
                                      "exact": {lab: {x: 0 for x in v} for lab, v in r["exact"].items()},
                                      "counts": {x: np.zeros(len(e1.X_GRID), dtype=np.int64) for x in r["counts"]},
                                      "hist": {x: np.zeros(len(e1.HIST_EDGES) - 1, dtype=np.int64) for x in r["hist"]}})
            assert r["thresholds"] == c["thresholds"]
            for lab, v in r["exact"].items():
                for x, k in v.items():
                    c["exact"][lab][x] += k
            c["size"] += r["size"]
            c["skew_bad"] += r["skew_bad"]
            c["empty"] += r["empty_months"] * r["size"]
            for x, v in r["counts"].items():
                c["counts"][x] += np.array(v)
            for x, v in r["hist"].items():
                c["hist"][x] += np.array(v)
        elif kind == "e1mix":
            mix.append(r)
    arr = {k: np.array([[np.nan if x is None else x for x in rec] for rec in v]) for k, v in main.items()}
    return arr, null, mix, errors, {k: i for i, k in enumerate(fields or e1.MAIN_FIELDS)}


def crit(a: np.ndarray, f: dict, t_req: np.ndarray | float, which: str) -> np.ndarray:
    """Prechod kritéria pri prahu t_req (bez úpravy šikmosti; tá sa pridá tu)."""
    adj = t_req + 0.3 * (a[:, f["skew"]] < -1)
    tm = np.nan_to_num(a[:, f["t_mon"]], nan=np.inf)
    if which == "tr":
        return a[:, f["t_tr"]] >= adj
    if which == "mon":
        return tm >= adj
    if which == "t":
        return a[:, f["t"]] >= adj - 1e-9
    nmin = np.where(a[:, f["skew"]] < -1, 250, 150)
    ok = (a[:, f["n"]] >= nmin) & (a[:, f["pf"]] >= 1.10) & (a[:, f["share"]] >= 0.6)
    if which == "full":
        return ok & (a[:, f["t"]] >= adj - 1e-9)
    raise ValueError(which)


def probit_fit(ns: list[int], ks: list[int], tot: list[int]) -> tuple[float, float]:
    x = np.sqrt(np.array(ns, float))
    k, n = np.array(ks, float), np.array(tot, float)

    def nll(p: np.ndarray) -> float:
        pr = np.clip(stats.norm.cdf(p[0] + p[1] * x), 1e-12, 1 - 1e-12)
        return -float(np.sum(k * np.log(pr) + (n - k) * np.log(1 - pr)))

    res = optimize.minimize(nll, np.array([-2.0, 0.1]), method="Nelder-Mead", options={"xatol": 1e-6, "fatol": 1e-8})
    return float(res.x[0]), float(res.x[1])


def n_of(a: float, b: float, q: float) -> float:
    """N, pri ktorom Φ(a + b√N) = q; b ≤ 0 alebo záporný koreň = nedosiahnuteľné (∞)."""
    r = (stats.norm.ppf(q) - a) / b if b > 0 else -1.0
    return r * r if r >= 0 else (math.inf if b <= 0 else 0.0)


def probit_fit_ok(ns, ks, tot) -> float:
    """p-hodnota deviance probitu (10 buniek, 2 parametre)."""
    x = np.sqrt(np.array(ns, float))
    k, n = np.array(ks, float), np.array(tot, float)

    def nll(p):
        pr = np.clip(stats.norm.cdf(p[0] + p[1] * x), 1e-12, 1 - 1e-12)
        return -float(np.sum(k * np.log(pr) + (n - k) * np.log(1 - pr)))

    res = optimize.minimize(nll, np.array([-2.0, 0.1]), method="Nelder-Mead")
    ph = np.clip(k / n, 1e-12, 1 - 1e-12)
    sat = -float(np.sum(k * np.log(ph) + (n - k) * np.log(1 - ph)))
    dev = 2 * (res.fun - sat)
    return float(stats.chi2.sf(dev, len(ns) - 2))


def _fmt(x: float) -> str:
    return "∞" if not math.isfinite(x) else f"{x:,.0f}".replace(",", " ")


def n_needed_all(rows: dict[int, np.ndarray]) -> list[str]:
    """`n_needed` pre všetky q z jedného fitu a jednej sady replikácií bootstrapu (konzistentné medzi q)."""
    ns = sorted(rows)
    ks = [int(rows[n].sum()) for n in ns]
    tot = [len(rows[n]) for n in ns]
    cons = [next((n for n, k, t in zip(ns, ks, tot) if clopper_pearson(k, t)[0] >= q), None) for q in Q]
    cons_s = [str(c) if c else "> 3 000" for c in cons]
    if len(ns) < 3 or max(k / t for k, t in zip(ks, tot)) < 0.02:
        return [f"> 3 000 · {c}" for c in cons_s]
    if probit_fit_ok(ns, ks, tot) < 0.01:
        return [f"(probit nesedí) · {c}" for c in cons_s]
    a, b = probit_fit(ns, ks, tot)
    pm = stats.norm.cdf(a + b * np.sqrt(np.array(ns, float)))
    fits = [probit_fit(ns, [int(RNG.binomial(t, p)) for t, p in zip(tot, pm)], tot) for _ in range(BOOT)]
    out = []
    for q, c in zip(Q, cons_s):
        pt = n_of(a, b, q)
        bs = np.array([n_of(ab[0], ab[1], q) for ab in fits])
        lo, hi = np.quantile(bs, 0.025, method="lower"), np.quantile(bs, 0.975, method="higher")
        out.append(f"{_fmt(pt)} ({_fmt(lo)}–{_fmt(hi)}){' extrap.' if pt > 3000 else ''} · {c}")
    return out


def n_needed(rows: dict[int, np.ndarray], q: float) -> str:
    """Bod (probit v √N, ML), 95 % parametrický bootstrap z prispôsobeného modelu (b ≤ 0 v replikácii = ∞, nezahadzuje
    sa) · konzervatívne N mriežky (dolná hranica CP ≥ q). Bunky s nedostatočnou vzorkou sú vopred vylúčené."""
    ns = sorted(rows)
    ks = [int(rows[n].sum()) for n in ns]
    tot = [len(rows[n]) for n in ns]
    cons = next((n for n, k, t in zip(ns, ks, tot) if clopper_pearson(k, t)[0] >= q), None)
    cons_s = str(cons) if cons else "> 3 000"
    if len(ns) < 3 or max(k / t for k, t in zip(ks, tot)) < 0.02:
        return f"> 3 000 · {cons_s}"
    if probit_fit_ok(ns, ks, tot) < 0.01:
        return f"(probit nesedí) · {cons_s}"
    a, b = probit_fit(ns, ks, tot)
    pt = n_of(a, b, q)
    pm = stats.norm.cdf(a + b * np.sqrt(np.array(ns, float)))
    boots = []
    for _ in range(BOOT):
        kb = [int(RNG.binomial(t, p)) for t, p in zip(tot, pm)]
        boots.append(n_of(*probit_fit(ns, kb, tot), q))
    bs = np.array(boots)
    lo, hi = np.quantile(bs, 0.025, method="lower"), np.quantile(bs, 0.975, method="higher")   # ∞ bez interpolácie
    flag = " extrap." if pt > 3000 else ""
    return f"{_fmt(pt)} ({_fmt(lo)}–{_fmt(hi)}){flag} · {cons_s}"


CELLS: list[dict] = []
T_PROD_REC = T_PROD


def main() -> None:
    global T_PROD_REC
    arr, null, mix, errors, f = load()
    want = [(fk, pf, n, 36) for fk in e1.FAM_ORDER for pf in e1.PF_GRID for n in e1.N_GRID]
    want += [("b15", pf, n, D) for D in e1.D_EXTRA for pf in e1.PF_GRID for n in e1.N_GRID]
    want_null = [(fk, n, 36) for fk in e1.FAM_ORDER for n in e1.NULL_N] + [("b15", 690, D) for D in e1.D_EXTRA]
    miss = [c for c in want if c not in arr] + [c for c in want_null if c not in null]
    if miss:
        OUT.write_text("# 12 — E1: report NEÚPLNÝ\n\nChýbajú celé bunky (všetky úlohy bunky zlyhali):\n\n"
                       + "\n".join(f"- {c}" for c in miss) + "\n", encoding="utf-8")
        raise SystemExit(f"chýba {len(miss)} buniek — report sa nevyrobí (zapísaný zoznam do {OUT})")
    T_PROD_REC = next(iter(null.values()))["thresholds"]["prod"]
    assert abs(T_PROD_REC - T_PROD) < 1e-3, T_PROD_REC
    metas = sorted(WORK.glob("meta-*-end.json"))
    meta = json.loads(metas[-1].read_text(encoding="utf-8")) if metas else {}
    fam = json.loads((WORK / "inputs" / "families.json").read_text(encoding="utf-8"))
    L: list[str] = ["# 12 — E1: tabuľky (generované skriptom 12_e1_report.py)", ""]
    L += [f"Beh: {meta.get('ok')} úloh, {meta.get('errors')} chýb, {(meta.get('seconds') or 0) / 60:.1f} min, "
          f"izolácia {'OK' if meta.get('isolation_ok') else 'NIE'}, prerušený {meta.get('interrupted')}, "
          f"kód {meta.get('code_before')}.", ""]
    treq = {round(float(x), 6) for a in arr.values() for x in a[:, f["t_req"]] if x == x}
    L += [f"t_req v záznamoch (s úpravou šikmosti): {sorted(treq)}", ""]

    # kalibrácia rodín
    L += ["## Kalibrácia rodín", "", "| rodina | " + " | ".join(f"{p:.2f}" for p in e1.PF_GRID) + " |",
          "|---|" + "---|" * len(e1.PF_GRID)]
    for fk, rows in fam["families"].items():
        vals = [rows[f"{p:.2f}"].get("pf_verify", rows[f"{p:.2f}"].get("pf_check")) for p in e1.PF_GRID]
        L.append(f"| {fk} | " + " | ".join("analyticky" if v is None else f"{v:.4f}" for v in vals) + " |")
    se = [fam["families"]["garch"][f"{p:.2f}"]["se_pf"] for p in e1.PF_GRID]
    L += ["| garch SE PF | " + " | ".join(f"{v:.4f}" for v in se) + " |", "",
          "GARCH: PF na nezávislej overovacej vzorke 5·10⁸ a SE kalibrácie zo skupín reťazcov; t3: kontrola "
          "integráciou; ostatné presne.", ""]

    # kontrola zhody s E0
    L += ["## Kontrola zhody s E0 (§ 9, podmienka platnosti)", "",
          "| skupina | kritérium | E0 | E1 (zmes) | rozdiel (95 % CI) | platné |", "|---|---|---|---|---|---|"]
    valid = True
    for g in e1.MIX_GROUPS:
        rs = [r for r in mix if r["group"] == g]
        fi = {k: i for i, k in enumerate(rs[0]["fields"])} if rs else f
        for name, e0key in (("t-kritérium", "t_ok"), ("celý trezor", "pass")):
            e0v = np.array([bool(r["e0"][e0key]) for r in rs], float)
            if name == "t-kritérium":
                e1v = np.array([np.mean([rec[fi["t"]] >= rec[fi["t_req"]] - 1e-9 for rec in r["rec"]]) for r in rs])
            else:
                e1v = np.array([np.mean([rec[fi["pass"]] for rec in r["rec"]]) for r in rs])
            d = e1v - e0v
            se = d.std(ddof=1) / math.sqrt(len(d))
            z = stats.norm.isf(0.05 / 8)                                  # simultánne cez 4 porovnania
            lo, hi = d.mean() - z * se, d.mean() + z * se
            ok = abs(d.mean()) <= 0.05                                   # pravidlo § 9 (TOST len opisne)
            tost = lo >= -0.06 and hi <= 0.06
            valid &= ok
            L.append(f"| {g} ({len(rs)}) | {name} | {pct(e0v.mean())} | {pct(e1v.mean())} | "
                     f"{100 * d.mean():+.1f} ({100 * lo:+.1f} až {100 * hi:+.1f}) | {'áno' if ok else '**NIE**'}"
                     f"{' (TOST ±6 áno)' if tost else ' (TOST ±6 nie)'} |")
    L += ["", "Rozdiel je párový po kandidátoch (E1 = priemer 5 vzoriek s PF a N kandidáta), CI normálny z párových "
          "rozdielov, simultánny 1 − 0,05/4. Neplatné: |rozdiel| > 5 b. b. (§ 9); TOST = simultánny CI celý v ±6 b. b. "
          "(len opis). "
          "V E0 je prechod trezorom totožný s t-kritériom (ostatné podmienky nikdy nerozhodli).", "",
          f"**E1 {'je platný' if valid else 'JE NEPLATNÝ — výsledky sa neinterpretujú'}.**", ""]

    # mapy
    for crit_name, which in (("t-kritérium (min obchodné/mesačné t ≥ t_req)", "t"),
                             ("celý trezor (N, t, PF ≥ 1,10, roky ≥ 60 %)", "full")):
        L += [f"## Mapa priechodnosti — {crit_name}", ""]
        for fk in e1.FAM_ORDER:
            for D in ((36, 24, 60) if fk == "b15" else (36,)):
                L += [f"### {fk} — {e1.FAMILIES[fk]['label']}, D {D}", "",
                      "| PF \\ N | " + " | ".join(str(n) for n in e1.N_GRID) + " |", "|---|" + "---|" * len(e1.N_GRID)]
                for pf in e1.PF_GRID:
                    cells = []
                    for n in e1.N_GRID:
                        a = arr.get((fk, pf, n, D))
                        if a is None:
                            cells.append("—")
                            continue
                        p = crit(a, f, a[:, f["t_req"]] - 0.3 * (a[:, f["skew"]] < -1), which)
                        insuff = np.mean(a[:, f["n"]] < np.where(a[:, f["skew"]] < -1, 250, 150)) > 0.5
                        sparse = "empty" in f and np.nanmean(a[:, f["empty"]]) > 0.10
                        cells.append(pct(p.mean(), 0) + (" ⁿ" if insuff else "") + (" ᵐ" if sparse else ""))
                        CELLS.append({"crit": which, "fam": fk, "pf": pf, "n": n, "D": D, "k": int(p.sum()),
                                      "size": len(p), "insufficient": bool(insuff), "empty_months":
                                      float(np.nanmean(a[:, f["empty"]])) if "empty" in f else None})
                    L.append(f"| {pf:.2f} | " + " | ".join(cells) + " |")
                L.append("")
        L += ["ⁿ = nedostatočná vzorka (väčšina vzoriek pod minimom obchodov), ᵐ = prázdnych mesiacov > 10 %. "
              "CI buniek (Clopper–Pearson): n = 1 000 → ≤ ±3,2 b. b., n = 2 000 → ≤ ±2,2 b. b.; presné počty a CI "
              "každej bunky v 12_E1_cells.json.", ""]

    # potrebné N
    L += ["## Potrebné N pre 50–90 % priechodnosti (bod probit √N, 95 % bootstrap, · konzervatívne N mriežky)", ""]
    for crit_name, which in (("t-kritérium", "t"), ("celý trezor", "full")):
        L += [f"### {crit_name}", "", "| rodina | D | PF | " + " | ".join(f"{int(q * 100)} %" for q in Q) + " |",
              "|---|---|---|" + "---|" * len(Q)]
        for fk in e1.FAM_ORDER:
            for D in ((36, 24, 60) if fk == "b15" else (36,)):
                for pf in ((1.05, 1.10, 1.15, 1.20, 1.22, 1.30, 1.42, 1.50) if which == "t" else
                           (1.15, 1.20, 1.22, 1.30, 1.42, 1.50)):
                    rows = {}
                    for n in e1.N_GRID:
                        a = arr.get((fk, pf, n, D))
                        if a is not None and np.mean(a[:, f["n"]] < np.where(a[:, f["skew"]] < -1, 250, 150)) <= 0.5:
                            rows[n] = crit(a, f, a[:, f["t_req"]] - 0.3 * (a[:, f["skew"]] < -1), which)
                    if rows:
                        L.append(f"| {fk} | {D} | {pf:.2f} | " + " | ".join(n_needed_all(rows)) + " |")
        L += ["", "Celý trezor pri PF ≤ 1,10: nedefinované (podmienka PF vzorky ≥ 1,10 pri veľkom N smeruje k ≤ 50 %).", ""]

    # overenie 840 a 2 700
    h1e: list[bool] = []
    L += ["## Overenie odhadov 840 a 2 700 (b15, D 36)", "", "| bunka | t-kritérium | celý trezor |", "|---|---|---|"]
    for pf, n in ((1.42, 840), (1.22, 2700), (1.42, 690), (1.22, 690)):
        a = arr[("b15", pf, n, 36)]
        base = a[:, f["t_req"]] - 0.3 * (a[:, f["skew"]] < -1)
        pt_ = crit(a, f, base, "t").mean()
        if n in (840, 2700):
            h1e.append(0.75 <= pt_ <= 0.85)
        tag = (" — **≈ 80 % (H1e)**" if 0.75 <= pt_ <= 0.85 else " — **nie ≈ 80 % (H1e)**") if n in (840, 2700) else ""
        L.append(f"| PF {pf:.2f}, N {n}{tag} | {ci_s(int(crit(a, f, base, 't').sum()), len(a))} | "
                 f"{ci_s(int(crit(a, f, base, 'full').sum()), len(a))} |")
    L += [f"| **H1e (overenie) {'platí' if all(h1e) else 'neplatí'}** | | |"]
    for n in (840, 2700):
        ps, vs = [], []
        for pf in e1.PF_GRID:
            a = arr[("b15", pf, n, 36)]
            ps.append(pf)
            vs.append(crit(a, f, a[:, f["t_req"]] - 0.3 * (a[:, f["skew"]] < -1), "t").mean())
        pf80 = next((p0 + (0.8 - v0) / (v1 - v0) * (p1 - p0) for p0, p1, v0, v1 in zip(ps, ps[1:], vs, vs[1:])
                     if v0 < 0.8 <= v1), None)
        L.append(f"| populačný PF, pri ktorom N {n} dáva 80 % t-kritéria | {pf80:.3f} | |" if pf80 else
                 f"| N {n}: 80 % sa v mriežke PF nedosiahne | | |")
    L.append("")

    # H1a rozklad straty
    h1a: list[bool] = []
    L += ["## H1a — marginálna strata kritérií (PF 1,20–1,50, N 500–1 000, D 36)", "",
          "| rodina | celková strata | t | PF ≥ 1,10 | roky ≥ 60 % | počet obchodov | podiel t |", "|---|---|---|---|---|---|---|"]
    for fk in e1.FAM_ORDER:
        tot = {x: [] for x in ("all", "t", "pf", "yr", "n")}
        for pf in (1.20, 1.22, 1.30, 1.42, 1.50):
            for n in (500, 690, 840, 1000):
                a = arr[(fk, pf, n, 36)]
                req = a[:, f["t_req"]]
                okn = a[:, f["n"]] >= np.where(a[:, f["skew"]] < -1, 250, 150)
                okt = a[:, f["t"]] >= req - 1e-9
                okp = a[:, f["pf"]] >= 1.10
                oky = a[:, f["share"]] >= 0.6
                full = okn & okt & okp & oky
                tot["all"] += list(1 - full)
                tot["t"] += list((okn & okp & oky) & ~full)
                tot["pf"] += list((okn & okt & oky) & ~full)
                tot["yr"] += list((okn & okt & okp) & ~full)
                tot["n"] += list((okt & okp & oky) & ~full)
        m = {k: float(np.mean(v)) for k, v in tot.items()}
        h1a.append(bool(m["all"]) and m["t"] >= 0.5 * m["all"])
        L.append(f"| {fk} | {pct(m['all'])} | {pct(m['t'])} | {pct(m['pf'])} | {pct(m['yr'])} | {pct(m['n'])} | "
                 f"{pct(m['t'] / m['all'] if m['all'] else None, 0)} % |")
    L += ["", "Marginálna strata kritéria X = P(prejde bez X) − P(prejde so všetkými), na tých istých vzorkách, bunky "
          "PF × N spolu (pool) pre každú rodinu. "
          f"**H1a {'platí' if all(h1a) else 'neplatí'}** (t ≥ 50 % straty v {sum(h1a)} z {len(h1a)} rodín).", ""]

    # H1b + § 7 obchodné / mesačné
    h1b = (float("nan"),) * 3
    L += ["## § 7 / H1b — obchodné, mesačné a minimum (produkčný prah, D 36)", "",
          "| rodina | PF | N | obchodné | mesačné | min (produkcia) | HAC | strata minima (95 % CI) |", "|---|---|---|---|---|---|---|---|"]
    for fk in e1.FAM_ORDER:
        for pf, n in ((1.42, 690), (1.22, 690), (1.42, 1500), (1.22, 2700)):
            a = arr[(fk, pf, n, 36)]
            base = a[:, f["t_req"]] - 0.3 * (a[:, f["skew"]] < -1)
            tr, mo, mn = crit(a, f, base, "tr"), crit(a, f, base, "mon"), crit(a, f, base, "t")
            hac = a[:, f["t_hac"]] >= a[:, f["t_req"]]
            d, lo, hi = newcombe_paired(tr, mn)
            if fk == "b15" and (pf, n) == (1.42, 690):
                h1b = (d, lo, hi)
            L.append(f"| {fk} | {pf:.2f} | {n} | {pct(tr.mean())} | {pct(mo.mean())} | {pct(mn.mean())} | "
                     f"{pct(hac.mean())} | {100 * d:.1f} ({100 * lo:.1f}–{100 * hi:.1f}) |")
    L += ["", f"**H1b (strata):** b15, PF 1,42, N 690: {100 * h1b[0]:.1f} b. b. ({100 * h1b[1]:.1f}–{100 * h1b[2]:.1f}) → "
          f"**{'platí' if h1b[0] >= 0.05 and h1b[1] > 0 else 'neplatí'}** (bod ≥ 5 b. b. a dolná hranica > 0).", "",
          "**§ 7 / H1b (ochrana) pri PF 1,00, E1-N, produkčný prah:** P(obchodné prejde) − P(min prejde) = nesúhlasné "
          "páry (min ≤ obchodné), presný CP CI; pomer k nominálu.", "",
          "| rodina | N | D | obchodné / nom. | min / nom. | ochrana minima (CI) / nom. |", "|---|---|---|---|---|---|"]
    nominal0 = float(stats.norm.sf(T_PROD_REC))
    for (fk, n, D), c in sorted(null.items(), key=lambda kv: (e1.FAM_ORDER.index(kv[0][0]), kv[0][2], kv[0][1])):
        e, sz = c["exact"]["prod"], c["size"]
        disc = e["tr"] - e["min"]
        lo, hi = clopper_pearson(disc, sz)
        L.append(f"| {fk} | {n} | {D} | {e['tr'] / sz / nominal0:.2f} | {e['min'] / sz / nominal0:.2f} | "
                 f"{disc / sz / nominal0:.2f} ({lo / nominal0:.2f}–{hi / nominal0:.2f}) |")
    L.append("")

    # H1d, H1g — E1-N
    nominal = float(stats.norm.sf(T_PROD_REC))
    L += ["## H1d / H1g — hladina pri PF = 1,00 (E1-N, 2·10⁶ vzoriek na bunku, presný produkčný prah)", "",
          f"Produkčný prah {T_PROD_REC:.4f} (BHY, m = 64), nominál p_max = {nominal:.3e}. Pomer = hladina / nominál so "
          f"simultánnym CI (Clopper–Pearson, 1 − 0,05/28; b033 N 150 je nedostatočná vzorka a do H1d nevstupuje). "
          f"Stav: **v tolerancii** (bodový pomer ≤ {TOL_POINT} a horná hranica ≤ {TOL_UPPER}), "
          "**prekročená** (dolná hranica > nominál), inak **nerozhodnuté**. Produkcia = min s úpravou šikmosti a "
          "pravidlom 250 obchodov. GARCH: SE kalibrácie PF ≈ 3·10⁻⁴ (tabuľka kalibrácie) posúva hladinu o niekoľko % "
          "(N 3 000 najviac); v CI nie je.", "",
          "| rodina | N | D | obchodné / nom. | mesačné / nom. | min / nom. | **produkcia / nom. (CI)** | stav |",
          "|---|---|---|---|---|---|---|---|"]
    h1d = []
    for (fk, n, D), c in sorted(null.items(), key=lambda kv: (e1.FAM_ORDER.index(kv[0][0]), kv[0][2], kv[0][1])):
        s = c["size"]
        e = c["exact"]["prod"]
        lo, hi = clopper_pearson(e["prod"], s, 0.05 / 28)
        insuff = fk == "b033" and n < 250
        st_ = "prekročená" if lo > nominal else (
            "v tolerancii" if e["prod"] / s <= TOL_POINT * nominal and hi <= TOL_UPPER * nominal else "nerozhodnuté")
        if insuff:
            st_ = "nedostatočná vzorka (⏳)"
        else:
            h1d.append(st_ == "v tolerancii")
        L.append(f"| {fk} | {n} | {D} | {e['tr'] / s / nominal:.2f} | {e['mon'] / s / nominal:.2f} | "
                 f"{e['min'] / s / nominal:.2f} | **{e['prod'] / s / nominal:.2f}** ({lo / nominal:.2f}–{hi / nominal:.2f}) "
                 f"| {st_} |")
    L += ["", f"**H1d {'platí' if all(h1d) else 'neplatí'}** ({sum(h1d)} z {len(h1d)} buniek v tolerancii).", ""]
    # H1g: samotné mesačné (b15, D 36) a obchodné (mk10, mk30, garch) nad nominálom, min v tolerancii
    g_rows = []
    for (fk, n, D), c in null.items():
        e, sz = c["exact"]["prod"], c["size"]
        lo_m = clopper_pearson(e["mon"], sz, 0.05 / 28)[0]
        lo_t = clopper_pearson(e["tr"], sz, 0.05 / 28)[0]
        if fk == "b15" and D == 36:
            g_rows.append(("mesačné nad nominálom", fk, n, lo_m > nominal))
        if fk in ("mk10", "mk30", "garch"):
            g_rows.append(("obchodné nad nominálom", fk, n, lo_t > nominal))
    L += ["**H1g:** " + "; ".join(f"{w} {fk} N {n}: {'áno' if ok else 'nie'}" for w, fk, n, ok in sorted(g_rows))
          + f". Minimum v tolerancii: pozri H1d. H1g platí, ak sú všetky „áno“ a H1d platí → "
          f"**{'platí' if all(x[3] for x in g_rows) and all(h1d) else 'neplatí'}**.", ""]

    # H1h — metódy × m
    L += ["## H1h / § 6 — metódy a m (model prvého otvorenia; Holm = BH = Bonferroni)", "",
          "Hladina = P(falošné schválenie jednej stratégie) pri PF 1,00 z E1-N (produkčné pravidlo: min s úpravou "
          "šikmosti a 250 obchodov, presný prah); sila = priechodnosť celého trezoru (b15, D 36, N 690) z hlavnej mriežky. "
          "‡ = orientačné (α_m · n < 16).", "",
          "| m | metóda | t_req | α_m | hladina b15 N 690 | hladina mk30 N 690 | hladina garch N 690 | hladina celého trezoru b15 N 690 (hlavná mriežka) | sila PF 1,42 | sila PF 1,22 |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for m in M_GRID:
        for meth, lab in (("bez korekcie", "none"), ("Bonferroni (= Holm = BH)", f"bonf{m}"),
                          ("BY (produkcia pri tomto m)", f"by{m}")):
            if (lab == "none") != (m == 1):        # pri m = 1 sú všetky tri prahy totožné (1,96)
                continue
            some = next(iter(null.values()))
            tq = some["thresholds"][lab]
            a_m = float(stats.norm.sf(tq))
            cells = []
            for fk in ("b15", "mk30", "garch"):
                c = null.get((fk, 690, 36))
                if not c:
                    cells.append("—")
                    continue
                k = c["exact"][lab]["prod"]
                mark = "" if a_m * c["size"] >= 16 else " ‡"
                cells.append(f"{k / c['size']:.2e}{mark}")
            a0 = arr[("b15", 1.00, 690, 36)]
            k0 = int(crit(a0, f, tq, "full").sum())
            pw = [f"{k0 / len(a0):.2e}" + ("" if a_m * len(a0) >= 16 else " ‡")]
            for pf in (1.42, 1.22):
                a = arr[("b15", pf, 690, 36)]
                pw.append(pct(crit(a, f, tq, "full").mean()))
            L.append(f"| {m} | {meth} | {tq:.3f} | {a_m:.1e} | " + " | ".join(cells) + " | " + " | ".join(pw) + " |")
    L.append("")

    # H1c — rozdiely rodín proti b15 (celý trezor, PF ≥ 1,20, D 36)
    comps = [(fk, pf, n) for fk in e1.FAM_ORDER[1:] for pf in (1.20, 1.22, 1.30, 1.42, 1.50) for n in e1.N_GRID
             if not (fk == "b033" and n < 250)]                  # nedostatočná vzorka sa neinterpretuje (§ 7)
    z = stats.norm.isf(0.025 / len(comps))
    hits = []
    for fk, pf, n in comps:
        a, b = arr[(fk, pf, n, 36)], arr[("b15", pf, n, 36)]
        pa, pb = crit(a, f, a[:, f["t_req"]] - 0.3 * (a[:, f["skew"]] < -1), "full"), \
            crit(b, f, b[:, f["t_req"]] - 0.3 * (b[:, f["skew"]] < -1), "full")
        d, lo, hi = newcombe_indep(int(pa.sum()), len(pa), int(pb.sum()), len(pb), z)
        if lo > 0.10 or hi < -0.10:
            hits.append((fk, pf, n, d, lo, hi))
    L += ["## H1c — rodiny proti b15 (celý trezor, PF ≥ 1,20, D 36)", "",
          f"{len(comps)} porovnaní, Newcombov CI simultánny (Bonferroni). H1c platí, ak CI aspoň jedného porovnania "
          f"leží celý mimo ±10 b. b. Takých porovnaní: **{len(hits)}**.", "",
          "| rodina | PF | N | rozdiel (simultánny CI) |", "|---|---|---|---|"]
    L += [f"| {fk} | {pf:.2f} | {n} | {100 * d:+.1f} ({100 * lo:+.1f} až {100 * hi:+.1f}) |"
          for fk, pf, n, d, lo, hi in sorted(hits, key=lambda h: -abs(h[3]))[:30]]
    L.append("")

    # H1f — dôvody zamietnutí
    L += ["## H1f — dôvody zamietnutí (D 36, všetky N, produkčný prah)", "",
          "| rodina | chýbajúca výhoda (PF ≤ 1,00) | slabá (1,00–1,10) | nedostatok dôkazov (PF ≥ 1,10, t < t_req) | iné (PF ≥ 1,10, t OK) |",
          "|---|---|---|---|---|"]
    for fk in e1.FAM_ORDER:
        cnt = defaultdict(int)
        for pf in e1.PF_GRID:
            for n in e1.N_GRID:
                a = arr[(fk, pf, n, 36)]
                rej = a[:, f["pass"]] < 0.5
                okt = a[:, f["t"]] >= a[:, f["t_req"]] - 1e-9
                if pf <= 1.00:
                    cnt["none"] += int(rej.sum())
                elif pf < 1.10:
                    cnt["weak"] += int(rej.sum())
                else:
                    cnt["evid"] += int((rej & ~okt).sum())
                    cnt["other"] += int((rej & okt).sum())
        L.append(f"| {fk} | {cnt['none']} | {cnt['weak']} | {cnt['evid']} | {cnt['other']} |")
    L.append("")

    # kontrola generátora: ρ₁, n_eff / n a realizovaný PF (D 36, N 3 000)
    L += ["## Kontrola generátora (N 3 000, D 36)", "", "| rodina | PF | medián realizovaného PF | ρ₁ (priemer) | n_eff / n (priemer) |",
          "|---|---|---|---|---|"]
    for fk in e1.FAM_ORDER:
        for pf in (1.00, 1.22, 1.42):
            a = arr[(fk, pf, 3000, 36)]
            L.append(f"| {fk} | {pf:.2f} | {np.median(a[:, f['pf']]):.3f} | {np.nanmean(a[:, f['rho1']]):.3f} | "
                     f"{np.mean(a[:, f['n_eff']]) / 3000:.2f} |")
    L += ["", "Ciele: mk10 ρ₁ 0,1 a n_eff / n ≈ 0,60, mk30 0,3 a ≈ 0,33; realizovaný PF pri N 3 000 blízko populačného.", ""]

    # prázdne mesiace a šikmosť v E1-N
    L += ["## Prázdne mesiace a šikmosť (E1-N)", "", "| rodina | N | D | podiel prázdnych mesiacov | podiel šikmosti < −1 |",
          "|---|---|---|---|---|"]
    for (fk, n, D), c in sorted(null.items(), key=lambda kv: (e1.FAM_ORDER.index(kv[0][0]), kv[0][2], kv[0][1])):
        L.append(f"| {fk} | {n} | {D} | {pct(c['empty'] / c['size'])} % | {pct(c['skew_bad'] / c['size'])} % |")
    L.append("")
    if errors:
        L += ["## Chyby", ""] + [f"- {r.get('key')}: {r.get('error')}" for r in errors[:20]]
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    for c in CELLS:
        c["ci"] = clopper_pearson(c["k"], c["size"])
    OUT.with_name("12_E1_cells.json").write_text(json.dumps(CELLS, indent=0), encoding="utf-8")
    print(f"zapísané {OUT}")


if __name__ == "__main__":
    main()
