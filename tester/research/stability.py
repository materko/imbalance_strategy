"""Stability Engine (P10): stabilná oblasť namiesto najlepšieho výsledku.

- `variant`: roky, kĺzavý efekt, smer, náklady, oneskorenie vstupu, referenčná cena a koncentrácia jedného variantu.
- `grid`: mapa parametrov a plató (susedné kombinácie) pre trh a TF; stabilita naprieč TF.
- Pravidlo plató a prahy sú v `stability` konfigurácie; použité hodnoty idú do výstupu (evidencia pravidla výberu).
- Prahy sú pracovné, kým ich neschváli dodatok smernice.
"""

from __future__ import annotations

import json
import math
from statistics import median
from typing import Any, Sequence

import numpy as np
import pandas as pd

from .outcome import BarOutcomes

__all__ = ["DEFAULTS", "rules", "variant", "grid", "verdict"]

DEFAULTS = {
    "cost_multipliers": [0.0, 0.5, 1.0, 1.5, 2.0, 3.0],
    "entry_delays": [0, 1, 2, 3, 5],
    "years_positive_min": 2 / 3,
    "years_min": 2,
    "cost_check": 1.5,
    "delay_check": 1,
    "plateau_neighbor_median_ratio": 0.5,
    "plateau_neighbor_min_positive": True,
}


def rules(cfg: dict[str, Any]) -> dict[str, Any]:
    """Pravidlá stability; `cost_check` je vždy v `cost_multipliers` a `delay_check` v `entry_delays` (audit A2.7)."""
    r = {**DEFAULTS, **(cfg.get("stability") or {})}
    cm = [float(x) for x in r["cost_multipliers"]]
    if float(r["cost_check"]) not in cm:
        cm.append(float(r["cost_check"]))
    dl = [int(x) for x in r["entry_delays"]]
    if int(r["delay_check"]) not in dl:
        dl.append(int(r["delay_check"]))
    return {**r, "cost_multipliers": sorted(cm), "entry_delays": sorted(dl)}


def _t(x: np.ndarray) -> float | None:
    if len(x) < 3 or np.std(x, ddof=1) == 0:
        return None
    return float(np.mean(x) / (np.std(x, ddof=1) / math.sqrt(len(x))))


def variant(bo: BarOutcomes, metric: str, idx: np.ndarray, dirs: np.ndarray, *, years: np.ndarray,
            monthly: dict[str, float], alt: dict[str, BarOutcomes], r: dict[str, Any]) -> dict[str, Any]:
    """Stabilita jedného variantu pri primárnom horizonte (len úplné pozorovania bez rolovania)."""
    ok = bo.eligible[idx]
    idx, dirs, years = idx[ok], np.asarray(dirs, dtype="float64")[ok], np.asarray(years)[ok]
    x = bo.values(metric, idx, dirs)
    out: dict[str, Any] = {"n": int(len(x))}
    if len(x) < 3:
        return out
    yrs = {}
    for y in sorted(set(years)):
        v = x[years == y]
        yrs[str(y)] = {"n": int(len(v)), "mean": float(v.mean()), "t": _t(v)}
    pos = [y for y, v in yrs.items() if v["mean"] > 0]
    out["yearly"] = yrs
    out["years_positive_share"] = len(pos) / len(yrs) if yrs else None
    out["worst_year_mean"] = min(v["mean"] for v in yrs.values()) if yrs else None
    months = sorted(monthly)
    s = pd.Series([monthly[m] for m in months], index=months)
    out["rolling_12m"] = {k: float(v) for k, v in s.rolling(12, min_periods=12).mean().dropna().items()}
    if np.any(dirs > 0) and np.any(dirs < 0):
        out["direction"] = {"long": float(x[dirs > 0].mean()), "short": float(x[dirs < 0].mean()),
                            "n_long": int((dirs > 0).sum()), "n_short": int((dirs < 0).sum())}
    if metric.startswith("net_") or metric in ("cont_net_atr", "rev_net_atr"):
        out["cost"] = {str(cm): float(np.nanmean(bo.values(metric, idx, dirs, cost_mult=cm)))
                       for cm in r["cost_multipliers"]}
        g = np.nanmean(bo.values(metric, idx, dirs, cost_mult=0.0))
        c0 = np.nanmean(bo.values(metric, idx, dirs, cost_mult=0.0) - bo.values(metric, idx, dirs, cost_mult=1.0))
        out["break_even_cost_mult"] = float(g / c0) if c0 > 0 else None
    n = len(bo.eligible)
    delays = {}
    for dd in r["entry_delays"]:
        j = idx + int(dd)
        m = j < n
        m[m] &= bo.eligible[j[m]]
        if m.any():
            delays[str(dd)] = {"mean": float(np.nanmean(bo.values(metric, j[m], dirs[m], atr_idx=idx[m]))),
                               "n": int(m.sum())}
    out["entry_delay"] = delays
    refs = {}
    for name, b2 in alt.items():
        m = b2.eligible[idx]
        if m.any():
            refs[name] = {"mean": float(np.nanmean(b2.values(metric, idx[m], dirs[m]))), "n": int(m.sum())}
    out["reference_price"] = refs
    srt = np.sort(x)[::-1]
    tot = float(x.sum())
    k5 = max(1, int(math.ceil(0.05 * len(x))))
    out["concentration"] = {"top1_share": float(srt[0] / tot) if tot > 0 else None,
                            "top5pct_share": float(srt[:k5].sum() / tot) if tot > 0 else None,
                            "mean_without_top5pct": float(srt[k5:].mean()) if len(x) > k5 else None}
    return out


def verdict(st: dict[str, Any], r: dict[str, Any], plateau_ok: bool | None) -> dict[str, Any]:
    """Kontroly stability pre rozhodnutie (True = prešla, False = neprešla, None = nedá sa posúdiť)."""
    yrs = st.get("yearly") or {}
    years_ok = None
    if len(yrs) >= int(r["years_min"]):
        years_ok = (st.get("years_positive_share") or 0) >= float(r["years_positive_min"])
    cost = st.get("cost") or {}
    cost_ok = None if not cost else cost.get(str(float(r["cost_check"])), cost.get(str(r["cost_check"]), -1)) > 0
    dl = (st.get("entry_delay") or {}).get(str(int(r["delay_check"])))
    delay_ok = None if dl is None else dl["mean"] > 0
    conc = (st.get("concentration") or {}).get("mean_without_top5pct")
    conc_ok = None if conc is None else conc > 0
    return {"years_ok": years_ok, "cost_ok": cost_ok, "delay_ok": delay_ok, "plateau_ok": plateau_ok,
            "concentration_ok": conc_ok}


def _neighbors(params: dict[str, Any], grid_values: dict[str, list[Any]], others: Sequence[dict[str, Any]]) -> list[int]:
    out = []
    for k, o in enumerate(others):
        diff = [p for p in params if params[p] != o["params"].get(p)]
        if len(diff) != 1:
            continue
        p = diff[0]
        vals = grid_values[p]
        try:
            if abs(vals.index(params[p]) - vals.index(o["params"][p])) == 1:
                out.append(k)
        except ValueError:
            continue
    return out


def grid(rows: list[dict[str, Any]], cfg: dict[str, Any], ph: int, r: dict[str, Any]) -> dict[str, Any]:
    """Mapa parametrov, plató a stabilita naprieč TF (zapíše `plateau` do riadkov variantov)."""
    gv = {k: list(v) for k, v in (cfg.get("params") or {}).items()}
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault((row["market"], row["timeframe"]), []).append(row)
    heat = {}
    for (m, tf), rs in groups.items():
        for row in rs:
            me = ((row.get("horizons") or {}).get(ph) or {}).get("mean")
            nb = _neighbors(row["params"], gv, rs)
            nm = [((rs[k].get("horizons") or {}).get(ph) or {}).get("mean") for k in nb]
            nm = [v for v in nm if v is not None]
            ok = None
            if gv and any(len(v) > 1 for v in gv.values()):
                if nm and me is not None and me > 0:
                    ok = median(nm) >= float(r["plateau_neighbor_median_ratio"]) * me
                    if r["plateau_neighbor_min_positive"]:
                        ok = ok and min(nm) > 0
                elif me is not None:
                    ok = False
            row["plateau"] = {"neighbors": len(nm), "neighbor_median": median(nm) if nm else None,
                              "neighbor_min": min(nm) if nm else None, "ok": ok}
        keys = list(gv)
        if 1 <= len(keys) <= 2:
            a = keys[0]
            b = keys[1] if len(keys) == 2 else None
            cells = {}
            for row in rs:
                me = ((row.get("horizons") or {}).get(ph) or {}).get("mean")
                cells[json.dumps([row["params"][a], row["params"].get(b) if b else None])] = me
            heat[f"{m}|{tf}"] = {"x": a, "y": b, "x_values": gv[a], "y_values": gv[b] if b else [None], "cells": cells}
    tfs: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = f"{row['market']}|{json.dumps(row['params'], sort_keys=True)}"
        me = ((row.get("horizons") or {}).get(ph) or {}).get("mean")
        tfs.setdefault(key, {})[row["timeframe"]] = me
    tf_stab = {k: {"by_tf": v, "sign_consistency": float(np.mean([x > 0 for x in v.values() if x is not None]))
                   if any(x is not None for x in v.values()) else None} for k, v in tfs.items() if len(v) > 1}
    return {"heatmaps": heat, "timeframe_stability": tf_stab,
            "rule": {k: r[k] for k in ("plateau_neighbor_median_ratio", "plateau_neighbor_min_positive")}}
