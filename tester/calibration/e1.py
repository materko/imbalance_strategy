"""Výskumná fáza E1 (schválenie 15. 12. 2026): kalibrácia trezoru na vzorkách so známou populačnou výhodou.

Metodika: `docs/audity/2026-12-14-alternativy-smernice/10_METODIKA_E1.md`. Tri časti, všetky deterministické:

* **hlavná mriežka** (`kind = "e1main"`): vzorka N obchodov v trezore dĺžky D mesiacov s populačným čistým PF
  z rodiny výsledkov; každá vzorka ide cez produkčný `vault.evaluate` (prah BHY zo snapshotu `vaults.json`) a zapíšu
  sa zložky (obchodné, HAC, mesačné t, šikmosť, PF vzorky, roky v pluse, n_eff, ρ₁);
* **presná nulová časť** (`kind = "e1null"`): populačný PF presne 1,00, 2·10⁶ vzoriek na bunku, vektorovo len
  t-kritérium (rovnaké vzorce ako `vault.t_stats`, test zhody) — počty prekročení na mriežke prahov 0,00 … 6,00;
* **kontrola zhody s E0** (`kind = "e1mix"`): binárna rodina RR 1,5 s populačným PF a počtom obchodov každého
  kandidáta z E0 (`pf_true_B`, `trades`), 5 vzoriek na kandidáta.

Seedy: koreň entropie 3 200 000 (podrozsah E1 vývojovej fázy), `numpy.random.SeedSequence([koreň, časť, …])`;
nezávisí od počtu procesov. Zapečatené seedy 10 000 000+ a nové generátory sa nepoužívajú.
"""

from __future__ import annotations

import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

SEED_ROOT = 3_200_000
PART = {"main": 0, "null": 1, "mix": 2, "cal": 9, "ver": 10}
COST = 0.0329                      # náklad v R z každého obchodu (fill v2 MNQ, ako potvrdenie)
#: rodiny výsledkov: (popis, druh, parametre)
FAMILIES: dict[str, dict[str, Any]] = {
    "b15": {"kind": "binary", "rr": 1.5, "label": "binárna RR 1,5 : 1 (ako potvrdenie)"},
    "b10": {"kind": "binary", "rr": 1.0, "label": "binárna RR 1 : 1"},
    "b30": {"kind": "binary", "rr": 3.0, "label": "binárna RR 3 : 1 (zriedkavé veľké výhry)"},
    "b033": {"kind": "binary", "rr": 1 / 3, "label": "binárna RR 1 : 3 (záporná šikmosť, pravidlo 250 obchodov)"},
    "t3": {"kind": "t3", "lo": -3.0, "hi": 6.0, "label": "t(3) orezané na [−3, +6] R, posunuté"},
    "ext": {"kind": "ext", "rr": 1.5, "share": 0.01, "big": 10.0, "label": "binárna RR 1,5 + 1 % výhier 10 R"},
    "garch": {"kind": "garch", "label": "GARCH(1,1) s t(4), ako svet potvrdenia (ω 0,02, α 0,08, β 0,90)"},
    "mk10": {"kind": "markov", "rr": 1.5, "rho1": 0.1, "phi": 0.7, "label": "binárna RR 1,5, skrytý stav, ρ₁ 0,1"},
    "mk30": {"kind": "markov", "rr": 1.5, "rho1": 0.3, "phi": 0.7, "label": "binárna RR 1,5, skrytý stav, ρ₁ 0,3"},
}
FAM_ORDER = tuple(FAMILIES)
PF_GRID = (0.90, 1.00, 1.05, 1.10, 1.15, 1.20, 1.22, 1.30, 1.42, 1.50)
NULL_PF = (0.90, 1.00)
N_GRID = (150, 300, 500, 690, 840, 1000, 1500, 2000, 2700, 3000)
D_MAIN = 36
D_EXTRA = (24, 60)                 # len rodina b15: oddelí počet obchodov od dĺžky trezoru
SIZE_POWER = 1000                  # vzoriek na bunku s PF ≥ 1,05
SIZE_NULL = 2000                   # vzoriek na bunku s PF 0,90 a 1,00
CHUNK = 250                        # vzoriek na úlohu hlavnej mriežky
NULL_N = (150, 690, 3000)
NULL_SIZE = 2_000_000              # presná nulová časť: vzoriek na bunku
NULL_CHUNK = 50_000
MIX_REPS = 5
MIX_GROUPS = ("r150", "r130")
X_GRID = np.round(np.arange(0, 601) * 0.01, 2)          # prahy t pre počty prekročení (0,00 … 6,00)
HIST_EDGES = np.round(np.arange(-160, 241) * 0.05, 2)    # histogram t (−8 … +12 po 0,05)
GARCH = (0.02, 0.08, 0.90)
GARCH_BURN = 500
CAL_CHAINS, CAL_STEPS, CAL_BLOCK = 5000, 100_000, 1000   # kalibrácia GARCH: 5 000 reťazcov × 10⁵ (5·10⁸ ťahov)
CAL_GROUPS = 50                    # skupiny reťazcov pre SE kalibrácie
BIN_LO, BIN_HI, BIN_W = -2.0, 40.0, 1e-4                  # jemné koše Z (súčet a počet v koši)
GARCH_ACCEPT = 0.30                # obchody konfigurácie = náhodných 30 % krokov reťazca (ako `world.ACCEPT`)
#: trezor B trhu MNQ (36 kalendárnych mesiacov) a syntetické dĺžky od toho istého začiatku
RANGES = {24: "20221001-20241001", 36: "20221001-20250904", 60: "20221001-20271001"}


# ---------------------------------------------------------------- populačný PF → parametre rodiny

def p_binary(pf: float, rr: float, c: float = COST) -> float:
    """Pravdepodobnosť výhry binárnej rodiny (+RR / −1 R, náklad c) s populačným čistým PF:
    PF = p(RR − c) / ((1 − p)(1 + c))."""
    return pf * (1 + c) / ((rr - c) + pf * (1 + c))


def pf_binary(p: float, rr: float, c: float = COST) -> float:
    return p * (rr - c) / ((1 - p) * (1 + c))


def p_ext(pf: float, rr: float = 1.5, e: float = 0.01, big: float = 10.0, c: float = COST) -> float:
    """Binárna RR + podiel `e` výhier `big` R: PF = [e(big − c) + (1 − e)p(RR − c)] / [(1 − e)(1 − p)(1 + c)]."""
    return (pf * (1 - e) * (1 + c) - e * (big - c)) / ((1 - e) * ((rr - c) + pf * (1 + c)))


def pf_t3(shift: float, lo: float = -3.0, hi: float = 6.0, c: float = COST) -> float:
    """Presný populačný PF rodiny X = clip(T₃, lo, hi) + shift − c (numerická integrácia, hmoty na okrajoch)."""
    from scipy import integrate, stats

    d = stats.t(3)
    y = shift - c
    pos = neg = 0.0
    for v, w in ((lo + y, d.cdf(lo)), (hi + y, d.sf(hi))):
        pos, neg = pos + w * max(v, 0.0), neg + w * max(-v, 0.0)
    z = -y                                                      # nula vnútri: T = −y
    a, b = lo, hi
    if a < z < b:
        pos += integrate.quad(lambda t: (t + y) * d.pdf(t), z, b, limit=200)[0]
        neg += integrate.quad(lambda t: -(t + y) * d.pdf(t), a, z, limit=200)[0]
    elif z <= a:
        pos += integrate.quad(lambda t: (t + y) * d.pdf(t), a, b, limit=200)[0]
    else:
        neg += integrate.quad(lambda t: -(t + y) * d.pdf(t), a, b, limit=200)[0]
    return pos / neg


def t3_shift(pf: float) -> float:
    from scipy.optimize import brentq

    return brentq(lambda s: pf_t3(s) - pf, -2.0, 2.0, xtol=1e-12)


def markov_params(pf: float, rr: float, rho1: float, phi: float) -> dict[str, float]:
    """Skrytý stav s ∈ {−1, +1}, zotrvanie q = (1 + φ)/2, p_t = p̄ + d·s_t; ρ_k výsledkov = ρ₁·φ^(k−1),
    ρ₁ = d²φ / (p̄(1 − p̄)). Stredná p je presne p̄ (stacionárny štart), preto je PF presný."""
    pb = p_binary(pf, rr)
    d = math.sqrt(rho1 / phi * pb * (1 - pb))
    if not (0 < pb - d and pb + d < 1):
        raise ValueError("markov: p mimo (0, 1)")
    return {"p": pb, "d": d, "q": (1 + phi) / 2}


def garch_binned(chains: int, steps: int, rng: np.random.Generator) -> dict[str, Any]:
    """Stacionárne rozdelenie Z reťazca GARCH bez uloženia ťahov: jemné koše (počet, súčet) na [BIN_LO, BIN_HI),
    chvosty zvlášť, a súčty max(−1, Z) po `CAL_GROUPS` skupinách reťazcov (SE). Riedenie marginálu nemení."""
    w, a, b = GARCH
    nb = int(round((BIN_HI - BIN_LO) / BIN_W))
    cnt = np.zeros(nb + 2)
    sm = np.zeros(nb + 2)
    grp = np.arange(chains) * CAL_GROUPS // chains
    g_sum = np.zeros(CAL_GROUPS)
    g_n = np.zeros(CAL_GROUPS)
    scale = math.sqrt(w / (1 - a - b))
    var = np.ones(chains)
    block = np.empty((CAL_BLOCK, chains))
    j = 0
    for i in range(steps + GARCH_BURN):
        x = np.sqrt(var) * (rng.standard_t(4, chains) / math.sqrt(2.0))
        var = w + a * x * x + b * var
        if i < GARCH_BURN:
            continue
        block[j] = x / scale
        j += 1
        if j == CAL_BLOCK or i == steps + GARCH_BURN - 1:
            z = block[:j]
            ix = np.clip(np.floor((z - BIN_LO) / BIN_W).astype(np.int64) + 1, 0, nb + 1)
            cnt += np.bincount(ix.ravel(), minlength=nb + 2)
            sm += np.bincount(ix.ravel(), weights=z.ravel(), minlength=nb + 2)
            cz = np.maximum(-1.0, z).sum(axis=0)
            g_sum += np.bincount(grp, weights=cz, minlength=CAL_GROUPS)
            g_n += np.bincount(grp, minlength=CAL_GROUPS) * j
            j = 0
    keep = cnt > 0
    return {"count": cnt[keep], "zbar": sm[keep] / cnt[keep], "g_mean": g_sum / g_n}


def garch_pf(binned: dict[str, Any], mu: float, z_off: float) -> float:
    """Populačný čistý PF max(−1, μ + Z − z_off) − c z košov (chyba len v koši so zlomom, šírka 10⁻⁴)."""
    v = np.maximum(-1.0, mu + binned["zbar"] - z_off) - COST
    w = binned["count"]
    return float((w * np.maximum(v, 0)).sum() / (w * np.maximum(-v, 0)).sum())


def garch_chains(chains: int, steps: int, rng: np.random.Generator) -> np.ndarray:
    """z_t = (t₄/√2)·σ_t, σ²_{t+1} = ω + α z_t² + β σ²_t, štart σ² = 1 = ω/(1 − α − β) (ako `World`), zahodených
    `GARCH_BURN` krokov; `chains` nezávislých reťazcov naraz (vektorovo). Vráti float32, dĺžka chains × steps."""
    w, a, b = GARCH
    var = np.ones(chains)
    out = np.empty((steps, chains), dtype=np.float32)
    for i in range(steps + GARCH_BURN):
        x = np.sqrt(var) * (rng.standard_t(4, chains) / math.sqrt(2.0))
        if i >= GARCH_BURN:
            out[i - GARCH_BURN] = x
        var = w + a * x * x + b * var
    return (out / math.sqrt(w / (1 - a - b))).ravel()


def calibrate_families() -> dict[str, Any]:
    """Parametre rodín pre všetky PF mriežky. Binárne, `ext` a `markov` analyticky, `t3` numerickou integráciou,
    `garch` z 5·10⁸ ťahov v jemných košoch (z_off = E[max(−1, Z)] a posun μ), overenie PF na nezávislých 5·10⁸
    ťahoch a SE kalibrácie zo skupín reťazcov (SE strednej hodnoty → SE PF cez dPF/dμ)."""
    from scipy.optimize import brentq

    out: dict[str, Any] = {"cost": COST, "pf_grid": list(PF_GRID), "families": {}}
    bc = garch_binned(CAL_CHAINS, CAL_STEPS, np.random.default_rng([SEED_ROOT, PART["cal"], 0]))
    bv = garch_binned(CAL_CHAINS, CAL_STEPS, np.random.default_rng([SEED_ROOT, PART["ver"], 0]))
    z_off = float((bc["count"] * np.maximum(-1.0, bc["zbar"])).sum() / bc["count"].sum())
    se_mu = float(np.std(bc["g_mean"], ddof=1) / math.sqrt(CAL_GROUPS))
    for fam, spec in FAMILIES.items():
        rows = {}
        for pf in PF_GRID:
            k = spec["kind"]
            if k == "binary":
                p = p_binary(pf, spec["rr"])
                rows[f"{pf:.2f}"] = {"p": p, "pf_check": pf_binary(p, spec["rr"])}
            elif k == "ext":
                rows[f"{pf:.2f}"] = {"p": p_ext(pf, spec["rr"], spec["share"], spec["big"])}
            elif k == "markov":
                rows[f"{pf:.2f}"] = markov_params(pf, spec["rr"], spec["rho1"], spec["phi"])
            elif k == "t3":
                s = t3_shift(pf)
                rows[f"{pf:.2f}"] = {"shift": s, "pf_check": pf_t3(s)}
            elif k == "garch":
                mu = brentq(lambda m: garch_pf(bc, m, z_off) - pf, -0.5, 0.5, xtol=1e-12)
                slope = (garch_pf(bc, mu + 1e-4, z_off) - garch_pf(bc, mu - 1e-4, z_off)) / 2e-4
                rows[f"{pf:.2f}"] = {"mu": mu, "z_off": z_off, "pf_verify": garch_pf(bv, mu, z_off),
                                     "se_mu": se_mu, "se_pf": abs(slope) * se_mu, "accept": GARCH_ACCEPT}
        out["families"][fam] = rows
    return out


_FAM_CACHE: dict[str, Any] | None = None


def families() -> dict[str, Any]:
    """Kalibrácia rodín zo snapshotu experimentu (`CALIBRATION_E1_FAMILIES`), inak výpočet (testy)."""
    global _FAM_CACHE
    if _FAM_CACHE is None:
        p = os.environ.get("CALIBRATION_E1_FAMILIES")
        _FAM_CACHE = json.loads(Path(p).read_text(encoding="utf-8")) if p else calibrate_families()
    return _FAM_CACHE


def fam_params(fam: str, pf: float) -> dict[str, Any]:
    spec = FAMILIES[fam]
    if spec["kind"] == "binary":                   # aj PF mimo mriežky (kontrola zhody s E0)
        return {"p": p_binary(pf, spec["rr"])}
    return families()["families"][fam][f"{pf:.2f}"]


# ---------------------------------------------------------------- generátor vzoriek

def _bounds(D: int) -> tuple[float, float, np.ndarray, list[str]]:
    from ..vault import months_of

    tr = RANGES[D]
    a, b = tr.split("-")
    t0 = datetime.strptime(a, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()
    t1 = datetime.strptime(b, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()
    months = months_of(tr)
    starts = np.array([datetime(int(m[:4]), int(m[5:7]), 1, tzinfo=timezone.utc).timestamp() for m in months])
    return t0, t1, starts, months


def generate(fam: str, pf: float, n: int, size: int, D: int, rng: np.random.Generator,
             params: dict[str, Any] | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(čisté R tvaru size × n, čas otvorenia v sekundách, zoradený). Časy rovnomerne v trezore (pevné N =
    podmienený Poissonov proces), otvorenie najneskôr hodinu pred koncom (uzavretie o hodinu neskôr)."""
    spec = FAMILIES[fam]
    prm = params or fam_params(fam, pf)
    t0, t1, _s, _m = _bounds(D)
    t = np.sort(rng.uniform(t0, t1 - 3600.0, (size, n)), axis=1)
    k = spec["kind"]
    if k == "binary":
        r = np.where(rng.random((size, n)) < prm["p"], spec["rr"], -1.0)
    elif k == "ext":
        u, v = rng.random((size, n)), rng.random((size, n))
        r = np.where(v < spec["share"], spec["big"], np.where(u < prm["p"], spec["rr"], -1.0))
    elif k == "t3":
        r = np.clip(rng.standard_t(3, (size, n)), spec["lo"], spec["hi"]) + prm["shift"]
    elif k == "garch":
        # reťazec po všetkých udalostiach, obchody = náhodných 30 % krokov (ako konfigurácia vo `World`)
        w, a, b = GARCH
        L = garch_len(n)
        keep = rng.random((size, L)) < GARCH_ACCEPT
        cs = np.cumsum(keep, axis=1)
        if int(cs[:, -1].min()) < n:
            raise RuntimeError("garch: reťazec má menej ako n ponechaných krokov")
        var = np.ones(size)
        zall = np.empty((size, L))
        for i in range(L + GARCH_BURN):
            x = np.sqrt(var) * (rng.standard_t(4, size) / math.sqrt(2.0))
            if i >= GARCH_BURN:
                zall[:, i - GARCH_BURN] = x
            var = w + a * x * x + b * var
        z = zall[keep & (cs <= n)].reshape(size, n) / math.sqrt(w / (1 - a - b))
        r = np.maximum(-1.0, prm["mu"] + z - prm["z_off"])
    elif k == "markov":
        st = np.where(rng.random(size) < 0.5, -1.0, 1.0)
        flip = rng.random((size, n)) >= prm["q"]
        u = rng.random((size, n))
        r = np.empty((size, n))
        for i in range(n):
            if i:
                st = np.where(flip[:, i], -st, st)
            r[:, i] = np.where(u[:, i] < prm["p"] + prm["d"] * st, spec["rr"], -1.0)
    else:
        raise ValueError(k)
    return r - COST, t


def garch_len(n: int) -> int:
    """Dĺžka reťazca, v ktorej je ≥ n ponechaných krokov s rezervou 7 sd binomického počtu."""
    return int(math.ceil((n + 7 * math.sqrt(n * (1 - GARCH_ACCEPT)) + 10) / GARCH_ACCEPT))


def batch_rows(fam: str, n: int, cells: float = 2e7) -> int:
    """Vzoriek naraz v E1-N tak, aby najväčšie pole malo ≈ `cells` prvkov (GARCH drží celý reťazec)."""
    return max(1, int(cells // (garch_len(n) if FAMILIES[fam]["kind"] == "garch" else n)))


def vec_stats(r: np.ndarray, t: np.ndarray, D: int) -> dict[str, np.ndarray]:
    """t z obchodov, mesačné t (všetky mesiace trezoru, prázdny = 0, uzavretie = otvorenie + 1 h), min a šikmosť —
    rovnaké vzorce ako `vault.t_stats` (sd s n − 1, šikmosť = Σ(x − m)³/n / sd³)."""
    _t0, _t1, starts, months = _bounds(D)
    size, n = r.shape
    m = r.mean(axis=1)
    sd = r.std(axis=1, ddof=1)
    t_tr = np.where(sd > 0, m / np.where(sd > 0, sd, 1) * math.sqrt(n), 0.0)
    skew = np.where(sd > 0, ((r - m[:, None]) ** 3).mean(axis=1) / np.where(sd > 0, sd, 1) ** 3, 0.0)
    M = len(months)
    mi = np.searchsorted(starts, t + 3600.0, side="right") - 1
    flat = (np.arange(size)[:, None] * M + mi).ravel()
    mon = np.bincount(flat, weights=r.ravel(), minlength=size * M).reshape(size, M)
    mm = mon.mean(axis=1)
    msd = mon.std(axis=1, ddof=1)
    t_mon = np.where(msd > 0, mm / np.where(msd > 0, msd, 1) * math.sqrt(M), 0.0)
    return {"t_tr": t_tr, "t_mon": t_mon, "t": np.minimum(t_tr, t_mon), "skew": skew,
            "empty_months": (mon == 0).mean(axis=1)}


def rows_of(r: np.ndarray, t: np.ndarray) -> list[dict[str, Any]]:
    """Riadky emulátora pre `vault.evaluate` (1 R = 1 000 $, ako `World.rows`)."""
    out = []
    for x, ts in zip(r.tolist(), t.tolist()):
        p = round(x * 1000.0, 2)
        out.append({"open_date": datetime.fromtimestamp(ts, timezone.utc).isoformat(),
                    "close_date": datetime.fromtimestamp(ts + 3600.0, timezone.utc).isoformat(),
                    "open_rate": 100.0, "initial_stop_loss_abs": 99.0, "amount": 1000.0, "point_value": 1.0,
                    "profit_abs": p})
    return out


def n_eff_np(xs: np.ndarray, max_lag: int = 20) -> tuple[float, float | None]:
    """To isté ako `alternatives.n_eff` (vektorovo): n / (1 + 2 Σ ρ_k) do prvého ρ_k ≤ 0."""
    n = len(xs)
    if n < 3:
        return float(n), None
    d = xs - xs.mean()
    v = float(d @ d)
    if v <= 0:
        return float(n), None
    rho = [float(d[: n - k] @ d[k:]) / v for k in range(1, min(max_lag, n - 1) + 1)]
    acc = 0.0
    for x in rho:
        if x <= 0:
            break
        acc += x
    return n / (1 + 2 * acc), rho[0]


# ---------------------------------------------------------------- úlohy

def _rng(part: str, *ix: int) -> np.random.Generator:
    return np.random.default_rng([SEED_ROOT, PART[part], len(ix), *ix])   # dĺžka: bez kolízie predpôn


def evaluate_sample(r: np.ndarray, t: np.ndarray, D: int) -> list[float]:
    """Produkčný `vault.evaluate` jednej vzorky (prah zo snapshotu, MNQ) → kompaktný záznam (`MAIN_FIELDS`)."""
    from ..vault import evaluate
    from .pipeline import market_constants

    mc = market_constants("MNQ")
    ve = evaluate(rows_of(r, t), k=mc["k"], market="MNQ", timerange=RANGES[D], regime_ok=True,
                  t_req_base=mc["t_req_base"], mc_paths=0)
    st = ve["t_detail"]
    ne, rho1 = n_eff_np(r)
    _t0, _t1, starts, months = _bounds(D)
    mi = np.searchsorted(starts, t + 3600.0, side="right") - 1
    empty = 1.0 - len(np.unique(mi)) / len(months)
    tm = st.get("t_monthly")
    return [1.0 if ve["status"] in ("🟡", "✅") else 0.0, ve["t"], st["t_trades"], st["t_hac"],
            float("nan") if tm is None else tm, st.get("skew") or 0.0, ve["pf"] if math.isfinite(ve["pf"]) else 99.0,
            ve["years_positive"], ne, float("nan") if rho1 is None else rho1, ve["t_req"], float(ve["trades"]), empty]


MAIN_FIELDS = ("pass", "t", "t_tr", "t_hac", "t_mon", "skew", "pf", "share", "n_eff", "rho1", "t_req", "n", "empty")
M_GRID = (1, 5, 10, 25, 50, 64, 100, 167, 250, 500, 1000)


def exact_thresholds() -> dict[str, float]:
    """Presné prahy pre E1-N: produkcia (snapshot), bez korekcie, Bonferroni (= Holm = BH pri prvom otvorení) a BY
    pri každom m z `M_GRID`."""
    from statistics import NormalDist

    from ..smernica.rules import ALPHA, bhy_t_req
    from .pipeline import market_constants

    nd = NormalDist()
    out = {"prod": float(market_constants("MNQ")["t_req_base"]), "none": nd.inv_cdf(1 - ALPHA)}
    for m in M_GRID:
        out[f"bonf{m}"] = nd.inv_cdf(1 - ALPHA / m)
        out[f"by{m}"] = bhy_t_req(m)["t_req"]
    return out


def plan(e0_runs: Path | None = None) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    cells = [(f, pf, n, D_MAIN) for f in FAM_ORDER for pf in PF_GRID for n in N_GRID]
    cells += [("b15", pf, n, D) for D in D_EXTRA for pf in PF_GRID for n in N_GRID]
    for fam, pf, n, D in cells:
        size = SIZE_NULL if pf in NULL_PF else SIZE_POWER
        for ch in range(size // CHUNK):
            jobs.append({"kind": "e1main", "fam": fam, "pf": pf, "n": n, "D": D, "chunk": ch, "size": CHUNK})
    ncells = [(f, n, D_MAIN) for f in FAM_ORDER for n in NULL_N] + [("b15", 690, D) for D in D_EXTRA]
    for fam, n, D in ncells:
        for ch in range(NULL_SIZE // NULL_CHUNK):
            jobs.append({"kind": "e1null", "fam": fam, "pf": 1.0, "n": n, "D": D, "chunk": ch, "size": NULL_CHUNK})
    if e0_runs is not None and not e0_runs.exists():       # pred prvým behom (kópia ešte nie je) originál E0
        e0_runs = e0_runs.parent.parent.parent / "e0" / "runs.jsonl"
    if e0_runs is not None and e0_runs.exists():
        for line in e0_runs.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            v = r.get("vault") or {}
            if r.get("kind") == "vault_re" and r.get("group") in MIX_GROUPS and v.get("pf_true_B"):
                jobs.append({"kind": "e1mix", "group": r["group"], "seed": r["seed"], "pf": v["pf_true_B"],
                             "n": int(v["trades"]), "D": D_MAIN, "size": MIX_REPS,
                             "e0": {"pass": v["status"] in ("🟡", "✅"), "t_ok": v["flags"]["t_ok"]}})
    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return jobs


def _ix(job: dict[str, Any]) -> tuple[int, ...]:
    return (FAM_ORDER.index(job["fam"]), int(round(job["pf"] * 100)), job["n"], job["D"], job["chunk"])


def run_job(job: dict[str, Any]) -> dict[str, Any]:
    k = job["kind"]
    out: dict[str, Any] = {k2: job[k2] for k2 in ("kind", "fam", "pf", "n", "D", "chunk", "group", "seed")
                           if k2 in job}
    if k == "e1main":
        r, t = generate(job["fam"], job["pf"], job["n"], job["size"], job["D"], _rng("main", *_ix(job)))
        out["fields"] = list(MAIN_FIELDS)
        out["rec"] = [[round(x, 5) if math.isfinite(x) else None for x in evaluate_sample(r[i], t[i], job["D"])]
                      for i in range(job["size"])]
        return out
    if k == "e1mix":
        rng = _rng("mix", MIX_GROUPS.index(job["group"]), job["seed"])
        r, t = generate("b15", job["pf"], job["n"], job["size"], job["D"], rng)
        out["e0"] = job["e0"]
        out["fields"] = list(MAIN_FIELDS)
        out["rec"] = [[round(x, 5) if math.isfinite(x) else None for x in evaluate_sample(r[i], t[i], job["D"])]
                      for i in range(job["size"])]
        return out
    if k == "e1null":
        rng = _rng("null", *_ix(job))
        prm = fam_params(job["fam"], 1.0)
        batch = batch_rows(job["fam"], job["n"])
        thr = exact_thresholds()
        ex = {lab: {x: 0 for x in ("tr", "mon", "min", "min_adj", "prod")} for lab in thr}
        cnt = {x: np.zeros(len(X_GRID), dtype=np.int64) for x in ("tr", "mon", "min", "min_adj")}
        hist = {x: np.zeros(len(HIST_EDGES) - 1, dtype=np.int64) for x in ("tr", "mon", "min")}
        skew_bad = 0
        empty = 0.0
        left = job["size"]
        while left:
            b = min(batch, left)
            r, t = generate(job["fam"], 1.0, job["n"], b, job["D"], rng, prm)
            s = vec_stats(r, t, job["D"])
            bad = s["skew"] < -1
            skew_bad += int(bad.sum())
            empty += float(s["empty_months"].sum())
            for name, key in (("tr", "t_tr"), ("mon", "t_mon"), ("min", "t")):
                v = np.sort(s[key])
                cnt[name] += b - np.searchsorted(v, X_GRID, side="left")          # počet t ≥ x
                hist[name] += np.histogram(np.clip(s[key], HIST_EDGES[0], HIST_EDGES[-1] - 1e-9), HIST_EDGES)[0]
            adj_raw = s["t"] - 0.3 * bad                                           # t ≥ x + 0,3 pri šikmosti < −1
            adj = np.sort(adj_raw)
            cnt["min_adj"] += b - np.searchsorted(adj, X_GRID, side="left")
            n_ok = ~bad | (job["n"] >= 250)                                         # produkcia: 250 obchodov pri šikmosti
            for lab, q in thr.items():
                e = ex[lab]
                e["tr"] += int((s["t_tr"] >= q).sum())
                e["mon"] += int((s["t_mon"] >= q).sum())
                e["min"] += int((s["t"] >= q).sum())
                e["min_adj"] += int((adj_raw >= q).sum())
                e["prod"] += int(((adj_raw >= q) & n_ok).sum())
            left -= b
        out.update(size=job["size"], skew_bad=skew_bad, empty_months=empty / job["size"],
                   counts={x: v.tolist() for x, v in cnt.items()}, hist={x: v.tolist() for x, v in hist.items()},
                   thresholds=thr, exact=ex)
        return out
    raise ValueError(k)
