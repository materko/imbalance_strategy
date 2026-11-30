"""Walk-forward V2 (`tester.walkforward`, krok 6): zápis `wf_result` do registra, fill a skip-roll vo výstupe,
stabilita parametrov a odmietnutie nástroja mimo §1 (40_C2 C2-5). C# a register sú nahradené — test meria len
to, čo robí `main` s výsledkom."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest


class _Runner:
    def __init__(self, strategy, inst, tf, fee, jobs, fill="default", skip_roll="auto"):
        self.fill_mode = "v2" if fill in ("default", "v2") else "v1"
        self.blocked = [(1, 2)] if skip_roll != "off" else []
        self.args = dict(strategy=strategy, fill=fill, skip_roll=skip_roll)


def _patch(monkeypatch, tmp_path, folds):
    from tester import native_hyperopt, register as rg

    events, appended = [], []
    monkeypatch.setattr(rg, "require_header", lambda h: None)
    monkeypatch.setattr(rg, "header_path", lambda h: SimpleNamespace(read_text=lambda **k: "## Mriežka\nrrRatio\n"))
    monkeypatch.setattr(rg, "lock_wf", lambda h: None)
    monkeypatch.setattr(rg, "append", lambda h, rec: appended.append(rec))
    monkeypatch.setattr(rg, "append_event", lambda h, kind, data: events.append((kind, data)))
    monkeypatch.setattr(native_hyperopt, "NativeRunner", _Runner)
    monkeypatch.setattr(native_hyperopt, "walk_forward",
                        lambda *a, **k: SimpleNamespace(folds=folds, epochs=[]))
    return events, appended


def _folds(*params):
    return [{"fold": i, "params": p, "test": "20210101-20210701", "oos_days": 180, "is_days": 540, "is_pnl_pct": 10.0,
             "trades": [{"pnl": 50.0, "close": "2021-02-01T15:00:00+00:00"},
                        {"pnl": -20.0, "close": "2021-03-01T15:00:00+00:00"}]} for i, p in enumerate(params)]


def test_wf_zapise_wf_result_s_fill_v2_a_out(monkeypatch, tmp_path):
    from tester import walkforward as wf

    events, _ = _patch(monkeypatch, tmp_path, _folds({"rrRatio": 1.0}, {"rrRatio": 1.5}, {"rrRatio": 1.5}))
    out = tmp_path / "wf.json"
    wf.main(["--hypothesis", "h", "--strategy", "orbnet", "--instrument", "mnq_databento",
             "--param", "rrRatio=1:3:0.5", "--out", str(out)])
    kind, data = events[-1]
    assert kind == "wf_result" and data["gates"]["mode"] == "walkforward_v2" and data["fill"] == "v2"
    assert data["skip_roll"] == "auto" and "daily" not in data["gates"] and data["gates"]["stable_ok"]
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["mode"] == "walkforward_v2" and d["fill"] == "v2" and d["skip_roll"] == "auto"


def test_wf_vyslovne_v1_a_skok_parametra(monkeypatch, tmp_path):
    from tester import walkforward as wf

    events, _ = _patch(monkeypatch, tmp_path, _folds({"rrRatio": 1.0}, {"rrRatio": 3.0}))
    wf.main(["--hypothesis", "h", "--strategy", "orbnet", "--instrument", "mnq_databento",
             "--param", "rrRatio=1:3:0.5", "--fill", "v1", "--skip-roll", "off"])
    _kind, data = events[-1]
    assert data["fill"] == "v1" and data["skip_roll"] == "off"
    assert not data["gates"]["stable_ok"] and not data["gates"]["passed"] and data["gates"]["param_jumps"]


def test_wf_mimo_par_1_odmietnute():
    from tester import walkforward as wf

    with pytest.raises(SystemExit):
        wf.main(["--hypothesis", "h", "--strategy", "orbnet", "--instrument", "aapl_ibkr", "--param", "rrRatio=1:3:0.5"])
