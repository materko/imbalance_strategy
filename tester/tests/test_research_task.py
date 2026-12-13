"""Akceptačné testy výskumnej úlohy s rozpočtom (Etapa 3, P16).

- Úloha s chráneným obdobím, neznámou premennou alebo bez rozpočtu sa odmietne.
- Hypotéza mimo trhov, premenných, obdobia alebo s inými prahmi ako úloha sa odmietne a zapíše do registra.
- Každý experiment úlohy nesie v registri `task` a `task_sha`; spotreba sa počíta len z registra.
- Experiment, ktorý by prekročil rozpočet, sa zapíše ako `rejected` a úloha zastaví s reportom.
- Kandidát zastaví úlohu a dostane návrh hlavičky automaticky.
- Zmena úlohy po prvom experimente sa odmietne; necommitnutá hypotéza sa preskočí bez zápisu.
- Prenos do registra smernice vyžaduje kandidáta, doplnený návrh a nové meno; nič necommitne ani nezadá.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tester import register
from tester.research import registry
from tester.research import task as tk
from tester.tests.test_research import _cfg, _drift, _inst, _walk

TR = "20161101-20170220"


def _task(**kw):
    t = {"task_id": "rt-test", "goal": "test", "budget": {"max_hypotheses": 3, "max_variants": 10, "max_iterations": 5},
         "data": {"timerange": TR}, "markets": ["ES"], "features": ["*"],
         "criteria": {"test": "hac_t", "min_effect": 0.0, "alpha": 0.05, "min_n_eff": 30, "bootstrap": 300},
         "baseline": {"methods": ["random", "hour_matched", "unconditional", "circular_shift"], "iterations": 200},
         "stop": {"on_candidate": True, "max_without_progress": 3}}
    t.update(kw)
    return t


def _hyp(name, task, **kw):
    return tk.apply(_cfg(hypothesis_id=name, **kw), task)


class Env:
    def __init__(self, tmp: Path, df, task):
        self.tmp, self.df = tmp, df
        self.tasks, self.hyps, self.root, self.out = tmp / "tasks", tmp / "hyp", tmp / "reg", tmp / "out"
        for d in (self.tasks, self.hyps):
            d.mkdir(parents=True, exist_ok=True)
        self.write_task(task)

    def write_task(self, task):
        (self.tasks / f"{task['task_id']}.json").write_text(json.dumps(task), encoding="utf-8")

    def add(self, cfg):
        (self.hyps / f"{cfg['hypothesis_id']}.json").write_text(json.dumps(cfg), encoding="utf-8")

    def run(self, task_id="rt-test", committed=lambda p: True, **kw):
        return tk.run(task_id, root=self.root, task_dir=self.tasks, hyp_dir=self.hyps, out_dir=self.out,
                      committed=committed, code="test",
                      loader=lambda m, tr: (self.df, {"data_version": "synthetic", "files": []}, []),
                      instrument=lambda m: _inst(0.01), **kw)


@pytest.fixture(scope="module")
def edge_df():
    return _walk("2016-11-01", "2017-02-20", drift=_drift)


def test_task_validation():
    assert tk.validate(_task()) == []
    assert any("GuardError" in e or "trezor" in e.lower() or "L" in e
               for e in tk.validate(_task(data={"timerange": "20120101-20130101"})))
    assert any("premenná" in e for e in tk.validate(_task(features=["footprint_delta"])))
    assert any("max_variants" in e for e in tk.validate(_task(budget={"max_hypotheses": 1, "max_iterations": 1})))
    assert any("rt-" in e for e in tk.validate(_task(task_id="bad")))
    c = _task()
    del c["criteria"]["min_effect"]
    assert any("min_effect" in e for e in tk.validate(c))


def test_hypothesis_outside_task_scope():
    t = _task(features=["group:time", "group:trend"], timeframes=["1m"])
    ok = _hyp("rs-ok", t)
    assert tk.check_hypothesis(t, ok) == []
    assert any("trhy mimo" in e for e in tk.check_hypothesis(t, {**ok, "markets": ["MNQ"]}))
    assert any("premenné mimo" in e for e in tk.check_hypothesis(t, {**ok, "event": {"op": "gt", "args": [
        {"f": "rel_volume"}, 2]}}))
    assert any("TF mimo" in e for e in tk.check_hypothesis(t, {**ok, "timeframes": ["5m"]}))
    assert any("min_effect" in e for e in tk.check_hypothesis(t, {**ok, "min_effect": 0.5}))
    assert any("criteria.alpha" in e for e in tk.check_hypothesis(t, {**ok, "criteria": {**ok["criteria"], "alpha": 0.1}}))
    assert any("timerange" in e for e in tk.check_hypothesis(t, {**ok, "data": {"timerange": None}}))
    assert any("custom" in e for e in tk.check_hypothesis(t, {**ok, "event": {"op": "custom", "name": "inside_bar"}}))
    assert any("signál" in e for e in tk.check_hypothesis(t, {**ok, "event": {"op": "signal", "run": "x"}}))
    assert any("task" in e for e in tk.check_hypothesis(t, {**ok, "task": "rt-other"}))


def test_run_registers_task_and_stops_on_candidate(tmp_path, edge_df):
    t = _task()
    env = Env(tmp_path, edge_df, t)
    env.add(_hyp("rs-a-edge", t))
    env.add(_hyp("rs-b-later", t, event={"op": "eq", "args": [{"f": "minute"}, 30]}))
    r = env.run()
    assert [x["status"] for x in r["runs"]] == ["done"]
    assert r["runs"][0]["decision"] == "RESEARCH_CANDIDATE" and Path(r["runs"][0]["draft"]).exists()
    st = r["status"]
    assert st["stop"] == "našiel sa RESEARCH_CANDIDATE" and st["pending"] == ["rs-b-later.json"]
    ev = registry.experiments("rs-a-edge", env.root)
    assert {e["status"] for e in ev} == {"started", "done"}
    assert all(e["task"] == "rt-test" for e in ev) and ev[0]["task_sha"] == tk.task_sha(t)
    u = st["usage"]
    assert (u["hypotheses"], u["variants"], u["iterations"]) == (1, 1, 1)
    text = Path(r["report"]).read_text(encoding="utf-8")
    assert "RESEARCH_CANDIDATE" in text and "stojí" in text and "rs-b-later.json" in text
    assert env.run()["runs"] == []          # stojí: druhé spustenie nič nespustí


def test_budget_exhaustion_rejects_and_stops(tmp_path):
    t = _task(budget={"max_hypotheses": 5, "max_variants": 3, "max_iterations": 5}, stop={"on_candidate": False})
    env = Env(tmp_path, _walk("2016-11-01", "2016-12-20", seed=3), t)
    env.add(_hyp("rs-a", t, params={"m": [0, 15]}, event={"op": "eq", "args": [{"f": "minute"}, "$m"]}))
    env.add(_hyp("rs-b", t, params={"m": [30, 45]}, event={"op": "eq", "args": [{"f": "minute"}, "$m"]}))
    env.add(_hyp("rs-c", t))
    r = env.run()
    assert [x["status"] for x in r["runs"]] == ["done", "rejected"]
    assert "rozpočet úlohy" in r["runs"][1]["reason"][0]
    assert r["status"]["stop"] == "ďalší experiment by prekročil rozpočet"
    rej = registry.experiments("rs-b", env.root)
    assert rej[-1]["status"] == "rejected" and rej[-1]["task"] == "rt-test"
    assert registry.experiments("rs-c", env.root) == []


def test_changed_task_and_uncommitted_hypothesis(tmp_path):
    t = _task(stop={"on_candidate": False})
    env = Env(tmp_path, _walk("2016-11-01", "2016-12-20", seed=4), t)
    env.add(_hyp("rs-a", t))
    env.add(_hyp("rs-b", t, event={"op": "eq", "args": [{"f": "minute"}, 30]}))
    r = env.run(committed=lambda p: p.name != "rs-b.json")
    assert [x["status"] for x in r["runs"]] == ["done", "skipped"]
    assert registry.experiments("rs-b", env.root) == []
    with pytest.raises(tk.TaskError):
        tk.run("rt-test", root=env.root, task_dir=env.tasks, hyp_dir=env.hyps, committed=lambda p: "tasks" not in str(p))
    env.write_task({**t, "budget": {**t["budget"], "max_iterations": 50}})
    with pytest.raises(tk.TaskError, match="zmenila"):
        env.run()


def test_stop_rules():
    t = _task(budget={"max_hypotheses": 9, "max_variants": 99, "max_iterations": 9},
              stop={"on_candidate": True, "max_without_progress": 2, "until": "2026-12-31"})
    run = lambda d: {"status": "done", "decision": d}       # noqa: E731
    u = {"iterations": 3, "variants": 3, "rejected": [], "runs": [run("INCONCLUSIVE"), run("NO_EDGE_DETECTED"),
                                                                  run("UNSTABLE_EDGE")]}
    assert "bez pokroku" in tk.stop_reason(t, u)
    u["runs"][-1] = run("INCONCLUSIVE")
    from datetime import date
    assert tk.stop_reason(t, u, today=date(2026, 12, 13)) is None
    assert "termíne" in tk.stop_reason(t, u, today=date(2027, 1, 2))
    assert "iterácie" in tk.stop_reason(t, {**u, "iterations": 9})
    assert "RESEARCH_CANDIDATE" in tk.stop_reason(t, {**u, "runs": u["runs"] + [run("RESEARCH_CANDIDATE")]})


def test_handoff_rules(tmp_path, edge_df):
    t = _task()
    env = Env(tmp_path, edge_df, t)
    env.add(_hyp("rs-a-edge", t))
    r = env.run()
    exp = r["runs"][0]["experiment"]
    reg = tmp_path / "register"
    reg.mkdir()
    with pytest.raises(tk.TaskError, match="DOPLŇ"):
        tk.handoff(exp, "es-test-edge", out_dir=env.out, root=reg, check_spec=False)
    draft = env.out / exp / "header_draft.md"
    filled = draft.read_text(encoding="utf-8").replace("DOPLŇ-meno", "es-test-edge").replace("DOPLŇ", "vyplnené")
    draft.write_text(filled, encoding="utf-8")
    p = tk.handoff(exp, "es-test-edge", out_dir=env.out, root=reg, check_spec=False)
    assert p == reg / "es-test-edge.md" and "Príbuzné hypotézy (§15): rs-a-edge" in p.read_text(encoding="utf-8")
    assert register.header_family(register._sections(p.read_text(encoding="utf-8"))["Štúdie a výskumy"])["related"] \
        == ["rs-a-edge"]
    with pytest.raises(tk.TaskError, match="existuje"):
        tk.handoff(exp, "es-test-edge", out_dir=env.out, root=reg, check_spec=False)
    with pytest.raises(tk.TaskError, match="automat"):
        tk.handoff(exp, "es-test-edge2", out_dir=env.out, root=reg, check_spec=True)
    assert not (reg / "es-test-edge2.md").exists()
    s = json.loads((env.out / exp / "summary.json").read_text(encoding="utf-8"))
    s["decision"]["state"] = "INCONCLUSIVE"
    (env.out / exp / "summary.json").write_text(json.dumps(s), encoding="utf-8")
    with pytest.raises(tk.TaskError, match="RESEARCH_CANDIDATE"):
        tk.handoff(exp, "es-test-edge3", out_dir=env.out, root=reg, check_spec=False)


def test_example_task_is_valid():
    from tradebot.core.paths import RESEARCH_TASKS

    files = list(RESEARCH_TASKS.glob("rt-*.json"))
    assert files
    for p in files:
        t, _ = tk.load(p)
        assert tk.validate(t) == [], p.name
