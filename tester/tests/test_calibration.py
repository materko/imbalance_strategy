"""Kalibrácia smernice (`tester.calibration`): deterministický svet, kalibrácia sily, izolácia od registra a
produkčné funkcie v ceste (syntetický runner)."""

from __future__ import annotations

import json

import pytest

from tester.calibration.pipeline import run_one
from tester.calibration.runner import SyntheticRunner
from tester.calibration.world import CENTER, Scenario, World, calibrate


def test_svet_je_deterministicky():
    a = World(Scenario("stable", pf=1.5), 7, amp=0.3)
    b = World(Scenario("stable", pf=1.5), 7, amp=0.3)
    ra = a.rows(CENTER, 0, 4e9)
    assert ra == b.rows(CENTER, 0, 4e9) and len(ra) > 100
    assert ra != World(Scenario("stable", pf=1.5), 8, amp=0.3).rows(CENTER, 0, 4e9)


def test_susedia_zdielaju_obchody_vzdialeni_malo():
    w = World(Scenario("null", trades_L=600), 3)
    a = set(w.r_gross(w.opt_params())[0])
    p = dict(w.opt_params())
    p["len"] += 5
    far = {"len": 10, "slopeLen": 1, "bodyMin": 50, "atrMult": 0.5, "beR": 0.5}
    b, c = set(w.r_gross(p)[0]), set(w.r_gross(far)[0])
    assert len(a & b) / len(a | b) > 0.7 > 0.3 > len(a & c) / len(a | c)


@pytest.mark.parametrize("family", ["binary", "garch", "regime"])
def test_kalibracia_sily_sedi_na_nezavislej_vzorke(family):
    c = calibrate(Scenario("stable", family, 1.30, 300), trades=60_000)
    lo, hi = c["verify_L"]["ci95"]
    assert lo - 0.03 <= 1.30 <= hi + 0.03


def test_bez_vyhody_je_cisty_pf_pod_1():
    c = calibrate(Scenario("null"), trades=60_000)
    assert c["amp"] == 0.0 and c["verify_L"]["pf"] < 1.0


def test_runner_ma_rozhranie_native_runnera():
    r = SyntheticRunner(World(Scenario("stable", pf=1.5), 1, amp=0.3))
    cfg = json.dumps({**CENTER, "riskDollar": 1000})
    out = r.run_many([(cfg, "20190505-20200505")])
    assert out and out[0]["rows"] and {"profit_abs", "open_date", "close_date", "initial_stop_loss_abs"} <= set(out[0]["rows"][0])


def test_cesta_nezapise_do_registra():
    from tester.synth_pipeline import _register_snapshot

    pred = _register_snapshot()
    rec = run_one(Scenario("stable", pf=1.75, trades_L=600), 1, 0.4, stop_early=False)
    assert _register_snapshot() == pred
    assert set(rec["steps"]) >= {"k3", "k4", "k5", "k6", "k9", "k8"}
    assert rec["steps"]["k4"]["best_in_region"] in (True, False)
