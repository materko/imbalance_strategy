"""Statistical Engine (P8): metriky, časová závislosť a viacnásobné testovanie.

- HAC rozptyl je Newey–West; lag je väčší z predvoleného lagu `tester.vault.newey_west_t` a prekryvu horizontov.
- Rozptyl je väčší z HAC v poradí udalostí a jadra v čase barov (páry udalostí bližšie ako horizont, audit A2.1).
- Efektívna veľkosť vzorky pozorovaní je n × (rozptyl iid) / (HAC rozptyl), v rozsahu 1 až n.
- Efektívny počet skúšaných hypotéz je počet zhlukov mesačných radov variantov pri |ρ| > 0,5 (ako `register.n_eff`).
- Interval spoľahlivosti je z blokového bootstrapu v časovom poradí udalostí, blok = väčší z HAC lagu a 99. percentilu
  počtu udalostí v okne dvoch horizontov.
- Neprekrývajúce sa udalosti (odstup ≥ horizont) sa vyhodnotia zvlášť.
- Korekcia viacnásobného testovania je BHY z `tester.overfit.bhy_adjust`.
- DSR a PBO tu nie sú: ostávajú v procese validácie stratégie (§11.3 zadania).
- Prahy rozhodnutia sú v §19.4 smernice.
"""

from __future__ import annotations

import math
from statistics import NormalDist
from typing import Any, Sequence

import numpy as np

from ..overfit import bhy_adjust

__all__ = ["nw_lag", "overlap_lag", "hac", "bar_kernel_var", "describe", "block_bootstrap", "non_overlapping", "required_n",
           "n_eff_tests", "bhy_adjust", "monthly_means"]

_N = NormalDist()


def nw_lag(n: int) -> int:
    """Predvolený lag Newey–West ⌊4·(n/100)^(2/9)⌋ (ten istý ako `tester.vault.newey_west_t`)."""
    return int(math.floor(4 * (n / 100) ** (2 / 9))) if n > 0 else 0


def overlap_lag(idx: np.ndarray, horizon: int) -> int:
    """Koľko nasledujúcich udalostí sa typicky prekrýva s horizontom udalosti (95. percentil)."""
    if len(idx) < 2:
        return 0
    s = np.sort(np.asarray(idx))
    cnt = np.searchsorted(s, s + horizon, side="left") - np.arange(len(s)) - 1
    return int(np.percentile(cnt, 95))


def hac(x: np.ndarray, lag: int) -> tuple[float, float]:
    """(HAC rozptyl priemeru, iid rozptyl priemeru) s Bartlettovými váhami."""
    x = np.asarray(x, dtype="float64")
    n = len(x)
    if n < 2:
        return float("nan"), float("nan")
    e = x - x.mean()
    g0 = float(e @ e) / n
    s = g0
    for k in range(1, min(int(lag), n - 1) + 1):
        gk = float(e[k:] @ e[:-k]) / n
        s += 2 * (1 - k / (lag + 1)) * gk
    return max(s, 0.0) / n, g0 / n


def bar_kernel_var(x: np.ndarray, idx: np.ndarray, horizon: int) -> float:
    """Rozptyl priemeru zo súčtu krížových súčinov udalostí, ktorých signálne bary sú bližšie ako `horizon`.

    - Jadro je rovnomerné v čase barov, takže zachytí aj nepravidelné zhluky udalostí; `idx` je zoradené.
    - Súčet ide cez kumulatívne súčty: O(n log n) pri každom horizonte (kontrola C.5).
    """
    x = np.asarray(x, dtype="float64")
    idx = np.asarray(idx)
    n = len(x)
    if n < 2:
        return float("nan")
    e = x - x.mean()
    cs = np.concatenate([[0.0], np.cumsum(e)])
    lo = np.searchsorted(idx, idx - int(horizon) + 1, "left")        # prvá udalosť bližšie ako horizont
    cross = float(e @ (cs[np.arange(n)] - cs[lo]))
    return (float(e @ e) + 2 * cross) / n ** 2


def block_bootstrap(x: np.ndarray, block: int, b: int, seed: int) -> np.ndarray:
    """Priemery `b` vzoriek z kĺzavého blokového bootstrapu (bloky dĺžky `block` v poradí udalostí)."""
    x = np.asarray(x, dtype="float64")
    n = len(x)
    if n == 0 or int(b) <= 0:
        return np.array([])
    block = max(1, min(int(block), n))
    rng = np.random.default_rng(seed)
    k = int(math.ceil(n / block))
    starts = rng.integers(0, n - block + 1, size=(b, k))
    offs = np.arange(block)
    pos = (starts[:, :, None] + offs[None, None, :]).reshape(b, -1)[:, :n]
    return x[pos].mean(axis=1)


def non_overlapping(idx: np.ndarray, horizon: int) -> np.ndarray:
    """Maska udalostí s odstupom aspoň `horizon` barov od predošlej vybranej (v časovom poradí)."""
    keep = np.zeros(len(idx), dtype=bool)
    last = -10 ** 12
    for k in np.argsort(idx, kind="mergesort"):
        if idx[k] >= last + horizon:
            keep[k] = True
            last = idx[k]
    return keep


def required_n(sd: float, effect: float, alpha: float = 0.05, power: float = 0.8) -> float | None:
    """Počet nezávislých pozorovaní pre jednostranný test efektu `effect` so silou `power`."""
    if not effect or effect <= 0 or not sd or not math.isfinite(sd):
        return None
    return ((_N.inv_cdf(1 - alpha) + _N.inv_cdf(power)) * sd / effect) ** 2


def describe(x: np.ndarray, idx: np.ndarray, horizon: int, *, seed: int = 1, bootstrap: int = 1000,
             alpha: float = 0.05, greater: bool = True) -> dict[str, Any]:
    """Povinné metriky §11.1 pre rad výsledkov `x` udalostí so signálnymi barmi `idx`."""
    x = np.asarray(x, dtype="float64")
    ok = ~np.isnan(x)
    x, idx = x[ok], np.asarray(idx)[ok]
    order = np.argsort(idx, kind="mergesort")
    x, idx = x[order], idx[order]
    n = len(x)
    out: dict[str, Any] = {"n": int(n)}
    if n < 3:
        return out
    lag = max(nw_lag(n), overlap_lag(idx, horizon))
    var_hac, var_iid = hac(x, lag)
    var_bar = bar_kernel_var(x, idx, horizon)
    if math.isfinite(var_bar) and var_bar > var_hac:
        var_hac = var_bar
    cnt2 = np.searchsorted(idx, idx + 2 * horizon, side="left") - np.arange(n)
    block = max(lag, int(np.percentile(cnt2, 99)), 1)
    mean = float(x.mean())
    sd = float(x.std(ddof=1))
    se = math.sqrt(var_hac) if var_hac > 0 else float("nan")
    t = mean / se if se and math.isfinite(se) and se > 0 else 0.0
    m3 = float(((x - mean) ** 3).mean())
    m4 = float(((x - mean) ** 4).mean())
    var0 = float(((x - mean) ** 2).mean())
    boot = block_bootstrap(x, block, bootstrap, seed)
    lo, hi = (np.percentile(boot, [100 * alpha / 2, 100 * (1 - alpha / 2)]) if len(boot) else (np.nan, np.nan))
    centered = boot - mean
    p_boot = float((1 + np.sum(centered >= mean)) / (len(boot) + 1)) if greater else \
        float((1 + np.sum(np.abs(centered) >= abs(mean))) / (len(boot) + 1))
    srt = np.sort(x)[::-1]
    top = max(1, int(math.ceil(0.01 * n)))
    trimmed = float(srt[top:].mean()) if n > top else float("nan")
    total = float(x.sum())
    no = non_overlapping(idx, horizon)
    xo = x[no]
    t_no = None
    if len(xo) >= 3 and xo.std(ddof=1) > 0:
        t_no = float(xo.mean() / (xo.std(ddof=1) / math.sqrt(len(xo))))
    out.update({
        "n_eff": float(min(max(n * var_iid / var_hac, 1.0), n)) if var_hac > 0 else float(n),
        "hac_lag": int(lag), "bootstrap_block": int(block), "mean": mean, "median": float(np.median(x)), "sd": sd, "se": se,
        "skew": m3 / var0 ** 1.5 if var0 > 0 else 0.0, "kurtosis": m4 / var0 ** 2 - 3 if var0 > 0 else 0.0,
        "percentiles": {q: float(np.percentile(x, q)) for q in (5, 25, 50, 75, 95)},
        "hit_rate": float(np.mean(x > 0)), "effect_size": mean / sd if sd > 0 else 0.0, "t_hac": t,
        "p_hac": float(1 - _N.cdf(t)) if greater else float(2 * (1 - _N.cdf(abs(t)))),
        "p_hac_two_sided": float(2 * (1 - _N.cdf(abs(t)))), "p_bootstrap": p_boot,
        "ci": [float(lo), float(hi)], "ci_level": 1 - alpha,
        "mean_without_top1pct": trimmed, "top5_share": float(srt[:5].sum() / total) if total > 0 else None,
        "non_overlapping": {"n": int(len(xo)), "mean": float(xo.mean()) if len(xo) else None, "t": t_no},
    })
    return out


def monthly_means(x: np.ndarray, times: np.ndarray) -> dict[str, float]:
    """Priemer výsledku po kalendárnych mesiacoch (UTC) — rad variantu pre efektívny počet testov."""
    import pandas as pd

    ok = ~np.isnan(np.asarray(x, dtype="float64"))
    if not ok.any():
        return {}
    s = pd.Series(np.asarray(x, dtype="float64")[ok], index=pd.to_datetime(np.asarray(times)[ok], utc=True))
    g = s.groupby(s.index.strftime("%Y-%m")).mean()
    return {str(k): float(v) for k, v in g.items()}


def n_eff_tests(series: Sequence[dict[str, float]], rho: float = 0.5) -> int:
    """Počet zhlukov mesačných radov variantov pri |ρ| > rho (hltavo), podlaha N/50 — ako `register.n_eff`."""
    from ..register import _corr

    n = len(series)
    if n == 0:
        return 0
    months = sorted(set().union(*[set(s) for s in series]))
    reps: list[dict[str, float]] = []
    alone = 0
    for s in series:
        if not s:
            alone += 1
            continue
        for r in reps:
            if len(months) >= 6 and abs(_corr([s.get(k, 0.0) for k in months], [r.get(k, 0.0) for k in months])) > rho:
                break
        else:
            reps.append(s)
    return max(len(reps) + alone, math.ceil(n / 50))
