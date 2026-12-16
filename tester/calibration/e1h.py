"""Výskumná fáza E1H (schválenie 16. 12. 2026): t-štatistiky odolné voči sériovej závislosti, šikmosti, ťažkým
chvostom, zhlukovaniu a nepravidelnej frekvencii obchodov.

Metodika: `docs/audity/2026-12-14-alternativy-smernice/26_METODIKA_E1H.md`. Vzorky trezoru ako v E1 (bez sveta,
trezor B MNQ, náklad 0,0329 R). Rodiny výsledkov sú z E1; denné rodiny skladajú mechanizmy syntetického sveta
(`world.py`: obchodné dni, seansa, Poissonove počty, log-AR(1) volatilita dňa) a E2-AC (dvojstavový Markov po dňoch
s udalosťami, veľkosť × volatilita^γ). Nič zo zapečatených generátorov ani seedov 10 000 000+.

Úlohy (všetko deterministické, `SeedSequence([3 700 000, časť, …])`, nezávisí od počtu procesov):

* `e1hnull`: populačný PF presne 1,00 (stredná hodnota čistého R = 0) → počty prekročení každej štatistiky na mriežke
  prahov 0,00 … 15,00 (`X_GRID`) a presne na hladinách 10⁻², 10⁻³ a t_req (veľkosť testu);
* `e1hpow`: PF 1,22 a 1,42 → tie isté počty (sila pri nominálnom prahu aj pri prahu so zhodnou empirickou chybovosťou);
* `e1hboot`: percentilový-t stacionárny bootstrap (orientačne, α 0,05 a 0,01).

Pravidlá pre šírku okna HAC a dĺžku bloku sú vopred pevné (Newey–West produkčné pravidlo, Andrews AR(1),
Politis–White s opravou Patton–Politis–White 2009); pevné šírky 5 a 20 sú len citlivosť.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from . import e1

SEED_ROOT = 3_700_000
PART = {"null": 0, "pow": 1, "boot": 2}
COST = e1.COST
D = 36
#: rodiny: E1 (vzorky ako v E1) a nové kombinácie už použitých mechanizmov (denný skrytý stav E2-AC, nepravidelné dni)
FAMILIES: dict[str, dict[str, Any]] = {
    "b15": {"src": "e1", "label": "binárna RR 1,5 (nezávislé, rovnomerné časy)"},
    "b033": {"src": "e1", "label": "binárna RR 1 : 3 (záporná šikmosť)"},
    "b30": {"src": "e1", "label": "binárna RR 3 : 1 (kladná šikmosť)"},
    "t3": {"src": "e1", "label": "t(3) orezané (ťažké chvosty)"},
    "garch": {"src": "e1", "label": "GARCH(1,1) t(4) (závislosť volatility)"},
    "mk10": {"src": "e1", "label": "skrytý stav po obchodoch, ρ₁ +0,1"},
    "mk30": {"src": "e1", "label": "skrytý stav po obchodoch, ρ₁ +0,3"},
    "mkn10": {"src": "mkneg", "rho1": -0.10, "phi": -0.7, "label": "skrytý stav po obchodoch, ρ₁ −0,1 (striedanie)"},
    "clus": {"src": "day", "delta": 0.0, "flip": 0.5, "hi_vol": True, "label": "nezávislé výsledky, obchody len "
             "v dňoch horného tercilu volatility sveta (filter `hi_vol` / `regf`): zhluky, nepravidelná frekvencia, "
             "viac obchodov v deň"},
    "dayre": {"src": "day", "delta": 0.12, "flip": 0.5, "label": "spoločný stav dňa bez pamäti medzi dňami"},
    "dmkp": {"src": "day", "delta": 0.17, "flip": 0.05, "label": "Markov po dňoch s obchodmi, parametre ac_mid (kladná)"},
    "dmkn": {"src": "day", "delta": 0.28, "flip": 0.95, "label": "Markov po dňoch s obchodmi, parametre ac_neg (striedanie)"},
    "dvol": {"src": "day", "delta": 0.0, "flip": 0.5, "vol_gamma": 1.0, "label": "veľkosť × volatilita dňa (log-AR(1) "
             "sveta), bez závislosti znamienka"},
}
#: realistická množina sa určuje až z behu (pomer dlhodobého rozptylu pri N 690 ≤ 1,5, 27_e1h_report.py);
#: dymový test dal nad 1,5 mk30, dmkp, garch a mk10 — len orientačne, kód toto nepoužíva
STRESS_SMOKE = ("mk30", "dmkp", "garch", "mk10")
FAM_ORDER = tuple(FAMILIES)
N_GRID = (150, 300, 690, 1500, 3000)
POW_PF = (1.22, 1.42)
POW_N = (300, 690, 1500, 3000)
NULL_SIZE = 2_000_000               # vzoriek na bunku (rodina × N) pri PF 1,00
POW_SIZE = 20_000
NULL_CHUNK = 25_000
POW_CHUNK = 5_000
BOOT_FAMS = ("b15", "t3", "garch", "mk30", "mkn10", "dmkp", "dmkn", "dvol")
BOOT_N = 690
BOOT_SIZE, BOOT_CHUNK, BOOT_B = 5_000, 250, 499
VOL_PHI, VOL_EPS = 0.985, 0.08     # log-volatilita dňa ako `world.World` (AR(1), šum 0,08)
#: prahy pre počty prekročení: 0,00 … 6,00 po 0,01 (ako E1) a 6,05 … 15,00 po 0,05 (prah kalibrovaný na najhoršiu
#: rodinu môže pri silnej závislosti presiahnuť 6)
X_GRID = np.concatenate([e1.X_GRID, np.round(np.arange(121, 301) * 0.05, 2)])
LEVELS = {"a01": 0.01, "a001": 0.001}
BASE = ("tr", "mon", "nw", "andrews", "daily", "neff", "sb", "cbb", "ewc", "ewc_daily", "sb5", "sb20", "nw5",
        "nw20")
#: štatistiky s produkčným pravidlom šikmosti (t − 0,3 pri šikmosti < −1, pri n < 250 neprejde) — rozhodujú;
#: `prod_raw` = produkcia bez pravidla (len porovnanie s E1)
STATS = (*BASE, "prod", "min_and_mon", "min_sb_mon", "min_ewc_mon", "prod_raw")
#: referenčné rozdelenie druhej vrstvy (vlastná p-hodnota): t s df, alebo normálne
REF = {"tr": "n-1", "mon": "M-1", "ewc": "nu", "ewc_daily": "nu_d"}
MAX_BATCH = 1_800                   # pamäť: dávka × dni trezoru (≈ 1 070) a × n


def _rng(part: str, *ix: int) -> np.random.Generator:
    return np.random.default_rng([SEED_ROOT, PART[part], len(ix), *ix])


# ---------------------------------------------------------------- generátor

def _day_frame() -> tuple[np.ndarray, int]:
    """Obchodné dni trezoru (Po–Pi, ako `world._trading_days`) ako polnoc UTC v sekundách."""
    from datetime import date, datetime, timedelta, timezone

    from .world import _trading_days

    t0, t1, _s, _m = e1._bounds(D)
    d0 = datetime.fromtimestamp(t0, timezone.utc).date()
    d1 = datetime.fromtimestamp(t1, timezone.utc).date() - timedelta(days=1)
    days = _trading_days(date(d0.year, d0.month, d0.day), d1)
    base = np.array([datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp() for d in days])
    return base, len(days)


def _vol(size: int, nd: int, rng: np.random.Generator) -> np.ndarray:
    """Volatilita dňa ako `world.World`: lv_0 = 0, lv_i = 0,985 lv_{i−1} + N(0, 0,08); vráti exp(lv) / priemer
    (priemer 1 cez trezor, ako normovanie veľkosti v E2-AC)."""
    lv = np.zeros((size, nd))
    eps = rng.normal(0.0, VOL_EPS, (size, nd))
    for i in range(1, nd):
        lv[:, i] = VOL_PHI * lv[:, i - 1] + eps[:, i]
    v = np.exp(lv)
    return v / v.mean(axis=1, keepdims=True)


def generate(fam: str, pf: float, n: int, size: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """(čisté R size × n, čas otvorenia) s populačným čistým PF `pf`."""
    from .world import SESSION_UTC

    spec = FAMILIES[fam]
    if spec["src"] == "e1":
        return e1.generate(fam, pf, n, size, D, rng)
    if spec["src"] == "mkneg":
        prm = e1.markov_params(pf, 1.5, spec["rho1"], spec["phi"])
        return e1.generate("mk10", pf, n, size, D, rng, params=prm)
    base, nd = _day_frame()
    vol = _vol(size, nd, rng)
    # počty obchodov dňa: Poisson (ako svet) podmienený súčtom n = multinomické s váhami (rovnaké, alebo ∝ vol^γ)
    if spec.get("hi_vol"):            # ako `World.hi_vol`: deň nad 2/3-kvantilom volatility trezoru, inak bez obchodu
        w = (vol > np.quantile(vol, 2 / 3, axis=1, keepdims=True)).astype(float)
    else:
        w = np.ones_like(vol)
    cw = np.cumsum(w, axis=1)
    u = np.sort(rng.random((size, n)), axis=1) * cw[:, -1:]
    day = np.empty((size, n), dtype=np.int64)
    for i in range(size):
        day[i] = np.searchsorted(cw[i], u[i], side="right")
    day = np.minimum(day, nd - 1)
    minute = rng.uniform(SESSION_UTC[0], SESSION_UTC[1], (size, n))
    t = base[day] + minute * 60.0
    o = np.argsort(t, axis=1, kind="stable")
    t, day = np.take_along_axis(t, o, 1), np.take_along_axis(day, o, 1)
    # skrytý stav po dňoch s udalosťami (E2-AC): prepnutie s pravdepodobnosťou `flip` medzi po sebe idúcimi dňami
    # s obchodom, náhodný štart ±1
    newday = np.ones((size, n), dtype=bool)
    newday[:, 1:] = day[:, 1:] != day[:, :-1]
    flips = (rng.random((size, n)) < spec["flip"]) & newday
    flips[:, 0] = False
    st = np.where(np.cumsum(flips, axis=1) % 2 == 0, 1.0, -1.0) * np.where(rng.random((size, 1)) < 0.5, 1.0, -1.0)
    pb = e1.p_binary(pf, 1.5)
    r = np.where(rng.random((size, n)) < pb + spec["delta"] * st, 1.5, -1.0) - COST
    if spec.get("vol_gamma"):
        r = r * np.take_along_axis(vol, day, 1) ** spec["vol_gamma"]   # nezávislé od výsledku → PF sa nemení
    return r, t


# ---------------------------------------------------------------- štatistiky

def _acov(e: np.ndarray, circular: bool = False) -> np.ndarray:
    """Autokovariancie γ_k = (1/n) Σ e_i e_{i−k}, k = 0 … n−1 (lineárne, alebo kruhové pre stacionárny bootstrap)."""
    n = e.shape[1]
    m = n if circular else 1 << int(math.ceil(math.log2(2 * n - 1)))
    f = np.fft.rfft(e, m, axis=1)
    return np.fft.irfft(f * np.conj(f), m, axis=1)[:, :n] / n


def _hac_t(mean: np.ndarray, g: np.ndarray, w: np.ndarray, n: int) -> np.ndarray:
    """t = priemer / √(S/n), S = γ₀ + 2 Σ w_k γ_k (w tvaru size × K alebo K)."""
    K = w.shape[-1]
    s = g[:, 0] + 2 * (w * g[:, 1:K + 1]).sum(axis=1)
    return np.where(s > 0, mean / np.sqrt(np.where(s > 0, s, 1.0) / n), 0.0)


def _bartlett(L: np.ndarray, kmax: int, denom: np.ndarray) -> np.ndarray:
    k = np.arange(1, kmax + 1)[None, :]
    return np.where(k <= L[:, None], 1.0 - k / denom[:, None], 0.0)


def pw_block(g: np.ndarray, n: int) -> tuple[np.ndarray, np.ndarray]:
    """Dĺžka bloku stacionárneho bootstrapu podľa Politis–White (2004) s opravou Patton, Politis a White (2009):
    m̂ = najmenšie m, po ktorom K_n autokorelácií je pod 2√(log₁₀ n / n), M = 2m̂, flat-top okno λ;
    b = (2 Ĝ² / D̂)^{1/3} n^{1/3}, D̂_SB = 2 ĝ², D̂_CB = 4/3 ĝ², ohraničené na [1, min(3√n, n/3)].
    Vráti (blok stacionárneho, blok kruhového blokového bootstrapu)."""
    kn = max(5, int(math.ceil(math.sqrt(math.log10(n)))))
    mmax = int(math.ceil(math.sqrt(n))) + kn
    rho = g[:, 1:mmax + kn + 1] / g[:, :1]
    c = 2 * math.sqrt(math.log10(n) / n)
    small = np.abs(rho) < c
    size = g.shape[0]
    mhat = np.full(size, mmax)
    run = np.zeros(size, dtype=np.int64)
    found = np.zeros(size, dtype=bool)
    for j in range(small.shape[1]):             # j = oneskorenie j+1
        run = np.where(small[:, j], run + 1, 0)
        hit = (run >= kn) & ~found
        mhat = np.where(hit, j + 1 - kn, mhat)
        found |= hit
    M = np.minimum(2 * np.maximum(mhat, 1), mmax)
    k = np.arange(-mmax, mmax + 1)
    x = np.abs(k)[None, :] / M[:, None]
    lam = np.where(x <= 0.5, 1.0, np.where(x <= 1.0, 2 * (1 - x), 0.0))
    gk = g[:, np.abs(k)]
    G = (lam * np.abs(k)[None, :] * gk).sum(axis=1)
    gh = (lam * gk).sum(axis=1)
    cap = min(3 * math.sqrt(n), n / 3)
    out = []
    for dd in (2 * gh ** 2, 4 / 3 * gh ** 2):      # D_SB, D_CB (Patton, Politis a White 2009)
        b = np.where(dd > 0, (2 * G ** 2 / np.where(dd > 0, dd, 1.0)) ** (1 / 3) * n ** (1 / 3), 1.0)
        out.append(np.clip(b, 1.0, cap))
    return out[0], out[1]


def _sb_t(mean: np.ndarray, gc: np.ndarray, b: np.ndarray, n: int) -> np.ndarray:
    """t s očakávaným rozptylom priemeru stacionárneho bootstrapu (Politis–Romano 1994, presný vzorec, bez Monte
    Carla): n·Var* = γ̂c₀ + 2 Σ_{k=1}^{n−1} (1 − k/n)(1 − 1/b)^k γ̂c_k (kruhové autokovariancie)."""
    k = np.arange(1, n)[None, :]
    q = np.clip(1.0 - 1.0 / b, 0.0, 1.0)[:, None]
    w = (1 - k / n) * np.exp(k * np.log(np.maximum(q, 1e-300)))
    return _hac_t(mean, gc, w, n)


def _cbb_t(mean: np.ndarray, gc: np.ndarray, b: np.ndarray, n: int) -> np.ndarray:
    """t s rozptylom priemeru kruhového blokového bootstrapu s blokom l = round(b): n·Var* = γ̂c₀ + 2 Σ_{k<l}
    (1 − k/l) γ̂c_k (presne pre n deliteľné l, inak aproximácia)."""
    L = np.maximum(np.rint(b), 1.0)
    kmax = int(L.max())
    k = np.arange(1, kmax + 1)[None, :]
    w = np.where(k < L[:, None], 1.0 - k / L[:, None], 0.0)
    return _hac_t(mean, gc, w, n)


_COS: dict[tuple[int, int], np.ndarray] = {}


def ewc_nu(T: int) -> int:
    """Počet kosínusových váh EWC: ν = ⌊0,4 T^{2/3}⌋ (Lazarus, Lewis, Stock a Watson 2018)."""
    return max(1, int(math.floor(0.4 * T ** (2 / 3))))


def _ewc_t(x: np.ndarray) -> np.ndarray:
    """EWC (equal-weighted cosine, fixed-b): Λ_j = √(2/T) Σ cos(πj(t − ½)/T) (x_t − x̄), Ω = (1/ν) Σ Λ_j²,
    t = x̄ / √(Ω/T); referencia t_ν."""
    T = x.shape[1]
    nu = ewc_nu(T)
    key = (T, nu)
    if key not in _COS:
        tt = np.arange(1, T + 1) - 0.5
        _COS[key] = math.sqrt(2.0 / T) * np.cos(np.pi * np.arange(1, nu + 1)[:, None] * tt[None, :] / T)
    m = x.mean(axis=1)
    lam = (x - m[:, None]) @ _COS[key].T
    om = (lam ** 2).mean(axis=1)
    return np.where(om > 0, m / np.sqrt(np.where(om > 0, om, 1.0) / T), 0.0)


def stats_all(r: np.ndarray, t: np.ndarray, t_req: float) -> dict[str, np.ndarray]:
    """Všetky štatistiky E1H pre vzorky (riadky r). Kľúče BASE sú surové; `_skew` je šikmosť (pravidlo šikmosti
    sa uplatní v `counts`). Deň aj mesiac sa určujú podľa uzavretia (otvorenie + 1 h), ako `vault.t_stats`."""
    size, n = r.shape
    mean = r.mean(axis=1)
    e = r - mean[:, None]
    g = _acov(e)
    gc = _acov(e, circular=True)
    v = e1.vec_stats(r, t, D)
    out: dict[str, np.ndarray] = {"tr": v["t_tr"], "mon": v["t_mon"]}
    lag = int(math.floor(4 * (n / 100) ** (2 / 9)))                 # produkčné pravidlo (vault.newey_west_t)
    out["nw"] = _hac_t(mean, g, 1 - np.arange(1, lag + 1) / (lag + 1), n)
    for L in (5, 20):
        out[f"nw{L}"] = _hac_t(mean, g, 1 - np.arange(1, L + 1) / (L + 1), n)
    rho = np.clip(g[:, 1] / np.where(g[:, 0] > 0, g[:, 0], 1.0), -0.97, 0.97)
    a1 = 4 * rho ** 2 / ((1 - rho) ** 2 * (1 + rho) ** 2)
    S = np.minimum(1.1447 * (a1 * n) ** (1 / 3), n / 2)              # Andrews (1991), AR(1), Bartlett
    kmax = int(max(1, math.floor(float(S.max()))))
    out["andrews"] = _hac_t(mean, g, _bartlett(np.floor(S), kmax, np.maximum(S, 1e-9)), n)
    # denné súčty (všetky kalendárne dni trezoru, deň bez obchodu = 0), NW pravidlo a EWC na počte dní
    t0, t1, _s, _m = e1._bounds(D)
    nd = int((t1 - t0) // 86400) + 1
    di = np.clip(((t + 3600.0 - t0) // 86400).astype(np.int64), 0, nd - 1)
    flat = (np.arange(size)[:, None] * nd + di).ravel()
    dsum = np.bincount(flat, weights=r.ravel(), minlength=size * nd).reshape(size, nd)
    dm = dsum.mean(axis=1)
    gd = _acov(dsum - dm[:, None])
    lag_d = int(math.floor(4 * (nd / 100) ** (2 / 9)))
    out["daily"] = _hac_t(dm, gd, 1 - np.arange(1, lag_d + 1) / (lag_d + 1), nd)
    out["ewc_daily"] = _ewc_t(dsum)
    out["ewc"] = _ewc_t(r)
    # n_eff (produkčné pravidlo alternatives.n_eff: do prvého ρ_k ≤ 0, najviac 20)
    rk = g[:, 1:21] / np.where(g[:, :1] > 0, g[:, :1], 1.0)
    keep = np.cumprod(rk > 0, axis=1).astype(bool)
    neff = n / (1 + 2 * np.where(keep, rk, 0.0).sum(axis=1))
    out["neff"] = v["t_tr"] * np.sqrt(neff / n)
    b_sb, b_cb = pw_block(g, n)
    out["sb"] = _sb_t(mean, gc, b_sb, n)
    out["cbb"] = _cbb_t(mean, gc, b_cb, n)
    for L in (5, 20):
        out[f"sb{L}"] = _sb_t(mean, gc, np.full(size, float(L)), n)
    out["_skew"] = v["skew"]
    out["_M"] = np.full(size, float(len(e1._bounds(D)[3])))
    out["_nd"] = np.full(size, float(nd))
    out["_rho1"], out["_block"], out["_andrews_S"] = rho, b_sb, S
    out["_lrv"] = np.full(size, float(n * np.mean(mean ** 2) / max(np.mean(g[:, 0]), 1e-300)))
    return out


def _sf(x: np.ndarray, ref: str, n: int, M: int, nd: int) -> np.ndarray:
    """P(Z ≥ x) pod referenčným rozdelením štatistiky (druhá vrstva)."""
    from scipy import stats

    df = {"n-1": n - 1, "M-1": M - 1, "nu": ewc_nu(n), "nu_d": ewc_nu(nd)}.get(ref)
    return stats.t.sf(x, df) if df else stats.norm.sf(x)


def layered(st: dict[str, np.ndarray], n: int) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
    """(vrstva 1: štatistika s pravidlom šikmosti na škále t s normálnym prahom, vrstva 2: p-hodnota z vlastného
    referenčného rozdelenia s tým istým pravidlom). Pravidlo šikmosti (produkcia, `vault`): pri šikmosti < −1 sa
    t zníži o 0,3 a pri n < 250 neprejde vôbec. Kombinácie min(a, b) = max p-hodnôt."""
    bad = st["_skew"] < -1
    never = bad & (n < 250)
    M, nd = int(st["_M"][0]), int(st["_nd"][0])
    l1: dict[str, np.ndarray] = {}
    l2: dict[str, np.ndarray] = {}
    for s in BASE:
        x = st[s] - 0.3 * bad
        l1[s] = np.where(never, -np.inf, x)
        l2[s] = np.where(never, 1.0, _sf(x, REF.get(s, "norm"), n, M, nd))
    for name, (a, b) in {"prod": ("tr", "mon"), "min_and_mon": ("andrews", "mon"), "min_sb_mon": ("sb", "mon"),
                         "min_ewc_mon": ("ewc", "mon")}.items():
        l1[name] = np.minimum(l1[a], l1[b])
        l2[name] = np.maximum(l2[a], l2[b])
    l1["prod_raw"] = np.minimum(st["tr"], st["mon"])
    l2["prod_raw"] = np.maximum(_sf(st["tr"], "n-1", n, M, nd), _sf(st["mon"], "M-1", n, M, nd))
    return l1, l2


def counts(st: dict[str, np.ndarray], t_req: float, n: int) -> dict[str, Any]:
    """Počty prekročení: vrstva 1 na mriežke X_GRID a presne pri 10⁻², 10⁻³ a t_req (normálny prah), vrstva 2
    (p ≤ α z vlastnej referencie) pri tých istých hladinách; spoločné s produkciou pri t_req v oboch vrstvách."""
    from scipy import stats

    l1, l2 = layered(st, n)
    a_req = float(stats.norm.sf(t_req))
    zc = {k: float(stats.norm.isf(a)) for k, a in LEVELS.items()}
    p1, p2 = l1["prod"] >= t_req, l2["prod"] <= a_req
    out: dict[str, Any] = {}
    for s in STATS:
        x, q = l1[s], l2[s]
        srt = np.sort(x)
        ge = len(x) - np.searchsorted(srt, X_GRID, side="left")
        out[s] = {"grid": ge.astype(int).tolist(), "treq": int((x >= t_req).sum()),
                  "both_prod": int(((x >= t_req) & p1).sum()),
                  **{k: int((x >= z).sum()) for k, z in zc.items()},
                  "p_treq": int((q <= a_req).sum()), "p_both_prod": int(((q <= a_req) & p2).sum()),
                  **{f"p_{k}": int((q <= a).sum()) for k, a in LEVELS.items()}}
    out["_diag"] = {"rho1_mean": float(np.mean(st["_rho1"])), "block_med_batch": float(np.median(st["_block"])),
                    "andrews_med_batch": float(np.median(st["_andrews_S"])), "lrv_ratio": float(st["_lrv"][0]),
                    "skew_bad": float(np.mean(st["_skew"] < -1))}
    return out


# ---------------------------------------------------------------- percentilový-t bootstrap (orientačne)

def sb_indices(n: int, b: float, B: int, rng: np.random.Generator) -> np.ndarray:
    """Indexy B replikácií stacionárneho bootstrapu (kruhovo, začiatok bloku rovnomerne, nový blok s p = 1/b)."""
    p = 1.0 / max(b, 1.0)
    start = rng.integers(0, n, (B, n))
    new = rng.random((B, n)) < p
    new[:, 0] = True
    pos = np.arange(n)[None, :]
    last = np.maximum.accumulate(np.where(new, pos, 0), axis=1)
    return (np.take_along_axis(start, last, 1) + (pos - last)) % n


def boot_reject(r: np.ndarray, rng: np.random.Generator, B: int = BOOT_B) -> dict[str, int]:
    """Percentilový-t: T = x̄ / se_NW (produkčné pravidlo); T* = (x̄* − x̄) / se*_NW pre B replikácií s blokom
    Politis–White; zamietnutie pri T > kvantile 1 − α z T* (α 0,05 a 0,01, jednostranne)."""
    size, n = r.shape
    lag = int(math.floor(4 * (n / 100) ** (2 / 9)))
    w = 1 - np.arange(1, lag + 1) / (lag + 1)

    def tnw(x: np.ndarray, center: np.ndarray) -> np.ndarray:
        m = x.mean(axis=1)
        g = _acov(x - m[:, None])
        s = g[:, 0] + 2 * (w * g[:, 1:lag + 1]).sum(axis=1)
        return np.where(s > 0, (m - center) / np.sqrt(np.maximum(s, 1e-300) / n), 0.0)

    t_obs = tnw(r, np.zeros(size))
    g = _acov(r - r.mean(axis=1, keepdims=True))
    blk, _cb = pw_block(g, n)
    rej = {"a05": 0, "a01": 0}
    for i in range(size):
        idx = sb_indices(n, float(blk[i]), B, rng)
        xs = r[i][idx]
        ts = tnw(xs, np.full(B, r[i].mean()))
        rej["a05"] += int(t_obs[i] > np.quantile(ts, 0.95))
        rej["a01"] += int(t_obs[i] > np.quantile(ts, 0.99))
    return rej


# ---------------------------------------------------------------- plán a úlohy

def plan() -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    for fi, fam in enumerate(FAM_ORDER):
        for n in N_GRID:
            jobs += [{"kind": "e1hnull", "fam": fam, "pf": 1.00, "n": n, "chunk": c, "size": NULL_CHUNK,
                      "seed": [PART["null"], fi, n, c]} for c in range(NULL_SIZE // NULL_CHUNK)]
        for pi, pf in enumerate(POW_PF):
            for n in POW_N:
                jobs += [{"kind": "e1hpow", "fam": fam, "pf": pf, "n": n, "chunk": c, "size": POW_CHUNK,
                          "seed": [PART["pow"], fi, n, pi, c]} for c in range(POW_SIZE // POW_CHUNK)]
    for fam in BOOT_FAMS:
        fi = FAM_ORDER.index(fam)
        jobs += [{"kind": "e1hboot", "fam": fam, "pf": 1.00, "n": BOOT_N, "chunk": c, "size": BOOT_CHUNK,
                  "seed": [PART["boot"], fi, BOOT_N, c]} for c in range(BOOT_SIZE // BOOT_CHUNK)]
    import json

    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return jobs


def run_job(job: dict[str, Any], root: int = SEED_ROOT) -> dict[str, Any]:
    from .e1 import exact_thresholds

    t_req = exact_thresholds()["prod"]
    part, *ix = job["seed"]
    rng = np.random.default_rng([root, part, len(ix), *ix])
    out: dict[str, Any] = {k: job[k] for k in ("kind", "fam", "pf", "n", "chunk", "size")}
    out["t_req"] = t_req
    if job["kind"] == "e1hboot":
        r, _t = generate(job["fam"], job["pf"], job["n"], job["size"], rng)
        out["boot"] = boot_reject(r, rng)
        return out
    acc: dict[str, Any] | None = None
    step = max(1, min(MAX_BATCH, int(2e6 // max(job["n"], 1100))))   # pamäť: dávka × max(n, dni trezoru)
    done = 0
    while done < job["size"]:
        m = min(step, job["size"] - done)
        r, t = generate(job["fam"], job["pf"], job["n"], m, rng)
        c = counts(stats_all(r, t, t_req), t_req, job["n"])
        if acc is None:
            acc = c
        else:
            for s in STATS:
                acc[s]["grid"] = [a + b for a, b in zip(acc[s]["grid"], c[s]["grid"])]
                for k in c[s]:
                    if k != "grid":
                        acc[s][k] += c[s][k]
            for k in acc["_diag"]:
                acc["_diag"][k] = (acc["_diag"][k] * done + c["_diag"][k] * m) / (done + m)
        done += m
    out["counts"] = acc
    return out
