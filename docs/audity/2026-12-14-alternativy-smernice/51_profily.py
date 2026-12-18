"""Profily TF pre E3-C (metodika 52_METODIKA_E3C.md § 3) z obchodov hypotéz **len na L** (stage `ldiag`, tie isté
riadky ako 15_L_DIAGNOSTIKA; trezor, rok A ani C sa nečítajú).

    TRADEBOT_CALIBRATION_WORK=… .venv/bin/python 51_profily.py   # → 51_profily.json, tester/calibration/e3c_profiles.json

Pre každú hypotézu s ≥ 30 obchodmi na L: obchody za rok, držanie (kalendárne minúty, medián a p90), podiel overnight
(obchodný deň = dátum UTC času + 2 h, teda CME deň s uzávierkou 22:00 UTC; overnight = zatvorenie v inom obchodnom
dni), podiel obchodov v obchodných dňoch s ≥ 2 obchodmi, ρ₁ zisku, hodina vstupu (UTC) a hrubý náklad v R.
Náklad v R = medián poplatku (hrubý − čistý) / R, kde R = medián |hrubej straty| v hornej polovici strát (plný stop);
riadky ldiag nenesú stop, takže je to **odhad**.

Profil TF = mediány cez hypotézy toho TF. TF bez dát (≥ 20 hypotéz) sa označia „interpolované“ a parametre sa
interpolujú v log(minút TF) medzi najbližšími meranými TF (frekvencia, držanie, overnight, zhlukovanie, náklad);
rozdelenie hodín vstupu sa berie z bližšieho meraného TF.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

TFS = ("2m", "3m", "5m", "10m", "15m", "20m", "30m", "45m", "1h", "2h", "3h", "4h")
TF_MIN = {"1m": 1, "2m": 2, "3m": 3, "5m": 5, "10m": 10, "15m": 15, "20m": 20, "30m": 30, "45m": 45, "1h": 60,
          "2h": 120, "3h": 180, "4h": 240, "1d": 1440}
MIN_TRADES = 30
MIN_HYP = 20
#: priamo simulované profily (C1) — reprezentant skupiny TF
DIRECT = {"rychly": "3m", "intraday": "15m", "hodinovy": "1h", "swing": "4h"}


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def tday(t: datetime) -> str:
    return (t + timedelta(hours=2)).date().isoformat()


def hyp_stats(d: dict[str, Any]) -> dict[str, Any] | None:
    rows = d["rows"]
    if len(rows) < MIN_TRADES:
        return None
    a, b = d["L"].split("-")
    yrs = (datetime.strptime(b, "%Y%m%d") - datetime.strptime(a, "%Y%m%d")).days / 365.25
    rows = sorted(rows, key=lambda r: r["close_date"])
    op = [_ts(r["open_date"]) for r in rows]
    cl = [_ts(r["close_date"]) for r in rows]
    dur = np.array([(c - o).total_seconds() / 60 for o, c in zip(op, cl)])
    days = defaultdict(int)
    for o in op:
        days[tday(o)] += 1
    multi = sum(days[tday(o)] >= 2 for o in op) / len(op)
    x = np.array([float(r["profit_abs"]) for r in rows])
    xc = x - x.mean()
    rho1 = float(xc[1:] @ xc[:-1] / (xc @ xc)) if xc @ xc > 0 else 0.0
    fee = np.array([float(r["gross_abs"]) - float(r["profit_abs"]) for r in rows])
    gl = np.sort(np.abs(np.array([float(r["gross_abs"]) for r in rows if float(r["gross_abs"]) < 0])))
    r_est = float(np.median(gl[len(gl) // 2:])) if len(gl) >= 10 else None
    hours = np.bincount([o.hour for o in op], minlength=24)
    return {"n": len(rows), "per_year": len(rows) / yrs, "hold_med": float(np.median(dur)),
            "hold_p90": float(np.quantile(dur, 0.9)), "overnight": float(np.mean([tday(o) != tday(c) for o, c in zip(op, cl)])),
            "multi_day": float(multi), "rho1": rho1,
            "cost_r": float(np.median(fee)) / r_est if r_est and r_est > 0 else None, "hours": hours.tolist()}


def main() -> None:
    src = Path(CALIBRATION_WORK) / "ldiag" / "rows"
    files = sorted(src.glob("*.json.gz"))
    h = hashlib.sha256()
    by_tf: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for f in files:
        raw = f.read_bytes()
        h.update(f.name.encode() + b"\0" + raw)
        d = json.loads(gzip.decompress(raw))
        s = hyp_stats(d)
        if s:
            s["hyp"] = d["rec"]["hyp"]
            s["market"] = d["rec"]["market"]
            by_tf[d["rec"]["tf"]].append(s)
    measured: dict[str, dict[str, Any]] = {}
    for tf, hs in by_tf.items():
        if len(hs) < MIN_HYP:
            continue
        py = np.array([x["per_year"] for x in hs])
        cr = [x["cost_r"] for x in hs if x["cost_r"] is not None]
        hrs = np.sum([x["hours"] for x in hs], axis=0)
        measured[tf] = {
            "hypotheses": len(hs), "markets": sorted({x["market"] for x in hs}),
            "per_year_p10_50_90": [float(np.quantile(py, q)) for q in (0.1, 0.5, 0.9)],
            "hold_med": float(np.median([x["hold_med"] for x in hs])),
            "hold_p90": float(np.median([x["hold_p90"] for x in hs])),
            "overnight": float(np.median([x["overnight"] for x in hs])),
            "multi_day": float(np.median([x["multi_day"] for x in hs])),
            "rho1_p50_95": [float(np.quantile([x["rho1"] for x in hs], q)) for q in (0.5, 0.95)],
            "cost_r_p25_50_75": [float(np.quantile(cr, q)) for q in (0.25, 0.5, 0.75)] if len(cr) >= MIN_HYP else None,
            "hours": (hrs / hrs.sum()).tolist(),
        }
    keys = sorted(measured, key=lambda t: TF_MIN[t])
    out: dict[str, Any] = {}
    for tf in TFS:
        if tf in measured:
            out[tf] = {**measured[tf], "source": "merané"}
            continue
        lx = math.log(TF_MIN[tf])
        lo = max((k for k in keys if TF_MIN[k] < TF_MIN[tf]), key=lambda k: TF_MIN[k], default=None)
        hi = min((k for k in keys if TF_MIN[k] > TF_MIN[tf]), key=lambda k: TF_MIN[k], default=None)
        a, b = (lo or hi), (hi or lo)
        wgt = 0.0 if a == b else (lx - math.log(TF_MIN[a])) / (math.log(TF_MIN[b]) - math.log(TF_MIN[a]))

        def ip(k: str, geo: bool = False) -> float:
            va, vb = measured[a][k], measured[b][k]
            return float(math.exp((1 - wgt) * math.log(va) + wgt * math.log(vb))) if geo else float((1 - wgt) * va + wgt * vb)

        near = a if wgt < 0.5 else b
        out[tf] = {"source": f"interpolované ({a}–{b})",
                   "per_year_p10_50_90": [float(math.exp((1 - wgt) * math.log(measured[a]["per_year_p10_50_90"][i])
                                                         + wgt * math.log(measured[b]["per_year_p10_50_90"][i])))
                                          for i in range(3)],
                   "hold_med": ip("hold_med", True), "hold_p90": ip("hold_p90", True), "overnight": ip("overnight"),
                   "multi_day": ip("multi_day"),
                   "cost_r_p25_50_75": [float((1 - wgt) * x + wgt * y) for x, y in
                                        zip(measured[a]["cost_r_p25_50_75"], measured[b]["cost_r_p25_50_75"])]
                   if measured[a]["cost_r_p25_50_75"] and measured[b]["cost_r_p25_50_75"] else None,
                   "hours": measured[near]["hours"]}
    # ciele priamo simulovaných profilov: tercil hypotéz TF podľa frekvencie, ktorý obsahuje medián (frekvencia,
    # zhlukovanie, držanie a overnight z tých istých hypotéz — konzistentná kombinácia, nie mediány rôznych hypotéz)
    direct: dict[str, Any] = {}
    for name, tf in DIRECT.items():
        hs = sorted(by_tf[tf], key=lambda x: x["per_year"])
        k = len(hs)
        g = hs[k // 3:2 * k // 3]
        direct[name] = {"tf": tf, "hypotheses": len(g),
                        **{f: float(np.median([x[f] for x in g])) for f in
                           ("per_year", "hold_med", "hold_p90", "overnight", "multi_day", "rho1")},
                        "cost_r": float(np.median([x["cost_r"] for x in g if x["cost_r"] is not None])),
                        "hours": measured[tf]["hours"]}
    res = {"source": {"stage": "ldiag", "files": len(files), "sha": h.hexdigest()}, "min_trades": MIN_TRADES,
           "min_hyp": MIN_HYP, "measured_tfs": keys, "direct": direct, "tf": out,
           "excluded_tfs": {tf: len(v) for tf, v in by_tf.items() if tf not in measured}}
    (HERE / "51_profily.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (HERE.parents[2] / "tester" / "calibration" / "e3c_profiles.json").write_text(json.dumps(res, indent=1),
                                                                                   encoding="utf-8")
    for tf in TFS:
        p = out[tf]
        c = p["cost_r_p25_50_75"]
        print(f"{tf:>4} {p['source']:<24} /rok {p['per_year_p10_50_90'][0]:6.0f} {p['per_year_p10_50_90'][1]:6.0f} "
              f"{p['per_year_p10_50_90'][2]:6.0f}  držanie {p['hold_med']:7.0f} p90 {p['hold_p90']:7.0f}  overnight "
              f"{p['overnight']:.2f}  deň≥2 {p['multi_day']:.2f}  náklad R {c[1] if c else float('nan'):.3f}")
    for name, p in direct.items():
        print(name, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in p.items() if k != "hours"})


if __name__ == "__main__":
    main()
