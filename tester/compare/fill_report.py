"""Report fill v1 proti fill v2 (zadanie U4, akceptácia): PF, obchody, zisk a TP, ktoré v1 vyplní a v2 nie, na L trhu.

Rozpad (33_A A7): **v1** bez nákladu → **v1 + náklad** (obchody v1, náklad z tabuľky v2: futures `cost_ticks` na
stranu, CFD spread hlavnej seansy za obchod + provízia) → **v2** (plnenie aj náklad v2). Rozdiel v1 + náklad → v2 je
čisto plnenie (prechod o tick / spread, sklz, okná CFD).

TP „nevyplnené v2“ = výstup v1 na TP, pri ktorom v minúte výstupu cena neprešla TP o `pass` (futures tick, CFD
`pass_sell` pri predaji a spread pri nákupe) — v1 ho plní, v2 nie. Nie presná rovnosť s high/low: Dukascopy má 3
desatinné miesta a TP je z float aritmetiky, presná rovnosť vychádzala 0 (artefakt). Odmietnuté = unikátne ordery
(vstup v okne rolovania), „limit → market“ = CFD limitky za trhom pri prvom odoslaní vyplnené ako market.
CFD trh nemá v §1 vlastné rozdelenie; berie sa L príbuzného futures trhu (US100 → MNQ, US500 → ES, XAUUSD → MGC)
v rozsahu dát Dukascopy.

    PY -m tester.compare.fill_report                 # predvolená sada zadania U4
    PY -m tester.compare.fill_report --write         # aj docs/merania/<dnes>-fill-v2.md
"""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime, timezone
from typing import Any

#: (stratégia, nástroj, profil) — sada zadania U4
CASES = [
    ("ibsentrynet", "mnq_databento", "ZAKLAD_MNQ"),
    ("ibsentrynet", "nas100_dukascopy", "ZAKLAD_MNQ"),
    ("vwaporbnet", "mnq_databento", "ZAKLAD_MNQ"),
    ("noanet", "mnq_databento", "ZAKLAD_MNQ"),
    ("nyvaesnet", "us500_dukascopy", "ZAKLAD_ES"),
    ("spravynet", "xau_dukascopy", "ZAKLAD_MGC"),
]
#: CFD -> futures trh, ktorého L sa použije
CFD_MARKET = {"nas100_dukascopy": "MNQ", "us500_dukascopy": "ES", "xau_dukascopy": "MGC", "dj30_dukascopy": "MYM"}


def _l_range(inst_key: str) -> tuple[int, int, str]:
    from tester.register import MARKETS, market_of_instrument

    market = market_of_instrument(inst_key) or CFD_MARKET.get(inst_key)
    if market is None:
        raise ValueError(f"{inst_key}: trh bez L")
    m = MARKETS[market]
    a = int(datetime.fromisoformat(m.L[0]).replace(tzinfo=timezone.utc).timestamp() * 1000)
    b = int(datetime.fromisoformat(m.L[1]).replace(tzinfo=timezone.utc).timestamp() * 1000) + 86_400_000
    return a, b, market


def _touch_share(trades: list[dict[str, Any]], m1, fill) -> tuple[int, int]:
    """(TP výstupov v1, z toho takých, ktoré v2 nevyplní) — v minúte výstupu cena neprešla TP o `pass` v2."""
    idx = {int(t): i for i, t in enumerate(m1["ms"])}
    tp = miss = 0
    for t in trades:
        if t["reason"] != "take_profit":
            continue
        tp += 1
        i = idx.get(int(t["close_ms"]))
        if i is None:
            continue
        hi, lo = float(m1["high"].iat[i]), float(m1["low"].iat[i])
        if fill.cfd:
            s, _x = fill.window(int(t["close_ms"]))
            ok = hi >= t["take_profit"] + fill.pass_sell if t["dir"] == 1 else lo <= t["take_profit"] - s
        else:
            p = fill.pass_ticks * fill.tick
            ok = hi >= t["take_profit"] + p if t["dir"] == 1 else lo <= t["take_profit"] - p
        miss += int(not ok)
    return tp, miss


def _cost_rows(trades, inst, fill) -> list[dict[str, Any]]:
    """Obchody v1 s nákladom v2 (bez zmeny plnenia): futures náklad strany; CFD spread **okna v čase nákupnej strany**
    (long vstup / short výstup: seansa, mimo seansy, otvorenie NY, správy — `FillModel.window`) + provízia. Sklz
    (SL, market, sklz navyše v otvorení a pri správach) ostáva v kroku „plnenie“ (40_C2 C2-3)."""
    from dataclasses import replace

    from tester.native import rows_from_trades

    out = []
    for t in trades:
        if fill.cfd:
            buy_ms = t.open_ms if t.is_long else int(t.close_ms or t.open_ms)
            s_buy, _extra = fill.window(buy_ms)
            out.append(replace(t, fee_open=fill.side_fee(t.entry, maker=False), fee_close=fill.side_fee(t.exit or 0.0, maker=False),
                               extra_cost=s_buy * t.qty * inst.point_value))
        else:
            out.append(replace(t, fee_open=fill.side_fee(t.entry, maker=not t.market),
                               fee_close=fill.side_fee(t.exit or 0.0, maker=t.reason == "take_profit")))
    return rows_from_trades(out, inst, 0.0)


def _stats(rows) -> dict[str, Any]:
    gp = sum(r["profit_abs"] for r in rows if r["profit_abs"] > 0)
    gl = -sum(r["profit_abs"] for r in rows if r["profit_abs"] < 0)
    return {"trades": len(rows), "pf": gp / gl if gl > 0 else None, "pnl": round(gp - gl, 2)}


def run_case(strategy: str, inst_key: str, profile: str) -> dict[str, Any]:
    import pandas as pd

    from tradebot.core.candles import timeframe_minutes
    from tradebot.core.fill import model_for
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import get_spec
    from tester import engines
    from tester.compare.csharp_backtest import run_csharp
    from tester.native import _trades, rows_from_trades

    inst = INSTRUMENTS[inst_key]
    a, b, market = _l_range(inst_key)
    m1 = pd.read_feather(engines.one_minute_file(inst))
    d = pd.to_datetime(m1["date"], utc=True)
    a = max(a, int(d.iloc[0].timestamp() * 1000))
    b = min(b, int(d.iloc[-1].timestamp() * 1000))
    # čas v ms nezávisle od jednotky datetime64 (feather môže mať ms aj ns - `astype(int64)` by dal iné číslo)
    m1 = m1.assign(ms=((d - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)).astype("int64"))
    m1 = m1[(m1["ms"] >= a) & (m1["ms"] < b)].reset_index(drop=True)   # len L: riadky trezoru a roku A von
    tf = timeframe_minutes(get_spec(strategy).default_timeframe)

    out: dict[str, Any] = {"strategy": strategy, "instrument": inst_key, "profile": profile, "market_L": market,
                           "from": datetime.fromtimestamp(a / 1000, timezone.utc).date().isoformat(),
                           "to": datetime.fromtimestamp(b / 1000, timezone.utc).date().isoformat()}
    v2fill = model_for(inst_key, "v2")
    for mode in ("v1", "v2"):
        fill = model_for(inst_key, mode)
        fee = 0.0   # v1 bez poplatku (čistý rozdiel plnenia), v2 s nákladom z tabuľky
        res = run_csharp(strategy, profile, inst, tf, a, b, fee, {}, fill=fill)
        if "error" in res:
            out[mode] = {"error": res["error"]}
            continue
        rows = rows_from_trades(_trades(res), inst, fee)
        tp, miss = _touch_share(res["trades"], m1, v2fill)
        out[mode] = {**_stats(rows), "tp": tp, "tp_miss_v2": miss, "miss_share": miss / tp if tp else None,
                     "rejected": int(res.get("rejected") or 0), "rejected_windows": int(res.get("rejected_windows") or 0),
                     "limit_as_market": int(res.get("limit_as_market") or 0)}
        if mode == "v2" and fill is not None and fill.cfd:
            from tradebot.core.fill import coverage_warning

            out["news_note"] = coverage_warning(fill, a, b)
        if mode == "v1":
            out["v1_cost"] = _stats(_cost_rows(_trades(res), inst, v2fill))
    return out


def markdown(rows: list[dict[str, Any]]) -> str:
    def f(v: Any, d: int = 2) -> str:
        return "—" if v is None else (f"{v:.{d}f}" if isinstance(v, float) else str(v))

    lines = [f"# Fill v1 proti fill v2 ({date.today().isoformat()})", "",
             "*Zadanie U4, akceptácia. Natívny emulátor MultiCharts (C#), profily ZAKLAD_<trh>, obdobie L trhu (§1); "
             "CFD na L príbuzného futures trhu v rozsahu dát Dukascopy; skip-roll auto. Rozpad: v1 bez nákladu → "
             "v1 + náklad z tabuľky `tradebot/core/fill_v2.json` (obchody v1; futures `cost_ticks` na stranu, CFD spread "
             "okna v čase nákupnej strany — seansa, mimo seansy, otvorenie NY, správy — a provízia) → v2 (plnenie aj "
             "náklad: prechod o tick / spread, sklz SL a marketu, sklz navyše v otvorení a pri správach). TP nevyplnené "
             "v2 = výstup v1 na TP, pri ktorom cena v minúte neprešla TP o tick (CFD o pass_sell / spread). "
             "Odmietnuté = vstupy zamietnuté v okne rolovania: unikátne ordery / okná rolovania (stratégia, ktorá posiela "
             "nové `order_id` každý bar, má na jeden signál stovky orderov — signály približuje počet okien). "
             "Limit → market = limitky za trhom pri prvom odoslaní (CFD ako živý EA, futures marketable limit ako NT8). "
             "Kalendár správ `tester/calendar_us.json` siaha od 2010: CFD obdobie pred ním je bez okna správ.*", "",
             "```", "python -m tester.compare.fill_report --write", "```", "",
             "| stratégia | nástroj | obdobie | obchody v1 / v2 | PF v1 / v1+náklad / v2 | zisk v1 / v1+náklad / v2 "
             "| TP v1 nevyplnené v2 | odmietnuté v2 (ordery / okná) | limit → market v2 |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        a, c, b = r.get("v1") or {}, r.get("v1_cost") or {}, r.get("v2") or {}
        podiel = f"{f((a.get('miss_share') or 0) * 100, 0)} % ({a.get('tp_miss_v2', 0)}/{a.get('tp', 0)})" if a.get("tp") else "—"
        lines.append(f"| {r['strategy']} | {r['instrument']} | {r['from']} – {r['to']} | {f(a.get('trades'))} / {f(b.get('trades'))} "
                     f"| {f(a.get('pf'))} / {f(c.get('pf'))} / {f(b.get('pf'))} "
                     f"| {f(a.get('pnl'), 0)} / {f(c.get('pnl'), 0)} / {f(b.get('pnl'), 0)} "
                     f"| {podiel} | {b.get('rejected', '—')} / {b.get('rejected_windows', '—')} | {b.get('limit_as_market', '—')} |")
    poznamky = [f"- {r['strategy']} {r['instrument']}: {r['news_note']}" for r in rows if r.get("news_note")]
    if poznamky:
        lines += ["", "**Okno správ:**", ""] + poznamky
    lines += ["", "## Záver", "", "_(dopíše človek: či je v2 pripravený byť predvolený — SMERNICA V2 U4)_", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    from tradebot.core.paths import MERANIA_DIR

    ap = argparse.ArgumentParser(prog="python -m tester.compare.fill_report", description=__doc__.split("\n\n")[0])
    ap.add_argument("--write", action="store_true", help="zapísať docs/merania/<dnes>-fill-v2.md")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    rows = []
    for s, i, p in CASES:
        try:
            r = run_case(s, i, p)
        except Exception as exc:  # noqa: BLE001 - jeden prípad nesmie zhodiť report
            r = {"strategy": s, "instrument": i, "profile": p, "from": "—", "to": "—", "v1": {"error": str(exc)},
                 "v2": {"error": str(exc)}}
        rows.append(r)
        v1, v2 = r.get("v1") or {}, r.get("v2") or {}
        print(f"{s:<13} {i:<17} v1 {v1.get('trades')} obch PF {v1.get('pf')} | v2 {v2.get('trades')} obch PF {v2.get('pf')}"
              + (f" | chyba {v1.get('error')}" if v1.get("error") else ""))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=1)
    if a.write:
        out = MERANIA_DIR / f"{date.today().isoformat()}-fill-v2.md"
        out.write_text(markdown(rows), encoding="utf-8")
        print(f"zapísané: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
