"""Súbeh zápisu stavu agenta (`tester/agent_state.json`, 15. 12. 2026: paralelné `cli run --remote` a agent webapp).

- Dva procesy CLI naraz (`record_sent`, štart na signál): žiadny záznam sa nestratí a pokazený súbor nevznikne.
- Agent (`save_state`) a CLI naraz v dvoch procesoch: na disku sú záznamy oboch.
- Agent po zápise CLI: záznam CLI ostane na disku aj v pamäti agenta, záznam agenta má prednosť; záznam, ktorý
  vyzdvihlo CLI (`update_sent`, `collected`), prevezme agent z disku.
- Súbor, ktorý sa nedá prečítať, CLI neprepíše.
- `record_sent` nechá `computing` a `undelivered` agenta, ako sú na disku.
- `read_json` pri `PermissionError` (zapisovač práve robí `os.replace`) počká a prečíta súbor znova.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from tester.hub.config import AgentState, load_state, record_sent, save_state, update_sent

REPO = Path(__file__).resolve().parents[2]
N = 150

#: proces čaká na súbor `go`, aby oba písali naraz (štart Pythonu trvá dlhšie ako zápisy)
_WORKER = """
import sys, time
from pathlib import Path
from tester.hub.config import AgentState, record_sent, save_state
path, who, n, go = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3]), Path(sys.argv[4])
(go.parent / f"ready-{who}").write_text("1")
while not go.exists():
    time.sleep(0.005)
agent = AgentState()
for i in range(n):
    if who == "agent":
        agent.sent[f"{who}-{i}"] = {"note": who}
        save_state(agent, path)
    else:
        record_sent(f"{who}-{i}", {"kind": "backtest", "note": who, "run_ids": [], "error": None}, path)
"""


def _naraz(tmp_path, who: tuple[str, ...]) -> dict:
    import time

    path, go = tmp_path / "agent_state.json", tmp_path / "go"
    procs = [subprocess.Popen([sys.executable, "-c", _WORKER, str(path), w, str(N), str(go)], cwd=REPO) for w in who]
    deadline = time.monotonic() + 120
    while not all((tmp_path / f"ready-{w}").exists() for w in who) and time.monotonic() < deadline:
        time.sleep(0.01)
    go.write_text("1")
    assert [p.wait(timeout=300) for p in procs] == [0] * len(who)
    assert not list(tmp_path.glob("*.corrupt-*")) and not list(tmp_path.glob(".*.tmp"))
    assert not (tmp_path / "agent_state.json.lock").exists()
    return json.loads(path.read_text(encoding="utf-8"))["sent"]


def test_dva_procesy_cli_nestratia_zaznam(tmp_path):
    sent = _naraz(tmp_path, ("a", "b"))
    assert set(sent) == {f"{w}-{i}" for w in "ab" for i in range(N)}


def test_agent_a_cli_naraz_nestratia_zaznam(tmp_path):
    sent = _naraz(tmp_path, ("agent", "cli"))
    assert set(sent) == {f"{w}-{i}" for w in ("agent", "cli") for i in range(N)}


def test_agent_po_zapise_cli_zaznam_cli_necha(tmp_path):
    path = tmp_path / "agent_state.json"
    agent = AgentState(sent={"a1": {"status": "done"}, "spolu": {"status": "done"}}, computing={"c1": {"x": 1}})
    save_state(agent, path)
    record_sent("cli1", {"status": "queued"}, path)
    record_sent("spolu", {"status": "queued"}, path)          # CLI nevie, že agent už má výsledok
    agent.sent["a2"] = {"status": "running"}
    save_state(agent, path)
    disk = load_state(path)
    assert set(disk.sent) == {"a1", "a2", "cli1", "spolu"} and "cli1" in agent.sent
    assert disk.sent["spolu"] == {"status": "done"}           # záznam v pamäti agenta má prednosť
    assert disk.computing == {"c1": {"x": 1}}
    update_sent("cli1", path, status="done", run_ids=["r1"], collected="2026-12-16T10:00:00+00:00")
    update_sent("nie-je", path, status="done")                # neznámy záznam sa nezakladá
    save_state(agent, path)
    assert agent.sent["cli1"]["collected"] and load_state(path).sent["cli1"]["run_ids"] == ["r1"]
    assert "nie-je" not in load_state(path).sent


def test_necitatelny_subor_cli_neprepise(tmp_path, monkeypatch):
    from tester.hub import config

    path = tmp_path / "agent_state.json"
    save_state(AgentState(computing={"c1": {"x": 1}}), path)
    monkeypatch.setattr(config, "read_json", lambda p, default, **k: default)   # PermissionError po všetkých pokusoch
    record_sent("cli1", {"status": "queued"}, path)
    monkeypatch.undo()
    assert load_state(path).computing == {"c1": {"x": 1}} and not load_state(path).sent


def test_record_sent_necha_computing_agenta(tmp_path):
    path = tmp_path / "agent_state.json"
    save_state(AgentState(computing={"c1": {"x": 1}}, undelivered={"u1": {"y": 2}}), path)
    record_sent("cli1", {"status": "queued"}, path)
    disk = load_state(path)
    assert disk.computing == {"c1": {"x": 1}} and disk.undelivered == {"u1": {"y": 2}} and set(disk.sent) == {"cli1"}


def test_read_json_pri_permission_error_pocka(tmp_path, monkeypatch):
    from tradebot.core import atomic

    path = tmp_path / "s.json"
    path.write_text('{"sent": {"x": {}}}', encoding="utf-8")
    povodne = Path.read_text
    pokusy = []

    def read_text(self, *a, **k):
        if self == path and len(pokusy) < 2:
            pokusy.append(1)
            raise PermissionError(32, "subor drzi iny proces")
        return povodne(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(atomic.time, "sleep", lambda s: None)
    assert atomic.read_json(path, None) == {"sent": {"x": {}}} and len(pokusy) == 2
