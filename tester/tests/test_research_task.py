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
from tester.research import engine, registry
from tester.research import task as tk
from tester.tests.test_research import ES_ROLLS_2016, _cfg, _drift, _inst, _walk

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
                      loader=lambda m, tr: (self.df, {"data_version": "synthetic", "files": []}, list(ES_ROLLS_2016)),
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



def test_task_pins_decision_rules():
    """Audit A1.4 a A1.11: úloha pripína stabilitu, seed, rodinu a metriku; premenná ako reťazec sa kontroluje."""
    t = _task(features=["group:time"], family_id="fam-x", primary_metric="net_atr@10",
              baseline={"methods": ["unconditional", "circular_shift"], "iterations": 200, "seed": 5})
    ok = _hyp("rs-ok", t)
    assert tk.check_hypothesis(t, ok) == []
    assert any("stability" in e for e in tk.check_hypothesis(t, {**ok, "stability": {"cost_check": 0.0}}))
    assert any("seed" in e for e in tk.check_hypothesis(t, {**ok, "baseline": {**ok["baseline"], "seed": 6}}))
    assert any("family_id" in e for e in tk.check_hypothesis(t, {**ok, "family_id": "fam-y"}))
    assert any("primary_metric" in e for e in tk.check_hypothesis(t, {**ok, "primary_metric": "gross_atr@10"}))
    assert any("premenné mimo" in e for e in tk.check_hypothesis(t, {**ok, "event": {"op": "gt", "args": [
        "rel_volume", 2]}}))
    assert any("circular_shift" in e for e in tk.validate(_task(baseline={"methods": ["random"], "iterations": 200})))
    t2 = _task(features=["group:time"])
    ok2 = _hyp("rs-ok2", t2)
    assert any("net_" in e for e in tk.check_hypothesis(t2, {**ok2, "primary_metric": "gross_atr@10"}))
    assert any("net_" in e for e in tk.check_hypothesis(t2, {**ok2, "primary_metric": "rel_pct@10"}))
    assert any("signal_close" in e for e in tk.check_hypothesis(t2, {**ok2, "entry": {"mode": "signal_close"}}))


def test_direct_reject_keeps_hypothesis_pending(tmp_path):
    """Audit C.2: zamietnutie priameho behu hypotézu úlohy neuzavrie."""
    t = _task()
    env = Env(tmp_path, _walk("2016-11-01", "2016-12-20", seed=3), t)
    cfg = _hyp("rs-a1", t)
    env.add(cfg)
    with pytest.raises(engine.ResearchError, match="task run"):
        engine.run(cfg, root=env.root, out_dir=env.out, loader=lambda m, tr: (env.df, {}, []),
                   instrument=lambda m: _inst(), code="test")
    assert [p.name for p in tk.pending(t, env.root, env.hyps)] == ["rs-a1.json"]



def test_pinned_change_in_task_is_rejected_once(tmp_path):
    """Audit C.6: zmena pripnutého poľa sa v úlohe zapíše raz a hypotéza z `pending` vypadne."""
    t = _task(stop={"on_candidate": False})
    env = Env(tmp_path, _walk("2016-11-01", "2016-12-20", seed=3), t)
    env.add(_hyp("rs-a1", t))
    assert [x["status"] for x in env.run()["runs"]] == ["done"]
    env.add({**_hyp("rs-a1", t), "family_id": "other-fam"})
    assert [x["status"] for x in env.run()["runs"]] == ["rejected"]
    assert env.run()["runs"] == []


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
    env.add(_hyp("rs-a1", t, params={"m": [0, 15]}, event={"op": "eq", "args": [{"f": "minute"}, "$m"]}))
    env.add(_hyp("rs-b1", t, params={"m": [30, 45]}, event={"op": "eq", "args": [{"f": "minute"}, "$m"]}))
    env.add(_hyp("rs-c1", t))
    r = env.run()
    assert [x["status"] for x in r["runs"]] == ["done", "rejected"]
    assert "rozpočet úlohy" in r["runs"][1]["reason"][0]
    assert r["status"]["stop"] == "ďalší experiment by prekročil rozpočet"
    rej = registry.experiments("rs-b1", env.root)
    assert rej[-1]["status"] == "rejected" and rej[-1]["task"] == "rt-test"
    assert registry.experiments("rs-c1", env.root) == []


def test_changed_task_and_uncommitted_hypothesis(tmp_path):
    t = _task(stop={"on_candidate": False})
    env = Env(tmp_path, _walk("2016-11-01", "2016-12-20", seed=4), t)
    env.add(_hyp("rs-a1", t))
    env.add(_hyp("rs-b1", t, event={"op": "eq", "args": [{"f": "minute"}, 30]}))
    r = env.run(committed=lambda p: p.name != "rs-b1.json")
    assert [x["status"] for x in r["runs"]] == ["done", "skipped"]
    assert registry.experiments("rs-b1", env.root) == []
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
    reg = env.root
    with pytest.raises(tk.TaskError, match="DOPLŇ"):
        tk.handoff(exp, "es-test-edge", out_dir=env.out, root=reg, check_spec=False)
    draft = env.out / exp / "header_draft.md"
    filled = draft.read_text(encoding="utf-8").replace("DOPLŇ-meno", "es-test-edge").replace("DOPLŇ", "vyplnené")
    draft.write_text(filled, encoding="utf-8")
    with pytest.raises(tk.TaskError, match="meno výskumu"):
        tk.handoff(exp, "rs-a-edge2", out_dir=env.out, root=reg, check_spec=False)
    p = tk.handoff(exp, "es-test-edge", out_dir=env.out, root=reg, check_spec=False)
    assert p == reg / "es-test-edge.md" and "Príbuzné hypotézy (§15): rs-a-edge" in p.read_text(encoding="utf-8")
    assert register.header_family(register._sections(p.read_text(encoding="utf-8"))["Štúdie a výskumy"])["related"] \
        == ["rs-a-edge"]
    with pytest.raises(tk.TaskError, match="existuje"):
        tk.handoff(exp, "es-test-edge", out_dir=env.out, root=reg, check_spec=False)
    with pytest.raises(tk.TaskError, match="automat"):
        tk.handoff(exp, "es-test-edge2", out_dir=env.out, root=reg, check_spec=True)
    assert not (reg / "es-test-edge2.md").exists()
    # summary.json bez udalosti done v registri: stav sa berie z registra (audit A1.14)
    fake = env.out / "rx-fake"
    fake.mkdir()
    (fake / "header_draft.md").write_text(filled, encoding="utf-8")
    (fake / "summary.json").write_text(json.dumps({"decision": {"state": "RESEARCH_CANDIDATE"}}), encoding="utf-8")
    with pytest.raises(tk.TaskError, match="RESEARCH_CANDIDATE"):
        tk.handoff("rx-fake", "es-test-edge3", out_dir=env.out, root=reg, check_spec=False)
    # kandidát bez úlohy sa neprenáša (audit C.3)
    free = _cfg(hypothesis_id="rs-free", data={"timerange": TR})
    res = engine.run(free, root=reg, out_dir=env.out, free=True, loader=lambda m, tr: (edge_df, {}, list(ES_ROLLS_2016)),
                     instrument=lambda m: _inst(0.01), code="test")
    assert res["decision"] == "RESEARCH_CANDIDATE"
    (env.out / res["experiment"] / "header_draft.md").write_text(filled, encoding="utf-8")
    with pytest.raises(tk.TaskError, match="nepatrí úlohe"):
        tk.handoff(res["experiment"], "es-test-edge4", out_dir=env.out, root=reg, check_spec=False)


def test_example_task_is_valid():
    from tradebot.core.paths import RESEARCH_TASKS

    files = list(RESEARCH_TASKS.glob("rt-*.json"))
    assert files
    for p in files:
        t, _ = tk.load(p)
        assert tk.validate(t) == [], p.name


def test_thresholds_of_19_4_cannot_be_weakened():
    """Hypotéza ani úloha nezoslabí prahy §19.4 (audit kontrolóra 13. 12. 2026, nález 1); prísnejšie prahy prejdú."""
    from tester.research import hypothesis as hy

    base = _cfg()
    assert hy.validate(base) == []
    weak = [
        {"criteria": {**base["criteria"], "alpha": 0.45}},
        {"criteria": {**base["criteria"], "min_n_eff": 3}},
        {"min_effect": -5},
        {"stability": {"cost_check": 0}},
        {"stability": {"years_min": 0}},
        {"stability": {"delay_check": 0}},
        {"stability": {"years_positive_min": 0.5}},
        {"stability": {"plateau_neighbor_median_ratio": 0.1}},
        {"stability": {"plateau_neighbor_min_positive": False}},
    ]
    for kw in weak:
        assert any("§19.4" in e or "záporný" in e for e in hy.validate(_cfg(**kw))), kw
    strict = _cfg(criteria={**base["criteria"], "alpha": 0.01, "min_n_eff": 50},
                  stability={"cost_check": 2.0, "delay_check": 2, "years_min": 3})
    assert hy.validate(strict) == []
    assert any("§19.4" in e for e in tk.validate(_task(criteria={**_task()["criteria"], "alpha": 0.45})))
    assert any("§19.4" in e for e in tk.validate(_task(criteria={**_task()["criteria"], "min_n_eff": 2})))
    assert any("§19.4" in e for e in tk.validate(_task(stability={"cost_check": 0})))


def test_committed_hypotheses_and_tasks_meet_19_4():
    from tester.research import hypothesis as hy

    root = Path(__file__).resolve().parents[2] / "tester" / "research"
    for p in sorted((root / "hypotheses").glob("rs-*.json")):
        cfg = hy.load(p)
        assert hy.threshold_errors(cfg.get("criteria"), cfg.get("stability"), cfg.get("min_effect")) == [], p.name
    for p in sorted((root / "tasks").glob("rt-*.json")):
        t = json.loads(p.read_text(encoding="utf-8"))
        assert hy.threshold_errors(t.get("criteria"), t.get("stability"), (t.get("criteria") or {}).get("min_effect")) == [], p.name
