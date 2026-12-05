"""Trezor C zo sviečok NinjaTradera (2A, 4. 12. 2026): kontrola proti Databentu, čistenie, diery, zlúčenie živých
sviečok (väčší objem vyhrá), zoznam kľúčov pre C, dátum vyhodnotenia a zdroj dát C v registri."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from tester import c_source as cs
from tester import register as rg
from tester import vault

TICK = 0.25


def _db(days=12, seed=0):
    """Databento ako 1m bary MNQ: pracovné dni, celá seansa 18:00–17:00 New York."""
    rng = np.random.default_rng(seed)
    out = []
    d = pd.Timestamp("2026-10-19", tz="America/New_York")
    n = 0
    while n < days:
        if d.weekday() < 5:
            idx = pd.date_range(d - pd.Timedelta(hours=6), d + pd.Timedelta(hours=17), freq="1min", inclusive="left")
            out.append(idx.tz_convert("UTC"))
            n += 1
        d += pd.Timedelta(days=1)
    t = out[0].append(out[1:])
    c = 20000 + np.cumsum(rng.integers(-40, 41, len(t))) * TICK
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) + TICK * rng.integers(0, 3, len(t))
    lo = np.minimum(o, c) - TICK * rng.integers(0, 3, len(t))
    return pd.DataFrame({"date": t, "open": o, "high": h, "low": lo, "close": c,
                         "volume": rng.integers(50, 500, len(t)).astype(float)})


def test_kontrola_zhodnych_dat_prejde():
    db = _db()
    rep = cs.validate(db.copy(), db, TICK)
    assert rep["passed"] and rep["sessions"] >= 12 and rep["sessions_passed"] == rep["sessions"]   # (DST delí seansu)


def test_posun_hodin_a_ceny_a_chybajuce_minuty_neprejdu():
    db = _db()
    shift = db.copy()
    shift["date"] = shift["date"] + pd.Timedelta(minutes=1)
    assert not cs.validate(shift, db, TICK)["passed"]                         # posun hodín
    tick = db.copy()
    tick[["open", "high", "low", "close"]] += TICK
    rep = cs.validate(tick, db, TICK)
    assert not rep["passed"] and any("Δclose" in f for f in rep["detail"][0]["fails"])   # iný kontrakt
    jadro = cs._add_session(db)
    drop = jadro[jadro["core"]].sample(frac=0.02, random_state=1)["date"]
    r = cs.validate(db[~db["date"].isin(drop)], db, TICK)
    assert sum(not s["passed"] for s in r["detail"]) >= 12 and not r["passed"]


def test_symbol_potrebuje_desat_seans_a_90_percent():
    db = _db(days=9)
    assert not cs.validate(db.copy(), db, TICK)["passed"]                     # 9 seáns < 10
    db = _db(days=12)
    nt = db.copy()
    sess = cs._add_session(nt)["session"]
    zle = sorted(set(sess))[:2]                                               # 2 z 12 seáns s hrubou chybou
    m = sess.isin(zle) & (np.arange(len(nt)) % 50 == 0)
    nt.loc[m, ["high"]] += 40 * TICK
    rep = cs.validate(nt, db, TICK)
    assert rep["sessions_passed"] == rep["sessions"] - 2 and not rep["passed"]   # 2 zlé z ~12 = pod 90 %


def test_cistenie_vyhodi_ciastocne_bary_a_skok_s_navratom():
    db = _db(days=1)
    nt = db.iloc[100:400].copy()
    nt.loc[nt.index[150], "high"] += 0.02 * nt.loc[nt.index[150], "close"]
    clean, removed = cs.clean_nt(nt)
    assert removed == 3 and clean["date"].iloc[0] == nt["date"].iloc[1] and clean["date"].iloc[-1] == nt["date"].iloc[-2]


def test_diery_a_okna_bez_vstupov():
    db = _db(days=3)
    sess = sorted(set(cs._add_session(db)["session"]))
    dira = cs._add_session(db)
    dira = dira[~((dira["session"] == sess[1]) & dira["core"] & (dira["date"].dt.minute < 10))]
    assert cs.holes(dira.drop(columns=["session", "core"]), sess) == [sess[1].isoformat()]
    w1 = cs.blocked_windows([sess[1].isoformat()])
    w2 = cs.blocked_windows([sess[1].isoformat()], prior_session=True)
    assert w2[0][1] - w1[0][1] == 86_400_000 and w1[0][1] - w1[0][0] == 86_400_000


def test_c_minutes_nt_len_s_overenym_zdrojom():
    db = _db(days=2)
    a = int(db["date"].iloc[0].timestamp() * 1000)
    b = int(db["date"].iloc[-1].timestamp() * 1000) + 60_000
    half = len(db) // 2
    df, meta = cs.c_minutes("MNQ", a, b, db=db.iloc[:half], nt=db.iloc[half:], sources={})
    assert meta["sources"] == ["databento"] and len(df) == half                # NT bez kontroly sa nepoužije
    df, meta = cs.c_minutes("MNQ", a, b, db=db.iloc[:half], nt=db.iloc[half:],
                            sources={"ninjatrader": {"validated": "2026-12-04"}})
    assert meta["sources"] == ["databento", "ninjatrader"] and 0.45 < meta["nt_share"] < 0.55
    assert "MYM" not in cs.NT_SYMBOL and "mt5" not in cs.ALLOWED_PLATFORMS


def test_ziva_sviecka_vacsi_objem_vyhra(tmp_path):
    from tester.livedata import _merge_candles

    p = tmp_path / "1m-2026-11.feather"
    ms = 1_795_000_000_000
    assert _merge_candles(p, [(ms, 10, 11, 9, 10, 1.0), (ms + 60_000, 10, 11, 9, 10, 5.0)]) == 2
    assert _merge_candles(p, [(ms, 10, 12, 8, 11, 593.0)]) == 1                 # úplný bar prebije čiastočný
    assert _merge_candles(p, [(ms + 60_000, 10, 13, 9, 10, 2.0)]) == 0          # menší objem neprepíše
    df = pd.read_feather(p)
    assert len(df) == 2 and df.loc[0, "volume"] == 593.0 and df.loc[0, "high"] == 12
    assert _merge_candles(tmp_path / "n.feather", [(ms, 1, 1, 1, 1, 1.0), (ms, 2, 2, 2, 2, 9.0)]) == 1
    assert pd.read_feather(tmp_path / "n.feather").loc[0, "close"] == 2


def test_vault_diery_nad_10_percent_najviac_cakam():
    import random

    from tester.vault_power import null_trades

    rows = [dict(r, profit_abs=abs(r["profit_abs"]) * (1 if i % 3 else -0.5)) for i, r in
            enumerate(null_trades("iid", 400, random.Random(0)))]
    ok = vault.evaluate(rows, k=2, timerange="20100607-20141207", mc_paths=0)
    assert ok["status"] in ("✅", "🟡")
    assert vault.evaluate(rows, k=2, timerange="20100607-20141207", mc_paths=0, holes_share=0.11)["status"] == "⏳"
    assert vault.evaluate(rows, k=2, timerange="20100607-20141207", mc_paths=0, holes_share=0.10)["status"] == ok["status"]


HLAVICKA = """# Hypotéza `c-test`

## Dôvod edge
x

## Zdroj
x

## Štúdie a výskumy
žiadne

## Mriežka
`a`

## Trhy
MNQ

## Obdobie L
MNQ

## Hranice brán
podľa smernice

## Typ vstupu a filter IBS + pin bar
market

## Trezor C
c_eval: 2028-11-27
"""


def _c_root(tmp_path, *, c_list=("voltbreaknet",), sources=None):
    (tmp_path / "c-test.md").write_text(HLAVICKA, encoding="utf-8")
    data = {"markets": {"MNQ": {"c_from": rg.C_FROM, "k0": {"B": {"k": 160}}}}}
    if c_list is not None:
        data["markets"]["MNQ"]["c_list"] = {"keys": list(c_list), "date": "2026-12-04"}
    if sources is not None:
        data["markets"]["MNQ"]["c_sources"] = sources
    rg.save_vaults(data, tmp_path)
    return data


def _open(tmp_path, keys=("voltbreaknet",), today=date(2028, 12, 1), head=None):
    return rg.open_vault("c-test", "MNQ", "C", list(keys), tmp_path, committed=lambda p: True,
                         k0_committed=lambda *a, **k: True, head_vaults=lambda r=None: head or rg.load_vaults(tmp_path),
                         today=today)


def test_trezor_c_zoznam_zdroj_a_datum_vyhodnotenia(tmp_path):
    ok_src = {"ninjatrader": {"validated": "2026-12-05"}}
    _c_root(tmp_path, c_list=None, sources=ok_src)
    with pytest.raises(rg.RegisterError, match="zoznam"):
        _open(tmp_path)
    _c_root(tmp_path, sources=ok_src)
    assert rg.k_of("MNQ", "C", rg.load_vaults(tmp_path)) == 1                 # k C = dĺžka zoznamu
    with pytest.raises(rg.RegisterError, match="nie sú v commitnutom"):
        _open(tmp_path, keys=("orb15",))
    with pytest.raises(rg.RegisterError, match="až 2028-11-27"):
        _open(tmp_path, today=date(2027, 1, 1))
    _c_root(tmp_path, sources={"mt5": {"validated": "x"}})
    with pytest.raises(rg.RegisterError, match="MT5"):
        _open(tmp_path)
    _c_root(tmp_path, sources={"ninjatrader": {"validated": None}})
    with pytest.raises(rg.RegisterError, match="nie je overený"):
        _open(tmp_path)
    _c_root(tmp_path, sources=ok_src)
    o = _open(tmp_path)
    assert o["k"] == 1 and o["timerange"] == "20261127-20281128"              # okno C končí dátumom vyhodnotenia
    # necommitnutý zoznam (HEAD ho nemá) neplatí
    _c_root(tmp_path, sources=ok_src)
    with pytest.raises(rg.RegisterError, match="zoznam"):
        _open(tmp_path, head={"markets": {"MNQ": {}}})


def test_zoznam_pre_c_najviac_desat_a_nemenny_po_otvoreni(tmp_path):
    _c_root(tmp_path, c_list=None)
    with pytest.raises(rg.RegisterError, match="1–10"):
        rg.set_c_list("MNQ", [f"k{i}" for i in range(11)], tmp_path)
    assert rg.set_c_list("MNQ", ["orb15", "voltbreaknet", "orb15"], tmp_path)["keys"] == ["orb15", "voltbreaknet"]
    d = rg.load_vaults(tmp_path)
    d["markets"]["MNQ"]["opened"] = [{"hypothesis": "x", "vault": "C", "keys": ["orb15"]}]
    rg.save_vaults(d, tmp_path)
    with pytest.raises(rg.RegisterError, match="už niekto otvoril"):
        rg.set_c_list("MNQ", ["orb15"], tmp_path)


def test_c_from_vsetkych_trhov_je_27_11():
    data = rg.load_vaults()
    assert all((data["markets"].get(m) or {}).get("c_from") == "2026-11-27" for m in rg.MARKETS)
    assert all(rg.c_list(m, data) is None for m in rg.MARKETS)           # zoznam pre C schvaľuje používateľ
