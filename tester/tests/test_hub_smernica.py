"""Automat smernice v hube: úlohy (`tester.hub.smernica`), riadenie krokov v procese hubu (`tester.smernica.driver`),
príkaz na agentovi (`tester.smernica.job`), zlúčenie registra (`regmerge`) a commit z klonu registra (`hubgit`).
Hub sám nič nepočíta; po reštarte hubu automat pokračuje a na výpočet, ktorý agent ešte počíta, počká."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tester import register as rg
from tester.hub.smernica import SmernicaBoard, TaskError
from tester.smernica import job as job_mod, regmerge
from tester.smernica.driver import SmernicaDriver
from tester.smernica.hubgit import RegisterRepo
from tester.smernica.pipeline import Pipeline

HEADER = "# Hypotéza `h-test`\n\n## Dôvod edge\ntext\n"
HYP = "mnq-vwapdrift"


class Clock:
    def __init__(self) -> None:
        self.t = 1_000_000.0

    def __call__(self) -> float:
        return self.t


def test_zadanie_spustenie_postup_koniec(tmp_path: Path):
    clock, sent = Clock(), []
    b = SmernicaBoard(tmp_path / "smernica.json", clock=clock, notify=sent.append)
    with pytest.raises(TaskError):
        b.submit(hypothesis="Zle Meno", header=HEADER, submitter="mac")
    with pytest.raises(TaskError):
        b.submit(hypothesis="h-test", header="  ", submitter="mac")
    t = b.submit(hypothesis="h-test", header=HEADER, submitter="mac")
    assert t["status"] == "queued" and "header" not in t
    with pytest.raises(TaskError) as e:
        b.submit(hypothesis="h-test", header=HEADER, submitter="mac")
    assert e.value.status == 409
    with pytest.raises(TaskError):
        b.progress(t["id"], step="krok1", done=0, total=10)          # čakajúca úloha postup nemá
    assert b.start(t["id"])["status"] == "running"
    clock.t += 600
    b.progress(t["id"], step="krok3", done=2, total=10)
    assert b.get(t["id"])["eta_seconds"] == pytest.approx(600 / 2 * 8)
    b.job(t["id"], {"id": "j1", "status": "running", "agent": "srv", "eta_seconds": 60, "payload": "x"})
    assert b.get(t["id"])["job"] == {"id": "j1", "status": "running", "agent": "srv", "eta_seconds": 60,
                                     "progress": None}
    b.error(t["id"], step="krok3", error="žiadny headless agent")
    # reštart hubu: nová inštancia z toho istého súboru; bežiaca úloha je stále aktívna aj s hlavičkou
    b2 = SmernicaBoard(tmp_path / "smernica.json", clock=clock, notify=sent.append)
    act = b2.active()
    assert [x["id"] for x in act] == [t["id"]] and act[0]["header"] == HEADER and act[0]["error"]
    b2.finish(t["id"], status="stop", step="krok3", reason="PF < 1,15", verdict="⏳")
    f = b2.get(t["id"])
    assert f["status"] == "stop" and f["verdict"] == "⏳" and f["job"] is None and sent and "h-test" in sent[-1]
    assert b2.active() == []
    # po konci sa smie zadať znova (nová úloha), zrušiť ju smie len zadávateľ alebo správca
    t2 = b2.submit(hypothesis="h-test", header=HEADER, submitter="mac")
    with pytest.raises(TaskError):
        b2.cancel(t2["id"], by="iny")
    assert b2.cancel(t2["id"], by="mac")["status"] == "cancelled"


def test_http_api(tmp_path: Path):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub.server import HubState, create_hub_app

    state = HubState(tmp_path / "hub", token="tajne", clock=Clock())
    c = TestClient(create_hub_app(state))
    H = {"Authorization": "Bearer tajne"}
    r = c.post("/api/smernica", headers=H, json={"hypothesis": "h-test", "header": HEADER, "submitter": "mac"})
    assert r.status_code == 200
    tid = r.json()["id"]
    assert c.post("/api/smernica", headers=H, json={"hypothesis": "h-test", "header": HEADER,
                                                    "submitter": "mac"}).status_code == 409
    # externý automat už nie je: prevzatie, postup ani koniec cez HTTP nejdú
    assert c.post("/api/smernica/claim?worker=hub", headers=H).status_code in (404, 405)
    lst = c.get("/api/smernica", headers=H).json()
    assert lst[0]["id"] == tid and lst[0]["status"] == "queued" and "header" not in lst[0]
    assert c.get(f"/api/smernica/{tid}?header=true", headers=H).json()["header"] == HEADER
    assert c.get("/api/smernica/nie", headers=H).status_code == 404
    assert c.get("/api/smernica", headers={"Authorization": "Bearer zle"}).status_code == 401
    # príkaz smernice zadáva len hub sám
    r = c.post("/api/jobs", headers=H, json={"kind": "smernica", "submitter": "mac",
                                             "payload": {"params": {}, "settings": {"smernica": True}}})
    assert r.status_code == 403
    # zadanie príkazu pre agenta
    assert c.get("/api/smernica/bundles/zle", headers=H).status_code == 422
    assert c.get("/api/smernica/bundles/" + "a" * 64, headers=H).status_code == 404
    d = tmp_path / "hub" / "smernica" / "bundles"
    d.mkdir(parents=True)
    (d / ("b" * 64 + ".zip")).write_bytes(b"PK zip")
    assert c.get("/api/smernica/bundles/" + "b" * 64, headers=H).content == b"PK zip"
    assert c.post(f"/api/smernica/{tid}/cancel", headers=H).json()["status"] == "cancelled"


def test_zlucenie_registra(tmp_path: Path):
    root = tmp_path / "reg"
    root.mkdir()
    base = {"h.jsonl": b'{"a":1}\n', "vaults.json": json.dumps({"markets": {"ES": {"opened": [], "k0": 11}}}).encode()}
    for rel, blob in base.items():
        (root / rel).write_bytes(blob)
    # medzitým hub zapísal inú hypotézu (iný trh) do vaults.json a riadok do h.jsonl
    (root / "vaults.json").write_text(json.dumps({"markets": {"ES": {"opened": [], "k0": 11},
                                                              "MNQ": {"k0": 164}}}), encoding="utf-8")
    (root / "h.jsonl").write_bytes(b'{"a":1}\n{"b":2}\n')
    theirs = {"h.jsonl": b'{"a":1}\n{"c":3}\n',
              "vaults.json": json.dumps({"markets": {"ES": {"opened": [{"hypothesis": "h"}], "k0": 11}}}).encode(),
              "h.md": b"# h\n"}
    changed = regmerge.merge(root, base, theirs)
    assert sorted(changed) == ["h.jsonl", "h.md", "vaults.json"]
    assert (root / "h.jsonl").read_bytes().splitlines() == [b'{"a":1}', b'{"b":2}', b'{"c":3}']
    v = json.loads((root / "vaults.json").read_text(encoding="utf-8"))
    assert v["markets"]["MNQ"] == {"k0": 164} and v["markets"]["ES"]["opened"] == [{"hypothesis": "h"}]
    assert regmerge.merge(root, base, theirs) == []                      # druhé zlúčenie nič nezdvojí
    with pytest.raises(regmerge.MergeError):
        regmerge.merge(root, base, {"h.jsonl": b'{"x":0}\n'})            # prepísaný riadok registra


# --------------------------------------------------------------------------- #
# celý beh: hub riadi, falošný agent počíta skutočným `tester.smernica.job`
# --------------------------------------------------------------------------- #

FAKE_CMD = r'''
"""Falošné príkazy testera pre test automatu: zapíšu do registra úlohy to, čo by zapísali ony."""
import json, os, sys
from pathlib import Path
from tester import register as rg
from tester.smernica import pipeline as pp

HYP = "mnq-vwapdrift"
argv = sys.argv[1:]
cmd = argv[0]

def opt(name):
    return argv[argv.index(name) + 1]

reg = Path(os.environ["TRADEBOT_REGISTER"])
runs = Path(os.environ["TRADEBOT_RUNS"])
assert rg.header_path(HYP).parent.resolve() == reg.resolve()
assert rg._committed(rg.header_path(HYP)), "hlavička musí byť v snímke HEAD"
if cmd == "step1":
    rg.append_event(HYP, "step1", {"passed": True, "profile": pp._rel(pp.spec_of(HYP).base)})
elif cmd == "robust":
    prof = opt("--profile")
    assert Path(prof).is_file(), prof
    kand = "kandidat" in prof
    rg.append_event(HYP, "robust", {"profile": prof, "pf": 1.4, "step3_pf": 1.4, "trades": 400,
                                    "step3_trades": 400, "config_id": "kand" if kand else "zaklad"})
elif cmd == "hyperopt":
    tf = opt("--timeframe")
    run_id = "20261205-120000-00000" + ("5" if tf == "5m" else "3")
    pf = 1.5 if tf == "5m" else 1.3
    (runs / run_id).mkdir(parents=True)
    (runs / run_id / "run.json").write_text(json.dumps({"id": run_id, "result": {"profit_factor": pf},
                                                         "params": {"slPointsLong": 70, "tpPointsLong": 50}}))
    with open(reg / f"{HYP}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"key": "vwapdrift", "source": "hyperopt", "run": run_id, "epoch": 1, "tf": tf,
                            "params": {}, "pf": pf}) + "\n")
    print(f"okolie vitaza:   python -m tester.webapp.cli plateau {run_id}")
elif cmd == "plateau":
    assert (runs / argv[1] / "run.json").is_file(), "beh víťaza musí prísť so zadaním"
    rg.append_event(HYP, "robust", {"plateau": True, "partial": True, "center_run": argv[1], "config_id": "kand"})
elif cmd == "walkforward":
    Path(opt("--out")).write_text("{}", encoding="utf-8")
    rg.append_event(HYP, "wf_result", {"gates": {"passed": True, "mode": "walkforward_v2"}})
else:
    raise SystemExit(f"neznámy príkaz {argv}")
'''


class FakeHub:
    """Hub pre automat: `submit`, `job`, `cancel`, `result_path`, `ack`. Výpočet spočíta hneď (alebo podrží) cez
    skutočný `tester.smernica.job.run` v adresári agenta."""

    def __init__(self, root: Path, bundles: Path, python: str) -> None:
        self.root, self.bundles, self.python = root, bundles, python
        self.jobs: dict[str, dict[str, Any]] = {}
        self.hold = False
        self.acked: list[str] = []

    def submit(self, *, kind, payload, submitter, cores, queue, estimate_seconds, note, max_seconds, version=None):
        assert kind == "smernica" and queue and submitter == "hub-smernica"
        jid = f"j{len(self.jobs) + 1}"
        self.jobs[jid] = {"id": jid, "kind": kind, "status": "queued", "payload": payload, "has_result": False,
                          "argv": payload["settings"]["argv"], "version": version}
        if not self.hold:
            self.compute(jid)
        return dict(self.jobs[jid])

    def compute(self, jid: str) -> None:
        j = self.jobs[jid]
        d = self.root / "agent" / jid
        d.mkdir(parents=True)
        (d / "payload.json").write_text(json.dumps(j["payload"]), encoding="utf-8")
        shutil.copy(self.bundles / f"{j['payload']['settings']['bundle']}.zip", d / job_mod.BUNDLE)
        job_mod.run(d, python=self.python)
        (self.root / "results").mkdir(exist_ok=True)
        shutil.copy(d / job_mod.RESULT, self.result_path(jid))
        j.update(status="done", has_result=True)

    def job(self, jid):
        return {k: v for k, v in self.jobs[jid].items() if k != "payload"} if jid in self.jobs else None

    def cancel(self, jid, by=""):
        self.jobs[jid]["status"] = "cancelled"

    def result_path(self, jid):
        return self.root / "results" / f"{jid}.zip"

    def ack(self, jid):
        self.acked.append(jid)


def _git(*a, cwd):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True,
                          capture_output=True, text=True, encoding="utf-8")


@pytest.fixture
def world(tmp_path: Path, monkeypatch):
    """Vzdialený repozitár s registrom (bare), falošné príkazy testera (modul `fake_cmd`) a hub."""
    if shutil.which("git") is None:
        pytest.skip("git nie je")
    seed = tmp_path / "seed"
    (seed / "tester" / "register").mkdir(parents=True)
    (seed / "tester" / "register" / "vaults.json").write_text('{"markets": {}}\n', encoding="utf-8")
    _git("init", "-q", "-b", "main", cwd=seed)
    _git("add", "-A", cwd=seed)
    _git("commit", "-q", "-m", "register", cwd=seed)
    bare = tmp_path / "remote.git"
    _git("clone", "-q", "--bare", str(seed), str(bare), cwd=tmp_path)
    mods = tmp_path / "mods"
    (mods / "fake_cmd").mkdir(parents=True)
    (mods / "fake_cmd" / "__init__.py").write_text("", encoding="utf-8")
    (mods / "fake_cmd" / "__main__.py").write_text(FAKE_CMD, encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(mods) + ";" + str(Path(rg.REPO)) if sys.platform == "win32"
                       else str(mods) + ":" + str(Path(rg.REPO)))
    home = tmp_path / "hub" / "smernica"
    return {"bare": bare, "home": home, "hub": FakeHub(tmp_path / "hub", home / "bundles", sys.executable)}


class FakeCmdPipeline(Pipeline):
    """Skutočný automat, len príkazy testera idú do falošného modulu a kroky po 6 sa zastavia ⏳."""

    MAP = {"tester.smernica": "step1", "tester.robust": "robust", "tester.walkforward": "walkforward"}

    def _exec(self, step, argv, *, ok_codes=(0,)):
        argv = list(argv)
        if argv[0] == "tester.webapp.cli":
            name, rest = argv[1], argv[2:]
        else:
            name, rest = self.MAP[argv[0]], argv[1:]
            if name == "step1":
                rest = []
        return super()._exec(step, ["fake_cmd", name, *rest], ok_codes=ok_codes)

    def krok9(self):
        return "stop", "test: koniec po kroku 6"

    def stav(self):
        return "done", "stav ⏳"


def _driver(world, board, **kw) -> SmernicaDriver:
    home = world["home"]
    return SmernicaDriver(board, world["hub"], home, poll=0.0, retry_seconds=0.0,
                          repo_factory=lambda: RegisterRepo(home / "repo", str(world["bare"])),
                          pipeline_factory=FakeCmdPipeline, **kw)


def test_hub_riadi_kroky_agent_pocita_hub_commitne(world, tmp_path: Path):
    header = rg.header_path(HYP).read_text(encoding="utf-8")
    board = SmernicaBoard(tmp_path / "hub" / "smernica.json", notify=lambda s: None)
    t = board.submit(hypothesis=HYP, header=header, submitter="mac")
    d = _driver(world, board)
    assert d.tick(wait=True) == [t["id"]]
    f = board.get(t["id"])
    assert f["status"] == "stop" and f["step"] == "krok9", f
    # kroky git nevolali: vzdialený repozitár má len pôvodný commit, register je na disku hubu a v snímke head/
    assert _git("rev-list", "--count", "main", cwd=world["bare"]).stdout.strip() == "1"
    assert (world["home"] / "head" / f"{HYP}.md").is_file()
    assert d.repo().sync()                                   # jedno kolo vlákna gitu: commit, rebase, push
    hub = world["hub"]
    cmds = [j["argv"][1] for j in hub.jobs.values()]
    assert cmds == ["step1", "robust", "hyperopt", "hyperopt", "plateau", "walkforward"]
    assert sorted(hub.acked) == sorted(hub.jobs)
    # register hubu má zápisy agentov a je pushnutý
    reg = world["home"] / "repo" / "tester" / "register"
    kinds = [e.get("event") or e.get("kind") for e in map(json.loads, (reg / f"{HYP}.jsonl").read_text(
        encoding="utf-8").splitlines())]
    assert kinds.count("robust") == 2 and "step1" in kinds and "wf_result" in kinds and kinds.count(None) == 2
    log = _git("log", "--format=%B", "main", cwd=world["bare"]).stdout
    assert "Pridaj hlavičku hypotézy mnq-vwapdrift" in log and "krok 6" in log
    shown = _git("show", f"main:tester/register/{HYP}.jsonl", cwd=world["bare"]).stdout
    assert "wf_result" in shown and "center_run" in shown
    # výstup walk-forwardu a behy víťazov sú na hube
    work = world["home"] / "work" / HYP
    assert (work / "wf.json").is_file() and (work / "runs" / "20261205-120000-000005" / "run.json").is_file()


@pytest.mark.parametrize("na_githube", [True, False])
def test_vypocet_nesie_commit_hubu(world, tmp_path: Path, monkeypatch, na_githube):
    """Výpočet smernice nesie commit kódu hubu: agent so starším kódom si pred výpočtom stiahne nový z GitHubu.
    Commit, ktorý na GitHube nie je (hub z vývojárskeho klonu), sa nepripne — agent by ho nestiahol."""
    from tester.hub import gitcode
    from tester.smernica import driver as driver_mod

    monkeypatch.setattr(driver_mod, "_ON_REMOTE", {})
    monkeypatch.setattr(gitcode, "on_remote", lambda commit, fetch=True: na_githube and commit == "c0ffee1")
    header = rg.header_path(HYP).read_text(encoding="utf-8")
    board = SmernicaBoard(tmp_path / "hub" / "smernica.json", notify=lambda s: None)
    board.submit(hypothesis=HYP, header=header, submitter="mac")
    hub = world["hub"]
    hub.version = "c0ffee1"
    _driver(world, board).tick(wait=True)
    assert hub.jobs and {j["version"] for j in hub.jobs.values()} == {"c0ffee1" if na_githube else None}


def test_po_restarte_hubu_pocka_na_ten_isty_vypocet(world, tmp_path: Path):
    header = rg.header_path(HYP).read_text(encoding="utf-8")
    board = SmernicaBoard(tmp_path / "hub" / "smernica.json", notify=lambda s: None)
    t = board.submit(hypothesis=HYP, header=header, submitter="mac")
    hub = world["hub"]
    hub.hold = True
    calls = {"n": 0}

    def cancelled_after_first_wait(_):
        calls["n"] += 1
        if calls["n"] > 1:
            raise SystemExit                         # „reštart hubu“: vlákno automatu skončí uprostred čakania

    d = _driver(world, board)
    orig = board.job
    board.job = lambda tid, j: (orig(tid, j), cancelled_after_first_wait(j))
    with pytest.raises(SystemExit):
        d._run_task(board.start(t["id"])["id"])
    assert list(hub.jobs) == ["j1"] and hub.jobs["j1"]["status"] == "queued"
    # agent medzitým dopočíta; nový hub (nová tabuľa z disku, nový automat) sa pripojí na j1, nezadá ho znova
    hub.compute("j1")
    hub.hold = False
    board2 = SmernicaBoard(tmp_path / "hub" / "smernica.json", notify=lambda s: None)
    assert _driver(world, board2).tick(wait=True) == [t["id"]]
    assert board2.get(t["id"])["status"] == "stop"
    cmds = [j["argv"][1] for j in hub.jobs.values()]
    assert cmds == ["step1", "robust", "hyperopt", "hyperopt", "plateau", "walkforward"]   # step1 len raz


def test_ina_hlavicka_a_ziadny_agent(world, tmp_path: Path):
    board = SmernicaBoard(tmp_path / "hub" / "smernica.json", notify=lambda s: None)
    header = rg.header_path(HYP).read_text(encoding="utf-8")
    t = board.submit(hypothesis=HYP, header=header, submitter="mac")

    class NoAgent(FakeHub):
        def submit(self, **kw):
            raise RuntimeError("žiadny headless agent online neprijíma výpočty druhu smernica")

    world["hub"] = NoAgent(tmp_path / "hub", world["home"] / "bundles", sys.executable)
    _driver(world, board).tick(wait=True)
    f = board.get(t["id"])
    assert f["status"] == "running" and "headless" in (f["error"] or "")        # úloha čaká, skúsi to znova
    board.cancel(t["id"], by="mac")
    # iná hlavička k hypotéze, ktorá už v registri je = nová hypotéza, úloha skončí ⏳ bez behu
    t2 = board.submit(hypothesis=HYP, header=header + "\nzmena\n", submitter="mac")
    _driver(world, board).tick(wait=True)
    f = board.get(t2["id"])
    assert f["status"] == "stop" and "líši" in f["reason"]


def test_webapp_karta_hub_cita_ulohy_smernice(monkeypatch, tmp_path: Path):
    """Webapp berie úlohy automatu z hubu; starší hub bez `/api/smernica` (404) = prázdny zoznam."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub import client as client_mod, config as hub_config
    from tester.hub.client import HubError
    from tester.hub.config import AgentConfig
    from tester.webapp.app import create_app
    from tester.webapp.runner import BacktestRunner
    from tester.webapp.store import RunStore

    stary = {"hub": False}

    class Http:
        def get(self, path):
            assert path == "/api/smernica"
            if stary["hub"]:
                raise HubError(404, "Not Found")
            return [{"id": "t1", "hypothesis": "h-test", "status": "running", "step": "krok4"}]

        def post(self, path, body=None):
            return {"id": "t1", "status": "cancelled", "path": path}

    class Client:
        name = "lap"
        http = Http()

    monkeypatch.setattr(hub_config, "load", lambda path=None: AgentConfig(name="lap", hub_url="http://hub", token="t"))
    monkeypatch.setattr(client_mod.HubClient, "from_config", classmethod(lambda cls, cfg: Client()))
    store = RunStore(tmp_path)
    c = TestClient(create_app(store, BacktestRunner(store, command_builder=lambda *a: ["python", "-c", ""])))
    assert c.get("/api/hub/smernica").json()[0]["step"] == "krok4"
    assert c.post("/api/hub/smernica/t1/cancel").json()["path"] == "/api/smernica/t1/cancel"
    stary["hub"] = True
    assert c.get("/api/hub/smernica").json() == []


def test_webapp_zada_hypotezu_z_registra(monkeypatch, tmp_path: Path):
    """Webapp zadá hypotézu s hotovou a commitnutou hlavičkou; text hlavičky ide z registra klonu, nie z formulára."""
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from tester.hub import client as client_mod, config as hub_config
    from tester.hub.config import AgentConfig
    from tester.webapp.app import create_app
    from tester.webapp.runner import BacktestRunner
    from tester.webapp.store import RunStore

    posts: list[tuple[str, dict]] = []

    class Http:
        def post(self, path, body=None):
            posts.append((path, body))
            return {"id": "t1", "status": "queued"}

    class Client:
        name = "lap"
        http = Http()

    monkeypatch.setattr(hub_config, "load", lambda path=None: AgentConfig(name="lap", hub_url="http://hub", token="t"))
    monkeypatch.setattr(client_mod.HubClient, "from_config", classmethod(lambda cls, cfg: Client()))
    store = RunStore(tmp_path)
    c = TestClient(create_app(store, BacktestRunner(store, command_builder=lambda *a: ["python", "-c", ""])))
    hyps = {h["hypothesis"]: h for h in c.get("/api/hub/smernica/hypotheses").json()}
    assert hyps["mnq-vwapdrift"]["key"] == "vwapdrift" and hyps["mnq-vwapdrift"]["market"] == "MNQ"
    r = c.post("/api/hub/smernica", json={"hypothesis": "mnq-vwapdrift", "note": "skúška"})
    assert r.status_code == 200, r.text
    path, body = posts[-1]
    assert path == "/api/smernica" and body["submitter"] == "lap" and body["note"] == "skúška"
    assert body["header"] == rg.header_path("mnq-vwapdrift").read_text(encoding="utf-8")
    assert c.post("/api/hub/smernica", json={"hypothesis": "neexistuje-xyz"}).status_code == 422


def test_viac_hypotez_naraz_git_jedno_po_druhom(world, tmp_path: Path):
    """Zápisy viacerých hypotéz (vlákna) a vlákno gitu naraz: git sa nezrazí ("cannot lock ref") a nič sa nestratí."""
    import threading

    repo = RegisterRepo(world["home"] / "repo", str(world["bare"]), head=world["home"] / "head", sync_seconds=0.01)
    repo.ready()
    chyby: list[BaseException] = []

    def hypoteza(i: int) -> None:
        try:
            for k in range(5):
                with repo.lock:
                    with open(repo.register_dir / f"h{i}.jsonl", "a", encoding="utf-8") as f:
                        f.write(json.dumps({"i": i, "k": k}) + "\n")
                repo.publish(f"Zapíš krok {k} hypotézy h{i}")
        except BaseException as exc:  # noqa: BLE001
            chyby.append(exc)

    repo.start()
    vlakna = [threading.Thread(target=hypoteza, args=(i,)) for i in range(4)]
    for v in vlakna:
        v.start()
    for v in vlakna:
        v.join()
    repo.stop()
    repo._thread.join(10)
    repo.sync()                                              # posledné kolo
    assert chyby == [] and repo.last_error is None
    for i in range(4):
        text = _git("show", f"main:tester/register/h{i}.jsonl", cwd=world["bare"]).stdout
        assert len(text.splitlines()) == 5
        assert (world["home"] / "head" / f"h{i}.jsonl").read_text(encoding="utf-8") == text
    # ručný zápis iného stroja (k0) príde do registra hubu v ďalšom kole gitu
    other = tmp_path / "other"
    _git("clone", "-q", str(world["bare"]), str(other), cwd=tmp_path)
    (other / "tester" / "register" / "vaults.json").write_text('{"markets": {"ES": {"k0": 11}}}\n', encoding="utf-8")
    _git("commit", "-q", "-am", "k0", cwd=other)
    _git("push", "-q", "origin", "HEAD:main", cwd=other)
    repo.sync()
    assert "k0" in (repo.register_dir / "vaults.json").read_text(encoding="utf-8")
    assert "k0" in (world["home"] / "head" / "vaults.json").read_text(encoding="utf-8")
