"""Analýza E5 (metodika 41_METODIKA_E5.md): filtre degradácie z uložených obchodov kandidáta.

    .venv/bin/python 43_e5_report.py vyber        # sady vývoj + výber → 43_E5_VYBER_report.md, 44_E5_VYBER.json
    .venv/bin/python 43_e5_report.py potvrdenie   # sada potvrdenie + commitnutý 44_E5_VYBER.json → 45_E5_POTVRDENIE_report.md

Fáza `vyber`: prahy každého filtra sa kalibrujú na **vývojovej** sade (kvantil štatistiky na stabilných svetoch PF 1,50
— pri N 750 PF 1,75 — s kandidátom, primárne 5 % falošných poplachov, diagnosticky 1 / 2,5 / 10 %), metriky a výber
podľa vopred určeného pravidla na **výberovej** sade (Bonferroni cez 19 variantov). Výber sa zapíše do 44_E5_VYBER.json
(prahy, víťaz, náhradník) a commitne pred spustením stage `e5c`. Fáza `potvrdenie` len prečíta zafixovaný výber
a vyhodnotí ho raz na potvrdzovacej sade s individuálnymi 95 % intervalmi. Signál filtra nikdy nepoužije obdobie po
trezore — to slúži len na pravdu (PF_post) a realizovaný výsledok po B.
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

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tester.calibration import e5  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

SEL = HERE / "44_E5_VYBER.json"
FA = 0.05
FA_DIAG = (0.01, 0.025, 0.05, 0.10)
N_VAR = 19                             # 18 jednoduchých variantov + kombinácia F11
PROCS = 6                              # procesy analýzy (len čítanie riadkov, výsledok nezávisí od počtu)
CHECK_EVERY = 50                       # sekvenčné filtre: kontrolný bod každých 50 obchodov B (od 100)
CALIB = {1000: ("stable_pf1.50", 1000), 2000: ("stable_pf1.50", 2000), 3000: ("stable_pf1.50", 3000),
         750: ("stable_pf1.75", 750)}
#: poradie zložitosti pre remízu (jednoduchší vyhráva)
COMPLEXITY = ("F1", "F3", "F2", "F10", "F9", "F4", "F5", "F7", "F6", "F8", "F11")
SEQUENTIAL = ("F2", "F3", "F5", "F7", "F8")


# ---------------------------------------------------------------- štatistiky (vysoká hodnota = degradácia)

def nw_var(x: np.ndarray) -> float:
    """Dlhodobý rozptyl Newey–West (produkčné pravidlo šírky ⌊4(n/100)^{2/9}⌋)."""
    n = len(x)
    if n < 3:
        return float("nan")
    e = x - x.mean()
    lag = int(math.floor(4 * (n / 100) ** (2 / 9)))
    s = float(e @ e) / n
    for k in range(1, lag + 1):
        s += 2 * (1 - k / (lag + 1)) * float(e[k:] @ e[:-k]) / n
    return max(s, 1e-12)


def t_mean(x: np.ndarray) -> float:
    return float(x.mean() / math.sqrt(nw_var(x) / len(x))) if len(x) >= 10 else 0.0


def t_weighted(x: np.ndarray, w: np.ndarray) -> float:
    if len(x) < 10:
        return 0.0
    m = float((w * x).sum() / w.sum())
    se = math.sqrt(nw_var(x) * float((w ** 2).sum()) / float(w.sum()) ** 2)
    return m / se


def rolling_min_pf(x: np.ndarray, win: int) -> float:
    if len(x) < win:
        return float("nan")
    pos = np.concatenate([[0.0], np.cumsum(np.maximum(x, 0))])
    neg = np.concatenate([[0.0], np.cumsum(np.maximum(-x, 0))])
    g = pos[win:] - pos[:-win]
    lo = neg[win:] - neg[:-win]
    pf = np.where(lo > 0, g / np.where(lo > 0, lo, 1), 10.0)
    return float(pf.min())


def sup_f(x: np.ndarray) -> tuple[float, float]:
    """sup-F zlomu priemeru (orezanie 15 %) a priemer po zlome pri maxime."""
    n = len(x)
    if n < 40:
        return 0.0, 0.0
    cs = np.concatenate([[0.0], np.cumsum(x)])
    cs2 = float((x ** 2).sum())
    ks = np.arange(int(0.15 * n), int(0.85 * n))
    m1 = cs[ks] / ks
    m2 = (cs[-1] - cs[ks]) / (n - ks)
    ssr1 = cs2 - ks * m1 ** 2 - (n - ks) * m2 ** 2
    ssr0 = cs2 - n * (cs[-1] / n) ** 2
    f = (ssr0 - ssr1) / np.maximum(ssr1 / (n - 2), 1e-12)
    i = int(np.argmax(f))
    return float(f[i]), float(m2[i])


def cusum(xb: np.ndarray, mu0: float, drift: float) -> np.ndarray:
    """Page CUSUM poklesu: S_t = max(0, S_{t−1} + (μ₀ − x_t) − k), k = drift · |μ₀|; vráti priebeh S."""
    k = drift * abs(mu0)
    s, out = 0.0, np.empty(len(xb))
    for i, v in enumerate(xb):
        s = max(0.0, s + (mu0 - v) - k)
        out[i] = s
    return out


def bocpd_pneg(x: np.ndarray, lam: float) -> np.ndarray:
    """BOCPD (Adams–MacKay 2007), normálny-gama model na štandardizovaných R; pre každý čas P(priemer aktuálneho
    režimu ≤ 0) zmiešaná cez posteriór dĺžky behu. Hazard 1/λ, apriórne μ₀ 0, κ₀ 1, α₀ 1, β₀ 1."""
    from scipy import stats

    n = len(x)
    out = np.empty(n)
    mu = np.array([0.0])
    ka = np.array([1.0])
    al = np.array([1.0])
    be = np.array([1.0])
    r = np.array([1.0])
    h = 1.0 / lam
    for t in range(n):
        v = x[t]
        scale = np.sqrt(be * (ka + 1) / (al * ka))
        pred = stats.t.pdf((v - mu) / scale, 2 * al) / scale
        grow = r * pred * (1 - h)
        cp = float((r * pred * h).sum())
        r = np.concatenate([[cp], grow])
        r /= r.sum()
        mu_n = (ka * mu + v) / (ka + 1)
        be_n = be + ka * (v - mu) ** 2 / (2 * (ka + 1))
        mu = np.concatenate([[0.0], mu_n])
        ka = np.concatenate([[1.0], ka + 1])
        al = np.concatenate([[1.0], al + 0.5])
        be = np.concatenate([[1.0], be_n])
        if len(r) > 400:                       # orezanie málo pravdepodobných dĺžok behu
            keep = np.argsort(r)[-400:]
            keep.sort()
            r, mu, ka, al, be = r[keep] / r[keep].sum(), mu[keep], ka[keep], al[keep], be[keep]
        sd = np.sqrt(be / (al * ka))
        out[t] = float((r * stats.t.cdf(-mu / sd, 2 * al)).sum())
    return out


def stats_of(xl: np.ndarray, xb: np.ndarray) -> dict[str, float]:
    """Koncová štatistika všetkých 18 jednoduchých variantov (vysoká = degradácia) z obchodov L a B (bez obdobia po B)."""
    nb = len(xb)
    out: dict[str, float] = {}
    for p in (10, 20, 30, 50):
        out[f"F1_{p}"] = -t_mean(xb[int(nb * (1 - p / 100)):])
    for wv in (100, 200):
        mpf = rolling_min_pf(xb, wv)
        out[f"F2_{wv}"] = -mpf if math.isfinite(mpf) else -10.0
        out[f"F3_{wv}"] = -t_mean(xb[-wv:])
    out["F4"] = -t_weighted(xb, np.arange(1, nb + 1, dtype=float))
    for hv in (50, 150):
        out[f"F5_{hv}"] = -t_weighted(xb, 0.5 ** ((nb - 1 - np.arange(nb)) / hv))
    f, m_after = sup_f(np.concatenate([xl, xb]))
    out["F6"] = f if m_after <= 0 else 0.0
    mu0 = float(xl.mean()) if len(xl) else 0.0
    for dv in (0.5, 0.25):
        out[f"F7_{dv}"] = float(cusum(xb, mu0, dv).max()) if nb else 0.0
    sd = float(xl.std()) or 1.0
    for lv in (300, 1000):
        out[f"F8_{lv}"] = float(bocpd_pneg(xb / sd, lv)[-1]) if nb else 0.0
    out["F9"] = -t_slope(xb)
    h = nb // 2
    out["F10"] = t_diff(xb[:h], xb[h:])
    return out


def t_slope(x: np.ndarray) -> float:
    """t sklonu OLS regresie R na poradí obchodu; HAC rozptyl rezíduí (pri nekorelovaných rezíduách presná OLS chyba)."""
    n = len(x)
    if n < 10:
        return 0.0
    i = np.arange(n, dtype=float)
    i -= i.mean()
    b = float(i @ (x - x.mean()) / (i @ i))
    res = x - x.mean() - b * i
    return b / math.sqrt(nw_var(res) / float(i @ i))


def t_diff(a: np.ndarray, b: np.ndarray) -> float:
    if len(a) < 10 or len(b) < 10:
        return 0.0
    return float((a.mean() - b.mean()) / math.sqrt(nw_var(a) / len(a) + nw_var(b) / len(b)))


def seq_stats(xl: np.ndarray, xb: np.ndarray, days: np.ndarray) -> dict[str, list[tuple[int, int, float]]]:
    """Sekvenčné filtre: štatistika v kontrolných bodoch (každých 50 obchodov B od 100 a posledný obchod B);
    (počet obchodov B, deň posledného z nich, hodnota). Bod t vidí len prvých t obchodov B."""
    out: dict[str, list[tuple[int, int, float]]] = defaultdict(list)
    nb = len(xb)
    mu0 = float(xl.mean()) if len(xl) else 0.0
    sd = float(xl.std()) or 1.0
    cs = {dv: cusum(xb, mu0, dv) for dv in (0.5, 0.25)}
    bp = {lv: bocpd_pneg(xb / sd, lv) for lv in (300, 1000)}
    pts = list(range(100, nb + 1, CHECK_EVERY))
    if nb >= 100 and pts[-1] != nb:
        pts.append(nb)
    for t in pts:
        pre = xb[:t]
        d = int(days[t - 1])
        for wv in (100, 200):
            mpf = rolling_min_pf(pre, wv)
            out[f"F2_{wv}"].append((t, d, -mpf if math.isfinite(mpf) else -10.0))
            out[f"F3_{wv}"].append((t, d, -t_mean(pre[-wv:])))
        for hv in (50, 150):
            out[f"F5_{hv}"].append((t, d, -t_weighted(pre, 0.5 ** ((t - 1 - np.arange(t)) / hv))))
        for dv in (0.5, 0.25):
            out[f"F7_{dv}"].append((t, d, float(cs[dv][:t].max())))
        for lv in (300, 1000):
            out[f"F8_{lv}"].append((t, d, float(bp[lv][t - 1])))
    return out


VARIANTS = ("F1_10", "F1_20", "F1_30", "F1_50", "F2_100", "F2_200", "F3_100", "F3_200", "F4", "F5_50", "F5_150", "F6",
            "F7_0.5", "F7_0.25", "F8_300", "F8_1000", "F9", "F10")
ALL = (*VARIANTS, "F11")                # F11 = F1_50 ∧ F7_0.25 (kalibrovaná spolu)


# ---------------------------------------------------------------- načítanie

def max_dd(x: np.ndarray) -> float:
    eq = np.cumsum(x)
    return float((np.maximum.accumulate(eq) - eq).max()) if len(x) else 0.0


def prepare(r: dict[str, Any]) -> dict[str, Any]:
    """Rozhodnutia krokov (17_e2_report.decisions) + štatistiky filtrov z uložených obchodov (L a B, nikdy po B)."""
    d = rep.decisions(r)
    d.update(set=r["set"], group=r["group"], regime=r["regime"], level=r["level"], n=r["n_target"], pf=r["pf_target"],
             onset=r["onset"], cell=r["cell"])
    tr = r.get("trades")
    if d["has"] and tr:
        xl = np.array(tr["L"]["p"], dtype=float) / 10.0
        xb = np.array(tr["B"]["p"], dtype=float) / 10.0
        db = np.array(tr["B"]["d"])
        d["S"] = stats_of(xl, xb)
        d["seq"] = seq_stats(xl, xb, db)
        d["onset_day"] = r.get("onset_day")
        d["b_days"] = r.get("b_days")
        d["nb"] = len(xb)
        d["nb_before"] = int((db < (r.get("onset_day") or 0)).sum())
        d["dd"] = max_dd(xb)
    return d


def analysis_sha() -> dict[str, str]:
    """sha metodiky a kódu analýzy — potvrdenie musí bežať s tými istými ako výber (mimo odtlačku tester/)."""
    import hashlib

    return {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest()
            for f in ("41_METODIKA_E5.md", "43_e5_report.py", "17_e2_report.py")}


def run_gate(meta: dict[str, Any], rows: list[dict[str, Any]], sets: tuple[str, ...]) -> list[str]:
    """Úplnosť a izolácia behu (41 § 9): presne plán stage, jeden kód, izolácia, bez prerušenia a chýb."""
    want = {j["key"] for j in e5.plan(sets)}
    probs = []
    if meta["keys"] != want:
        probs.append(f"riadky nesedia s plánom ({len(meta['keys'] & want)} z {len(want)}, navyše {len(meta['keys'] - want)})")
    if not meta["ends_ok"]:
        probs.append("izolácia (koncová meta bez isolation_ok)")
    if not meta.get("rows_code_ok"):
        probs.append("viac odtlačkov kódu")
    if meta.get("interrupted_last"):
        probs.append("posledný segment prerušený")
    if meta["errors"]:
        probs.append(f"{meta['errors']} chýb")
    if len({json.dumps(i, sort_keys=True) for i in meta["inputs_all"]}) != 1:
        probs.append("vstupy sa medzi segmentmi líšia")
    return probs


def load(stage: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    rep.WORK = Path(CALIBRATION_WORK) / stage
    rows, meta = rep.load()
    ends = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(rep.WORK.glob("meta-*-end.json"))]
    meta["inputs_all"] = [{Path(k).name: v for k, v in (m.get("inputs") or {}).items()} for m in ends]
    meta["inputs"] = meta["inputs_all"][-1] if ends else {}
    meta["commit"] = ends[-1].get("commit") if ends else None
    meta["keys"] = {r["key"] for r in rows}
    # tvrdé prerušenie (kill, výpadok) nechá štartovú meta bez koncovej: je to prerušenie, nie porušenie izolácie —
    # pokračovanie cmd_run povolí len s tým istým kódom a vstupmi a každý riadok nesie odtlačok (41 § 9)
    meta["ends_ok"] = bool(ends) and all(m.get("isolation_ok") for m in ends)
    meta["orphan_starts"] = len([p for p in rep.WORK.glob("meta-*.json") if not p.name.endswith("-end.json")]) - len(ends)
    meta["errors"] = sum("error" in r for r in rows)
    import gc
    import multiprocessing as mp

    ok = sorted((r for r in rows if "error" not in r), key=lambda r: r["key"])    # poradie nezávislé od behu
    del rows
    gc.collect()
    gc.freeze()                                           # deti fork nekopírujú stránky zdedených objektov
    with mp.get_context("fork").Pool(PROCS) as pool:      # štatistiky filtrov po riadkoch (BOCPD je pomalší)
        out = pool.map(prepare, ok, chunksize=20)
    gc.unfreeze()
    del ok
    by_cell: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for d in out:
        by_cell[(d["set"], d["cell"])].append(d)
    for ds in by_cell.values():             # prirodzený drawdown: horný kvartil realizovaného DD v B v rámci bunky
        dd = [d["dd"] for d in ds if "S" in d]
        q = float(np.quantile(dd, 0.75)) if dd else math.inf
        for d in ds:
            d["dd_top"] = "S" in d and d["dd"] >= q
    return out, meta


# ---------------------------------------------------------------- kalibrácia

def seq_max(d: dict[str, Any], v: str) -> float:
    return max((x[2] for x in d["seq"][v]), default=-1e9)


def is_seq(v: str) -> bool:
    return v.split("_")[0] in SEQUENTIAL


def calibrate(dev: list[dict[str, Any]], fa: float) -> dict[str, dict[str, Any]]:
    """Prahy pre každé N z kalibračnej bunky vývojovej sady (stabilná výhoda, svety s kandidátom):
    * jednorazový filter: (1 − fa) kvantil koncovej štatistiky;
    * sekvenčný filter: (1 − fa) kvantil maxima štatistiky cez kontrolné body B → P(≥ 1 poplach počas B) = fa;
    * F11: najmenšia spoločná kvantilová hladina oboch zložiek s P(obe) ≤ fa."""
    thr: dict[str, dict[str, Any]] = {}
    for n, (reg, nn) in CALIB.items():
        ds = [d for d in dev if d["regime"] == reg and d["n"] == nn and "S" in d]
        if not ds:
            continue
        th: dict[str, Any] = {"_n_calib": len(ds)}
        for v in VARIANTS:
            s = np.array([seq_max(d, v) if is_seq(v) else d["S"][v] for d in ds])
            th[v] = float(np.quantile(s, 1 - fa, method="higher"))
        a = np.array([d["S"]["F1_50"] for d in ds])
        b = np.array([d["S"]["F7_0.25"] for d in ds])
        best = (float(a.max()), float(b.max()))
        for q in np.linspace(0.5, 1.0, 501):
            ta, tb = np.quantile(a, q, method="higher"), np.quantile(b, q, method="higher")
            if ((a > ta) & (b > tb)).mean() <= fa:
                best = (float(ta), float(tb))
                break
        th["F11"] = list(best)
        thr[str(n)] = th
    return thr


def alarm(d: dict[str, Any], v: str, thr: dict[str, dict[str, Any]]) -> bool:
    """Poplach filtra (stratégia s poplachom smernicou neprejde). Svet bez kandidáta nemá poplach."""
    if "S" not in d:
        return False
    th = thr[str(d["n"])]
    if v == "F11":
        ta, tb = th["F11"]
        return d["S"]["F1_50"] > ta and d["S"]["F7_0.25"] > tb
    return (seq_max(d, v) if is_seq(v) else d["S"][v]) > th[v]


# ---------------------------------------------------------------- metriky

BASES = {"A": "prod", "C": "k8diag", "E": "nowf"}      # B, D, F = to isté ∧ bez poplachu filtra


def frac(xs: Any) -> tuple[int, int]:
    xs = list(xs)
    return int(sum(bool(x) for x in xs)), len(xs)


def ci(k: int, n: int, alpha: float = 0.05) -> str:
    return rep.ci_s(k, n, alpha, d=1)


def dead(d: dict[str, Any]) -> bool:
    """Zanikajúca výhoda kandidáta: populačný PF po trezore ≤ 1,00 (pravda, len na hodnotenie)."""
    return d.get("pfEnd") is not None and d["pfEnd"] <= 1.0


def nest(ds: list[dict[str, Any]], base: str, al: dict[int, bool], alpha: float) -> dict[str, Any]:
    a = np.array([bool(d[base]) for d in ds], dtype=bool)
    b = np.array([bool(d[base]) and not al[id(d)] for d in ds], dtype=bool)
    dd, lo, hi = rep.nested(a, b, alpha)
    return {"base": frac(a), "filt": frac(b), "d": dd, "lo": lo, "hi": hi}


def metrics(ds: list[dict[str, Any]], v: str, thr: dict[str, dict[str, Any]], alpha: float) -> dict[str, Any]:
    """Metriky jedného variantu (41 § 6): nepodmienené (svety s kandidátom), medzi kandidátmi, ktorí prešli ostatnými
    krokmi procesu, a kumulatívne pre celý proces (A → B, C → D, E → F) — všetko na tých istých svetoch."""
    al = {id(d): alarm(d, v, thr) for d in ds}
    cand = [d for d in ds if "S" in d]
    stab = [d for d in cand if d["group"] == "stabilna"]
    dip = [d for d in cand if d["group"] == "docasna"]
    late = [d for d in cand if d["group"] == "neskora" and d["n"] in (1000, 3000)]    # § 7: bez referenčnej N 2 000
    late_ref = [d for d in cand if d["group"] == "neskora" and d["n"] == 2000 and dead(d)]
    late_dead = [d for d in late if dead(d)]
    early = [d for d in cand if d["group"] == "skora"]
    m: dict[str, Any] = {
        "fa": frac(al[id(d)] for d in stab),
        "fa_pf": {f"{pf:.2f}|{n}": frac(al[id(d)] for d in stab if d["pf"] == pf and d["n"] == n)
                  for pf, n in sorted({(d["pf"], d["n"]) for d in stab})},
        "fa_truth": {"pfEnd>1": frac(al[id(d)] for d in stab if not dead(d)),
                     "pfEnd<=1": frac(al[id(d)] for d in stab if dead(d))},
        "detect_ref2000": frac(al[id(d)] for d in late_ref),
        "fa_dd": frac(al[id(d)] for d in stab if d["dd_top"]),
        "dip": frac(al[id(d)] for d in dip),
        "detect": frac(al[id(d)] for d in late_dead),
        "detect_n": {str(n): frac(al[id(d)] for d in late_dead if d["n"] == n) for n in sorted({d["n"] for d in late_dead})},
        "detect_reg": {f"{r}|{t:.2f}": frac(al[id(d)] for d in late_dead if d["regime"] == r and d["level"] == t)
                       for r, t in sorted({(d["regime"], d["level"]) for d in late_dead})},
        "by_onset": {on: frac(al[id(d)] for d in late_dead if d["onset"] == on) for on in ("inside", "trans")},
        "early_alarm": frac(al[id(d)] for d in early),
    }
    for lab, base in BASES.items():
        m[f"m3_{lab}"] = nest(late_dead, base, al, alpha)
        m[f"m3n_{lab}"] = {str(n): nest([d for d in late_dead if d["n"] == n], base, al, alpha)
                          for n in sorted({d["n"] for d in late_dead})}
        m[f"cond_detect_{lab}"] = frac(al[id(d)] for d in late_dead if d[base])
        k, n = m[f"cond_detect_{lab}"]
        m[f"cond_detect_lo_{lab}"] = rep.cp(k, n, alpha)[0] if n else None
        m[f"cond_fa_{lab}"] = frac(al[id(d)] for d in stab if d[base])
        for pf in (1.30, 1.50, 1.75):
            sub = [d for d in stab if d["pf"] == pf and d["n"] in (1000, 3000)]
            m[f"loss_{lab}_{pf:.2f}"] = nest(sub, base, al, alpha)
            for n in (1000, 3000):
                m[f"loss_{lab}_{pf:.2f}_{n}"] = nest([d for d in sub if d["n"] == n], base, al, alpha)
        for pf, n in ((1.50, 2000), (1.75, 750)):
            m[f"loss_{lab}_{pf:.2f}_{n}"] = nest([d for d in stab if d["pf"] == pf and d["n"] == n], base, al, alpha)
        m[f"loss_dd_{lab}"] = nest([d for d in stab if d["dd_top"] and d["pf"] in (1.50, 1.75)
                                     and d["n"] in (1000, 3000)], base, al, alpha)
        m[f"dip_loss_{lab}"] = nest(dip, base, al, alpha)
        m[f"early_{lab}"] = nest([d for d in early if d.get("pfB") is not None and d["pfB"] <= 1.0], base, al, alpha)
        appr = [d for d in cand if d[base]]
        m[f"post_{lab}"] = {
            "bez": rep.med([d["pfEnd"] for d in appr]), "s": rep.med([d["pfEnd"] for d in appr if not al[id(d)]]),
            "real_bez": rep.med([d["real"].get("post") for d in appr]),
            "real_s": rep.med([d["real"].get("post") for d in appr if not al[id(d)]]),
            "dead_bez": frac(dead(d) for d in appr), "dead_s": frac(dead(d) for d in appr if not al[id(d)]),
            "n_bez": len(appr), "n_s": sum(not al[id(d)] for d in appr)}
    return m


def detection_times(ds: list[dict[str, Any]], v: str, thr: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Prvý poplach po nástupe degradácie (zanikajúca výhoda, neskorá strata): obchody B od nástupu a dni od nástupu.
    Sekvenčný filter: prvý kontrolný bod nad prahom; jednorazový: koniec B (rozhoduje raz)."""
    tr, dy, miss, pre = [], [], 0, 0
    for d in ds:
        if "S" not in d or d["group"] != "neskora" or not dead(d) or d.get("onset_day") is None:
            continue
        on = d["onset_day"]
        if is_seq(v):
            th = thr[str(d["n"])][v]
            hit = next((p for p in d["seq"][v] if p[2] > th), None)
            if hit is None:
                miss += 1
                continue
            t, day = hit[0], hit[1]
        else:
            if not alarm(d, v, thr):
                miss += 1
                continue
            t, day = d["nb"], d["b_days"][1]
        if day < on:                       # poplach pred nástupom: zvlášť, nie do časov detekcie
            pre += 1
            continue
        tr.append(t - d["nb_before"])
        dy.append(day - on)
    q = (lambda x, p: round(float(np.percentile(x, p))) if x else None)
    return {"hit": len(tr), "missed": miss, "pre_onset": pre,
            "trades_med": q(tr, 50), "trades_p90": q(tr, 90), "days_med": q(dy, 50), "days_p90": q(dy, 90)}


def admissible(m: dict[str, Any]) -> tuple[bool, list[str]]:
    """Prípustnosť (41 § 7); intervaly v `m` už nesú hladinu výberu (Bonferroni 0,05/19)."""
    why = []
    evaluable = 0
    for lab in ("A", "C"):
        x = m[f"m3_{lab}"]
        base = x["base"][0]
        if base < MIN_BASE:
            continue
        evaluable += 1
        k, n = m[f"cond_detect_{lab}"]          # = podiel odobratých schválení zanikajúcej výhody (zníženie M3)
        lo = m[f"cond_detect_lo_{lab}"]
        if not (lo is not None and lo >= 0.5):
            why.append(f"M3 {lab}: zníženie {k}/{n} = {rep.pct(k / n)} %, dolná CP {rep.pct(lo)} % < 50 %")
    if not evaluable:
        why.append(f"M3: produkcia ani K8 · diag nemajú ≥ {MIN_BASE} schválení zanikajúcej výhody")
    for lab in ("A", "C"):
        for pf in ("1.50", "1.75"):
            if m[f"loss_{lab}_{pf}"]["hi"] > 0.05:
                why.append(f"strata sily {lab} PF {pf}: horná {rep.pct(m[f'loss_{lab}_{pf}']['hi'])} %")
        if m[f"loss_dd_{lab}"]["hi"] > 0.10:
            why.append(f"strata pri prirodzenom drawdowne {lab}: horná {rep.pct(m[f'loss_dd_{lab}']['hi'])} %")
        if m[f"dip_loss_{lab}"]["hi"] > 0.10:
            why.append(f"dočasné oslabenie {lab}: horná {rep.pct(m[f'dip_loss_{lab}']['hi'])} %")
    return not why, why


def choose(res: dict[str, dict[str, Any]], ok: list[str]) -> tuple[str | None, str | None]:
    """Víťaz: najväčšie absolútne zníženie M3 pri K8 · diag (C → D); remíza = do 1 b. b. od najlepšieho → menšia strata
    sily C pri PF 1,50 → jednoduchší filter (COMPLEXITY). Náhradník: najlepší prípustný z inej rodiny."""
    def pick(cands: list[str]) -> str | None:
        if not cands:
            return None
        top = max(res[v]["m3_C"]["d"] for v in cands)
        tied = [v for v in cands if res[v]["m3_C"]["d"] >= top - 0.01]
        return min(tied, key=lambda v: (res[v]["loss_C_1.50"]["d"], COMPLEXITY.index(v.split("_")[0]), ALL.index(v)))

    w = pick(ok)
    r = pick([v for v in ok if w and not (family(v) & family(w))])
    return w, r


MIN_BASE = 10
Z99 = 2.5758293035489004
BOOT = 2000


def family(v: str) -> set[str]:
    """Rodina variantu; F11 patrí do F1 aj F7 (náhradník musí byť z inej rodiny)."""
    return {"F1", "F7"} if v == "F11" else {v.split("_")[0]}


def pp(x: dict[str, Any]) -> str:
    return f"{rep.pct(x['d'])} ({rep.pct(x['lo'])} až {rep.pct(x['hi'])})"


def table(w: Callable[[str], None], ds: list[dict[str, Any]], thr: dict[str, dict[str, Any]], alpha: float,
          variants: tuple[str, ...]) -> dict[str, Any]:
    res = {v: metrics(ds, v, thr, alpha) for v in variants}
    w("### a) Chyby filtra bez ohľadu na ostatné kroky (svety s kandidátom kroku 4)")
    w("")
    w("| filter | falošný poplach, stabilná | pri prirodzenom drawdowne | dočasné oslabenie: zamietnutie | zánik: zachytenie | "
      "N 1 000 / 3 000 | nástup vnútri B / na začiatku B | raná strata: poplach |")
    w("|---|---|---|---|---|---|---|---|")
    for v, m in res.items():
        dn = m["detect_n"]
        w(f"| {v} | {ci(*m['fa'], alpha)} | {ci(*m['fa_dd'], alpha)} | {ci(*m['dip'], alpha)} | {ci(*m['detect'], alpha)} | "
          f"{ci(*dn.get('1000', (0, 0)), alpha)} / {ci(*dn.get('3000', (0, 0)), alpha)} | "
          f"{ci(*m['by_onset']['inside'], alpha)} / {ci(*m['by_onset']['trans'], alpha)} | {ci(*m['early_alarm'], alpha)} |")
    w("")
    w("### b) Chyby medzi kandidátmi, ktorí prešli ostatnými krokmi (🟡 bez filtra)")
    w("")
    w("| filter | poplach pri stabilnej, 🟡 A / C | zachytenie zániku, 🟡 A / C / E |")
    w("|---|---|---|")
    for v, m in res.items():
        w(f"| {v} | {ci(*m['cond_fa_A'], alpha)} / {ci(*m['cond_fa_C'], alpha)} | {ci(*m['cond_detect_A'], alpha)} / "
          f"{ci(*m['cond_detect_C'], alpha)} / {ci(*m['cond_detect_E'], alpha)} |")
    w("")
    w("### c) Celý proces (párovo, absolútne b. b.; Δ = bez filtra − s filtrom)")
    w("")
    w("| filter | M3 A → B | M3 C → D | M3 E → F (výskumné) | strata sily A: PF 1,30 / 1,50 / 1,75 | strata sily C: PF 1,30 / 1,50 / 1,75 | "
      "strata pri drawdowne A / C | dočasné oslabenie: strata A / C |")
    w("|---|---|---|---|---|---|---|---|")
    for v, m in res.items():
        m3 = lambda lab: f"{m[f'm3_{lab}']['base'][0]} → {m[f'm3_{lab}']['filt'][0]} z {m[f'm3_{lab}']['base'][1]}; Δ {pp(m[f'm3_{lab}'])}"  # noqa: E731
        w(f"| {v} | {m3('A')} | {m3('C')} | {m3('E')} | "
          + " / ".join(pp(m[f"loss_A_{pf}"]) for pf in ("1.30", "1.50", "1.75")) + " | "
          + " / ".join(pp(m[f"loss_C_{pf}"]) for pf in ("1.30", "1.50", "1.75")) + " | "
          f"{pp(m['loss_dd_A'])} / {pp(m['loss_dd_C'])} | {pp(m['dip_loss_A'])} / {pp(m['dip_loss_C'])} |")
    w("")
    w("### d) Výhoda schválených po trezore (populačný a realizovaný PF po B, medián; podiel so zanikajúcou výhodou)")
    w("")
    w("| filter | A: populačný bez / s | A: realizovaný bez / s | A: zanikajúca bez / s | C: populačný bez / s | "
      "C: realizovaný bez / s | C: zanikajúca bez / s |")
    w("|---|---|---|---|---|---|---|")
    for v, m in res.items():
        cells = []
        for lab in ("A", "C"):
            p = m[f"post_{lab}"]
            cells += [f"{p['bez']} / {p['s']}", f"{p['real_bez']} / {p['real_s']}",
                      f"{ci(*p['dead_bez'], alpha)} / {ci(*p['dead_s'], alpha)}"]
        w(f"| {v} | " + " | ".join(cells) + " |")
    w("")
    return res


def combos(w: Callable[[str], None], ds: list[dict[str, Any]], thr: dict[str, dict[str, Any]], v: str) -> None:
    """Kombinácie A–F na tých istých svetoch: 🟡 a M3 podľa skupín; párové rozdiely D − A a B − A (Newcombe)."""
    al = {id(d): alarm(d, v, thr) for d in ds}
    proc = {"A": lambda d: d["prod"], "B": lambda d: d["prod"] and not al[id(d)], "C": lambda d: d["k8diag"],
            "D": lambda d: d["k8diag"] and not al[id(d)], "E": lambda d: d["nowf"],
            "F": lambda d: d["nowf"] and not al[id(d)]}
    groups = [("stabilná PF 1,50 (N 1 000 / 3 000)", lambda d: d["group"] == "stabilna" and d["pf"] == 1.50 and d["n"] in (1000, 3000)),
              ("stabilná PF 1,75 (N 1 000 / 3 000)", lambda d: d["group"] == "stabilna" and d["pf"] == 1.75 and d["n"] in (1000, 3000)),
              ("referenčný bod PF 1,50 / N 2 000", lambda d: d["regime"] == "stable_pf1.50" and d["n"] == 2000),
              ("referenčný bod PF 1,75 / N 750", lambda d: d["regime"] == "stable_pf1.75" and d["n"] == 750),
              ("dočasné oslabenie", lambda d: d["group"] == "docasna"),
              ("zanikajúca výhoda (neskorá strata, N 1 000 / 3 000)",
               lambda d: d["group"] == "neskora" and d["n"] in (1000, 3000) and dead(d)),
              ("zanikajúca výhoda (referenčná N 2 000)", lambda d: d["group"] == "neskora" and d["n"] == 2000 and dead(d))]
    w("| skupina (svetov) | " + " | ".join(proc) + " | D − A (95 %) | B − A |")
    w("|---|---|---|---|---|---|---|---|---|")
    for name, f in groups:
        sub = [d for d in ds if f(d)]
        if not sub:
            continue
        arrs = {k: np.array([bool(g(d)) for d in sub], dtype=bool) for k, g in proc.items()}
        da = rep.paired(arrs["D"], arrs["A"])
        ba = rep.paired(arrs["B"], arrs["A"])
        w(f"| {name} ({len(sub)}) | " + " | ".join(f"{rep.pct(a.mean())} %" for a in arrs.values())
          + f" | {rep.pct(da[0])} ({rep.pct(da[1])} až {rep.pct(da[2])}) | {rep.pct(ba[0])} ({rep.pct(ba[1])} až {rep.pct(ba[2])}) |")
    w("")
    w("Medián populačného PF po trezore schválených (všetky skupiny), rozdiel s filtrom − bez filtra, bootstrap svetov "
      f"(95 %, {BOOT} opakovaní):")
    w("")
    rng = np.random.default_rng(4_500_000 + 1)        # analytický bootstrap; nevytvára svety (seed len pre prevzorkovanie)
    cand = [d for d in ds if "S" in d and d.get("pfEnd") is not None]
    post = np.array([d["pfEnd"] for d in cand])
    alv = np.array([al[id(d)] for d in cand], dtype=bool)
    for lab, base in (("A", "prod"), ("C", "k8diag")):
        ap = np.array([bool(d[base]) for d in cand], dtype=bool)
        if ap.sum() < 2 or (ap & ~alv).sum() < 2:
            w(f"- {lab}: málo schválených")
            continue
        diff0 = float(np.median(post[ap & ~alv]) - np.median(post[ap]))
        bs = []
        for _ in range(BOOT):
            i = rng.integers(0, len(cand), len(cand))
            a1, a2 = ap[i], ap[i] & ~alv[i]
            if a1.sum() and a2.sum():
                bs.append(float(np.median(post[i][a2]) - np.median(post[i][a1])))
        lo, hi = np.quantile(bs, [0.025, 0.975])
        w(f"- {lab} → {'B' if lab == 'A' else 'D'}: {np.median(post[ap]):.3f} → {np.median(post[ap & ~alv]):.3f}, "
          f"rozdiel {diff0:+.3f} ({lo:+.3f} až {hi:+.3f})")
    w("")


def validity(w: Callable[[str], None], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Platnosť (41 § 9): 🟡 K8 · diag stabilnej PF 1,50 / N 1 000 proti bunke platnosti E3 (± 10 b. b.) a PF optima
    po B proti cieľu (tolerancia 0,02)."""
    out: dict[str, Any] = {}
    st = [d for d in rows if d["regime"] == "stable_pf1.50" and d["n"] == 1000]
    e3p = Path(CALIBRATION_WORK) / "e3" / "runs.jsonl"
    e3 = [json.loads(x) for x in e3p.read_text(encoding="utf-8").splitlines()
          if '"n_target": 1000' in x and '"pf_target": 1.5' in x] if e3p.exists() else []
    e3 = [rep.decisions(r) for r in e3 if r.get("part") == "A" and r.get("n_target") == 1000 and r.get("pf_target") == 1.5
          and "error" not in r]
    if st and e3:
        k1, n1 = sum(d["k8diag"] for d in st), len(st)
        k2, n2 = sum(d["k8diag"] for d in e3), len(e3)
        dd, lo, hi = rep.indep(k1, n1, k2, n2, Z99)
        ok = not ((lo > 0 or hi < 0) and abs(dd) >= 0.05)     # nezhoda: 99 % interval vylučuje 0 a |Δ| ≥ 5 b. b.
        out["k8_vs_e3"] = {"e5": [k1, n1], "e3": [k2, n2], "d": dd, "lo": lo, "hi": hi, "ok": ok}
        w(f"- 🟡 K8 · diag, stabilná PF 1,50 / N 1 000: E5 {ci(k1, n1)}, E3 {ci(k2, n2)}; rozdiel {pp({'d': dd, 'lo': lo, 'hi': hi})} b. b. "
          f"(99 %) → {'bez preukázanej nezhody' if ok else '**nezhoda**'}.")
    else:
        out["k8_vs_e3"] = None
        w("- 🟡 K8 · diag proti E3: **nehodnotiteľné** (chýbajú riadky E5 alebo E3).")
    bad = []
    for key in sorted({(d["regime"], d["level"], d["n"], d["pf"]) for d in rows}):
        reg, lvl, n, pf = key
        target = pf if lvl == 1.50 else lvl
        v = [d["optPost"] for d in rows if (d["regime"], d["level"], d["n"], d["pf"]) == key and d.get("optPost")]
        if v and abs(float(np.median(v)) - target) > 0.02:
            bad.append(f"{reg} T {lvl} N {n}: medián {np.median(v):.3f} (cieľ {target:.2f})")
    out["opt_post_bad"] = bad
    out["ok"] = bool(out.get("k8_vs_e3") and out["k8_vs_e3"]["ok"]) and not bad
    w(f"- PF optima po B (medián bunky) v tolerancii 0,02 od cieľa: {'áno vo všetkých bunkách' if not bad else 'NIE — ' + '; '.join(bad)}.")
    w("")
    return out


def phase_vyber() -> None:
    rows, meta = load("e5")
    dev = [d for d in rows if d["set"] == "vyvoj"]
    sel = [d for d in rows if d["set"] == "vyber"]
    L: list[str] = []
    w = L.append
    alpha = 0.05 / N_VAR
    w("# 43 — E5: kalibrácia a výber filtra degradácie (výstup 43_e5_report.py vyber)")
    w("")
    w(f"*Sady vývoj ({len(dev)} svetov) a výber ({len(sel)}); chýb {meta['errors']}; izolácia {meta['ends_ok']} (prerušených segmentov {meta['orphan_starts']}), "
      f"jeden odtlačok kódu {meta.get('rows_code_ok')}. Prahy z vývojovej sady, všetky čísla nižšie na výberovej sade; "
      f"intervaly CP s Bonferronim 0,05/{N_VAR}. A produkcia, B produkcia + filter, C K8 · diag, D K8 · diag + filter, "
      "E bez WF, F bez WF + filter (E a F len výskumné). M3 = 🟡 pri zanikajúcej výhode (populačný PF po trezore ≤ 1,00) "
      "na svetoch s neskorou stratou.*")
    w("")
    w("## 0. Platnosť")
    w("")
    val = validity(w, rows)
    gate = run_gate(meta, rows, ("vyvoj", "vyber"))
    if not val["ok"]:
        gate.append("platnosť (41 § 9) nesplnená")
    if gate:
        w("**Beh nie je platný na výber:** " + "; ".join(gate) + ". 44_E5_VYBER.json sa nezapíše, e5c sa nespustí.")
        w("")
    thr = {fa: calibrate(dev, fa) for fa in FA_DIAG}
    w("## 1. Hlavné porovnanie pri 5 % falošných poplachov")
    w("")
    res = table(w, sel, thr[FA], alpha, ALL)
    w("## 2. Čas do detekcie (zachytené svety so zanikajúcou výhodou; obchody B a dni od nástupu degradácie)")
    w("")
    w("| filter | zachytené po nástupe / všetky | poplach pred nástupom (mimo časov) | obchody od nástupu: medián / p90 | dni od nástupu: medián / p90 |")
    w("|---|---|---|---|---|")
    det = {}
    for v in ALL:
        x = det[v] = detection_times(sel, v, thr[FA])
        w(f"| {v}{' (sekvenčný)' if is_seq(v) else ''} | {x['hit']} / {x['hit'] + x['missed'] + x['pre_onset']} | {x['pre_onset']} | "
          f"{x['trades_med']} / {x['trades_p90']} | {x['days_med']} / {x['days_p90']} |")
    w("")
    w("## 3. Diagnostika iných hladín falošných poplachov (nepoužíva sa na výber)")
    w("")
    w("| filter | " + " | ".join(f"FA {rep.pct(f)} %: poplach stabilná / zachytenie / M3 C → D / strata C PF 1,50" for f in FA_DIAG) + " |")
    w("|---|" + "---|" * len(FA_DIAG))
    for v in ALL:
        cells = []
        for f in FA_DIAG:
            m = res[v] if f == FA else metrics(sel, v, thr[f], alpha)
            cells.append(f"{rep.pct(m['fa'][0] / max(m['fa'][1], 1))} / {rep.pct(m['detect'][0] / max(m['detect'][1], 1))} / "
                         f"{m['m3_C']['base'][0]} → {m['m3_C']['filt'][0]} / {rep.pct(m['loss_C_1.50']['d'])}")
        w(f"| {v} | " + " | ".join(cells) + " |")
    w("")
    adm = {v: admissible(m) for v, m in res.items()}
    ok = [v for v in ALL if adm[v][0]]
    winner, runner = choose(res, ok)
    w("## 4. Výber (pravidlá 41 § 7, Bonferroni 0,05/19)")
    w("")
    for v in ALL:
        a, why = adm[v]
        w(f"- {v}: {'**prípustný**' if a else 'neprípustný — ' + '; '.join(why)}")
    w("")
    if gate:
        winner = runner = None
        w("**Výber sa neurobil** — beh neplatný (pozri vyššie).")
    elif winner:
        w(f"**Víťaz:** {winner}; **náhradník (iná rodina):** {runner or '—'}. Kombinácie A–F pre víťaza:")
        w("")
        combos(w, sel, thr[FA], winner)
    else:
        w("**Žiadny filter nie je prípustný.** Podľa 41 § 7 sa potvrdzovacia sada (stage e5c) nespúšťa a jej seedy "
          "ostanú nepoužité; výsledkom je mapa chýb filtrov vyššie.")
    w("")
    if not gate:
        SEL.write_text(json.dumps({"winner": winner, "runner_up": runner, "fa": FA, "thresholds": thr[FA],
                                   "admissible": ok, "validity": val, "code": meta["codes"][0],
                                   "inputs": meta["inputs"], "commit": meta.get("commit"),
                                   "analysis_sha": analysis_sha()},
                                  indent=1, default=float), encoding="utf-8")
    (HERE / "43_E5_VYBER_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (HERE / "43_e5_vyber.json").write_text(json.dumps({"metrics": res, "detection": det,
                                                       "thresholds": {str(f): t for f, t in thr.items()}},
                                                      default=float, indent=1), encoding="utf-8")
    print(HERE / "43_E5_VYBER_report.md")


def phase_potvrdenie() -> None:
    st = subprocess.run(["git", "status", "--porcelain", "--", str(SEL)], capture_output=True, text=True).stdout
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", str(SEL)], capture_output=True).returncode == 0
    if st.strip() or not tracked:
        raise SystemExit("potvrdenie: 44_E5_VYBER.json musí byť commitnutý a nezmenený")
    selj = json.loads(SEL.read_text(encoding="utf-8"))
    cand = tuple(v for v in (selj.get("winner"), selj.get("runner_up")) if v)
    if not cand:
        raise SystemExit("potvrdenie: výber nemá prípustný filter — e5c sa nespúšťa (41 § 7)")
    rows, meta = load("e5c")
    gate = run_gate(meta, rows, ("potvrdenie",))
    if analysis_sha() != selj.get("analysis_sha"):
        gate.append("metodika alebo kód analýzy (41, 43, 17) sa od výberu zmenili")
    if meta["codes"] != [selj.get("code")] or meta["inputs"] != selj.get("inputs"):
        gate.append("kód alebo vstupy e5c sa líšia od výberu")
    if gate:
        raise SystemExit("potvrdenie: " + "; ".join(gate))
    L: list[str] = []
    w = L.append
    w("# 45 — E5: potvrdenie zafixovaného výberu (výstup 43_e5_report.py potvrdenie)")
    w("")
    w(f"*Potvrdzovacia sada ({len(rows)} svetov, chýb {meta['errors']}), izolácia {meta['ends_ok']} (prerušených segmentov {meta['orphan_starts']}); prahy a "
      "filtre zo zafixovaného 44_E5_VYBER.json bez zmeny; individuálne 95 % intervaly.*")
    w("")
    w("## 0. Platnosť")
    w("")
    val = validity(w, rows)
    if not val["ok"]:
        raise SystemExit("potvrdenie: platnosť (41 § 9) nesplnená — potvrdenie sa nevyhodnotí")
    res = table(w, rows, selj["thresholds"], 0.05, cand)
    for v in cand:
        x = detection_times(rows, v, selj["thresholds"])
        w(f"- čas do detekcie {v}: zachytené po nástupe {x['hit']} / {x['hit'] + x['missed'] + x['pre_onset']} "
          f"(pred nástupom {x['pre_onset']}), obchody od nástupu medián "
          f"{x['trades_med']}, dni medián {x['days_med']} (p90 {x['days_p90']})")
    w("")
    for v in cand:
        w(f"### Kombinácie A–F: {v}")
        w("")
        combos(w, rows, selj["thresholds"], v)
    for v in cand:
        a, why = admissible(res[v])
        w(f"- **{v}: {'potvrdený' if a else 'nepotvrdený'}**" + ("" if a else " — " + "; ".join(why)))
    (HERE / "45_e5_potvrdenie.json").write_text(json.dumps(res, default=float, indent=1), encoding="utf-8")
    (HERE / "45_E5_POTVRDENIE_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(HERE / "45_E5_POTVRDENIE_report.md")


if __name__ == "__main__":
    {"vyber": phase_vyber, "potvrdenie": phase_potvrdenie}[sys.argv[1]]()
