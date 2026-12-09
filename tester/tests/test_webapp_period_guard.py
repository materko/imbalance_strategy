"""Obyčajný beh z webapp / hubu na trezor alebo rok A sa odmietne, `peek` ho zapíše ako spálenie (32_A A3b)."""

from __future__ import annotations

import pytest
from fastapi import HTTPException

from tester import register as rg
from tester.webapp.api.models import RunRequest
from tester.webapp.api.runs import guard_period


def _req(**kw):
    return RunRequest(params={}, pair=kw.pop("pair", "MNQ/USD"), strategy="ibs", timerange=kw.pop("timerange"), **kw)


def test_webapp_beh_na_trezor_bez_peek_odmietnuty(tmp_path, monkeypatch):
    monkeypatch.setattr(rg, "REGISTER_DIR", tmp_path)
    s: dict = {}
    guard_period(_req(timerange="20200101-20210101"), s)                      # L: v poriadku
    assert "register_info" not in s
    with pytest.raises(HTTPException) as e:
        guard_period(_req(timerange="20221001-20231001"), {})
    assert e.value.status_code == 422 and e.value.detail["code"] == "peek_required"
    with pytest.raises(HTTPException):
        guard_period(_req(pair="NAS100/USD", timerange="20250904-20260904"), {})   # CFD, rok A
    s = {}
    guard_period(_req(timerange="20221001-20231001", peek=True), s)
    peek = rg.load_vaults(tmp_path)["markets"]["MNQ"]["peeks"][0]
    assert s["register_info"]["peek"] and peek["zones"] == ["B"] and s["register_info"]["peek_id"] == peek["id"]
    # register_info sa neberie na slovo (41_C3 C3-6): starý „guarded“ nič neobíde, hypotéza bez hlavičky neprejde,
    # trezor bez otvorenia neprejde, pozretie musí byť zapísané (peek_id), druhýkrát sa nezapíše
    for info in ({"guarded": True}, {"hypothesis": "h"}, {"hypothesis": "h", "vault": "B"},
                 {"peek_id": "neexistuje"}):
        with pytest.raises(HTTPException):
            guard_period(_req(timerange="20221001-20231001", register_info=info), {})
    s = {}
    guard_period(_req(timerange="20221001-20231001", register_info={"peek_id": peek["id"]}), s)
    assert len(rg.load_vaults(tmp_path)["markets"]["MNQ"]["peeks"]) == 1


def test_hub_overi_obdobie_sam(tmp_path, monkeypatch):
    """Hub prijme backtest na trezor / rok A len s overiteľným `register_info`; pozretie si zapíše (C3-6)."""
    import json

    from tester.hub.server import _period_check

    monkeypatch.setattr(rg, "REGISTER_DIR", tmp_path)
    pay = {"params": {}, "settings": {"pair": "MNQ/USD", "timerange": "20221001-20231001", "strategy": "orb"}}
    with pytest.raises(HTTPException):
        _period_check("backtest", pay, "t", tmp_path)
    with pytest.raises(HTTPException):
        _period_check("backtest", {**pay, "settings": {**pay["settings"], "register_info": {"guarded": True}}}, "t", tmp_path)
    _period_check("backtest", {**pay, "settings": {**pay["settings"], "timerange": "20200101-20210101"}}, "t", tmp_path)
    _period_check("backtest", {**pay, "settings": {**pay["settings"], "register_info": {"peek_id": "abc"}}}, "t", tmp_path)
    assert json.loads((tmp_path / "peeks.jsonl").read_text().splitlines()[0])["id"] == "abc"
    with pytest.raises(HTTPException):
        _period_check("hyperopt", {**pay, "settings": {**pay["settings"], "hyperopt": {"windows": ["20250904-20260904"]}}},
                      "t", tmp_path)


def test_nativne_behy_len_na_l(tmp_path):
    """`/api/native/backtests` je hľadanie: predvolené okná L, trezor / rok A -> 422 (41_C3 C3-1)."""
    from fastapi.testclient import TestClient

    from tester import hyperopt as ho
    from tester.webapp.app import create_app
    from tester.webapp.store import RunStore

    c = TestClient(create_app(store=RunStore(tmp_path / "runs")))
    for okno in ("20230101-20230301", "20250904-20260904"):
        r = c.post("/api/native/backtests", json={"strategy": "orbnet", "pair": "NAS100/USD", "windows": [okno]})
        assert r.status_code == 422 and "mimo L" in r.text, okno
    assert ho.windows_for("NAS100/USD") == rg.l_windows("MNQ")


# -- jedno miesto zábrany: BacktestRunner.submit (41_C3 C3-17) ----------------------------------------------- #

def _app(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from tester.webapp import app as app_mod
    from tester.webapp.runner import BacktestRunner
    from tester.webapp.store import RunStore

    monkeypatch.setattr(rg, "REGISTER_DIR", tmp_path / "reg")
    monkeypatch.setattr(app_mod.engines, "available", lambda inst, tf="3m", exchange=None: ["freqtrade", "multicharts"])
    monkeypatch.setattr(app_mod.engines, "default_engine", lambda inst, tf="3m": "freqtrade")
    monkeypatch.setattr(app_mod.chart_data, "available_timeframes", lambda pair: ["3m"])
    store = RunStore(tmp_path / "runs")
    runner = BacktestRunner(store, command_builder=lambda *a: ["python", "-c", "raise SystemExit(0)"])
    monkeypatch.setattr(runner, "start", lambda: None)            # nič sa nespustí, len fronta
    return TestClient(app_mod.create_app(store, runner)), store, runner


def _rec(run_id, timerange, **settings):
    from tradebot.strategies.ibs.config import IBSConfig

    return {"id": run_id, "status": "done", "created": "2026-09-05T10:00:00+00:00", "user": "t", "note": "",
            "settings": {"strategy": "ibs", "pair": "BTC/USDT:USDT", "timeframe": "3m", "timerange": timerange,
                         "fee": 0.0005, "wallet": 10000, "engine": "freqtrade", **settings},
            "params": IBSConfig().to_dict(), "result": {"trades": 40, "profit_factor": 1.2, "break_even_pct": 0.1},
            "series": {"equity": [], "market": []}}


def test_matica_na_trezore_odmietnuta(tmp_path, monkeypatch):
    from tradebot.strategies.ibs.config import IBSConfig

    c, _store, runner = _app(tmp_path, monkeypatch)
    monkeypatch.setattr("tester.webapp.api.matrix.available_pairs", lambda: [{"pair": "BTC/USDT:USDT"}])
    monkeypatch.setattr("tester.matrix.playable", lambda cells, **kw: (list(cells), {}))
    body = {"params": IBSConfig().to_dict(), "pair": "BTC/USDT:USDT", "timerange": "20231001-20241001",
            "pairs": ["BTC/USDT:USDT"], "timeframes": ["3m"], "relative": False}
    r = c.post("/api/matrices", json=body)
    assert r.status_code == 422 and "mimo L" in r.text and runner.snapshot() == []
    ok = c.post("/api/matrices", json={**body, "timerange": "20200101-20210101"})
    assert ok.status_code == 200 and len(runner.snapshot()) == 1


def test_prehratie_bodu_na_trezore_alebo_roku_a_odmietnute(tmp_path, monkeypatch):
    c, store, runner = _app(tmp_path, monkeypatch)
    store.save(_rec("20260905-120000-aaaaaa", "20250904-20260904"))
    r = c.post("/api/points/20260905-120000-aaaaaa/replay", json={})
    assert r.status_code == 422 and runner.snapshot() == []
    # beh s pozretím: prehratie zápis pôvodného behu nezdedí (nové --peek)
    burn = rg.guard_run("20250904-20260904", "BTC/USDT:USDT", peek=True, keys=["ibs"])
    store.save(_rec("20260905-120001-bbbbbb", "20250904-20260904", register_info={"peek_id": burn["id"]}))
    assert c.post("/api/points/20260905-120001-bbbbbb/replay", json={}).status_code == 422
    store.save(_rec("20260905-120002-cccccc", "20200101-20210101"))
    assert c.post("/api/points/20260905-120002-cccccc/replay", json={}).status_code == 200


def test_pokracovanie_stareho_hyperoptu_na_trezore_odmietnute(tmp_path, monkeypatch):
    c, store, runner = _app(tmp_path, monkeypatch)
    zadanie = {"knobs": {"rrRatio": "2:4:1"}, "goal": "break_even", "native": True,
               "windows": ["20211001-20221001", "20221001-20231001"]}                     # druhé okno = trezor B BTC
    store.save(_rec("20260905-120000-dddddd", "20211001-20221001", hyperopt=zadanie))
    store.save_extra("20260905-120000-dddddd", "epochs.json", [{"params": {"rrRatio": 3}}])
    r = c.post("/api/hyperopts/20260905-120000-dddddd/continue", json={"epochs": 5})
    assert r.status_code == 422 and "mimo L" in r.text and runner.snapshot() == []


def test_plato_stareho_hyperoptu_na_roku_a_odmietnute(tmp_path, monkeypatch):
    c, store, runner = _app(tmp_path, monkeypatch)
    zadanie = {"knobs": {"rrRatio": "2:4:1"}, "goal": "break_even", "overrides": {"rrRatio": 3.0}}
    store.save(_rec("20260905-120000-eeeeee", "20250904-20260904", hyperopt=zadanie))
    vitaz = _rec("20260905-120001-ffffff", "20250904-20260904",
                 hyperopt_run={"id": "20260905-120000-eeeeee", "tuned": True})
    vitaz["params"]["rrRatio"] = 3.0
    store.save(vitaz)
    r = c.post("/api/hyperopts/20260905-120000-eeeeee/plateau")
    assert r.status_code == 422 and "mimo L" in r.text and runner.snapshot() == []


# -- token otvorenia trezoru / roka A (41_C3 C3-19) a replay behu z hubu (C3-18) ------------------------------ #

_HLAVICKA = """# H

## Dôvod edge
x

## Zdroj
x

## Štúdie a výskumy
žiadne

## Mriežka
rrRatio

## Trhy
BTC

## Obdobie L
§1

## Hranice brán
§7

## Typ vstupu a filter IBS + pin bar
x
"""


def _otvor(tmp_path, monkeypatch):
    from tradebot.strategies.ibs.config import IBSConfig

    reg = tmp_path / "reg"
    reg.mkdir(exist_ok=True)
    (reg / "h.md").write_text(_HLAVICKA, encoding="utf-8")
    real = rg.require_header
    monkeypatch.setattr(rg, "require_header", lambda h, root=None, committed=None: real(h, root, committed=lambda p: True))
    data = rg.load_vaults(reg)
    data.setdefault("markets", {}).setdefault("BTC", {}).setdefault("k0", {})["B"] = {"k": 10}
    rg.save_vaults(data, reg)
    a = IBSConfig().to_dict()
    cfg = rg.config_of("ibs", "BTC/USDT:USDT", "3m", a)
    o = rg.open_vault("h", "BTC", "B", ["ibs"], reg, committed=lambda p: True, k0_committed=lambda *x: True,
                      head_vaults=lambda *x: None, config_id=cfg)
    return a, o


def test_druhy_beh_trezoru_aj_s_inymi_parametrami_odmietnuty(tmp_path, monkeypatch):
    c, _store, runner = _app(tmp_path, monkeypatch)
    a, o = _otvor(tmp_path, monkeypatch)
    body = {"params": a, "pair": "BTC/USDT:USDT", "strategy": "ibs", "timeframe": "3m", "timerange": o["timerange"],
            "register_info": {"hypothesis": "h", "vault": "B", "run_token": o["run_token"]}}
    ine = c.post("/api/runs", json={**body, "params": {**a, "rrRatio": a["rrRatio"] + 1}})
    assert ine.status_code == 422 and "konfigurácia" in ine.text                      # iná konfigurácia ako pri otvorení
    assert c.post("/api/runs", json={**body, "register_info": {"hypothesis": "h", "vault": "B"}}).status_code == 422
    ok = c.post("/api/runs", json=body)
    assert ok.status_code == 200
    assert rg.events("h", "vault_run", tmp_path / "reg")[-1]["run"] == ok.json()["id"]
    for p in (a, {**a, "rrRatio": a["rrRatio"] + 1}):                                  # druhý beh -> 422
        r = c.post("/api/runs", json={**body, "params": p})
        assert r.status_code == 422 and len(runner.snapshot()) == 1


def test_vyhodnotenie_behu_mimo_vault_run_je_chyba(tmp_path, monkeypatch):
    from tester import vault

    a, o = _otvor(tmp_path, monkeypatch)
    rec = {"id": "20261201-120000-aaaaaa", "settings": {"strategy": "ibs", "pair": "BTC/USDT:USDT", "timeframe": "3m",
                                                         "timerange": o["timerange"]}, "params": a}
    assert vault.run_problems(rg, rec, "h", "BTC", "B", tmp_path / "reg")              # žiadny vault_run
    rg.check_run_request(o["timerange"], "BTC/USDT:USDT", {"hypothesis": "h", "vault": "B", "run_token": o["run_token"]},
                         root=tmp_path / "reg", consume=True, run_id="20261201-120000-bbbbbb",
                         config=rg.config_of("ibs", "BTC/USDT:USDT", "3m", a))
    assert vault.run_problems(rg, rec, "h", "BTC", "B", tmp_path / "reg")              # iný beh ako vault_run
    assert vault.run_problems(rg, {**rec, "id": "20261201-120000-bbbbbb"}, "h", "BTC", "B", tmp_path / "reg") == []
    iny = {**rec, "id": "20261201-120000-bbbbbb", "params": {**a, "rrRatio": a["rrRatio"] + 1}}
    assert vault.run_problems(rg, iny, "h", "BTC", "B", tmp_path / "reg")               # iné parametre


def test_druhy_beh_roka_a_odmietnuty(tmp_path, monkeypatch):
    c, _store, runner = _app(tmp_path, monkeypatch)
    a, _o = _otvor(tmp_path, monkeypatch)
    y = rg.open_year_a("h", rg.config_of("ibs", "BTC/USDT:USDT", "3m", a), tmp_path / "reg", committed=lambda p: True)
    body = {"params": a, "pair": "BTC/USDT:USDT", "strategy": "ibs", "timeframe": "3m", "timerange": rg.year_a_timerange(),
            "register_info": {"hypothesis": "h", "year_a": True, "run_token": y["run_token"]}}
    prvy = c.post("/api/runs", json=body)
    assert prvy.status_code == 200, prvy.text
    # udalosť behu nesie odtlačok parametrov, s ktorými sa beh uloží (riziko testu §17), lebo vyhodnotenie roka A
    # ho počíta z uloženého behu; otvorenie ostáva na zadaných parametroch
    job = runner.job(prvy.json()["id"])
    assert job.params["maxLossDollar"] == 1000.0
    ev = rg.events("h", "year_a_run", tmp_path / "reg")[-1]
    assert ev["config_id"] == rg.config_of("ibs", "BTC/USDT:USDT", "3m", job.params) != rg.config_of("ibs", "BTC/USDT:USDT", "3m", a)
    assert c.post("/api/runs", json=body).status_code == 422 and len(runner.snapshot()) == 1
    with pytest.raises(rg.RegisterError, match="raz"):
        rg.open_year_a("h", "x", tmp_path / "reg", committed=lambda p: True)


def test_replay_behu_z_hubu_na_trezor_odmietnuty(tmp_path, monkeypatch):
    c, store, runner = _app(tmp_path, monkeypatch)
    store.save(_rec("20260905-120000-aaaaaa", "20231001-20241001",
                    hub={"job": "j1", "submitter": "x", "agent": "a"}, register_info={"hypothesis": "h", "vault": "B"}))
    r = c.post("/api/points/20260905-120000-aaaaaa/replay", json={})
    assert r.status_code == 422 and runner.snapshot() == []
    # trusted_hub je len parameter volania z agenta, nie značka v settings
    from tester.webapp.runner import PeriodRefused

    with pytest.raises(PeriodRefused):
        runner.submit(_rec("x", "20231001-20241001")["params"],
                      {**_rec("x", "20231001-20241001")["settings"], "hub": {"job": "j"}})
