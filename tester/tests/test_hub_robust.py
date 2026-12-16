"""Odolnosť cez hub (`tester.hub.robustjob`): druh výpočtu `robust`, okná len L, len headless agenti, cesta
zadanie → agent → výsledok → zadávateľ a bitová zhoda merania z hubu s lokálnym `robustness()`."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from tester import register as rg
from tester.hub import protocol as P
from tester.hub import robustjob
from tester.hub.server import HubState, NoCapacity

from .test_hub import Clock, FakeHttp, _agent
from .test_hub import _isolated_live  # noqa: F401 - autouse fixture: agent nehľadá live spool tohto stroja


def _settings(pair="MNQ/USD", windows=None) -> dict[str, Any]:
    okna = list(windows or rg.l_windows("MNQ"))
    return {"robust": True, "strategy": "m2", "pair": pair, "timeframe": "3m", "windows": okna,
            "timerange": f"{okna[0].split('-')[0]}-{okna[-1].split('-')[1]}", "fee": 1.755e-05, "fee_mult": 2.0,
            "delay": 1, "wallet": 100_000.0, "fill": None, "skip_roll": "auto", "nulltest": None}


def _payload(**kw) -> dict[str, Any]:
    return {"params": {"_strategy": "m2"}, "settings": _settings(**kw), "note": "robust test"}


def _reg(state: HubState, name: str, kind: str, kinds=None) -> None:
    state.register(name, instance=name, cores=4, slots=4, accept=True, kind=kind, kinds=kinds)


# --------------------------------------------------------------------------- #
# protocol a hub
# --------------------------------------------------------------------------- #


def test_druh_robust_a_kto_ho_smie_dostat():
    s = _settings()
    assert P.kind_of(s) == P.KIND_ROBUST and P.cores_for(s, P.KIND_ROBUST) == 1
    assert P.estimate_seconds(s, []) > P.STARTUP_SECONDS
    assert P.can_take({"kind": "headless", "kinds": list(P.KINDS)}, P.KIND_ROBUST)
    assert not P.can_take({"kind": "webapp", "kinds": list(P.KINDS)}, P.KIND_ROBUST)      # notebook, MacBook
    assert not P.can_take({"kind": "headless"}, P.KIND_ROBUST)                            # starý kód
    assert P.can_take({"kind": "webapp"}, P.KIND_BACKTEST)


def test_hub_prideli_meranie_len_headless_agentovi(tmp_path: Path):
    state = HubState(tmp_path / "hub", clock=Clock())
    _reg(state, "mac", "webapp", list(P.KINDS))
    _reg(state, "stary", "headless")
    with pytest.raises(NoCapacity, match="headless"):
        state.submit(kind=P.KIND_ROBUST, payload=_payload(), submitter="mac", queue=True)
    bt = state.submit(kind=P.KIND_BACKTEST, payload={"params": {}, "settings": {"pair": "BTC/USDT"}}, submitter="mac")
    assert bt["agent"] in ("mac", "stary")
    _reg(state, "srvnas", "headless", list(P.KINDS))
    job = state.submit(kind=P.KIND_ROBUST, payload=_payload(), submitter="mac", queue=True)
    assert job["status"] == "assigned" and job["agent"] == "srvnas"
    # z fronty tiež len headless: srvnas plný, meranie čaká, aj keď mac má voľno
    state.heartbeat("srvnas", {"jobs": [], "load": {"running": 4}})
    druhe = state.submit(kind=P.KIND_ROBUST, payload=_payload(), submitter="mac", queue=True)
    assert druhe["status"] == "queued"
    state.heartbeat("mac", {"jobs": []})
    assert state.job(druhe["id"])["status"] == "queued"
    state.heartbeat("srvnas", {"jobs": [], "load": {}})
    assert state.job(druhe["id"])["agent"] == "srvnas"


def test_hub_overi_okna_merania_sam(tmp_path: Path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub.server import create_hub_app

    state = HubState(tmp_path / "hub", token="tajne", clock=Clock())
    _reg(state, "srvnas", "headless", list(P.KINDS))
    c = TestClient(create_hub_app(state))
    H = {"Authorization": "Bearer tajne"}

    def post(payload):
        return c.post("/api/jobs", headers=H, json={"kind": P.KIND_ROBUST, "payload": payload, "submitter": "srvnas",
                                                    "queue": True})

    assert post(_payload()).status_code == 200
    rok_a = "20250904-20260904"
    r = post(_payload(windows=[*rg.l_windows("MNQ"), rok_a]))
    assert r.status_code == 422 and "mimo L" in r.text
    b_od, b_do = rg.periods("MNQ")["B"]
    trezor = f"{b_od:%Y%m%d}-{b_do:%Y%m%d}"
    assert post(_payload(windows=[trezor])).status_code == 422
    assert post(_payload(pair="AAPL/USD", windows=["20200101-20210101"])).status_code == 422   # trh mimo §1
    bez_okien = _payload()
    bez_okien["settings"]["windows"] = []
    assert post(bez_okien).status_code == 422
    s_info = _payload()
    s_info["settings"]["register_info"] = {"vault": "B"}
    assert post(s_info).status_code == 422
    # rozpätie (`timerange`) mimo L tiež nie, aj keď okná sú v L
    zle_rozpatie = _payload()
    zle_rozpatie["settings"]["timerange"] = f"{rg.l_windows('MNQ')[0].split('-')[0]}-20260904"
    assert post(zle_rozpatie).status_code == 422


# --------------------------------------------------------------------------- #
# agent a zadávateľ
# --------------------------------------------------------------------------- #


class FakeRobust:
    """`RobustRunner` bez podprocesu: test povie, kedy meranie dobehne."""

    def __init__(self) -> None:
        self.started: dict[str, dict[str, Any]] = {}
        self.state: dict[str, str] = {}
        self.data: dict[str, bytes] = {}
        self.cleaned: list[str] = []
        self.killed: list[str] = []

    def start(self, job_id, payload, files=None):
        self.started[job_id] = payload
        self.files = {**getattr(self, "files", {}), job_id: files}
        self.state[job_id] = "running"

    def status(self, job_id):
        return self.state.get(job_id, "lost")

    def error(self, job_id):
        return "KeyError: 'MNQ' (chýbajú dáta)"

    def result(self, job_id):
        return self.data[job_id]

    def elapsed(self, job_id):
        return 5.0

    def cancel(self, job_id):
        self.killed.append(job_id)
        self.state[job_id] = "failed"

    def cleanup(self, job_id):
        self.cleaned.append(job_id)
        self.state.pop(job_id, None)


@pytest.fixture
def hub_robust(tmp_path: Path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub.server import create_hub_app

    monkeypatch.setattr(robustjob, "HUB_ROBUST", tmp_path / "hub_robust")
    state = HubState(tmp_path / "hub", token="tajne", clock=Clock())
    c = TestClient(create_hub_app(state))
    http = FakeHttp(c, "tajne")
    srv, _, _ = _agent("srv", tmp_path, http)
    srv._robust = FakeRobust()
    lap, _, _ = _agent("lap", tmp_path, http, accept=False)
    lap.kind = "webapp"
    srv.tick()
    lap.tick()
    return state, http, srv, lap


def test_meranie_ide_cez_hub_k_zadavatelovi(hub_robust, tmp_path: Path):
    from tester.hub.client import HubClient

    state, http, srv, lap = hub_robust
    assert state.agents["srv"]["kinds"] == list(P.KINDS)
    assert P.KIND_ROBUST not in state.agents["lap"]["kinds"]
    client = HubClient(http, "lap")
    job = robustjob.submit(client, _payload(), plan_total=3)
    assert job["status"] == "assigned" and job["agent"] == "srv"
    assert job["max_seconds"] >= robustjob.MIN_MAX_SECONDS
    assert state.list_plans()[0]["total"] == 3

    srv.tick()                                   # agent ho vezme do podprocesu (tu falošného)
    fake: FakeRobust = srv._robust
    assert fake.started[job["id"]]["settings"]["windows"] == rg.l_windows("MNQ")
    entry = srv.state.computing[job["id"]]
    assert entry["robust"] and entry["run_id"] is None
    srv.tick()
    assert state.job(job["id"])["status"] == "running"
    assert state.job(job["id"])["elapsed_seconds"] == 5.0

    vysledok = {"measurement": {"windows": rg.l_windows("MNQ"), "pf_fee2": 1.25, "base": [{"profit_abs": 1.5}]},
                "data": {"rows": 10, "sha256": "x"}, "seconds": 12.0}
    fake.data[job["id"]] = robustjob.pack(vysledok)
    fake.state[job["id"]] = "done"
    srv.tick()                                   # odovzdá a upratá
    j = state.job(job["id"])
    assert j["status"] == "done" and j["has_result"] and job["id"] not in srv.state.computing
    assert fake.cleaned == [job["id"]]

    lap.tick()                                   # agent webapp zadávateľa zip vyzdvihne do results/, nie do histórie
    assert (tmp_path / "hub_robust" / "results" / f"{job['id']}.zip").is_file()
    assert lap.store.all() == []
    out = robustjob.fetch(client, job["id"])     # CLI si ho vezme odtiaľ
    assert out["measurement"] == vysledok["measurement"] and out["job"]["agent"] == "srv"
    assert state.job(job["id"])["collected"]


def test_zlyhane_meranie_ide_ako_chyba(hub_robust):
    from tester.hub.client import HubClient

    state, http, srv, lap = hub_robust
    client = HubClient(http, "lap")
    job = robustjob.submit(client, _payload())
    srv.tick()
    srv._robust.state[job["id"]] = "failed"
    srv.tick()
    j = state.job(job["id"])
    assert j["status"] == "failed" and "chýbajú dáta" in j["error"]
    with pytest.raises(RuntimeError, match="chýbajú dáta"):
        robustjob.fetch(client, job["id"])


def test_webapp_agent_meranie_nepocita(hub_robust):
    """Aj keď ho hub (starý) pridelí, webapp agent ho odmietne ako chybu výpočtu."""
    state, http, srv, lap = hub_robust
    lap.cfg.accept = True
    lap._robust = FakeRobust()
    job = {"id": "j1", "kind": P.KIND_ROBUST, "payload": _payload(), "version": None}
    sent = []
    lap._fail = lambda job_id, err: sent.append((job_id, err))
    lap._accept(job)
    assert sent and "headless" in sent[0][1] and not lap._robust.started


def test_podproces_zle_zadanie_je_chyba(tmp_path: Path):
    """Skutočný podproces `python -m tester.hub.robustjob`: zlé zadanie skončí ako `failed` s chybou."""
    r = robustjob.RobustRunner(tmp_path / "jobs")
    r.start("j1", {"params": {}})
    proc = r._procs["j1"]
    proc.wait(timeout=120)
    assert r.status("j1") == "failed"
    assert "settings" in r.error("j1")
    r.cleanup("j1")
    assert not (tmp_path / "jobs" / "j1").exists()
    # nový proces agenta (reštart) o meraní bez výsledku nevie nič: stratené, hub ho zaradí znova
    assert robustjob.RobustRunner(tmp_path / "jobs").status("j2") == "lost"


# --------------------------------------------------------------------------- #
# bitová zhoda
# --------------------------------------------------------------------------- #


def _es_m1():
    import pandas as pd

    from tester import engines
    from tradebot.core.types import INSTRUMENTS

    inst = INSTRUMENTS["es_databento"]
    path = engines.one_minute_file(inst)
    if not path.exists():
        pytest.skip("chýbajú 1m dáta ES")
    m1 = pd.read_feather(path)
    # L trhu ES (SMERNICA V2: testy nečítajú trezor B ani rok A)
    return inst, m1[(m1["date"] >= "2021-01-14") & (m1["date"] < "2021-03-06")].reset_index(drop=True)


def test_meranie_z_hubu_je_bit_po_bite_lokalne(tmp_path: Path):
    """Lokálny `robustness()` a cesta hubu (zadanie → `measure` na agentovi → zip → `evaluate` u zadávateľa) dajú
    ten istý Report do posledného bitu — PF, obchody, DSR, T2, break-even, tercily, brány."""
    from tester.robust import measure, robustness
    from tradebot.core.config import profile_path
    from tradebot.strategies import get_spec

    inst, m1 = _es_m1()
    prof = str(profile_path("m2", get_spec("m2").default_profile))
    okna = ["20210301-20210304", "20210303-20210305"]          # L trhu ES
    rows = [{"pf": 1.2, "sr": 0.05, "trades": 100, "p": 0.2}, {"pf": 0.9, "sr": -0.01, "trades": 80, "p": 0.6}]
    kw = dict(m1=m1, windows=okna, log=lambda _s: None, pbo=0.3, n_eff=4, register_rows=rows, nulltest_iterations=None)
    lokal = robustness(prof, inst.symbol, "1m", 1e-5, 7, **kw)

    payload = robustjob.build_payload(prof, inst.symbol, "1m", 1e-5, windows=okna)
    s = json.loads(json.dumps(payload))["settings"]          # zadanie prejde cez hub ako JSON
    (tmp_path / "profile.json").write_text(json.dumps(payload["params"]), encoding="utf-8")
    m = measure(str(tmp_path / "profile.json"), s["pair"], s["timeframe"], s["fee"], windows=s["windows"],
                fee_mult=s["fee_mult"], delay=s["delay"], wallet=s["wallet"], m1=m1, log=lambda _s: None,
                fill=s["fill"], skip_roll=s["skip_roll"], strategy=s["strategy"])
    z_hubu = robustjob.unpack(robustjob.pack({"measurement": m}))["measurement"]
    vzdialene = robustness(prof, inst.symbol, "1m", 1e-5, 7, measurement=z_hubu, **kw)

    a = json.dumps(lokal.__dict__, sort_keys=True, default=str)
    b = json.dumps(vzdialene.__dict__, sort_keys=True, default=str)
    assert lokal.total["trades"] > 0 and a == b
    with pytest.raises(ValueError, match="okien"):
        robustness(prof, inst.symbol, "1m", 1e-5, 7, measurement=z_hubu, **{**kw, "windows": okna[:1]})


def test_odtlacok_dat_pozna_ine_data():
    _, m1 = _es_m1()
    okna = ["20210301-20210304"]                               # L trhu ES
    from tester.robust import data_stamp

    st = data_stamp(m1, okna)
    assert st["rows"] > 0 and robustjob.check_data({"data": st}, m1, okna) is None
    ine = m1.copy()
    i = ine.index[(ine["date"] >= "2021-03-02")][0]
    ine.loc[i, "close"] = float(ine.loc[i, "close"]) + 0.25
    assert "líšia" in robustjob.check_data({"data": st, "job": {"agent": "srvnas"}}, ine, okna)


def test_prikaz_smernice_pocita_headless_agent_so_zadanim_z_hubu(hub_robust, tmp_path: Path):
    """Príkaz automatu smernice zadá hub sám; dostane ho len headless agent, zadanie stiahne z hubu, výsledok
    odovzdá hubu a reštart hubu naň nečaká (agent ho dopočíta a odovzdá po reštarte)."""
    state, http, srv, lap = hub_robust
    srv._smernica = FakeRobust()
    bundles = state.root / "smernica" / "bundles"
    bundles.mkdir(parents=True)
    sha = "c" * 64
    (bundles / f"{sha}.zip").write_bytes(b"zadanie")
    settings = {"smernica": True, "argv": ["tester.robust", "--hypothesis", "h"], "bundle": sha,
                "estimate_seconds": 600.0}
    assert P.kind_of(settings) == P.KIND_SMERNICA and P.estimate_seconds(settings, []) == 600.0
    assert not P.can_take({"kind": "webapp", "kinds": list(P.KINDS)}, P.KIND_SMERNICA)
    job = state.submit(kind=P.KIND_SMERNICA, payload={"params": {}, "settings": settings}, submitter="hub-smernica",
                       cores=1, queue=True, max_seconds=3600.0)
    assert job["agent"] == "srv"
    srv.tick()
    fake: FakeRobust = srv._smernica
    assert fake.started[job["id"]]["settings"]["argv"][0] == "tester.robust"
    assert fake.files[job["id"]] == {"bundle.zip": b"zadanie"}
    assert srv._robust.started == {}                       # meranie odolnosti nič nedostalo
    srv.tick()
    assert state.job(job["id"])["status"] == "running"
    assert job["id"] not in state.busy()                   # reštart hubu (nový kód) na príkaz smernice nečaká
    fake.data[job["id"]] = b"PK vysledok"
    fake.state[job["id"]] = "done"
    srv.tick()
    j = state.job(job["id"])
    assert j["status"] == "done" and j["has_result"] and state.result_path(job["id"]).read_bytes() == b"PK vysledok"
