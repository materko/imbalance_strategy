"""Pravidlá §13 smernice (5. 12. 2026): BHY na trezore, k_eff, roky a obchody na L."""

from __future__ import annotations

import random

import pytest

from tester import register as rg
from tester.smernica import rules


def test_bhy_bez_inych_hypotez_je_prisnejsi_ako_bonferroni():
    for m, t in ((1, 1.96), (20, 3.39), (30, 3.53), (160, 4.03)):
        r = rules.bhy_t_req(m)
        assert r["t_req"] == pytest.approx(t, abs=0.01) and r["rank"] == 1
        assert r["t_req"] >= rg.t_req(m) - 1e-12


def test_bhy_step_up_s_inymi_hypotezami():
    # dve iné hypotézy so silným t uvoľnia poradie 3: prah klesne pod prah poradia 1
    r1 = rules.bhy_t_req(20)["t_req"]
    r3 = rules.bhy_t_req(20, [4.0, 3.2])
    assert r3["rank"] == 3 and r3["t_req"] < r1
    # slabé iné hypotézy (p nad hranicou) nepomôžu
    assert rules.bhy_t_req(20, [1.0, 0.5])["t_req"] == pytest.approx(r1)
    with pytest.raises(ValueError):
        rules.bhy_t_req(0)


def test_k_eff_zhlukuje_kopie():
    rng = random.Random(3)
    months = [f"{y}-{m:02d}" for y in (2020, 2021, 2022) for m in range(1, 13)]
    base = {m: rng.gauss(0, 100) for m in months}
    series = {
        "ibs": base,
        "ibsnet": {m: v * 1.1 + rng.gauss(0, 5) for m, v in base.items()},       # kópia -> ten istý zhluk
        "orb": {m: rng.gauss(0, 100) for m in months},                           # iná myšlienka
        "bezradu": None,
        "malo": {months[0]: 10.0},                                               # menej ako 6 mesiacov
    }
    r = rules.k_eff(10, ["orb", "ibsnet", "ibs", "bezradu", "malo"], series)
    assert ["ibs", "ibsnet"] in r["clusters"] and ["orb"] in r["clusters"]
    assert sorted(r["alone"]) == ["bezradu", "malo"] and r["units"] == 5
    assert r["k_eff"] == 2 + 2 + 5
    assert rules.k_eff(500, ["ibs", "ibsnet"], series)["k_eff"] == 500 - 2 + 1     # podlaha ⌈k/50⌉ = 10 < 499
    assert rules.k_eff(500, [], {})["k_eff"] == 500


def test_roky_a_obchody_na_l():
    y3 = {"a": {"pf": 1.2, "trades": 80}, "b": {"pf": 0.7, "trades": 80}, "c": {"pf": 1.01, "trades": 80}}
    assert rules.years_positive_ok(y3) is True
    assert rules.years_positive_ok({**y3, "c": {"pf": 1.0, "trades": 80}}) is False
    y6 = {str(i): {"pf": 1.1 if i < 4 else 0.9, "trades": 80} for i in range(6)}
    assert rules.years_positive_ok(y6) is True                                      # 4 z 6
    assert rules.years_positive_ok({**y6, "3": {"pf": 0.9}}) is False
    assert rules.years_ok({"a": {"trades": 100}, "b": {"trades": 50}}) is True     # rok 50
    assert rules.years_ok({"a": {"trades": 100}, "b": {"trades": 49}}) is False
    assert rules.years_ok({"a": {"trades": 50}, "b": {"trades": 50}}) is True      # §16: priemer 75 netreba
    assert rules.years_ok({"a": {"trades": 25, "months": 6}, "b": {"trades": 50}}) is True    # pomerne 50·6/12
    assert rules.years_ok({"a": {"trades": 24, "months": 6}, "b": {"trades": 90}}) is False
    assert rules.RULES_VERSION == "V2-16" and rules.L_TRADES_YEAR_MIN == 50
    assert rules.years_ok(None) is None and rules.years_positive_ok({}) is None


def test_vault_t_req_z_vaults_json():
    data = {"markets": {"MNQ": {"k0": {"B": {"k": 160, "keys": ["a", "b"]}},
                                "k_eff": {"B": {"k_eff": 20}},
                                "opened": [{"hypothesis": "h1", "vault": "B", "keys": ["x"],
                                            "result": {"t": 4.5}},
                                           {"hypothesis": "h2", "vault": "B", "keys": ["y"]}]}}}
    assert rg.k_of("MNQ", "B", data) == 162 and rg.k_eff_of("MNQ", "B", data) == 22
    r = rg.vault_t_req("MNQ", "B", data, hypothesis="h2")
    assert r["m"] == 22 and r["others"] == 1 and r["rank"] == 2
    assert r["t_req"] < rules.bhy_t_req(22)["t_req"]
    assert rg.vault_t_req("MNQ", "B", data, hypothesis="h2", economic=True)["t_req"] == pytest.approx(r["t_req"] - 0.3)
    bez = {"markets": {"MNQ": {"k0": {"B": {"k": 160, "keys": []}}}}}
    assert rg.k_eff_of("MNQ", "B", bez) == 160
