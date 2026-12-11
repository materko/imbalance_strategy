"""Import Databento tickových obchodov (schéma `trades`) do mesačných featherov v archíve.

    python -m tester.bento_trades_import C:/Users/me/Downloads/NQ_L1 --symbol NQ
    python -m tester.bento_trades_import NQ_2026-09_trades.csv.zst --symbol NQ

### Čo prichádza
Databento, dataset `GLBX.MDP3` (CME Globex), schéma `trades`, kontinuálny symbol (front-month už
vybraný Databento — v súbore je naraz len jeden kontrakt, pri rolle sa `instrument_id` raz prepne).
CSV, často komprimované zstd (`*.csv.zst`), jeden súbor na mesiac:

```
ts_recv,ts_event,rtype,publisher_id,instrument_id,action,side,depth,price,size,flags,ts_in_delta,sequence
1762124400070905717,1762124400010043131,0,1,158704,T,A,0,26028250000000,1,0,10015,14948
```

Čas v nanosekundách UTC, cena v pevnej čiarke ×1e-9, `side` je agresor (`B` kúpil, `A` predal,
`N` neznámy). Symbol v súbore nie je, len `instrument_id`.

### Čo import robí
1. Nechá len `action == T` (obchody) a stĺpce modelu `tradebot.core.ticks`: `date` = `ts_event`,
   cena v bodoch, `size`, `side` (+1 / −1 / 0), `contract`.
2. **Kontrakt** odvodí z `instrument_id`: posledný deň obchodov s ID → najbližšia expirácia
   cyklu (`--cycle`, pre akciové indexy HMUZ, tretí piatok) — front-month sa neobchoduje po
   expirácii. Kontrakty po sebe musia rásť; inak pomôže `--contract ID=SYMBOL`. Mapa ID → kontrakt
   ostáva v `<stem>-trades.contracts.json` a ďalší import ju zdedí.
3. Rozdelí po mesiacoch UTC. Ak mesiac v archíve už je, **nahradí len časový úsek, ktorý nový
   súbor pokrýva** — doplnenie konca mesiaca nezmaže začiatok. Mesiac s rovnakým obsahom neprepíše.
4. Z celého archívu prepočíta `contracts.json`: rozsah a objem kontraktov a dni rolovaní.

Surové `*.csv.zst` do repozitára nejdú (2,3 GB za 10 mesiacov; feather ~400 MB). `zstandard`
musí byť v `.venv` (pandas ním číta `.zst`).
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from typing import TextIO

import pandas as pd

from tradebot.core import ticks
from tradebot.core.atomic import read_json, write_json_atomic
from tradebot.core.paths import TESTER_ARCHIVE

__all__ = ["load_trades_csv", "contract_for", "assign_contracts", "import_files", "main"]

SOURCE = "databento"
MONTH_CODES = "FGHJKMNQUVXZ"
_SIDE = {"B": ticks.SIDE_BUY, "A": ticks.SIDE_SELL, "N": ticks.SIDE_NONE}
_USECOLS = ["ts_event", "action", "instrument_id", "side", "price", "size"]


def load_trades_csv(path: Path) -> pd.DataFrame:
    """Databento `trades` CSV (aj `.zst`) → `date, price, size, side, instrument_id` (bez `contract`)."""
    raw = pd.read_csv(path, usecols=_USECOLS, compression="infer",
                      dtype={"ts_event": "int64", "action": "category", "instrument_id": "uint32",
                             "side": "category", "price": "int64", "size": "uint32"})
    raw = raw[raw["action"] == "T"]
    side = raw["side"].astype(str).map(_SIDE)
    if side.isna().any():
        raise ValueError(f"{path.name}: neznáme side {sorted(set(raw['side'][side.isna()].astype(str)))}")
    return pd.DataFrame({
        "date": pd.to_datetime(raw["ts_event"].to_numpy(), utc=True),
        "price": raw["price"].to_numpy() / 1e9,
        "size": raw["size"].to_numpy(),
        "side": side.to_numpy().astype("int8"),
        "instrument_id": raw["instrument_id"].to_numpy(),
    })


def _third_friday(year: int, month: int) -> dt.date:
    d15 = dt.date(year, month, 15)
    return d15 + dt.timedelta(days=(4 - d15.weekday()) % 7)


def _code(root: str, year: int, month: int) -> str:
    return f"{root}{MONTH_CODES[month - 1]}{year % 10}"


def contract_for(root: str, last_day: dt.date, cycle: str = "HMUZ") -> tuple[str, tuple[int, int]]:
    """Kontrakt, ktorý expiruje ako prvý v deň `last_day` alebo po ňom: (`NQZ5`, (2025, 12))."""
    months = sorted(MONTH_CODES.index(c) + 1 for c in cycle)
    year = last_day.year
    while True:
        for m in months:
            if _third_friday(year, m) >= last_day:
                return _code(root, year, m), (year, m)
        year += 1


def _order(code: str, root: str, ref_year: int) -> tuple[int, int] | None:
    """`NQH6` obchodovaný v roku `ref_year` → (2026, 3); jednociferný rok = najbližší ≥ `ref_year`."""
    rest = code[len(root):] if code.startswith(root) else ""
    if len(rest) < 2 or rest[0] not in MONTH_CODES or not rest[1:].isdigit():
        return None
    digits = rest[1:]
    year = 2000 + int(digits) if len(digits) == 2 else ref_year + (int(digits) - ref_year) % 10
    return year, MONTH_CODES.index(rest[0]) + 1


def _next_in_cycle(order: tuple[int, int], cycle: str) -> tuple[int, int]:
    months = sorted(MONTH_CODES.index(c) + 1 for c in cycle)
    y, m = order
    later = [x for x in months if x > m]
    return (y, later[0]) if later else (y + 1, months[0])


def assign_contracts(spans: dict[int, tuple[pd.Timestamp, pd.Timestamp]], root: str, *,
                     known: dict[int, str] | None = None, overrides: dict[int, str] | None = None,
                     cycle: str = "HMUZ") -> dict[int, str]:
    """`instrument_id → kontrakt`. `spans` = (prvý, posledný obchod) ID. Známe a ručné mapovanie má prednosť;
    nové ID v poradí prvého obchodu dostanú kontrakt podľa expirácie, vždy neskorší ako predchádzajúci."""
    out = dict(known or {})
    out.update(overrides or {})
    prev: tuple[int, int] | None = None
    for iid, (first, last) in sorted(spans.items(), key=lambda kv: kv[1][0]):
        if iid in out:
            prev = _order(out[iid], root, first.year) or prev
            continue
        name, order = contract_for(root, last.date(), cycle)
        while prev is not None and order <= prev:
            order = _next_in_cycle(order, cycle)
            name = _code(root, *order)
        out[iid] = name
        prev = order
    return out


def _replace_span(old: pd.DataFrame | None, new: pd.DataFrame) -> pd.DataFrame:
    """Do mesiaca vloží nové obchody namiesto tých starých, ktoré ležia v ich časovom rozsahu."""
    if old is None or old.empty:
        return new
    lo, hi = new["date"].iloc[0], new["date"].iloc[-1]
    keep = old[(old["date"] < lo) | (old["date"] > hi)]
    both = pd.concat([keep.astype({"contract": str}), new.astype({"contract": str})], ignore_index=True)
    return both.sort_values("date", kind="stable").reset_index(drop=True)


def _rebuild_contracts_json(stem: str, archive: Path, ids: dict[int, str]) -> dict:
    rows = []
    for month in ticks.months_in_archive(SOURCE, stem, archive):
        df = ticks.read_month(ticks.month_file(SOURCE, stem, month, archive), ["date", "size", "contract"])
        g = df.groupby("contract", observed=True).agg(first=("date", "min"), last=("date", "max"),
                                                       trades=("size", "size"), volume=("size", "sum"))
        rows.append(g.reset_index())
    contracts: list[dict] = []
    if rows:
        allg = pd.concat(rows).groupby("contract").agg(first=("first", "min"), last=("last", "max"),
                                                       trades=("trades", "sum"), volume=("volume", "sum"))
        for name, r in allg.sort_values("first").iterrows():
            contracts.append({"contract": name, "first": r["first"].isoformat(), "last": r["last"].isoformat(),
                              "trades": int(r["trades"]), "volume": int(r["volume"])})
    rolls = [{"date": b["first"][:10], "contract": b["contract"], "from": a["contract"]}
             for a, b in zip(contracts, contracts[1:])]
    data = {"source": "Databento GLBX.MDP3, schéma trades, kontinuálny front-month",
            "ids": {str(k): v for k, v in sorted(ids.items())}, "contracts": contracts, "rolls": rolls}
    write_json_atomic(ticks.contracts_file(SOURCE, stem, archive), data)
    return data


def _sources(paths: list[Path]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        if p.is_dir():
            out += sorted([*p.glob("*.csv.zst"), *p.glob("*.csv")])
        else:
            out.append(p)
    return out


def import_files(paths: list[Path], *, root: str, stem: str | None = None, archive: Path = TESTER_ARCHIVE,
                 overrides: dict[int, str] | None = None, cycle: str = "HMUZ",
                 log: TextIO = sys.stdout) -> dict:
    stem = stem or f"{root}_USD"
    files = _sources(paths)
    if not files:
        raise FileNotFoundError("žiadne *.csv / *.csv.zst na import")
    cfile = ticks.contracts_file(SOURCE, stem, archive)
    ids = {int(k): v for k, v in (read_json(cfile, {}) or {}).get("ids", {}).items()}
    written, same = [], []
    # Súbor po súbore (mesiac NQ je ~8 mil. riadkov); mapa ID → kontrakt sa nesie ďalej.
    for f in files:
        df = load_trades_csv(f)
        print(f"  {f.name}: {len(df):,} obchodov, {df['date'].min()} -> {df['date'].max()}", file=log)
        if df.empty:
            continue
        g = df.groupby("instrument_id")["date"]
        spans = {int(i): (a, b) for i, a, b in zip(g.min().index, g.min(), g.max())}
        ids = assign_contracts(spans, root, known=ids, overrides=overrides, cycle=cycle)
        df = df.assign(contract=df.pop("instrument_id").astype("int64").map(ids))
        for month, part in df.groupby(df["date"].dt.strftime("%Y-%m"), sort=True):
            path = ticks.month_file(SOURCE, stem, month, archive)
            old = ticks.read_month(path) if path.exists() else None
            (written if ticks.write_month(_replace_span(old, part.reset_index(drop=True)), path) else same).append(month)
    data = _rebuild_contracts_json(stem, archive, ids)
    for c in data["contracts"]:
        print(f"  {c['contract']}: {c['first'][:10]} -> {c['last'][:10]}, {c['trades']:,} obchodov,"
              f" {c['volume']:,} kontraktov", file=log)
    print(f"zapísané mesiace: {', '.join(written) or '-'}; bez zmeny: {', '.join(same) or '-'}", file=log)
    return {"written": written, "unchanged": same, **data}


def _parse_overrides(items: list[str]) -> dict[int, str]:
    out = {}
    for it in items:
        k, _, v = it.partition("=")
        if not v:
            raise SystemExit(f"--contract čaká ID=SYMBOL, nie {it!r}")
        out[int(k)] = v.strip()
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tester.bento_trades_import", description=__doc__.split("\n")[0])
    ap.add_argument("src", nargs="+", type=Path, help="súbory *.csv(.zst) alebo adresár s nimi")
    ap.add_argument("--symbol", required=True, help="koreň kontraktu (NQ, ES, …)")
    ap.add_argument("--stem", help="meno v archíve (predvolene <SYMBOL>_USD)")
    ap.add_argument("--archive", type=Path, default=TESTER_ARCHIVE, help="koreň archívu (testy)")
    ap.add_argument("--cycle", default="HMUZ", help="mesiace expirácií (predvolene HMUZ)")
    ap.add_argument("--contract", action="append", default=[], metavar="ID=SYMBOL",
                    help="ručné mapovanie instrument_id → kontrakt (napr. 158704=NQZ5)")
    a = ap.parse_args(argv)
    import_files(a.src, root=a.symbol.upper(), stem=a.stem, archive=a.archive,
                 overrides=_parse_overrides(a.contract), cycle=a.cycle.upper())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
