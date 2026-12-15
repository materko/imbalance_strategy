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


def test_n_eff_klesa_pri_autokorelacii():
    import random

    from tester.calibration.alternatives import n_eff

    rnd = random.Random(1)
    iid = [rnd.gauss(0, 1) for _ in range(2000)]
    ar, x = [], 0.0
    for e in iid:
        x = 0.6 * x + e
        ar.append(x)
    a, b = n_eff(iid), n_eff(ar)
    assert a["n_eff"] > 0.8 * 2000 and a["n_eff"] <= 2000
    assert b["n_eff"] < 0.4 * 2000 and abs(b["rho1"] - 0.6) < 0.1


def test_potvrdenie_plan_je_funkcia_kroku_4_a_poradia_seedu():
    from tester.calibration.confirm_alt import BY_NAME, TARGET, group_seeds, plan, sample, seed_of

    jobs = plan([])
    assert len({j["seed"] for j in jobs}) == len(jobs) and min(j["seed"] for j in jobs) >= 2_000_000
    g = BY_NAME["h_garch"]
    base = seed_of(g, 0)

    def row(i: int, k4: bool, **kw) -> dict:
        return {"group": g.name, "seed": base + i, "steps": {"k4": {"passed": k4}}, **kw}

    # neúplná predpona -> bez predĺženia; úplná s málo prechodmi -> ďalšia dávka; dosť prechodov -> stop
    part = [row(i, i % 50 == 0) for i in range(g.fixed - 1)]
    assert len(group_seeds(g, part)) == g.fixed
    full = [row(i, i % 50 == 0) for i in range(g.fixed)]
    assert len(group_seeds(g, full)) == g.fixed + g.batch
    many = [row(i, i % 10 == 0) for i in range(g.fixed)]
    assert len(group_seeds(g, many)) == g.fixed
    # strop
    none = [row(i, False) for i in range(g.cap)]
    assert len(group_seeds(g, none)) == g.cap
    # podmienená vzorka = prvých TARGET prechodov v poradí seedu (nie poradí dokončenia)
    s = sample(list(reversed(many)), g)
    assert [r["seed"] for r in s["cond"]] == sorted(r["seed"] for r in many if r["steps"]["k4"]["passed"])[:TARGET]
    assert len(s["fixed"]) == g.fixed
    # trvalá chyba v skupine s pevným n -> doplní sa ďalším seedom, z predpony sa vyradí
    r = BY_NAME["r150"]
    rows = [{"group": "r150", "seed": seed_of(r, i), "steps": {"k4": {"passed": True}}} for i in range(r.fixed)]
    rows[3] = {"group": "r150", "seed": seed_of(r, 3), "error": "x"}
    assert len(group_seeds(r, rows)) == r.fixed + 1
    # deterministická chyba: doplňovanie má strop (1 % pevnej vzorky), potom skupina technicky neplatná
    from tester.calibration.confirm_alt import max_errors

    bad = [{"group": "r150", "seed": seed_of(r, i), "error": "x"} for i in range(r.fixed + 50)]
    assert len(group_seeds(r, bad)) == r.fixed
    few = [{"group": "r150", "seed": seed_of(r, i), **({"error": "x"} if i < max_errors(r) else {})}
           for i in range(r.fixed + 50)]
    assert len(group_seeds(r, few)) == r.fixed + max_errors(r)


def test_clopper_pearson_a_mcnemar():
    from tester.calibration.report_confirm import clopper_pearson, mcnemar_p, state

    assert clopper_pearson(0, 368)[1] < 0.01 < clopper_pearson(0, 367)[1]
    assert clopper_pearson(0, 72)[1] < 0.05 < clopper_pearson(0, 71)[1]
    lo, hi = clopper_pearson(57, 100)
    assert abs(lo - 0.4671) < 1e-3 and abs(hi - 0.6686) < 1e-3
    assert abs(mcnemar_p(8, 11) - 0.6476) < 1e-3
    assert state(0, 80, 0.05) == "splnené" and state(1, 80, 0.05) == "nepreukázané"
    assert state(20, 80, 0.05) == "preukázane prekročené"


@pytest.mark.parametrize("kind,pf,amp,seed", [("null", None, 0.0, 7), ("stable", 1.50, 0.286, 3)])
def test_skory_koniec_nemeni_rozhodnutie(kind, pf, amp, seed):
    """Neúspešný krok 4 (null) aj úspešný (stable): rovnaké rozhodnutia; dva behy za sebou v jednom procese
    (bez stavu medzi úlohami)."""
    from tester.calibration.alternatives import alt_job
    from tester.calibration.report_alt import approved

    scn = Scenario(kind, "binary", pf, 1000 if pf else 300, cost_r=0.0329)
    full = alt_job(scn, seed, amp, unified=True, epochs4=40, schemes=("K8",))
    fast = alt_job(scn, seed, amp, unified=True, epochs4=40, schemes=("K8",), early_exit=True)
    assert fast["steps"]["k4"] == full["steps"]["k4"]
    assert bool(fast.get("early_exit")) == (not full["steps"]["k4"]["passed"])
    if pf:
        assert full["steps"]["k4"]["passed"] and fast["steps"] == full["steps"]
    for v in ("prod|K8|diag", "none|K8|hard"):
        assert approved(fast, v) == approved(full, v)


def test_e0_prepocet_trezoru_sedi_s_alt_job():
    """E0: zložky trezoru pre toho istého kandidáta dávajú rovnaký stav a t ako krok 8 v `alt_job`."""
    from tester.calibration.alternatives import alt_job
    from tester.calibration.e0 import vault_parts
    from tester.calibration.runner import SyntheticRunner

    scn = Scenario("stable", "binary", 1.50, 1000, cost_r=0.0329)
    rec = alt_job(scn, 3, 0.286, unified=True, epochs4=40, schemes=("K8",))
    world = World(scn, 3, amp=0.286)
    v = vault_parts(world, SyntheticRunner(world, one_position=True), rec["steps"]["k4"]["params"], "MNQ")
    assert v["status"] == rec["steps"]["k8"]["status"] and abs(v["t"] - rec["steps"]["k8"]["t"]) < 1e-9
    assert v["t"] == min(v["t_trades"], v["t_monthly"]) if v["t_monthly"] is not None else v["t"] == v["t_hac"]
    assert set(v["trunc"]) <= {"150", "300", "500"} and v["trunc"] == vault_parts(
        world, SyntheticRunner(world, one_position=True), rec["steps"]["k4"]["params"], "MNQ")["trunc"]
    assert v["trunc"]["150"]["months"] < v["months"]
    # populačný čistý PF binárnej rodiny (+1,5 / −1 R, náklad z každého obchodu) z hrubej strednej hodnoty
    g, c = v["truth_B_gross"], 0.0329
    p = (1 + g) / 2.5
    assert abs(v["pf_true_B"] - p * (1.5 - c) / ((1 - p) * (1 + c))) < 1e-12 and v["pf_true_B"] > 1


def test_e0_plan_seedy_a_vstup(tmp_path):
    from tester.calibration.e0 import NEW_N, SEED_BASE, plan

    rows = [{"group": "r150", "seed": 2_000_000 + i, "steps": {"k4": {"passed": True, "params": {"len": 10.0}},
             "k8": {"status": "🟡", "t": 4.0}}} for i in range(3)]
    rows.append({"group": "r150", "seed": 2_000_099, "steps": {"k4": {"passed": False}}})
    p = tmp_path / "runs.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    jobs = plan(p)
    assert sum(j["kind"] == "vault_re" for j in jobs) == 3
    new = [j["seed"] for j in jobs if j["kind"] == "e0new"]
    assert len(new) == NEW_N == len(set(new)) and min(new) == SEED_BASE and max(new) < SEED_BASE + 200_000
    assert plan(p) == jobs


def test_e0_novy_svet_bez_skoreho_konca_pocita_vsetko():
    """Svet, ktorý neprejde krokom 4: kroky 5–8 a zložky trezoru sa aj tak spočítajú na tom istom kandidátovi."""
    from dataclasses import asdict

    from tester.calibration.e0 import run_job

    scn = Scenario("null", "binary", None, 300, cost_r=0.0329)
    out = run_job({"kind": "e0new", "scn": asdict(scn), "seed": 7, "schemes": ["K8"], "epochs4": 40}, 0.0)
    assert out["steps"]["k4"]["passed"] is False and not out.get("early_exit")
    assert {"k5", "k6", "k9", "k8"} <= set(out["steps"]) and out["vault"]["status"] == out["steps"]["k8"]["status"]


def _e1_small_cal(monkeypatch):
    """Kalibrácia rodín E1 bez 10⁸ ťahov GARCH (test): analytické rodiny presne, GARCH z malej vzorky."""
    import numpy as np

    from pathlib import Path

    from tester.calibration import e1, pipeline

    snap = Path(__file__).resolve().parents[1] / "calibration_work" / "confirm_alt" / "inputs" / "vaults.json"
    if snap.exists():   # prah zo snapshotu potvrdenia (ako beh E1), nie zo živého registra
        monkeypatch.setenv("CALIBRATION_VAULTS", str(snap))
        monkeypatch.setattr(pipeline, "_MARKET", {})
    zc = e1.garch_chains(50, 4_000, np.random.default_rng(1)).astype(float)
    z_off = float(np.maximum(-1.0, zc).mean())
    fams = {}
    for fam, spec in e1.FAMILIES.items():
        rows = {}
        for pf in e1.PF_GRID:
            k = spec["kind"]
            if k == "ext":
                rows[f"{pf:.2f}"] = {"p": e1.p_ext(pf)}
            elif k == "markov":
                rows[f"{pf:.2f}"] = e1.markov_params(pf, spec["rr"], spec["rho1"], spec["phi"])
            elif k == "t3":
                rows[f"{pf:.2f}"] = {"shift": e1.t3_shift(pf)}
            elif k == "garch":
                rows[f"{pf:.2f}"] = {"mu": 0.0, "z_off": z_off}
            else:
                rows[f"{pf:.2f}"] = {"p": e1.p_binary(pf, spec["rr"])}
        fams[fam] = rows
    monkeypatch.setattr(e1, "_FAM_CACHE", {"families": fams})
    return e1


def test_e1_populacny_pf_rodin(monkeypatch):
    """Analytický populačný PF (binárne, 10 R výhry, skrytý stav, t(3)) sedí s veľkou vzorkou; ρ₁ skrytého stavu."""
    import numpy as np

    e1 = _e1_small_cal(monkeypatch)
    rng = np.random.default_rng(5)
    for fam in ("b15", "b033", "ext", "t3", "mk30"):
        r, _t = e1.generate(fam, 1.30, 4_000, 100, 36, rng)
        x = r.ravel()
        assert abs(x[x > 0].sum() / -x[x < 0].sum() - 1.30) < 0.03, fam
    r, _t = e1.generate("mk30", 1.00, 3_000, 40, 36, rng)
    rho = np.mean([np.corrcoef(v[:-1], v[1:])[0, 1] for v in r])
    assert abs(rho - 0.3) < 0.03
    assert abs(e1.pf_binary(e1.p_binary(1.42, 1.5), 1.5) - 1.42) < 1e-12 and abs(e1.pf_t3(e1.t3_shift(1.1)) - 1.1) < 1e-9


def test_e1_vektorove_t_sedi_s_produkciou(monkeypatch):
    """`vec_stats` (presná nulová časť) dáva to isté obchodné, mesačné a výsledné t a šikmosť ako `vault.t_stats`."""
    import numpy as np

    from tester.vault import months_of, r_multiples, t_stats

    e1 = _e1_small_cal(monkeypatch)
    rng = np.random.default_rng(11)
    for fam, n, D in (("b15", 150, 24), ("garch", 690, 36), ("b033", 300, 60), ("mk10", 500, 36)):
        r, t = e1.generate(fam, 1.00, n, 4, D, rng)
        v = e1.vec_stats(r, t, D)
        for i in range(4):
            st = t_stats(r_multiples(e1.rows_of(r[i], t[i])), months_of(e1.RANGES[D]))
            assert st["months"] == D
            for a, b in (("t_tr", "t_trades"), ("t_mon", "t_monthly"), ("t", "t"), ("skew", "skew")):
                assert abs(v[a][i] - st[b]) < 1e-4, (fam, a)


def test_e1_zaznam_trezoru_a_prepocet(monkeypatch):
    """Záznam vzorky = produkčný stav; post hoc prepočet (N, t ≥ t_req, PF ≥ 1,10, roky ≥ 60 %) dá ten istý stav;
    n_eff vektorovo = `alternatives.n_eff`; úloha je deterministická."""
    import numpy as np

    from tester.calibration.alternatives import n_eff

    e1 = _e1_small_cal(monkeypatch)
    job = {"kind": "e1main", "fam": "b15", "pf": 1.42, "n": 690, "D": 36, "chunk": 0, "size": 12}
    out = e1.run_job(job)
    assert out == e1.run_job(job)
    f = {k: i for i, k in enumerate(out["fields"])}
    for rec in out["rec"]:
        nmin = 250 if rec[f["skew"]] < -1 else 150
        again = rec[f["n"]] >= nmin and rec[f["t"]] >= rec[f["t_req"]] - 1e-9 and rec[f["pf"]] >= 1.10 \
            and rec[f["share"]] >= 0.6
        assert bool(rec[f["pass"]]) == again
        assert abs(rec[f["t"]] - min(rec[f["t_tr"]], rec[f["t_mon"]])) < 1e-4
    x = np.random.default_rng(2).normal(size=500).cumsum() % 3
    a, b = e1.n_eff_np(x), n_eff(list(x))
    assert abs(a[0] - b["n_eff"]) < 1e-9 and abs(a[1] - b["rho1"]) < 1e-12


def test_e1_plan_seedy_a_presna_nula(monkeypatch, tmp_path):
    e1 = _e1_small_cal(monkeypatch)
    e0 = tmp_path / "e0.jsonl"
    e0.write_text(json.dumps({"kind": "vault_re", "group": "r150", "seed": 2_000_001, "vault": {
        "pf_true_B": 1.41, "trades": 700, "status": "🟡", "flags": {"t_ok": True}}}), encoding="utf-8")
    jobs = e1.plan(e0)
    assert len({j["key"] for j in jobs}) == len(jobs) and e1.plan(e0) == jobs
    kinds = {k: sum(j["kind"] == k for j in jobs) for k in ("e1main", "e1null", "e1mix")}
    assert kinds["e1mix"] == 1 and kinds["e1null"] == 29 * e1.NULL_SIZE // e1.NULL_CHUNK
    assert sum(j["size"] for j in jobs if j["kind"] == "e1main") == 9 * 10 * (8 * 1000 + 2 * 2000) + 2 * 10 * (8 * 1000 + 2 * 2000)
    assert e1.SEED_ROOT == 3_200_000
    out = e1.run_job({"kind": "e1null", "fam": "b15", "pf": 1.0, "n": 150, "D": 36, "chunk": 0, "size": 3_000})
    c = out["counts"]
    assert c["min"][0] <= c["tr"][0] and all(x >= y for x, y in zip(c["min"], c["min"][1:]))
    assert sum(out["hist"]["min"]) == 3_000 and 0.0 < c["min"][196] / 3_000 < 0.05


def test_e1_garch_kose_a_riedenie(monkeypatch):
    """Kalibrácia GARCH z košov dáva ten istý PF ako priamo zo vzorky; riedenie 30 % drží n a marginál."""
    import numpy as np

    from tester.calibration import e1

    monkeypatch.setattr(e1, "CAL_GROUPS", 5)
    rng_seed = [7, 1]
    b = e1.garch_binned(20, 3_000, np.random.default_rng(rng_seed))
    z = e1.garch_chains(20, 3_000, np.random.default_rng(rng_seed)).astype(float)
    # ten istý prúd: garch_chains ťahá rovnako (krok po kroku), len ukladá
    z_off = float(np.maximum(-1.0, z).mean())
    for mu in (-0.05, 0.0, 0.1):
        v = np.maximum(-1.0, mu + z - z_off) - e1.COST
        assert abs(e1.garch_pf(b, mu, z_off) - v[v > 0].sum() / -v[v < 0].sum()) < 2e-3
    e = _e1_small_cal(monkeypatch)
    r, t = e.generate("garch", 1.0, 400, 30, 36, np.random.default_rng(3))
    assert r.shape == (30, 400) and r.min() >= -1.0 - e.COST - 1e-12 and np.all(np.diff(t, axis=1) >= 0)
    assert e.garch_len(400) * e.GARCH_ACCEPT > 400


def test_e1_presne_prahy_nuly(monkeypatch):
    """E1-N: počty pri presných prahoch sú konzistentné s mriežkou a produkčný prah je zo snapshotu."""
    e1 = _e1_small_cal(monkeypatch)
    out = e1.run_job({"kind": "e1null", "fam": "b033", "pf": 1.0, "n": 150, "D": 36, "chunk": 0, "size": 2_000})
    ex, thr = out["exact"], out["thresholds"]
    assert thr["none"] < thr["bonf64"] < thr["by64"] and abs(thr["by64"] - 3.7678) < 1e-3
    assert 0 <= ex["none"]["min"] - out["counts"]["min"][196] <= 5   # mriežka 1,96 proti presnému 1,95996
    # b033 pri N 150: šikmosť < −1 → produkcia (250 obchodov) nikdy neprejde
    assert out["skew_bad"] > 1_500 and ex["prod"]["prod"] == 0 and ex["none"]["prod"] <= ex["none"]["min_adj"]


def test_e1_zhoda_s_e0_a_rodiny_z_premennej(monkeypatch, tmp_path):
    """Úloha e1mix nesie výsledok E0 a záznamy produkčného trezoru; `families()` číta kalibráciu z prostredia."""
    import json as _json

    e1 = _e1_small_cal(monkeypatch)
    job = {"kind": "e1mix", "group": "r150", "seed": 2_000_001, "pf": 1.41, "n": 700, "D": 36, "size": 3,
           "e0": {"pass": True, "t_ok": True}}
    out = e1.run_job(job)
    assert out["e0"] == job["e0"] and len(out["rec"]) == 3 and out == e1.run_job(job)
    p = tmp_path / "families.json"
    p.write_text(_json.dumps({"families": {"garch": {"1.00": {"mu": 0.1, "z_off": 0.0}}}}), encoding="utf-8")
    monkeypatch.setattr(e1, "_FAM_CACHE", None)
    monkeypatch.setenv("CALIBRATION_E1_FAMILIES", str(p))
    assert e1.fam_params("garch", 1.0) == {"mu": 0.1, "z_off": 0.0}


# ---------------------------------------------------------------------------------------------------- E2 (16_METODIKA_E2.md)
E2_AMP = 0.28606975078582764      # amplitúda r150 z confirm_alt/calibration.json (PF optima na L 1,50)


def _e2_world(level=1.0, shape="sudden", onset="trans", seed=812_345, ac=None):
    from tester.calibration.e2 import DegradedWorld, base_scenario

    return DegradedWorld(base_scenario(), seed, amp=E2_AMP, shape=shape, onset=onset, level=level, ac=ac)


def test_e2_kappa_a_naklad_davaju_cielovy_pf():
    from tester.calibration.e2 import cost_for, kappa, mu_of, p_of

    rr, c = 1.5, 0.0329
    for t in (1.5, 1.2, 1.0, 0.8):
        p = p_of(t, rr, c)
        assert p * (rr - c) / ((1 - p) * (1 + c)) == pytest.approx(t)
        assert mu_of(1.5, rr, c) * kappa(t, rr, c) == pytest.approx(mu_of(t, rr, c))
        p15, c2 = p_of(1.5, rr, c), cost_for(t, rr, c)
        assert p15 * (rr - c2) / ((1 - p15) * (1 + c2)) == pytest.approx(t)


def test_e2_plan_seedy_a_pocty():
    from tester.calibration import e2

    jobs = e2.plan()
    assert len(jobs) == 63 * 200 + 36 * 400 + 7 * 170
    seeds = [j["seed"] for j in jobs]
    assert len(set(seeds)) == len(seeds)                      # nezávislé svety v každej bunke
    assert all(3_400_000 <= s < 3_600_000 for s in seeds)
    assert all(j["seed"] < 3_500_000 for j in jobs if j["part"] == "e2")
    assert len({j["key"] for j in jobs}) == len(jobs)


def test_e2_pravda_tvarov():
    from tester.calibration.e2 import periods

    per = periods()
    w = _e2_world(1.0, "sudden", "trans")
    op = w.opt_params()
    assert w.truth(op, per["L"])["pf"] > 1.3
    assert w.truth(op, per["post"])["pf"] == pytest.approx(w.truth(op, per["B"])["pf"], rel=1e-9)
    lin = _e2_world(1.0, "linear", "trans")
    tb1, tb2 = lin.truth(op, per["B1"])["pf"], lin.truth(op, per["B2"])["pf"]
    assert tb1 > tb2 > lin.truth(op, per["post"])["pf"]       # pokles v B, po B stav konca
    cst = _e2_world(1.0, "cost", "trans")
    rows = cst.rows(op, *per["B"], one_position=True)
    assert all(r["fees_abs"] > 200 for r in rows)             # c' ≈ 0,284 R × 1 000 $
    rows_l = cst.rows(op, *per["L"], one_position=True)
    assert all(abs(r["fees_abs"] - 32.9) < 0.01 for r in rows_l)


def test_e2_obdobie_po_b_nemeni_rozhodnutia():
    """Kroky čítajú len L, WF a B: prepísanie výhody a nákladu po B nesmie zmeniť žiadny krok."""
    import numpy as np

    from tester.calibration.alternatives import alt_job
    from tester.calibration.e2 import SCHEMES, base_scenario, periods

    scn = base_scenario()
    vol = {"type": "markov", "delta": 0.17, "flip": 0.05, "vol": True, "vol_gamma": 0.2}
    for shape, ac in (("sudden", None), ("regime", None), ("sudden", vol)):
        a = _e2_world(1.0, shape, "trans", seed=812_346, ac=ac)
        b = _e2_world(1.0, shape, "trans", seed=812_346, ac=ac)
        post = b.t_open >= periods()["B"][1]
        assert post.any()
        b._m = np.where(post, -3.0, b._m)
        b._dc = np.where(post, 0.9, b._dc)
        b._mag = np.where(post, 7.0, b._mag)
        ra = alt_job(scn, 812_346, E2_AMP, unified=True, epochs4=30, schemes=SCHEMES, early_exit=False, world=a)
        rb = alt_job(scn, 812_346, E2_AMP, unified=True, epochs4=30, schemes=SCHEMES, early_exit=False, world=b)
        assert ra["steps"] == rb["steps"], (shape, ac)


def test_e2_autokorelacia_markov_po_dnoch():
    import numpy as np

    w = _e2_world(1.0, ac={"type": "markov", "delta": 0.29, "flip": 0.05}, seed=812_347)
    day = np.floor(w.t_open / 86400.0)
    for d in np.unique(day)[:50]:                            # udalosti dňa zdieľajú stav
        assert len(set(np.round(w._shift[day == d], 9))) == 1
    assert abs(w._shift.mean()) < 0.06                        # marginálne p sa nemení (symetrický stav)
    v = _e2_world(1.0, ac={"type": "markov", "delta": 0.1, "flip": 0.05, "vol": True}, seed=812_347)
    assert v._mag.mean() == pytest.approx(1.0, abs=0.05) and v._mag.std() > 0.1


def test_e2_alt_job_bez_sveta_nezmeneny():
    """`alt_job` bez argumentu `world` postaví ten istý svet ako predtým (spätná zhoda E0 a potvrdenia)."""
    from tester.calibration.alternatives import alt_job
    from tester.calibration.world import World

    scn = Scenario("stable", "binary", 1.5, 300, cost_r=0.0329)
    r1 = alt_job(scn, 7, 0.3, unified=True, epochs4=20, schemes=("prod",), early_exit=True)
    r2 = alt_job(scn, 7, 0.3, unified=True, epochs4=20, schemes=("prod",), early_exit=True,
                 world=World(scn, 7, amp=0.3))
    assert r1["steps"] == r2["steps"]


def test_e2_gap_a_normovanie_vol():
    import numpy as np

    from tester.calibration.e2 import kappa, periods

    per = periods()
    g = _e2_world(1.2, "gap", "trans", seed=812_348)
    tb0, tb1 = per["B"]
    third = (tb1 - tb0) / 3
    mid = (g.t_open >= tb0 + third) & (g.t_open < tb0 + 2 * third)
    rest = (g.t_open >= tb0) & ~mid
    assert np.allclose(g._m[mid], kappa(1.0, 1.5, 0.0329)) and np.allclose(g._m[rest], kappa(1.2, 1.5, 0.0329))
    low = _e2_world(0.9, "gap", "trans", seed=812_348)       # pri T ≤ 1,00 medzera = zvyšok (replika náhleho)
    assert np.allclose(low._m[low.t_open >= tb0], kappa(0.9, 1.5, 0.0329))
    v = _e2_world(1.0, ac={"type": "markov", "delta": 0.1, "flip": 0.05, "vol": True, "vol_gamma": 0.2},
                  seed=812_349)
    assert v._mag[v.t_open < tb1].mean() == pytest.approx(1.0)
    assert per["B1"][1] % 86400 == 0 and per["B2"][0] == per["B1"][1]
