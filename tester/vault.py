"""Trezor (krok 8b), iný trh (8c) a Monte Carlo veľkosti podľa SMERNICE V2 (zadanie U9).

Vstup sú obchody behu na trezore (`cli run --hypothesis … --vault B`), výsledok je stav trezoru ✅ 🟡 ⏳ ❌:

* **Počet obchodov** na trh a trezor (trhy sa nesčítavajú): < 150 → ⏳; 🟡 pri ≥ 150, t ≥ t_req, PF ≥ 1,10 a ≥ 60 %
  rokov v pluse; ✅ pri ≥ 200, t ≥ t_req, PF ≥ 1,15, ≥ 60 % rokov v pluse a žiadnom roku pod 0,90. Pri šikmosti
  R < −1 treba ≥ 250 obchodov a t_req + 0,3.
* **t = min(t z obchodov, t z mesačného PnL)**, t = priemer / σ · √n; mesačné t len pri ≥ 24 mesiacoch, inak t
  z obchodov s HAC (Newey–West, lag ⌊4·(n/100)^(2/9)⌋).
* **t_req = Φ⁻¹(1 − 0,025 / k)** (`tester.register.t_req`) − 0,3 za ekonomický dôvod, + 0,5 pri výnimke pod 75 obchodov
  za rok, + 0,3 pri šikmosti < −1.
* **Rok A:** PF ≥ 1,0, inak ❌. **8c, iný trh:** príbuzný PF ≥ 0,95, inak ❌; iný typ trhu PF ≥ 1,05; bez príbuzného
  trhu (MGC, 6E) najviac 🟡.
* **Monte Carlo** (`monte_carlo`): blokový bootstrap mesačných blokov trezoru, PF_MC = 1 + (PF − 1) / 2, kým n < 300
  (zisky sa skrátia), horizont = obchody za rok × 2; riziko na obchod ≤ 5 % / p95 DD v R. Bez MC najviac 🟡.

    PY -m tester.vault <run_id> --hypothesis orb-pondelok [--year-a-pf 1.2 --related-pf 1.05 --economic]
"""

from __future__ import annotations

import argparse
import math
import random
from datetime import datetime
from typing import Any, Sequence

__all__ = ["r_multiples", "t_stats", "newey_west_t", "evaluate", "monte_carlo", "main", "RELATED"]

#: Príbuzné trhy (8c) — bez príbuzného najviac 🟡.
RELATED = {"MNQ": ("ES", "MYM"), "ES": ("MNQ", "MYM"), "MYM": ("MNQ", "ES"), "BTC": ("ETH",), "MGC": (), "6E": ()}


def r_multiples(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """R každého obchodu = zisk / riziko pri vstupe (|vstup − počiatočný SL| × množstvo × hodnota bodu)."""
    out = []
    for r in rows:
        sl = r.get("initial_stop_loss_abs")
        try:
            risk = abs(float(r["open_rate"]) - float(sl)) * float(r.get("amount") or 0) * float(r.get("point_value") or 1)
        except (TypeError, ValueError, KeyError):
            continue
        if risk <= 0:
            continue
        out.append({"r": float(r["profit_abs"]) / risk, "pnl": float(r["profit_abs"]), "close": str(r.get("close_date") or "")})
    return out


def _mean_sd(xs: Sequence[float]) -> tuple[float, float]:
    n = len(xs)
    m = sum(xs) / n
    var = sum((x - m) ** 2 for x in xs) / (n - 1) if n > 1 else 0.0
    return m, math.sqrt(var)


def newey_west_t(xs: Sequence[float]) -> float:
    """t priemeru s HAC rozptylom Newey–West, lag = ⌊4·(n/100)^(2/9)⌋."""
    n = len(xs)
    if n < 3:
        return 0.0
    m = sum(xs) / n
    e = [x - m for x in xs]
    lag = int(math.floor(4 * (n / 100) ** (2 / 9)))
    g0 = sum(v * v for v in e) / n
    s = g0
    for k in range(1, lag + 1):
        gk = sum(e[i] * e[i - k] for i in range(k, n)) / n
        s += 2 * (1 - k / (lag + 1)) * gk
    return m / math.sqrt(s / n) if s > 0 else 0.0


def _skew(xs: Sequence[float]) -> float:
    m, sd = _mean_sd(xs)
    if sd == 0 or len(xs) < 3:
        return 0.0
    return sum((x - m) ** 3 for x in xs) / len(xs) / sd ** 3


def _monthly(rs: Sequence[dict[str, Any]]) -> dict[str, float]:
    out: dict[str, float] = {}
    for r in rs:
        m = r["close"][:7]
        if len(m) == 7:
            out[m] = out.get(m, 0.0) + r["r"]
    return dict(sorted(out.items()))


def t_stats(rs: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """t z obchodov (obyčajné aj HAC), mesačné t a výsledné t podľa pravidla 8b."""
    xs = [r["r"] for r in rs]
    out: dict[str, Any] = {"n": len(xs)}
    if len(xs) < 3:
        out.update(t=0.0, t_trades=0.0, t_hac=0.0, t_monthly=None, months=0, skew=0.0)
        return out
    m, sd = _mean_sd(xs)
    t_tr = m / sd * math.sqrt(len(xs)) if sd > 0 else 0.0
    t_hac = newey_west_t(xs)
    mon = list(_monthly(rs).values())
    t_mon = None
    if len(mon) >= 24:
        mm, msd = _mean_sd(mon)
        t_mon = mm / msd * math.sqrt(len(mon)) if msd > 0 else 0.0
    t = min(t_tr, t_mon) if t_mon is not None else t_hac
    out.update(t=t, t_trades=t_tr, t_hac=t_hac, t_monthly=t_mon, months=len(mon), skew=_skew(xs), mean_r=m)
    return out


def _years(rows: Sequence[dict[str, Any]]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for r in rows:
        y = str(r.get("close_date") or "")[:4]
        if len(y) != 4:
            continue
        d = out.setdefault(y, {"gp": 0.0, "gl": 0.0, "pnl": 0.0})
        p = float(r["profit_abs"])
        d["pnl"] += p
        if p > 0:
            d["gp"] += p
        else:
            d["gl"] -= p
    for d in out.values():
        d["pf"] = d["gp"] / d["gl"] if d["gl"] > 0 else (math.inf if d["gp"] > 0 else 0.0)
    return out


def monte_carlo(rs: Sequence[dict[str, Any]], *, trades_per_year: float, pf: float, paths: int = 10_000,
                seed: int = 1) -> dict[str, Any]:
    """Blokový bootstrap mesačných blokov R trezoru; horizont = obchody za rok × 2; PF_MC = 1 + (PF − 1)/2 pri n < 300.
    Vráti p95 najväčší pokles v R a riziko na obchod = 5 % / p95 DD."""
    months: dict[str, list[float]] = {}
    for r in rs:
        months.setdefault(r["close"][:7], []).append(r["r"])
    blocks = [v for _k, v in sorted(months.items()) if v]
    if not blocks:
        return {}
    scale = 1.0
    if len(rs) < 300 and pf > 1:
        pf_mc = 1 + (pf - 1) / 2
        scale = pf_mc / pf       # zisky sa skrátia, straty ostanú -> PF = PF_MC
    horizon = max(1, int(round(trades_per_year * 2)))
    rng = random.Random(seed)
    dds = []
    for _ in range(paths):
        eq = peak = dd = 0.0
        n = 0
        while n < horizon:
            for x in rng.choice(blocks):
                eq += x * scale if x > 0 else x
                peak = max(peak, eq)
                dd = max(dd, peak - eq)
                n += 1
                if n >= horizon:
                    break
        dds.append(dd)
    dds.sort()
    p95 = dds[int(0.95 * (len(dds) - 1))]
    return {"paths": paths, "horizon_trades": horizon, "pf_mc": 1 + (pf - 1) / 2 if len(rs) < 300 and pf > 1 else pf,
            "dd95_r": p95, "risk_pct": (5.0 / p95) if p95 > 0 else None}


def evaluate(rows: Sequence[dict[str, Any]], *, k: int, market: str | None = None, economic: bool = False,
             few_trades: bool = False, year_a_pf: float | None = None, related_pf: float | None = None,
             other_pf: float | None = None, mc_paths: int = 10_000) -> dict[str, Any]:
    """Stav trezoru 8b (a 8c, rok A, MC) z obchodov behu na trezore."""
    from .register import t_req

    rs = r_multiples(rows)
    st = t_stats(rs)
    gp = sum(float(r["profit_abs"]) for r in rows if float(r["profit_abs"]) > 0)
    gl = -sum(float(r["profit_abs"]) for r in rows if float(r["profit_abs"]) < 0)
    pf = gp / gl if gl > 0 else (math.inf if gp > 0 else 0.0)
    years = _years(rows)
    plus = sum(1 for d in years.values() if d["pnl"] > 0)
    share = plus / len(years) if years else 0.0
    worst = min((d["pf"] for d in years.values()), default=None)
    skew_bad = st.get("skew", 0.0) < -1
    req = t_req(max(1, int(k)), economic=economic, few_trades=few_trades, skew=skew_bad)
    n = len(rows)
    n_min_y, n_min_g = (250, 250) if skew_bad else (150, 200)
    span_years = 0.0
    if rows:
        d0 = datetime.fromisoformat(str(rows[0]["open_date"]).replace("Z", "+00:00"))
        d1 = datetime.fromisoformat(str(rows[-1]["close_date"]).replace("Z", "+00:00"))
        span_years = max((d1 - d0).days / 365.25, 1 / 12)
    mc = monte_carlo(rs, trades_per_year=n / span_years if span_years else n, pf=pf, paths=mc_paths) if rs and mc_paths else {}
    reasons: list[str] = []
    if year_a_pf is not None and year_a_pf < 1.0:
        status = "❌"
        reasons.append(f"rok A PF {year_a_pf:.2f} < 1,0")
    elif related_pf is not None and related_pf < 0.95:
        status = "❌"
        reasons.append(f"príbuzný trh PF {related_pf:.2f} < 0,95")
    elif n < n_min_y:
        status = "⏳"
        reasons.append(f"{n} obchodov < {n_min_y}")
    elif st["t"] < req or pf < 1.10:
        status = "❌"
        reasons.append(f"t {st['t']:.2f} < t_req {req:.2f}" if st["t"] < req else f"PF {pf:.2f} < 1,10")
    elif share < 0.6:
        status = "❌"
        reasons.append(f"rokov v pluse {share * 100:.0f} % < 60 %")
    elif n >= n_min_g and pf >= 1.15 and (worst is None or worst >= 0.90):
        status = "✅"
    else:
        status = "🟡"
        reasons.append("na ✅ treba ≥ 200 obchodov, PF ≥ 1,15 a žiadny rok pod 0,90")
    capped = []
    if status == "✅" and not mc:
        capped.append("bez Monte Carla najviac 🟡")
    if status == "✅" and market in RELATED and not RELATED[market]:
        capped.append(f"{market} bez príbuzného trhu (8c) najviac 🟡")
    if status == "✅" and other_pf is not None and other_pf < 1.05:
        capped.append(f"iný typ trhu PF {other_pf:.2f} < 1,05")
    if status == "✅" and related_pf is None and market in RELATED and RELATED[market]:
        capped.append("8c príbuzný trh nezmeraný")
    if capped:
        status = "🟡"
        reasons += capped
    return {"status": status, "reasons": reasons, "trades": n, "pf": pf, "t": st["t"], "t_req": req, "k": int(k),
            "t_detail": st, "years": {y: round(d["pf"], 3) if math.isfinite(d["pf"]) else None for y, d in years.items()},
            "years_positive": share, "worst_year_pf": worst, "skew_r": st.get("skew"), "mc": mc,
            "year_a_pf": year_a_pf, "related_pf": related_pf, "other_pf": other_pf}


def main(argv: list[str] | None = None) -> int:
    from . import register as rg
    from .webapp.store import RunStore

    ap = argparse.ArgumentParser(prog="python -m tester.vault", description=__doc__.split("\n\n")[0])
    ap.add_argument("run_id", help="beh na trezore v histórii")
    ap.add_argument("--hypothesis", required=True)
    ap.add_argument("--vault", default="B", choices=("B", "C"))
    ap.add_argument("--economic", action="store_true", help="bonus za ekonomický dôvod (§2): t_req − 0,3")
    ap.add_argument("--few-trades", action="store_true", help="výnimka pod 75 obchodov za rok: t_req + 0,5")
    ap.add_argument("--year-a-pf", type=float)
    ap.add_argument("--related-pf", type=float, help="PF na L príbuzného trhu (8c)")
    ap.add_argument("--other-pf", type=float, help="PF na L iného typu trhu (8c)")
    ap.add_argument("--paths", type=int, default=10_000, help="cesty Monte Carla (0 = bez MC -> najviac 🟡)")
    a = ap.parse_args(argv)
    store = RunStore()
    rec = store.get(a.run_id)
    if rec is None:
        print(f"beh {a.run_id} v histórii nie je")
        return 2
    market = rg.market_of((rec.get("settings") or {}).get("pair"))
    if market is None:
        print("pár behu nemá v §1 trezor")
        return 2
    k = rg.k_of(market, a.vault) or 1
    res = evaluate(store.trades(a.run_id), k=k, market=market, economic=a.economic, few_trades=a.few_trades,
                   year_a_pf=a.year_a_pf, related_pf=a.related_pf, other_pf=a.other_pf, mc_paths=a.paths)
    mc = res["mc"] or {}
    print(f"trezor {market} {a.vault} ({a.hypothesis}): {res['status']} — {res['trades']} obchodov, PF {res['pf']:.2f}, "
          f"t {res['t']:.2f} / t_req {res['t_req']:.2f} (k {k}), rokov v pluse {res['years_positive'] * 100:.0f} %"
          + (f", MC p95 DD {mc['dd95_r']:.1f} R -> riziko ≤ {mc['risk_pct']:.2f} %" if mc.get("risk_pct") else ""))
    for r in res["reasons"]:
        print(f"  {r}")
    data = rg.load_vaults()
    for o in ((data.get("markets") or {}).get(market) or {}).get("opened") or []:
        if o.get("hypothesis") == a.hypothesis and o.get("vault") == a.vault:
            o["result"] = {"run": a.run_id, "status": res["status"], "t": res["t"], "t_req": res["t_req"], "k": k,
                           "trades": res["trades"], "pf": res["pf"], "reasons": res["reasons"],
                           "risk_pct": mc.get("risk_pct"), "dd95_r": mc.get("dd95_r")}
            rg.save_vaults(data)
            print("  zapísané do vaults.json (výsledok otvorenia) — commitni ho")
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
