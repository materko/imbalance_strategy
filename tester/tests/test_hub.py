"""Distribuované počítanie (tester.hub): kapacita, odhad času, hub, agent, prenos behov.

Freqtrade sa tu nespúšťa. Hub beží cez FastAPI TestClient, agent dostane falošný runner
(behy „dobehnú", keď test povie) a falošné HTTP, ktoré volá ten istý TestClient — takže
sa preverí celá cesta: zadanie → pridelenie v heartbeate → postup → zip → vyzdvihnutie
zadávateľom → ack, aj obojsmerné rušenie a výpadok agenta.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from tester.hub import protocol as P
from tester.hub.config import AgentConfig, load_state
from tester.hub.server import HubState, NameTaken, NoCapacity
from tester.hub.transfer import pack_runs, unpack_runs
from tester.webapp.store import RunStore

BT = {"strategy": "ibs", "pair": "BTC/USDT:USDT", "timeframe": "3m",
      "timerange": "20210101-20220101", "timeframe_detail": "1m", "engine": "freqtrade"}
HO = {**BT, "hyperopt": {"knobs": {"rrRatio": "2:8:0.5"}, "epochs": 100, "verify": True}}


@pytest.fixture(autouse=True)
def _isolated_live(tmp_path: Path, monkeypatch):
    """Agent v `work()` hľadá live spool platforiem: v testoch nech nenájde skutočný NinjaTrader
    ani MT5 tohto stroja a kurzor nech nepíše do `tester/live/`."""
    from tester.hub import agent as agent_mod

    monkeypatch.setenv("TRADEBOT_NT_DIR", str(tmp_path / "nie-je-nt"))
    monkeypatch.setenv("TRADEBOT_MT5_COMMON", str(tmp_path / "nie-je-mt5"))
    monkeypatch.delenv("TRADEBOT_LIVE_SPOOL", raising=False)
    monkeypatch.setattr(agent_mod, "LIVE_CURSOR", tmp_path / "live" / "cursor.json")


def _payload(settings=BT, **extra) -> dict[str, Any]:
    return {"params": {"rrRatio": 3.0}, "settings": settings, "note": "test", "user": "t", **extra}


def _rec(run_id: str, settings=BT, status="done", duration=30.0, **extra) -> dict[str, Any]:
    return {"id": run_id, "status": status, "settings": dict(settings), "params": {"rrRatio": 3.0},
            "note": "x", "result": {"duration_s": duration, "trades": 5}, **extra}


# --------------------------------------------------------------------------- #
# protocol
# --------------------------------------------------------------------------- #


def test_kind_and_cores():
    assert P.kind_of(BT) == "backtest" and P.kind_of(HO) == "hyperopt"
    assert P.cores_for(BT) == 1
    assert P.cores_for(HO) == P.ALL
    assert P.cores_for({**HO, "hyperopt": {**HO["hyperopt"], "jobs": 4}}) == 4
    assert P.cores_for({**BT, "ai": {"enabled": True}}) == P.ALL
    assert P.window_days("20250904-20260904") == 365
    assert P.window_days("zle") == 0


def test_estimate_from_history_and_fallback():
    S = P.STARTUP_SECONDS
    # bez histórie: rok s 1m detailom ~30 s, mesiac nie dvanástina (štart je konštanta)
    assert P.estimate_seconds(BT, []) == pytest.approx(30.0, rel=0.05)
    assert P.estimate_seconds({**BT, "timerange": "20250904-20251004"}, []) == pytest.approx(S + 30 * 20 / 365, rel=0.05)
    # z histórie: medián sekúnd na deň (bez štartu) — rok trval 73 s, takže 2 roky ~ 10 + 2×63
    hist = [_rec(f"20260901-00000{i}-aaaaaa", duration=73.0) for i in range(3)]
    dva_roky = {**BT, "timerange": "20240904-20260904"}
    assert P.estimate_seconds(dva_roky, hist) == pytest.approx(S + 2 * 63.0, rel=0.02)
    # hyperopt bez histórie hyperoptov: epocha = okno / jadrá (bez štartu), plus 5 overovacích behov
    odhad = P.estimate_seconds(HO, hist, cores=4)
    assert odhad == pytest.approx(S + 100 * 63.0 / 4 + 5 * 73.0, rel=0.02)
    # s históriou hyperoptov: sekundy na epochu
    hist_ho = hist + [_rec("20260902-000000-bbbbbb", settings={**HO, "hyperopt": {**HO["hyperopt"], "epochs_done": 50}},
                           duration=500.0)]
    assert P.estimate_seconds(HO, hist_ho) == pytest.approx(S + 100 * 10.0 + 5 * 73.0, rel=0.02)
    # bez overenia je len ladenie
    assert P.estimate_seconds({**HO, "hyperopt": {**HO["hyperopt"], "verify": False}}, hist_ho) == pytest.approx(S + 1000.0)


def test_progress_from_log_and_remaining():
    lines = ["2026-09-12 loading", "| 12/100 | 0.5 |", "| 13/100 | 0.4 |", "datum 2026/09"]
    assert P.progress_from_log(lines, 100) == pytest.approx(0.13)
    assert P.progress_from_log(lines, 200) is None
    assert P.progress_from_log([], 100) is None
    assert P.remaining_seconds(100, 20, None) == 80
    assert P.remaining_seconds(100, 20, 0.5) == 20     # postup hovorí viac než odhad
    assert P.remaining_seconds(100, 150, None) == 30   # po prekročení odhadu nie nula


def test_progress_from_results_file(tmp_path: Path):
    f = tmp_path / "x.fthypt"
    assert P.progress_from_results(f, 10) is None          # súbor ešte nie je
    f.write_text('{"a":1}\n{"a":2}\n\n{"a":3}\n', encoding="utf-8")
    assert P.progress_from_results(f, 10) == pytest.approx(0.3)
    assert P.progress_from_results(f, 2) == 1.0
    assert P.progress_from_results(f, None) is None
    assert P.progress_from_results(None, 10) is None


def test_capacity_rules():
    agent = {"name": "a", "cores": 8, "slots": 8, "accept": True, "online": True, "load": {}}
    assert P.fits(agent, 1, []) and P.fits(agent, P.ALL, [])
    beh = {"cores": 1, "eta_seconds": 100}
    assert P.fits(agent, 1, [beh]) and P.fits(agent, 7, [beh]) and not P.fits(agent, 8, [beh])
    assert not P.fits(agent, P.ALL, [beh])
    assert P.eta_free(agent, P.ALL, [beh]) == 100
    hyper = {"cores": P.ALL, "eta_seconds": 600}
    assert not P.fits(agent, 1, [hyper])
    assert P.eta_free(agent, 1, [hyper]) == 600
    # lokálna fronta testera zaberá sloty rovnako
    zatazeny = {**agent, "load": {"running": 7, "queued": 0, "eta_seconds": 50}}
    assert P.fits(zatazeny, 1, []) and not P.fits(zatazeny, 2, [])
    assert P.eta_free(zatazeny, 2, []) == 50
    assert P.eta_free({**agent, "accept": False}, 1, []) is None
    assert P.eta_free({**agent, "online": False}, 1, []) is None
    # tri behy po 1 jadre, chcem 2: po prvom dobehnutom je voľných 2 (5 slotov)
    maly = {**agent, "slots": 5}
    behy = [{"cores": 1, "eta_seconds": t} for t in (30, 10, 20)]
    behy += [{"cores": 1, "eta_seconds": 40}]
    assert P.eta_free(maly, 2, behy) == 10


# --------------------------------------------------------------------------- #
# transfer
# --------------------------------------------------------------------------- #


def test_pack_unpack_roundtrip(tmp_path: Path):
    src, dst = RunStore(tmp_path / "a"), RunStore(tmp_path / "b")
    src.save(_rec("20260901-000001-aaaaaa"), trades=[{"x": 1}], log="log")
    src.save_extra("20260901-000001-aaaaaa", "epochs.json", [{"epoch": 1}])
    src.save(_rec("20260901-000002-bbbbbb"))
    data = pack_runs(src.root, ["20260901-000001-aaaaaa", "20260901-000002-bbbbbb", "neexistuje"])
    ids = unpack_runs(data, dst.root)
    assert ids == ["20260901-000001-aaaaaa", "20260901-000002-bbbbbb"]
    assert dst.get("20260901-000001-aaaaaa")["result"]["duration_s"] == 30.0
    assert dst.trades("20260901-000001-aaaaaa") == [{"x": 1}]
    assert dst.extra("20260901-000001-aaaaaa", "epochs.json") == [{"epoch": 1}]
    assert dst.log("20260901-000001-aaaaaa") == "log"


def test_pack_unpack_batch_points(tmp_path: Path):
    """Bod mriežky nie je v histórii, len v `sweeps/` — zip ho musí niesť aj tak a u
    zadávateľa skončí v jeho `sweeps/` aj s poliami navyše (interval víťaza, koniec logu)."""
    src, dst = RunStore(tmp_path / "a"), RunStore(tmp_path / "b")
    bod = {**_rec("20260901-000003-cccccc", settings={**BT, "sweep": {"id": "g1", "signature": "x" * 50,
                                                                        "index": 2}}),
           "created": "2026-09-01T00:00:03+00:00"}
    src.batches.add_point(bod, {"break_even_ci": {"lo": 1.0, "hi": 2.0}})
    src.save(_rec("20260901-000001-aaaaaa"))
    data = pack_runs(src.root, ["20260901-000001-aaaaaa", "20260901-000003-cccccc"], src.batches)
    # bez skladu celkov (staré volanie) sa body preskočia, behy rozbalia
    assert unpack_runs(data, tmp_path / "c") == ["20260901-000001-aaaaaa"]
    assert unpack_runs(data, dst.root, dst.batches) == ["20260901-000001-aaaaaa", "20260901-000003-cccccc"]
    assert dst.get("20260901-000003-cccccc") is None                     # do histórie nie
    got = dst.find("20260901-000003-cccccc")
    assert got["batch"] == {"kind": "sweep", "id": "g1"} and got["settings"]["sweep"]["index"] == 2
    assert got["result"] == {"duration_s": 30.0, "trades": 5}
    assert got["break_even_ci"] == {"lo": 1.0, "hi": 2.0}
    assert [r["id"] for r in dst.tagged("sweep", "g1")] == ["20260901-000003-cccccc"]


def test_unpack_ignores_foreign_paths(tmp_path: Path):
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("../../evil.txt", "x")
        z.writestr("nie-id/run.json", "{}")
        z.writestr("points/nie-id.json", "{}")
        z.writestr("points/20260901-000002-bbbbbb.json", json.dumps(_rec("20260901-000009-ffffff")))
        z.writestr("20260901-000001-aaaaaa/run.json", json.dumps(_rec("20260901-000001-aaaaaa")))
    assert unpack_runs(buf.getvalue(), tmp_path, RunStore(tmp_path).batches) == ["20260901-000001-aaaaaa"]
    assert not (tmp_path.parent / "evil.txt").exists()


# --------------------------------------------------------------------------- #
# hub (stav)
# --------------------------------------------------------------------------- #


class Clock:
    def __init__(self, t: float = 1_000.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def hub(tmp_path: Path):
    clock = Clock()
    return HubState(tmp_path / "hub", token="tajne", clock=clock), clock


def _reg(state: HubState, name="srv", cores=8, slots=8, accept=True, instance="i1"):
    return state.register(name, instance=instance, cores=cores, slots=slots, accept=accept)


def test_register_static_names(hub):
    state, _ = hub
    a = _reg(state)
    assert a["online"] and a["slots"] == 8
    # ten istý proces sa smie zaregistrovať znova (reštart spojenia)
    _reg(state, instance="i1")
    # iný proces s tým istým menom nie, kým prvý žije
    with pytest.raises(NameTaken):
        _reg(state, instance="i2")
    with pytest.raises(ValueError):
        _reg(state, name="  ")


def test_submit_assigns_or_refuses(hub):
    state, _ = hub
    with pytest.raises(NoCapacity) as exc:
        state.submit(kind="backtest", payload=_payload(), submitter="lap")
    assert exc.value.eta_start is None  # nikto online

    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    assert job["status"] == "assigned" and job["agent"] == "srv" and job["cores"] == 1
    assert job["summary"]["pair"] == "BTC/USDT:USDT" and "payload" not in job
    # hyperopt chce celý stroj, na ktorom už niečo beží -> odmietnutie s odhadom
    with pytest.raises(NoCapacity) as exc:
        state.submit(kind="hyperopt", payload=_payload(HO), submitter="lap", estimate_seconds=100)
    assert exc.value.eta_start == pytest.approx(P.DEFAULT_ETA_SECONDS)  # o bežiacom nič nevieme
    # s frontou sa zaradí…
    q = state.submit(kind="hyperopt", payload=_payload(HO), submitter="lap", queue=True)
    assert q["status"] == "queued"
    # …ale nie, keď by čakanie presiahlo strop
    with pytest.raises(NoCapacity):
        state.submit(kind="hyperopt", payload=_payload(HO), submitter="lap", queue=True, max_wait_seconds=10)
    with pytest.raises(ValueError):
        state.submit(kind="foo", payload=_payload(), submitter="lap")


def test_heartbeat_delivers_progress_result_and_finished(hub):
    state, clock = hub
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    # pridelený výpočet príde v heartbeate počítajúceho agenta
    odp = state.heartbeat("srv", {"instance": "i1", "load": {}, "jobs": []})
    assert [j["id"] for j in odp["assign"]] == [job["id"]]
    assert odp["assign"][0]["payload"]["params"] == {"rrRatio": 3.0}
    # agent hlási postup -> running, ETA sa prenesie do kapacity
    odp = state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running", "progress": 0.5,
                                            "eta_seconds": 40, "run_id": "20260901-000001-aaaaaa"}]})
    assert odp["assign"] == []
    j = state.job(job["id"])
    assert j["status"] == "running" and j["progress"] == 0.5 and j["run_id"] == "20260901-000001-aaaaaa"
    assert state.capacity(P.ALL)["eta_start_seconds"] == 40
    assert state.capacity(1)["free"] == ["srv"]
    # výsledok: zip + run_ids
    r = state.result(job["id"], b"PK-zip", status="done", run_ids=["20260901-000001-aaaaaa"], agent="srv")
    assert r["status"] == "done" and r["has_result"] and r["run_ids"] == ["20260901-000001-aaaaaa"]
    assert state.result_path(job["id"]).read_bytes() == b"PK-zip"
    # cudzí agent výsledok odovzdať nesmie
    with pytest.raises(PermissionError):
        state.result(job["id"], b"", status="done", agent="iny")
    # zadávateľ ho dostane vo svojom heartbeate, kým nepotvrdí
    _reg(state, name="lap", instance="i9")
    odp = state.heartbeat("lap", {"jobs": []})
    assert [j["id"] for j in odp["finished"]] == [job["id"]]
    state.ack(job["id"])
    assert not state.result_path(job["id"]).exists()
    assert state.heartbeat("lap", {"jobs": []})["finished"] == []


def test_agent_stats_count_done_runs_and_average_times(hub, tmp_path: Path):
    state, clock = hub
    _reg(state)

    def spocitaj(kind, payload, sekundy, status="done"):
        _reg(state)  # posun hodín by inak agenta odhlásil
        job = state.submit(kind=kind, payload=payload, submitter="lap", queue=True)
        state.heartbeat("srv", {"instance": "i1", "jobs": [{"id": job["id"], "status": "running"}]})
        clock.t += sekundy
        state.result(job["id"], b"PK" if status == "done" else b"", status=status, agent="srv")
        return job

    spocitaj("backtest", _payload(), 30)
    spocitaj("backtest", _payload(), 50)
    spocitaj("backtest", _payload(), 10, status="failed")
    clock.t += 2 * 86400  # predošlé sú už mimo posledného dňa
    spocitaj("hyperopt", _payload(HO), 600)
    spocitaj("backtest", _payload(), 20)
    st = state.overview()["agents"][0]["stats"]
    assert st["backtest"] == {"done": 3, "failed": 1, "avg_seconds": pytest.approx(100 / 3),
                              "day_done": 1, "day_avg_seconds": pytest.approx(20)}
    assert st["hyperopt"]["done"] == 1 and st["hyperopt"]["avg_seconds"] == pytest.approx(600)
    assert st["done"] == 4 and st["day_done"] == 2
    # štatistika prežije reštart hubu a nezapočíta sa druhý raz
    znova = HubState(tmp_path / "hub", token="tajne", clock=clock)
    assert znova.overview()["agents"][0]["stats"] == st


def test_overview_queue_eta_from_last_hour_throughput(hub):
    state, clock = hub
    _reg(state)
    assert state.overview()["throughput"]["eta_seconds"] == 0.0  # prázdna fronta
    jobs = [state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True) for _ in range(6)]
    assert state.overview()["throughput"]["eta_seconds"] is None  # zatiaľ nič hotové
    hotove = 0
    for job in jobs:
        if state.job(job["id"])["status"] != "assigned":
            continue
        state.heartbeat("srv", {"instance": "i1", "jobs": [{"id": job["id"], "status": "running"}]})
        clock.t += 600
        state.result(job["id"], b"PK", status="done", agent="srv")
        hotove += 1
        if hotove == 2:
            break
    t = state.overview()["throughput"]
    # 2 hotové za hodinu, 4 zostávajú → ~2 h
    assert t["per_hour"] == pytest.approx(2) and t["left"] == 4 and t["eta_seconds"] == pytest.approx(7200)


def test_plan_from_job_fields_counts_done_and_eta(hub):
    """Plán ide len cez voliteľné polia zadania: spolu / hotových z nahláseného a z hubu, odhad."""
    state, clock = hub
    _reg(state)
    jobs = [state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True,
                         plan_total=10, plan_done=3)]
    jobs += [state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
             for _ in range(2)]                        # ďalšie už bez polí: patria do plánu
    p = state.overview()["plans"][0]
    assert (p["submitter"], p["total"], p["done"], p["left"], p["submitted"]) == ("lap", 10, 3, 7, 3)
    for job in jobs:                                   # tri hotové na hube za 30 min
        if state.job(job["id"])["status"] != "assigned":
            continue
        state.heartbeat("srv", {"instance": "i1", "jobs": [{"id": job["id"], "status": "running"}]})
        clock.t += 600
        state.result(job["id"], b"PK", status="done", agent="srv")
    p = state.overview()["plans"][0]
    hotove = p["done_hub"]
    assert hotove >= 1 and p["done"] == max(3, hotove) and p["rate_from"] == "plan"
    assert p["eta_seconds"] == pytest.approx(p["left"] * 3600 / p["per_hour"])
    # nahlásené hotových sa dá zvýšiť ďalším zadaním (aj mimo hubu)
    _reg(state)  # posun hodín by inak agenta odhlásil
    state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True, plan_done=10)
    p = state.overview()["plans"][0]
    assert p["left"] == 0 and p["eta_seconds"] == 0.0
    # plán prežije reštart hubu a hotový po čase zmizne
    znova = HubState(state.root, token="tajne", clock=clock)
    assert znova.overview()["plans"][0]["submitter"] == "lap"
    clock.t += 3 * 86400
    assert znova.list_plans() == []


def test_plan_with_failed_jobs_finishes_and_next_total_starts_new(hub):
    """Zlyhaný výpočet zvyšok plánu zníži; plán sa skončí a nové `plan_total` (opakovanie chýb) začne nový plán."""
    state, clock = hub
    _reg(state)
    jobs = [state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True, plan_total=2)]
    jobs.append(state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True))
    for job, status in zip(jobs, ("done", "failed")):
        state.heartbeat("srv", {"instance": "i1", "jobs": []})       # pridelí čakajúci výpočet
        assert state.job(job["id"])["status"] == "assigned"
        state.heartbeat("srv", {"instance": "i1", "jobs": [{"id": job["id"], "status": "running"}]})
        clock.t += 60
        state.result(job["id"], b"PK", status=status, agent="srv")
    p = state.overview()["plans"][0]
    assert (p["done"], p["failed"], p["left"], p["eta_seconds"]) == (1, 1, 0, 0.0)
    _reg(state)
    state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True, plan_total=1)
    p = state.overview()["plans"][0]
    assert (p["total"], p["done"], p["failed"], p["left"], p["submitted"]) == (1, 0, 0, 1, 1)
    # neskorý hotový výsledok výpočtu starého plánu (oživený po strate agenta) do nového plánu nejde
    stary = state.jobs[jobs[1]["id"]]
    state._plan_finished(stary, "done")
    p = state.overview()["plans"][0]
    assert (p["done"], p["failed"], p["left"]) == (0, 0, 1)


def test_plan_fields_go_through_http_submit(hub_api):
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    _reg(state)
    client = HubClient(FakeHttp(c, "tajne"), "lap")
    job = client.submit("backtest", _payload(), queue=True, plan_total=50, plan_done=5)
    assert state.job(job["id"])["plan"] is True
    p = c.get("/api/plans", headers={"Authorization": "Bearer tajne"}).json()[0]
    assert (p["total"], p["done"], p["left"]) == (50, 5, 45)


def test_job_without_plan_fields_makes_no_plan(hub):
    """Pár behov bez polí plánu = žiadny plán."""
    state, _ = hub
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    assert state.overview()["plans"] == [] and state.job(job["id"])["plan"] is False


def test_overview_shows_hub_version_and_pending_update(tmp_path: Path):
    from tester.hub.update import Updater

    state = HubState(tmp_path / "hub", token="tajne", clock=Clock(), version="aaa1111")
    o = state.overview()
    assert o["version"] == "aaa1111" and o["update"] is None
    verzie = ["aaa1111"]
    state.updater = Updater(state, interval=60, pull=lambda: {"ok": True}, version=lambda: verzie[-1],
                            quit=lambda: None)
    _reg(state)
    state.submit(kind="backtest", payload=_payload(), submitter="lap")
    verzie.append("bbb2222")
    assert state.updater.tick() is False  # počíta sa, reštart čaká
    u = state.overview()["update"]
    assert u["version"] == "aaa1111" and u["pending"] == "bbb2222" and u["waiting_for"] == 1


def test_agent_stats_seeded_from_jobs_of_older_hub(hub, tmp_path: Path):
    state, clock = hub
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.heartbeat("srv", {"instance": "i1", "jobs": [{"id": job["id"], "status": "running"}]})
    clock.t += 40
    state.result(job["id"], b"PK", status="done", agent="srv")
    # hub zo staršieho kódu štatistiku neviedol
    state.agents["srv"].pop("stats")
    state.jobs[job["id"]].pop("stats_counted")
    state._save()
    st = HubState(tmp_path / "hub", token="tajne", clock=clock).overview()["agents"][0]["stats"]
    assert st["backtest"]["done"] == 1 and st["backtest"]["avg_seconds"] == pytest.approx(40)


def test_cancel_from_submitter_reaches_computing_agent(hub):
    state, _ = hub
    _reg(state)
    _reg(state, name="lap", instance="i9", accept=False)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running"}]})
    c = state.cancel(job["id"], by="lap")
    assert c["status"] == "cancelling"
    # počítajúci agent dostane rušenie v heartbeate…
    odp = state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running"}]})
    assert odp["cancel"] == [job["id"]]
    # …a keď beh zabije, výpočet je zrušený a zadávateľ sa to dozvie
    state.result(job["id"], b"", status="failed", error="killed", agent="srv")
    assert state.job(job["id"])["status"] == "cancelled"
    fin = state.heartbeat("lap", {"jobs": []})["finished"]
    assert fin[0]["id"] == job["id"] and fin[0]["status"] == "cancelled" and "lap" in fin[0]["error"]
    # vo fronte sa ruší hneď
    state.heartbeat("srv", {"jobs": [], "load": {"running": 1}})
    q = state.submit(kind="hyperopt", payload=_payload(HO), submitter="lap", queue=True)
    assert state.job(q["id"])["status"] == "queued"
    assert state.cancel(q["id"])["status"] == "cancelled"


def test_offline_agent_requeues_or_fails(hub):
    state, clock = hub
    _reg(state)
    a = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    b = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.heartbeat("srv", {"jobs": [{"id": a["id"], "status": "running"},
                                      {"id": b["id"], "status": "running"}]})
    clock.t += state.agent_timeout + 1
    cap = state.capacity(1)
    assert cap["online"] == 0
    assert state.job(a["id"])["status"] == "queued"      # frontu dovolil -> skúsi sa znova
    assert state.job(b["id"])["status"] == "failed"      # nedovolil -> chyba
    assert "odml" in state.job(b["id"])["error"]
    # keď sa agent vráti, čakajúci výpočet dostane znova
    odp = state.heartbeat("srv", {"jobs": []})
    assert [j["id"] for j in odp["assign"]] == [a["id"]]
    assert state.job(a["id"])["attempts"] == 2


def test_lost_running_job_after_missed_reports(hub):
    state, _ = hub
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running"}]})
    for _ in range(3):
        state.heartbeat("srv", {"jobs": []})
    assert state.job(job["id"])["status"] == "failed"


def test_exclusive_and_parallel_slots(hub):
    state, _ = hub
    _reg(state, slots=4)
    behy = [state.submit(kind="backtest", payload=_payload(), submitter="lap") for _ in range(4)]
    assert all(j["status"] == "assigned" for j in behy)
    with pytest.raises(NoCapacity):
        state.submit(kind="backtest", payload=_payload(), submitter="lap")
    for j in behy:
        state.result(j["id"], b"", status="done", agent="srv")
    h = state.submit(kind="hyperopt", payload=_payload(HO), submitter="lap")
    assert h["status"] == "assigned" and h["cores"] == P.ALL
    with pytest.raises(NoCapacity):  # vedľa hyperoptu nič
        state.submit(kind="backtest", payload=_payload(), submitter="lap")
    # rozloženie: druhý agent s väčšou rezervou dostane ďalší výpočet
    _reg(state, name="srv2", slots=2, instance="i2")
    j = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    assert j["agent"] == "srv2"


def _updater(state, clock, verzie, **kw):
    from tester.hub.update import Updater

    koniec = []
    u = Updater(state, interval=60, clock=lambda: clock.t, pull=lambda: {"ok": True},
                version=lambda: verzie[-1], quit=lambda: koniec.append(True), **kw)
    return u, koniec


def test_sparse_rules_pick_code_and_drop_ballast(tmp_path: Path):
    """Chudý klon: kód a zvolený archív ostanú, cudzia história behov a zvyšok archívu nie."""
    import shutil
    import subprocess

    from tester.hub import sparse

    if not shutil.which("git"):
        pytest.skip("bez gitu")
    repo = tmp_path / "klon"
    subory = ["tradebot/core/paths.py", "tester/hub/agent.py", "tester/profiles/moj.json",
              "docs/HUB.md", "data/archive/tester/binance/futures/BTC-1m-2025.feather",
              "data/archive/tester/dukascopy/futures/NAS100-1m-2025.feather",
              "tester/runs/20260920-1/run.json", "tester/analytics/a.json", "tester/sweeps/s.json"]
    for rel in subory:
        f = repo / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x", encoding="utf-8")
    g = lambda *a: subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True)  # noqa: E731
    g("init", "-q", "-b", "main")
    g("add", "-A")
    g("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x")

    r = sparse.apply(sparse.build_rules(["binance"], history=False), filter_blobs=False,
                     repo=str(repo))
    assert r["ok"], r["output"]
    zostalo = {rel for rel in subory if (repo / rel).exists()}
    assert zostalo == {"tradebot/core/paths.py", "tester/hub/agent.py", "tester/profiles/moj.json",
                       "docs/HUB.md", "data/archive/tester/binance/futures/BTC-1m-2025.feather"}
    assert sparse.show(repo=str(repo))["on"]

    # celý archív, ale bez cudzích behov
    sparse.apply(sparse.build_rules(None, history=False), filter_blobs=False, repo=str(repo))
    assert (repo / "data/archive/tester/dukascopy/futures/NAS100-1m-2025.feather").exists()
    assert not (repo / "tester/runs/20260920-1/run.json").exists()

    # a späť celý strom
    assert sparse.off(repo=str(repo))["ok"]
    assert (repo / "tester/runs/20260920-1/run.json").exists()
    assert not sparse.show(repo=str(repo))["on"]


def test_hub_entrypoint_uses_the_same_rules():
    """Entrypoint berie pravidlá zo stiahnutého commitu (`sparse.hub_rules_at`) a nastaví ich pred resetom;
    záložný zoznam sa s `HUB_RULES` nesmie rozísť."""
    from tradebot.core.paths import REPO

    from tester.hub import sparse

    text = (REPO / "docker" / "hub-entrypoint.sh").read_text(encoding="utf-8")
    assert 'hub_rules_at("FETCH_HEAD"' in text
    stiahni = text.split("stiahni() {")[1]
    assert stiahni.index("fetch -q") < stiahni.index("nastav_vyber") < stiahni.index("reset -q --hard")
    zo_skriptu = text.split("cat <<'PRAVIDLA'")[1].split("PRAVIDLA")[0].strip().splitlines()
    assert [r.strip() for r in zo_skriptu] == list(sparse.HUB_RULES)


def test_sparse_build_rules():
    from tester.hub import sparse

    assert sparse.build_rules() == ["/*"]                       # nič sa nevyradí
    assert sparse.build_rules([]) == ["/*", "!/data/archive/**"]
    assert sparse.build_rules(["binance", " dukascopy "]) == [
        "/*", "!/data/archive/**", "/data/archive/tester/binance/**",
        "/data/archive/tester/dukascopy/**"]
    bez = sparse.build_rules(None, history=False)
    assert bez[0] == "/*" and "!/tester/runs/**" in bez and "!/tester/sweeps/**" in bez


def test_updater_restarts_hub_only_when_nothing_is_computing(hub):
    """Samoaktualizácia: nový kód počká, kým dobehnú bežiace výpočty — z fronty už nič
    nové nepridelí (inak by sa pri plnej fronte nereštartoval nikdy) — a až potom proces skončí."""
    state, clock = hub
    verzie = ["aaa111"]
    u, koniec = _updater(state, clock, verzie)
    state.updater = u
    assert u.start_version == "aaa111"
    assert u.tick() is False and u.pending is None      # kód sa nezmenil, nič sa nedeje

    _reg(state, cores=1, slots=1)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    caka = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running"}]})
    verzie.append("bbb222")
    assert u.tick() is False and u.pending == "bbb222" and not koniec
    assert u.busy() == [job["id"]]                      # fronta reštart prežije, tá nedrží
    assert state.job(caka["id"])["status"] == "queued"
    assert u.public()["waiting_for"] == 1

    assert state.draining
    # kým čaká na reštart, nové výpočty idú len do fronty
    with pytest.raises(NoCapacity, match="reštartuje"):
        state.submit(kind="backtest", payload=_payload(), submitter="lap")

    state.result(job["id"], b"", status="done", agent="srv")
    assert state.job(caka["id"])["status"] == "queued"     # fronta počká na nový kód
    assert u.tick() is True and koniec == [True]
    # hub na novom kóde ju rozdelí
    znova = HubState(state.root, token="tajne", clock=clock)
    _reg(znova, cores=1, slots=1, instance="i2")
    assert znova.job(caka["id"])["status"] == "assigned"


def test_updater_gives_up_waiting_after_max_wait(hub):
    state, clock = hub
    verzie = ["aaa111"]
    u, koniec = _updater(state, clock, verzie, max_wait=600)
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running"}]})
    verzie.append("bbb222")
    assert u.tick() is False
    clock.t += 300
    assert u.tick() is False and not koniec              # ešte sa čaká
    clock.t += 301
    assert u.tick() is True and koniec == [True]
    assert state.job(job["id"])["status"] == "running"   # beh ostáva, dopočíta ho agent


def test_updater_survives_failed_fetch(hub):
    from tester.hub.update import Updater

    state, clock = hub
    u = Updater(state, interval=60, clock=lambda: clock.t, version=lambda: "aaa111",
                pull=lambda: {"ok": False, "output": "siet nejde"}, quit=lambda: None)
    assert u.tick() is False and u.last_error == "siet nejde" and u.pending is None


def test_updater_from_env(monkeypatch, hub):
    from tester.hub.update import from_env

    state, _ = hub
    assert from_env(state) is None
    monkeypatch.setenv("TRADEBOT_HUB_UPDATE", "5")
    monkeypatch.setenv("TRADEBOT_HUB_UPDATE_MAX_WAIT", "30")
    monkeypatch.setenv("TRADEBOT_HUB_BRANCH", "main")
    u = from_env(state)
    assert u.interval == 300 and u.max_wait == 1800 and u.branch == "main"
    monkeypatch.setenv("TRADEBOT_HUB_UPDATE", "0")
    assert from_env(state) is None


def test_forget_agent(hub):
    """Premenovaný agent visí na hube ako offline — dá sa vyhodiť aj s tokenom."""
    state, clock = hub
    _reg(state, name="stare-meno")
    state.add_token("stare-meno")
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    state.heartbeat("stare-meno", {"jobs": [{"id": job["id"], "status": "running"}]})

    # online agenta nie (o chvíľu by sa prihlásil späť)
    with pytest.raises(ValueError, match="online"):
        state.forget("stare-meno")
    with pytest.raises(KeyError):
        state.forget("take-tam-nie-je")

    clock.t += state.agent_timeout + 1                 # odmlčal sa: beh ide späť do fronty
    r = state.forget("stare-meno", with_token=True, by="hub")
    assert r["jobs"] == [] and r["token"] and r["token_removed"]
    assert "stare-meno" not in state.agents and "stare-meno" not in state.tokens
    assert state.overview()["agents"] == [] and state.job(job["id"])["status"] == "queued"
    assert [e["event"] for e in state.events(limit=2)] == ["token_removed", "agent_removed"]
    # a po reštarte hubu je preč aj zo súboru
    assert "stare-meno" not in HubState(state.root, clock=clock).agents

    # bežiaci sa dá vyhodiť len nasilu; jeho výpočet bez fronty zlyhá
    _reg(state, name="nove-meno")
    b = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.heartbeat("nove-meno", {"jobs": [{"id": b["id"], "status": "running"}]})
    r = state.forget("nove-meno", force=True)
    assert set(r["jobs"]) == {job["id"], b["id"]} and not r["token"]
    assert state.job(b["id"])["status"] == "failed" and "odstránený" in state.job(b["id"])["error"]
    assert state.job(job["id"])["status"] == "queued"   # ten s frontou počká na iného agenta


def test_forget_agent_api_is_for_admin_only(tmp_path: Path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub.server import create_hub_app

    state = HubState(tmp_path / "hub", token="hlavny", clock=Clock())
    t_srv = state.add_token("srv")
    c = TestClient(create_hub_app(state))
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    c.post("/api/agents/register", headers=H(t_srv),
           json={"name": "srv", "instance": "i1", "cores": 4, "slots": 4, "accept": True, "send": True})

    assert c.delete("/api/agents/srv", headers=H(t_srv)).status_code == 403
    assert c.delete("/api/agents/niekto", headers=H("hlavny")).status_code == 404
    assert c.delete("/api/agents/srv", headers=H("hlavny")).status_code == 409   # je online
    r = c.delete("/api/agents/srv?force=true&token=true", headers=H("hlavny"))
    assert r.status_code == 200 and r.json()["token_removed"]
    assert "srv" not in state.agents and state.identity(t_srv) is None


def test_state_survives_restart(tmp_path: Path):
    clock = Clock()
    state = HubState(tmp_path / "hub", clock=clock)
    _reg(state)
    q = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    state.heartbeat("srv", {"jobs": [], "load": {"running": 8}})
    q2 = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    assert state.job(q2["id"])["status"] == "queued"
    znovu = HubState(tmp_path / "hub", clock=clock)
    assert znovu.job(q2["id"])["status"] == "queued"
    assert znovu.job(q["id"])["status"] == "assigned"
    assert not znovu.agents["srv"]["online"]  # kým sa neohlási
    assert znovu.job(q2["id"], with_payload=True)["payload"]["params"] == {"rrRatio": 3.0}


# --------------------------------------------------------------------------- #
# hub (API) + agent
# --------------------------------------------------------------------------- #


class FakeHttp:
    """`HubHttp` nad TestClientom — agent a klient nepoznajú rozdiel.

    `down = True` simuluje výpadok hubu: každé volanie skončí ako spadnuté spojenie."""

    def __init__(self, client, token: str) -> None:
        self.c = client
        self.h = {"Authorization": f"Bearer {token}"}
        self.timeout = 30
        self.down = False

    def _live(self):
        if self.down:
            raise OSError("hub je mimo")

    def _raise(self, r):
        from tester.hub.client import HubError, NoCapacityError

        if r.status_code >= 400:
            detail = r.json().get("detail") if "json" in r.headers.get("content-type", "") else r.text
            raise (NoCapacityError if r.status_code == 409 else HubError)(r.status_code, detail)

    def get(self, path):
        self._live()
        r = self.c.get(path, headers=self.h); self._raise(r); return r.json()

    def get_bytes(self, path):
        self._live()
        r = self.c.get(path, headers=self.h); self._raise(r); return r.content

    def post(self, path, body=None):
        self._live()
        r = self.c.post(path, json=body or {}, headers=self.h); self._raise(r); return r.json()

    def post_bytes(self, path, data):
        self._live()
        r = self.c.post(path, content=data, headers={**self.h, "Content-Type": "application/zip"})
        self._raise(r); return r.json()

    def delete(self, path):
        self._live()
        r = self.c.delete(path, headers=self.h); self._raise(r); return r.json()


@dataclass
class FakeJob:
    id: str
    params: dict
    settings: dict
    note: str = ""
    user: str = ""
    status: str = "queued"
    started: str | None = None
    log_lines: list = field(default_factory=list)
    cancel_requested: bool = False
    created: str = "2026-09-12T09:59:00+00:00"
    finished: str | None = None
    error: str | None = None

    def public(self):
        return {"id": self.id, "status": self.status, "settings": self.settings, "started": self.started}


class FakeRunner:
    """Runner, ktorému test hovorí, kedy beh dobehne."""

    def __init__(self, store: RunStore) -> None:
        self.store = store
        self.jobs: dict[str, FakeJob] = {}
        self.n = 0

    def submit(self, params, settings, note="", user="", trusted_hub=False):
        self.n += 1
        if params.get("rrRatio") == "zle":
            raise ValueError("neplatny config")
        j = FakeJob(id=f"20260901-00000{self.n}-{'a' * 6}", params=params, settings=settings, note=note, user=user)
        self.jobs[j.id] = j
        return j

    def job(self, run_id):
        return self.jobs.get(run_id)

    def snapshot(self):
        return [j.public() for j in self.jobs.values() if j.status in ("queued", "running")]

    def cancel(self, run_id):
        j = self.jobs.get(run_id)
        if j:
            j.cancel_requested = True
            self.finish(run_id, "failed")
        return bool(j)

    def start_run(self, run_id, started="2026-09-12T10:00:00+00:00"):
        self.jobs[run_id].status, self.jobs[run_id].started = "running", started

    def finish(self, run_id, status="done"):
        """Uloží výsledok tak ako skutočný runner (`BacktestRunner._persist`): obyčajný beh
        do histórie, bod celku (mriežka, matica, overenie víťaza) len do `sweeps/`."""
        from tester.webapp.runner import BacktestRunner

        j = self.jobs[run_id]
        j.status = status
        j.finished = "2026-09-12T10:00:30+00:00"
        j.error = "zrusene" if status == "failed" else None
        BacktestRunner._persist(self, j, ({"duration_s": 30.0, "trades": 5}, [], None), 30.0)


@pytest.fixture
def hub_api(tmp_path: Path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub.server import create_hub_app

    clock = Clock()
    state = HubState(tmp_path / "hub", token="tajne", clock=clock)
    return TestClient(create_hub_app(state)), state, clock


def test_api_requires_token(hub_api):
    c, state, _ = hub_api
    assert c.get("/api/health").status_code == 200
    assert c.get("/api/status").status_code == 401
    assert c.get("/api/status", headers={"Authorization": "Bearer zle"}).status_code == 401
    assert c.get("/api/status", headers={"X-Hub-Token": "tajne"}).status_code == 200


def _agent(name, tmp_path, http, runner=None, accept=True, send=True, clock=None):
    from tester.hub.agent import HubAgent

    store = RunStore(tmp_path / name / "runs")
    cfg = AgentConfig(name=name, hub_url="http://hub", token="tajne", accept=accept, send=send, max_parallel=4)
    r = runner or FakeRunner(store)
    a = HubAgent(cfg, r, store, http=http, state_path=tmp_path / name / "state.json", clock=clock or Clock())
    return a, r, store


def test_agent_plugins_reach_hub_status_over_http(hub_api, tmp_path: Path):
    """Pluginy agenta idú cez skutočný endpoint heartbeatu (model `HeartbeatRequest` ich nesmie zahodiť)
    až do `/api/status` — karta Hub z nich robí čipy."""
    c, state, _ = hub_api
    srv, _, _ = _agent("srv", tmp_path, FakeHttp(c, "tajne"))

    class _Host:
        def brief(self):
            return {"telegram": {"title": "Telegram", "running": True, "error": ""}}

        def overrides(self):
            return []

        def desired(self, desired, now):
            pass

        def stop(self):
            pass

    srv._plugins = _Host()
    srv.start_version = "abc1234"
    srv.tick()
    st = c.get("/api/status", headers={"X-Hub-Token": "tajne"}).json()
    pl = next(a for a in st["agents"] if a["name"] == "srv")["plugins"]
    assert pl["version"] == "abc1234" and pl["items"]["telegram"]["running"] is True
    srv._plugins = None   # agent bez pluginov → hub ich zabudne
    srv.tick()
    st = c.get("/api/status", headers={"X-Hub-Token": "tajne"}).json()
    assert next(a for a in st["agents"] if a["name"] == "srv")["plugins"] is None


def test_agent_end_to_end(hub_api, tmp_path: Path):
    """Zadanie → pridelenie → postup → zip → vyzdvihnutie zadávateľom → ack."""
    from tester.hub.client import HubClient

    c, state, clock = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, srv_store = _agent("srv", tmp_path, http)
    lap, _, lap_store = _agent("lap", tmp_path, http, accept=False)
    srv.tick(); lap.tick()
    assert state.agents["srv"]["slots"] == srv.slots <= 4 and not state.agents["lap"]["accept"]

    # zadávateľ (CLI cez klienta) sa spýta a pošle
    client = HubClient(http, "lap")
    assert client.capacity(1)["free"] == ["srv"]
    job = client.submit("backtest", _payload(), estimate_seconds=30)
    lap.note_sent(job, "test")
    assert job["status"] == "assigned" and job["agent"] == "srv"
    assert load_state(tmp_path / "lap" / "state.json").sent[job["id"]]["kind"] == "backtest"

    # počítajúci agent si ho vezme do runnera
    srv.tick()
    assert len(runner.jobs) == 1
    run_id = next(iter(runner.jobs))
    assert srv.state.computing[job["id"]]["run_id"] == run_id
    assert load_state(tmp_path / "srv" / "state.json").computing[job["id"]]["run_id"] == run_id
    # druhý heartbeat ho nepridá znova
    srv.tick()
    assert len(runner.jobs) == 1

    # beží: hlási sa postup a zvyšok z odhadu
    runner.start_run(run_id, started="2026-09-12T10:00:00+00:00")
    from datetime import datetime, timezone
    srv.clock.t = datetime(2026, 9, 12, 10, 0, 10, tzinfo=timezone.utc).timestamp()  # 10 s po štarte
    srv.tick()
    j = state.job(job["id"])
    assert j["status"] == "running" and j["run_id"] == run_id and j["eta_seconds"] is not None
    assert j["elapsed_seconds"] == pytest.approx(10.0, abs=1.0)

    # dobehne: backtest sa odovzdá hneď prvým tickom (na overovacie behy čaká len hyperopt)
    runner.finish(run_id, "done")
    srv.tick()
    j = state.job(job["id"])
    assert j["status"] == "done" and j["has_result"] and j["run_ids"] == [run_id]
    assert job["id"] not in srv.state.computing

    # zadávateľ si výsledok vyzdvihne v heartbeate: beh je v jeho histórii, ack zmazal zip
    lap.tick()
    assert lap_store.get(run_id)["status"] == "done"
    assert lap.state.sent[job["id"]]["status"] == "done" and lap.state.sent[job["id"]]["run_ids"] == [run_id]
    assert state.job(job["id"])["collected"] and not state.result_path(job["id"]).exists()
    # klientove collect je idempotentné: zip už nie je, behy nájde lokálne
    assert client.collect(job["id"], lap_store.root) == [run_id]
    # počítajúci agent si cudzí beh po odovzdaní odložil mimo histórie (pull by sa
    # zasekol, keď ho zadávateľ pushne), zadávateľ ho má
    assert srv_store.get(run_id) is None
    assert (tmp_path / "srv" / "hub_delivered" / run_id / "run.json").exists()


def test_delivered_retire_and_purge(tmp_path: Path):
    """Beh ide z histórie (aj z indexu) do `hub_delivered/`, bod celku zo `sweeps/` do
    `points/`; po `days` dňoch od odloženia ich `purge` zmaže."""
    import time

    from tester.hub import delivered

    store = RunStore(tmp_path / "runs")
    store.save(_rec("20260901-000001-aaaaaa"))
    store.batches.add_point(_rec("20260901-000002-aaaaaa", {**BT, "sweep": {"id": "g1", "index": 0}}))
    assert store.batches.find("20260901-000002-aaaaaa")
    root = delivered.root_for(store)
    assert root == tmp_path / "hub_delivered"

    out = delivered.retire(store, ["20260901-000001-aaaaaa", "20260901-000002-aaaaaa", "20260901-000003-aaaaaa"])
    assert out == ["20260901-000001-aaaaaa", "20260901-000002-aaaaaa"]
    assert store.get("20260901-000001-aaaaaa") is None and store.all() == []
    assert store.batches.find("20260901-000002-aaaaaa") is None
    assert not store.batches.files()                           # prázdny celok zmizol celý
    assert (root / "20260901-000001-aaaaaa" / "run.json").exists()
    assert json.loads((root / "points" / "20260901-000002-aaaaaa.json").read_text(encoding="utf-8"))["id"]         == "20260901-000002-aaaaaa"

    assert delivered.purge(root, days=14) == 0                 # čerstvo odložené ostáva
    assert delivered.purge(root, days=14, now=time.time() + 15 * 86400) == 2
    assert not (root / "20260901-000001-aaaaaa").exists() and not list((root / "points").iterdir())


def test_delivered_foreign_skips_own_tracked_and_kept(tmp_path: Path, monkeypatch):
    """Po štarte sa odkladajú len cudzie behy, ktoré git nesleduje a ktoré sa už odovzdali."""
    import subprocess

    from tester.hub import delivered

    store = RunStore(tmp_path / "runs")
    hub = lambda submitter: {**BT, "hub": {"job": "j", "submitter": submitter, "agent": "srv"}}
    store.save(_rec("20260901-000001-aaaaaa", hub("lap")))      # cudzí, mimo gitu -> preč
    store.save(_rec("20260901-000002-aaaaaa", hub("lap")))      # cudzí, ale commitnutý
    store.save(_rec("20260901-000003-aaaaaa", hub("srv")))      # vlastný výpočet
    store.save(_rec("20260901-000004-aaaaaa", hub("lap")))      # ešte neodovzdaný
    store.save(_rec("20260901-000005-aaaaaa"))                  # obyčajný beh
    store.batches.add_point(_rec("20260901-000006-aaaaaa", {**hub("lap"), "sweep": {"id": "g1", "index": 0}}))
    git = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    git("add", "runs/20260901-000002-aaaaaa")
    assert sorted(delivered.foreign(store, "srv", keep={"20260901-000004-aaaaaa"})) == [
        "20260901-000001-aaaaaa", "20260901-000006-aaaaaa"]
    # bez gitu sa nevie, čo je commitnuté -> nechá všetko
    monkeypatch.setattr(delivered, "_tracked", lambda path: None)
    assert delivered.foreign(store, "srv") == []


def test_sweep_point_reaches_submitter(hub_api, tmp_path: Path, monkeypatch):
    """Bod mriežky cez hub: agent ho má len v `sweeps/` (nie v histórii), a predsa ho
    zadávateľ dostane — CLI (`_remote_wait`) aj agent jeho webapp (heartbeat)."""
    import argparse

    from tester.hub import client as client_mod, config as hub_config, gitcode
    from tester.hub.client import HubClient
    from tester.webapp import cli

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, srv_store = _agent("srv", tmp_path, http)
    lap, _, lap_store = _agent("lap", tmp_path, http, accept=False)
    srv.tick(); lap.tick()
    client = HubClient(http, "lap")
    bod = {**BT, "sweep": {"id": "g1", "signature": "{}", "index": 0}}
    jobs = [client.submit("backtest", _payload(bod, params={"rrRatio": float(v)}), queue=True)
            for v in (2, 3)]
    srv.tick()
    for run_id in list(runner.jobs):
        runner.finish(run_id, "done")
    assert srv_store.all() == [] and len(srv_store.tagged("sweep", "g1")) == 2
    srv.tick()
    hotove = [state.job(j["id"]) for j in jobs]
    assert all(j["status"] == "done" and j["has_result"] and len(j["run_ids"]) == 1 for j in hotove)

    # CLI zadávateľa: výsledok prvého bodu vyzdvihne a dostane záznam s výsledkom
    monkeypatch.setattr(hub_config, "load", lambda path=None: AgentConfig(name="lap", hub_url="http://hub", token="t"))
    monkeypatch.setattr(client_mod.HubClient, "from_config", classmethod(lambda cls, cfg: client))
    monkeypatch.setattr(gitcode, "version", lambda: None)
    monkeypatch.setattr("tester.webapp.store.RUNS_DIR", lap_store.root)
    args = argparse.Namespace(remote=True, url="http://127.0.0.1:9")
    rec = cli.remote._remote_wait(args, jobs[0]["id"], bod, quiet=True)
    assert rec["id"] == hotove[0]["run_ids"][0] and rec["status"] == "done"
    assert rec["result"]["trades"] == 5 and rec["batch"] == {"kind": "sweep", "id": "g1"}

    # druhý bod si vezme agent webapp zadávateľa v heartbeate
    lap.note_sent(jobs[1], "bod")
    lap.tick()
    assert lap.state.sent[jobs[1]["id"]]["run_ids"] == hotove[1]["run_ids"]
    assert lap_store.all() == []                                         # história ostala čistá
    assert sorted(r["id"] for r in lap_store.tagged("sweep", "g1")) == sorted(
        j["run_ids"][0] for j in hotove)
    # collect je idempotentné aj pre body: zip už nie je, nájde ich v `sweeps/`
    assert client.collect(jobs[1]["id"], lap_store.root) == hotove[1]["run_ids"]


def test_agent_hyperopt_waits_for_verification_runs(hub_api, tmp_path: Path):
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, srv_store = _agent("srv", tmp_path, http)
    srv.tick()
    job = HubClient(http, "lap").submit("hyperopt", _payload(HO))
    assert job["cores"] == P.ALL
    srv.tick()
    run_id = next(iter(runner.jobs))
    runner.start_run(run_id)
    runner.jobs[run_id].log_lines += ["| 25/100 | ...", "| 50/100 | ..."]
    srv.tick()
    assert state.job(job["id"])["progress"] == pytest.approx(0.5)
    # hyperopt dobehol a zaradil overovací beh — kým ten žije, výsledok sa neodovzdá
    # a hub vidí postup pod 100 % so zvyškom podľa overovacieho behu
    runner.finish(run_id, "done")
    over = runner.submit({"rrRatio": 4.0}, {**BT, "hyperopt_run": {"id": run_id, "tuned": False}})
    for _ in range(3):
        srv.tick()
    j = state.job(job["id"])
    assert j["status"] == "running" and j["progress"] == pytest.approx(0.8) and j["eta_seconds"] > 0
    runner.finish(over.id, "done")
    srv.tick(); srv.tick()
    j = state.job(job["id"])
    assert j["status"] == "done" and sorted(j["run_ids"]) == sorted([run_id, over.id])
    # v zipe sú oba: hyperopt ako beh histórie, overenie víťaza ako bod celku do `sweeps/`
    lap = RunStore(tmp_path / "lap-runs")
    data = state.result_path(job["id"]).read_bytes()
    assert sorted(unpack_runs(data, lap.root, lap.batches)) == sorted([run_id, over.id])
    assert lap.get(run_id)["status"] == "done" and lap.get(over.id) is None
    assert [r["id"] for r in lap.tagged("hyperopt_run", run_id)] == [over.id]


def test_agent_cancel_and_bad_config(hub_api, tmp_path: Path):
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, _ = _agent("srv", tmp_path, http)
    lap, _, _ = _agent("lap", tmp_path, http, accept=False)
    srv.tick(); lap.tick()
    client = HubClient(http, "lap")

    # zlý config: agent to nahlási ako zlyhaný výpočet, nie ako svoju chybu
    zly = client.submit("backtest", _payload(params={"rrRatio": "zle"}) | {"params": {"rrRatio": "zle"}})
    srv.tick()
    assert state.job(zly["id"])["status"] == "failed" and "neplatny" in state.job(zly["id"])["error"]

    # zrušenie zadávateľom: hub -> počítajúci agent zabije beh -> zadávateľ dostane cancelled
    job = client.submit("backtest", _payload())
    srv.tick()
    run_id = next(i for i, j in runner.jobs.items() if j.status != "failed")
    runner.start_run(run_id)
    srv.tick()
    client.cancel(job["id"])
    assert state.job(job["id"])["status"] == "cancelling"
    srv.tick()
    assert runner.jobs[run_id].cancel_requested
    srv.tick()
    assert state.job(job["id"])["status"] == "cancelled"
    lap.tick()
    assert lap.state.sent[job["id"]]["status"] == "cancelled"
    # aj zrušený beh príde zadávateľovi do histórie (nesie log, aby bolo vidno, kde skončil)
    assert lap.state.sent[job["id"]]["run_ids"] == [run_id]
    assert lap.store.get(run_id)["status"] == "failed"

    # rušenie niečoho, čo agent nepočíta (napr. po reštarte bez stavu) — povie to hneď
    job2 = client.submit("backtest", _payload())
    srv.tick()
    state.cancel(job2["id"], by="hub")
    del srv.state.computing[job2["id"]]
    srv.tick()
    assert state.job(job2["id"])["status"] == "cancelled"


def test_agent_reports_local_load_without_hub_jobs(hub_api, tmp_path: Path):
    """Čo si tester spustil sám, zaberá sloty; výpočty hubu sa nepočítajú dvakrát."""
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, _ = _agent("srv", tmp_path, http)
    srv.tick()
    lokalny = runner.submit({"rrRatio": 2.0}, HO)  # lokálny hyperopt testera
    runner.start_run(lokalny.id)
    srv.tick()
    a = state.agents["srv"]
    assert a["load"]["running"] == 1 and a["load"]["exclusive"]
    assert state.capacity(1)["free"] == []
    with pytest.raises(Exception):
        HubClient(http, "lap").submit("backtest", _payload())
    runner.finish(lokalny.id)
    srv.tick()
    job = HubClient(http, "lap").submit("backtest", _payload())
    srv.tick()
    assert state.agents["srv"]["load"]["running"] == 0  # výpočet hubu nie je „lokálna záťaž"
    assert state.job(job["id"])["status"] in ("assigned", "running")


def test_hub_prefers_agent_with_requested_version(hub):
    state, clock = hub
    state.register("srv", instance="i1", cores=8, slots=8, accept=True, version="aaa111")
    state.register("srv2", instance="i2", cores=2, slots=2, accept=True, version="bbb222")
    # bez verzie: väčšia rezerva vyhráva
    assert state.submit(kind="backtest", payload=_payload(), submitter="lap")["agent"] == "srv"
    # s verziou: kto ju má, aj keď má menšiu rezervu
    j = state.submit(kind="backtest", payload=_payload(), submitter="lap", version="bbb222")
    assert j["agent"] == "srv2" and j["version"] == "bbb222"
    # heartbeat verziu aktualizuje (agent si pullol)
    state.heartbeat("srv", {"jobs": [], "version": "bbb222", "needs_restart": True})
    assert state.agents["srv"]["version"] == "bbb222"
    assert state.overview()["agents"][0]["needs_restart"] is True
    # výsledok nesie, na čom sa naozaj počítalo
    r = state.result(j["id"], b"", status="done", agent="srv2", version="bbb333")
    assert r["agent_version"] == "bbb333"


def test_bye_keeps_assigned_jobs_for_restart(hub):
    state, clock = hub
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.bye("srv")
    assert not state.agents["srv"]["online"]
    assert state.job(job["id"])["status"] == "assigned"      # nový proces si ho vezme
    # nový proces s iným `instance` sa smie zaregistrovať hneď a výpočet dostane
    _reg(state, instance="i2")
    assert [j["id"] for j in state.heartbeat("srv", {"jobs": []})["assign"]] == [job["id"]]
    # keď sa po `bye` nevráti, výpočet sa stratí ako pri výpadku
    job2 = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.bye("srv")
    clock.t += state.agent_timeout + 1
    state.capacity(1)
    assert state.job(job2["id"])["status"] == "queued"        # bol len pridelený -> späť do fronty


def _fake_git(monkeypatch, have: set[str], pulls: list, brings: str | None = "bbb222"):
    from tester.hub import gitcode

    monkeypatch.setattr(gitcode, "version", lambda: max(have))
    monkeypatch.setattr(gitcode, "has_version", lambda commit: not commit or commit in have)

    def fake_pull():
        pulls.append(1)
        if brings:
            have.add(brings)
        return {"ok": True, "output": "Fast-forward"}

    monkeypatch.setattr(gitcode, "pull", fake_pull)


def test_update_request_waits_for_running_job_then_pulls_and_restarts(hub_api, tmp_path: Path, monkeypatch):
    """Pokyn správcu „aktualizuj sa": agent nové výpočty neberie, dopočíta, pullne, reštart."""
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    have, pulls = {"aaa111"}, []
    _fake_git(monkeypatch, have, pulls)
    srv, runner, _ = _agent("srv", tmp_path, http)
    srv.restart_on_pull = True
    srv.tick()
    client = HubClient(http, "lap")
    j1 = client.submit("backtest", _payload(), version="aaa111")
    srv.tick()
    run_id = next(iter(runner.jobs))

    state.request_update("srv")
    srv.tick()
    assert srv.updating and pulls == []                # beží výpočet: nepulluje
    from tester.hub.client import NoCapacityError
    with pytest.raises(NoCapacityError):               # nové mu hub nedá
        client.submit("backtest", _payload(), version="aaa111", queue=True)

    runner.finish(run_id)
    srv.tick()                                         # odovzdá
    srv.tick()                                         # pull
    assert pulls == [1] and srv.version == "bbb222" and srv.needs_restart
    srv.tick()                                         # hub sa dozvie, že je vybavené
    a = state.overview()["agents"][0]
    assert a["update_request"] is None and a["pull_result"]["ok"] and a["pull_result"]["version"] == "bbb222"
    assert state.job(j1["id"])["status"] == "done"


def test_update_request_restarts_agent_older_than_disk(hub_api, tmp_path: Path, monkeypatch):
    """Kód na disku už je nový (pull na hostiteľovi), proces starý: pokyn „aktualizuj sa" s prázdnym pullom
    agenta aj tak reštartuje — inak by nový druh výpočtu (`robust`) nehlásil, kým mu niekto nepošle výpočet."""
    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    have, pulls = {"aaa111"}, []
    _fake_git(monkeypatch, have, pulls, brings=None)
    srv, _runner, _ = _agent("srv", tmp_path, http)
    srv.restart_on_pull = True
    srv.tick()
    have.add("bbb222")                                 # hostiteľ pullol mimo agenta
    state.request_update("srv")
    srv.tick()
    srv.tick()
    assert pulls == [1] and srv.version == "bbb222" and srv.needs_restart

    rovnaky, _r2, _ = _agent("srv2", tmp_path / "b", http)   # proces už na kóde z disku: bez reštartu
    rovnaky.restart_on_pull = True
    rovnaky.tick()
    state.request_update("srv2")
    rovnaky.tick()
    rovnaky.tick()
    assert pulls == [1, 1] and not rovnaky.needs_restart


def test_failed_pull_forgotten_once_agent_runs_other_code(hub):
    """Zlyhaný pull nevisí navždy: keď agent hlási inú verziu (pull ručne, reštart), hub ho zabudne."""
    state, _ = hub
    state.register("srv", instance="i1", cores=4, slots=1, accept=True, version="aaa111")
    ziadost = state.request_update("srv")["update_request"]
    state.heartbeat("srv", {"instance": "i1", "jobs": [], "version": "aaa111",
                            "pull_done": {"request": ziadost, "ok": False, "version": "aaa111", "output": "conflict"}})
    assert state.overview()["agents"][0]["pull_result"]["ok"] is False
    state.heartbeat("srv", {"instance": "i1", "jobs": [], "version": "aaa111"})
    assert state.overview()["agents"][0]["pull_result"]["ok"] is False   # stále starý kód
    state.heartbeat("srv", {"instance": "i1", "jobs": [], "version": "bbb222"})
    assert state.overview()["agents"][0]["pull_result"] is None


def test_update_request_refused_for_live_machine(hub):
    state, _ = hub
    state.register("obchod", instance="i9", cores=4, slots=0, accept=False, role="live")
    with pytest.raises(ValueError):
        state.request_update("obchod")
    with pytest.raises(KeyError):
        state.request_update("nikto")


def test_agent_pulls_missing_version_when_idle(hub_api, tmp_path: Path, monkeypatch):
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    have, pulls = {"aaa111"}, []
    _fake_git(monkeypatch, have, pulls)
    srv, runner, _ = _agent("srv", tmp_path, http)
    srv.tick()
    assert state.agents["srv"]["version"] == "aaa111"
    client = HubClient(http, "lap")

    # commit, ktorý agent má: bez pullu, beh nesie odkiaľ prišiel a na čom bežal
    j1 = client.submit("backtest", _payload(), version="aaa111")
    srv.tick()
    assert pulls == [] and len(runner.jobs) == 1
    run_id = next(iter(runner.jobs))
    hub_info = runner.jobs[run_id].settings["hub"]
    assert hub_info == {"job": j1["id"], "submitter": "lap", "version_requested": "aaa111",
                        "version": "aaa111", "agent": "srv"}

    # novší commit, kým niečo beží: čaká, nepulluje
    j2 = client.submit("backtest", _payload(), version="bbb222")
    srv.tick()
    assert pulls == [] and len(runner.jobs) == 1
    assert state.job(j2["id"])["status"] == "assigned"

    # prvý beh dobehol a odovzdal sa -> pull -> prijme, hlási novú verziu
    runner.finish(run_id)
    srv.tick()
    assert state.job(j1["id"])["status"] == "done" and state.job(j1["id"])["agent_version"] == "aaa111"
    srv.tick()   # pull robí pomalé vlákno, v tomto ticku sa výpočet ešte nevezme
    assert pulls == [1] and len(runner.jobs) == 1
    assert srv.version == "bbb222" and srv.code_changed and not srv.needs_restart
    assert srv.updating is None
    srv.tick()
    assert len(runner.jobs) == 2
    srv.tick()  # novú verziu hub vidí v ďalšom heartbeate
    assert state.agents["srv"]["version"] == "bbb222"

    # commit, ktorý pull nedonesie (nepushnutý): zlyhá s jasnou chybou
    for r in list(runner.jobs):
        if runner.jobs[r].status != "done":
            runner.finish(r)
    srv.tick()
    j3 = client.submit("backtest", _payload(), version="ccc333")
    srv.tick()
    j = state.job(j3["id"])
    assert j["status"] == "failed" and "ccc333" in j["error"] and "git pull" in j["error"]
    assert pulls == [1, 1]


def test_slow_work_does_not_block_heartbeat(hub_api, tmp_path: Path, monkeypatch):
    """Pull ani odovzdanie výsledku nesmú zdržať heartbeat — inak hub agenta odpíše.

    `git pull` s poskladaním dát trvá aj minúty a `agent_timeout` je 45 s; preto je pomalá
    práca vo vlastnom vlákne a tick ju len zadá.
    """
    from tester.hub.client import HubClient

    c, state, clock = hub_api
    http = FakeHttp(c, "tajne")
    have, pulls = {"aaa111"}, []
    _fake_git(monkeypatch, have, pulls)
    srv, runner, _ = _agent("srv", tmp_path, http)
    srv._has_worker = lambda: True          # ako keď agent beží na vláknach
    srv.tick()

    # 1) výpočet chce commit, ktorý agent nemá: tick oň požiada a ide ďalej
    job = HubClient(http, "lap").submit("backtest", _payload(), version="bbb222")
    srv.tick()
    assert pulls == [] and srv.updating == "bbb222" and not runner.jobs
    srv.tick()                              # heartbeat to hubu povie v ďalšom kole
    assert state.agents["srv"]["updating"] and state.agents["srv"]["online"]
    # kým sa ťahá kód, hub mu nič nové nedá (kód sa mení pod rukami)
    with pytest.raises(NoCapacity):
        state.submit(kind="backtest", payload=_payload(), submitter="lap")
    assert pulls == [] and srv.updating == "bbb222"   # tick pull naozaj nerobí

    # 2) pomalé vlákno ho spraví a agent zas berie
    srv.work()
    assert pulls == [1] and srv.updating is None and srv.version == "bbb222"
    srv.tick()
    assert not state.agents["srv"]["updating"]
    srv.tick()
    assert len(runner.jobs) == 1

    # 3) to isté pre odovzdanie: tick výsledok neposiela, robí to work()
    run_id = next(iter(runner.jobs))
    runner.finish(run_id, "done")
    srv.tick()
    assert state.job(job["id"])["status"] == "running"
    srv.work()
    assert state.job(job["id"])["status"] == "done"


def test_headless_agent_restarts_after_pull(hub_api, tmp_path: Path, monkeypatch):
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    have, pulls = {"aaa111"}, []
    _fake_git(monkeypatch, have, pulls)
    srv, runner, _ = _agent("srv", tmp_path, http)
    srv.restart_on_pull = True
    srv.tick()
    job = HubClient(http, "lap").submit("backtest", _payload(), version="bbb222")
    srv.tick()
    # pull prebehol, ale výpočet si vezme až nový proces
    assert pulls == [1] and srv.needs_restart and len(runner.jobs) == 0
    assert state.job(job["id"])["status"] == "assigned"
    srv.bye()
    assert not state.agents["srv"]["online"]
    # "nový proces": iná inštancia, rovnaké meno a stav na disku
    novy, runner2, _ = _agent("srv", tmp_path, http)
    novy.tick()
    assert len(runner2.jobs) == 1 and pulls == [1]
    novy.tick()  # a hub sa o behu dozvie v ďalšom heartbeate
    assert state.job(job["id"])["status"] == "running"


def test_hub_accept_request_and_runtime_cap(hub):
    state, clock = hub
    _reg(state)
    # prepnutie z hubu: pokyn ide v heartbeate, kým agent nehlási to isté
    state.request_accept("srv", False)
    assert state.heartbeat("srv", {"jobs": [], "accept": True})["set_accept"] is False
    assert state.overview()["agents"][0]["accept_request"] is False
    odp = state.heartbeat("srv", {"jobs": [], "accept": False})
    assert odp["set_accept"] is None and "accept_request" not in state.agents["srv"]
    assert not state.agents["srv"]["accept"]
    with pytest.raises(KeyError):
        state.request_accept("nikto", True)
    # strop na čas: hub je poistka — o dva intervaly po strope výpočet zruší
    state.request_accept("srv", True)
    state.heartbeat("srv", {"jobs": [], "accept": True})
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap", max_seconds=100)
    assert job["max_seconds"] == 100
    state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running"}]})
    clock.t += 100 + state.agent_timeout          # ešte v tolerancii
    state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running"}]})
    assert state.job(job["id"])["status"] == "running"
    clock.t += state.agent_timeout + 1
    odp = state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running"}]})
    assert state.job(job["id"])["status"] == "cancelling" and odp["cancel"] == [job["id"]]
    state.result(job["id"], b"", status="failed", agent="srv")
    assert "strop" in state.job(job["id"])["error"]


def test_agent_accept_toggle_from_hub_config_and_api(hub_api, tmp_path: Path):
    from tester.hub import config as hub_config

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    cfg_path = tmp_path / "srv" / "agent.json"
    hub_config.save(AgentConfig(name="srv", hub_url="http://hub", token="tajne", accept=True), cfg_path)
    from tester.hub.agent import HubAgent

    store = RunStore(tmp_path / "srv" / "runs")
    srv = HubAgent(hub_config.load(cfg_path), FakeRunner(store), store, http=http,
                   state_path=tmp_path / "srv" / "state.json", config_path=cfg_path)
    srv.tick()
    assert state.agents["srv"]["accept"] is True

    # 1) prepnutie „z webapp": platí hneď, zapíše sa do configu, hub to vidí v heartbeate
    srv.set_accept(False)
    assert hub_config.load(cfg_path).accept is False
    srv.tick()
    assert state.agents["srv"]["accept"] is False

    # 2) zmena súboru (tester.hub setup --accept): agent ju prevezme pri ticku
    import os
    import time

    hub_config.save(AgentConfig(name="srv", hub_url="http://hub", token="tajne", accept=True), cfg_path)
    os.utime(cfg_path, (time.time() + 5, time.time() + 5))   # nech je mtime iný aj na rýchlom disku
    srv.tick()
    assert srv.cfg.accept is True and state.agents["srv"]["accept"] is True

    # 3) z hubu: `set_accept` v heartbeate, agent si to zapíše
    state.request_accept("srv", False)
    srv.tick()
    assert srv.cfg.accept is False and hub_config.load(cfg_path).accept is False
    srv.tick()
    assert "accept_request" not in state.agents["srv"]


class _FakeDeploy:
    """Live nasadenia na hube — stačí, ktoré stroje nejaké majú."""

    def __init__(self, *agents: str) -> None:
        self.names = list(agents)

    def agents(self) -> list[str]:
        return list(self.names)

    def desired_for_agent(self, name: str) -> dict[str, Any]:
        return {"accounts": [], "deployments": []}

    def report_applied(self, *a, **kw) -> None:
        pass


def test_live_role_never_gets_jobs(hub):
    """Obchodný stroj (rola live) výpočty nedostane, ani keď hlási accept, a zapnúť sa mu nedá."""
    state, _ = hub
    state.register("nas-win11", instance="i1", cores=8, slots=8, accept=True, role="live", kind="headless")
    assert state.agents["nas-win11"]["accept"] is False
    a = state.overview()["agents"][0]
    assert a["role"] == "live" and a["kind"] == "headless" and a["accept"] is False
    with pytest.raises(NoCapacity):
        state.submit(kind="backtest", payload=_payload(), submitter="lap")
    # starý kód na stroji hlási accept=True -> hub ho vypne a povie mu to
    assert state.heartbeat("nas-win11", {"jobs": [], "accept": True})["set_accept"] is False
    assert state.agents["nas-win11"]["accept"] is False
    with pytest.raises(ValueError, match="obchodný stroj"):
        state.request_accept("nas-win11", True)
    state.request_accept("nas-win11", False)     # vypnúť sa dá vždy
    # počítací stroj vedľa neho výpočet vezme
    state.register("srvnas", instance="i2", cores=12, slots=2, accept=True, role="compute", kind="headless")
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    assert job["agent"] == "srvnas"


def test_agent_with_live_deployment_is_live_even_without_role(hub):
    """Stroj s live nasadením na hube je obchodný, aj keď jeho agent.json rolu nemá (starý kód)."""
    state, _ = hub
    state.deploy = _FakeDeploy("nas-win11")
    _reg(state, name="nas-win11")                   # starý agent: accept=True, bez role
    assert state.agents["nas-win11"]["accept"] is False
    assert state.overview()["agents"][0]["role"] == "live"
    assert state.heartbeat("nas-win11", {"jobs": [], "accept": True})["set_accept"] is False
    with pytest.raises(NoCapacity):
        state.submit(kind="backtest", payload=_payload(), submitter="lap")
    assert any(e["event"] == "accept_forced_off" for e in state.events(limit=50))


def test_assigned_job_of_non_accepting_agent_goes_back_to_queue(hub):
    """Pridelený a nevzatý výpočet agenta, ktorý prestal prijímať, sa vráti do fronty."""
    state, _ = hub
    _reg(state, name="nas-win11")
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    assert job["status"] == "assigned" and job["agent"] == "nas-win11"
    state.heartbeat("nas-win11", {"jobs": [], "accept": False, "role": "live"})
    j = state.job(job["id"])
    assert j["status"] == "queued" and j["agent"] is None
    _reg(state, name="srvnas", instance="i2")
    assert state.job(job["id"])["agent"] == "srvnas"


def test_running_job_on_live_agent_is_left_to_finish(hub):
    """Rozbehnutý výpočet sa pri prepnutí na live nezabíja — dobehne a odovzdá sa."""
    state, _ = hub
    _reg(state, name="nas-win11")
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.heartbeat("nas-win11", {"jobs": [{"id": job["id"], "status": "running"}]})
    state.heartbeat("nas-win11", {"jobs": [{"id": job["id"], "status": "running"}], "accept": False,
                                  "role": "live"})
    assert state.job(job["id"])["status"] == "running"


def test_live_role_in_agent_config(tmp_path: Path, monkeypatch):
    from tester.hub import config as hub_config

    cesta = tmp_path / "agent.json"
    cesta.write_text(json.dumps({"name": "nas-win11", "hub_url": "http://hub", "role": "live",
                                 "accept": True}), encoding="utf-8")
    cfg = hub_config.load(cesta)
    assert cfg.role == "live" and cfg.live and cfg.accept is False
    monkeypatch.setenv("TRADEBOT_HUB_ACCEPT", "true")         # ani prostredie ho nezapne
    assert hub_config.load(cesta).accept is False
    monkeypatch.delenv("TRADEBOT_HUB_ACCEPT")
    cesta.write_text(json.dumps({"name": "srv", "hub_url": "http://hub"}), encoding="utf-8")
    assert hub_config.load(cesta).role == "compute"            # starý config = počítací
    assert AgentConfig(name="x", hub_url="h", role="nezmysel").role == "compute"


def test_live_agent_refuses_jobs_and_accept(hub_api, tmp_path: Path):
    """Agent s rolou live: hlási rolu, zapnutie prijímania odmietne a pridelený výpočet nespustí."""
    from tester.hub import config as hub_config
    from tester.hub.agent import HubAgent

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    cfg_path = tmp_path / "nas" / "agent.json"
    hub_config.save(AgentConfig(name="nas-win11", hub_url="http://hub", token="tajne", role="live"), cfg_path)
    store = RunStore(tmp_path / "nas" / "runs")
    runner = FakeRunner(store)
    nas = HubAgent(hub_config.load(cfg_path), runner, store, http=http,
                   state_path=tmp_path / "nas" / "state.json", config_path=cfg_path)
    nas.tick()
    assert state.agents["nas-win11"]["role"] == "live" and state.agents["nas-win11"]["kind"] == "headless"
    assert nas.set_accept(True) is False and nas.cfg.accept is False
    assert hub_config.load(cfg_path).accept is False
    nas._accept({"id": "j1", "payload": _payload(), "version": ""})   # starý hub by ho poslal
    assert not runner.jobs and "j1" not in nas.state.computing
    assert nas.public()["role"] == "live"


def test_setup_role_live(tmp_path: Path, monkeypatch, capsys):
    from tester.hub import __main__ as hub_main
    from tester.hub import config as hub_config

    cesta = tmp_path / "agent.json"
    monkeypatch.setattr(hub_config, "AGENT_CONFIG", cesta)
    hub_config.save(AgentConfig(name="nas-win11", hub_url="http://hub", token="t", admin_token="adm"), cesta)
    hub_main.main(["setup", "--role", "live"])
    cfg = hub_config.load(cesta)
    assert cfg.role == "live" and cfg.accept is False and cfg.admin_token == "adm"
    assert "rola=live" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="nejdu spolu"):
        hub_main.main(["setup", "--role", "live", "--accept"])


def test_agent_kills_run_over_time_cap(hub_api, tmp_path: Path):
    from datetime import datetime, timezone

    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, _ = _agent("srv", tmp_path, http)
    srv.tick()
    job = HubClient(http, "lap").submit("backtest", _payload(), max_seconds=120)
    srv.tick()
    run_id = next(iter(runner.jobs))
    assert srv.state.computing[job["id"]]["max_seconds"] == 120
    runner.start_run(run_id, started="2026-09-12T10:00:00+00:00")
    srv.clock.t = datetime(2026, 9, 12, 10, 1, 0, tzinfo=timezone.utc).timestamp()   # 60 s: v limite
    srv.tick()
    assert runner.jobs[run_id].status == "running"
    srv.clock.t = datetime(2026, 9, 12, 10, 3, 0, tzinfo=timezone.utc).timestamp()   # 180 s: nad limitom
    srv.tick()
    assert runner.jobs[run_id].cancel_requested      # zabil ho a rovno odovzdal
    j = state.job(job["id"])
    assert j["status"] == "failed" and "strop 2 min" in j["error"]
    assert job["id"] not in srv.state.computing

    # bez zadaného stropu platí trojnásobok odhadu, najmenej 10 minút
    job2 = HubClient(http, "lap").submit("backtest", _payload())
    srv.tick()
    run2 = next(r for r in runner.jobs if r != run_id)
    runner.start_run(run2, started="2026-09-12T10:00:00+00:00")
    srv.tick()
    assert srv.state.computing[job2["id"]]["max_seconds"] >= 600


def test_agent_computes_through_hub_outage_and_delivers_after(hub_api, tmp_path: Path):
    """Hub spadne uprostred behu: agent dopočíta sám a výsledok odovzdá, keď hub vstane."""
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, _ = _agent("srv", tmp_path, http)
    lap, _, lap_store = _agent("lap", tmp_path, http, accept=False)
    srv.tick(); lap.tick()
    job = HubClient(http, "lap").submit("backtest", _payload(), estimate_seconds=30)
    lap.note_sent(job, "test")
    srv.tick()
    run_id = next(iter(runner.jobs))
    runner.start_run(run_id)

    # hub mimo: tick zlyhá, ale beh beží ďalej a agent si výpočet drží
    http.down = True
    with pytest.raises(OSError):
        srv.tick()
    assert srv.state.computing[job["id"]]["run_id"] == run_id
    runner.finish(run_id, "done")
    for _ in range(3):                       # pokusy o odovzdanie počas výpadku
        with pytest.raises(OSError):
            srv.tick()
    entry = srv.state.computing[job["id"]]
    assert entry["deliver_fails"] == 3 and "hub je mimo" in entry["deliver_error"]
    assert load_state(tmp_path / "srv" / "state.json").computing[job["id"]]["deliver_fails"] == 3

    # hub je späť: výsledok odíde hneď v prvom ticku a zadávateľ ho dostane
    http.down = False
    srv.tick()
    j = state.job(job["id"])
    assert j["status"] == "done" and j["has_result"] and j["run_ids"] == [run_id]
    assert job["id"] not in srv.state.computing
    lap.tick()
    assert lap_store.get(run_id)["status"] == "done"


def test_hub_takes_back_job_from_agent_that_returned(hub_api, tmp_path: Path):
    """Agent sa odmlčal (výpadok siete) a pritom počítal ďalej — hub mu výpočet vráti."""
    from tester.hub.client import HubClient

    c, state, clock = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, _ = _agent("srv", tmp_path, http)
    srv.tick()
    job = HubClient(http, "lap").submit("backtest", _payload(), queue=True)
    srv.tick()
    run_id = next(iter(runner.jobs))
    runner.start_run(run_id)
    srv.tick()
    assert state.job(job["id"])["status"] == "running"

    http.down = True                                  # agent nevidí hub
    clock.t += state.agent_timeout + 1
    state.capacity(1)                                 # sweep: agent je offline, beh späť do fronty
    assert state.job(job["id"])["status"] == "queued" and state.job(job["id"])["agent"] is None

    http.down = False
    srv.tick()                                        # hlási beh, ktorý stále počíta
    j = state.job(job["id"])
    assert j["status"] == "running" and j["agent"] == "srv" and j["run_id"] == run_id
    assert len(runner.jobs) == 1                      # nepočíta sa druhýkrát
    runner.finish(run_id, "done")
    srv.tick()
    assert state.job(job["id"])["status"] == "done"


def test_late_result_revives_job_hub_gave_up_on(hub_api, tmp_path: Path):
    """Výpočet bez fronty hub po odmlčaní odpíše — hotový výsledok ho oživí."""
    from tester.hub.client import HubClient

    c, state, clock = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, _ = _agent("srv", tmp_path, http)
    lap, _, lap_store = _agent("lap", tmp_path, http, accept=False)
    srv.tick(); lap.tick()
    job = HubClient(http, "lap").submit("backtest", _payload())
    lap.note_sent(job, "test")
    srv.tick()
    run_id = next(iter(runner.jobs))
    runner.start_run(run_id)
    srv.tick()

    http.down = True
    clock.t += state.agent_timeout + 1
    state.capacity(1)
    assert state.job(job["id"])["status"] == "failed" and "odml" in state.job(job["id"])["error"]
    runner.finish(run_id, "done")                     # agent o tom nevie a dopočítal

    http.down = False
    srv.tick()
    j = state.job(job["id"])
    assert j["status"] == "done" and j["has_result"] and j["late"] and not j["collected"]
    assert j["error"] is None and j["run_ids"] == [run_id]
    lap.tick()                                        # zadávateľ si ho aj tak vyzdvihne
    assert lap_store.get(run_id)["status"] == "done"
    assert lap.state.sent[job["id"]]["status"] == "done"


def test_second_agent_wins_and_late_one_is_told_to_stop(hub_api, tmp_path: Path):
    """Keď stratený výpočet medzitým dopočíta iný agent, platí prvý hotový."""
    from tester.hub.client import HubClient

    c, state, clock = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, srv_store = _agent("srv", tmp_path, http)
    srv.tick()
    job = HubClient(http, "lap").submit("backtest", _payload(), queue=True)
    srv.tick()
    run_id = next(iter(runner.jobs))
    runner.start_run(run_id)
    srv.tick()

    http.down = True
    clock.t += state.agent_timeout + 1
    _reg(state, name="srv2", instance="i2")           # druhý agent beh prevezme a dopočíta
    state.heartbeat("srv2", {"jobs": [{"id": job["id"], "status": "running"}]})
    assert state.job(job["id"])["agent"] == "srv2"
    state.result(job["id"], b"zip", status="done", agent="srv2", run_ids=["iny-beh"])

    http.down = False
    runner.finish(run_id, "done")
    srv.tick()                                        # neskorý výsledok sa zahodí, prvý platí
    j = state.job(job["id"])
    assert j["status"] == "done" and j["agent"] == "srv2" and j["run_ids"] == ["iny-beh"]
    assert job["id"] not in srv.state.computing and not srv.state.undelivered


@pytest.mark.parametrize("stihol", [True, False])
def test_late_agent_wins_and_current_one_is_not_undelivered(hub_api, tmp_path: Path, stihol: bool):
    """Opačné poradie: stratený agent sa vráti s výsledkom skôr, než výpočet dopočíta ten, komu ho hub
    medzitým dal. Ten druhý ho potom odovzdá (dopočítaný, alebo zastavený ako zbytočný) — hub mu nesmie
    povedať 403 „počíta X, nie Y", inak by si ho odložil do `undelivered` (srvnas 22. 11. 2026)."""
    from tester.hub.client import HubClient

    c, state, clock = hub_api
    http = FakeHttp(c, "tajne")
    _reg(state, name="srv1", instance="i1")
    job = HubClient(http, "lap").submit("backtest", _payload(), queue=True)
    state.heartbeat("srv1", {"jobs": [{"id": job["id"], "status": "running", "run_id": "beh-srv1"}]})
    clock.t += state.agent_timeout + 1                # srv1 sa odmlčal, výpočet ide späť do fronty

    srv2, runner, srv2_store = _agent("srv2", tmp_path, http)
    srv2.tick()
    srv2.tick()
    assert state.job(job["id"])["agent"] == "srv2"
    run_id = next(iter(runner.jobs))
    runner.start_run(run_id)
    srv2.tick()

    state.result(job["id"], b"zip", status="done", agent="srv1", run_ids=["beh-srv1"])   # neskorý vyhrá
    if stihol:
        runner.finish(run_id, "done")                 # srv2 to medzitým dopočítal
    srv2.tick()                                       # inak ho heartbeat zastaví (zbytočný)
    srv2.tick()
    j = state.job(job["id"])
    assert j["status"] == "done" and j["agent"] == "srv1" and j["run_ids"] == ["beh-srv1"]
    assert job["id"] not in srv2.state.computing and not srv2.state.undelivered


def test_result_for_unknown_job_is_parked_not_lost(hub_api, tmp_path: Path):
    """Hub prišiel o stav: výsledok nemá kam ísť — agent ho neodhodí potichu."""
    from tester.hub.agent import DELIVER_404_TRIES
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, srv_store = _agent("srv", tmp_path, http)
    srv.tick()
    job = HubClient(http, "lap").submit("backtest", _payload())
    srv.tick()
    run_id = next(iter(runner.jobs))
    runner.start_run(run_id)
    runner.finish(run_id, "done")
    state.jobs.clear(); state.order.clear()           # hub zabudol všetko

    for i in range(DELIVER_404_TRIES - 1):            # 404 sa najprv skúša znova
        srv.tick()
        assert job["id"] in srv.state.computing, i
    srv.tick()
    assert job["id"] not in srv.state.computing
    odlozene = srv.state.undelivered[job["id"]]
    assert odlozene["run_ids"] == [run_id] and odlozene["status"] == "done"
    assert "404" in odlozene["reason"]
    assert load_state(tmp_path / "srv" / "state.json").undelivered[job["id"]]["run_ids"] == [run_id]
    assert srv_store.get(run_id)["status"] == "done"   # beh ostáva v histórii agenta
    assert srv.public()["undelivered"] and srv.registered   # a agent žije ďalej


def test_late_result_for_settled_and_dropped_job_is_not_undelivered(hub_api, tmp_path: Path):
    """Hub výpočet vybavil inde a zo zoznamu ho zahodil — neskorý výsledok dostane 410
    a agent ho potichu odloží, nehlási ho ako nedoručený (pamäť prežije reštart hubu)."""
    from tester.hub.client import HubClient
    from tester.hub.state import JobGone

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, srv_store = _agent("srv", tmp_path, http)
    srv.tick()
    job = HubClient(http, "lap").submit("backtest", _payload())
    srv.tick()
    run_id = next(iter(runner.jobs))
    runner.start_run(run_id)
    runner.finish(run_id, "done")
    assert state.delete(job["id"]) is False           # živý sa zmazať nedá
    state.jobs[job["id"]]["status"] = "done"          # vybavil ho iný agent
    assert state.delete(job["id"]) is True
    with pytest.raises(JobGone):
        HubState(state.root, token="tajne").result(job["id"], b"zip", status="done", agent="srv")

    srv.tick()
    assert job["id"] not in srv.state.computing and not srv.state.undelivered
    assert srv.clear_undelivered() == 0


def test_clear_undelivered_keeps_runs(hub_api, tmp_path: Path):
    c, state, _ = hub_api
    srv, _, _ = _agent("srv", tmp_path, FakeHttp(c, "tajne"))
    srv.state.undelivered["x"] = {"run_ids": ["r1"], "status": "done", "reason": "hub 404", "at": ""}
    assert srv.clear_undelivered() == 1
    assert not load_state(tmp_path / "srv" / "state.json").undelivered


def test_failed_job_without_result_is_acked_by_cli_collect(hub_api, tmp_path: Path):
    """CLI `--remote` potvrdí aj zlyhaný výpočet bez výsledku — inak by ho hub držal navždy."""
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    _reg(state)
    client = HubClient(FakeHttp(c, "tajne"), "lap")
    job = client.submit("backtest", _payload(), queue=True)
    state.result(job["id"], b"", status="failed", error="padol", agent="srv")
    assert client.collect(job["id"], tmp_path / "runs") == []
    assert state.job(job["id"])["collected"]


def test_stale_uncollected_failed_jobs_are_dropped(hub):
    """Nevyzdvihnutý výpočet bez výsledku hub po `STALE_UNCOLLECTED` zahodí (a zapamätá si)."""
    from tester.hub.state import STALE_UNCOLLECTED

    state, clock = hub
    _reg(state)
    stary = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    state.result(stary["id"], b"", status="failed", agent="srv")
    clock.t += STALE_UNCOLLECTED + 1
    _reg(state)
    novy = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    state.result(novy["id"], b"", status="failed", agent="srv")
    ids = [j["id"] for j in state.list_jobs()]
    assert stary["id"] not in ids and novy["id"] in ids
    assert stary["id"] in state.forgotten


def test_agent_reregisters_when_hub_forgot_it(hub_api, tmp_path: Path):
    """Hub po strate stavu agenta nepozná — heartbeat 404 ho prihlási znova."""
    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, _, _ = _agent("srv", tmp_path, http)
    srv.tick()
    state.agents.clear()
    srv.tick()
    assert "srv" in state.agents and srv.registered


def test_compare_seeds():
    from tester import hyperopt as ho

    def det(seed, over, verdict, be=0.1):
        return {"id": f"h{seed}", "hyperopt": {"seed": seed, "epochs_done": 50}, "overrides": over,
                "verify": [{"tuned": True, "result": {"break_even_pct": be}}], "verdict": verdict}

    rovnake = ho.compare_seeds([det(1, {"rrRatio": 4.0}, "VITAZ PREZIL: x"),
                                det(2, {"rrRatio": 4.0}, "NEJASNE: y")])
    assert "ROVNAKE" in rovnake and "prezilo overenie na ostatnych oknach: 1 z 2" in rovnake
    rozne = ho.compare_seeds([det(1, {"rrRatio": 4.0}, ""), det(2, {"rrRatio": 5.0}, ""),
                              det(3, {"rrRatio": 4.0}, "")])
    assert "ROZNE: 2 roznych vitazov z 3 seedov (najcastejsi 2x)" in rozne
    assert "ZIADNY seed" in ho.compare_seeds([det(1, {}, "")])
    assert "ziadne" in ho.compare_seeds([])
    # veľkostné pole vo víťazovi sa vypíše hodnotou
    assert "minSl=0.3" in ho.compare_seeds([det(1, {"minSl": {"value": 0.3, "unit": "pct"}}, "")])


def test_webapp_hub_form_endpoints(monkeypatch, tmp_path: Path):
    """Beh a hyperopt z formulára idú na hub s tými istými `settings` ako lokálne."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tradebot.core import IBSConfig
    from tester.hub import client as client_mod, config as hub_config
    from tester.webapp import app as app_mod
    from tester.webapp.app import create_app
    from tester.webapp.runner import BacktestRunner

    poslane = []

    class FakeClient:
        name = "lap"

        def submit(self, kind, payload, **kw):
            poslane.append((kind, payload, kw))
            return {"id": f"j{len(poslane)}", "status": "queued", "agent": None, "created": "t"}

        def jobs(self, live=True, mine=False):
            return [{"id": "j1", "status": "queued" if live else "done"}]

    class FakeAgent:
        def __init__(self):
            self.accept = True
            self.noted = []

        def note_sent(self, job, note):
            self.noted.append((job["id"], note))

        def set_accept(self, v):
            self.accept = v

        def public(self):
            return {"name": "lap", "accept": self.accept}

    monkeypatch.setattr(hub_config, "load", lambda path=None: AgentConfig(name="lap", hub_url="http://hub", token="t"))
    monkeypatch.setattr(client_mod.HubClient, "from_config", classmethod(lambda cls, cfg: FakeClient()))
    monkeypatch.setattr(app_mod.engines, "available", lambda inst, tf="3m", exchange=None: ["freqtrade", "multicharts"])
    monkeypatch.setattr(app_mod.chart_data, "available_timeframes", lambda pair: ["3m"])

    store = RunStore(tmp_path)
    app = create_app(store, BacktestRunner(store, command_builder=lambda *a: ["python", "-c", ""]))
    agent = FakeAgent()
    app.state.hub_agent = agent
    c = TestClient(app)

    base = {"params": IBSConfig().to_dict(), "pair": "BTC/USDT:USDT", "timerange": "20210801-20210901",
            "note": "z formulara", "user": "Jana"}
    r = c.post("/api/hub/runs", json={**base, "queue": False, "max_wait_minutes": 15, "max_runtime_minutes": 30})
    assert r.status_code == 200, r.text
    kind, payload, kw = poslane[-1]
    assert kind == "backtest" and payload["settings"]["pair"] == "BTC/USDT:USDT"
    assert payload["settings"]["engine"] == "freqtrade" and payload["settings"]["fee"] is not None
    assert payload["user"] == "Jana" and kw["queue"] is False
    assert kw["max_wait_seconds"] == 900 and kw["max_seconds"] == 1800 and kw["estimate_seconds"] > 0
    assert agent.noted == [("j1", "z formulara")]
    # rovnaká validácia ako lokálne
    assert c.post("/api/hub/runs", json={**base, "timerange": "zle"}).status_code == 422
    assert c.post("/api/hub/runs", json={**base, "params": {**base["params"], "rrRatio": 99}}).status_code == 422

    r = c.post("/api/hub/hyperopts", json={**base, "space": {"rrRatio": "2:6:1"}, "epochs": 20, "queue": True})
    assert r.status_code == 200, r.text
    kind, payload, kw = poslane[-1]
    assert kind == "hyperopt" and payload["settings"]["hyperopt"]["knobs"] == {"rrRatio": "2:6:1"}
    assert payload["settings"]["hyperopt"]["epochs"] == 20 and payload["note"].startswith("hyperopt rrRatio")
    assert c.post("/api/hub/hyperopts", json={**base, "space": {"nieco": "1,2"}}).status_code == 422

    # prepínač prijímania a zoznam výpočtov
    assert c.post("/api/hub/accept", json={"accept": False}).json()["accept"] is False
    assert agent.accept is False
    assert c.get("/api/hub/jobs?live=false").json()[0]["status"] == "done"
    app.state.hub_agent = None
    assert c.post("/api/hub/accept", json={"accept": True}).status_code == 404


# --------------------------------------------------------------------------- #
# tokeny per agent, identita v API, log udalostí
# --------------------------------------------------------------------------- #


def test_tokens_and_identity(tmp_path: Path):
    from tester.hub.server import ADMIN

    clock = Clock()
    state = HubState(tmp_path / "hub", token="hlavny", clock=clock)
    assert state.identity("hlavny") == ADMIN
    assert state.identity("zle") is None and state.identity(None) is None
    t = state.add_token("srv")
    assert len(t) > 20 and state.identity(t) == "srv"
    assert state.token_names()[0]["name"] == "srv" and state.token_names()[0]["token_hint"].endswith("…")
    # súbor prežije reštart a bežiaci hub ho číta znova, keď sa zmení (`token add --local`)
    znovu = HubState(tmp_path / "hub", token="hlavny", clock=clock)
    assert znovu.identity(t) == "srv"
    iny = HubState(tmp_path / "hub", token="hlavny", clock=clock)
    t2 = iny.add_token("srv2")
    assert znovu.identity(t2) == "srv2"
    assert znovu.remove_token("srv2") and znovu.identity(t2) is None
    assert not znovu.remove_token("srv2")
    with pytest.raises(ValueError):
        state.add_token(" ")
    # hub bez jediného tokenu (vývoj na localhoste) je otvorený
    assert HubState(tmp_path / "hub2", clock=clock).identity(None) == ADMIN


def test_api_identity_scopes_agent_actions(tmp_path: Path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub.server import create_hub_app

    state = HubState(tmp_path / "hub", token="hlavny", clock=Clock())
    t_srv, t_lap = state.add_token("srv"), state.add_token("lap")
    c = TestClient(create_hub_app(state))
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    reg = {"instance": "i1", "cores": 4, "slots": 4, "accept": True, "send": True}

    assert c.get("/api/status", headers=H("zle")).status_code == 401
    # agent sa smie zaregistrovať len pod svojím menom
    assert c.post("/api/agents/register", json={**reg, "name": "iny"}, headers=H(t_srv)).status_code == 403
    assert c.post("/api/agents/register", json={**reg, "name": "srv"}, headers=H(t_srv)).status_code == 200
    assert c.post("/api/agents/register", json={**reg, "name": "lap", "accept": False}, headers=H(t_lap)).status_code == 200
    assert c.post("/api/agents/srv/heartbeat", json={"jobs": []}, headers=H(t_lap)).status_code == 403
    assert c.post("/api/agents/srv/heartbeat", json={"jobs": []}, headers=H(t_srv)).status_code == 200
    # zadať smie len pod sebou; správca pod hocikým
    telo = {"kind": "backtest", "payload": _payload(), "submitter": "srv"}
    assert c.post("/api/jobs", json=telo, headers=H(t_lap)).status_code == 403
    job = c.post("/api/jobs", json={**telo, "submitter": "lap"}, headers=H(t_lap)).json()
    admin_job = c.post("/api/jobs", json={**telo, "submitter": "lap"}, headers=H("hlavny")).json()
    assert job["agent"] == "srv" and admin_job["status"] in ("assigned", "queued")
    # parametre behu vidí zadávateľ a počítajúci agent, nie tretí
    t_x = state.add_token("x")
    assert c.get(f"/api/jobs/{job['id']}?payload=true", headers=H(t_x)).status_code == 403
    assert c.get(f"/api/jobs/{job['id']}?payload=true", headers=H(t_srv)).status_code == 200
    assert c.get(f"/api/jobs/{job['id']}", headers=H(t_x)).status_code == 200
    # výsledok odovzdá len počítajúci agent (meno sa berie z tokenu)
    assert c.post(f"/api/jobs/{job['id']}/result?status=done&run_ids=a", content=b"zip",
                  headers={**H(t_lap), "Content-Type": "application/zip"}).status_code == 403
    r = c.post(f"/api/jobs/{job['id']}/result?status=done&run_ids=20260901-000001-aaaaaa", content=b"zip",
               headers={**H(t_srv), "Content-Type": "application/zip"})
    assert r.status_code == 200 and r.json()["agent_version"] is None
    # stiahnuť a potvrdiť smie zadávateľ, nie počítajúci agent ani tretí
    assert c.get(f"/api/jobs/{job['id']}/result", headers=H(t_srv)).status_code == 403
    assert c.get(f"/api/jobs/{job['id']}/result", headers=H(t_lap)).content == b"zip"
    assert c.post(f"/api/jobs/{job['id']}/ack", headers=H(t_x)).status_code == 403
    assert c.post(f"/api/jobs/{job['id']}/ack", headers=H(t_lap)).status_code == 200
    # rušiť smie zadávateľ alebo počítajúci agent; `by` je z tokenu
    assert c.post(f"/api/jobs/{admin_job['id']}/cancel", headers=H(t_x)).status_code == 403
    assert c.post(f"/api/jobs/{admin_job['id']}/cancel", headers=H(t_lap)).json()["cancelled_by"] == "lap"
    # správcovské veci: accept, tokeny
    assert c.post("/api/agents/srv/accept?value=false", headers=H(t_srv)).status_code == 403
    assert c.post("/api/agents/srv/accept?value=false", headers=H("hlavny")).status_code == 200
    assert c.get("/api/tokens", headers=H(t_srv)).status_code == 403
    novy = c.post("/api/tokens/srv3", headers=H("hlavny")).json()["token"]
    assert state.identity(novy) == "srv3"
    assert c.delete("/api/tokens/srv3", headers=H("hlavny")).status_code == 200
    assert c.delete("/api/tokens/srv3", headers=H("hlavny")).status_code == 404
    assert {t["name"] for t in c.get("/api/tokens", headers=H("hlavny")).json()} == {"srv", "lap", "x"}


def test_event_log(tmp_path: Path):
    clock = Clock()
    state = HubState(tmp_path / "hub", token="t", clock=clock)
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap", version="abc")
    state.heartbeat("srv", {"jobs": [{"id": job["id"], "status": "running"}]})
    state.cancel(job["id"], by="lap")
    state.result(job["id"], b"", status="failed", agent="srv")
    state.request_accept("srv", False)
    clock.t += state.agent_timeout + 1
    state.capacity(1)
    druhy = [e["event"] for e in reversed(state.events(limit=100))]
    assert druhy == ["agent_online", "job_submitted", "job_assigned", "job_started", "job_cancel",
                     "job_finished", "accept_request", "agent_offline"]
    fin = state.events(event="job_finished")[0]
    assert fin["job"] == job["id"] and fin["status"] == "cancelled" and fin["agent"] == "srv"
    assert "lap" in fin["error"] and fin["submitter"] == "lap"
    sub = state.events(event="job_submitted")[0]
    assert sub["version"] == "abc" and sub["cores"] == 1 and sub["queue"] is False
    # filtre: podľa výpočtu a podľa agenta (ako agent, zadávateľ alebo pôvodca)
    assert {e["event"] for e in state.events(job=job["id"])} == {"job_submitted", "job_assigned", "job_started",
                                                                  "job_cancel", "job_finished"}
    assert "job_cancel" in {e["event"] for e in state.events(agent="lap")}
    assert state.events(limit=2)[0]["event"] == "agent_offline" and len(state.events(limit=2)) == 2
    # súbor prežije reštart hubu
    riadky = (tmp_path / "hub" / "events.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(riadky) == 8 and json.loads(riadky[0])["event"] == "agent_online"
    znovu = HubState(tmp_path / "hub", token="t", clock=clock)
    assert len(znovu.events(limit=100)) == 8


def test_gitcode_versus_main_counts_commits_behind_and_ahead(tmp_path: Path, monkeypatch):
    import subprocess
    from tester.hub import gitcode

    def git(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd,
                              capture_output=True, text=True, check=True).stdout.strip()

    origin, klon = tmp_path / "origin.git", tmp_path / "klon"
    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    git(tmp_path, "clone", str(origin), str(klon))
    def commit(msg):
        (klon / "f.txt").write_text(msg, encoding="utf-8")
        git(klon, "add", "f.txt"); git(klon, "commit", "-m", msg)
        return git(klon, "rev-parse", "--short", "HEAD")
    stary = commit("a")
    commit("b"); novy = commit("c")
    git(klon, "push", "origin", "HEAD:main")
    lokalny = commit("d")                              # nepushnutý
    monkeypatch.setattr(gitcode, "REPO", klon)
    r = gitcode.versus_main([stary, novy, lokalny, "deadbee", ""], fetch=True)
    assert r["main"] == novy
    bez = {"hub": [], "agent": [], "interface": []}
    assert r["versions"] == {stary: {"behind": 2, "ahead": 0, "plugins": bez},
                             novy: {"behind": 0, "ahead": 0, "plugins": bez},
                             lokalny: {"behind": 0, "ahead": 1, "plugins": bez}, "deadbee": None}


def test_gitcode_versus_main_lists_plugins_that_differ_from_main(tmp_path: Path, monkeypatch):
    """Čipy pluginov na karte Hub: ktoré pluginy hubu / agenta má verzia iné než `origin/main`,
    a či sa zmenilo rozhranie (súbor priamo v balíku pluginov)."""
    import subprocess
    from tester.hub import gitcode

    def git(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd,
                              capture_output=True, text=True, check=True).stdout.strip()

    origin, klon = tmp_path / "origin.git", tmp_path / "klon"
    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    git(tmp_path, "clone", str(origin), str(klon))

    def commit(*subory):
        for rel in subory:
            f = klon / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(f.read_text(encoding="utf-8") + "x" if f.exists() else "x", encoding="utf-8")
            git(klon, "add", rel)
        git(klon, "commit", "-m", ",".join(subory))
        return git(klon, "rev-parse", "--short", "HEAD")

    stary = commit("tester/hub/plugins/watchdog/plugin.py", "tester/hub/agent_plugins/telegram/plugin.py")
    po_telegrame = commit("tester/hub/agent_plugins/telegram/service.py", "tester/hub/plugins/livedata/plugin.py")
    commit("tester/hub/plugins/base.py", "docs/x.md", "tester/hub/plugins/__pycache__/a.pyc")
    git(klon, "push", "origin", "HEAD:main")
    monkeypatch.setattr(gitcode, "REPO", klon)
    v = gitcode.versus_main([stary, po_telegrame], fetch=True)["versions"]
    assert v[stary]["plugins"] == {"hub": ["livedata"], "agent": ["telegram"], "interface": ["hub"]}
    assert v[po_telegrame]["plugins"] == {"hub": [], "agent": [], "interface": ["hub"]}


def test_overview_and_heartbeat_carry_plugin_versions(tmp_path: Path):
    """Hub hlási, z ktorého commitu má načítané svoje pluginy (po reloade bez reštartu novší než `version`),
    agent to isté v heartbeate; starý agent bez `plugins` nič nepokazí."""
    from tester.hub.update import Updater

    class _Host:
        def brief(self):
            return {"watchdog": {"title": "Strážca", "enabled": True, "running": True, "error": ""}}

    state = HubState(tmp_path / "hub", token="tajne", clock=Clock(), version="aaa1111")
    assert state.overview()["plugins"] is None
    state.plugins = _Host()
    assert state.overview()["plugins"]["version"] == "aaa1111"
    state.updater = Updater(state, interval=60, pull=lambda: {"ok": True}, version=lambda: "bbb2222",
                            quit=lambda: None, changed=lambda a, b: [])
    p = state.overview()["plugins"]
    assert p["version"] == "bbb2222" and p["items"]["watchdog"]["running"]
    _reg(state)
    assert state.overview()["agents"][0]["plugins"] is None
    pl = {"version": "ccc3333", "items": {"telegram": {"title": "Telegram", "running": True, "error": ""}}}
    state.heartbeat("srv", {"instance": "i1", "plugins": pl})
    assert state.overview()["agents"][0]["plugins"] == pl
    state.heartbeat("srv", {"instance": "i1"})             # starý agent / heartbeat bez pluginov
    assert state.overview()["agents"][0]["plugins"] == pl


def test_gitcode_deploy_version_skips_unpushed_data_commits(tmp_path: Path, monkeypatch):
    """Nasadenie nesie commit z GitHubu, keď má HEAD navrch len nepushnuté dáta (behy z webapp) — taký
    commit `git pull --rebase` prepíše a nasadenie by potom chcelo commit, ktorý nikde nie je.
    Nepushnutý kód ostáva HEAD; `has_commit` neznámy commit nepozná."""
    import subprocess
    from tester.hub import gitcode

    def git(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd,
                              capture_output=True, text=True, check=True).stdout.strip()

    origin, klon = tmp_path / "origin.git", tmp_path / "klon"
    git(tmp_path, "init", "--bare", "-b", "main", str(origin))
    git(tmp_path, "clone", str(origin), str(klon))
    def commit(rel, msg):
        (klon / rel).parent.mkdir(parents=True, exist_ok=True)
        (klon / rel).write_text(msg, encoding="utf-8")
        git(klon, "add", rel); git(klon, "commit", "-m", msg)
        return git(klon, "rev-parse", "HEAD")
    pushnuty = commit("f.txt", "a")
    git(klon, "push", "origin", "HEAD:main")
    monkeypatch.setattr(gitcode, "REPO", klon)
    monkeypatch.setattr(gitcode, "_deploy_cache", {})
    assert pushnuty.startswith(gitcode.deploy_version())
    commit("tester/runs/r1/run.json", "beh")                 # nepushnuté dáta
    assert pushnuty.startswith(gitcode.deploy_version())
    kod = commit("f.txt", "b")                               # nepushnutý kód
    assert kod.startswith(gitcode.deploy_version())
    assert gitcode.has_commit(pushnuty[:9]) and not gitcode.has_commit("636ace302") and not gitcode.has_commit("")


def test_gitcode_has_platform_code_ignores_commits_outside_platform_code(tmp_path: Path, monkeypatch):
    """Stroj s kódom z `stary` má všetko, čo platformy z `novy` potrebujú, keď sa medzi nimi menila len
    webapp — „zastaraný“ až po zmene v `PLATFORM_CODE` (C# porty stratégií, adaptéry, šablóny)."""
    import subprocess
    from tester.hub import gitcode

    def git(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path,
                              capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-b", "main")
    def commit(rel, msg):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(msg, encoding="utf-8")
        git("add", rel); git("commit", "-m", msg)
        return git("rev-parse", "--short", "HEAD")
    stary = commit("tradebot/strategies/ibs/ports/csharp/Ibs.cs", "a")
    webapp = commit("tester/webapp/api/live.py", "b")
    port = commit("tradebot/strategies/ibs/ports/csharp/Ibs.cs", "c")
    mt5 = commit("deploy/mt5/TradeBot.mq5", "d")
    monkeypatch.setattr(gitcode, "REPO", tmp_path)
    assert gitcode.has_platform_code(webapp, stary)        # medzi nimi len webapp
    assert gitcode.has_platform_code(stary, webapp)        # novší kód má aj starší commit
    assert not gitcode.has_platform_code(port, webapp) and not gitcode.has_platform_code(mt5, port)
    assert not gitcode.has_platform_code("deadbee", stary) and not gitcode.has_platform_code(webapp, "")


def test_gitcode_pull_can_be_disabled(monkeypatch):
    from tester.hub import gitcode

    monkeypatch.setenv("TRADEBOT_HUB_PULL", "off")
    assert not gitcode.pull_enabled()
    r = gitcode.pull()
    assert r["ok"] is False and "hostite" in r["output"]
    monkeypatch.setenv("TRADEBOT_HUB_PULL", "on")
    assert gitcode.pull_enabled()
    monkeypatch.setenv("TRADEBOT_HUB_PULL", "host")
    assert gitcode.pull_mode() == "host" and not gitcode.pull_enabled()


def _host_files(monkeypatch, tmp_path: Path):
    from tester.hub import gitcode

    req, res = tmp_path / "hub_pull_request", tmp_path / "hub_pull_result"
    monkeypatch.setattr(gitcode, "HUB_PULL_REQUEST", req)
    monkeypatch.setattr(gitcode, "HUB_PULL_RESULT", res)
    monkeypatch.setenv("TRADEBOT_HUB_PULL", "host")
    return req, res


def test_host_pull_result_belongs_to_request(monkeypatch, tmp_path: Path):
    """Výsledok z hostiteľa platí len pre pokyn, ktorý bol v súbore pred jeho pullom."""
    from tester.hub import gitcode

    req, res = _host_files(monkeypatch, tmp_path)
    gitcode.request_host_pull("r1")
    assert req.read_text(encoding="utf-8").strip() == "r1"
    assert gitcode.host_pull_result("r1") is None                 # hostiteľ ešte nič
    res.write_text("r0\n0\n", encoding="utf-8")                    # beh časovača pred pokynom
    assert gitcode.host_pull_result("r1") is None
    res.write_text("r1\n1\nerror: cannot pull with rebase\n", encoding="utf-8")
    assert gitcode.host_pull_result("r1") == {"ok": False, "output": "error: cannot pull with rebase"}
    res.write_text("r1\n0\n\n", encoding="utf-8")
    assert gitcode.host_pull_result("r1")["ok"] is True


def test_host_script_uses_paths_from_paths_py():
    """docker/host-pull.sh nevie čítať paths.py — mená súborov musia sedieť ručne."""
    from tradebot.core import paths

    skript = (paths.REPO / "docker" / "host-pull.sh").read_text(encoding="utf-8")
    for p in (paths.HUB_PULL_REQUEST, paths.HUB_PULL_RESULT, paths.HUB_PULL_CONFLICTS):
        assert f'"$repo/{p.relative_to(paths.REPO).as_posix()}"' in skript


def test_update_request_in_container_asks_host_to_pull(hub_api, tmp_path: Path, monkeypatch):
    """⟳ pri agentovi s `TRADEBOT_HUB_PULL=host`: pokyn ide hostiteľovi, výsledok z neho na hub."""
    from tester.hub import gitcode

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    req, res = _host_files(monkeypatch, tmp_path)
    na_disku = {"v": "aaa111"}
    monkeypatch.setattr(gitcode, "version", lambda: na_disku["v"])
    monkeypatch.setattr(gitcode, "pull", lambda: pytest.fail("v kontajneri sa nepulluje"))
    srv, _, _ = _agent("srv", tmp_path, http)
    srv.restart_on_pull = True
    srv.tick()
    ziadost = state.request_update("srv")["update_request"]
    srv.tick()                                        # pokyn prevezme
    srv.tick()                                        # a zapíše hostiteľovi
    assert req.read_text(encoding="utf-8").strip() == ziadost and srv.updating
    srv.tick()
    assert state.overview()["agents"][0]["update_request"] == ziadost   # čaká na hostiteľa

    na_disku["v"] = "bbb222"                         # hostiteľ pullol (docker/host-pull.sh)
    res.write_text(f"{ziadost}\n0\n", encoding="utf-8")
    srv.tick()                                        # `tick` už vidí nový kód — reštart aj tak
    srv.tick()
    assert srv.needs_restart and not srv.updating
    a = state.overview()["agents"][0]
    assert a["update_request"] is None and a["pull_result"]["ok"] and a["pull_result"]["version"] == "bbb222"


def test_job_with_newer_commit_in_container_asks_host_to_pull(hub_api, tmp_path: Path, monkeypatch):
    """Výpočet s commitom, ktorý agent s `TRADEBOT_HUB_PULL=host` nemá (napr. nový kód smernice z hubu): pokyn ide
    hostiteľovi, výpočet nezlyhá, agent po jeho pulle reštartuje a výpočet si vezme nový proces."""
    from tester.hub import gitcode
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    req, res = _host_files(monkeypatch, tmp_path)
    na_disku = {"v": "aaa111"}
    monkeypatch.setattr(gitcode, "version", lambda: na_disku["v"])
    monkeypatch.setattr(gitcode, "has_version", lambda commit: not commit or commit <= na_disku["v"])
    monkeypatch.setattr(gitcode, "pull", lambda: pytest.fail("v kontajneri sa nepulluje"))
    srv, _, _ = _agent("srv", tmp_path, http)
    srv.restart_on_pull = True
    srv.tick()
    job = HubClient(http, "lap").submit("backtest", _payload(), version="bbb222")
    srv.tick()                                        # výpočet chce bbb222: pokyn hostiteľovi
    ziadost = req.read_text(encoding="utf-8").strip()
    assert ziadost == f"job {job['id']} bbb222" and srv.updating == "bbb222"
    srv.tick()
    assert state.job(job["id"])["status"] != "failed" and srv.updating   # čaká na hostiteľa

    na_disku["v"] = "bbb222"                         # hostiteľ pullol (docker/host-pull.sh)
    res.write_text(f"{ziadost}\n0\n", encoding="utf-8")
    srv.tick()
    assert srv.needs_restart and not srv.updating
    assert state.job(job["id"])["status"] != "failed"


def test_update_request_in_container_gives_up_when_host_is_silent(hub_api, tmp_path: Path, monkeypatch):
    from tester.hub import agent as agent_mod, gitcode

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    _host_files(monkeypatch, tmp_path)
    monkeypatch.setattr(gitcode, "version", lambda: "aaa111")
    clock = Clock()
    srv, _, _ = _agent("srv", tmp_path, http, clock=clock)
    srv.tick()
    state.request_update("srv")
    srv.tick()
    srv.tick()
    clock.t += agent_mod.HOST_PULL_TIMEOUT + 1
    srv.tick()
    srv.tick()
    r = state.overview()["agents"][0]["pull_result"]
    assert r["ok"] is False and "host-pull.sh" in r["output"] and not srv.updating


def test_headless_agent_restarts_when_code_on_disk_changed(hub_api, tmp_path: Path, monkeypatch):
    """Kontajner: pull sa robí na hostiteľovi; agent zmenu kódu spozná a reštartuje sa."""
    from tester.hub import gitcode
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    aktualna = {"v": "aaa111"}
    monkeypatch.setattr(gitcode, "version", lambda: aktualna["v"])
    monkeypatch.setattr(gitcode, "has_version", lambda commit: True)
    monkeypatch.setattr(gitcode, "pull", lambda: {"ok": False, "output": "vypnuty"})
    srv, runner, _ = _agent("srv", tmp_path, http)
    srv.restart_on_pull = True
    srv.tick()
    client = HubClient(http, "lap")
    client.submit("backtest", _payload(), version="aaa111")
    srv.tick()
    assert len(runner.jobs) == 1 and not srv.needs_restart
    run_id = next(iter(runner.jobs))
    aktualna["v"] = "bbb222"                      # na hostiteľovi prebehol git pull
    job2 = client.submit("backtest", _payload(), version="bbb222")
    srv.tick()
    assert not srv.needs_restart and len(runner.jobs) == 1   # kým niečo počíta, nie
    runner.finish(run_id)
    srv.tick()
    srv.tick()
    assert srv.needs_restart and len(runner.jobs) == 1       # výpočet si vezme až nový proces
    assert state.job(job2["id"])["status"] == "assigned"


# --------------------------------------------------------------------------- #
# runner: workery a exkluzivita
# --------------------------------------------------------------------------- #


def test_runner_exclusive_and_results_dir(tmp_path: Path):
    import sys

    from tester.webapp.runner import BacktestRunner, Job

    assert Job(id="x", params={}, settings=HO).exclusive
    assert not Job(id="x", params={}, settings=BT).exclusive
    store = RunStore(tmp_path)
    r = BacktestRunner(store, workers=3, command_builder=lambda py, *a: [py, "-c", "raise SystemExit(0)"])
    assert r.workers == 3
    a = Job(id="20260901-000001-aaaaaa", params={}, settings=BT, status="running")
    h = Job(id="20260901-000002-bbbbbb", params={}, settings=HO)
    r.jobs = {a.id: a, h.id: h}
    r.order = [a.id, h.id]
    assert not r._can_start(h)          # hyperopt čaká, kým beží backtest
    # beh zaradený po čakajúcom hyperopte ho nepredbehne (N-WEB-11), skôr zaradený áno
    assert not r._can_start(Job(id="c", params={}, settings=BT))
    skor = Job(id="20260901-000000-cccccc", params={}, settings=BT)
    r.jobs[skor.id] = skor
    r.order.insert(0, skor.id)
    assert r._can_start(skor)
    skor.status = "done"
    a.status, h.status = "done", "running"
    assert not r._can_start(Job(id="c", params={}, settings=BT))  # a naopak
    assert r.load() == {"running": 1, "exclusive": True, "queued": 0, "workers": 3}
    # per-beh adresár výsledkov ide do príkazu
    h.status = "done"
    r.python = sys.executable
    job = r.submit({"rrRatio": 3.0}, {**BT, "engine": "freqtrade"} | {"pair": "BTC/USDT:USDT"})
    import time
    for _ in range(100):
        if job.status in ("done", "failed"):
            break
        time.sleep(0.1)
    assert job.status == "failed" and "--backtest-directory" in job.log_lines[0]
    assert job.id in job.log_lines[0]


# --------------------------------------------------------------------------- #
# CLI: mriežka na hub naraz
# --------------------------------------------------------------------------- #


def test_cli_prefetch_submits_grid_at_once(monkeypatch, tmp_path: Path):
    """`_remote_prefetch` zadá všetky body s frontou; `_execute` ich potom len vyzdvihne."""
    import argparse

    from tester.hub import client as client_mod, config as hub_config, gitcode
    from tester.webapp import cli, store as store_mod

    calls: dict[str, list] = {"submit": [], "wait": [], "collect": []}

    class FakeClient:
        name = "lap"

        def capacity(self, demand):
            return {"free": ["srv"], "online": 1, "queued": 0, "eta_start_seconds": 0}

        def submit(self, kind, payload, **kw):
            calls["submit"].append((payload["note"], kw["queue"], kw.get("version")))
            return {"id": f"j{len(calls['submit'])}", "status": "assigned", "agent": "srv", "created": "t"}

        def wait(self, job_id, on_tick=None, on_outage=None):
            calls["wait"].append(job_id)
            return {"id": job_id, "status": "done", "run_id": f"20260901-00000{job_id[1]}-aaaaaa"}

        def collect(self, job_id, root):
            rid = f"20260901-00000{job_id[1]}-aaaaaa"
            RunStore(root).save(_rec(rid, note=f"beh {job_id}"))
            calls["collect"].append(job_id)
            return [rid]

    monkeypatch.setattr(store_mod, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(hub_config, "load", lambda path=None: AgentConfig(name="lap", hub_url="http://hub", token="t"))
    monkeypatch.setattr(hub_config, "load_state", lambda path=None: hub_config.AgentState())
    monkeypatch.setattr(hub_config, "save_state", lambda state, path=None: None)
    monkeypatch.setattr(client_mod.HubClient, "from_config", classmethod(lambda cls, cfg: FakeClient()))
    monkeypatch.setattr("tester.webapp.cli.remote._webapp_hub_ready", lambda url: False)
    monkeypatch.setattr(gitcode, "version", lambda: "abc123")
    monkeypatch.setattr(gitcode, "dirty_code", lambda: [])
    cli._REMOTE_BATCH.clear()

    args = argparse.Namespace(remote=True, queue=False, max_wait=None, cores=None, user="t",
                              url="http://127.0.0.1:9", no_wait=False)
    body = [({"rrRatio": float(v)}, dict(BT), f"bod {v}") for v in (2, 3, 4)]

    cli._remote_prefetch(args, body)
    assert [q for _, q, _ in calls["submit"]] == [True, True, True]      # mriežka čaká vždy
    assert {v for _, _, v in calls["submit"]} == {"abc123"}
    assert len(cli._REMOTE_BATCH) == 3

    recs = [cli._execute(args, p_, s_, n_, quiet=True) for p_, s_, n_ in body]
    assert len(calls["submit"]) == 3                                     # nič sa nezadalo druhýkrát
    assert calls["wait"] == ["j1", "j2", "j3"] and calls["collect"] == ["j1", "j2", "j3"]
    assert [r["note"] for r in recs] == ["beh j1", "beh j2", "beh j3"]
    assert cli._REMOTE_BATCH == {}

    # samostatný beh mimo mriežky sa zadá až teraz a bez fronty (podľa --queue)
    rec = cli._execute(args, {"rrRatio": 9.0}, dict(BT), "solo", quiet=True)
    assert len(calls["submit"]) == 4 and calls["submit"][-1][1] is False
    assert rec["status"] == "done"

    # bez --remote sa prefetch nedotkne hubu
    args.remote = False
    cli._remote_prefetch(args, body)
    assert len(calls["submit"]) == 4


def test_webapp_hub_config_saves_and_starts_agent(monkeypatch, tmp_path: Path):
    """Nastavenie z karty Hub zapíše agent.json a agenta (re)štartuje bez reštartu webapp."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub import agent as agent_mod, config as hub_config
    from tester.webapp.app import create_app
    from tester.webapp.runner import BacktestRunner

    started = []

    class FakeAgent:
        def __init__(self, cfg, runner, store, **kw):
            self.cfg, self.slots, self.stopped, self.byed = cfg, 3, False, False
            started.append(self)

        def start(self):
            pass

        def stop(self):
            self.stopped = True

        def bye(self):
            self.byed = True

        def public(self):
            return {"name": self.cfg.name, "accept": self.cfg.accept, "registered": False, "last_error": None,
                    "computing": {}, "sent": {}, "version": "", "needs_restart": False}

    monkeypatch.setattr(agent_mod, "HubAgent", FakeAgent)
    monkeypatch.setattr(hub_config, "AGENT_CONFIG", tmp_path / "agent.json")
    monkeypatch.delenv("TRADEBOT_HUB_URL", raising=False)
    monkeypatch.delenv("TRADEBOT_HUB_TOKEN", raising=False)
    store = RunStore(tmp_path / "runs")
    runner = BacktestRunner(store, command_builder=lambda *a: ["python", "-c", ""])
    app = create_app(store, runner)
    c = TestClient(app)

    assert c.get("/api/hub").json()["configured"] is False
    assert c.post("/api/hub/config", json={"name": "nb", "hub_url": "hub:8790"}).status_code == 422
    r = c.post("/api/hub/config", json={"name": " nb ", "hub_url": "http://hub:8790/", "token": "t1",
                                        "accept": True, "send": False, "max_parallel": 3})
    assert r.status_code == 200, r.text
    h = r.json()
    assert h["configured"] and h["config"]["name"] == "nb" and h["config"]["hub_url"] == "http://hub:8790"
    assert h["config"]["send"] is False and h["config"]["token"] is True
    assert hub_config.load(tmp_path / "agent.json").token == "t1"
    assert len(started) == 1 and app.state.hub_agent is started[0] and runner.workers == 3

    # prázdny token = nechať doterajší; starý agent sa zastaví a odhlási
    r = c.post("/api/hub/config", json={"name": "nb", "hub_url": "http://hub:8790", "token": "",
                                        "accept": False, "send": True, "max_parallel": 0})
    assert r.status_code == 200
    assert hub_config.load(tmp_path / "agent.json").token == "t1"
    assert started[0].stopped and started[0].byed and app.state.hub_agent is started[1]
    assert c.get("/api/hub").json()["config"]["send"] is True

    # odpojiť: config preč, agent preč
    r = c.delete("/api/hub/config")
    assert r.status_code == 200 and r.json()["configured"] is False
    assert not (tmp_path / "agent.json").exists() and app.state.hub_agent is None and started[1].byed


def test_webapp_issues_agent_token_from_hub_admin_token(monkeypatch, tmp_path: Path):
    """Karta Hub: hlavný token servera → hub vydá token agenta pre meno z formulára.
    Token agenta na to nestačí a existujúci token sa bez `replace` neprepíše."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub import client as client_mod
    from tester.hub.server import create_hub_app
    from tester.webapp.app import create_app
    from tester.webapp.runner import BacktestRunner

    state = HubState(tmp_path / "hub", token="hlavny", clock=Clock())
    hub = TestClient(create_hub_app(state))
    urls = []

    def fake_http(url, token="", timeout=30.0, **kw):
        urls.append(url)
        return FakeHttp(hub, token)

    monkeypatch.setattr(client_mod, "HubHttp", fake_http)
    store = RunStore(tmp_path / "runs")
    c = TestClient(create_app(store, BacktestRunner(store, command_builder=lambda *a: ["python", "-c", ""])))
    telo = {"name": " nb-rasto ", "hub_url": "https://hub:8790/", "admin_token": "hlavny"}

    r = c.post("/api/hub/token", json=telo)
    assert r.status_code == 200, r.text
    token = r.json()["token"]
    assert r.json()["name"] == "nb-rasto" and urls[-1] == "https://hub:8790"
    assert state.identity(token) == "nb-rasto"

    # už má token: bez replace 409, s replace nový a starý prestane platiť
    assert c.post("/api/hub/token", json=telo).status_code == 409
    r = c.post("/api/hub/token", json={**telo, "replace": True})
    assert r.status_code == 200 and state.identity(r.json()["token"]) == "nb-rasto"
    assert state.identity(token) is None

    # token agenta ani zlý token hlavný nie je; adresa musí byť URL
    assert c.post("/api/hub/token", json={**telo, "admin_token": r.json()["token"]}).status_code == 403
    assert c.post("/api/hub/token", json={**telo, "admin_token": "zle"}).status_code == 403
    assert c.post("/api/hub/token", json={**telo, "hub_url": "hub:8790"}).status_code == 422


# --------------------------------------------------------------------------- #
# live telemetria (docs/LIVE.md)
# --------------------------------------------------------------------------- #


def _live_hello(seq=1, session="a1b2c3d4"):
    return {"seq": seq, "t": 1_790_000_000_000, "k": "hello", "schema": 1, "platform": "ninjatrader",
            "account": "Sim101", "symbol": "MNQ 12-26", "tf": 3, "strategy": "ibsnet", "profile": "p",
            "session": session, "host": "PC", "tester": False, "config": {}, "instrument": {}}


def _live_bar(seq, i):
    bt = 1_790_000_000_000 + i * 180_000
    return {"seq": seq, "t": bt + 180_000, "k": "bar", "bt": bt, "o": 1.0, "h": 2.0, "l": 0.5, "c": 1.5,
            "v": 3, "ready": True, "mb": 0}


#: Ako id počíta AddOn: `MasterInstrument.Name` (`MNQ`), nie celý názov `MNQ 12-26` (`instance_symbol`).
LIVE_INST = "ninjatrader_Sim101_MNQ_3m_ibsnet"


def test_live_api_tokens_and_idempotence(tmp_path: Path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub.server import create_hub_app
    from tradebot.live.store import LiveStore

    state = HubState(tmp_path / "hub", token="hlavny", clock=Clock())
    t_srv, t_lap = state.add_token("srv"), state.add_token("lap")
    store = LiveStore(tmp_path / "live.sqlite")
    c = TestClient(create_hub_app(state, live_store=store))
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    telo = {"agent": "srv", "batches": [{"instance": LIVE_INST, "session": "a1b2c3d4",
                                          "events": [_live_hello(), _live_bar(2, 0), _live_bar(3, 1)]}]}

    assert c.post("/api/live/events", json=telo).status_code == 401
    assert c.post("/api/live/events", json=telo, headers=H(t_lap)).status_code == 403   # cudzí token
    r = c.post("/api/live/events", json=telo, headers=H(t_srv))
    assert r.status_code == 200 and r.json() == {"accepted": 3}
    # tá istá dávka znova (výpadok po prijatí): nič sa nezdvojí; správca smie pod hocikým
    assert c.post("/api/live/events", json=telo, headers=H("hlavny")).json() == {"accepted": 0}
    assert c.post("/api/live/events", json={**telo, "batches": []}, headers=H(t_srv)).json() == {"accepted": 0}
    assert c.post("/api/live/events", json={"agent": "srv", "batches": [{"instance": "", "session": "x", "events": []}]},
                  headers=H(t_srv)).status_code == 422
    # prvá videná inštancia je v logu udalostí hubu
    assert [e for e in state.events(event="live_instance")][0]["instance"] == LIVE_INST

    insts = c.get("/api/live/instances", headers=H(t_lap)).json()
    assert [i["id"] for i in insts] == [LIVE_INST] and insts[0]["agent"] == "srv" and insts[0]["symbol"] == "MNQ 12-26"
    assert c.get(f"/api/live/instances/{LIVE_INST}", headers=H(t_lap)).json()["last_session"] == "a1b2c3d4"
    assert c.get("/api/live/instances/nie-je", headers=H(t_lap)).status_code == 404
    assert c.get("/api/live/instances", headers=H("zle")).status_code == 401

    rows = c.get(f"/api/live/instances/{LIVE_INST}/events", headers=H(t_lap)).json()
    assert [r["seq"] for r in rows] == [1, 2, 3] and rows[0]["event"]["k"] == "hello"
    rows = c.get(f"/api/live/instances/{LIVE_INST}/events?after=1&kinds=bar&limit=1", headers=H(t_lap)).json()
    assert [r["seq"] for r in rows] == [2]
    snap = c.get(f"/api/live/instances/{LIVE_INST}/snapshot?bars=1", headers=H(t_lap)).json()
    assert len(snap["bars"]) == 1 and snap["bars"][0]["bt"] == _live_bar(3, 1)["bt"] and snap["instance"]["id"] == LIVE_INST
    exp = c.get("/api/live/export?after=0&limit=2", headers=H(t_lap)).json()
    assert [e["id"] for e in exp] == [1, 2] and exp[0]["agent"] == "srv"
    assert [e["id"] for e in c.get("/api/live/export?after=2", headers=H(t_lap)).json()] == [3]
    assert c.get("/api/live/export?after=-1", headers=H(t_lap)).status_code == 422

    # diery v seq a doplnenie podľa rozsahu (zrkadlo webapp)
    assert c.get("/api/live/gaps", headers=H(t_lap)).json() == []
    c.post("/api/live/events", headers=H(t_srv), json={"agent": "srv", "batches": [
        {"instance": LIVE_INST, "session": "a1b2c3d4", "events": [_live_bar(6, 4)]}]})
    assert c.get("/api/live/gaps", headers=H(t_lap)).json() == [
        {"instance": LIVE_INST, "session": "a1b2c3d4", "first": 4, "last": 5, "missing": 2}]
    assert c.get(f"/api/live/gaps?instance={LIVE_INST}x", headers=H(t_lap)).json() == []
    rng = c.get(f"/api/live/range?instance={LIVE_INST}&session=a1b2c3d4&first=2&last=6", headers=H(t_lap)).json()
    assert [r["event"]["seq"] for r in rng] == [2, 3, 6] and rng[0]["agent"] == "srv"
    assert c.get(f"/api/live/range?instance={LIVE_INST}&session=a1b2c3d4&first=2&last=6").status_code == 401


def test_live_api_sessions_and_session_param(tmp_path: Path):
    """Druhý štart stratégie = druhá session: `/sessions` ich vymenuje (najnovší prvý),
    `snapshot`/`events` so `session=` čítajú len ten jeden beh."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub.server import create_hub_app
    from tradebot.live.store import LiveStore

    state = HubState(tmp_path / "hub", token="hlavny", clock=Clock())
    t_srv = state.add_token("srv")
    store = LiveStore(tmp_path / "live.sqlite", clock=lambda: (1_790_000_000_000 + 4 * 180_000) / 1000.0)
    c = TestClient(create_hub_app(state, live_store=store))
    H = {"Authorization": f"Bearer {t_srv}"}
    bye = {"seq": 4, "t": 1_790_000_000_000 + 2 * 180_000, "k": "bye", "reason": "terminated"}
    h2 = {**_live_hello(1, "ffffffff"), "t": 1_790_000_000_000 + 2 * 180_000 + 5_000, "profile": "p2"}
    telo = {"agent": "srv", "batches": [
        {"instance": LIVE_INST, "session": "a1b2c3d4", "events": [_live_hello(), _live_bar(2, 0), _live_bar(3, 1), bye]},
        {"instance": LIVE_INST, "session": "ffffffff", "events": [h2, _live_bar(2, 1), _live_bar(3, 2)]},
    ]}
    assert c.post("/api/live/events", json=telo, headers=H).json() == {"accepted": 7}

    assert c.get("/api/live/instances/nie-je/sessions", headers=H).status_code == 404
    assert c.get(f"/api/live/instances/{LIVE_INST}/sessions").status_code == 401
    behy = c.get(f"/api/live/instances/{LIVE_INST}/sessions", headers=H).json()
    assert [b["session"] for b in behy] == ["ffffffff", "a1b2c3d4"]
    assert behy[0]["live"] is True and behy[0]["ended"] is None and behy[0]["profile"] == "p2" and behy[0]["bars"] == 2
    assert behy[1]["live"] is False and behy[1]["reason"] == "terminated" and behy[1]["ended"] == bye["t"]

    snap = c.get(f"/api/live/instances/{LIVE_INST}/snapshot?session=a1b2c3d4", headers=H).json()
    assert snap["session"] == "a1b2c3d4" and [b["bt"] for b in snap["bars"]] == [_live_bar(2, 0)["bt"], _live_bar(3, 1)["bt"]]
    assert [n["k"] for n in snap["notes"]] == ["bye"]
    snap2 = c.get(f"/api/live/instances/{LIVE_INST}/snapshot?session=ffffffff&bars=1", headers=H).json()
    assert [b["bt"] for b in snap2["bars"]] == [_live_bar(3, 2)["bt"]] and snap2["notes"] == []
    vsetko = c.get(f"/api/live/instances/{LIVE_INST}/snapshot", headers=H).json()
    assert vsetko["session"] is None and len(vsetko["bars"]) == 3
    rows = c.get(f"/api/live/instances/{LIVE_INST}/events?session=ffffffff&kinds=bar", headers=H).json()
    assert [r["seq"] for r in rows] == [2, 3] and {r["session"] for r in rows} == {"ffffffff"}


def test_hub_app_puts_live_db_next_to_state(tmp_path: Path):
    pytest.importorskip("fastapi")
    from tester.hub.server import create_hub_app

    state = HubState(tmp_path / "hub", token="t", clock=Clock())
    app = create_hub_app(state)
    assert app.state.live.path == tmp_path / "hub" / "live.sqlite"


def test_agent_work_ships_live_spool_to_hub(hub_api, tmp_path: Path, monkeypatch):
    """Agent v kole `work()` pošle spool platformy na hub, kurzor posunie až po 200 a po
    výpadku hubu nič nepošle dvakrát; platforma nainštalovaná neskôr sa chytí po minúte."""
    import json as _json

    c, state, clock = hub_api
    http = FakeHttp(c, "tajne")
    live_store = c.app.state.live
    root = tmp_path / "spool"
    root.mkdir()
    monkeypatch.setenv("TRADEBOT_LIVE_SPOOL", str(root))
    srv, runner, _ = _agent("srv", tmp_path, http)
    srv.live_cursor = tmp_path / "srv" / "live-cursor.json"

    def zapis(name, *events):
        d = root / LIVE_INST
        d.mkdir(exist_ok=True)
        with open(d / name, "ab") as fh:
            for ev in events:
                fh.write(_json.dumps(ev).encode() + b"\n")

    # prázdny koreň: shipper vznikne, ale nič neposiela
    srv.tick()
    st = srv.live_status()
    assert st["active"] and st["roots"] == [str(root)] and st["sent_total"] == 0 and st["files"] == 0
    assert srv.public()["live"]["active"]

    zapis("20260928-100000_a1b2c3d4.jsonl", _live_hello(), _live_bar(2, 0))
    srv.tick()
    assert srv.live_status()["sent_total"] == 2 and srv.live_status()["accepted_total"] == 2
    assert [i["id"] for i in live_store.instances()] == [LIVE_INST]
    assert live_store.instance(LIVE_INST)["agent"] == "srv"
    kurzor = _json.loads((tmp_path / "srv" / "live-cursor.json").read_text())
    assert list(kurzor.values()) == [(root / LIVE_INST / "20260928-100000_a1b2c3d4.jsonl").stat().st_size]

    # výpadok hubu: kurzor stojí, chyba je v stave (a work() nevyhodí nič)
    zapis("20260928-100000_a1b2c3d4.jsonl", _live_bar(3, 1))
    http.down = True
    srv.work()
    assert srv.live_status()["last_error"] and srv.live_status()["pending_bytes"] > 0
    assert live_store.cursor() == 2
    http.down = False
    srv.tick()
    assert srv.live_status()["last_error"] is None and srv.live_status()["pending_bytes"] == 0
    assert live_store.cursor() == 3 and srv.live_status()["accepted_total"] == 3
    srv.tick()
    assert live_store.cursor() == 3 and srv.live_status()["sent_total"] == 3   # nič dvakrát

    # bez koreňa (platforma nie je): shipper nie je; keď pribudne, po minúte sa chytí
    monkeypatch.delenv("TRADEBOT_LIVE_SPOOL")
    srv.clock.t += 61
    srv.tick()
    assert srv.live_status()["active"] is False
    monkeypatch.setenv("TRADEBOT_LIVE_SPOOL", str(root))
    srv.tick()
    assert srv.live_status()["active"] is False        # ešte v minútovom okne
    srv.clock.t += 61
    zapis("20260928-100000_a1b2c3d4.jsonl", _live_bar(4, 2))
    srv.tick()
    assert srv.live_status()["active"] and live_store.cursor() == 4


def test_agent_heartbeat_podla_hubu_a_strazca_spoolu(hub_api, tmp_path: Path, monkeypatch):
    """Hub v odpovedi posiela `heartbeat_seconds` a agent sa mu prispôsobí (nezmysel = config);
    strážca spoolu zobudí pomalé vlákno, keď spool narastie — bez čakania na heartbeat."""
    import json as _json

    from tester.hub import config as agent_config

    c, state, clock = hub_api
    assert state.heartbeat_seconds == agent_config.DEFAULT_HEARTBEAT == 3
    http = FakeHttp(c, "tajne")
    root = tmp_path / "spool"
    root.mkdir()
    monkeypatch.setenv("TRADEBOT_LIVE_SPOOL", str(root))
    srv, _, _ = _agent("srv", tmp_path, http)
    srv.live_cursor = tmp_path / "srv" / "live-cursor.json"
    assert srv.cfg.heartbeat_seconds == 3 and srv.heartbeat_seconds == 3

    state.heartbeat_seconds = 7
    srv.tick()
    assert srv.hub_heartbeat == 7 and srv.heartbeat_seconds == 7 and srv.public()["heartbeat_seconds"] == 7
    state.heartbeat_seconds = 0                     # mimo hraníc → config
    srv.tick()
    assert srv.hub_heartbeat is None and srv.heartbeat_seconds == 3
    srv._note_heartbeat("nie číslo")
    assert srv.heartbeat_seconds == 3

    # strážca: prvý pohľad si len zapamätá odtlačok, rast spoolu nastaví `_work`
    assert srv._live is not None                      # shipper vznikol v work() po ticku
    srv._work.clear()
    assert srv.watch_spool() is False and not srv._work.is_set()
    d = root / LIVE_INST
    d.mkdir()
    with open(d / "20260928-100000_a1b2c3d4.jsonl", "ab") as fh:
        fh.write(_json.dumps(_live_hello()).encode() + b"\n")
    assert srv.watch_spool() is True and srv._work.is_set()
    srv._work.clear()
    assert srv.watch_spool() is False                # bez rastu nič
    srv.work()                                        # pomalé vlákno pošle hneď
    assert c.app.state.live.cursor() == 1
    assert srv.watch_spool() is False                # odoslanie samo spool nemení


def test_agent_posiela_spool_vo_vlastnom_vlakne(hub_api, tmp_path: Path, monkeypatch):
    """Grafové dáta (po reštarte platforiem desaťtisíce udalostí) nesmú zdržať nasadenia ani nový kód: s vláknom
    odosielania `work()` spool neposiela, strážca budí `_ship` a kolo, ktoré vyčerpalo čítania, pýta ďalšie hneď."""
    import json as _json
    import threading

    c, state, clock = hub_api
    http = FakeHttp(c, "tajne")
    root = tmp_path / "spool"
    root.mkdir()
    monkeypatch.setenv("TRADEBOT_LIVE_SPOOL", str(root))
    srv, _, _ = _agent("srv", tmp_path, http)
    srv.live_cursor = tmp_path / "srv" / "live-cursor.json"
    srv.tick()                                        # shipper vznikne (bez vlákien posiela work())
    stoj = threading.Event()
    srv._shipper_thread = threading.Thread(target=stoj.wait, daemon=True)   # „bežiace“ vlákno odosielania
    srv._shipper_thread.start()
    try:
        assert srv.watch_spool() is False             # prvý pohľad si len zapamätá odtlačok
        d = root / LIVE_INST
        d.mkdir()
        with open(d / "20260928-100000_a1b2c3d4.jsonl", "ab") as fh:
            fh.write(_json.dumps(_live_hello()).encode() + b"\n")
            for i in range(29):
                fh.write(_json.dumps(_live_bar(2 + i, i)).encode() + b"\n")
        srv._work.clear()
        srv._ship.clear()
        assert srv.watch_spool() is True and srv._ship.is_set() and not srv._work.is_set()
        srv.work()                                    # riadiace kroky — spool nechá vláknu odosielania
        assert c.app.state.live.cursor() == 0
        srv._live.batch_events = srv._live.batch_now = 5
        srv._live.max_batches = 2
        assert srv._ship_live() is True               # backlog: kolo vyčerpalo čítania, ďalšie hneď
        assert c.app.state.live.cursor() == 10
        while srv._ship_live():
            pass
        assert c.app.state.live.cursor() == 30
    finally:
        stoj.set()


# --------------------------------------------------------------------------- #
# live nasadenia (docs/LIVE.md, fáza 2b): účty, nasadenia, heartbeat `live`
# --------------------------------------------------------------------------- #


def _deploy_hub(tmp_path: Path):
    """Hub s hlavným tokenom, agent `trade-pc` s vlastným tokenom, resolver profilov bez repozitára."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub.server import create_hub_app
    from tradebot.live.deploy import DeployStore
    from tradebot.live.store import LiveStore

    clock = Clock()
    state = HubState(tmp_path / "hub", token="hlavny", clock=clock)
    t_agent = state.add_token("trade-pc")
    live = LiveStore(tmp_path / "hub" / "live.sqlite", clock=clock)
    deploy = DeployStore(live.path, clock=clock, config_resolver=lambda s, p: {"rrRatio": 3.0, "p": p},
                         strategy_check=lambda k: k)
    c = TestClient(create_hub_app(state, live_store=live, deploy_store=deploy))
    c.post("/api/agents/register", headers={"Authorization": f"Bearer {t_agent}"},
           json={"name": "trade-pc", "instance": "i1", "cores": 4, "slots": 4, "accept": True, "send": True})
    return c, state, clock, t_agent, live


def test_live_deploy_mutacie_len_spravca_a_citanie_ktokolvek(tmp_path: Path):
    c, state, clock, t_agent, live = _deploy_hub(tmp_path)
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    ucet = {"agent": "trade-pc", "platform": "mt5", "label": "IC Demo", "login": "5012345", "server": "ICMarkets-Demo",
            "password": "tajne"}
    assert c.post("/api/live/accounts", json=ucet).status_code == 401
    assert c.post("/api/live/accounts", json=ucet, headers=H(t_agent)).status_code == 403     # token agenta
    r = c.post("/api/live/accounts?by=rasto", json=ucet, headers=H("hlavny"))
    assert r.status_code == 200
    acc = r.json()
    assert acc["id"] == "ic-demo" and acc["by"] == "rasto" and acc["secret"] is True and "tajne" not in r.text
    assert c.get("/api/live/accounts", headers=H(t_agent)).json()[0]["id"] == "ic-demo"      # čítanie hocikto
    assert c.get("/api/live/accounts/ic-demo", headers=H(t_agent)).json()["login"] == "5012345"
    assert c.get("/api/live/accounts/nie", headers=H(t_agent)).status_code == 404
    assert c.patch("/api/live/accounts/ic-demo", json={"label": "x"}, headers=H(t_agent)).status_code == 403
    assert c.patch("/api/live/accounts/nie", json={"label": "x"}, headers=H("hlavny")).status_code == 404
    assert c.patch("/api/live/accounts/ic-demo", json={"label": "IC Demo 2"}, headers=H("hlavny")).json()["label"] == "IC Demo 2"
    assert c.post("/api/live/accounts", json={"agent": "a", "platform": "mt5"}, headers=H("hlavny")).status_code == 422

    dep = {"account": "ic-demo", "strategy": "ibsnet", "symbol": "NAS100", "tf": 3, "profile": "p1"}
    assert c.post("/api/live/deployments", json=dep, headers=H(t_agent)).status_code == 403
    r = c.post("/api/live/deployments?by=rasto", json=dep, headers=H("hlavny"))
    assert r.status_code == 200
    d = r.json()
    assert d["instance"] == "mt5_5012345-ICMarkets-Demo_NAS100_3m_ibsnet" and d["config"] == {"rrRatio": 3.0, "p": "p1"}
    assert d["applied"] is None and d["live"]["seen"] is False and d["agent"] == "trade-pc"
    assert d["mode"] == "paused"                                                                          # nové = pauznuté
    assert c.post("/api/live/deployments", json=dep, headers=H("hlavny")).status_code == 409            # duplicitná inštancia
    assert c.post("/api/live/deployments", json={**dep, "account": "nie"}, headers=H("hlavny")).status_code == 404
    assert c.post("/api/live/deployments", json={**dep, "symbol": "ES", "mode": "zle"}, headers=H("hlavny")).status_code == 422
    assert c.patch(f"/api/live/deployments/{d['id']}", json={"mode": "enabled"}, headers=H(t_agent)).status_code == 403
    assert c.patch(f"/api/live/deployments/{d['id']}", json={"mode": "enabled"}, headers=H("hlavny")).json()["mode"] == "enabled"
    assert c.patch(f"/api/live/deployments/{d['id']}", json={"symbol": "ES"}, headers=H("hlavny")).status_code == 200  # ignorované pole modelu
    assert c.patch("/api/live/deployments/nie", json={"mode": "paused"}, headers=H("hlavny")).status_code == 404
    assert c.get(f"/api/live/deployments/{d['id']}", headers=H(t_agent)).json()["mode"] == "enabled"
    assert c.delete(f"/api/live/deployments/{d['id']}", headers=H(t_agent)).status_code == 403
    assert c.delete("/api/live/accounts/ic-demo", headers=H("hlavny")).status_code == 409          # má nasadenia
    assert c.delete("/api/live/accounts/ic-demo", headers=H(t_agent)).status_code == 403
    assert c.get("/api/live/audit", headers=H(t_agent)).json()[0]["action"] == "deployment_update"
    assert c.get("/api/live/audit", headers=H("zle")).status_code == 401
    assert len(state.events(event="live_deployment")) == 3      # create + 2× PATCH v logu hubu

    assert c.delete(f"/api/live/deployments/{d['id']}", headers=H("hlavny")).json() == {"id": d["id"], "deleted": False, "active": False}
    assert c.delete(f"/api/live/deployments/{d['id']}?force=true", headers=H("hlavny")).json()["deleted"] is True
    assert c.delete("/api/live/accounts/ic-demo", headers=H("hlavny")).json()["deleted"] is True
    assert c.get("/api/live/accounts", headers=H(t_agent)).json() == []


def test_live_deploy_heartbeat_nesie_pozadovany_stav_a_prijme_applied(tmp_path: Path):
    """Agent v heartbeate dostane `live` (účty so `secret`, nasadenia s `config`) len svoje; čo pošle
    v `live` (applied, secret_ack, instances, drivers) hub uloží a heslo po potvrdení zmaže."""
    c, state, clock, t_agent, live = _deploy_hub(tmp_path)
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    t_iny = state.add_token("iny-pc")
    c.post("/api/agents/register", headers=H(t_iny), json={"name": "iny-pc", "instance": "i2", "cores": 1, "slots": 1})
    c.post("/api/live/accounts", json={"agent": "trade-pc", "platform": "mt5", "label": "IC", "login": "1", "server": "S",
                                       "password": "tajne"}, headers=H("hlavny"))
    c.post("/api/live/accounts", json={"agent": "iny-pc", "platform": "ninjatrader", "label": "NT", "login": "Sim101"},
           headers=H("hlavny"))
    d = c.post("/api/live/deployments", json={"account": "ic", "strategy": "ibsnet", "symbol": "NAS100", "tf": 3, "profile": "p1"},
               headers=H("hlavny")).json()

    # starý agent (bez `live` v tele): odpoveď `live` má aj tak, nič nepadá
    hb = c.post("/api/agents/trade-pc/heartbeat", json={"jobs": []}, headers=H(t_agent)).json()
    assert [a["id"] for a in hb["live"]["accounts"]] == ["ic"] and hb["live"]["accounts"][0]["secret"] == "tajne"
    assert [x["id"] for x in hb["live"]["deployments"]] == [d["id"]] and hb["live"]["deployments"][0]["config"] == {"rrRatio": 3.0, "p": "p1"}
    hb2 = c.post("/api/agents/iny-pc/heartbeat", json={"jobs": []}, headers=H(t_iny)).json()
    assert {k: v for k, v in hb2["live"].items() if k != "store"} == {"accounts": [], "deployments": []}     # účet bez nasadenia na stroji nedostane
    assert state.live_state("trade-pc") is None

    # nový agent: applied + secret_ack + instances + drivers
    telo = {"jobs": [], "live": {
        "drivers": ["mt5"],
        "instances": [{"instance": d["instance"], "session": "a1b2c3d4", "last_t": 5, "last_bar_ms": 4, "mode": "enabled", "profile": "p1"}],
        "applied": [{"deployment": d["id"], "config_hash": d["config_hash"], "mode": "enabled", "status": "ok", "error": ""}],
        "secret_ack": ["ic"],
    }}
    hb = c.post("/api/agents/trade-pc/heartbeat", json=telo, headers=H(t_agent)).json()
    assert "secret" not in hb["live"]["accounts"][0]                       # potvrdené v tom istom heartbeate
    st = state.live_state("trade-pc")
    assert st["drivers"] == ["mt5"] and st["instances"][0]["instance"] == d["instance"] and st["reported"] == clock()
    assert c.get("/api/live/accounts/ic", headers=H(t_agent)).json()["secret_pending"] is False
    dep = c.get(f"/api/live/deployments/{d['id']}", headers=H(t_agent)).json()
    assert dep["applied"]["status"] == "ok" and dep["applied"]["config_hash"] == d["config_hash"] and dep["applied"]["agent"] == "trade-pc"
    ov = c.get("/api/status", headers=H("hlavny")).json()
    assert ov["live_instances"] == 1
    ag = {a["name"]: a for a in c.get("/api/agents", headers=H("hlavny")).json()}
    assert ag["trade-pc"]["live"] == {"drivers": ["mt5"], "instances": 1, "installed": {}, "code_update": None, "ship": None,
                                      "code_state": {"mt5": {"installed": None, "state": "unknown"}}}   # fáza 2c: bez markera
    assert ag["iny-pc"]["live"] is None
    # cudzí agent nemôže potvrdiť cudzie nasadenie
    c.post("/api/agents/iny-pc/heartbeat", json={"jobs": [], "live": {"applied": [{"deployment": d["id"], "status": "error", "error": "x"}]}},
           headers=H(t_iny))
    assert c.get(f"/api/live/deployments/{d['id']}", headers=H(t_agent)).json()["applied"]["status"] == "ok"
    # stav agenta prežije reštart hubu (state.json)
    znovu = HubState(tmp_path / "hub", token="hlavny", clock=clock)
    assert znovu.live_state("trade-pc")["drivers"] == ["mt5"]


def test_live_deploy_zoznam_spaja_applied_a_instanciu_zo_spoolu(tmp_path: Path):
    c, state, clock, t_agent, live = _deploy_hub(tmp_path)
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    c.post("/api/live/accounts", json={"agent": "trade-pc", "platform": "ninjatrader", "label": "Sim", "login": "Sim101"},
           headers=H("hlavny"))
    d = c.post("/api/live/deployments", json={"account": "sim", "strategy": "ibsnet", "symbol": "MNQ 12-26", "tf": 3, "profile": "p"},
               headers=H("hlavny")).json()
    assert d["instance"] == LIVE_INST
    # udalosti zo spoolu pod tou istou inštanciou: `live` v nasadení ožije
    t_bar = _live_bar(2, 0)
    c.post("/api/live/events", json={"agent": "trade-pc", "batches": [{"instance": LIVE_INST, "session": "a1b2c3d4",
                                                                       "events": [_live_hello(), t_bar]}]}, headers=H(t_agent))
    clock.t = t_bar["t"] / 1000.0 + 60          # minútu po poslednej udalosti → do 3 barov × 3 min
    rows = c.get("/api/live/deployments", headers=H(t_agent)).json()
    assert len(rows) == 1 and rows[0]["live"] == {"seen": True, "alive": True, "state": "live", "last_t": t_bar["t"],
                                                  "last_bar_ms": t_bar["bt"], "last_hb": None,
                                                  "session": "a1b2c3d4", "profile": "p", "host": "PC"}
    assert rows[0]["applied"] is None
    clock.t = t_bar["t"] / 1000.0 + 20 * 60      # 20 min ticho → seen, ale nie alive
    assert c.get("/api/live/deployments?agent=trade-pc", headers=H(t_agent)).json()[0]["live"]["alive"] is False
    assert c.get("/api/live/deployments?agent=nikto", headers=H(t_agent)).json() == []
    assert c.get("/api/live/deployments?account=sim", headers=H(t_agent)).json()[0]["id"] == d["id"]
    # applied s iným hashom = drift, ktorý stránka ukáže; hub ho len nesie
    c.post("/api/agents/trade-pc/heartbeat", json={"jobs": [], "live": {"applied": [
        {"deployment": d["id"], "config_hash": "stary", "mode": "enabled", "status": "ok"}]}}, headers=H(t_agent))
    row = c.get("/api/live/deployments", headers=H(t_agent)).json()[0]
    assert row["applied"]["config_hash"] == "stary" != row["config_hash"]


def test_live_deploy_ozije_z_heartbeatu_kym_udalosti_dobiehaju(tmp_path: Path):
    """Po reštarte platformy idú do hubu desaťtisíce udalostí prehratej histórie a nové ešte nedošli —
    nasadenie má byť živé hneď, ako agent v heartbeate nahlási čerstvý ping zo spoolu."""
    c, state, clock, t_agent, live = _deploy_hub(tmp_path)
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    c.post("/api/live/accounts", json={"agent": "trade-pc", "platform": "ninjatrader", "label": "Sim", "login": "Sim101"},
           headers=H("hlavny"))
    c.post("/api/live/deployments", json={"account": "sim", "strategy": "ibsnet", "symbol": "MNQ 12-26", "tf": 3, "profile": "p"},
               headers=H("hlavny")).json()
    t_bar = _live_bar(2, 0)
    c.post("/api/live/events", json={"agent": "trade-pc", "batches": [{"instance": LIVE_INST, "session": "a1b2c3d4",
                                                                       "events": [_live_hello(), t_bar]}]}, headers=H(t_agent))
    clock.t = t_bar["t"] / 1000.0 + 20 * 60      # udalosti v hube 20 min staré
    assert c.get("/api/live/deployments", headers=H(t_agent)).json()[0]["live"]["alive"] is False
    teraz = int(clock.t * 1000)
    c.post("/api/agents/trade-pc/heartbeat", json={"jobs": [], "live": {"instances": [
        {"instance": LIVE_INST, "session": "e5f6a7b8", "last_t": teraz - 2000, "last_hb": teraz - 2000,
         "last_bar_ms": teraz - 60_000, "mode": "enabled", "profile": "p"}]}}, headers=H(t_agent))
    row = c.get("/api/live/deployments", headers=H(t_agent)).json()[0]
    assert row["live"]["alive"] is True and row["live"]["state"] == "live"
    assert row["live"]["session"] == "e5f6a7b8" and row["live"]["last_hb"] == teraz - 2000 and row["live"]["host"] == "PC"
    # agent hlási starší stav než hub má z udalostí → platí hub
    c.post("/api/agents/trade-pc/heartbeat", json={"jobs": [], "live": {"instances": [
        {"instance": LIVE_INST, "session": "a1b2c3d4", "last_t": 1, "mode": "enabled", "profile": "p"}]}}, headers=H(t_agent))
    assert c.get("/api/live/deployments", headers=H(t_agent)).json()[0]["live"]["last_t"] == t_bar["t"]


def test_hub_app_deploy_store_v_tom_istom_subore_ako_live(tmp_path: Path):
    pytest.importorskip("fastapi")
    from tester.hub.server import create_hub_app

    state = HubState(tmp_path / "hub", token="t", clock=Clock())
    app = create_hub_app(state)
    assert app.state.deploy.path == app.state.live.path == tmp_path / "hub" / "live.sqlite"
    assert state.deploy is app.state.deploy


# --------------------------------------------------------------------------- #
# nový kód na stroji (docs/LIVE.md, fáza 2c): code_target, installed, code_state
# --------------------------------------------------------------------------- #


def test_live_code_target_len_spravca_dorucuje_sa_do_hotova_a_code_state(tmp_path: Path):
    c, state, clock, t_agent, live = _deploy_hub(tmp_path)
    H = lambda t: {"Authorization": f"Bearer {t}"}  # noqa: E731
    state.version = "hub1234"
    state._ancestor = lambda older, newer: (older, newer) == ("old0000", "hub1234")   # „old0000 je v histórii hub1234“
    c.post("/api/live/accounts", json={"agent": "trade-pc", "platform": "mt5", "label": "IC", "login": "1", "server": "S"},
           headers=H("hlavny"))
    d = c.post("/api/live/deployments", json={"account": "ic", "strategy": "ibsnet", "symbol": "NAS100", "tf": 3, "profile": "p1",
                                              "version": "hub1234"}, headers=H("hlavny")).json()
    assert d["version"] == "hub1234" and d["platform"] == "mt5"
    assert d["code_state"] == {"installed": None, "state": "unknown"}     # agent ešte nič nehlásil

    # požiadavka: len správca; neznámy agent 404; bez `version` = commit hubu
    body = {"force": False}
    assert c.post("/api/live/agents/trade-pc/update", json=body, headers=H(t_agent)).status_code == 403
    assert c.post("/api/live/agents/nikto/update", json=body, headers=H("hlavny")).status_code == 404
    r = c.post("/api/live/agents/trade-pc/update?by=rasto", json=body, headers=H("hlavny"))
    assert r.status_code == 200
    assert r.json()["code_target"] == {"version": "hub1234", "force": False, "requested_by": "rasto", "ts": clock()}
    assert c.get("/api/live/audit", headers=H(t_agent)).json()[0]["action"] == "code_update_request"
    assert state.events(event="code_update_request")[0]["version"] == "hub1234"

    # heartbeat: cieľ ide v `live`, kým agent nehlási `ok` pre tú verziu (blokované = ďalej sa posiela)
    hb = c.post("/api/agents/trade-pc/heartbeat", json={"jobs": []}, headers=H(t_agent)).json()
    assert hb["live"]["code_target"]["version"] == "hub1234"
    telo = {"jobs": [], "live": {"drivers": ["mt5"], "installed": {"mt5": "old0000"},
                                 "code_update": {"version": "hub1234", "status": "blocked", "reasons": ["obchoduje"], "ts": 1.0}}}
    hb = c.post("/api/agents/trade-pc/heartbeat", json=telo, headers=H(t_agent)).json()
    assert hb["live"]["code_target"]["version"] == "hub1234"
    ag = {a["name"]: a for a in c.get("/api/agents", headers=H(t_agent)).json()}["trade-pc"]
    assert ag["code_target"]["version"] == "hub1234"
    assert ag["live"]["installed"] == {"mt5": "old0000"} and ag["live"]["code_update"]["status"] == "blocked"
    assert ag["live"]["code_state"] == {"mt5": {"installed": "old0000", "state": "outdated"}}
    dep = c.get(f"/api/live/deployments/{d['id']}", headers=H(t_agent)).json()
    assert dep["code_state"] == {"installed": "old0000", "state": "outdated"}
    # nasadenie zo staršieho commitu, než má stroj: `ok` cez históriu (is_ancestor)
    c.patch(f"/api/live/deployments/{d['id']}", json={"mode": "paused", "version": "old0000"}, headers=H("hlavny"))
    c.post("/api/agents/trade-pc/heartbeat", json={"jobs": [], "live": {"drivers": ["mt5"], "installed": {"mt5": "hub1234"}}},
           headers=H(t_agent))
    assert c.get(f"/api/live/deployments/{d['id']}", headers=H(t_agent)).json()["code_state"] == {"installed": "hub1234", "state": "ok"}
    assert c.get("/api/live/deployments", headers=H(t_agent)).json()[0]["code_state"]["state"] == "ok"
    # cieľ prežije reštart hubu
    assert HubState(tmp_path / "hub", token="hlavny", clock=clock, version="hub1234").agents["trade-pc"]["code_target"]["version"] == "hub1234"

    # `ok` pre cieľovú verziu = cieľ zmizne, log udalostí to zapíše
    telo["live"]["installed"] = {"mt5": "hub1234"}
    telo["live"]["code_update"] = {"version": "hub1234", "status": "ok", "ts": 2.0, "platforms": {"mt5": {"status": "ok"}}}
    hb = c.post("/api/agents/trade-pc/heartbeat", json=telo, headers=H(t_agent)).json()
    assert "code_target" not in hb["live"]
    assert state.events(event="code_update_done")[0]["agent"] == "trade-pc"
    ag = {a["name"]: a for a in c.get("/api/agents", headers=H(t_agent)).json()}["trade-pc"]
    assert ag["code_target"] is None and ag["live"]["code_state"]["mt5"]["state"] == "ok"

    # `ok` pre inú verziu cieľ nezmaže; zrušenie len správca
    c.post("/api/live/agents/trade-pc/update", json={"version": "zzz9999", "force": True}, headers=H("hlavny"))
    c.post("/api/agents/trade-pc/heartbeat", json=telo, headers=H(t_agent))
    assert state.agents["trade-pc"]["code_target"] == {"version": "zzz9999", "force": True, "requested_by": "*", "ts": clock()}
    assert c.delete("/api/live/agents/trade-pc/update", headers=H(t_agent)).status_code == 403
    assert c.delete("/api/live/agents/trade-pc/update", headers=H("hlavny")).json()["code_target"] is None
    assert c.delete("/api/live/agents/nikto/update", headers=H("hlavny")).status_code == 404
    # bez verzie hubu (mimo gitu) a bez `version` v tele: 422
    state.version = ""
    assert c.post("/api/live/agents/trade-pc/update", json={}, headers=H("hlavny")).status_code == 422


# --------------------------------------------------------------------------- #
# ručný reštart hubu: agenti, čo sa nevrátia, drain, čakanie zadávateľa
# --------------------------------------------------------------------------- #


def test_hub_restart_requeues_jobs_of_agents_that_never_come_back(tmp_path: Path):
    """Po reštarte hubu sú všetci agenti offline, kým sa neohlásia. Kto sa neohlási do
    `agent_timeout`, jeho výpočty idú späť do fronty (alebo zlyhajú) — inak by ostali
    `running` navždy. Kto sa vráti, počíta ďalej, a neskorý návrat si výpočet vezme späť."""
    clock = Clock()
    state = HubState(tmp_path / "hub", clock=clock)
    _reg(state, "srv", cores=2, slots=2)
    a = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    b = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    _reg(state, "srv2", cores=1, slots=1)
    c = state.submit(kind="backtest", payload=_payload(), submitter="lap")   # srv je plný
    state.heartbeat("srv", {"jobs": [{"id": a["id"]}, {"id": b["id"]}]})
    state.heartbeat("srv2", {"jobs": [{"id": c["id"]}]})
    assert [state.job(j["id"])["agent"] for j in (a, b, c)] == ["srv", "srv", "srv2"]

    clock.t += 5                                 # hub zhodený a zdvihnutý
    znova = HubState(tmp_path / "hub", clock=clock)
    clock.t += 2
    znova.heartbeat("srv2", {"jobs": [{"id": c["id"]}]})
    assert znova.job(a["id"])["status"] == "running"     # ešte čaká, či sa srv vráti
    clock.t += znova.agent_timeout
    znova.heartbeat("srv2", {"jobs": [{"id": c["id"]}]})
    assert znova.job(a["id"])["status"] == "queued"      # frontu dovolil -> znova
    assert "po reštarte hubu" in znova.job(a["id"])["notes"][-1]
    assert znova.job(b["id"])["status"] == "failed"      # nedovolil -> chyba, neskorý výsledok ho oživí
    assert znova.job(c["id"])["status"] == "running"     # srv2 sa vrátil a počíta ďalej
    # srv sa vráti neskoro a stále počíta: výpočet z fronty si vezme späť (nikto iný naň nesadol)
    _reg(znova, "srv", cores=2, slots=2, instance="i2")
    znova.heartbeat("srv", {"jobs": [{"id": a["id"]}, {"id": b["id"]}]})
    assert znova.job(a["id"])["status"] == "running" and znova.job(a["id"])["agent"] == "srv"


def test_manual_drain_lets_running_jobs_finish_then_stops(hub):
    """`python -m tester.hub drain`: nové výpočty len do fronty, bežiace dobehnú; so `stop`
    hub skončí, až keď nič nepočíta. Po reštarte drain nie je a fronta sa rozdelí."""
    from tester.hub.update import DrainWatch

    state, clock = hub
    _reg(state)
    beh = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.heartbeat("srv", {"jobs": [{"id": beh["id"]}]})
    koniec: list[bool] = []
    watch = DrainWatch(state, quit=lambda: koniec.append(True))
    assert watch.tick() is False                          # bez drainu nič

    d = state.start_drain(by="admin")
    assert d["waiting_for"] == 1 and not d["stop"] and state.draining
    with pytest.raises(NoCapacity, match="drain"):
        state.submit(kind="backtest", payload=_payload(), submitter="lap")
    caka = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    assert state.heartbeat("srv", {"jobs": [{"id": beh["id"]}]})["assign"] == []
    assert state.job(caka["id"])["status"] == "queued"
    assert state.overview()["drain"]["waiting_for"] == 1
    assert watch.tick() is False                          # bez `stop` hub nekončí sám

    state.start_drain(stop=True)
    assert watch.tick() is False and not koniec           # ešte sa počíta
    state.result(beh["id"], b"", status="done", agent="srv")
    assert state.busy() == []
    assert watch.tick() is True and koniec == [True]

    # zrušenie drainu: hub zas prideľuje z fronty
    state.stop_drain(by="admin")
    assert state.drain is None and state.job(caka["id"])["status"] == "assigned"
    # drain sa na disk nepíše — hub po reštarte prideľuje
    state.start_drain()
    znova = HubState(state.root, token="tajne", clock=clock)
    assert znova.drain is None and not znova.draining


def test_drain_api_is_for_admin_only(hub_api):
    from tester.hub.client import HubClient, HubError

    c, state, _ = hub_api
    t_srv = state.add_token("srv")
    with pytest.raises(HubError) as exc:
        HubClient(FakeHttp(c, t_srv), "srv").drain()
    assert exc.value.status == 403
    admin = HubClient(FakeHttp(c, "tajne"), "spravca")
    d = admin.drain(stop=True)
    assert d["stop"] and d["by"] == "spravca" and state.draining
    assert admin.status()["drain"]["waiting_for"] == 0
    assert admin.undrain() is None and not state.draining


def test_wait_survives_hub_outage():
    """`cli run --remote` čaká ďalej, keď sa hub reštartuje — výpočet beží na agentovi."""
    from tester.hub.client import HubClient, HubError

    odpovede: list[Any] = [OSError("connection refused"), HubError(502, "Bad Gateway"),
                           {"id": "x", "status": "running"}, OSError("reset"),
                           {"id": "x", "status": "done"}]

    class Http:
        def get(self, path):
            r = odpovede.pop(0)
            if isinstance(r, Exception):
                raise r
            return r

    vypadky: list[int] = []
    stavy: list[str] = []
    job = HubClient(Http(), "lap").wait("x", on_tick=lambda j: stavy.append(j["status"]),
                                        sleep=lambda s: None, on_outage=lambda e, n: vypadky.append(n))
    assert job["status"] == "done" and stavy == ["running", "done"]
    assert vypadky == [1, 2, 1]
    # zlý token nie je výpadok — to by sa čakalo navždy
    odpovede[:] = [HubError(401, "zly token")]
    with pytest.raises(HubError):
        HubClient(Http(), "lap").wait("x", sleep=lambda s: None)



def test_restart_agenta_uprostred_vypoctu_ho_vrati_do_fronty(hub_api, tmp_path: Path):
    """Audit N-HUB-1: agent sa reštartuje uprostred behu (nový runner, run.json ešte nie je) — výpočet sa nesmie
    odovzdať ako failed s prázdnou chybou; hub ho vráti do fronty a ten istý agent ho znova prijme."""
    from tester.hub.client import HubClient

    c, state, clock = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, store = _agent("srv", tmp_path, http)
    srv.tick()
    job = HubClient(http, "lap").submit("backtest", _payload(), queue=True)
    srv.tick()
    runner.start_run(next(iter(runner.jobs)))
    srv.tick()
    assert state.job(job["id"])["status"] == "running"

    # reboot: nový proces agenta (iná inštancia) s tým istým stavom na disku, ale prázdnym runnerom;
    # hub ho pustí, až keď starý proces odpíše (timeout) - vtedy výpočet vráti do fronty
    clock.t += state.agent_timeout + 1
    srv2, runner2, _ = _agent("srv", tmp_path, http, runner=FakeRunner(store), clock=clock)
    for _ in range(3):
        srv2.tick()
    j = state.job(job["id"])
    assert j["status"] in ("assigned", "running") and not j.get("error"), j
    assert j["attempts"] == 2 and len(runner2.jobs) == 1          # druhý pokus u toho istého agenta
    assert job["id"] in srv2.state.computing


def test_heartbeat_druheho_procesu_s_rovnakym_menom_odmietne(hub):
    """Audit N-HUB-2: proces s iným `instance`, kým pôvodný žije, nedostane jeho výpočty."""
    from tester.hub.state import NameTaken

    state, _ = hub
    _reg(state, instance="i1")
    state.heartbeat("srv", {"instance": "i1", "jobs": []})
    with pytest.raises(NameTaken):
        state.heartbeat("srv", {"instance": "i2", "jobs": []})
    assert state.agents["srv"]["instance"] == "i1"


def test_zlyhanie_zapisu_stavu_je_viditelne(hub, monkeypatch):
    """Audit N-HUB-3: plný disk — hub beží ďalej, ale chyba je v prehľade a v udalostiach."""
    from tester.hub import state as state_mod

    state, _ = hub
    _reg(state)

    def pad(*a, **k):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(state_mod.os, "replace", pad)
    state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    assert "No space" in state.overview()["persist_error"]["error"]
    monkeypatch.undo()
    state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    assert state.overview()["persist_error"] is None


def test_neskory_vysledok_po_vrateni_pri_accept_false(hub):
    """Audit N-HUB-4: agent výpočet vzal a potom vypol `accept` — hub ho vráti do fronty, ale neskorý výsledok
    od neho prijme (nie 403)."""
    state, _ = hub
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap", queue=True)
    state.heartbeat("srv", {"accept": False, "jobs": []})
    assert state.job(job["id"])["status"] == "queued"
    out = state.result(job["id"], b"zip", status="done", agent="srv", run_ids=["r1"])
    assert out["status"] == "done"


def test_fast_forward_odmietne_strom_s_necommitnutymi_zmenami(tmp_path: Path, monkeypatch):
    """`hub serve --update` na vývojárskom klone: reset --hard by zmazal rozpracovaný kód (audit N-HUB-6)."""
    import subprocess

    from tester.hub import update as upd

    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    (tmp_path / "kod.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "kod.py")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "init")
    (tmp_path / "kod.py").write_text("x = 2\n", encoding="utf-8")
    monkeypatch.setattr(upd, "REPO", tmp_path)
    out = upd.fast_forward()
    assert not out["ok"] and "kod.py" in out["output"]
    assert (tmp_path / "kod.py").read_text(encoding="utf-8") == "x = 2\n"


def test_fast_forward_prepne_pravidla_hubu_pred_resetom(tmp_path: Path, monkeypatch):
    """Nový commit presunie súbory do adresára, ktorý jeho `HUB_RULES` vyraďujú: klon hubu ich po aktualizácii
    nesmie mať v strome (pred opravou reset bežal so starými pravidlami a stiahol 1,8 GB sviečok)."""
    import shutil
    import subprocess

    from tester.hub import sparse
    from tester.hub import update as upd

    if not shutil.which("git"):
        pytest.skip("bez gitu")
    origin, klon = tmp_path / "origin", tmp_path / "klon"

    def git(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True,
                              capture_output=True, text=True)

    def zapis(rel, text):
        f = origin / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")

    origin.mkdir()
    git(origin, "init", "-q", "-b", "main")
    zapis("tester/hub/sparse.py", 'HUB_RULES = ("/*", "!/data_archive/**")\n')
    zapis("data_archive/btc.feather", "x")
    zapis("kod.py", "x = 1\n")
    git(origin, "add", "-A")
    git(origin, "commit", "-qm", "1")
    git(tmp_path, "clone", "-q", str(origin), str(klon))
    assert sparse.apply(["/*", "!/data_archive/**"], filter_blobs=False, repo=str(klon))["ok"]

    # presun pod data/ a pravidlá na novú cestu
    git(origin, "mv", "data_archive", "data")
    zapis("tester/hub/sparse.py", 'BALLAST = ("/tester/runs/**",)\n'
          'HUB_RULES = ("/*", "!/data/**", *(f"!{p}" for p in BALLAST))\n')
    git(origin, "commit", "-qam", "2")

    monkeypatch.setattr(upd, "REPO", klon)
    out = upd.fast_forward()
    assert out["ok"], out["output"]
    assert (klon / "kod.py").exists()
    assert not (klon / "data").exists()
    assert sparse.show(repo=str(klon))["rules"] == ["/*", "!/data/**", "!/tester/runs/**"]
    assert sparse.hub_rules_at("HEAD", repo=str(klon)) == ["/*", "!/data/**", "!/tester/runs/**"]


def test_sparse_migrate_legacy_rewrites_old_data_paths(monkeypatch):
    """Klon nastavený pred presunom pod `data/` dostane tie isté pravidlá na nové cesty; nový klon nič."""
    from tester.hub import sparse

    stare = ["/*", "!/data_archive/**", "/data_archive/tester/binance/**", "!/tester/runs/**"]
    volane = []
    monkeypatch.setattr(sparse, "show", lambda repo=None: {"rules": list(stare)})
    monkeypatch.setattr(sparse, "apply", lambda rules, **kw: volane.append((list(rules), kw)) or {"ok": True})
    assert sparse.migrate_legacy() == {"ok": True}
    assert volane == [(["/*", "!/data/archive/**", "/data/archive/tester/binance/**", "!/tester/runs/**"],
                       {"filter_blobs": False, "repo": None})]
    monkeypatch.setattr(sparse, "show", lambda repo=None: {"rules": sparse.build_rules(["binance"])})
    assert sparse.migrate_legacy() is None


def test_heartbeat_s_live_hlasenim_neprepise_stav_zakazdym(tmp_path: Path, monkeypatch):
    """Audit M-HUB-1: `live` z heartbeatu nesie čas hlásenia, takže odtlačok stavu bol zakaždým iný a lenivý
    zápis sa neuplatnil — `state.json` sa pod globálnym zámkom prepisoval pri každom heartbeate každého stroja.
    Zmena, na ktorej záleží (agent prestal prijímať), ide na disk ďalej hneď."""
    state = HubState(tmp_path)
    state.register("pc", instance="i1", cores=4, slots=2, accept=True, send=True, version="v1")
    zapisy: list[bool] = []
    povodny = state._save
    monkeypatch.setattr(state, "_save", lambda lazy=False: zapisy.append(lazy) or povodny(lazy))
    telo = {"instance": "i1", "jobs": [], "live": {"drivers": ["mt5"], "instances": [{"id": "x", "pos": 0}], "applied": []}}
    for i in range(10):
        telo["live"]["instances"][0]["pos"] = i            # telemetria sa mení s každým heartbeatom
        state.heartbeat("pc", telo)
    # prvý prinesie drivery (zmena, zápis hneď); ďalšie menia len telemetriu — lenivo, najviac raz za LAZY_SAVE_SECONDS
    assert zapisy == [False] + [True] * 9
    state.heartbeat("pc", {**telo, "accept": False})
    assert zapisy[-1] is False                              # zmena agenta = zápis hneď


def test_opakovane_zadanie_s_tym_istym_request_id_neda_druhy_vypocet(hub):
    """Audit M-HUB-5: timeout alebo reset spojenia po tom, čo hub zadanie prijal, a opakovaný pokus klienta dal
    ten istý výpočet dvakrát. S `request_id` hub vráti výpočet, ktorý už má; klient ho posiela sám a prechodnú
    chybu skúsi znova s tým istým id."""
    from tester.hub.client import HubClient, HubError, retry_delay

    state, _clock = hub
    _reg(state)
    prvy = state.submit(kind="backtest", payload=_payload(), submitter="srv", queue=True, request_id="abc")
    druhy = state.submit(kind="backtest", payload=_payload(), submitter="srv", queue=True, request_id="abc")
    assert druhy["id"] == prvy["id"] and len(state.jobs) == 1
    assert state.submit(kind="backtest", payload=_payload(), submitter="srv", queue=True, request_id="iny")["id"] != prvy["id"]
    assert state.submit(kind="backtest", payload=_payload(), submitter="srv", queue=True)["id"] not in (prvy["id"],)
    assert len(state.jobs) == 3                                          # bez id ako doteraz: každé zadanie nové

    class Http:
        def __init__(self):
            self.telo, self.padne = [], 2

        def post(self, path, body=None):
            self.telo.append(body)
            if self.padne:
                self.padne -= 1
                raise HubError(503, "hub sa reštartuje")
            return state.submit(**{k: v for k, v in body.items()})

    http = Http()
    klient = HubClient(http, "srv")
    klient.sleep = lambda s: None
    job = klient.submit("backtest", _payload(), queue=True)
    assert len(http.telo) == 3 and len({t["request_id"] for t in http.telo}) == 1 and job["status"]
    http.padne = 1
    http.post = lambda path, body=None: (_ for _ in ()).throw(HubError(422, "zlé zadanie"))
    with pytest.raises(HubError):                                        # trvalá chyba sa neopakuje
        klient.submit("backtest", _payload(), queue=True)

    # pauza pri výpadku rastie a má rozptyl, pri úspechu je to základ (N-HUB-13)
    assert retry_delay(3, 0) == 3.0
    assert [round(retry_delay(3, n, rnd=lambda: 0.5), 1) for n in (1, 2, 3, 4, 9)] == [3.0, 6.0, 12.0, 15.0, 15.0]
    assert retry_delay(3, 3, rnd=lambda: 0.0) == pytest.approx(9.6) and retry_delay(3, 3, rnd=lambda: 1.0) == pytest.approx(14.4)


# --------------------------------------------------------------------------- #
# audit 9. 11. 2026 — zvyšky N-HUB-3, 7, 8, 10 až 13, 15, M-HUB-8, M-HUB-10 a N-WEB-8 (agent)
# --------------------------------------------------------------------------- #


def test_stav_sa_zapisuje_mimo_zamku_a_po_navrate_metody_je_na_disku(hub, monkeypatch):
    """Audit N-HUB-7 (zvyšok): pod zámkom sa stav len zoserializuje, na disk ide až po jeho uvoľnení — a kto
    metódu hubu zavolal, má po jej návrate stav na disku ako doteraz."""
    from tester.hub import state as state_mod

    state, _ = hub
    hlbka_zamku = []
    povodny = state_mod.write_text_atomic

    def zapis(path, text, **kw):
        hlbka_zamku.append(state._lock._depth)
        return povodny(path, text, **kw)

    monkeypatch.setattr(state_mod, "write_text_atomic", zapis)
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    assert hlbka_zamku and set(hlbka_zamku) == {0}
    assert json.loads(state.state_file.read_text(encoding="utf-8"))["jobs"][job["id"]]["status"] == "assigned"
    assert HubState(state.root, token="tajne").jobs[job["id"]]["agent"] == "srv"


def test_health_ukaze_ze_hub_bezi_z_pamati_a_log_udalosti_nezlyha_potichu(hub_api, monkeypatch, caplog):
    """Audit N-HUB-3 (zvyšok): `/api/health` nesie `persist_error`; zlyhaný zápis `events.jsonl` je vidno."""
    from tester.hub import events as events_mod
    from tester.hub import state as state_mod

    c, state, _ = hub_api
    assert c.get("/api/health").json() == {"ok": True, "hub": True, "online": 0, "persist_error": None,
                                           "events_error": None, "live_error": None}

    def pad(*a, **k):
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as m:
        m.setattr(state_mod.os, "replace", pad)
        _reg(state)
        h = c.get("/api/health").json()
        assert h["ok"] and h["online"] == 1 and h["persist_error"]["error"] == "OSError" and h["persist_error"]["at"]
    _reg(state)
    assert c.get("/api/health").json()["persist_error"] is None

    with monkeypatch.context() as m:
        m.setattr(events_mod, "open", pad, raising=False)
        state.log("skuska_bez_disku")
        assert state.events(limit=1)[0]["event"] == "skuska_bez_disku"          # v pamäti ostáva
        assert "No space" in state.overview()["events_error"]["error"]
        assert c.get("/api/health").json()["events_error"]["error"] == "OSError"
        assert "log udalostí" in caplog.text
    state.log("skuska_s_diskom")
    assert state.overview()["events_error"] is None


def test_chyba_live_db_nezhodi_heartbeat(hub):
    """Audit N-HUB-12: chyba sqlite v live DB nesmie dať 500 všetkým heartbeatom — idú ďalej bez `live`."""
    import sqlite3

    state, _ = hub

    class Deploy:
        zla = True

        def agents(self):
            return []

        def _mozno(self):
            if self.zla:
                raise sqlite3.OperationalError("database is locked")

        def report_applied(self, *a, **k):
            self._mozno()

        def desired_for_agent(self, name):
            self._mozno()
            return {"deployments": [], "accounts": []}

    state.deploy = Deploy()
    _reg(state)
    telo = {"instance": "i1", "live": {"instances": [], "applied": []}}
    out = state.heartbeat("srv", telo)
    assert "live" not in out and out["assign"] == [] and state.agents["srv"]["online"]
    assert "database is locked" in state.overview()["live_error"]["error"]
    state.heartbeat("srv", telo)
    assert len(state.events(event="live_db_error")) == 1                        # raz, nie pri každom heartbeate
    assert state.health()["live_error"]["error"] == "OperationalError"
    state.deploy.zla = False
    assert state.heartbeat("srv", telo)["live"] == {"deployments": [], "accounts": []}
    assert state.overview()["live_error"] is None and len(state.events(event="live_db_ok")) == 1


def test_vysledok_najprv_zip_mimo_zamku_a_az_potom_zmena_vypoctu(hub, monkeypatch):
    """Audit N-HUB-8 (zvyšok): zlyhaný zápis zipu nenechá výpočet zmenený; zip sa píše mimo zámku stavu."""
    from tester.hub import state as state_mod

    state, clock = hub
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.heartbeat("srv", {"instance": "i1", "jobs": [{"id": job["id"], "status": "running"}]})
    clock.t += 100
    assert state.list_jobs()[0]["status"] == "failed"                            # agent sa odmlčal
    pred = dict(state.jobs[job["id"]])
    hlbka_zamku = []
    povodny = state_mod.write_bytes_atomic
    plny_disk = [True]

    def zapis(path, data):
        hlbka_zamku.append(state._lock._depth)
        if plny_disk[0]:
            raise OSError(28, "No space left on device")
        return povodny(path, data)

    monkeypatch.setattr(state_mod, "write_bytes_atomic", zapis)
    with pytest.raises(OSError):
        state.result(job["id"], b"PK", status="done", agent="srv")
    assert state.jobs[job["id"]] == pred and "late" not in pred                  # výpočet ostal, ako bol
    assert not state.result_path(job["id"]).exists() and list(state.result_path(job["id"]).parent.iterdir()) == []
    assert state.events(event="job_result_write_failed")[0]["job"] == job["id"]
    plny_disk[0] = False
    j = state.result(job["id"], b"PK", status="done", agent="srv")
    assert j["status"] == "done" and j["late"] and j["has_result"] and state.result_path(job["id"]).read_bytes() == b"PK"
    assert set(hlbka_zamku) == {0}
    assert [p.name for p in state.result_path(job["id"]).parent.iterdir()] == [f"{job['id']}.zip"]


def test_nevyzdvihnuty_vysledok_po_case_platnosti_prepadne_s_udalostou(tmp_path: Path, monkeypatch):
    """Audit N-HUB-11: nevyzdvihnutý výsledok so zipom neostáva navždy — a neprepadne potichu."""
    from tester.hub.state import DEFAULT_RESULT_TTL_DAYS, JobGone

    clock = Clock()
    state = HubState(tmp_path / "hub", token="tajne", clock=clock, result_ttl_seconds=10 * 86400)
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    state.result(job["id"], b"PK", status="done", agent="srv", run_ids=["20260901-000001-aaaaaa"])
    clock.t += 9 * 86400
    assert [j["id"] for j in state.list_jobs()] == [job["id"]] and state.result_path(job["id"]).exists()
    clock.t += 2 * 86400
    assert state.list_jobs() == [] and not state.result_path(job["id"]).exists()
    ev = state.events(event="job_result_expired")
    assert len(ev) == 1 and ev[0]["job"] == job["id"] and ev[0]["submitter"] == "lap"
    assert ev[0]["run_ids"] == ["20260901-000001-aaaaaa"] and ev[0]["ttl_days"] == 10
    with pytest.raises(JobGone):                                                 # hub vie, že ho vybavil
        state.result(job["id"], b"PK", status="done", agent="srv")

    # 0 = nikdy; bez nastavenia štedrá predvoľba, z prostredia TRADEBOT_HUB_RESULT_TTL_DAYS
    nikdy = HubState(tmp_path / "hub0", token="tajne", clock=clock, result_ttl_seconds=0)
    _reg(nikdy)
    j0 = nikdy.submit(kind="backtest", payload=_payload(), submitter="lap")
    nikdy.result(j0["id"], b"PK", status="done", agent="srv")
    clock.t += 400 * 86400
    assert [j["id"] for j in nikdy.list_jobs()] == [j0["id"]]
    monkeypatch.delenv("TRADEBOT_HUB_RESULT_TTL_DAYS", raising=False)
    assert HubState(tmp_path / "hub1", version="x").result_ttl_seconds == DEFAULT_RESULT_TTL_DAYS * 86400 >= 14 * 86400
    monkeypatch.setenv("TRADEBOT_HUB_RESULT_TTL_DAYS", "2")
    assert HubState(tmp_path / "hub2", version="x").result_ttl_seconds == 2 * 86400


def test_prilis_velky_vysledok_hub_odmietne(hub_api, monkeypatch):
    """Audit N-HUB-15: telo výsledku má strop — jeden POST nezaplní hubu pamäť."""
    c, state, _ = hub_api
    h = {"Authorization": "Bearer tajne"}
    _reg(state)
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    url = f"/api/jobs/{job['id']}/result?status=done&agent=srv"
    monkeypatch.setenv("TRADEBOT_HUB_RESULT_MAX_MB", "0.001")                    # ~1 kB
    r = c.post(url, content=b"x" * 5000, headers=h)
    assert r.status_code == 413 and "TRADEBOT_HUB_RESULT_MAX_MB" in r.json()["detail"]
    assert state.jobs[job["id"]]["status"] == "assigned" and not state.result_path(job["id"]).exists()
    assert state.events(event="job_result_too_big")[0]["bytes"] == 5000
    assert c.post(url, content=b"PK", headers=h).json()["status"] == "done"       # malý prejde
    monkeypatch.setenv("TRADEBOT_HUB_RESULT_MAX_MB", "0")                        # 0 = bez stropu
    job2 = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    assert c.post(f"/api/jobs/{job2['id']}/result?status=done&agent=srv", content=b"x" * 5000, headers=h).status_code == 200


def test_unpack_runs_odmietne_zip_bombu(tmp_path: Path, monkeypatch):
    """Audit N-HUB-15: rozbalená veľkosť sa overí z hlavičiek zipu skôr, než sa čokoľvek zapíše."""
    from tester.hub import transfer

    store = RunStore(tmp_path / "runs")
    store.save(_rec("20260901-000001-aaaaaa"))
    data = pack_runs(store.root, ["20260901-000001-aaaaaa"])
    assert unpack_runs(data, tmp_path / "dobre") == ["20260901-000001-aaaaaa"]
    monkeypatch.setattr(transfer, "UNPACK_MAX_BYTES", 10)
    with pytest.raises(ValueError, match="nerozbaľujem"):
        unpack_runs(data, tmp_path / "ciel")
    assert not (tmp_path / "ciel").exists()


def test_heartbeat_ma_kratky_timeout_pod_limitom_hubu(tmp_path: Path):
    """Audit M-HUB-8: jeden zaseknutý heartbeat (odpoveď + pokusy o spojenie) sa musí zmestiť hlboko pod
    `agent_timeout` hubu; zipy a dávky spoolu ostávajú na dlhom timeoute."""
    from tester.hub import agent as agent_mod
    from tester.hub.agent import HubAgent
    from tester.hub.client import CONNECT_ATTEMPTS
    from tester.hub.state import DEFAULT_AGENT_TIMEOUT

    cfg = AgentConfig(name="srv", hub_url="http://127.0.0.1:9", token="t")
    a = HubAgent(cfg, None, RunStore(tmp_path / "runs"), state_path=tmp_path / "state.json", version="abc")
    assert a._hb_http is not a.http and a._hb_http.timeout == agent_mod.HEARTBEAT_TIMEOUT and a.http.timeout == 30.0
    assert a._hb_http.timeout + CONNECT_ATTEMPTS * a._hb_http.connect_timeout <= DEFAULT_AGENT_TIMEOUT / 2
    # podstrčené spojenie (testy, webapp) sa použije na všetko
    http = object()
    assert HubAgent(cfg, None, RunStore(tmp_path / "runs"), http=http, state_path=tmp_path / "s2.json",
                    version="abc")._hb_http is http


def test_gitcode_version_sa_nepyta_gitu_kym_sa_head_nepohol(tmp_path: Path, monkeypatch):
    """Audit M-HUB-8: `tick()` volá `gitcode.version()` každé 3 s — podproces `git` len keď sa HEAD zmenil."""
    import subprocess
    from tester.hub import gitcode

    def git(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path,
                              capture_output=True, text=True, check=True).stdout.strip()

    def commit(msg):
        (tmp_path / "f.txt").write_text(msg, encoding="utf-8")
        git("add", "f.txt")
        git("commit", "-m", msg)

    git("init", "-b", "main")
    commit("prvy")
    monkeypatch.setattr(gitcode, "REPO", tmp_path)
    gitcode._short_cache.clear()
    volania = []
    povodny = gitcode._git
    monkeypatch.setattr(gitcode, "_git", lambda *a: volania.append(a) or povodny(*a))
    assert gitcode._head_sha() == git("rev-parse", "HEAD")
    prvy = gitcode.version()
    assert prvy == git("rev-parse", "--short", "HEAD") and gitcode.version() == prvy and len(volania) == 1
    commit("druhy")                                                              # HEAD sa pohol → git ešte raz
    druhy = gitcode.version()
    assert druhy == git("rev-parse", "--short", "HEAD") != prvy and gitcode.version() == druhy and len(volania) == 2
    git("pack-refs", "--all")                                                    # ref len v packed-refs
    assert gitcode._head_sha() == git("rev-parse", "HEAD") and gitcode.version() == druhy and len(volania) == 2
    git("checkout", "--detach", "HEAD~1")                                        # odpojený HEAD
    assert gitcode.version() == prvy and len(volania) == 2
    monkeypatch.setattr(gitcode, "REPO", tmp_path / "nie-je-git")                # mimo gitu ako doteraz
    assert gitcode._head_sha() is None


def test_agent_strazi_svoje_vlakna(hub_api, tmp_path: Path, monkeypatch, caplog):
    """Audit M-HUB-10: mŕtve vlákno agenta sa spustí znova a je to vidno (log, `public()`)."""
    import threading

    from tester.hub import agent as agent_mod

    c, _, _ = hub_api
    srv, _, _ = _agent("srv", tmp_path, FakeHttp(c, "tajne"))
    assert srv.supervise() == []                                                 # pred `start()` sa nestráži
    konce = {loop: threading.Event() for _, loop, _ in agent_mod.THREADS}
    for loop, koniec in konce.items():
        monkeypatch.setattr(srv, loop, lambda k=koniec: k.wait(30), raising=False)
    try:
        srv._started = True
        assert srv._ensure_threads() == []
        vlakna = {attr: getattr(srv, attr) for attr, _, _ in agent_mod.THREADS}
        assert all(t.is_alive() for t in vlakna.values()) and srv.supervise() == []
        konce["_work_loop"].set()                                                # pomalé vlákno umrie
        vlakna["_worker"].join(5)
        konce["_work_loop"].clear()
        assert srv.supervise() == ["hub-agent-work"]
        assert srv._worker is not vlakna["_worker"] and srv._worker.is_alive() and srv._thread is vlakna["_thread"]
        assert srv.public()["thread_restarts"] == {"hub-agent-work": 1} and "hub-agent-work umrelo" in caplog.text
        assert srv.supervise() == []
    finally:
        srv._stop.set()
        for koniec in konce.values():
            koniec.set()
    assert srv.supervise() == []                                                 # po `stop()` sa nič nespúšťa


def test_pokazeny_stav_agenta_je_vidno(hub_api, tmp_path: Path, caplog):
    """Audit M-HUB-10: pokazený `agent_state.json` sa odloží a agent povie, čo tým stratil — nie tichý prázdny stav."""
    c, _, _ = hub_api
    (tmp_path / "srv").mkdir()
    (tmp_path / "srv" / "state.json").write_text('{"computing": {"abc": ', encoding="utf-8")
    srv, _, _ = _agent("srv", tmp_path, FakeHttp(c, "tajne"))
    assert srv.state.computing == {} and "pokazený" in srv.public()["state_error"]
    assert "zabudol, čo počítal" in caplog.text
    assert len(list((tmp_path / "srv").glob("state.json.corrupt-*"))) == 1
    lap, _, _ = _agent("lap", tmp_path, FakeHttp(c, "tajne"))                    # prvý štart nie je chyba
    assert lap.public()["state_error"] is None and lap.public()["thread_restarts"] == {}


def test_stav_agenta_sa_meni_len_pod_zamkom(hub_api, tmp_path: Path):
    """Audit N-HUB-10: `computing`/`sent`/`undelivered` a ich záznamy mení heartbeat aj pomalé vlákno — každá
    zmena musí byť pod zámkom stavu, inak zápis stavu z druhého vlákna padá na `dictionary changed size`."""
    from tester.hub.client import HubClient

    c, state, _ = hub_api
    http = FakeHttp(c, "tajne")
    srv, runner, _ = _agent("srv", tmp_path, http)
    lap, _, lap_store = _agent("lap", tmp_path, http, accept=False)
    porusenia: list[str] = []

    def strazeny(agent):
        class Strazeny(dict):
            def _pod_zamkom(self, co):
                if not agent._state_lock._is_owned():
                    porusenia.append(f"{agent.cfg.name}: {co}")

            def __setitem__(self, k, v):
                self._pod_zamkom(f"[{k}] =")
                super().__setitem__(k, Strazeny(v) if type(v) is dict else v)

            def setdefault(self, k, v=None):
                self._pod_zamkom(f"setdefault {k}")
                return super().setdefault(k, Strazeny(v) if type(v) is dict else v)

            def update(self, *a, **kw):
                self._pod_zamkom(f"update {sorted(kw) or a}")
                super().update(*a, **kw)

            def pop(self, *a):
                self._pod_zamkom(f"pop {a[0]}")
                return super().pop(*a)

            def clear(self):
                self._pod_zamkom("clear")
                super().clear()

        return Strazeny

    for agent in (srv, lap):
        S = strazeny(agent)
        agent.state.computing, agent.state.sent, agent.state.undelivered = S(), S(), S()
    srv.tick(); lap.tick()
    job = HubClient(http, "lap").submit("backtest", _payload(), estimate_seconds=30)
    lap.note_sent(job, "test")
    srv.tick()                                                                   # prijatie
    run_id = next(iter(runner.jobs))
    runner.start_run(run_id)
    srv.tick()                                                                   # odhad a strop do záznamu
    assert srv.state.computing[job["id"]]["estimate_seconds"] and srv.state.computing[job["id"]]["max_seconds"]
    http.down = True                                                             # odovzdanie zlyhá → `deliver_fails`
    runner.finish(run_id, "done")
    with pytest.raises(OSError):
        srv.tick()
    assert srv.state.computing[job["id"]]["deliver_fails"] == 1
    http.down = False
    srv.tick()
    lap.tick()                                                                   # vyzdvihnutie u zadávateľa
    assert job["id"] not in srv.state.computing and lap.state.sent[job["id"]]["status"] == "done"
    assert lap_store.get(run_id)["status"] == "done"
    # hub výpočet nepozná → odloženie do `undelivered` a jeho vymazanie
    srv._park("stratene", {"run_id": run_id, "kind": "backtest"}, [run_id], "done", "hub 404")
    assert srv.clear_undelivered() == 1
    srv._cancel(job["id"])                                                       # nič také nepočíta — len povie hubu
    assert porusenia == []


def test_odhad_casu_v_heartbeate_necita_celu_historiu(hub_api, tmp_path: Path, monkeypatch):
    """Audit N-WEB-8 (časť agenta): odhad času berie z indexu len najnovšie hotové behy, raz na heartbeat."""
    from types import SimpleNamespace

    from tester.hub import agent as agent_mod

    c, state, _ = hub_api
    srv, runner, store = _agent("srv", tmp_path, FakeHttp(c, "tajne"))
    for i in range(5):
        store.save(_rec(f"20260801-00000{i}-bbbbbb", duration=73.0))
    store.save(_rec("20260801-000009-bbbbbb", status="failed", duration=1.0))
    srv.tick()
    job = state.submit(kind="backtest", payload=_payload(), submitter="lap")
    srv.tick()
    run_id = srv.state.computing[job["id"]]["run_id"]
    runner.start_run(run_id)
    dopyty = []
    povodny = store.index.page
    monkeypatch.setattr(store.index, "page", lambda *a: dopyty.append(a) or povodny(*a))
    with monkeypatch.context() as m:
        m.setattr(store, "all", lambda: pytest.fail("heartbeat číta celú históriu"))
        telo = srv._heartbeat_body()
    assert len(dopyty) == 1 and dopyty[0][-1] == agent_mod.HISTORY_ROWS and "status" in dopyty[0][0]
    hotove = [r for r in store.all() if r["status"] == "done" and r["id"].endswith("bbbbbb")]
    assert len(hotove) == 5
    assert srv.state.computing[job["id"]]["estimate_seconds"] == pytest.approx(P.estimate_seconds(BT, hotove))
    assert telo["jobs"][0]["id"] == job["id"]
    # sklad bez indexu (alebo s nefunkčným) číta po starom
    srv.store = SimpleNamespace(all=lambda: hotove)
    srv._history_memo = None
    assert srv._history() == hotove
    srv.store = SimpleNamespace(all=lambda: hotove, index=SimpleNamespace(sync=lambda: False))
    srv._history_memo = None
    assert srv._history() == hotove


def test_sigterm_headless_agenta_je_ako_ctrl_c():
    """Audit N-HUB-13 (zvyšok): SIGTERM (`docker stop`, systemd) ide vetvou Ctrl+C — agent sa zastaví a odhlási."""
    import signal

    from tester.hub.__main__ import _sigterm_as_interrupt

    povodny = signal.getsignal(signal.SIGTERM)
    try:
        assert _sigterm_as_interrupt() is True
        with pytest.raises(KeyboardInterrupt):
            signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
    finally:
        signal.signal(signal.SIGTERM, povodny)
