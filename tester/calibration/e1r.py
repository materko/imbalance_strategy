"""Výskumná fáza E1R (schválenie 16. 12. 2026): štatistické vlastnosti celej rodiny hypotéz trezoru — skutočné FWER
a FDR produkčnej korekcie (BHY pri m = k_eff + otvorenia + pozretia) a alternatív, jednorazovo aj postupne v čase.

Metodika: `docs/audity/2026-12-14-alternativy-smernice/29_METODIKA_E1R.md`. Svety ani vzorky obchodov sa nesimulujú:

* **rodina** = kľúče trezoru B jedného trhu (`tester/register/k_eff/<TRH>.json` z commitu, k0, k_eff a pozretia
  z commitnutého `vaults.json`); postupne aj hypotézy registra (varianty kľúča, neskoré kľúče mimo k0) a rast na
  1 000 hypotéz;
* **závislosť** t-štatistík = korelácia mesačného PnL kľúčov na L (gaussovská kopula; citlivostne t-kopula ν 4,
  slabšia, silnejšia, nezávislá, korelácia z druhej polovice L, kópie); varianty kľúča ρ_TF so svojím kľúčom;
* **marginály:** `exact` (p rovnomerné pri nule — čistá otázka multiplicity, primárne) a produkčné t z hotového E1
  (b15, garch, mk10, mk30: nulové z E1-N, výhodné z hlavnej mriežky E1);
* **čas:** hypotézy prichádzajú v poradí prvého zápisu v registri (kľúč z poľa `key` udalostí); trezor otvoria
  s pravdepodobnosťou q.

Seedy: `SeedSequence([3 600 000, časť, …])`; nezávisí od počtu procesov.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

SEED_ROOT = 3_600_000
PART = {"batch": 0, "seq": 1, "glob": 2, "val": 3}
ALPHA = 0.025                      # produkčná jednostranná hladina trezoru (smernica.rules.ALPHA)
MARKETS = ("MNQ", "6E", "BTC", "MGC", "MYM")       # ES má 3 kľúče — rodina sa nedá skúmať
PI1 = (0.0, 0.01, 0.05, 0.10, 0.20)
ALT_PF = (1.10, 1.22, 1.30, 1.42, 1.50)
MARGS = ("exact", "b15", "garch", "mk10", "mk30")
MARG_GROUPS = {"exact": ("exact",), "e1_nezavisle": ("b15", "garch"), "e1_zavisle": ("mk10", "mk30")}
DEPS = ("none", "half", "real", "strong", "split", "tcop", "dup")
DEPS_ALL_MARGS = ("none", "half", "real", "strong", "split")
DUP_SHARE = 0.19                   # podiel kópií (diagnostika L: 155 nadbytočných z 830) — stresová citlivosť
Q_OPEN = 0.30                      # P(hypotéza dôjde po trezor), E2: 0,28–0,36 (produkcia, T 0,80–1,50)
RHO_TF = 0.80                      # korelácia variantu (iný TF, -k17, -p16) so svojím kľúčom, primárne
GROWTH_TO = 1000
SEQ_SENS = ({"rho_tf": 0.5}, {"rho_tf": 0.95}, {"q": 0.05}, {"q": 1.0}, {"order": "random"})
SEQ_MARGS = ("exact", "b15", "mk10")
DRAWS_FW, DRAWS_ALT, DRAWS_SEQ_FW = 40_000, 10_000, 20_000
CHUNK = 5_000
NULL_N = (150, 690, 3000)
E1_N = (150, 300, 500, 690, 840, 1000, 1500, 2000, 2700, 3000)
HYP_CHECKPOINTS = (100, 300, 1000)
VAL_DRAWS, VAL_MONTHS = 200_000, 35
PROCS_BATCH = ("prod", "keff_only", "by_k", "bonf_k", "holm_k", "bh_k", "storey_k", "bonf_keff", "holm_keff",
               "bh_keff")
PAIRS_BATCH = (("keff_only", "by_k"), ("prod", "by_k"), ("keff_only", "bonf_k"))
PROCS_SEQ = ("prod_seq", "prod_seq_once", "keff_prefix", "keff_prefix_once", "lord", "saffron", "spend")
PAIRS_SEQ = (("prod_seq", "prod_seq_once"), ("prod_seq", "keff_prefix"))


# ---------------------------------------------------------------- vstupy (raz, do snapshotu)

def _months(series: list[dict[str, float]]) -> list[str]:
    from ..smernica.rules import full_months

    return full_months(series)


def _corr(series: dict[str, dict[str, float]], keys: list[str], months: list[str] | None = None) -> np.ndarray:
    """Pearsonova korelácia mesačného PnL (všetky mesiace, prázdny = 0); kľúč s < 6 mesiacmi s obchodom (v daných
    mesiacoch) nekoreluje s nikým (ako `smernica.rules.k_eff`). Najbližšia PSD matica orezaním vlastných čísel."""
    if months is None:
        months = _months([series[k] for k in keys if series.get(k)])
    ok = [k for k in keys if series.get(k) and sum(1 for m in months if series[k].get(m)) >= 6]
    C = np.eye(len(keys))
    if len(ok) >= 2:
        X = np.array([[series[k].get(m, 0.0) for m in months] for k in ok])
        sub = np.nan_to_num(np.corrcoef(X), nan=0.0)
        ix = [keys.index(k) for k in ok]
        C[np.ix_(ix, ix)] = sub
    np.fill_diagonal(C, 1.0)
    return _psd(C)


def _psd(C: np.ndarray) -> np.ndarray:
    w, V = np.linalg.eigh((C + C.T) / 2)
    C2 = (V * np.maximum(w, 1e-6)) @ V.T
    d = np.sqrt(np.diag(C2))
    C2 = C2 / d[:, None] / d[None, :]
    np.fill_diagonal(C2, 1.0)
    return C2


def _register_hyps(register_dir: Path, market: str) -> list[dict[str, Any]]:
    """Hypotézy trhu z registra: kľúč z poľa `key` udalostí (nie z mena súboru) a čas prvej udalosti."""
    out = []
    for p in sorted(register_dir.glob(f"{market.lower()}-*.jsonl")):
        key = t = None
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            key, t = key or e.get("key"), t or e.get("time")
            if key and t:
                break
        if key:
            out.append({"hyp": p.stem, "key": key, "time": t or "0000"})
    return out


def prepare(src_keff: Path, l_diag: Path, e1_runs: Path, register_dir: Path, vaults: dict[str, Any]) -> dict[str, Any]:
    """Všetko, čo úlohy potrebujú (deterministicky z commitnutých vstupov): rodiny trhov, hypotézy registra,
    spoločná matica cez trhy a marginály E1."""
    from datetime import date

    from ..register import K_EFF_ROLL_META, K_EFF_UNTESTABLE_META
    from ..register import MARKETS as REG_MARKETS
    from ..smernica.rules import k_eff as k_eff_rule

    ld = json.loads(l_diag.read_text(encoding="utf-8"))["rows"]
    per_year: dict[tuple[str, str], float] = {}
    for r in ld:
        if r.get("per_year") and r.get("key") and r.get("market"):
            k = (r["market"], r["key"])
            per_year[k] = max(per_year.get(k, 0.0), float(r["per_year"]))   # predloha = kľúč (najvyššia frekvencia)
    out: dict[str, Any] = {"markets": {}, "marg": {}}
    all_series: dict[str, dict[str, float]] = {}
    l_months: dict[str, list[str]] = {}
    for mk in MARKETS:
        series = json.loads((src_keff / f"{mk}.json").read_text(encoding="utf-8"))
        # meta kľúče súboru sérií nie sú stratégie; netestovateľné podľa §17 z k vypadnú (SMERNICA §20 bod 8)
        series.pop(K_EFF_ROLL_META, None)
        untestable = set(series.pop(K_EFF_UNTESTABLE_META, None) or [])
        for x in untestable:
            series.pop(x, None)
        keys = sorted(series)
        vm = vaults["markets"][mk]
        k0b = (vm.get("k0") or {}).get("B") or {}
        # odpočíta len kľúče z k0, ako `register.compute_k_eff`
        k0 = int(k0b.get("k") or len(keys) + len(untestable)) - len(untestable & set(k0b.get("keys") or untestable))
        units = max(0, k0 - len(keys))      # jednotky k bez kľúča (štúdie) sú vlastné zhluky od začiatku
        ke_calc = k_eff_rule(len(keys) + units, keys, series)["k_eff"]
        ke_comm = ((vm.get("k_eff") or {}).get("B") or {}).get("k_eff")
        peeks = sum(len(x.get("keys") or [1]) for x in (vm.get("peeks") or []) if "B" in (x.get("zones") or []))
        b0, b1 = REG_MARKETS[mk].B
        years = (date.fromisoformat(b1) - date.fromisoformat(b0)).days / 365.25
        nn = {k: per_year[(mk, k)] * years for k in keys if (mk, k) in per_year}
        n_fill = float(np.median(list(nn.values()))) if nn else 690.0

        def grid_n(n: float) -> int:
            return int(min(E1_N, key=lambda g: abs(math.log(g) - math.log(max(n, 1.0)))))

        months = _months([series[k] for k in keys if series.get(k)])
        half = months[len(months) // 2:]
        # hypotézy postupného režimu: legacy kľúč k0 bez hypotézy na trhu = 1 hypotéza od začiatku; kľúč k0
        # s hypotézami = jeho hypotézy; neskorý kľúč (mimo k0) = jeho hypotézy
        by_key: dict[str, list[dict[str, Any]]] = {}
        for h in _register_hyps(register_dir, mk):
            by_key.setdefault(h["key"], []).append(h)
        late = sorted(k for k in by_key if k not in series and k not in untestable)   # §17 kľúč nie je neskorý
        seq = []
        for i, k in enumerate(keys):
            hs = sorted(by_key.get(k) or [{"hyp": k, "time": "0000"}], key=lambda h: (h["time"], h["hyp"]))
            seq += [{"key": i, "late": -1, "variant": j, "time": h["time"]} for j, h in enumerate(hs)]
        for i, k in enumerate(late):
            hs = sorted(by_key[k], key=lambda h: (h["time"], h["hyp"]))
            seq += [{"key": -1, "late": i, "variant": j, "time": h["time"]} for j, h in enumerate(hs)]
        seq.sort(key=lambda h: (h["time"], h["key"], h["late"], h["variant"]))
        ke_prefix = []                      # k_eff kľúčov k0, ktoré doteraz prišli (+ jednotky), po každej hypotéze
        seen: list[str] = []
        cache: dict[int, int] = {}
        for h in seq:
            if h["key"] >= 0 and keys[h["key"]] not in seen:
                seen.append(keys[h["key"]])
            if len(seen) not in cache:
                cache[len(seen)] = k_eff_rule(len(seen) + units, seen, series)["k_eff"] if seen else max(units, 1)
            ke_prefix.append(cache[len(seen)])
        out["markets"][mk] = {
            "keys": keys, "corr": _corr(series, keys).round(6).tolist(),
            "corr_split": _corr(series, keys, half).round(6).tolist(),
            "n": [grid_n(nn.get(k, n_fill)) for k in keys], "n_late": grid_n(n_fill), "n_fill": n_fill,
            "units": units, "k_eff": int(ke_comm or ke_calc), "k_eff_calc": ke_calc, "k_eff_committed": ke_comm,
            "peeks": peeks, "vault_years": years, "no_l_diag": sum(1 for k in keys if k not in nn), "late": late,
            "seq": seq, "H": [len(v) for v in by_key.values()], "ke_prefix": ke_prefix,
            "no_date": sum(1 for h in seq if h["time"] == "0000")}
        for k in keys:
            all_series[f"{mk}|{k}"] = series[k]
        l_months[mk] = months
    out["global"] = _global_corr(out["markets"], all_series, l_months)
    null_cnt: dict[str, dict[int, list[float]]] = {}
    alt: dict[str, dict[str, list[float]]] = {}
    for line in e1_runs.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r.get("D", 36) != 36 or r.get("fam") not in MARGS or "error" in r:
            continue
        if r["kind"] == "e1null" and r["n"] in NULL_N:
            cur = null_cnt.setdefault(r["fam"], {}).setdefault(r["n"], [0.0] * (len(r["counts"]["min"]) + 1))
            for i, v in enumerate(r["counts"]["min"]):
                cur[i] += v
            cur[-1] += r["size"]
        elif r["kind"] == "e1main" and round(r["pf"], 2) in ALT_PF:
            i = r["fields"].index("t")
            alt.setdefault(r["fam"], {}).setdefault(f"{r['pf']:.2f}|{r['n']}", []).extend(
                x[i] for x in r["rec"] if x[i] is not None)
    for f in MARGS[1:]:
        out["marg"][f] = {"null": {str(n): [c / v[-1] for c in v[:-1]] for n, v in null_cnt[f].items()},
                          "null_size": {str(n): v[-1] for n, v in null_cnt[f].items()},
                          "alt": {k: sorted(v) for k, v in alt[f].items()}}
    out["marg"]["exact"] = {"null": None, "alt": out["marg"]["b15"]["alt"]}   # nula: t = z (p rovnomerné)
    return out


def _global_corr(markets: dict[str, Any], all_series: dict[str, dict[str, float]],
                 l_months: dict[str, list[str]]) -> dict[str, Any]:
    """Spoločná matica cez trhy (kontrola B, BB1): blok trhu = jeho vlastná `corr`; medzi dvoma trhmi Pearson len na
    spoločných mesiacoch ich L (kľúč s < 6 mesiacmi s obchodom v nich nekoreluje), bez spoločných mesiacov 0
    (MGC má L 2023–2025, ostatné do 2022); potom PSD."""
    keys = [f"{mk}|{k}" for mk in MARKETS for k in markets[mk]["keys"]]
    off = {}
    pos = 0
    for mk in MARKETS:
        off[mk] = pos
        pos += len(markets[mk]["keys"])
    C = np.eye(len(keys))
    for i, a in enumerate(MARKETS):
        na = len(markets[a]["keys"])
        C[off[a]:off[a] + na, off[a]:off[a] + na] = np.array(markets[a]["corr"])
        for b in MARKETS[i + 1:]:
            nb = len(markets[b]["keys"])
            common = sorted(set(l_months[a]) & set(l_months[b]))
            if len(common) < 6:
                continue
            ka = [f"{a}|{k}" for k in markets[a]["keys"]]
            kb = [f"{b}|{k}" for k in markets[b]["keys"]]
            sub = _corr(all_series, ka + kb, common)[:na, na:]
            C[off[a]:off[a] + na, off[b]:off[b] + nb] = sub
            C[off[b]:off[b] + nb, off[a]:off[a] + na] = sub.T
    # bloky trhov ostanú presne; ak spojená matica nie je PSD, medzitrhové bloky sa zmenšia faktorom λ ≤ 1 (bisekcia)
    within = np.zeros_like(C, dtype=bool)
    for mk in MARKETS:
        n = len(markets[mk]["keys"])
        within[off[mk]:off[mk] + n, off[mk]:off[mk] + n] = True
    floor = min(1e-6, float(np.linalg.eigvalsh(np.where(within, C, 0.0)).min())) - 1e-9   # bloky sú zaokrúhlené
    lam, lo, hi = 1.0, 0.0, 1.0
    if np.linalg.eigvalsh(C).min() < floor:
        for _ in range(30):
            lam = (lo + hi) / 2
            if np.linalg.eigvalsh(np.where(within, C, lam * C)).min() >= floor:
                lo = lam
            else:
                hi = lam
        lam = lo
    return {"keys": keys, "corr": np.where(within, C, lam * C).round(6).tolist(), "cross_scale": lam}


# ---------------------------------------------------------------- marginály

def _null_t(u: np.ndarray, surv: np.ndarray) -> np.ndarray:
    """t z nulovej krivky prekročení S(x) = P(t ≥ x) na mriežke 0,00 … 6,00: t = inf{x: S(x) ≤ 1 − u} (lineárne
    medzi bodmi); pod mriežkou (1 − u > S(0)) −1 (pod každým prahom), nad ňou 7 (nad každým prahom)."""
    from .e1 import X_GRID

    tail = 1.0 - u
    s = np.asarray(surv)
    idx = np.searchsorted(-s, -tail, side="left")
    out = np.full(u.shape, -1.0)
    inside = (idx > 0) & (idx < len(s))
    i = idx[inside]
    s0, s1 = s[i - 1], s[i]
    frac = np.where(s0 > s1, (s0 - tail[inside]) / np.where(s0 > s1, s0 - s1, 1.0), 0.0)
    out[inside] = X_GRID[i - 1] + frac * (X_GRID[i] - X_GRID[i - 1])
    out[idx >= len(s)] = 7.0
    out[(idx == 0) & (tail <= s[0])] = X_GRID[0]
    return out


def _alt_t(u: np.ndarray, sorted_t: np.ndarray) -> np.ndarray:
    n = len(sorted_t)
    pos = np.clip(u * n - 0.5, 0, n - 1)
    lo = np.floor(pos).astype(int)
    hi = np.minimum(lo + 1, n - 1)
    return sorted_t[lo] + (pos - lo) * (sorted_t[hi] - sorted_t[lo])


def _p(t: np.ndarray) -> np.ndarray:
    from scipy.special import ndtr

    return 1.0 - ndtr(t)


def _to_t(z: np.ndarray, is_alt: np.ndarray, pf: np.ndarray, ns: list[int], marg: dict[str, Any],
          exact: bool) -> np.ndarray:
    """t z latentných z (stĺpce = hypotézy s N `ns`): nula — exact t = z, inak krivka E1-N; výhodná — kvantily E1."""
    from scipy.special import ndtr

    U = ndtr(z)
    t = np.empty_like(z)
    for col, n in enumerate(ns):
        nul = ~is_alt[:, col]
        if exact:
            t[nul, col] = z[nul, col]
        else:
            nn = min(NULL_N, key=lambda g: abs(math.log(g) - math.log(n)))
            t[nul, col] = _null_t(U[nul, col], np.array(marg["null"][str(nn)]))
        for a in ALT_PF:
            sel = is_alt[:, col] & (pf[:, col] == a)
            if sel.any():
                t[sel, col] = _alt_t(U[sel, col], np.array(marg["alt"][f"{a:.2f}|{n}"]))
    return t


# ---------------------------------------------------------------- korekcie

def _c(m: int) -> float:
    return float(sum(1.0 / i for i in range(1, m + 1)))


def step_up(p: np.ndarray, m: int, alpha: float, *, by: bool = True) -> np.ndarray:
    """Step-up BH/BY s menovateľom m (môže byť menší alebo väčší ako počet p-hodnôt) a poradím najviac min(m, k):
    R = max{r: #(p ≤ α r / (m c)) ≥ r}; zamietni p ≤ α R / (m c). Riadky = rodiny."""
    c = _c(m) if by else 1.0
    srt = np.sort(p, axis=1)
    r = np.arange(1, min(m, p.shape[1]) + 1)
    h = alpha * r / (m * c)
    ok = srt[:, : len(r)] <= h[None, :]
    R = np.where(ok.any(axis=1), len(r) - np.argmax(ok[:, ::-1], axis=1), 0)
    thr = np.where(R > 0, alpha * R / (m * c), -1.0)
    return p <= thr[:, None]


def holm(p: np.ndarray, m: int, alpha: float) -> np.ndarray:
    """Holm s menovateľom m: j-té najmenšie p porovná s α / max(m − j + 1, 1), zastaví pri prvom neúspechu."""
    o = np.argsort(p, axis=1)
    srt = np.take_along_axis(p, o, 1)
    j = np.arange(p.shape[1])
    ok = srt <= alpha / np.maximum(m - j, 1)[None, :]
    keep = np.cumprod(ok, axis=1).astype(bool)
    rej = np.zeros_like(p, dtype=bool)
    np.put_along_axis(rej, o, keep, 1)
    return rej


def storey(p: np.ndarray, alpha: float, lam: float = 0.5, m: int | None = None) -> np.ndarray:
    """Storey (konečná verzia s +1) s menovateľom m ≥ počet p; chýbajúcich m − počet (jednotky bez kľúča) má p = 1."""
    k = m or p.shape[1]
    pi0 = np.minimum(1.0, ((p > lam).sum(axis=1) + (k - p.shape[1]) + 1) / ((1 - lam) * k))
    srt = np.sort(p, axis=1)
    r = np.arange(1, p.shape[1] + 1)
    ok = srt <= alpha * r[None, :] / (k * pi0[:, None])
    R = np.where(ok.any(axis=1), len(r) - np.argmax(ok[:, ::-1], axis=1), 0)
    thr = np.where(R > 0, alpha * R / (k * pi0), -1.0)
    return p <= thr[:, None]


def batch_rejections(p: np.ndarray, mk: dict[str, Any]) -> dict[str, np.ndarray]:
    """Jednorazovo: všetkých kľúčov otvorí trezor (k = kľúče + jednotky bez kľúča). `prod` = produkcia
    (`register.k_eff_of`: k_eff + všetky otvorenia + pozretia, `bhy_t_req` s ostatnými otvorenými); `keff_only` =
    BHY pri m = k_eff (otázka platnosti k_eff); `*_keff` pri m < k sú len diagnostika."""
    k = p.shape[1] + mk["units"]
    ke = mk["k_eff"]
    return {"prod": step_up(p, ke + p.shape[1] + mk["peeks"], ALPHA), "keff_only": step_up(p, ke, ALPHA),
            "by_k": step_up(p, k, ALPHA), "bonf_k": p <= ALPHA / k, "holm_k": holm(p, k, ALPHA),
            "bh_k": step_up(p, k, ALPHA, by=False), "storey_k": storey(p, ALPHA, m=k),
            "bonf_keff": p <= ALPHA / ke, "holm_keff": holm(p, ke, ALPHA), "bh_keff": step_up(p, ke, ALPHA, by=False)}


def _gamma(n: int) -> np.ndarray:
    """γ_j LORD++ / SAFFRON (Javanmard–Montanari 2018, Ramdas a kol. 2018): γ_j = 0,0772 log(max(j, 2)) /
    (j e^{√log j}); súčet cez nekonečný rad ≤ 1."""
    j = np.arange(1, n + 1, dtype=float)
    return 0.07720838 * np.log(np.maximum(j, 2)) / (j * np.exp(np.sqrt(np.log(j))))


_HARM = np.concatenate([[0.0], np.cumsum(1.0 / np.arange(1, 20001))])


def bhy_reject(pi: np.ndarray, srt: np.ndarray, m: np.ndarray) -> np.ndarray:
    """Produkčné `smernica.rules.bhy_t_req` vektorovo a bez slučky cez r: iné = zoradené p otvorených (inf = nie;
    najviac m − 1 najmenších); r* = najväčšie r ≤ m s #(iné ≤ h_r) ≥ r − 1, h_r = α r/(m c(m)); zamietni p ≤ h_{r*}.

    Ekvivalentne: zamietni, ak r₀ = ⌈p m c/α⌉ ≤ 1, alebo ak g(r) = #(iné ≤ h_r) − r + 1 ≥ 0 pre niektoré r ∈ [r₀, m];
    g medzi skokmi # klesá, preto stačí r₀ a body s_j = ⌈p_(j) m c/α⌉ (j-té najmenšie iné, j ≤ m − 1)."""
    m = np.maximum(np.asarray(m).astype(int), 1)
    scale = m * _HARM[m] / ALPHA
    r0 = np.maximum(np.ceil(pi * scale), 1.0)
    rej = r0 <= 1
    if srt.shape[1]:
        fin = np.isfinite(srt)
        j = np.arange(1, srt.shape[1] + 1)[None, :]
        s = np.ceil(np.where(fin, srt, 1e9) * scale[:, None])
        cnt0 = np.minimum((fin & (s <= r0[:, None])).sum(axis=1), m - 1)
        rej = rej | ((r0 <= m) & (cnt0 >= r0 - 1))
        rj = np.maximum(r0[:, None], s)
        rej = rej | (fin & (j <= (m - 1)[:, None]) & (rj <= m[:, None]) & (j >= rj - 1)).any(axis=1)
    return rej


def seq_rejections(p: np.ndarray, opened: np.ndarray, mk: dict[str, Any], ke_prefix: list[int],
                   late_alone: list[int]) -> dict[str, np.ndarray]:
    """Postupné otváranie (stĺpce = hypotézy v poradí príchodu); otvorená sa rozhodne pri otvorení a rozhodnutie
    platí.

    * prod_seq: produkcia — m = k_eff (zamrznuté, commitnuté) + otvorenia vrátane aktuálneho + pozretia; iné =
      doterajšie otvorené (`register.k_eff_of`, `bhy_t_req`);
    * prod_seq_once: m = k_eff + pozretia (otvorenie sa nezapočíta);
    * keff_prefix: m = k_eff kľúčov k0, ktoré doteraz prišli, + neskoré kľúče ako vlastné zhluky + otvorenia;
    * keff_prefix_once: to isté bez otvorení;
    * lord: LORD++, W₀ = α/2; saffron: SAFFRON λ 0,5, W₀ = α/2; spend: α γ_j (otvorené v poradí)."""
    D, k = p.shape
    out = {s: np.zeros((D, k), dtype=bool) for s in PROCS_SEQ}
    hist = np.full((D, k), np.inf)
    n_open = np.zeros(D, dtype=int)
    g = _gamma(k + 2)
    w0, lam = ALPHA / 2, 0.5
    rej_t: list[list[int]] = [[] for _ in range(D)]
    saf_t: list[list[int]] = [[] for _ in range(D)]
    saf_c: list[list[int]] = [[] for _ in range(D)]
    ke, pk = mk["k_eff"], mk["peeks"]
    zero = np.zeros(D, dtype=int)

    def gam(i: int) -> float:
        return float(g[i - 1]) if i >= 1 else 0.0

    for i in range(k):
        op = opened[:, i]
        pi = p[:, i]
        srt = np.sort(hist[:, :i], axis=1) if i else np.zeros((D, 0))
        cur = n_open + 1                                  # otvorenia vrátane aktuálneho
        for name, m in (("prod_seq", ke + cur + pk), ("prod_seq_once", ke + pk + zero),
                        ("keff_prefix", ke_prefix[i] + late_alone[i] + cur),
                        ("keff_prefix_once", ke_prefix[i] + late_alone[i] + zero)):
            out[name][:, i] = bhy_reject(pi, srt, m) & op
        for d in np.nonzero(op)[0]:
            j = int(n_open[d]) + 1
            x = float(pi[d])
            out["spend"][d, i] = x <= ALPHA * gam(j)
            ts = rej_t[d]
            a = gam(j) * w0 + ((ALPHA - w0) * gam(j - ts[0]) if ts else 0.0) + ALPHA * sum(gam(j - t) for t in ts[1:])
            if x <= a:
                out["lord"][d, i] = True
                ts.append(j)
            st, cd = saf_t[d], saf_c[d]

            def cplus(t0: int) -> int:
                return sum(1 for c in cd if t0 < c < j)

            a = (1 - lam) * (w0 * gam(j - cplus(0)) + ((ALPHA - w0) * gam(j - st[0] - cplus(st[0])) if st else 0.0)
                             + ALPHA * sum(gam(j - t - cplus(t)) for t in st[1:]))
            a = min(lam, a)
            if x <= lam:
                cd.append(j)
            if x <= a:
                out["saffron"][d, i] = True
                st.append(j)
        hist[:, i] = np.where(op, pi, np.inf)
        n_open += op
    return out


# ---------------------------------------------------------------- latentné z

def _factor(C: np.ndarray) -> np.ndarray:
    """F s F Fᵀ = C (vlastný rozklad, záporné vlastné čísla zo zaokrúhlenia → 0); stabilnejšie ako Cholesky."""
    w, V = np.linalg.eigh((C + C.T) / 2)
    return V * np.sqrt(np.maximum(w, 0.0))


def _draw_z(C: np.ndarray, size: int, rng: np.random.Generator, tcop: bool) -> np.ndarray:
    z = rng.standard_normal((size, C.shape[0])) @ _factor(C).T
    if tcop:                                   # t-kopula ν 4: z / √(χ²₄/4) → CDF t₄ → späť na normálnu škálu
        from scipy import stats

        w = np.sqrt(rng.chisquare(4, size) / 4)[:, None]
        return stats.norm.isf(np.clip(stats.t.sf(z / w, 4), 1e-300, 1.0))
    return z


def _dep_matrix(mk: dict[str, Any], dep: str) -> np.ndarray:
    C = np.array(mk["corr_split"] if dep == "split" else mk["corr"])
    eye = np.eye(C.shape[0])
    if dep == "none":
        return eye
    if dep == "half":
        return _psd(eye + 0.5 * (C - eye))
    if dep == "strong":
        return _psd(np.clip(eye + 1.5 * (C - eye), -0.99, 0.99) * (1 - eye) + eye)
    return C


def _assign_alt(D: int, n_units: int, pi1: float, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Výhodné jednotky (kľúče): round(π₁ · n) náhodných v každej rodine, PF rovnomerne z ALT_PF."""
    is_alt = np.zeros((D, n_units), dtype=bool)
    pf = np.zeros((D, n_units))
    na = int(round(pi1 * n_units))
    if na:
        for d in range(D):
            a = rng.choice(n_units, na, replace=False)
            is_alt[d, a] = True
            pf[d, a] = rng.choice(ALT_PF, na)
    return is_alt, pf


def _metrics(rej: np.ndarray, is_alt: np.ndarray) -> dict[str, Any]:
    V = (rej & ~is_alt).sum(axis=1)
    S = (rej & is_alt).sum(axis=1)
    R = V + S
    fdp = np.where(R > 0, V / np.maximum(R, 1), 0.0)
    m1 = is_alt.sum(axis=1)
    pw = np.where(m1 > 0, S / np.maximum(m1, 1), 0.0)
    return {"fw": int((V >= 1).sum()), "fdp": float(fdp.sum()), "fdp2": float((fdp ** 2).sum()),
            "pw": float(pw.sum()), "R": float(R.sum()), "V": float(V.sum())}


def _pairs(rej: dict[str, np.ndarray], is_alt: np.ndarray, pairs: tuple) -> dict[str, dict[str, int]]:
    """Párové FWER: n10 = rodiny s falošným schválením len v a, n01 len v b, n11 v oboch."""
    out = {}
    for a, b in pairs:
        fa = (rej[a] & ~is_alt).any(axis=1)
        fb = (rej[b] & ~is_alt).any(axis=1)
        out[f"{a}|{b}"] = {"n10": int((fa & ~fb).sum()), "n01": int((~fa & fb).sum()), "n11": int((fa & fb).sum())}
    return out


# ---------------------------------------------------------------- úlohy

def _inputs() -> dict[str, Any]:
    import os

    return json.loads(Path(os.environ["CALIBRATION_E1R_INPUTS"]).read_text(encoding="utf-8"))


def run_job(job: dict[str, Any], inputs: dict[str, Any] | None = None, root: int = SEED_ROOT) -> dict[str, Any]:
    inputs = inputs or _inputs()
    part, *ix = job["seed"]
    rng = np.random.default_rng([root, part, len(ix), *ix])
    res: dict[str, Any] = {k: job[k] for k in job if k not in ("seed", "key")}
    if job["kind"] == "e1rval":
        return {**res, **validate(inputs, job, rng)}
    if job["kind"] == "e1rglob":
        return {**res, **_glob(inputs, job, rng)}
    mk = inputs["markets"][job["market"]]
    marg = inputs["marg"][job["marg"]]
    exact = job["marg"] == "exact"
    D = job["size"]
    k0 = len(mk["keys"])
    if job["kind"] == "e1rbatch":
        base = list(range(k0))
        if job["dep"] == "dup":            # stres: 19 % kľúčov ešte raz (ρ = 1, tá istá pravda); k sa zväčší
            base = base + sorted(rng.choice(k0, int(round(DUP_SHARE * k0)), replace=False).tolist())
        C = _dep_matrix(mk, "real" if job["dep"] in ("tcop", "dup") else job["dep"])
        z = _draw_z(C, D, rng, job["dep"] == "tcop")[:, base]
        a0, f0 = _assign_alt(D, k0, job["pi1"], rng)
        is_alt, pf = a0[:, base], f0[:, base]
        t = _to_t(z, is_alt, pf, [mk["n"][b] for b in base], marg, exact)
        rej = batch_rejections(_p(t), mk)
        res.update(k=len(base) + mk["units"], k_eff=mk["k_eff"], m1=int(is_alt.sum()),
                   proc={s: _metrics(r, is_alt) for s, r in rej.items()}, pairs=_pairs(rej, is_alt, PAIRS_BATCH))
        return res
    # ---- postupne: hypotézy registra (varianty kľúča, neskoré kľúče), voliteľne rast na GROWTH_TO
    rho_tf, q, order = job.get("rho_tf", RHO_TF), job.get("q", Q_OPEN), job.get("order", "register")
    seq = [dict(h) for h in mk["seq"]]
    n_late = len(mk["late"])
    if job.get("growth") == "1000":         # ďalšie neskoré kľúče s počtom hypotéz z rozdelenia registra, na koniec
        Hs = np.array(mk["H"])
        while len(seq) < GROWTH_TO:
            h = int(rng.choice(Hs))
            seq += [{"key": -1, "late": n_late, "variant": j, "time": "9999"} for j in range(h)]
            n_late += 1
        seq = seq[:GROWTH_TO]
    reg_len = len(mk["seq"])
    if order == "random":
        seq = [seq[i] for i in rng.permutation(len(seq))]
    k = len(seq)
    zk = _draw_z(_dep_matrix(mk, "real"), D, rng, False)   # kľúče k0 (korelované)
    zl = rng.standard_normal((D, n_late))               # neskoré kľúče (bez radu na L → nezávislé)
    a0, f0 = _assign_alt(D, k0 + n_late, job["pi1"], rng)  # výhoda patrí kľúču, varianty ju zdieľajú
    z = np.empty((D, k))
    is_alt = np.empty((D, k), dtype=bool)
    pf = np.empty((D, k))
    ns: list[int] = []
    ke_pref: list[int] = []
    late_alone: list[int] = []
    seen_k0: set[int] = set()
    seen_late: set[int] = set()
    full = mk["ke_prefix"][-1]
    for i, h in enumerate(seq):
        if h["key"] >= 0:
            seen_k0.add(h["key"])
            base_z, u = zk[:, h["key"]], h["key"]
            ns.append(mk["n"][h["key"]])
        else:
            seen_late.add(h["late"])
            base_z, u = zl[:, h["late"]], k0 + h["late"]
            ns.append(mk["n_late"])
        # k_eff prefixu: z prepočtu pri príprave (poradie registra); pri náhodnom poradí úmerne počtu kľúčov k0
        if order == "random":
            ke_pref.append(max(mk["units"], int(round(len(seen_k0) / max(k0, 1) * full))))
        else:
            ke_pref.append(mk["ke_prefix"][min(i, reg_len - 1)])
        late_alone.append(len(seen_late))
        z[:, i] = base_z if h["variant"] == 0 else rho_tf * base_z + math.sqrt(1 - rho_tf ** 2) * rng.standard_normal(D)
        is_alt[:, i] = a0[:, u]
        pf[:, i] = f0[:, u]
    t = _to_t(z, is_alt, pf, ns, marg, exact)
    opened = rng.random((D, k)) < q
    rej = seq_rejections(_p(t), opened, mk, ke_pref, late_alone)
    res.update(k=k, k_eff=mk["k_eff"], m1=int(is_alt.sum()), opened_mean=float(opened.sum(axis=1).mean()),
               proc={s: _metrics(r, is_alt) for s, r in rej.items()}, pairs=_pairs(rej, is_alt, PAIRS_SEQ))
    res["checkpoints"] = {str(c): {s: _metrics(r[:, :c], is_alt[:, :c]) for s, r in rej.items()}
                          for c in (*[x for x in HYP_CHECKPOINTS if x < k], k)}   # po prvých c hypotézach
    return res


def _glob(inputs: dict[str, Any], job: dict[str, Any], rng: np.random.Generator) -> dict[str, Any]:
    """Globálne FWER cez 5 trhov: spoločná kopula všetkých kľúčov (`_global_corr`: bloky trhov presne, medzi trhmi
    spoločné mesiace L × λ), každý trh rozhoduje svojou korekciou; FWER = falošné schválenie v aspoň jednom trhu."""
    g = inputs["global"]
    D = job["size"]
    z = _draw_z(np.array(g["corr"]), D, rng, False)
    out: dict[str, Any] = {"markets": {}}
    any_fw = {s: np.zeros(D, dtype=bool) for s in ("prod", "keff_only", "by_k")}
    for name in MARKETS:
        mk = inputs["markets"][name]
        cols = [g["keys"].index(f"{name}|{k}") for k in mk["keys"]]
        is_alt, pf = _assign_alt(D, len(cols), job["pi1"], rng)
        rej = batch_rejections(_p(_to_t(z[:, cols], is_alt, pf, mk["n"], inputs["marg"]["exact"], True)), mk)
        for s in any_fw:
            f = (rej[s] & ~is_alt).any(axis=1)
            any_fw[s] |= f
            out["markets"].setdefault(name, {})[s] = int(f.sum())
    out["global_fw"] = {s: int(v.sum()) for s, v in any_fw.items()}
    return out


# ---------------------------------------------------------------- overenie kopuly

def validate(inputs: dict[str, Any], job: dict[str, Any], rng: np.random.Generator) -> dict[str, Any]:
    """Overenie tvaru kopuly na jednom trhu: (A) priamo — mesačné PnL kľúčov ako viacrozmerné t₄ s koreláciou `real`
    na 35 mesiacoch, mesačné t každého kľúča; (B) kopula — gaussovská a t₄ na tých istých koreláciách s marginálom
    z (A). Porovnajú sa FWER Bonferroniho (k), produkcie (k_eff + k + pozretia), BHY pri k_eff a podiel rodín
    s ≥ 2 prekročeniami pri 1,96 / 2,58 / 3,09. Predpoklad „korelácia t ≈ korelácia PnL na L“ overuje závislosť
    `split`, nie toto."""
    from scipy import stats

    mk = inputs["markets"][job["market"]]
    C = np.array(mk["corr"])
    k = C.shape[0]
    D = job["size"]
    L = _factor(C)
    tm = np.empty((D, k))
    for d0 in range(0, D, 500):
        b = min(500, D - d0)
        z = rng.standard_normal((b, VAL_MONTHS, k)) @ L.T
        w = np.sqrt(rng.chisquare(4, (b, VAL_MONTHS, 1)) / 4)
        x = z / w
        m, s = x.mean(axis=1), x.std(axis=1, ddof=1)
        tm[d0:d0 + b] = m / s * math.sqrt(VAL_MONTHS)
    pooled = np.sort(tm.ravel())
    gauss = _alt_t(stats.norm.cdf(rng.standard_normal((D, k)) @ L.T), pooled)
    wt = np.sqrt(rng.chisquare(4, D) / 4)[:, None]
    tcop = _alt_t(stats.t.cdf((rng.standard_normal((D, k)) @ L.T) / wt, 4), pooled)
    out: dict[str, Any] = {}
    kk = k + mk["units"]
    for name, T in (("direct", tm), ("gauss", gauss), ("tcop", tcop)):
        p = _p(T)
        out[name] = {"fw_bonf": int((p <= ALPHA / kk).any(axis=1).sum()),
                     "fw_prod": int(step_up(p, mk["k_eff"] + k + mk["peeks"], ALPHA).any(axis=1).sum()),
                     "fw_keff": int(step_up(p, mk["k_eff"], ALPHA).any(axis=1).sum()),
                     **{f"ge2_{c}": int(((T >= c).sum(axis=1) >= 2).sum()) for c in (1.96, 2.58, 3.09)}}
    return out


# ---------------------------------------------------------------- plán

def plan() -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []

    def add(kind: str, n: int, seed: list[int], **kw: Any) -> None:
        jobs.extend({"kind": kind, **kw, "chunk": c, "size": CHUNK, "seed": [*seed, c]} for c in range(n // CHUNK))

    for mi, mk in enumerate(MARKETS):
        for pi_i, pi1 in enumerate(PI1):
            for di, dep in enumerate(DEPS):
                for gi, mg in enumerate(MARGS):
                    if dep not in DEPS_ALL_MARGS and mg not in ("exact", "b15", "mk10"):
                        continue
                    add("e1rbatch", DRAWS_FW if pi1 == 0 else DRAWS_ALT, [PART["batch"], mi, pi_i, di, gi],
                        market=mk, pi1=pi1, dep=dep, marg=mg)
            for gi, mg in enumerate(SEQ_MARGS):
                for gr_i, growth in enumerate(("now", "1000")):
                    add("e1rseq", DRAWS_SEQ_FW if pi1 == 0 else DRAWS_ALT, [PART["seq"], mi, pi_i, gi, gr_i, 0],
                        market=mk, pi1=pi1, marg=mg, growth=growth)
            if pi1 in (0.0, 0.10):
                for si, sens in enumerate(SEQ_SENS, 1):
                    add("e1rseq", DRAWS_SEQ_FW if pi1 == 0 else DRAWS_ALT, [PART["seq"], mi, pi_i, 0, 0, si],
                        market=mk, pi1=pi1, marg="exact", growth="now", **sens)
        add("e1rval", VAL_DRAWS, [PART["val"], mi], market=mk)
    for pi_i, pi1 in enumerate((0.0, 0.10)):
        add("e1rglob", DRAWS_FW, [PART["glob"], pi_i], pi1=pi1, marg="exact", dep="real")
    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return jobs
