"""Cross-Market Engine (P11): jedna hypotéza na viacerých trhoch.

- Efekt sa porovnáva v jednotke primárnej metriky (ATR alebo percentá), takže trhy sa dajú porovnať.
- ES, MNQ a MYM sú jedna trieda aktív (americké akciové indexy) a nie sú nezávislé potvrdenia.
- Nezávislé potvrdenie je počet rôznych tried aktív s kladným významným efektom (p_adj < alfa).
- Korelácia výsledkov je korelácia mesačných priemerov metriky medzi trhmi (aspoň 6 spoločných mesiacov).
- Spoločné kalendárne hranice zapne `cross_market.common_calendar` (prienik období L trhov).
- Test prenositeľnosti: zhoda znamienka a počet tried; záver nie je schválenie.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np

__all__ = ["ASSET_CLASS", "analyze", "common_span"]

ASSET_CLASS = {"ES": "us_equity_index", "MNQ": "us_equity_index", "MYM": "us_equity_index", "MGC": "metals",
               "6E": "fx", "BTC": "crypto"}


def common_span(ranges: dict[str, str]) -> str | None:
    """Prienik období `YYYYMMDD-YYYYMMDD` (koniec bez); None pri prázdnom prieniku."""
    a = max(r.split("-")[0] for r in ranges.values())
    b = min(r.split("-")[1] for r in ranges.values())
    return f"{a}-{b}" if a < b else None


def _corr(x: dict[str, float], y: dict[str, float]) -> float | None:
    ks = sorted(set(x) & set(y))
    if len(ks) < 6:
        return None
    a, b = np.array([x[k] for k in ks]), np.array([y[k] for k in ks])
    if a.std() == 0 or b.std() == 0:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def analyze(rows: list[dict[str, Any]], ph: int, alpha: float) -> dict[str, Any]:
    """Porovnanie trhov pre každú kombináciu TF a parametrov."""
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault(f"{r['timeframe']}|{json.dumps(r['params'], sort_keys=True)}", []).append(r)
    out: dict[str, Any] = {}
    for key, rs in groups.items():
        if len({r["market"] for r in rs}) < 2:
            continue
        per = {}
        for r in rs:
            st = (r.get("horizons") or {}).get(ph) or {}
            p = max(st.get("p_adj", 1.0), st.get("p_adj_family", 1.0)) if st.get("p") is not None else None
            per[r["market"]] = {"class": ASSET_CLASS.get(r["market"], "other"), "n": st.get("n"), "mean": st.get("mean"),
                                "t_hac": st.get("t_hac"), "p_adj": p,
                                "significant": bool(p is not None and p < alpha and (st.get("mean") or 0) > 0)}
        sig = [m for m, v in per.items() if v["significant"]]
        classes = sorted({per[m]["class"] for m in sig})
        means = [v["mean"] for v in per.values() if v["mean"] is not None]
        by_class: dict[str, list[float]] = {}
        for v in per.values():
            if v["mean"] is not None:
                by_class.setdefault(v["class"], []).append(v["mean"])
        corr = {}
        ms = [r["market"] for r in rs]
        for i, a in enumerate(ms):
            for b in ms[i + 1:]:
                corr[f"{a}~{b}"] = _corr(rs[i].get("monthly") or {}, rs[ms.index(b)].get("monthly") or {})
        out[key] = {
            "markets": per, "sign_consistency": float(np.mean([m > 0 for m in means])) if means else None,
            "significant_markets": sig, "independent_confirmations": len(classes), "confirming_classes": classes,
            "correlated_confirmations": len(sig) - len(classes),
            "class_mean_effect": float(np.mean([np.mean(v) for v in by_class.values()])) if by_class else None,
            "result_correlation": corr,
            "transferable": bool(len(classes) >= 2 and means and min(means) > 0),
        }
    return out
