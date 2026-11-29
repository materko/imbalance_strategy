"""Portfólio a prop riziko všetkých stratégií jedného účtu (SMERNICA V2 krok 11, zadanie U9).

Člen = obchody stratégie (z walk-forward OOS a trezorov, nie z ladenia) + riziko na obchod v % účtu + index
(MNQ, MYM, ES a US500 / US100 sú jeden index). Peniaze obchodu = R × riziko (pevný podiel z účtu na začiatku), denná
equita nesie aj **MAE otvorených pozícií** (najhorší medziobchodný pohyb proti), takže denný pokles vidí aj
pozície, ktoré sa neskôr zotavili.

Brány:

| čo | hranica |
|---|---|
| P(denný pokles ≥ 4 %) | ≤ 2 % |
| P(DD ≥ 8 %) | ≤ 5 % |
| súčasné riziko | ≤ 1,5 % |
| stratégie na jeden index naraz | ≤ 2 |
| korelácia denného PnL | ≤ 0,5 |
| Sortino portfólia (WF OOS a trezory) | ≥ 1,0 |

Pravdepodobnosti z blokového bootstrapu dní (blok 5 obchodných dní, spoločný pre všetkých členov, aby ostala
korelácia), 10 000 ciest × 12 mesiacov (252 dní).

    PY -m tester.account_risk --member ibsentrynet:<run_id>:0.5:US --member spravynet:<run_id>:0.5:GOLD
"""

from __future__ import annotations

import argparse
import math
import random
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Sequence

from .overfit import sortino

__all__ = ["Member", "INDEX", "daily_matrix", "concurrency", "correlations", "simulate", "check", "LIMITS", "main"]

#: Jeden index = jeden zdroj rizika (V2: MNQ, MYM a ES/US500 sú jeden index).
INDEX = {"MNQ": "US", "MYM": "US", "ES": "US", "MES": "US", "NAS100": "US", "US100": "US", "US500": "US", "DJ30": "US",
         "US30": "US", "MGC": "GOLD", "XAU": "GOLD", "XAUUSD": "GOLD", "6E": "EUR", "EURUSD": "EUR", "BTC": "BTC"}
LIMITS = {"p_daily4": 0.02, "p_dd8": 0.05, "risk_pct": 1.5, "per_index": 2, "corr": 0.5, "sortino": 1.0}


@dataclass
class Member:
    name: str
    rows: list[dict[str, Any]]
    risk_pct: float
    index: str


def _dt(s: Any) -> datetime:
    return datetime.fromisoformat(str(s).replace("Z", "+00:00"))


def _r_and_mae(r: dict[str, Any]) -> tuple[float, float] | None:
    """(R obchodu, MAE v R ≥ 0) z riadku obchodu; None bez SL."""
    try:
        e, sl = float(r["open_rate"]), float(r["initial_stop_loss_abs"])
        q, pv = float(r.get("amount") or 0), float(r.get("point_value") or 1)
    except (KeyError, TypeError, ValueError):
        return None
    risk = abs(e - sl) * q * pv
    if risk <= 0:
        return None
    rr = float(r["profit_abs"]) / risk
    short = bool(r.get("is_short"))
    worst = r.get("max_rate") if short else r.get("min_rate")
    mae = 0.0
    if worst is not None:
        mae = max(0.0, (float(worst) - e) if short else (e - float(worst))) / abs(e - sl)
    return rr, max(mae, -min(rr, 0.0))


def daily_matrix(members: Sequence[Member]) -> tuple[list[str], list[list[float]], list[list[float]]]:
    """(dni, PnL v % účtu [deň][člen], najhorší medzidenný pokles v % [deň][člen]). Deň = deň zatvorenia (PnL)
    a každý deň, keď bol obchod otvorený (MAE)."""
    days: set[str] = set()
    per: list[dict[str, float]] = []
    mae: list[dict[str, float]] = []
    for m in members:
        p: dict[str, float] = {}
        w: dict[str, float] = {}
        for r in m.rows:
            got = _r_and_mae(r)
            if got is None:
                continue
            rr, ma = got
            o, c = _dt(r["open_date"]), _dt(r["close_date"])
            dc = c.date().isoformat()
            p[dc] = p.get(dc, 0.0) + rr * m.risk_pct
            d = o.date()
            while d <= c.date():
                k = d.isoformat()
                w[k] = w.get(k, 0.0) + ma * m.risk_pct
                days.add(k)
                d = d.fromordinal(d.toordinal() + 1)
            days.add(dc)
        per.append(p)
        mae.append(w)
    ds = sorted(d for d in days if datetime.fromisoformat(d).weekday() < 5 or any(d in p for p in per))
    return ds, [[p.get(d, 0.0) for p in per] for d in ds], [[w.get(d, 0.0) for w in mae] for d in ds]


def concurrency(members: Sequence[Member]) -> dict[str, Any]:
    """Najväčšie súčasné riziko (% účtu) a najviac naraz otvorených stratégií na jeden index."""
    ev: list[tuple[datetime, int, int]] = []
    for i, m in enumerate(members):
        for r in m.rows:
            ev.append((_dt(r["open_date"]), 1, i))
            ev.append((_dt(r["close_date"]), -1, i))
    ev.sort(key=lambda x: (x[0], x[1]))
    open_n = [0] * len(members)
    risk = best_risk = 0.0
    per_index: dict[str, int] = {}
    worst_index: dict[str, int] = {}
    for _t, kind, i in ev:
        before = open_n[i] > 0
        open_n[i] += kind
        now = open_n[i] > 0
        if before != now:
            risk += members[i].risk_pct * (1 if now else -1)
            idx = members[i].index
            per_index[idx] = per_index.get(idx, 0) + (1 if now else -1)
            worst_index[idx] = max(worst_index.get(idx, 0), per_index[idx])
        best_risk = max(best_risk, risk)
    return {"max_risk_pct": best_risk, "max_per_index": worst_index}


def correlations(matrix: Sequence[Sequence[float]], names: Sequence[str]) -> dict[str, float]:
    out = {}
    n = len(names)
    for a in range(n):
        for b in range(a + 1, n):
            xs = [row[a] for row in matrix]
            ys = [row[b] for row in matrix]
            mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
            vx = sum((x - mx) ** 2 for x in xs)
            vy = sum((y - my) ** 2 for y in ys)
            out[f"{names[a]} × {names[b]}"] = (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / math.sqrt(vx * vy)
                                               if vx > 0 and vy > 0 else 0.0)
    return out


def simulate(pnl: Sequence[Sequence[float]], mae: Sequence[Sequence[float]], *, paths: int = 10_000, days: int = 252,
             block: int = 5, seed: int = 1, daily_limit: float = 4.0, dd_limit: float = 8.0) -> dict[str, float]:
    """P(denný pokles ≥ `daily_limit` %) a P(DD ≥ `dd_limit` %) z blokového bootstrapu dní portfólia."""
    tot = [sum(r) for r in pnl]
    worst = [sum(w) for w in mae]
    n = len(tot)
    if n < block:
        return {"p_daily4": float("nan"), "p_dd8": float("nan"), "paths": 0}
    rng = random.Random(seed)
    hit_d = hit_dd = 0
    for _ in range(paths):
        eq = peak = 100.0
        day_hit = dd_hit = False
        d = 0
        while d < days:
            s = rng.randrange(0, n - block + 1)
            for j in range(s, s + block):
                start = eq
                low = start - worst[j] * start / 100.0          # najhoršie v dni vrátane MAE otvorených pozícií
                eq = start + tot[j] * start / 100.0
                trough = min(low, eq)
                if (start - trough) / start * 100.0 >= daily_limit:
                    day_hit = True
                peak = max(peak, start)
                if (peak - trough) / peak * 100.0 >= dd_limit:
                    dd_hit = True
                peak = max(peak, eq)
                d += 1
                if d >= days:
                    break
        hit_d += day_hit
        hit_dd += dd_hit
    return {"p_daily4": hit_d / paths, "p_dd8": hit_dd / paths, "paths": paths, "days": days, "block": block}


def check(members: Sequence[Member], *, paths: int = 10_000, seed: int = 1) -> dict[str, Any]:
    """Všetky brány kroku 11 naraz; `passed` = všetky prejdú."""
    names = [m.name for m in members]
    days, pnl, mae = daily_matrix(members)
    sim = simulate(pnl, mae, paths=paths, seed=seed)
    con = concurrency(members)
    cor = correlations(pnl, names)
    so = sortino([sum(r) / 100.0 for r in pnl]) if pnl else None
    lim = LIMITS
    gates = {
        "p_daily4": sim["p_daily4"] <= lim["p_daily4"] if sim["paths"] else None,
        "p_dd8": sim["p_dd8"] <= lim["p_dd8"] if sim["paths"] else None,
        "risk": con["max_risk_pct"] <= lim["risk_pct"] + 1e-9,
        "per_index": all(v <= lim["per_index"] for v in con["max_per_index"].values()),
        "corr": all(v <= lim["corr"] for v in cor.values()),
        "sortino": None if so is None else so >= lim["sortino"],
    }
    return {"members": names, "days": len(days), **sim, **con, "correlations": cor, "sortino": so, "gates": gates,
            "passed": all(v is True for v in gates.values())}


def main(argv: list[str] | None = None) -> int:
    from .webapp.store import RunStore

    ap = argparse.ArgumentParser(prog="python -m tester.account_risk", description=__doc__.split("\n\n")[0])
    ap.add_argument("--member", action="append", required=True, metavar="MENO:RUN_ID:RIZIKO_%[:INDEX]",
                    help="člen portfólia: beh v histórii (WF OOS alebo trezor), riziko na obchod v %, index (US, GOLD, EUR, BTC)")
    ap.add_argument("--paths", type=int, default=10_000)
    a = ap.parse_args(argv)
    store = RunStore()
    members = []
    for spec in a.member:
        parts = spec.split(":")
        if len(parts) < 3:
            ap.error(f"--member {spec}: MENO:RUN_ID:RIZIKO_%[:INDEX]")
        rec = store.get(parts[1]) or {}
        sym = str((rec.get("settings") or {}).get("pair") or "").split("/")[0].upper()
        idx = parts[3] if len(parts) > 3 else INDEX.get(sym, sym)
        members.append(Member(parts[0], store.trades(parts[1]), float(parts[2]), idx))
    res = check(members, paths=a.paths)
    g = res["gates"]

    def ok(k: str) -> str:
        return "áno" if g[k] else ("nie" if g[k] is False else "—")

    print(f"portfólio {', '.join(res['members'])}: {res['days']} dní")
    print(f"  P(denný pokles ≥ 4 %) {res['p_daily4'] * 100:.2f} % (≤ 2 %: {ok('p_daily4')}), P(DD ≥ 8 %) {res['p_dd8'] * 100:.2f} % "
          f"(≤ 5 %: {ok('p_dd8')})")
    print(f"  súčasné riziko max {res['max_risk_pct']:.2f} % (≤ 1,5 %: {ok('risk')}), na index {res['max_per_index']} (≤ 2: {ok('per_index')})")
    print("  korelácie: " + ", ".join(f"{k} {v:.2f}" for k, v in res["correlations"].items()) + f" (≤ 0,5: {ok('corr')})")
    print(f"  Sortino {res['sortino'] if res['sortino'] is None else round(res['sortino'], 2)} (≥ 1,0: {ok('sortino')})")
    print("  PREŠLO" if res["passed"] else "  NEPREŠLO")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
