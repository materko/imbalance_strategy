"""Regime Engine (P9): výsledok udalostí podľa trhového režimu.

- Režim sa určí pri signáli len z minulých barov (kĺzavé percentily, EMA), bez budúcich hodnôt.
- Rozmery: volatilita, trend, objem, seansa, čas od otvorenia, deň v týždni, mesiac, rok a stres.
- Rozpad je prieskum: BHY ide cez všetky bunky tabuľky, výsledok nevyberá filter.
- Filter režimu vybraný z rozpadu je nový variant a ide do nového experimentu so záznamom v registri.
- `regime_bucket` (volatilita × trend) slúži kontrolnej vzorke zhodnej s režimom.
- `transitions` meria, či sa režim volatility po udalosti mení častejšie ako po náhodnom bare.
"""

from __future__ import annotations

import math
from statistics import NormalDist
from typing import Any

import numpy as np

from . import features as ft
from . import stats as stt

_N = NormalDist()

__all__ = ["labels", "regime_bucket", "breakdown", "transitions", "DIMENSIONS"]

DIMENSIONS = ("vol", "trend", "volume", "session", "time_from_open", "dow", "month", "year", "stress")
_VOL = {0.0: "low", 1.0: "mid", 2.0: "high"}
_TREND = {1.0: "up", -1.0: "down", 0.0: "flat"}
_TFO = ((0, 30, "0-30m"), (30, 60, "30-60m"), (60, 120, "1-2h"), (120, 240, "2-4h"), (240, 390, "4h-close"))


def _map(a: np.ndarray, m: dict[float, str]) -> np.ndarray:
    return np.array([m.get(float(x), "unknown") if not np.isnan(x) else "unknown" for x in a], dtype=object)


def labels(fr: ft.Frame) -> dict[str, np.ndarray]:
    """Režim každého baru ako text (kauzálne)."""
    mfo = fr.series("minutes_from_open").to_numpy()
    rth = fr.rth.to_numpy()
    tfo = np.full(len(fr), "eth", dtype=object)
    for a, b, name in _TFO:
        tfo[rth & (mfo >= a) & (mfo < b)] = name
    return {
        "vol": _map(fr.series("regime_vol").to_numpy(), _VOL),
        "trend": _map(fr.series("regime_trend").to_numpy(), _TREND),
        "volume": _map(fr.series("regime_volume").to_numpy(), _VOL),
        "session": np.where(rth, "rth", "eth").astype(object),
        "time_from_open": tfo,
        "dow": np.array(["po", "ut", "st", "št", "pi", "so", "ne"], dtype=object)[fr.series("dow").to_numpy().astype(int)],
        "month": fr.series("month").to_numpy().astype(int).astype(str).astype(object),
        "year": fr.series("year").to_numpy().astype(int).astype(str).astype(object),
        "stress": _map(fr.series("stress").to_numpy(), {0.0: "normal", 1.0: "stress"}),
    }


def regime_bucket(fr: ft.Frame) -> np.ndarray:
    """Číslo bunky volatilita × trend (NaN pri neznámom režime) pre kontrolnú vzorku zhodnú s režimom."""
    v = fr.series("regime_vol").to_numpy()
    t = fr.series("regime_trend").to_numpy()
    return np.where(np.isnan(v) | np.isnan(t), np.nan, v * 3 + (t + 1))


def breakdown(lab: dict[str, np.ndarray], idx: np.ndarray, x: np.ndarray, horizon: int, *, seed: int = 1,
              alpha: float = 0.05, min_n: int = 20) -> dict[str, Any]:
    """Štatistika metriky `x` udalostí po bunkách každého rozmeru a mapa volatilita × trend.

    - Bunka sa testuje aj proti ostatným udalostiam: rozdiel priemerov, `se = sqrt(se_bunky² + se_zvyšku²)`,
      jednostranné `p_diff` a BHY `p_diff_adj` (audit A2.6).
    - Bunka so všetkými udalosťami (zvyšok menej ako 3) `p_diff` nemá.
    """
    x = np.asarray(x, dtype="float64")
    ok = ~np.isnan(x)
    idx, x = np.asarray(idx)[ok], x[ok]
    cells: list[dict[str, Any]] = []
    for dim in DIMENSIONS:
        lv = lab[dim][idx]
        for val in sorted(set(lv), key=str):
            sel = lv == val
            # bunky berú len HAC (priemer, se, t); bootstrap by stál čas bez úžitku (kontrola C.5)
            st = stt.describe(x[sel], idx[sel], horizon, seed=seed, bootstrap=0, alpha=alpha) if sel.sum() >= 3 \
                else {"n": int(sel.sum())}
            rest = stt.describe(x[~sel], idx[~sel], horizon, seed=seed, bootstrap=0, alpha=alpha) \
                if (~sel).sum() >= 3 and sel.sum() >= 3 else {}
            diff = p_diff = None
            if rest and math.isfinite(st.get("se", float("nan"))) and math.isfinite(rest.get("se", float("nan"))):
                diff = float(st["mean"] - rest["mean"])
                se_d = math.sqrt(st["se"] ** 2 + rest["se"] ** 2)
                p_diff = float(1 - _N.cdf(diff / se_d)) if se_d > 0 else None
            cells.append({"dimension": dim, "value": str(val), "n": int(sel.sum()), "mean": st.get("mean"),
                          "t_hac": st.get("t_hac"), "p": st.get("p_hac"), "share_of_sum": float(x[sel].sum() / x.sum())
                          if x.sum() != 0 else None, "small": bool(sel.sum() < min_n),
                          "mean_rest": rest.get("mean"), "diff": diff, "p_diff": p_diff})
    tested = [c for c in cells if c["p"] is not None and not c["small"]]
    adj = stt.bhy_adjust([c["p"] for c in tested])
    for c, a in zip(tested, adj):
        c["p_adj"] = a
    dtested = [c for c in cells if c["p_diff"] is not None and not c["small"]]
    for c, a in zip(dtested, stt.bhy_adjust([c["p_diff"] for c in dtested])):
        c["p_diff_adj"] = a
    heat: dict[str, dict[str, Any]] = {}
    vl, tl = lab["vol"][idx], lab["trend"][idx]
    for v in ("low", "mid", "high"):
        heat[v] = {}
        for t in ("down", "flat", "up"):
            sel = (vl == v) & (tl == t)
            heat[v][t] = {"n": int(sel.sum()), "mean": float(x[sel].mean()) if sel.any() else None}
    return {"cells": cells, "heatmap_vol_trend": heat, "n_cells_tested": len(tested),
            "note": "prieskum; filter vybraný z tabuľky je nový variant v novom experimente"}


def transitions(fr: ft.Frame, idx: np.ndarray, horizons: list[int], eligible: np.ndarray) -> dict[str, Any]:
    """Pravdepodobnosť zmeny režimu volatility a trendu do `h` barov: udalosti oproti všetkým barom."""
    v = fr.series("regime_vol").to_numpy()
    t = fr.series("regime_trend").to_numpy()
    n = len(fr)
    out: dict[str, Any] = {}
    base_idx = np.flatnonzero(eligible)
    for h in horizons:
        def p_change(ii: np.ndarray, arr: np.ndarray) -> float | None:
            ii = ii[ii + h < n]
            a0, a1 = arr[ii], arr[ii + h]
            ok = ~np.isnan(a0) & ~np.isnan(a1)
            return float(np.mean(a0[ok] != a1[ok])) if ok.any() else None
        out[int(h)] = {"vol_events": p_change(np.asarray(idx), v), "vol_all": p_change(base_idx, v),
                       "trend_events": p_change(np.asarray(idx), t), "trend_all": p_change(base_idx, t)}
    return out
