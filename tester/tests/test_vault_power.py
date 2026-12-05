"""Prísnosť a sila trezoru (SMERNICA V2, bod 3 zo 4. 12. 2026, `69_A` §2): potrebný PF, falošné ✅ / 🟡 na nulovej
výhode (aj zhluky, šikmosť, chvosty) a syntetický trh so zasadenou výhodou celou cestou registra — všetko
v izolovanom registri (skutočné trezory sa nikdy nespália)."""

from __future__ import annotations

import pytest

from tester import register as rg
from tester import synth_pipeline as sp
from tester import vault_power as vp


@pytest.mark.parametrize("k,n,pf", [(164, 300, 1.51), (164, 1500, 1.20), (164, 150, 1.79), (11, 300, 1.39),
                                    (11, 1000, 1.20), (5, 300, 1.34), (5, 1500, 1.14)])
def test_potrebny_pf_sedi_s_tabulkou(k, n, pf):
    """Tabuľka 69_A §2.1 (RR 1) aj čísla z MacBooku (Nasdaq 300 → 1,51, 1 500 → 1,20) na ± 0,01."""
    assert vp.required_pf(n, rg.t_req(k)) == pytest.approx(pf, abs=0.01)


def test_sila_rastie_s_pf_a_obchodmi_a_klesa_s_k():
    t160, t5 = rg.t_req(160), rg.t_req(5)
    assert vp.power(1.25, 300, t160) < 0.1 < vp.power(1.25, 300, t5)
    assert vp.power(1.5, 1000, t160) > 0.99 and vp.power(1.0, 1000, t5) < 0.01
    assert vp.power(1.35, 500, t160) < vp.power(1.35, 1000, t160)


@pytest.mark.parametrize("scenario", vp.SCENARIOS)
def test_falosne_zelene_pri_nulovej_vyhode(scenario):
    """Nulová výhoda: `vault.evaluate` pustí ✅ / 🟡 najviac v 1,5 × α (α = 2,5 % pri k = 1; binomická rezerva).
    Zhluky (AR(1) ρ 0,3, 3 obchody za deň) sú tesne nad α (~3 % pri k 1, ~2× α pri k 11 — 75_B, rozhoduje
    používateľ, či t brať aj z HAC); hranica 1,5 × α ich ešte drží."""
    r = vp.false_positive_rate(scenario, k=1, n=300, sims=1500, seed=1)
    assert r["rate"] <= 1.5 * r["alpha"], r


def test_null_obchody_maju_nulovu_vyhodu_a_skos():
    import random

    from tester.vault import _skew, r_multiples

    rs = [x["r"] for x in r_multiples(vp.null_trades("sikmost", 20_000, random.Random(3)))]
    assert abs(sum(rs) / len(rs)) < 0.02 and _skew(rs) < -1
    assert len(vp.null_trades("zhluky", 300, random.Random(1))) == 300


def test_synteticka_cesta_s_vyhodou_prejde_a_bez_nej_nie(tmp_path):
    """≥ 6 z 10 semien so zasadenou výhodou prejde (🟡 / ✅), bez výhody 0 z 10 — v izolovanom registri."""
    pred = sp._register_snapshot()
    edge = [sp.run_seed(s, edge=True) for s in range(10)]
    null = [sp.run_seed(s, edge=False) for s in range(10)]
    assert sum(x["passed"] for x in edge) >= 6, [(x["seed"], x["status"], round(x["t"], 2)) for x in edge]
    assert sum(x["passed"] for x in null) == 0, [(x["seed"], x["status"], round(x["t"], 2)) for x in null]
    assert all(x["k"] == 12 for x in edge)                        # k0 11 + otvorenie
    assert sp._register_snapshot() == pred                         # skutočný register sa nezmenil


def test_davka_50_nahodnych_je_len_plan():
    plan = sp.plan_batch(50)
    assert plan["plan_total"] == 50 and len(plan["jobs"]) == 50 and all(len(j["grid"]) == 300 for j in plan["jobs"])
    assert not any(j["edge"] for j in plan["jobs"])
