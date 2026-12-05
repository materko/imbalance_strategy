"""Úlohy automatu smernice na hube (`tester.hub.smernica`) a služba `tester.smernica.service`: zadanie, prevzatie,
postup, koniec, pokračovanie po reštarte hubu aj automatu."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest

from tester import register as rg
from tester.hub.smernica import SmernicaBoard, TaskError
from tester.smernica import service
from tester.smernica.pipeline import Outcome

HEADER = "# Hypotéza `h-test`\n\n## Dôvod edge\ntext\n"


class Clock:
    def __init__(self) -> None:
        self.t = 1_000_000.0

    def __call__(self) -> float:
        return self.t


def test_zadanie_prevzatie_postup_koniec(tmp_path: Path):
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
    c = b.claim("hub")
    assert c["id"] == t["id"] and c["header"] == HEADER and c["status"] == "running"
    clock.t += 600
    b.progress(t["id"], worker="hub", step="krok3", done=2, total=10)
    assert b.get(t["id"])["eta_seconds"] == pytest.approx(600 / 2 * 8)
    with pytest.raises(TaskError):
        b.progress(t["id"], worker="iny", step="krok3", done=2, total=10)
    # reštart hubu: nová inštancia z toho istého súboru; automat dostane späť svoju rozpracovanú úlohu
    b2 = SmernicaBoard(tmp_path / "smernica.json", clock=clock, notify=sent.append)
    assert b2.claim("hub")["id"] == t["id"] and b2.claim("iny") is None
    b2.finish(t["id"], worker="hub", status="stop", step="krok3", reason="PF < 1,15", verdict="⏳")
    f = b2.get(t["id"])
    assert f["status"] == "stop" and f["verdict"] == "⏳" and sent and "h-test" in sent[-1]
    assert b2.claim("hub") is None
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
    task = c.post("/api/smernica/claim?worker=hub", headers=H).json()["task"]
    assert task["id"] == tid and task["header"] == HEADER
    assert c.post(f"/api/smernica/{tid}/progress", headers=H,
                  json={"worker": "hub", "step": "krok1", "done": 0, "total": 10}).status_code == 200
    assert c.post(f"/api/smernica/{tid}/finish", headers=H,
                  json={"worker": "hub", "status": "zle", "step": "x"}).status_code == 422
    assert c.post(f"/api/smernica/{tid}/finish", headers=H,
                  json={"worker": "hub", "status": "done", "step": "stav", "verdict": "🟡"}).status_code == 200
    lst = c.get("/api/smernica", headers=H).json()
    assert lst[0]["status"] == "done" and lst[0]["verdict"] == "🟡" and "header" not in lst[0]
    assert c.get("/api/smernica/nie", headers=H).status_code == 404
    assert c.get("/api/smernica", headers={"Authorization": "Bearer zle"}).status_code == 401


class FakeHttp:
    def __init__(self) -> None:
        self.posts: list[tuple[str, dict[str, Any]]] = []

    def post(self, path: str, body: dict[str, Any] | None = None) -> Any:
        self.posts.append((path, body or {}))
        return {}


class FakeClient:
    name = "hub"

    def __init__(self) -> None:
        self.http = FakeHttp()


def _task(header: str, hyp: str = "mnq-vwapdrift") -> dict[str, Any]:
    import hashlib

    return {"id": "t1", "hypothesis": hyp, "header": header, "submitter": "mac",
            "header_sha": hashlib.sha256(header.encode("utf-8")).hexdigest()}


def test_sluzba_zapise_hlavicku_a_hlasi_vysledok(tmp_path: Path):
    root = tmp_path / "register"
    root.mkdir()
    header = rg.header_path("mnq-vwapdrift").read_text(encoding="utf-8")
    commits: list[str] = []
    seen: dict[str, Any] = {}

    def factory(hyp, *, remote, committer, progress, root):
        seen.update(hyp=hyp, remote=remote)
        progress("krok1", 0, 10)

        class P:
            def run(self):
                return Outcome(hyp, "stop", "krok3", "PF < 1,15", "⏳", 1)

        return P()

    client = FakeClient()
    out = service.handle(client, _task(header), pipeline_factory=factory, committer=commits.append, root=root)
    assert (root / "mnq-vwapdrift.md").read_text(encoding="utf-8") == header        # hlavička pred prvým behom
    assert commits and "hlavičku" in commits[0] and seen == {"hyp": "mnq-vwapdrift", "remote": True}
    assert out["status"] == "stop"
    paths = [p for p, _ in client.http.posts]
    assert paths == ["/api/smernica/t1/progress", "/api/smernica/t1/finish"]
    assert client.http.posts[-1][1]["verdict"] == "⏳"


def test_sluzba_odmietne_inu_hlavicku_a_chyba_necha_ulohu_bezat(tmp_path: Path):
    root = tmp_path / "register"
    root.mkdir()
    shutil.copy(rg.header_path("mnq-vwapdrift"), root / "mnq-vwapdrift.md")
    client = FakeClient()
    out = service.handle(client, _task("# iná hlavička\n"), committer=None, root=root)
    assert out["status"] == "stop" and "líši" in out["reason"]
    assert client.http.posts[-1][0].endswith("/finish")

    def factory(hyp, **kw):
        class P:
            def run(self):
                return Outcome(hyp, "error", "krok6", "hub nedostupný", None, 4)

        return P()

    client = FakeClient()
    header = (root / "mnq-vwapdrift.md").read_text(encoding="utf-8")
    out = service.handle(client, _task(header), pipeline_factory=factory, committer=None, root=root)
    assert out["status"] == "error"
    path, body = client.http.posts[-1]
    assert path.endswith("/progress") and body["error"] == "hub nedostupný"            # úloha beží ďalej


def test_zrusena_uloha_zastavi_automat(tmp_path: Path):
    from tester.hub.client import HubError

    root = tmp_path / "register"
    root.mkdir()
    shutil.copy(rg.header_path("mnq-vwapdrift"), root / "mnq-vwapdrift.md")
    header = (root / "mnq-vwapdrift.md").read_text(encoding="utf-8")

    class GoneHttp(FakeHttp):
        def post(self, path, body=None):
            super().post(path, body)
            raise HubError(409, "úloha nebeží")

    kroky: list[str] = []

    def factory(hyp, *, progress, **kw):
        class P:
            def run(self):
                progress("krok1", 0, 10)          # hub odpovie 409 = zrušená
                kroky.append("krok1")
                return Outcome(hyp, "done", "stav", "", "🟡", 10)

        return P()

    client = FakeClient()
    client.http = GoneHttp()
    out = service.handle(client, _task(header), pipeline_factory=factory, committer=None, root=root)
    assert out["status"] == "cancelled" and kroky == []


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
