"""Prenos plnenia a rolovania pri doplnení analytiky a hyperopte cez webapp (U5.2 úloha 5).

- Doplnené okno analytiky beží v režime `fill` a `skip_roll` vzorového behu.
- Beh emulátora bez kľúča `fill` je spred 30. 11. 2026 a bežal v1.
- `analytics/prepare` neberie hotový ani čakajúci beh v inom režime ako hotové okno.
- Kľúč konfigurácie analytiky oddelí plnenie v1 a výslovné rolovanie, kľúč predvoleného behu ostane.
- CLI hyperopt pošle bežiacej webapp `fill` a `skip_roll` z `_prepare`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tester import register as rg
from tester.webapp.store import RunStore
from tradebot.strategies.ibs.config import IBSConfig

PAIR = "BTC/USDT:USDT"


def _app(tmp_path: Path, monkeypatch, engine: str = "multicharts"):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.webapp import app as app_mod
    from tester.webapp.runner import BacktestRunner

    monkeypatch.setattr(app_mod.engines, "available", lambda inst, tf="3m", exchange=None: ["freqtrade", "multicharts"])
    monkeypatch.setattr(app_mod.engines, "default_engine", lambda inst, tf="3m": engine)
    monkeypatch.setattr(app_mod.chart_data, "available_timeframes", lambda pair: ["3m"])
    monkeypatch.setattr("tester.webapp.api.analytics_prepare.available_pairs",
                        lambda: [{"pair": PAIR, "from": "2019-01-01", "to": "2026-09-10"}])
    store = RunStore(tmp_path)
    runner = BacktestRunner(store, command_builder=lambda *a: ["python", "-c", "raise SystemExit(0)"])
    monkeypatch.setattr(runner, "start", lambda: None)   # behy ostanú vo fronte, nič sa nespustí
    return TestClient(app_mod.create_app(store, runner)), store, runner


def _record(run_id: str, timerange: str, **settings) -> dict:
    return {"id": run_id, "status": "done", "created": "2026-09-05T10:00:00+00:00", "user": "tester", "note": "",
            "settings": {"strategy": "ibs", "pair": PAIR, "timeframe": "3m", "timerange": timerange, "fee": 0.0005,
                         "wallet": 10000, "profile": None, "engine": "multicharts", **settings},
            "params": IBSConfig().to_dict(),
            "result": {"trades": 10, "break_even_pct": 0.1}, "series": {"equity": [], "market": []}}


def _queued_settings(runner, out) -> list[dict]:
    assert out["queued"], out
    return [runner.job(job_id).settings for job_id in out["queued"]]


# ---- doplnenie okien (fill-windows) ---- #


def test_doplnenie_okien_prenesie_fill_a_skip_roll_vzoru(tmp_path: Path, monkeypatch):
    c, store, runner = _app(tmp_path, monkeypatch)
    store.save(_record("20260905-120000-aaaaaa", rg.l_windows("BTC")[0], fill="v1", skip_roll="on"))

    out = c.post("/api/analytics/fill-windows", json={"run_id": "20260905-120000-aaaaaa"}).json()
    for s in _queued_settings(runner, out):
        assert s["fill"] == "v1" and s["skip_roll"] == "on"


def test_doplnenie_okien_bez_rezimu_ostane_predvolene(tmp_path: Path, monkeypatch):
    c, store, runner = _app(tmp_path, monkeypatch)
    store.save(_record("20260905-120000-aaaaaa", rg.l_windows("BTC")[0], fill="v2"))

    out = c.post("/api/analytics/fill-windows", json={"run_id": "20260905-120000-aaaaaa"}).json()
    for s in _queued_settings(runner, out):
        assert s["fill"] == "v2" and "skip_roll" not in s


def test_doplnenie_okien_stary_vzor_emulatora_bez_fill_ide_v1(tmp_path: Path, monkeypatch):
    c, store, runner = _app(tmp_path, monkeypatch)
    store.save(_record("20260905-120000-aaaaaa", rg.l_windows("BTC")[0]))      # spred 30. 11.: bez kľúča fill

    out = c.post("/api/analytics/fill-windows", json={"run_id": "20260905-120000-aaaaaa"}).json()
    for s in _queued_settings(runner, out):
        assert s["fill"] == "v1"


def test_doplnenie_okien_freqtrade_vzor_bez_fill(tmp_path: Path, monkeypatch):
    c, store, runner = _app(tmp_path, monkeypatch)
    store.save(_record("20260905-120000-aaaaaa", rg.l_windows("BTC")[0], engine="freqtrade"))

    r = c.post("/api/analytics/fill-windows", json={"run_id": "20260905-120000-aaaaaa"})
    assert r.status_code == 200, r.text
    for s in _queued_settings(runner, r.json()):
        assert s["engine"] == "freqtrade" and s.get("fill") is None


# ---- analytics/prepare ---- #


def _v2_record(run_id: str, timerange: str, **settings) -> dict:
    from tradebot.core.entry_sizing import TEST_RISK_DOLLAR

    rec = _record(run_id, timerange, fill="v2", **settings)
    rec["params"] = {**rec["params"], "maxLossDollar": TEST_RISK_DOLLAR}   # fill v2 nesie riziko testu (§17)
    return rec


PREPARE = {"strategy": "ibs", "profile": "", "pair": PAIR, "timeframe": "3m", "engine": "multicharts", "dry_run": True}


@pytest.mark.parametrize("mode", [{"fill": "v1"}, {"fill": None}, {"skip_roll": "on"}],
                         ids=["fill-v1", "bez-fill-spred-30-11", "skip-roll-on"])
def test_prepare_nepocita_hotovy_beh_v_inom_rezime(tmp_path: Path, monkeypatch, mode):
    c, store, _runner = _app(tmp_path, monkeypatch)
    okna = rg.l_windows("BTC")
    store.save(_v2_record("20260905-120000-aaaaaa", okna[0]))     # predvolený beh od 30. 11.: hotové okno
    iny = _v2_record("20260906-120000-bbbbbb", okna[1])
    iny["settings"] = {k: v for k, v in {**iny["settings"], **mode}.items() if v is not None}
    store.save(iny)

    dry = c.post("/api/analytics/prepare", json=PREPARE).json()
    assert dry["ready"] == ["20260905-120000-aaaaaa"]
    assert okna[1] in dry["missing"]


@pytest.mark.parametrize("mode", [{"fill": "v1"}, {"skip_roll": "on"}], ids=["fill-v1", "skip-roll-on"])
def test_prepare_neberie_cakajuci_beh_v_inom_rezime(tmp_path: Path, monkeypatch, mode):
    c, _store, runner = _app(tmp_path, monkeypatch)
    okna = rg.l_windows("BTC")
    zaklad = _v2_record("x", okna[0])
    # predvolený čakajúci beh v okne 0 sa počíta; iný režim v okne 1 nie
    predvoleny = runner.submit(zaklad["params"], zaklad["settings"])
    iny = runner.submit(zaklad["params"], {**zaklad["settings"], "timerange": okna[1], **mode})

    dry = c.post("/api/analytics/prepare", json=PREPARE).json()
    assert predvoleny.id in dry["pending"] and iny.id not in dry["pending"]
    assert okna[1] in dry["missing"]


# ---- kľúč konfigurácie ---- #


def test_market_config_key_oddeli_rezim_a_predvoleny_nezmeni():
    from tester import analytics as an
    from tester.webapp.api.common import market_config_key

    zaklad = _record("r", rg.l_windows("BTC")[0], fill="v2")
    predvoleny = market_config_key(zaklad)
    assert predvoleny == f"{an.config_key(zaklad)}|{PAIR}|3m"

    def kluc(**s):
        return market_config_key({**zaklad, "settings": {**zaklad["settings"], **s}})

    ft = {**zaklad, "settings": {k: v for k, v in zaklad["settings"].items() if k != "fill"} | {"engine": "freqtrade"}}
    assert market_config_key(ft) == predvoleny
    assert kluc(skip_roll="auto") == predvoleny
    v1, sr_on, sr_off = kluc(fill="v1"), kluc(skip_roll="on"), kluc(skip_roll="off")
    stary = market_config_key({**zaklad, "settings": {k: v for k, v in zaklad["settings"].items() if k != "fill"}})
    assert stary == v1                      # emulátor bez kľúča fill bežal v1
    assert len({predvoleny, v1, sr_on, sr_off}) == 4
    for k in (v1, sr_on, sr_off):           # prípona ostane pred prvým `|` (analytics_history, _settings_tree)
        assert k.split("|", 1)[1] == f"{PAIR}|3m"


# ---- CLI hyperopt cez bežiacu webapp ---- #


def _cli_hyperopt(tmp_path: Path, monkeypatch, *extra) -> tuple[dict, dict]:
    from tester import engines
    from tester.webapp.cli import hyperopt as cli
    from tester.webapp.cli.parser import build_parser

    c, _store, runner = _app(tmp_path, monkeypatch)
    monkeypatch.setattr(engines, "available", lambda inst, tf="3m", exchange=None: ["freqtrade", "multicharts"])
    monkeypatch.setattr(cli, "server_alive", lambda url: True)
    poslane: list[dict] = []
    zaradene: list[str] = []

    class Hotovo(Exception):
        pass

    def api(url, path, body=None, timeout=30):
        if body is None:
            raise Hotovo
        poslane.append(body)
        r = c.post(path, json=body)
        assert r.status_code == 200, r.text
        zaradene.append(r.json()["id"])
        return r.json()

    monkeypatch.setattr(cli, "api", api)
    monkeypatch.setattr(cli.time, "sleep", lambda s: None)
    args = build_parser("t").parse_args(["hyperopt", "--strategy", "ibsnet", "--pair", PAIR, "--timeframe", "3m",
                                         "--engine", "multicharts", "--timerange", rg.l_windows("BTC")[0],
                                         "--param", "rrRatio=1:3:1", "--epochs", "1", *extra])
    with pytest.raises(Hotovo):
        cli.cmd_hyperopt(args)
    return poslane[0], runner.job(zaradene[0]).settings


def test_cli_hyperopt_posle_webapp_skip_roll_a_fill(tmp_path: Path, monkeypatch):
    telo, s = _cli_hyperopt(tmp_path, monkeypatch, "--skip-roll", "on", "--fill", "v1")
    assert telo["skip_roll"] == "on" and telo["fill"] == "v1"
    assert s["skip_roll"] == "on" and s["fill"] == "v1"


def test_cli_hyperopt_bez_prepinacov_posle_predvolene(tmp_path: Path, monkeypatch):
    telo, s = _cli_hyperopt(tmp_path, monkeypatch)
    assert telo["fill"] == "v2" and telo["skip_roll"] is None
    assert s["fill"] == "v2" and "skip_roll" not in s
