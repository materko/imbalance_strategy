"""Baseline Engine (P7): kontrolné vzorky pre nulovú hypotézu.

- Kontrolná vzorka berie bary z tej istej množiny ako udalosti: trh, TF, horizont, úplné pozorovanie, bez rolovania.
- Každý vylosovaný bar dostane smer skutočnej udalosti, takže pomer long a short ostane.
- Metrika je tá istá funkcia `BarOutcomes.values` ako pri udalostiach, vrátane nákladov.
- `random`: náhodné bary.
- `hour_matched`: náhodné bary v tej istej hodine New York ako udalosť.
- `vol_matched`: náhodné bary v tom istom decile percentilu ATR (kauzálny výpočet).
- `unconditional`: priemer metriky cez všetky bary so zmesou smerov udalostí (zahŕňa jednoduchý benchmark).
- `time_shift`: udalosti posunuté o pevný počet barov (citlivosť na načasovanie, bez p-hodnoty).
- `circular_shift`: celé časové poradie udalostí posunuté o náhodný počet barov (bloková permutácia, drží zhluky).
- `regime_matched`: náhodné bary v tej istej bunke volatilita × trend (`tester.research.regimes.regime_bucket`).
- `random`, `hour_matched`, `vol_matched` a `regime_matched` losujú bary nezávisle, takže zhluky udalostí nedržia;
  ich p-hodnota je pri zhlukoch príliš malá a jedinú kontrolu so zhlukmi dáva povinný `circular_shift` (audit A2.2).
- Výstup je excess = výsledok udalostí − výsledok kontrolnej vzorky a jednostranná empirická p-hodnota.
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np

from .outcome import BarOutcomes

__all__ = ["run", "SHIFTS"]

SHIFTS = (-20, -10, -5, -3, -2, -1, 1, 2, 3, 5, 10, 20)
_CHUNK = 200


def _dist(obs: float, null: np.ndarray) -> dict[str, Any]:
    null = null[~np.isnan(null)]
    if len(null) == 0:
        return {"iterations": 0}
    return {"iterations": int(len(null)), "null_mean": float(null.mean()), "null_sd": float(null.std(ddof=1)) if len(null) > 1 else 0.0,
            "null_p05": float(np.percentile(null, 5)), "null_p95": float(np.percentile(null, 95)),
            "excess": float(obs - null.mean()), "p_value": float((1 + np.sum(null >= obs)) / (len(null) + 1))}


def _sample_means(bo: BarOutcomes, metric: str, pools: Sequence[np.ndarray], dirs: np.ndarray, iterations: int,
                  rng: np.random.Generator) -> np.ndarray:
    """Priemer metriky pre `iterations` vzoriek; udalosť k sa losuje z `pools[k]`."""
    out = np.empty(iterations)
    groups: dict[int, list[int]] = {}
    for k, p in enumerate(pools):
        groups.setdefault(id(p), []).append(k)
    pool_of = {id(p): p for p in pools}
    done = 0
    while done < iterations:
        it = min(_CHUNK, iterations - done)
        tot = np.zeros(it)
        cnt = np.zeros(it)
        for gid, ks in groups.items():
            pool = pool_of[gid]
            if len(pool) == 0:
                continue
            pick = pool[rng.integers(0, len(pool), size=(it, len(ks)))]
            v = bo.values(metric, pick.ravel(), np.tile(dirs[ks], it)).reshape(it, len(ks))
            tot += np.nansum(v, axis=1)
            cnt += np.sum(~np.isnan(v), axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            out[done:done + it] = tot / cnt
        done += it
    return out


def run(bo: BarOutcomes, metric: str, idx: np.ndarray, dirs: np.ndarray, *, methods: Sequence[str], iterations: int,
        seed: int, vol_bucket: np.ndarray | None = None, regime_bucket: np.ndarray | None = None,
        warmup: int = 0) -> dict[str, Any]:
    """Porovnanie udalostí s kontrolnými vzorkami pre jednu metriku a horizont."""
    rng = np.random.default_rng(seed)
    elig = bo.eligible.copy()
    elig[: max(int(warmup), 0)] = False
    pool = np.flatnonzero(elig)
    keep = elig[idx]
    idx, dirs = idx[keep], np.asarray(dirs, dtype="float64")[keep]
    out: dict[str, Any] = {"metric": metric, "horizon": bo.h, "n_events": int(len(idx)), "eligible_bars": int(len(pool))}
    if len(idx) == 0 or len(pool) == 0:
        return out
    obs = float(np.nanmean(bo.values(metric, idx, dirs)))
    out["observed"] = obs
    for m in methods:
        if m == "random":
            null = _sample_means(bo, metric, [pool] * len(idx), dirs, iterations, rng)
            out[m] = _dist(obs, null)
        elif m == "hour_matched":
            by_hour = {h: pool[bo.hour[pool] == h] for h in np.unique(bo.hour[idx])}
            pools = [by_hour[h] if len(by_hour[h]) else pool for h in bo.hour[idx]]
            out[m] = _dist(obs, _sample_means(bo, metric, pools, dirs, iterations, rng))
        elif m in ("vol_matched", "regime_matched"):
            vb = vol_bucket if m == "vol_matched" else regime_bucket
            if vb is None:
                out[m] = {"iterations": 0, "note": "chýba bunka (percentil ATR, režim)"}
                continue
            buckets = {b: pool[vb[pool] == b] for b in np.unique(vb[idx][~np.isnan(vb[idx])])}
            pools = [buckets.get(b, pool) if not np.isnan(b) and len(buckets.get(b, [])) else pool for b in vb[idx]]
            out[m] = _dist(obs, _sample_means(bo, metric, pools, dirs, iterations, rng))
        elif m == "unconditional":
            res = {}
            for sgn, share in ((1.0, float(np.mean(dirs > 0))), (-1.0, float(np.mean(dirs < 0))),
                               (0.0, float(np.mean(dirs == 0)))):
                if share > 0:
                    v = bo.values(metric, pool, np.full(len(pool), sgn))
                    res[sgn] = (share, float(np.nanmean(v)), float(np.nanstd(v, ddof=1)), int(np.sum(~np.isnan(v))))
            mean = sum(sh * mu for sh, mu, _, _ in res.values())
            out[m] = {"null_mean": mean, "excess": obs - mean, "bars": int(len(pool)),
                      "long_mean": res.get(1.0, (0, None))[1], "short_mean": res.get(-1.0, (0, None))[1]}
        elif m == "time_shift":
            rows = {}
            n = len(bo.eligible)
            for s in SHIFTS:
                j = idx + s
                ok = (j >= 0) & (j < n)
                ok[ok] &= elig[j[ok]]
                if ok.any():
                    rows[str(s)] = {"mean": float(np.nanmean(bo.values(metric, j[ok], dirs[ok]))), "n": int(ok.sum())}
            out[m] = {"shifts": rows}
        elif m == "circular_shift":
            n = len(bo.eligible)
            lo, hi = max(1, int(0.05 * n)), max(2, int(0.95 * n))
            null = np.empty(iterations)
            for it in range(iterations):
                j = (idx + rng.integers(lo, hi)) % n
                ok = elig[j]
                null[it] = np.nanmean(bo.values(metric, j[ok], dirs[ok])) if ok.any() else np.nan
            out[m] = _dist(obs, null)
    return out
