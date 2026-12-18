"""E5 (41_METODIKA_E5.md): plán a seedy, medzera na začiatku B, štatistiky filtrov bez budúcej informácie, kalibrácia."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

from tester.calibration import e5
from tester.vault import newey_west_t

_REP = Path(__file__).resolve().parents[2] / "docs/audity/2026-12-14-alternativy-smernice/43_e5_report.py"
_spec = importlib.util.spec_from_file_location("e5rep", _REP)
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)


def test_plan_sizes_and_disjoint_seed_sets() -> None:
    a = e5.plan(("vyvoj", "vyber"))
    c = e5.plan(("potvrdenie",))
    assert len(e5.CELLS) == 27 and len(a) == 10_800 and len(c) == 5_400
    sa, sc = {j["seed"] for j in a}, {j["seed"] for j in c}
    assert not sa & sc and min(sa) == 4_500_000 and max(sa) < 4_620_000
    assert min(sc) == 4_620_000 and max(sc) < 4_700_000
    assert len({j["key"] for j in a}) == len(a)


def test_early_gap_first_third_has_no_edge() -> None:
    from tester.calibration.e2 import kappa, periods
    from tester.calibration.world import Scenario

    job = next(j for j in e5.plan(("vyvoj",)) if j["regime"] == "gap_early")
    w = e5._world({**job, "seed": 4_900_300}, 1.0)
    s = Scenario(**job["scn"])
    tb0, tb1 = periods(s.market)["B"]
    t = w.t_open
    first = (t >= tb0) & (t < tb0 + (tb1 - tb0) / 3)
    later = t >= tb0 + (tb1 - tb0) / 3
    assert first.any() and later.any()
    assert np.allclose(w._m[first], kappa(1.00, s.rr, s.cost_r))
    assert np.allclose(w._m[later], 1.0)                     # po medzere plná výhoda (T 1,50 → κ 1)


def test_nw_t_matches_production() -> None:
    x = np.random.default_rng([4_900_301]).standard_normal(400) * 0.9 + 0.08
    assert abs(rep.t_mean(x) - newey_west_t(x.tolist())) < 1e-9


def test_sequential_points_use_only_past_trades() -> None:
    rng = np.random.default_rng([4_900_302])
    xl = rng.standard_normal(800) + 0.2
    xb = rng.standard_normal(330) + 0.2
    days = np.arange(330)
    full = rep.seq_stats(xl, xb, days)
    cut = rep.seq_stats(xl, xb[:200], days[:200])
    for v in ("F2_100", "F3_100", "F5_50", "F7_0.25", "F8_300"):
        a = [p for p in full[v] if p[0] <= 200]
        b = cut[v]
        assert [p[0] for p in a] == [p[0] for p in b] and np.allclose([p[2] for p in a], [p[2] for p in b])
    assert [p[0] for p in full["F3_100"]] == [100, 150, 200, 250, 300, 330]


def test_cusum_and_slope_react_to_loss() -> None:
    rng = np.random.default_rng([4_900_303])
    xl = rng.standard_normal(1000) + 0.3
    good = rng.standard_normal(300) + 0.3
    bad = np.concatenate([rng.standard_normal(150) + 0.3, rng.standard_normal(150) - 0.3])
    sg, sb = rep.stats_of(xl, good), rep.stats_of(xl, bad)
    for v in ("F1_50", "F4", "F7_0.25", "F9", "F10"):
        assert sb[v] > sg[v]


def test_calibration_hits_level_on_dev_cell() -> None:
    rng = np.random.default_rng([4_900_304])
    dev = []
    for _ in range(400):
        xl = rng.standard_normal(600) + 0.2
        xb = rng.standard_normal(200) + 0.2
        dev.append({"regime": "stable_pf1.50", "n": 1000, "S": rep.stats_of(xl, xb),
                    "seq": rep.seq_stats(xl, xb, np.arange(200))})
    thr = rep.calibrate(dev, 0.05)
    assert set(thr) == {"1000"}
    for v in rep.ALL:
        fa = np.mean([rep.alarm(d, v, thr) for d in dev])
        assert fa <= 0.05 + 1e-9, v
    assert rep.alarm({"n": 1000}, "F1_50", thr) is False     # svet bez kandidáta nemá poplach


def test_e5c_guard_rejects_missing_winner_and_changed_code(tmp_path, monkeypatch) -> None:
    import json

    import pytest

    from tester.calibration import cli

    sel = tmp_path / "44.json"
    monkeypatch.setitem(cli.FROZEN, "e5c", (str(sel),))
    snap = {"/x/e5c/inputs/vaults.json": "aa", "/x/e5c/calibration.json": "bb"}
    sel.write_text(json.dumps({"winner": None, "code": "c1", "inputs": {"vaults.json": "aa", "calibration.json": "bb"}}))
    with pytest.raises(SystemExit, match="prípustný"):
        cli._e5c_guard("c1", snap)
    sel.write_text(json.dumps({"winner": "F1_50", "code": "c1", "inputs": {"vaults.json": "aa", "calibration.json": "bb"}}))
    cli._e5c_guard("c1", snap)
    with pytest.raises(SystemExit, match="kódu"):
        cli._e5c_guard("c2", snap)
    with pytest.raises(SystemExit, match="vstupy"):
        cli._e5c_guard("c1", {**snap, "/x/e5c/calibration.json": "zz"})


def test_run_gate_requires_exact_plan() -> None:
    keys = {j["key"] for j in e5.plan(("potvrdenie",))}
    meta = {"keys": keys, "ends_ok": True, "rows_code_ok": True, "interrupted_last": False, "errors": 0,
            "inputs_all": [{"a": "1"}, {"a": "1"}]}
    assert rep.run_gate(meta, [], ("potvrdenie",)) == []
    assert rep.run_gate({**meta, "keys": set(list(keys)[:-1])}, [], ("potvrdenie",))
    assert rep.run_gate({**meta, "inputs_all": [{"a": "1"}, {"a": "2"}]}, [], ("potvrdenie",))


def test_family_of_combination() -> None:
    assert rep.family("F11") == {"F1", "F7"} and rep.family("F7_0.25") == {"F7"}
