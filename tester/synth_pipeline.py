"""Syntetický trh so zasadenou výhodou celou cestou registra (SMERNICA V2, bod 3 zo 4. 12. 2026, `69_A` §2.2–2.3).

Overuje, že reťaz **register → hlavička → hľadanie na L (mriežka, rozpočet) → otvorenie trezoru B → `tester.vault`**
skutočnú výhodu nezahodí (≥ 6 z 10 semien prejde na 🟡 / ✅) a bez výhody nepustí nič (0 z 10). Všetko beží
v **izolovanom registri** (`root` = dočasný adresár: hlavičky, pokusy, `vaults.json`, denník zámkov) — skutočné trezory
sa nikdy nespália (`run_seed` to na konci overí hashom `tester/register/`).

Trh: 15m bary, 26 za deň, pracovné dni, rozdelenie ako ES (§1: L 2015-01 – 2025-09, B 2010-06 – 2014-12), náhodná
prechádzka s pomalou zmenou volatility. Výhoda: po bare s IBS (poloha close v rozsahu baru) < 0,15 má nasledujúcich
4 barov drift nahor. Stratégia: vstup na otvorení ďalšieho baru, SL = 1× priemerný rozsah 20 barov, výstup po
`hold` baroch; mriežka `thr` × `hold` (15 konfigurácií) sa hľadá len na L.

Emulátor, plnenie v2, plató, WF a odolnosť sa tu **nemerajú** (testujú ich vlastné testy na skutočných dátach) —
syntetika overuje štatistickú časť cesty (register, k, t_req, `vault.evaluate`).

    PY -m tester.synth_pipeline run --seeds 0-9 [--no-edge]
    PY -m tester.synth_pipeline batch --n 50 --out plan.json     # 50 náhodných stratégií (nespúšťa sa)
    PY -m tester.synth_pipeline run-batch plan.json --jobs 2       # až so súhlasom (Mac mini / agent, nie MacBook)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Sequence

__all__ = ["market", "trades", "run_seed", "plan_batch", "main", "GRID"]

BARS_PER_DAY = 26
BAR_MIN = 15
L_SPAN = ("2015-01-01", "2025-09-04")
B_SPAN = ("2010-06-07", "2015-01-01")
GRID = [{"thr": thr, "hold": h} for thr in (0.10, 0.15, 0.20, 0.30, 0.40) for h in (2, 4, 8)]
EDGE = {"thr": 0.15, "bars": 4, "drift": 0.06}       # drift v násobkoch σ baru na bar
#: bary dňa, na ktorých sa signál hodnotí (výhoda je zasadená len tam) — ~150 signálov za rok pri thr 0,15
POS = (2, 8, 14, 20)


def market(seed: int, *, edge: bool = True, start: str = B_SPAN[0], end: str = L_SPAN[1]) -> dict[str, Any]:
    """Syntetické 15m bary (numpy polia): čas (ms), open, high, low, close."""
    import numpy as np

    rng = np.random.default_rng(seed)
    d0, d1 = date.fromisoformat(start), date.fromisoformat(end)
    days = [d0 + timedelta(days=i) for i in range((d1 - d0).days) if (d0 + timedelta(days=i)).weekday() < 5]
    n = len(days) * BARS_PER_DAY
    t0 = np.array([datetime(d.year, d.month, d.day, 14, 30, tzinfo=timezone.utc).timestamp() * 1000 for d in days])
    ms = (t0[:, None] + np.arange(BARS_PER_DAY)[None, :] * BAR_MIN * 60_000).ravel().astype("int64")
    vol = np.exp(np.cumsum(rng.normal(0, 0.02, len(days))) * 0.3)
    vol = np.clip(vol / vol.mean(), 0.4, 2.5).repeat(BARS_PER_DAY) * 0.002
    o = np.empty(n)
    h = np.empty(n)
    lo = np.empty(n)
    c = np.empty(n)
    p = 1000.0
    boost = 0
    z = rng.normal(0, 1, (n, 3))
    for i in range(n):
        s = vol[i] * p
        mu = EDGE["drift"] * s if (edge and boost > 0) else 0.0
        boost = max(0, boost - 1)
        o[i] = p
        path = p + np.cumsum(np.r_[mu / 3 + s / math.sqrt(3) * z[i, :2], mu / 3 + s / math.sqrt(3) * z[i, 2]])
        c[i] = path[-1]
        h[i] = max(o[i], path.max()) + abs(s * 0.1 * z[i, 0])
        lo[i] = min(o[i], path.min()) - abs(s * 0.1 * z[i, 1])
        rng_ = h[i] - lo[i]
        if edge and rng_ > 0 and i % BARS_PER_DAY in POS and (c[i] - lo[i]) / rng_ < EDGE["thr"]:
            boost = EDGE["bars"]
        p = c[i]
    return {"ms": ms, "open": o, "high": h, "low": lo, "close": c}


def trades(mk: dict[str, Any], thr: float, hold: int, start: str, end: str) -> list[dict[str, Any]]:
    """Obchody stratégie (long po bare s IBS < thr) v okne [start, end) — riadky ako `rows_from_trades`."""
    import numpy as np

    ms, o, h, lo, c = mk["ms"], mk["open"], mk["high"], mk["low"], mk["close"]
    a = int(datetime.fromisoformat(start).replace(tzinfo=timezone.utc).timestamp() * 1000)
    b = int(datetime.fromisoformat(end).replace(tzinfo=timezone.utc).timestamp() * 1000)
    rng_ = h - lo
    ibs = np.where(rng_ > 0, (c - lo) / np.where(rng_ > 0, rng_, 1), 0.5)
    avg = np.convolve(rng_, np.ones(20) / 20, mode="full")[: len(rng_)]
    out = []
    i = 20
    n = len(ms)
    while i < n - hold - 1:
        if ms[i] < a or ms[i] >= b or ibs[i] >= thr or i % BARS_PER_DAY not in POS:
            i += 1
            continue
        e = i + 1
        entry, sl = o[e], o[e] - avg[i]
        exit_p, j = None, e
        for j in range(e, min(e + hold, n)):
            if lo[j] <= sl:
                exit_p = sl
                break
        if exit_p is None:
            j = min(e + hold, n) - 1
            exit_p = c[j]
        pnl = (exit_p - entry) * 1.0 - 0.0002 * entry          # náklad ~2 bp na obchod
        iso = lambda x: datetime.fromtimestamp(int(x) / 1000, timezone.utc).isoformat()   # noqa: E731
        out.append({"open_date": iso(ms[e]), "close_date": iso(ms[j] + BAR_MIN * 60_000), "profit_abs": float(pnl),
                    "open_rate": float(entry), "initial_stop_loss_abs": float(sl), "amount": 1.0, "point_value": 1.0})
        i = j + 1
    return out


def _pf(rows: Sequence[dict[str, Any]]) -> float:
    gp = sum(r["profit_abs"] for r in rows if r["profit_abs"] > 0)
    gl = -sum(r["profit_abs"] for r in rows if r["profit_abs"] < 0)
    return gp / gl if gl > 0 else (math.inf if gp > 0 else 0.0)


_HEADER = """# Hypotéza `{h}`

## Dôvod edge
Syntetický trh so zasadenou výhodou po bare s nízkym IBS (test cesty registra, 69_A §2.2).

## Zdroj
tester.synth_pipeline, semeno {seed}.

## Štúdie a výskumy
žiadne

## Mriežka
`thr` 0,10–0,40, `hold` 2–8 (15 konfigurácií)

## Trhy
ES

## Obdobie L
ES 2015-01 – 2025-09

## Hranice brán
podľa smernice

## Typ vstupu a filter IBS + pin bar
market, IBS filter je logika stratégie
"""


def _register_snapshot() -> str:
    from tradebot.core.paths import REGISTER_DIR

    h = hashlib.sha256()
    for p in sorted(Path(REGISTER_DIR).rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(REGISTER_DIR)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def run_seed(seed: int, *, edge: bool = True, root: Path | None = None, k0: int = 11, mk=None,
             grid: Sequence[dict[str, Any]] = GRID) -> dict[str, Any]:
    """Celá cesta pre jedno semeno v izolovanom registri: hlavička, pokusy mriežky na L, výber víťaza na L, otvorenie
    trezoru B (k0 = k trhu), obchody na B, `vault.evaluate`. Vráti stav trezoru a čísla."""
    from . import register as rg
    from .vault import evaluate

    pred = _register_snapshot()
    tmp = None
    if root is None:
        tmp = tempfile.TemporaryDirectory(prefix="synth_reg_")
        root = Path(tmp.name)
    try:
        hyp = f"synth-{'edge' if edge else 'null'}-{seed}"
        (root / f"{hyp}.md").write_text(_HEADER.format(h=hyp, seed=seed), encoding="utf-8")
        rg.save_vaults({"markets": {"ES": {"k0": {"B": {"k": k0}}}}}, root)
        mk = mk or market(seed, edge=edge)
        best = None
        for g in grid:
            rows = trades(mk, g["thr"], g["hold"], *L_SPAN)
            rg.append(hyp, {"source": "grid", "key": "synth", "market": "ES", "tf": "15m", "params": g,
                            "timerange": "20150101-20250904", "pf": _pf(rows), "trades": len(rows),
                            "monthly": rg.monthly_pnl(rows)}, root, committed=lambda p: True)
            if best is None or _pf(rows) > best[1]:
                best = (g, _pf(rows), len(rows))
        o = rg.open_vault(hyp, "ES", "B", ["synth"], root, committed=lambda p: True,
                          k0_committed=lambda *a, **k: True, head_vaults=lambda r=None: None)
        vrows = trades(mk, best[0]["thr"], best[0]["hold"], B_SPAN[0], B_SPAN[1])
        ev = evaluate(vrows, k=o["k"], market="ES", timerange=o["timerange"], mc_paths=0, regime_ok=True)
        return {"seed": seed, "edge": edge, "best": best[0], "pf_l": best[1], "trades_l": best[2], "k": o["k"],
                "status": ev["status"], "pf_b": ev["pf"], "t": ev["t"], "t_req": ev["t_req"], "trades_b": ev["trades"],
                "reasons": ev["reasons"], "passed": ev["status"] in ("✅", "🟡")}
    finally:
        if tmp is not None:
            tmp.cleanup()
        if _register_snapshot() != pred:          # pojistka 69_A A11: skutočný register sa nesmie zmeniť
            raise RuntimeError("syntetická cesta zmenila tester/register — zastavené")


def plan_batch(n: int = 50, seed: int = 0) -> dict[str, Any]:
    """Dávka n náhodných stratégií bez výhody celou cestou (69_A §2.3/2): každá má vlastné semeno trhu a náhodnú
    mriežku 300 konfigurácií (thr, hold, SL v násobkoch rozsahu). Len plán — beh schvaľuje používateľ."""
    rng = random.Random(seed)
    jobs = []
    for i in range(n):
        jobs.append({"id": i, "market_seed": 10_000 + i, "edge": False,
                     "grid": [{"thr": round(rng.uniform(0.02, 0.6), 3), "hold": rng.choice((1, 2, 3, 4, 6, 8, 12, 16))}
                              for _ in range(300)]})
    return {"created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kind": "synth_pipeline null",
            "expect": "✅ 0/50, 🟡 ≤ 2/50", "plan_total": n, "jobs": jobs,
            "note": "hub púšťa len backtesty; túto dávku púšťa `run-batch` na Mac mini alebo agentovi (nie MacBook), "
                    "každý job v izolovanom registri"}


def _seeds(text: str) -> list[int]:
    a, _, b = text.partition("-")
    return list(range(int(a), int(b or a) + 1))


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tester.synth_pipeline", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--seeds", default="0-9")
    r.add_argument("--no-edge", action="store_true")
    b = sub.add_parser("batch")
    b.add_argument("--n", type=int, default=50)
    b.add_argument("--out", required=True)
    rb = sub.add_parser("run-batch")
    rb.add_argument("plan")
    rb.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    if a.cmd == "batch":
        Path(a.out).write_text(json.dumps(plan_batch(a.n), indent=1), encoding="utf-8")
        print(f"plán {a.n} jobov: {a.out} (nespustené)")
        return 0
    if a.cmd == "run-batch":
        plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
        from concurrent.futures import ProcessPoolExecutor

        with ProcessPoolExecutor(max(1, a.jobs)) as ex:
            res = list(ex.map(_job, plan["jobs"]))
        ok = sum(1 for x in res if x["passed"])
        print(f"prešlo {ok}/{len(res)} (očakávanie {plan['expect']})")
        return 0
    res = [run_seed(s, edge=not a.no_edge) for s in _seeds(a.seeds)]
    for x in res:
        print(f"semeno {x['seed']}: {x['status']} PF L {x['pf_l']:.2f} ({x['trades_l']}) | B PF {x['pf_b']:.2f}, "
              f"{x['trades_b']} obch, t {x['t']:.2f} / {x['t_req']:.2f} | {x['best']}")
    print(f"prešlo {sum(1 for x in res if x['passed'])}/{len(res)}")
    return 0


def _job(job: dict[str, Any]) -> dict[str, Any]:
    return run_seed(job["market_seed"], edge=job["edge"], grid=job["grid"])


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
