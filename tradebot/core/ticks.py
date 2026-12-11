"""Tickové obchody (time & sales) v archíve: jeden feather na mesiac, jeden riadok = jeden obchod.

    data/archive/tester/<zdroj>/ticks/<stem>-trades.<YYYY-MM>.feather
    data/archive/tester/<zdroj>/ticks/<stem>-trades.contracts.json

### Stĺpce
| stĺpec     | typ                    | význam                                                          |
|------------|------------------------|-----------------------------------------------------------------|
| `date`     | timestamp[ns, UTC]     | čas obchodu na burze (Databento `ts_event`), nanosekundy        |
| `price`    | float64                | cena v bodoch (ako sviečky)                                     |
| `size`     | uint32                 | počet kontraktov                                                |
| `side`     | int8                   | agresor: `+1` kupujúci (zobral ask), `-1` predávajúci, `0` neznámy |
| `contract` | category (string)      | kontrakt, z ktorého obchod je (`NQZ5`) — rada je front-month bez back-adjustmentu |

Riadky sú v poradí burzy (stabilne podľa `date`); rovnaké riadky v tej istej nanosekunde sú
skutočné (jeden agresívny príkaz zobral viac protistrán) a nesmú sa zlučovať.

### Prečo po mesiacoch, nie po rokoch ako sviečky
Mesiac NQ je ~8 mil. obchodov a ~40 MB (zstd); rok by bol ~480 MB a GitHub berie súbor najviac
100 MB. Uzavretý mesiac sa už nezmení, takže jeho blob je v histórii raz — ten istý dôvod ako
ročné sviečky ([docs/DATA.md](../../docs/DATA.md), „Prečo archív po rokoch").

Mesačná prípona nie je ročná, takže `tester.data_archive merge` tieto súbory do `data/tester/`
nekopíruje — čítajú sa priamo z archívu cez `read_ticks`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from .atomic import atomic_path
from .paths import ticks_dir

__all__ = ["TICK_COLUMNS", "SIDE_BUY", "SIDE_SELL", "SIDE_NONE", "month_file", "contracts_file",
           "months_in_archive", "normalize", "read_month", "write_month", "read_ticks"]

TICK_COLUMNS = ("date", "price", "size", "side", "contract")
SIDE_BUY, SIDE_SELL, SIDE_NONE = 1, -1, 0
#: zstd: polovica veľkosti oproti predvolenému lz4 pri rovnakej rýchlosti čítania (~0,1 s na mesiac).
COMPRESSION = "zstd"
_MONTH_RE = re.compile(r"\.(\d{4}-\d{2})\.feather$")


def month_file(source: str, stem: str, month: str, archive: Path | None = None) -> Path:
    """`<stem>-trades.<YYYY-MM>.feather` zdroja v archíve."""
    return ticks_dir(source, archive) / f"{stem}-trades.{month}.feather"


def contracts_file(source: str, stem: str, archive: Path | None = None) -> Path:
    """Mapa `instrument_id → kontrakt`, rozsah kontraktov a rolovania (píše importér)."""
    return ticks_dir(source, archive) / f"{stem}-trades.contracts.json"


def months_in_archive(source: str, stem: str, archive: Path | None = None) -> list[str]:
    """Mesiace `YYYY-MM`, ktoré archív má, vzostupne."""
    folder = ticks_dir(source, archive)
    out = []
    for p in folder.glob(f"{stem}-trades.*.feather"):
        m = _MONTH_RE.search(p.name)
        if m and p.name == f"{stem}-trades.{m.group(1)}.feather":
            out.append(m.group(1))
    return sorted(out)


def normalize(df: pd.DataFrame) -> pd.DataFrame:
    """Vynúti stĺpce, typy a poradie modelu; nič iné nemení."""
    missing = [c for c in TICK_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"tickom chýbajú stĺpce {missing}")
    out = pd.DataFrame({
        "date": pd.to_datetime(df["date"], utc=True).astype("datetime64[ns, UTC]"),
        "price": df["price"].astype("float64"),
        "size": df["size"].astype("uint32"),
        "side": df["side"].astype("int8"),
        "contract": df["contract"].astype(str).astype("category"),
    })
    bad = set(out["side"].unique()) - {SIDE_BUY, SIDE_SELL, SIDE_NONE}
    if bad:
        raise ValueError(f"neznáme hodnoty side: {sorted(bad)}")
    return out.sort_values("date", kind="stable").reset_index(drop=True)


def read_month(path: Path, columns: list[str] | None = None) -> pd.DataFrame:
    return pd.read_feather(path, columns=columns)


def write_month(df: pd.DataFrame, path: Path) -> bool:
    """Zapíše mesiac; ak súbor už má ten istý obsah, nechá ho (git nedostane nový blob). Vráti, či písal."""
    df = normalize(df)
    if path.exists():
        old = read_month(path)
        if len(old) == len(df) and old.astype({"contract": str}).equals(df.astype({"contract": str})):
            return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with atomic_path(path) as tmp:
        df.to_feather(tmp, compression=COMPRESSION)
    return True


def _utc(x) -> pd.Timestamp | None:
    if x is None:
        return None
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def read_ticks(source: str, stem: str, start=None, end=None, *, columns: list[str] | None = None,
               archive: Path | None = None) -> pd.DataFrame:
    """Obchody v `[start, end)` (UTC; `None` = bez hranice) zložené z mesačných súborov.

    `columns` obmedzí čítanie (napr. `["date", "price", "size", "side"]` pre delta); `date` sa
    pridá vždy, lebo podľa neho sa reže.
    """
    lo, hi = _utc(start), _utc(end)
    cols = None if columns is None else ["date", *[c for c in columns if c != "date"]]
    parts = []
    for month in months_in_archive(source, stem, archive):
        m0 = pd.Timestamp(f"{month}-01", tz="UTC")
        m1 = m0 + pd.offsets.MonthBegin(1)
        if (hi is not None and m0 >= hi) or (lo is not None and m1 <= lo):
            continue
        df = read_month(month_file(source, stem, month, archive), cols)
        if lo is not None:
            df = df[df["date"] >= lo]
        if hi is not None:
            df = df[df["date"] < hi]
        parts.append(df)
    if not parts:
        return pd.DataFrame({c: pd.Series(dtype=t) for c, t in
                             (("date", "datetime64[ns, UTC]"), ("price", "float64"), ("size", "uint32"),
                              ("side", "int8"), ("contract", "category")) if cols is None or c in cols})
    out = pd.concat(parts, ignore_index=True)
    if "contract" in out.columns:
        out["contract"] = out["contract"].astype(str).astype("category")
    return out
