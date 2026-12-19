"""E4 (56_METODIKA_E4.md): počty plánov a výber `top10` pod kľúčmi epochy (`hp_*`), aby sa ťažisko nezahodilo."""

from __future__ import annotations

from collections import Counter
from types import SimpleNamespace

from tester.calibration import e4
from tester.calibration.runner import params_of_config
from tester.calibration.world import SPACE
from tester.hyperopt import build_plan, overrides


def test_pocty_planov():
    assert len(e4.plan()) == 16_920
    assert Counter(j["part"] for j in e4.plan()) == {"main": 9_600, "var": 7_200, "boot": 120}
    assert len(e4.conf_plan({})) == 5_400
    assert len(e4.conf_plan({"selector": "smooth"})) == 17_400
    assert len(e4.smoke_plan()) == 171


def test_top10_zapise_tazisko_pod_hp_kluce():
    plan = build_plan(dict(SPACE), strategy="aosapt", goal="break_even", min_trades=50)
    base = {"hp_len": 20, "hp_slopeLen": 3, "hp_bodyMin": 60, "hp_atrMult": 1.0, "hp_beR": 1.0}
    ep = [SimpleNamespace(params={**base, "hp_len": 20 + 5 * (i % 5), "hp_beR": 1.0 + 0.25 * (i % 3)},
                          loss=float(i), usable=True) for i in range(12)]
    s = SimpleNamespace(epochs=ep)
    free = e4.FREE_ORDER
    top = e4.select_top(s, plan, free)
    assert set(top) == set(base)
    best = params_of_config(overrides(plan, ep[0].params))
    got = params_of_config(overrides(plan, top))
    assert got != best
    assert got["len"] == 30 and got["beR"] == 1.25          # ťažisko 10 najlepších: len 29 → 30, beR 1,225 → 1,25


def _m57():
    import importlib.util
    import sys
    from pathlib import Path

    p = Path(__file__).resolve().parents[2] / "docs/audity/2026-12-14-alternativy-smernice/57_e4_report.py"
    argv, sys.argv = sys.argv, ["57", "e4_smoke"]
    try:
        spec = importlib.util.spec_from_file_location("m57_test", p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    finally:
        sys.argv = argv
    return m


def test_k4_bez_vyberu_a_tesne_nad_prahom():
    m = _m57()
    for pf, n in ((1.6, 725), (2.0, 290), (1.8, 440)):
        mu, se = m._from(pf, n)
        t = mu / se
        for d in (0.0, 0.3, 1.2):        # ďaleko nad prahom: K4 ≈ μ̂_B pri akomkoľvek t trezoru
            assert abs(m.k4(pf, n, 1.0, t - d)["pf"] - pf) < 0.02
    mu, se = m._from(1.3, 600)
    for t_req in (3.0, 3.05, 3.09, 3.1):     # t tesne nad prahom: odhad existuje a je pod μ̂_B
        r = m.k4(1.3, 600, t_req, 3.1)
        assert r is not None and r["pf"] < 1.3 and r["lo"] <= r["pf"] <= r["hi"]
