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


@pytest.mark.parametrize("target", [0.7, 0.5, 0.3])
def test_prekryv_susedov_sedi_s_cielom(target):
    w = World(Scenario("null", trades_L=600, overlap=target), 3)
    a = set(w.r_gross(w.opt_params())[0])
    js = []
    for k, st in (("len", 5), ("bodyMin", 5), ("beR", 0.25)):
        p = dict(w.opt_params())
        p[k] += st
        b = set(w.r_gross(p)[0])
        js.append(len(a & b) / len(a | b))
    assert abs(sum(js) / len(js) - target) < 0.05


def test_svet_nezavisi_od_nakladu_a_spike_ma_izolovane_maxima():
    a = World(Scenario("stable", pf=1.5, cost_r=0.05), 4, amp=0.3)
    b = World(Scenario("stable", pf=1.5, cost_r=0.03), 4, amp=0.3)
    assert list(a.r_gross(CENTER)[0]) == list(b.r_gross(CENTER)[0])
    s = World(Scenario("spike", pf=1.5), 2, amp=0.3)
    assert s.edge_of(s.opt_params()) == pytest.approx(1.0)
    p = dict(s.opt_params())
    p["len"] = p["len"] + 5 if p["len"] < 50 else p["len"] - 5
    assert s.edge_of(p) < 0.3          # sused o 1 krok je už mimo maxima


def test_kalibracia_hlasi_hruby_aj_cisty_pf():
    c = calibrate(Scenario("null"), trades=60_000)
    v = c["verify_L"]
    assert v["pf_gross"] == pytest.approx(1.0, abs=0.03) and v["pf"] < v["pf_gross"]
    assert v["ci95_gross"][0] <= v["pf_gross"] <= v["ci95_gross"][1]


# -- alternatívy smernice (14. 12. 2026) ------------------------------------------------------------------------------

def test_pozorovany_rezim_pouziva_len_minulost():
    import numpy as np

    from tester.calibration.world import _observed_regime

    rng = np.random.default_rng(1)
    atr = np.exp(np.cumsum(rng.normal(0, 0.05, 600)))
    a = _observed_regime(atr)
    b = atr.copy()
    b[400:] *= 5.0                       # budúcnosť od dňa 400 sa zmení
    assert (a[:401] == _observed_regime(b)[:401]).all()      # režim dňa d používa najviac deň d − 1
    assert set(a[61:]) == {1, 2, 3}


def test_rezimovy_svet_filter_a_optimum():
    w = World(Scenario("rtrue", pf=1.5, trades_L=600), 2, amp=0.3)
    opt = w.opt_params()
    assert opt["regf"] == 3
    allr = w.r_gross({k: v for k, v in opt.items() if k != "regf"})[0]
    hi = w.r_gross(opt)[0]
    assert set(hi) <= set(allr) and (w.obs[hi] == 3).all()
    assert w.true_mean_r(opt, "L", net=False) > 2 * w.true_mean_r({**opt, "regf": 0}, "L", net=False) > 0
    # mimo režimových scenárov filter nič nerobí
    s = World(Scenario("stable", pf=1.5, trades_L=600), 2, amp=0.3)
    assert list(s.r_gross({**s.opt_params(), "regf": 3})[0]) == list(s.r_gross(s.opt_params())[0])


def test_schemy_wf_su_vopred_dane_a_bez_vykonnosti():
    from tester.calibration.alternatives import scheme_tests
    from tester.walkforward import train_count, wf_windows

    assert scheme_tests("MNQ", "prod", 0, None)[0] == wf_windows("MNQ")[train_count("MNQ"):]
    k8, why = scheme_tests("MNQ", "fixed", 8, None)
    assert why is None and len(k8) == 8 and k8[0][:8] == "20201105" and k8[-1].endswith("20221001")
    assert all(a.split("-")[1] == b.split("-")[0] for a, b in zip(k8, k8[1:]))
    assert len(scheme_tests("MNQ", "trades", 50, 520.0)[0]) == 10
    assert scheme_tests("MNQ", "trades", 100, 150.0)[1]            # K < 2 → WF sa nevykoná (neprejde)
    assert len(scheme_tests("MNQ", "combo", 50, 5000.0)[0]) == 7   # ⌊23 mesiacov / 3⌋


def test_wf_custom_pri_produkcnom_deleni_je_produkcny_walk_forward():
    from tester.calibration.alternatives import scheme_tests, wf_custom
    from tester.calibration.pipeline import market_constants
    from tester.calibration.world import SPACE
    from tester.hyperopt import build_plan
    from tester.native_hyperopt import walk_forward

    scn = Scenario("stable", pf=1.5, trades_L=300)
    mc = market_constants("MNQ")
    plan = build_plan(dict(SPACE), strategy="aosapt", goal="break_even")
    wf = walk_forward(SyntheticRunner(World(scn, 4, amp=0.3)), plan, None, mc["wf"], epochs=20, seed=4,
                      train_windows=mc["train"], keep_trades=True, log=lambda *a, **k: None)
    my = wf_custom(SyntheticRunner(World(scn, 4, amp=0.3)), plan, scheme_tests("MNQ", "prod", 0, None)[0], 18, 20, 4)
    assert [(f["params"], list(f["train"]), f["test"], [t["pnl"] for t in f["trades"]]) for f in wf.folds] == \
        [(f["params"], f["train"], f["test"], [t["pnl"] for t in f["trades"]]) for f in my]


def test_t2_zjednoteny_rychly_model_ma_obchody_emulatora():
    from dataclasses import replace

    from tester.calibration.emulated import EmulatedRunner

    w = World(replace(Scenario("stable", pf=1.5, trades_L=150), cost_r=0.0329), 5, amp=0.3)
    p = w.opt_params()
    win = "20190505-20200505"
    e, f = EmulatedRunner(w).rows(p, win), SyntheticRunner(w, one_position=True).rows(p, win)
    assert len(e) == len(f) > 20
    assert [x["profit_abs"] > 0 for x in e] == [x["profit_abs"] > 0 for x in f]
    assert len(SyntheticRunner(w).rows(p, win)) >= len(f)


def test_narocne_nuly_nemaju_vyhodu_v_trezore():
    """ALT2: náročnejšie nuly majú v B skutočnú čistú hodnotu ≤ 0 (výhoda je len v L alebo len zdanlivá)."""
    from tester.calibration.world import Scenario, World

    for kind, pf in (("lonly", 1.4), ("lpart", 1.4), ("nwide", 1.4), ("rfake", 1.4), ("nacorr", None)):
        s = Scenario(kind, "binary", pf, 600, cost_r=0.0329)
        for seed in range(3):
            w = World(s, seed, amp=0.3)
            assert w.true_mean_r(w.opt_params(), "B") <= 0
            if kind != "nacorr":
                assert w.true_mean_r(w.opt_params(), "L", net=False) > 0


def test_plato_kategoricky_filter_nie_je_sused():
    from tester.calibration.alternatives import space_of
    from tester.plateau import v2_neighbours
    from tester.calibration.world import Scenario

    sp = space_of(Scenario("rtrue", "binary", 1.5, 600))
    center = {"len": 30, "slopeLen": 5, "bodyMin": 70, "atrMult": 1.5, "beR": 1.5, "kind": "RMA"}
    ns = v2_neighbours(dict(sp), center)
    assert any("kind" in n["params"] for n in ns)
    assert any("kind" not in n["params"] for n in ns)
