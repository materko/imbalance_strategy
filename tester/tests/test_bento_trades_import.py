"""Tickové obchody Databento (schéma trades) → mesačné feathery `tradebot.core.ticks`: stĺpce a typy,
agresor, kontrakt z instrument_id, delenie po mesiacoch, doplnenie bez zmazania a bez zbytočného zápisu."""

from __future__ import annotations

import datetime as dt
import io
import json
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")
pytest.importorskip("pyarrow")

from tradebot.core import ticks
from tester.bento_trades_import import assign_contracts, contract_for, import_files, main

HEADER = "ts_recv,ts_event,rtype,publisher_id,instrument_id,action,side,depth,price,size,flags,ts_in_delta,sequence\n"


def ns(ts: str) -> int:
    return pd.Timestamp(ts, tz="UTC").value


def row(ts: str, iid: int, price: float, size: int = 1, side: str = "B", action: str = "T") -> str:
    t = ns(ts)
    return f"{t + 5},{t},0,1,{iid},{action},{side},0,{round(price * 1e9)},{size},0,100,1"


def csv(tmp_path: Path, name: str, *rows: str) -> Path:
    p = tmp_path / name
    p.write_text(HEADER + "".join(r + "\n" for r in rows), encoding="utf-8")
    return p


def run(tmp_path: Path, *srcs: Path, **kw) -> dict:
    return import_files(list(srcs), root="NQ", archive=tmp_path / "arch", log=io.StringIO(), **kw)


def test_kontrakt_je_najblizsia_expiracia_po_poslednom_dni():
    assert contract_for("NQ", dt.date(2025, 12, 16)) == ("NQZ5", (2025, 12))
    assert contract_for("NQ", dt.date(2025, 12, 20)) == ("NQH6", (2026, 3))   # tretí piatok 19. 12.
    assert contract_for("NQ", dt.date(2026, 8, 28)) == ("NQU6", (2026, 9))


def test_novy_kontrakt_je_vzdy_neskorsi_nez_predosly():
    t = pd.Timestamp
    # nový kontrakt má v súbore len deň pred expiráciou starého -> podľa dátumu by vyšiel ten istý
    spans = {1: (t("2026-03-01", tz="UTC"), t("2026-03-16", tz="UTC")),
             2: (t("2026-03-17", tz="UTC"), t("2026-03-18", tz="UTC"))}
    assert assign_contracts(spans, "NQ") == {1: "NQH6", 2: "NQM6"}
    assert assign_contracts(spans, "NQ", overrides={2: "NQU6"})[2] == "NQU6"


def test_import_model_mesiace_a_kontrakty(tmp_path):
    src = csv(tmp_path, "NQ_2025-12_trades.csv",
              row("2025-11-30 23:59:59.5", 158704, 26000.25, 3, "A"),
              row("2025-12-01 00:00:00.1", 158704, 26000.50, 1, "B"),
              row("2025-12-01 00:00:00.1", 158704, 26000.50, 1, "B"),   # rovnaký riadok je skutočný obchod
              row("2025-12-01 00:00:00.2", 158704, 26000.50, 7, "N", action="X"),   # nie obchod
              row("2025-12-17 00:00:00", 42002475, 26300.00, 2, "N"),
              row("2025-12-31 21:59:59", 42002475, 26310.75, 4, "A"))
    out = run(tmp_path, src)
    assert out["written"] == ["2025-11", "2025-12"]
    dec = ticks.read_month(ticks.month_file("databento", "NQ_USD", "2025-12", tmp_path / "arch"))
    assert list(dec.columns) == list(ticks.TICK_COLUMNS)
    assert str(dec["date"].dtype) == "datetime64[ns, UTC]"
    assert (dec["price"].dtype, dec["size"].dtype, dec["side"].dtype) == ("float64", "uint32", "int8")
    assert dec["side"].tolist() == [1, 1, 0, -1]
    assert dec["price"].tolist() == [26000.5, 26000.5, 26300.0, 26310.75]
    assert dec["contract"].astype(str).tolist() == ["NQZ5", "NQZ5", "NQH6", "NQH6"]
    meta = json.loads(ticks.contracts_file("databento", "NQ_USD", tmp_path / "arch").read_text(encoding="utf-8"))
    assert meta["ids"] == {"158704": "NQZ5", "42002475": "NQH6"}
    assert meta["rolls"] == [{"date": "2025-12-17", "contract": "NQH6", "from": "NQZ5"}]
    assert [c["volume"] for c in meta["contracts"]] == [5, 6]


def test_opakovany_import_neprepise_a_doplnenie_nezmaze(tmp_path):
    a = csv(tmp_path, "a.csv", row("2026-01-02 00:00:00", 42002475, 1.0), row("2026-01-10 00:00:00", 42002475, 2.0))
    run(tmp_path, a)
    path = ticks.month_file("databento", "NQ_USD", "2026-01", tmp_path / "arch")
    mtime = path.stat().st_mtime_ns
    assert run(tmp_path, a)["unchanged"] == ["2026-01"]
    assert path.stat().st_mtime_ns == mtime
    # nový súbor pokrýva len koniec mesiaca: začiatok ostane, prekryv sa nahradí
    b = csv(tmp_path, "b.csv", row("2026-01-10 00:00:00", 42002475, 2.5), row("2026-01-20 00:00:00", 42002475, 3.0))
    main([str(b), "--symbol", "NQ", "--archive", str(tmp_path / "arch")])
    assert ticks.read_month(path)["price"].tolist() == [1.0, 2.5, 3.0]


def test_read_ticks_reze_cez_mesiace(tmp_path):
    src = csv(tmp_path, "x.csv", row("2026-01-31 23:00:00", 42002475, 1.0), row("2026-02-01 01:00:00", 42002475, 2.0),
              row("2026-03-05 00:00:00", 42002475, 3.0))
    run(tmp_path, src)
    arch = tmp_path / "arch"
    assert ticks.months_in_archive("databento", "NQ_USD", arch) == ["2026-01", "2026-02", "2026-03"]
    got = ticks.read_ticks("databento", "NQ_USD", "2026-01-31 23:30", "2026-03-05", archive=arch,
                           columns=["price", "side"])
    assert list(got.columns) == ["date", "price", "side"]
    assert got["price"].tolist() == [2.0]
    assert ticks.read_ticks("databento", "NQ_USD", "2027-01-01", archive=arch).empty
