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

Dni sú všetky obchodné dni (po–pi) od prvého po posledný obchod, deň bez obchodu = 0. Denný MAE z 1m sviečok,
keď sú (`daily_matrix(..., m1=)`), inak MAE celého obchodu v každom jeho dni (prísne). p99 dennej straty súbežných
kópií ≤ 4 % (8b). Pravdepodobnosti z blokového bootstrapu dní (blok 5 obchodných dní, spoločný pre všetkých členov, aby ostala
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
LIMITS = {"p_daily4": 0.02, "p_dd8": 0.05, "risk_pct": 1.5, "per_index": 2, "corr": 0.5, "sortino": 1.0, "p99_loss": 4.0}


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


def _business_days(first: str, last: str) -> list[str]:
    from datetime import date, timedelta

    d, end = date.fromisoformat(first), date.fromisoformat(last)
    out = []
    while d <= end:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


def intraday_mae(row: dict[str, Any], m1: Any) -> dict[str, float] | None:
    """Najhorší pohyb proti obchodu **v každom dni** z 1m sviečok (v R ≥ 0), alebo None bez dát/SL (34_A A7)."""
    try:
        e, sl = float(row["open_rate"]), float(row["initial_stop_loss_abs"])
    except (KeyError, TypeError, ValueError):
        return None
    if m1 is None or e == sl:
        return None
    import pandas as pd

    o, c = pd.Timestamp(_dt(row["open_date"])), pd.Timestamp(_dt(row["close_date"]))
    part = m1.loc[(m1.index >= o) & (m1.index <= c)]
    if part.empty:
        return None
    short = bool(row.get("is_short"))
    worst = part["high"].groupby(part.index.date).max() if short else part["low"].groupby(part.index.date).min()
    out = {}
    for d, w in worst.items():
        out[d.isoformat()] = max(0.0, (float(w) - e) if short else (e - float(w))) / abs(e - sl)
    return out


def daily_matrix(members: Sequence[Member], m1: dict[str, Any] | None = None
                 ) -> tuple[list[str], list[list[float]], list[list[float]]]:
    """(dni, PnL v % účtu [deň][člen], najhorší medzidenný pokles v % [deň][člen]).

    Dni = **všetky obchodné dni** (po–pi) od prvého po posledný obchod portfólia; deň bez obchodu má 0 (34_A A7 —
    Sortino, korelácie aj bootstrap inak videli len dni s obchodom). Víkendový deň s obchodom sa pridá. MAE: z 1m
    sviečok po dňoch, keď je `m1[meno člena]` (DataFrame s UTC indexom), inak MAE celého obchodu v každom jeho dni
    (prísny odhad)."""
    days: set[str] = set()
    per: list[dict[str, float]] = []
    mae: list[dict[str, float]] = []
    for m in members:
        p: dict[str, float] = {}
        w: dict[str, float] = {}
        bars = (m1 or {}).get(m.name)
        for r in m.rows:
            got = _r_and_mae(r)
            if got is None:
                continue
            rr, ma = got
            o, c = _dt(r["open_date"]), _dt(r["close_date"])
            dc = c.date().isoformat()
            p[dc] = p.get(dc, 0.0) + rr * m.risk_pct
            by_day = intraday_mae(r, bars) if bars is not None else None
            d = o.date()
            while d <= c.date():
                k = d.isoformat()
                x = by_day.get(k, 0.0) if by_day is not None else ma
                if k == dc:
                    x = max(x, -min(rr, 0.0))          # deň zatvorenia nesie aspoň realizovanú stratu
                w[k] = w.get(k, 0.0) + x * m.risk_pct
                days.add(k)
                d = d.fromordinal(d.toordinal() + 1)
            days.add(dc)
        per.append(p)
        mae.append(w)
    if not days:
        return [], [], []
    ds = sorted(set(_business_days(min(days), max(days))) | days)
    return ds, [[p.get(d, 0.0) for p in per] for d in ds], [[w.get(d, 0.0) for w in mae] for d in ds]


def daily_loss_p99(pnl: Sequence[Sequence[float]], mae: Sequence[Sequence[float]]) -> float | None:
    """p99 dennej straty všetkých súbežných kópií spolu (% účtu, kladné = strata) — 8b: ≤ 4 %."""
    if not pnl:
        return None
    losses = sorted(max(sum(w), -sum(r)) for r, w in zip(pnl, mae))
    return losses[min(len(losses) - 1, int(math.ceil(0.99 * len(losses))) - 1)]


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


#: Denný stop účtu (krok 12, U1.1): −4 % od 00:00 Europe/Prague, základ max(balance, equity) k začiatku dňa.
DAILY_STOP_PCT = 4.0
DAILY_STOP_TZ = "Europe/Prague"


def _stats(pnls: Sequence[float], daily: Sequence[float]) -> dict[str, Any]:
    gp = sum(x for x in pnls if x > 0)
    gl = -sum(x for x in pnls if x < 0)
    eq = peak = dd = 0.0
    for x in daily:
        eq += x
        peak = max(peak, eq)
        dd = max(dd, peak - eq)
    return {"pnl_pct": sum(pnls), "pf": gp / gl if gl > 0 else (math.inf if gp > 0 else None), "max_dd_pct": dd,
            "sortino": sortino([x / 100.0 for x in daily]) if daily else None, "trades": len(pnls)}


def daily_stop_sim(members: Sequence[Member], *, stop_pct: float = DAILY_STOP_PCT, tz: str = DAILY_STOP_TZ) -> dict[str, Any]:
    """**Len informačne** (používateľ 29. 11. 2026): ako by portfólio šlo s denným stopom účtu −4 %. Do brán, stavu,
    poradia ani registra nevstupuje.

    Deň = od 00:00 `tz`; základ = max(balance, equity) k začiatku dňa — tu z **uzavretých obchodov** (equita
    otvorených pozícií z 1m sa nesimuluje), takže základ = balance po obchodoch zavretých pred polnocou. Stop sa
    spustí pri zatvorení obchodu, po ktorom je realizovaná strata dňa ≥ `stop_pct` % základu. Pozície otvorené
    v okamihu stopu (aj tie, ktoré by sa zatvorili až v ďalší deň) sa zavrú v deň stopu: ich strata ostane, zisk sa
    zahodí (pesimisticky — skutočná cena zavretia nie je známa); vstupy po stope v ten deň sa zahodia. PnL v % účtu = R × riziko člena (jednoduchý, nie zložený)."""
    from zoneinfo import ZoneInfo

    z = ZoneInfo(tz)
    items = []
    for m in members:
        for r in m.rows:
            got = _r_and_mae(r)
            if got is None:
                continue
            o, c = _dt(r["open_date"]), _dt(r["close_date"])
            items.append({"member": m.name, "open": o, "close": c, "pnl": got[0] * m.risk_pct,
                          "day_open": o.astimezone(z).date().isoformat(), "day_close": c.astimezone(z).date().isoformat()})
    base_pnls = [x["pnl"] for x in items]
    if not items:
        return {"info": True, "stop_pct": stop_pct, "days_stopped": [], "without": _stats([], []), "with": _stats([], [])}
    balance = 100.0
    stopped: dict[str, Any] = {}             # deň -> čas stopu
    kept: list[dict[str, Any]] = []
    by_close = sorted(items, key=lambda x: x["close"])
    day_base: dict[str, float] = {}
    day_loss: dict[str, float] = {}
    for x in by_close:
        if x["day_open"] in stopped and x["open"] >= stopped[x["day_open"]]:
            continue                          # vstup po stope v ten deň sa zahodí
        pnl = x["pnl"]
        d = x["day_close"]
        # bol otvorený pri niektorom stope (aj keď sa zatvoril až v ďalší deň): zavretý pri stope, zisk sa zahodí
        cut = [day for day, t in stopped.items() if x["open"] < t < x["close"]]
        if cut:
            pnl = min(pnl, 0.0)
            d = min(cut)
        day_base.setdefault(d, balance)          # základ = balance k 00:00 (pred prvým zatvorením dňa)
        balance += pnl
        kept.append({**x, "pnl": pnl, "day_close": d})
        day_loss[d] = day_loss.get(d, 0.0) + pnl
        if d not in stopped and day_loss[d] <= -stop_pct / 100.0 * day_base[d]:
            stopped[d] = x["close"]

    def daily(rows: Sequence[dict[str, Any]]) -> list[float]:
        per: dict[str, float] = {}
        for x in rows:
            per[x["day_close"]] = per.get(x["day_close"], 0.0) + x["pnl"]
        if not per:
            return []
        ds = sorted(set(_business_days(min(per), max(per))) | set(per))
        return [per.get(d, 0.0) for d in ds]

    return {"info": True, "label": "informačne: ako by to šlo s denným stopom", "stop_pct": stop_pct, "tz": tz,
            "basis": "uzavreté obchody (bez 1m equity otvorených pozícií)",
            "days_stopped": sorted(stopped), "n_days_stopped": len(stopped),
            "dropped_trades": len(items) - len(kept),
            "without": _stats(base_pnls, daily(items)), "with": _stats([x["pnl"] for x in kept], daily(kept))}


def check(members: Sequence[Member], *, paths: int = 10_000, seed: int = 1, m1: dict[str, Any] | None = None,
          sources: dict[str, bool] | None = None) -> dict[str, Any]:
    """Všetky brány kroku 11 naraz; `passed` = všetky prejdú. `sources` = {meno: beh je WF OOS alebo trezor}."""
    names = [m.name for m in members]
    days, pnl, mae = daily_matrix(members, m1)
    sim = simulate(pnl, mae, paths=paths, seed=seed)
    con = concurrency(members)
    cor = correlations(pnl, names)
    so = sortino([sum(r) / 100.0 for r in pnl]) if pnl else None
    p99 = daily_loss_p99(pnl, mae)
    lim = LIMITS
    gates = {
        "p_daily4": sim["p_daily4"] <= lim["p_daily4"] if sim["paths"] else None,
        "p_dd8": sim["p_dd8"] <= lim["p_dd8"] if sim["paths"] else None,
        "risk": con["max_risk_pct"] <= lim["risk_pct"] + 1e-9,
        "per_index": all(v <= lim["per_index"] for v in con["max_per_index"].values()),
        "corr": all(v <= lim["corr"] for v in cor.values()),
        "sortino": None if so is None else so >= lim["sortino"],
        "p99_loss": None if p99 is None else p99 <= lim["p99_loss"],
        "members_oos": None if sources is None else all(sources.get(n, False) for n in names),
    }
    no_sl = {m.name: sum(1 for r in m.rows if _r_and_mae(r) is None) for m in members}
    sim = {k: v for k, v in sim.items() if k != "days"}
    return {"members": names, "days": len(days), "sim_days": 252, **sim, **con, "correlations": cor, "sortino": so,
            "p99_loss": p99, "no_sl": {k: v for k, v in no_sl.items() if v}, "gates": gates,
            "passed": all(v is True for v in gates.values()),
            # len informačne, mimo brán aj `passed` (používateľ 29. 11. 2026)
            "daily_stop_info": daily_stop_sim(members)}


def main(argv: list[str] | None = None) -> int:
    from .webapp.store import RunStore

    ap = argparse.ArgumentParser(prog="python -m tester.account_risk", description=__doc__.split("\n\n")[0])
    ap.add_argument("--member", action="append", required=True, metavar="MENO:RUN_ID:RIZIKO_%[:INDEX]",
                    help="člen portfólia: beh v histórii (WF OOS alebo trezor), riziko na obchod v %, index (US, GOLD, EUR, BTC)")
    ap.add_argument("--paths", type=int, default=10_000)
    a = ap.parse_args(argv)
    store = RunStore()
    members = []
    sources: dict[str, bool] = {}
    for spec in a.member:
        parts = spec.split(":")
        if len(parts) < 3:
            ap.error(f"--member {spec}: MENO:RUN_ID:RIZIKO_%[:INDEX]")
        rec = store.get(parts[1]) or {}
        sym = str((rec.get("settings") or {}).get("pair") or "").split("/")[0].upper()
        idx = parts[3] if len(parts) > 3 else INDEX.get(sym, sym)
        members.append(Member(parts[0], store.trades(parts[1]), float(parts[2]), idx))
        note = str(rec.get("note") or "")
        sources[parts[0]] = (": trezor " in note) or ("walk-forward" in note.lower()) or ("wf oos" in note.lower())
    res = check(members, paths=a.paths, sources=sources)
    g = res["gates"]

    def ok(k: str) -> str:
        return "áno" if g[k] else ("nie" if g[k] is False else "—")

    print(f"portfólio {', '.join(res['members'])}: {res['days']} dní")
    print(f"  P(denný pokles ≥ 4 %) {res['p_daily4'] * 100:.2f} % (≤ 2 %: {ok('p_daily4')}), P(DD ≥ 8 %) {res['p_dd8'] * 100:.2f} % "
          f"(≤ 5 %: {ok('p_dd8')})")
    print(f"  súčasné riziko max {res['max_risk_pct']:.2f} % (≤ 1,5 %: {ok('risk')}), na index {res['max_per_index']} (≤ 2: {ok('per_index')})")
    print("  korelácie: " + ", ".join(f"{k} {v:.2f}" for k, v in res["correlations"].items()) + f" (≤ 0,5: {ok('corr')})")
    print(f"  Sortino {res['sortino'] if res['sortino'] is None else round(res['sortino'], 2)} (≥ 1,0: {ok('sortino')})")
    print(f"  p99 dennej straty súbežných kópií {res['p99_loss'] if res['p99_loss'] is None else round(res['p99_loss'], 2)} % "
          f"(≤ 4 %: {ok('p99_loss')}); členovia z WF OOS / trezoru: {ok('members_oos')}")
    if res["no_sl"]:
        print("  POZOR obchody bez SL (bez R, vynechané): " + ", ".join(f"{k} {v}" for k, v in res["no_sl"].items()))
    print("  PREŠLO" if res["passed"] else "  NEPREŠLO")
    ds = res["daily_stop_info"]

    def st(x: dict[str, Any]) -> str:
        pf = "—" if x["pf"] is None else ("∞" if not math.isfinite(x["pf"]) else f"{x['pf']:.2f}")
        so = "—" if x["sortino"] is None else f"{x['sortino']:.2f}"
        return f"PnL {x['pnl_pct']:+.2f} %, PF {pf}, max DD {x['max_dd_pct']:.2f} %, Sortino {so}, {x['trades']} obch"

    print(f"\n  {ds.get('label', 'informačne')} −{ds['stop_pct']:g} % od 00:00 Praha ({ds.get('basis', '')}) — "
          "do brán, stavu ani poradia nejde:")
    print(f"    bez stopu: {st(ds['without'])}")
    print(f"    so stopom: {st(ds['with'])}; dní so stopom {len(ds['days_stopped'])}"
          + (f", zahodených obchodov {ds.get('dropped_trades', 0)}" if ds.get("dropped_trades") else ""))
    if ds["days_stopped"]:
        print("    dni: " + ", ".join(ds["days_stopped"]))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
