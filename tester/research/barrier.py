"""Barrier Analysis (§9.1): poradie zásahu priaznivej a nepriaznivej bariéry.

- Bariéry sú v ATR pri signáli; predvolená mriežka je 0,25 až 5 ATR pre obe strany (81 kombinácií).
- Cesta ide od baru vstupu po bar `i + H`; bez zásahu sa obchod zavrie na close baru `i + H`.
- Zásah oboch bariér v jednom bare TF rozhodnú 1m sviečky toho baru.
- Keď obe bariéry zasiahne tá istá 1m sviečka (alebo TF je 1m), výsledok je `ambiguous`.
- Keď bar otvorí za nepriaznivou bariérou (gap), strata je od open baru; open baru vstupu je cena vstupu (audit A1.8).
- Pri vstupe uprostred baru sa high a low baru vstupu berú z 1m sviečok od času vstupu (audit A1.9).
- Konzervatívny odhad počíta `ambiguous` ako nepriaznivú bariéru, optimistický ako priaznivú.
- Pri `roll: adjust` sú ceny nového kontraktu v ceste vydelené skokom `jump` rolovania (aj 1m sviečky).
- Očakávaný výsledok je v ATR po nákladoch (dve strany z `fill_v2.json`).
- Najlepšia kombinácia je len návrh výstupu pre stratégiu, nie dôkaz jeho optimálnosti (§18 zadania).
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd

from . import features as ft
from .outcome import TARGETS_ATR, RollAdjust, _divisor, path_prices

__all__ = ["analyze"]


def _first(mask: np.ndarray) -> np.ndarray:
    """Prvý stĺpec s True v každom riadku (1-based), inak +inf."""
    any_ = mask.any(axis=1)
    return np.where(any_, mask.argmax(axis=1) + 1.0, np.inf)


def analyze(fr: ft.Frame, ev: pd.DataFrame, *, horizon: int, valid: np.ndarray, gross_atr: np.ndarray,
            cost_atr: np.ndarray, fav: Sequence[float] = TARGETS_ATR, adv: Sequence[float] = TARGETS_ATR,
            adjust: RollAdjust | None = None) -> dict[str, Any]:
    """Tabuľka bariér pre smerové udalosti jedného variantu."""
    d_all = ev["direction"].to_numpy(dtype="float64")
    keep = np.asarray(valid, dtype=bool) & (d_all != 0) & ~np.isnan(gross_atr) & ~np.isnan(cost_atr)
    out: dict[str, Any] = {"horizon": int(horizon), "fav": list(fav), "adv": list(adv), "rows": []}
    if not keep.any():
        out["note"] = "bez smerových udalostí s úplným horizontom"
        return out
    b = fr.bars
    idx = ev["signal_index"].to_numpy(dtype=int)[keep]
    entry = ev["entry_price"].to_numpy(dtype="float64")[keep]
    etime = pd.to_datetime(ev["entry_time"]).to_numpy(dtype="datetime64[ns]")[keep]
    atr = ev["atr"].to_numpy(dtype="float64")[keep]
    fill_hi = ev["fill_hi"].to_numpy(dtype="float64")[keep] if "fill_hi" in ev.columns else None
    fill_lo = ev["fill_lo"].to_numpy(dtype="float64")[keep] if "fill_lo" in ev.columns else None
    d = d_all[keep]
    g_last = np.asarray(gross_atr, dtype="float64")[keep]
    c = np.asarray(cost_atr, dtype="float64")[keep]
    m = len(idx)
    hi, lo, op, _ = path_prices(fr, ev.loc[keep], horizon, adjust=adjust)
    sw = adjust.switches if adjust is not None else ()
    up = (hi - entry[:, None]) / atr[:, None]
    dn = (entry[:, None] - lo) / atr[:, None]
    # nepriaznivý pohyb na open baru (gap); NaN mimo cesty je 0
    advo = np.nan_to_num(np.where(d[:, None] > 0, entry[:, None] - op, op - entry[:, None]) / atr[:, None], nan=0.0)
    rows_e = np.arange(m)
    favx = np.where(d[:, None] > 0, up, dn)
    advx = np.where(d[:, None] > 0, dn, up)
    favx = np.nan_to_num(favx, nan=-np.inf)
    advx = np.nan_to_num(advx, nan=-np.inf)
    t_up = {u: _first(favx >= u) for u in fav}
    t_dn = {a: _first(advx >= a) for a in adv}
    # 1m sviečky na rozhodnutie poradia v jednom bare TF
    m1 = fr.m1 if fr.m1 is not None and fr.tf_minutes > 1 else None
    m1d = m1["date"].to_numpy(dtype="datetime64[ns]") if m1 is not None else None
    bar_d = b["date"].to_numpy(dtype="datetime64[ns]")
    tfd = np.timedelta64(int(fr.tf_minutes), "m")
    cache: dict[tuple[int, int], tuple[np.ndarray, np.ndarray] | None] = {}

    def intrabar(e: int, kk: int):
        key = (e, kk)
        if key not in cache:
            if m1 is None:
                cache[key] = None
            else:
                p = idx[e] + kk
                a0 = max(bar_d[p], etime[e])
                lo_i, hi_i = np.searchsorted(m1d, a0, "left"), np.searchsorted(m1d, bar_d[p] + tfd, "left")
                if hi_i <= lo_i:
                    cache[key] = None
                else:
                    h1 = m1["high"].to_numpy()[lo_i:hi_i].astype("float64")
                    l1 = m1["low"].to_numpy()[lo_i:hi_i].astype("float64")
                    if fill_hi is not None and not np.isnan(fill_hi[e]) and m1d[lo_i] == etime[e]:
                        h1[0], l1[0] = fill_hi[e], fill_lo[e]      # minúta plnenia príkazu `order`
                    if sw:
                        dv = _divisor(adjust.stamp[idx[e]], m1d[lo_i:hi_i], sw, strict=False)
                        h1, l1 = h1 / dv, l1 / dv
                    u1 = (h1 - entry[e]) / atr[e]
                    d1 = (entry[e] - l1) / atr[e]
                    cache[key] = (u1, d1) if d[e] > 0 else (d1, u1)
        return cache[key]

    for u in fav:
        for a in adv:
            tu, td = t_up[u], t_dn[a]
            res = np.where(tu < td, 1, np.where(td < tu, -1, np.where(np.isinf(tu), 0, 2)))   # 2 = ten istý bar
            for e in np.flatnonzero(res == 2):
                ib = intrabar(int(e), int(tu[e]))
                if ib is None:
                    res[e] = 3
                    continue
                f1, a1 = ib
                fu = np.flatnonzero(f1 >= u)
                fa = np.flatnonzero(a1 >= a)
                iu = fu[0] if len(fu) else np.inf
                ia = fa[0] if len(fa) else np.inf
                res[e] = 1 if iu < ia else (-1 if ia < iu else 3)
            amb = res == 3
            col = np.clip(np.where(np.isfinite(td), td, 1).astype(int) - 1, 0, advo.shape[1] - 1)
            loss = -np.maximum(a, advo[rows_e, col])
            pay_base = np.where(res == 1, u, np.where(res == -1, loss, np.where(res == 0, g_last, 0.0)))
            cons = np.where(amb, loss, pay_base) - c
            opt = np.where(amb, u, pay_base) - c
            first = np.minimum(tu, td)
            out["rows"].append({
                "fav": u, "adv": a, "n": int(m), "p_fav_first": float(np.mean(res == 1)),
                "p_adv_first": float(np.mean(res == -1)), "p_none": float(np.mean(res == 0)),
                "p_ambiguous": float(np.mean(amb)), "exp_conservative": float(cons.mean()),
                "exp_optimistic": float(opt.mean()),
                "median_bars_to_hit": float(np.median(first[np.isfinite(first)])) if np.isfinite(first).any() else None,
            })
    best = max(out["rows"], key=lambda r: r["exp_conservative"])
    out["best_conservative"] = {k2: best[k2] for k2 in ("fav", "adv", "exp_conservative", "exp_optimistic", "p_fav_first")}
    out["note"] = "najlepšia kombinácia je návrh výstupu, nie dôkaz; výber z mriežky sa testuje v stratégii"
    return out
