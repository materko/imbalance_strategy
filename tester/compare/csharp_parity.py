"""Porovnanie stratégie s C# jadrom proti jej Python predlohe — bar po bare, na rovnosť.

    python -m tester.compare.csharp_parity --exchange binance --from 2026-08-24 --to 2026-09-04
    python -m tester.compare.csharp_parity --profile docs/profily_archiv/ibs/btcusdt_3m_binance_ny_sl.json \
        --from 2025-09-04 --to 2026-09-04 --set tradeDirection=Indicator --set indAdx=true

    python -m tester.compare.csharp_parity --runs 20260919-220413-134bdd 20260919-220445-9886a0

Oba enginy bežia v rovnakom `EngineRunner` (ten istý model vyplnenia, ten istý HTF feeder,
ten istý seeding), takže dostanú bit po bite rovnaké vstupy; na každom bare sa porovnajú
ordery, kresby, udalosti stavu, koniec seansy aj hodiny. Backtest povie „iný počet obchodov",
toto povie **na ktorom bare a v čom** sa enginy rozišli.

`--roll-adjust on` (predvolené CLI, SMERNICA V2 U5.2): futures stratégia s `roll_adjusted` dostane predhistóriu
v mierke kontraktu prvého baru (`rolls.scale_to`) a na prvom bare nového kontraktu `MarketContext.roll_jump`
(`rolls.RollJumps`), tak ako v emulátore. Stratégia bez príznaku ide vždy bez back-adjustu.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import fields, is_dataclass
from enum import Enum
from typing import Any

from tradebot.adapters.freqtrade.runner import EngineRunner
from tradebot.core import load_profile, rolls
from tradebot.core.candles import timeframe_minutes
from tradebot.core.types import Bar
from tradebot.core.warmup import seed_engine
from tradebot.strategies import get_spec

from .scan_zones import _load, _to_bar

__all__ = ["Mismatch", "compare", "compare_frames", "compare_runs", "main"]


def _plain(obj: Any) -> Any:
    """Objekt jadra -> porovnateľná štruktúra (dataclass podľa polí, enum podľa hodnoty)."""
    if is_dataclass(obj) and not isinstance(obj, type):
        return {"__type__": type(obj).__name__.replace("CSharp", "").replace("IBS", ""),
                **{f.name: _plain(getattr(obj, f.name)) for f in fields(obj)}}
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, (list, tuple)):
        return [_plain(x) for x in obj]
    if isinstance(obj, (frozenset, set)):
        return sorted(_plain(x) for x in obj)
    if isinstance(obj, str):
        return str(obj)
    if isinstance(obj, float) and obj != obj:
        return "nan"  # NaN sa nerovná sám sebe
    return obj


class Mismatch(dict):
    """Jeden rozdiel: čas baru, čo sa líši, hodnota Pythonu a hodnota C#."""


def _diff(ts: int, what: str, py: Any, cs: Any, out: list[Mismatch]) -> None:
    a, b = _plain(py), _plain(cs)
    if a == b:
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(Mismatch(ts=ts, what=f"{what}: počet", python=len(a), csharp=len(b),
                                detail={"python": a, "csharp": b}))
            return
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                keys = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k)) if isinstance(x, dict) and isinstance(y, dict) else []
                out.append(Mismatch(ts=ts, what=f"{what}[{i}] {keys}", python=x, csharp=y))
        return
    out.append(Mismatch(ts=ts, what=what, python=a, csharp=b))


def _capture(runner: EngineRunner) -> list:
    """Zachytí výstup enginu na poslednom bare (runner ho inak spotrebuje sám)."""
    box: list = [None]
    original = runner.engine.on_bar

    def on_bar(bar, htf=None, ctx=None):
        box[0] = original(bar, htf, ctx)
        return box[0]

    runner.engine.on_bar = on_bar
    return box


def _market_of(exchange: str, profile: str, python_key: str) -> str | None:
    """Trh §1 parity: z kľúča burzy, pri Dukascopy CSV z inštrumentu profilu; None = trh mimo §1."""
    from .. import register as rg
    from .scan_zones import _PAIRS, is_csv_source

    from tradebot.core.types import INSTRUMENTS

    if is_csv_source(exchange):
        inst = load_profile(profile, strategy=python_key)[1]
        inst_key = next((k for k, v in INSTRUMENTS.items() if v is inst or v == inst), None)
        return rg.market_of_instrument(inst_key) if inst_key else rg.market_of(inst.symbol)
    inst_key = _PAIRS.get(str(exchange))
    return rg.market_of_instrument(inst_key) if inst_key else None


def _allowed_ms(market: str) -> tuple[int, int]:
    """Riadky, ktoré parita smie čítať, ako [od, do) v ms; trezor B, rok A ani C sa nenačítajú ani do predhistórie.

    - B za L (MNQ, MYM, BTC, 6E): všetko pred koncom L („mimo“ pred L a L).
    - B pred L (ES, MGC): len L; „mimo“ pred B by sa s L spojilo cez dieru a predhistória by bola zlá. Okno pri
      začiatku L dostane kratšiu predhistóriu, ako pri začiatku dát."""
    from datetime import datetime, timezone

    from .. import register as rg

    def ms(day: str) -> int:
        return int(datetime.strptime(day.replace("-", ""), "%Y%m%d").replace(tzinfo=timezone.utc).timestamp() * 1000)

    l0, l1 = (ms(x) for x in rg.l_timerange(market).split("-"))
    return (l0 if ms(rg.MARKETS[market].B[0]) < l0 else 0), l1


def _check_window(market: str | None, date_from: str | None, date_to: str | None) -> None:
    """Parita na trhu §1 smie len v L trhu (trezor B a rok A nečíta nikto okrem ich behu, SMERNICA V2 §1)."""
    from datetime import date, timedelta

    from .. import register as rg

    if market is None:
        return
    if not (date_from and date_to):
        raise rg.RegisterError(f"parita na {market} potrebuje --from a --to v L ({rg.l_timerange(market)})")
    end = date.fromisoformat(date_to) + timedelta(days=1)            # `date_to` je vrátane
    tr = f"{date_from.replace('-', '')}-{end.strftime('%Y%m%d')}"
    bad = [z for z in rg.zones(tr, market) if z not in ("L", "mimo")]
    if bad:
        raise rg.RegisterError(f"parita {tr} na {market} siaha mimo L ({', '.join(bad)}); "
                               f"L {market} je {rg.l_timerange(market)} (SMERNICA V2 §1)")


def compare(python_key: str, csharp_key: str, profile: str, exchange: str, chart_tf: int,
            date_from: str | None = None, date_to: str | None = None,
            overrides: dict[str, Any] | None = None, max_mismatches: int = 20, *,
            roll_adjust: str = "off") -> dict[str, Any]:
    """Prehrá oba enginy nad sviečkami zo skladu (alebo Dukascopy CSV) a vráti súhrn + prvé rozdiely.

    - Trh §1 (MNQ, ES, …): okno musí ležať v L trhu, inak `RegisterError` pred čítaním dát (SMERNICA V2)."""
    market = _market_of(exchange, profile, python_key)
    _check_window(market, date_from, date_to)
    allowed = _allowed_ms(market) if market else None

    def load(tf: str):
        df = _load(exchange, tf)
        if allowed is None:
            return df
        lo, hi = allowed              # trezor B a rok A nejdú ani do predhistórie, ani do HTF
        return df[(df["ts"] >= lo) & (df["ts"] < hi)].reset_index(drop=True)

    return compare_frames(python_key, csharp_key, profile, load(f"{chart_tf}m"), load, chart_tf, date_from, date_to,
                          overrides, max_mismatches, roll_adjust=roll_adjust)


def compare_frames(python_key: str, csharp_key: str, profile: str, chart_all, htf_loader, chart_tf: int,
                   date_from: str | None = None, date_to: str | None = None,
                   overrides: dict[str, Any] | None = None, max_mismatches: int = 20, *,
                   roll_adjust: str = "off", roll_points: list[tuple[int, float]] | None = None) -> dict[str, Any]:
    """To isté nad hotovými DataFrame (`date` UTC, OHLCV, `ts` v ms); `htf_loader(tf)` dá informatívny TF.
    `roll_points` = body rollov (`rolls.roll_points`); bez nich sa načítajú z `rolls.json` nástroja profilu."""
    import pandas as pd

    cfgs = {}
    for key in (python_key, csharp_key):
        cfg, inst = load_profile(profile, strategy=key)
        for name, value in (overrides or {}).items():
            setattr(cfg, name, value)
        cfg.validate()
        cfgs[key] = (cfg, inst)

    chart = chart_all
    if date_from:
        chart = chart[chart["date"] >= pd.Timestamp(date_from, tz="UTC")]
    if date_to:
        chart = chart[chart["date"] < pd.Timestamp(date_to, tz="UTC") + pd.Timedelta(days=1)]
    if chart.empty:
        raise SystemExit("v zadanom okne nie sú žiadne bary")

    runners: dict[str, EngineRunner] = {}
    boxes: dict[str, list] = {}
    seeded: dict[str, dict[str, int]] = {}
    jumps: dict[str, rolls.RollJumps] = {}
    first_ms = int(chart["ts"].iloc[0])
    for key, (cfg, inst) in cfgs.items():
        spec = get_spec(key)
        points: list[tuple[int, float]] = []
        if rolls.adjust_active(roll_adjust, getattr(spec, "roll_adjusted", False)):
            points = list(roll_points) if roll_points is not None else rolls.roll_points(rolls.load_rolls(inst))
        runner = EngineRunner(cfg, inst, chart_tf, spec=spec)
        if runner.htf is not None:
            htf_df = htf_loader(spec.informative_tfs(cfg)[0]).copy()
            htf_df["vol_sma"] = htf_df["volume"].rolling(cfg.volSmaLen).mean()
            runner.htf.load(
                {int(r.ts): _to_bar(r) for r in htf_df.itertuples(index=False)},
                {int(r.ts): (float(r.vol_sma) if r.vol_sma == r.vol_sma else 0.0) for r in htf_df.itertuples(index=False)},
            )
        seed = chart_all
        if points:   # predhistória v mierke kontraktu prvého baru, ako `emulator._seed_before`
            seed = rolls.scale_to(chart_all[chart_all["date"] < pd.Timestamp(first_ms, unit="ms", tz="UTC")],
                                  points, first_ms)
            jumps[key] = rolls.RollJumps(points, first_ms, chart_tf * 60_000)
        seeded[key] = seed_engine(runner.engine, seed, first_ms)
        runners[key] = runner
        boxes[key] = _capture(runner)

    mismatches: list[Mismatch] = []
    counts = {"bars": 0, "orders": 0, "entries": 0, "drawings": 0, "events": 0, "roll_bars": 0}
    py, cs = runners[python_key], runners[csharp_key]
    last: Bar | None = None
    for row in chart.itertuples(index=False):
        bar = _to_bar(row)
        last = bar
        j_py = jumps[python_key].at(bar.time) if python_key in jumps else 1.0
        j_cs = jumps[csharp_key].at(bar.time) if csharp_key in jumps else 1.0
        counts["roll_bars"] += int(j_py != 1.0)
        _diff(bar.time, "roll_jump", j_py, j_cs, mismatches)   # príznak roll_adjusted predlohy a C# portu
        row_py = py.process(bar, py.htf.window_for(bar.time) if py.htf is not None else None, roll_jump=j_py)
        row_cs = cs.process(bar, cs.htf.window_for(bar.time) if cs.htf is not None else None, roll_jump=j_cs)
        o_py, o_cs = boxes[python_key][0], boxes[csharp_key][0]
        counts["bars"] += 1
        counts["orders"] += len(o_py.orders)
        counts["entries"] += int(row_py.enter_long or row_py.enter_short)
        counts["drawings"] += len(o_py.drawings)
        counts["events"] += len(o_py.events)

        _diff(bar.time, "orders", o_py.orders, o_cs.orders, mismatches)
        _diff(bar.time, "drawings", o_py.drawings, o_cs.drawings, mismatches)
        _diff(bar.time, "events", o_py.events, o_cs.events, mismatches)
        _diff(bar.time, "close_session", o_py.close_session, o_cs.close_session, mismatches)
        _diff(bar.time, "clock", getattr(o_py, "clock", None), getattr(o_cs, "clock", None), mismatches)
        _diff(bar.time, "signal_row", row_py, row_cs, mismatches)
        if len(mismatches) >= max_mismatches:
            break

    if last is not None and len(mismatches) < max_mismatches:
        _diff(last.time, "final_drawings", py.engine.final_drawings(last), cs.engine.final_drawings(last), mismatches)

    return {"counts": counts, "seeded": seeded, "mismatches": mismatches[:max_mismatches],
            "required_history": {k: r.engine.required_history for k, r in runners.items()}}


def compare_runs(run_a: str, run_b: str) -> list[str]:
    """Dva behy z histórie (`tester/runs/<id>`) obchod po obchode; vráti zoznam rozdielov.

    `enter_tag` nesie prefix stratégie (`ibs:` / `ibsnet:`), preto sa porovnáva len čas
    baru signálu za dvojbodkou; všetko ostatné (časy, ceny, veľkosť, zisk, dôvod výstupu,
    stop, extrémy) musí sedieť presne.
    """
    import json

    from tradebot.core.paths import RUNS_DIR

    def load(run_id: str) -> list[dict]:
        trades = json.loads((RUNS_DIR / run_id / "trades.json").read_text(encoding="utf-8"))
        for t in trades:
            t["enter_tag"] = str(t.get("enter_tag", "")).split(":", 1)[-1]
        return trades

    a, b = load(run_a), load(run_b)
    diffs: list[str] = []
    if len(a) != len(b):
        diffs.append(f"počet obchodov: {len(a)} vs {len(b)}")
    for i, (x, y) in enumerate(zip(a, b), start=1):
        keys = sorted(k for k in set(x) | set(y) if x.get(k) != y.get(k))
        if keys:
            diffs.append(f"obchod {i} ({x.get('open_date')}): " + ", ".join(f"{k} {x.get(k)!r} vs {y.get(k)!r}" for k in keys))
    return diffs


def _value(text: str) -> Any:
    low = text.lower()
    if low in ("true", "false"):
        return low == "true"
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--python", default="ibs", help="kľúč Python stratégie (predloha)")
    ap.add_argument("--csharp", default="ibsnet", help="kľúč stratégie s C# jadrom")
    ap.add_argument("--profile", default="golden_binance_btcusdt_3m")
    ap.add_argument("--exchange", default="binance", help="kľúč burzy alebo cesta k Dukascopy CSV")
    ap.add_argument("--timeframe", default="3m")
    ap.add_argument("--from", dest="date_from")
    ap.add_argument("--to", dest="date_to")
    ap.add_argument("--set", action="append", default=[], metavar="POLE=HODNOTA")
    ap.add_argument("--max", type=int, default=20, help="po koľkých rozdieloch skončiť")
    ap.add_argument("--runs", nargs=2, metavar=("ID_PYTHON", "ID_CSHARP"),
                    help="namiesto prehratia enginov porovnaj dva hotové behy z histórie obchod po obchode")
    ap.add_argument("--roll-adjust", choices=rolls.ADJUST_MODES, default=rolls.DEFAULT_ADJUST,
                    help="back-adjust futures ako emulátor (SMERNICA V2 U5.2); stratégia bez príznaku ide vždy off")
    args = ap.parse_args(argv)

    if args.runs:
        diffs = compare_runs(*args.runs)
        print(f"{args.runs[0]} vs {args.runs[1]}: " + ("ZHODA obchod po obchode" if not diffs else f"{len(diffs)} rozdielov"))
        for d in diffs[: args.max]:
            print("  " + d)
        return 1 if diffs else 0

    overrides = {k: _value(v) for k, v in (item.split("=", 1) for item in args.set)}
    from .. import register as rg

    try:
        res = compare(args.python, args.csharp, args.profile, args.exchange, timeframe_minutes(args.timeframe),
                      args.date_from, args.date_to, overrides, args.max, roll_adjust=args.roll_adjust)
    except rg.RegisterError as e:
        print(f"chyba: {e}", file=sys.stderr)
        return 2
    c = res["counts"]
    print(f"{c['bars']} barov, {c['entries']} vstupov, {c['orders']} orderov, {c['events']} udalostí, "
          f"{c['drawings']} kresieb, {c['roll_bars']} barov rollu; seeding {res['seeded']}; predhistória {res['required_history']}")
    if not res["mismatches"]:
        print("ZHODA: C# jadro dáva na každom bare presne to isté ako Python engine")
        return 0
    print(f"ROZDIELY ({len(res['mismatches'])}):")
    for m in res["mismatches"]:
        print(f"  bar {m['ts']}  {m['what']}\n    python: {m['python']}\n    csharp: {m['csharp']}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
