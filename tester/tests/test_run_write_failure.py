"""Zlyhaný zápis `trades.json` / `log.txt` je chyba behu, nie úspech (meranie skip-roll 30. 11. 2026).

Na Windows notebooku trom z 32 priamych behov `cli run` chýbali `trades.json` aj `log.txt`, hoci CLI vypísalo
súhrn, a v jednom adresári ostal `.trades.json.<pid>.<tid>.tmp`. Príčiny boli dve: runner prepol stav na
`done` a `run.json` sa písal prvý, takže CLI skončilo (a zabilo démonové vlákno) uprostred zápisu obchodov;
a `os.replace` na súbore, ktorý drží antivírus, vzdal po ~0,75 s."""

from __future__ import annotations

import argparse
import os
import threading
from pathlib import Path

import pytest

from tester.webapp import runner as runner_mod
from tester.webapp import store as store_mod
from tester.webapp.store import RunStore
from tradebot.core import atomic

RID = "20261130-185238-7926b4"
TRADES = [{"pair": "NAS100/USD", "profit_abs": 1.0, "point_value": 1.0}]
SUMMARY = {"trades": 1, "pnl_pct": 0.01, "pnl_abs": 1.0, "profit_factor": None, "winrate": 100.0,
           "max_drawdown_pct": 0.0, "break_even_pct": 0.1}


def _record(rid: str = RID, status: str = "done") -> dict:
    return {"id": rid, "status": status, "settings": {"strategy": "ibs", "pair": "NAS100/USD"}, "params": {},
            "result": SUMMARY}


@pytest.fixture(autouse=True)
def bez_cakania(monkeypatch):
    monkeypatch.setattr(atomic.time, "sleep", lambda s: None)


def zamknute(monkeypatch, meno: str, kolko: int | None) -> list[int]:
    """`os.replace` na súbor `meno` vráti PermissionError `kolko`-krát (None = vždy), ako keď ho drží antivírus."""
    povodny, pokusy = os.replace, []

    def replace(src, dst):
        if Path(dst).name == meno:
            pokusy.append(1)
            if kolko is None or len(pokusy) <= kolko:
                raise PermissionError(13, "Proces nemá prístup k súboru, lebo ho používa iný proces", str(dst))
        povodny(src, dst)

    monkeypatch.setattr(atomic.os, "replace", replace)
    return pokusy


def test_na_windows_sa_caka_niekolko_sekund():
    """Antivírus drží čerstvý megabajtový súbor aj sekundu — staré ~0,75 s nestačilo."""
    if os.name != "nt":
        pytest.skip("dlhé čakanie len na Windows; inde je PermissionError skutočné právo")
    assert 4.0 <= sum(atomic._REPLACE_WAITS) <= 10.0 and len(atomic._REPLACE_WAITS) > 5


def test_kratke_zamknutie_sa_prekryje_a_beh_je_cely(tmp_path: Path, monkeypatch):
    zlyhani = len(atomic._REPLACE_WAITS)                   # posledný pokus prejde (na Windows 9 > staré 4)
    pokusy = zamknute(monkeypatch, "trades.json", zlyhani)
    d = RunStore(tmp_path / "runs").save(_record(), TRADES, "log behu")
    assert len(pokusy) == zlyhani + 1
    assert sorted(p.name for p in d.iterdir()) == ["log.txt", "run.json", "trades.json"]


def test_trvale_zamknutie_necha_beh_bez_run_json_a_bez_docasneho(tmp_path: Path, monkeypatch):
    zamknute(monkeypatch, "trades.json", None)
    store = RunStore(tmp_path / "runs")
    with pytest.raises(PermissionError):
        store.save(_record(), TRADES, "log behu")
    d = tmp_path / "runs" / RID
    assert not (d / "run.json").exists()                    # žiadny „hotový" beh bez obchodov
    assert not [p for p in d.iterdir() if p.name.endswith(".tmp")]
    assert store.get(RID) is None


def test_zlyhany_log_je_tiez_chyba(tmp_path: Path, monkeypatch):
    zamknute(monkeypatch, "log.txt", None)
    with pytest.raises(PermissionError):
        RunStore(tmp_path / "runs").save(_record(), TRADES, "log behu")
    assert not (tmp_path / "runs" / RID / "run.json").exists()


class _Runner(runner_mod.BacktestRunner):
    """Runner bez Freqtradu a emulátora: `_run` dobehne s hotovým výsledkom a zapíše ho ako skutočný beh.
    `pred_zapisom` čaká, kým ho test pustí — okno medzi `status = "done"` a koncom zápisu."""

    pred_zapisom: threading.Event | None = None

    def _run(self, job):
        job.started = job.finished = "2026-11-30T18:52:38+00:00"
        job.log_lines.append("emulácia: test")
        job.status = "done"
        if self.pred_zapisom is not None:
            assert self.pred_zapisom.wait(10)
        self._persist(job, (dict(SUMMARY), list(TRADES), None), 1.0)


def _job(br: runner_mod.BacktestRunner, rid: str = RID) -> runner_mod.Job:
    job = runner_mod.Job(id=rid, params={}, settings={"strategy": "ibs", "pair": "NAS100/USD"})
    br.jobs[job.id] = job
    br.order.append(job.id)
    br._q.put(job.id)
    return job


def test_trvale_zamknutie_v_runneri_je_failed_s_chybou(tmp_path: Path, monkeypatch):
    zamknute(monkeypatch, "trades.json", None)
    store = RunStore(tmp_path / "runs")
    br = _Runner(store)
    job = _job(br)
    br._loop_once()
    assert job.settled.is_set()
    assert job.status == "failed" and "PermissionError" in job.error
    rec = store.get(RID)
    assert rec["status"] == "failed" and "PermissionError" in rec["error"]
    assert "emulácia: test" in store.log(RID)             # log behu sa zapísal so záznamom chyby
    assert not [p for p in (tmp_path / "runs" / RID).iterdir() if p.name.endswith(".tmp")]


def test_settled_az_po_zapise(tmp_path: Path):
    """`done` prichádza pred zápisom; `settled` až keď je na disku všetko."""
    store = RunStore(tmp_path / "runs")
    br = _Runner(store)
    br.pred_zapisom = threading.Event()
    job = _job(br)
    t = threading.Thread(target=br._loop_once)
    t.start()
    try:
        for _ in range(500):
            if job.status == "done":
                break
            threading.Event().wait(0.01)
        assert job.status == "done" and not job.settled.is_set()
        assert store.find(RID) is None                     # `run.json` ešte nie je
    finally:
        br.pred_zapisom.set()
        t.join(10)
    assert job.settled.is_set() and store.trades(RID) == TRADES and store.get(RID)["status"] == "done"


@pytest.fixture
def priame_cli(tmp_path: Path, monkeypatch):
    """`cli run` bez webapp: priamo cez runner, do dočasnej histórie."""
    from tester.webapp.cli import run as cli_run

    monkeypatch.setattr(store_mod, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(cli_run, "server_alive", lambda url: False)
    monkeypatch.setattr(runner_mod, "BacktestRunner", _Runner)
    monkeypatch.setattr(runner_mod, "effective_params", lambda params, strategy: dict(params))
    monkeypatch.setattr(runner_mod, "check_market_rules", lambda pair, params: None)
    monkeypatch.setattr(runner_mod, "period_guard", lambda *a, **k: None)
    args = argparse.Namespace(user="t", url="http://127.0.0.1:9", remote=False)
    settings = {"strategy": "ibs", "pair": "NAS100/USD", "timeframe": "3m", "timerange": "20231001-20241001"}
    return lambda: cli_run._execute(args, {"rrRatio": 2.0}, settings, "test zápisu", quiet=True)


def test_cli_pri_trvalom_zamknuti_vrati_chybu_behu(priame_cli, tmp_path: Path, monkeypatch):
    zamknute(monkeypatch, "trades.json", None)
    rec = priame_cli()
    assert rec["status"] == "failed" and "PermissionError" in rec["error"]
    assert RunStore(tmp_path / "runs").get(rec["id"])["status"] == "failed"


def test_cli_pri_kratkom_zamknuti_vrati_cely_beh(priame_cli, tmp_path: Path, monkeypatch):
    zamknute(monkeypatch, "trades.json", len(atomic._REPLACE_WAITS))
    rec = priame_cli()
    assert rec["status"] == "done"
    d = tmp_path / "runs" / rec["id"]
    assert sorted(p.name for p in d.iterdir()) == ["log.txt", "run.json", "trades.json"]


def test_cli_neskonci_pred_koncom_zapisu(priame_cli, tmp_path: Path, monkeypatch):
    """Stará chyba: CLI videlo `done` + `run.json` a skončilo, kým sa ešte písal `trades.json`."""
    pusti = threading.Event()
    monkeypatch.setattr(_Runner, "pred_zapisom", pusti)
    threading.Timer(0.5, pusti.set).start()
    rec = priame_cli()
    assert rec["status"] == "done" and (tmp_path / "runs" / rec["id"] / "trades.json").exists()
