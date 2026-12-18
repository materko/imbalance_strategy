"""Štatistické brány SMERNICE V2 (`tester.overfit`, `tester.walkforward`, U8/U9): PBO, haircut, Sortino, stav."""

from __future__ import annotations

import itertools
import json
import math
import random
from statistics import NormalDist

import pytest

from tester import overfit, robust
from tester.smernica import rules


def test_bloky_pokryju_obdobie_bez_diery():
    b = overfit.blocks("20211001-20250904", 16)
    assert len(b) == 16 and b[0].startswith("20211001-") and b[-1].endswith("-20250904")
    assert all(b[i].split("-")[1] == b[i + 1].split("-")[0] for i in range(15))
    with pytest.raises(ValueError):
        overfit.blocks("20250101-20250104", 8)
    mb = overfit.month_blocks([f"2020-{m:02d}" for m in range(1, 13)] + [f"2021-{m:02d}" for m in range(1, 9)], 16)
    assert len(mb) == 16 and sum(len(x) for x in mb) == 20 and mb[0] == ["2020-01", "2020-02"]


def test_cscv_skutocny_edge_ma_nizke_pbo_a_sum_okolo_polovice():
    rng = random.Random(7)
    edge = [[1.0 + rng.gauss(0, 0.1) for _ in range(8)]] + [[rng.gauss(0, 0.1) for _ in range(8)] for _ in range(30)]
    r = overfit.cscv(edge)
    assert r["pbo"] == 0.0 and r["splits"] == 70 and r["trials"] == 31 and r["blocks"] == 8
    noise = [[rng.gauss(0, 1) for _ in range(16)] for _ in range(60)]
    r16 = overfit.cscv(noise)
    assert r16["splits"] == 12870 and 0.25 < r16["pbo"] < 0.75


def test_cscv_pretrenovane_ma_pbo_nad_polovicou():
    rows = [[1.0 if j in half else -1.0 for j in range(8)] for half in itertools.combinations(range(8), 4)]
    r = overfit.cscv(rows)
    assert r["pbo"] == 1.0 and r["degradation"] <= 0


def test_cscv_odmietne_zly_tvar():
    with pytest.raises(ValueError):
        overfit.cscv([[1, 2, 3], [1, 2, 3]])
    with pytest.raises(ValueError):
        overfit.cscv([[1, 2, 3, 4]])


def test_pbo_z_epoch_hyperoptu():
    okna = overfit.blocks("20220101-20230101", 4)
    epochs = [{"windows": {w: {"pnl_pct": (5.0 if i == 0 else 0.1 * k)} for k, w in enumerate(okna)}} for i in range(5)]
    epochs.append({"windows": {okna[0]: {"pnl_pct": 1.0}}})
    epochs.append({"windows": None})
    r = overfit.pbo_of_epochs(epochs, okna)
    assert r is not None and r["trials"] == 5 and r["metric"] == "pnl_pct" and r["pbo"] == 0.0
    assert overfit.pbo_of_epochs(epochs[:1], okna) is None


def test_pbo_z_mesacneho_pnl_registra_16_blokov():
    rng = random.Random(3)
    months = [f"{y}-{m:02d}" for y in (2020, 2021, 2022) for m in range(1, 13)]
    rows = [{"source": "grid", "key": "x", "tf": "3m", "params": {"a": 0},
             "monthly": [{"month": m, "pnl": 100 + rng.gauss(0, 10)} for m in months]}]
    rows += [{"source": "grid", "key": "x", "tf": "3m", "params": {"a": i},
              "monthly": [{"month": m, "pnl": rng.gauss(0, 10)} for m in months]} for i in range(1, 20)]
    rows.append({"source": "wf", "key": "x", "params": {"a": 99}, "monthly": [{"month": "2020-01", "pnl": 1e9}]})
    r = overfit.pbo_of_register(rows)
    assert r is not None and r["blocks"] == 16 and r["trials"] == 20 and r["months"] == 36 and r["pbo"] == 0.0
    assert overfit.pbo_of_register(rows[:1]) is None


def _bhy_reference(pvals):
    """Nezávislý BHY podľa definície (Benjamini & Yekutieli 2001): p_adj(i) = min_{j ≥ i} min(1, M·c(M)·p_(j) / j)."""
    m = len(pvals)
    c = sum(1 / i for i in range(1, m + 1))
    srt = sorted(pvals)
    adj_sorted = [min(1.0, min(m * c * srt[j] / (j + 1) for j in range(i, m))) for i in range(m)]
    out = []
    for p in pvals:
        out.append(adj_sorted[srt.index(p)])
    return out


def test_bhy_proti_definicii_a_haircut_harvey_liu():
    rng = random.Random(7)
    for _ in range(20):
        ps = [rng.random() ** 3 for _ in range(rng.randint(2, 40))]
        assert overfit.bhy_adjust(ps) == pytest.approx(_bhy_reference(ps), rel=1e-12)
    nd = NormalDist()
    sr, days, m = 1.5, 1000, 10
    t = sr * math.sqrt(days / 252)
    p = 2 * nd.cdf(-t)
    c = sum(1 / i for i in range(1, m + 1))
    # bez p ostatných skúšok: poradie 1 = p · M · c(M) (horná hranica haircutu)
    h0 = overfit.haircut_hl(sr, days, m)
    assert h0["p_bhy"] == pytest.approx(min(1, p * m * c), rel=1e-9) and "poradie 1" in h0["method"]
    # ostatné skúšky nevýznamné (p = 1): stratégia je stále prvá -> to isté
    assert overfit.haircut_hl(sr, days, m, others=[1.0] * (m - 1))["p_bhy"] == pytest.approx(h0["p_bhy"])
    # ostatné skúšky významnejšie: stratégia má poradie M -> p · c(M), haircut miernejší (HL: BHY miernejší ako Bonferroni)
    hm = overfit.haircut_hl(sr, days, m, others=[p / 10] * (m - 1))
    assert hm["p_bhy"] == pytest.approx(p * c, rel=1e-9) and hm["ratio"] > h0["ratio"]
    assert overfit.haircut_hl(sr, days, m, others=[p / 10] * 3)["p_bhy"] == pytest.approx(p * c, rel=1e-9)  # zhustenie na M − 1
    h1 = overfit.haircut_hl(1.5, 1000, 1)       # jediná skúška: BHY = obyčajná p-hodnota
    assert h1["sr_haircut"] == pytest.approx(1.5, rel=1e-6) and h1["haircut"] == pytest.approx(0, abs=1e-9)
    weak = overfit.haircut_hl(0.5, 500, 160)    # slabý Sharpe pri mnohých skúškach: edge zmizne
    assert weak["sr_haircut"] == 0.0 and weak["ratio"] == 0.0
    assert overfit.pf_after_haircut(1.6, 0.5) == pytest.approx(1.3) and overfit.pf_after_haircut(0.9, 0.5) == 0.9
    assert overfit.pf_mc(1.6, 200) == pytest.approx(1.3) and overfit.pf_mc(1.6, 300) == 1.6


def test_dsr_proti_prikladu_bailey_lopez_de_prado_2014():
    """Numerický príklad článku: ročný SR 2,5, T = 1250 dní, N = 100, V[SR_n] = 0,5 ročne, γ3 = −3, γ4 = 10 → DSR ≈ 0,9004."""
    sr = 2.5 / math.sqrt(250)
    d = overfit.dsr(sr, 1250, -3.0, 10.0, 100, var_trials=0.5 / 250)
    assert d["dsr"] == pytest.approx(0.9004, rel=0.01)
    assert d["sr0"] == pytest.approx(0.1132, rel=0.01)
    assert overfit.dsr(sr, 1250, -3.0, 10.0, 1)["sr0"] == 0.0


def test_rozptyl_sharpe_skusok_a_p_hodnoty_z_registra():
    rng = random.Random(1)
    months = [f"2020-{m:02d}" for m in range(1, 13)] + [f"2021-{m:02d}" for m in range(1, 13)]
    rows = [{"source": "grid", "key": "x", "params": {"a": i},
             "monthly": [{"month": mo, "pnl": rng.gauss(i, 5)} for mo in months]} for i in range(5)]
    v = overfit.trials_sr_variance(rows)
    assert v is not None and v > 0
    ps = overfit.register_pvalues(rows)
    assert len(ps) == 5 and ps[4] < ps[0]
    assert overfit.trials_sr_variance(rows[:1]) is None


def test_sortino():
    assert overfit.sortino([0.01, -0.01, 0.0, 0.02]) == pytest.approx(0.005 / math.sqrt(0.0001 / 4) * math.sqrt(252))
    assert overfit.sortino([0.0]) is None and overfit.sortino([0.01, 0.02]) == math.inf


_OK = dict(dsr_neff=0.95, dsr_n=0.50, pbo=0.20, walk_forward={"passed": True, "mode": "walkforward_v2"}, pf=1.4,
           haircut_ratio=0.25 + 1e-9, sortino_oos=1.0, step3_pf=1.4, step3_trades=400, candidate=True,
           breakeven=0.02, cost=0.01, nulltest=0.951, robust={"fee2": True, "delay": True, "atr": True}, plateau=True)
_PODPIS = {"by": "Martin", "date": "2026-11-29"}


def _st(**over):
    return overfit.status(overfit.gates(**{**_OK, **over}))


def test_brany_a_stavovy_automat_na_hraniciach():
    e = 1e-9
    ok = overfit.gates(**_OK)
    assert ok["passed"] and ok["pf_live"] == pytest.approx(1.1, abs=1e-6)
    assert overfit.status(ok) == ("🟡", "brány prešli; trezor neotvorený")
    # ✅ len s trezorom ✅, rokom A a podpisom z registra (dict s dátumom); `True` z prepínača sa neráta (32_A A8)
    assert overfit.status(ok, vault="✅", year_a_pf=1.2, signed=True)[0] == "🟡"
    assert overfit.status(ok, vault="✅", signed=_PODPIS)[0] == "🟡"                    # bez roka A najviac 🟡
    assert overfit.status(ok, vault="✅", year_a_pf=1.0, signed=_PODPIS)[0] == "✅"
    assert overfit.status(ok, vault={"status": "✅"}, year_a_pf=1.0, signed=_PODPIS)[0] == "✅"
    assert overfit.status(ok, year_a_pf=1.0 - e)[0] == "❌" and overfit.status(ok, vault="❌")[0] == "❌"
    # §13 bod 3 a 4, §14: ❌ dávajú len walk-forward (negatívny filter), odolnosť a trezory (krok 3 už nie)
    for over in ({"walk_forward": {"passed": False}}, {"robust": {"fee2": True, "delay": False, "atr": True}}):
        assert _st(**over)[0] == "❌", over
    # §14: krok 3 je len meranie východiska — PF < 0,95 pri ≥ 200 obch aj PF < 1,15 sú informácia
    for over in ({"step3_pf": 0.95 - e, "step3_trades": 200}, {"step3_pf": 1.15 - e}):
        g = overfit.gates(**{**_OK, **over})
        assert overfit.status(g)[0] == "🟡" and "step3" in g["info_failed"], over
    # §14 (99_A A1): odolnosť východiska / nekandidáta je len informácia — ❌ len odolnosť kandidáta (krok 9)
    zle = {"fee2": False, "delay": False, "atr": False}
    g = overfit.gates(**{**_OK, "robust": zle, "candidate": False, "step3_pf": 0.6, "step3_trades": 300})
    assert "robust" in g["info_failed"] and overfit.status(g)[0] == "⏳"
    g = overfit.gates(**{**_OK, "robust": zle, "candidate": None, "plateau": None})
    assert overfit.status(g)[0] == "⏳" and "robust" not in g["failed"]
    assert overfit.status(overfit.gates(**{**_OK, "robust": zle, "candidate": False}, legacy=True))[0] == "❌"
    # §13 bod 3: DSR, PBO, haircut, break-even, test proti náhode a Sortino sú len informácia
    for over, gate in (({"dsr_neff": 0.95 - e}, "dsr"), ({"dsr_n": 0.5 - e}, "dsr"), ({"pbo": 0.2 + e}, "pbo"),
                       ({"sortino_oos": 1.0 - e}, "sortino"), ({"haircut_ratio": 0.0}, "haircut_zero"),
                       ({"haircut_ratio": 0.25 - e}, "haircut"), ({"breakeven": 0.02 - e}, "breakeven"),
                       ({"nulltest": 0.95}, "nulltest")):
        g = overfit.gates(**{**_OK, **over})
        assert overfit.status(g)[0] == "🟡" and gate in g["info_failed"], over
    # pravidlá výberu o epsilon zle -> ⏳ (nič neprejde, §13 bod 3)
    assert _st(plateau=False) == ("⏳", "nie je plató (krok 5)")
    assert _st(candidate=False)[0] == "⏳"
    assert _st(step3_pf=1.15)[0] == "🟡" and _st(breakeven=0.02)[0] == "🟡"
    # nezmerané -> ⏳ so zoznamom; informácia sa nečaká
    miss = overfit.gates(dsr_neff=0.97, dsr_n=0.6, pf=1.5, haircut_ratio=0.5)
    assert overfit.status(miss)[0] == "⏳" and {"walk_forward", "robust", "plateau"} <= set(miss["missing"])
    assert not {"pbo", "sortino"} & set(miss["missing"])
    # starý walk-forward (reťazec natívneho / webapp hyperoptu) sa ako brána neberie (32_A A15)
    assert overfit.gates(**{**_OK, "walk_forward": "WALK-FORWARD DRZI: x"})["walk_forward"] is None
    # legacy: DSR, PBO, haircut len informácia, povinná T2; najviac 🟡, so zápornou správou ⚠
    leg_kw = {**_OK, "dsr_neff": 0.1, "dsr_n": 0.1, "pbo": 0.9, "haircut_ratio": 0.0, "legacy": True}
    leg = overfit.gates(**leg_kw, t2={"tp_touch_share": 0.30, "pf_after": 1.10})
    assert leg["passed"] and set(leg["info"]) == {"dsr", "pbo", "haircut", "haircut_zero"}
    assert overfit.status(leg)[0] == "🟡" and overfit.status(leg, negative=True)[0] == "⚠"
    assert overfit.status(overfit.gates(**leg_kw))[0] == "⏳"                              # T2 nezmeraná
    assert overfit.status(overfit.gates(**leg_kw, t2={"tp_touch_share": 0.30 + e, "pf_after": 1.2}))[0] == "❌"
    assert overfit.status(overfit.gates(**leg_kw, t2={"tp_touch_share": 0.2, "pf_after": 1.10 - e}))[0] == "❌"
    # 8c: príbuzný < 0,95 ❌, bodové prahy ⏳, iný typ < 1,05 najviac 🟡
    assert overfit.status(ok, other_markets=[{"related": True, "pf": 0.95 - e, "market": "ES"}])[0] == "❌"
    assert overfit.status(ok, other_markets=[{"related": True, "pf": 1.2, "points": ["slPoints"]}])[0] == "⏳"
    assert overfit.status(ok, vault="✅", year_a_pf=1.1, signed=_PODPIS,
                          other_markets=[{"related": False, "pf": 1.05 - e, "market": "MGC"}])[0] == "🟡"


def test_kandidat_krok_4():
    # §13 bod 5 v znení §16: ⌈2/3⌉ rokov L s PF > 1, ≥ 50 obchodov v každom roku L (pomerne)
    y = {"2020": {"pf": 1.3, "trades": 80, "months": 12}, "2021": {"pf": 1.1, "trades": 70, "months": 12},
         "2022": {"pf": 0.80, "trades": 75, "months": 12}}
    assert overfit.candidate_ok(1.25, y) is True                                  # jeden zlý rok smie byť
    assert overfit.candidate_ok(1.25 - 1e-9, y) is False
    assert overfit.candidate_ok(1.3, {**y, "2021": {"pf": 1.0, "trades": 70, "months": 12}}) is False   # 1 z 3
    assert overfit.candidate_ok(1.3, {**y, "2021": {"pf": 1.1, "trades": 69, "months": 12}}) is True    # §16: priemer 74,7 stačí
    nizko = {k: {**v, "trades": 50} for k, v in y.items()}
    assert overfit.candidate_ok(1.3, nizko) is True                               # §16: 50 v každom roku stačí
    rocny = {**y, "2021": {"pf": 1.1, "trades": 49, "months": 12}, "2020": {"pf": 1.3, "trades": 101, "months": 12}}
    assert overfit.candidate_ok(1.3, rocny) is False                              # rok 49 < 50
    neuplny = {**y, "2023": {"pf": 1.2, "trades": 17, "months": 4}}               # 50·4/12 = 16,7
    assert overfit.candidate_ok(1.3, {**neuplny, "2020": {"pf": 1.3, "trades": 90, "months": 12}}) is True
    assert overfit.candidate_ok(1.3, {**neuplny, "2023": {"pf": 1.2, "trades": 16, "months": 4}}) is False
    assert overfit.candidate_ok(None, y) is None
    # §16: výnimka pod 50 z hlavičky („## Výnimka“) -> dno 20 za rok (ako dno ladenia automatu)
    malo = {k: {**v, "trades": 36} for k, v in y.items()}
    assert overfit.candidate_ok(1.3, malo) is False
    assert overfit.candidate_ok(1.3, malo, few_trades=True) is True
    assert overfit.candidate_ok(1.3, {**malo, "2021": {"pf": 1.1, "trades": 19, "months": 12}}, few_trades=True) is False
    assert overfit.years_ok(malo, few_trades=True) and not overfit.years_ok(malo)


def test_stav_len_z_registra(tmp_path):
    from tester import register as rg

    reg = tmp_path
    rng = random.Random(2)
    months = [f"{y}-{m:02d}" for y in (2020, 2021) for m in range(1, 13)]
    with open(reg / "h.jsonl", "w", encoding="utf-8") as f:
        for i in range(20):
            f.write(json.dumps({"source": "grid", "key": "x", "market": "MNQ", "tf": "3m", "params": {"a": i},
                                "monthly": [{"month": mo, "pnl": rng.gauss(0, 10)} for mo in months]}) + "\n")
    st = overfit.status_of_register("h", reg)
    assert st["status"] == "⏳" and st["N"] == 20 and "robust" in st["missing"]
    rep = robust.Report(profile="p", total={"pf": 1.4, "trades": 400, "pf_fee2": 1.2, "pf_delay": 1.3},
                        dsr={"dsr": 0.6, "trials": 20}, dsr_neff={"dsr": 0.97}, haircut={"ratio": 0.5, "pf_live": 1.2},
                        verdict={"fee2": True, "delay": True, "atr": True})
    overfit.record_robust("h", rep, fill="v1", cost=0.01, extra={"breakeven": 0.03}, root=reg)
    assert "fill v2" in " ".join(overfit.status_of_register("h", reg)["notes"])           # fill v1 sa neberie
    overfit.record_robust("h", rep, fill="v2", cost=0.01, extra={"breakeven": 0.03, "candidate": True,
                                                                  "nulltest": 0.99, "plateau": True}, root=reg)
    st = overfit.status_of_register("h", reg)
    assert "walk_forward" in st["missing"] and st["status"] == "⏳"
    assert rg.events("h", "status", reg)                                                    # stav zapísaný do registra
    view = overfit.profile_view("h", st, reg)
    assert view["source"] == "register" and view["pf_v2"] == 1.4 and view["trials"] == 20


def test_walk_forward_okna_v_l_a_brany():
    from tester import walkforward as wf

    mnq = wf.wf_windows("MNQ")
    assert mnq[0] == "20190505-20191105" and mnq[-1].endswith("-20221001") and wf.train_count("MNQ") == 3
    assert all(mnq[i].split("-")[1] == mnq[i + 1].split("-")[0] for i in range(len(mnq) - 1))
    assert wf.train_count("ES") == 4 and wf.wf_windows("ES")[0] == "20150101-20150701"

    class Knob:
        def __init__(self, name, low, high):
            self.name, self.low, self.high, self.choices = name, low, high, None

    def fold(i, test, pnls, rr):
        return {"fold": i, "test": test, "params": {"rr": rr}, "is_pnl_pct": 3.0, "is_days": 548, "oos_days": 183,
                "trades": [{"close": test[:4] + "-" + test[4:6] + "-10T15:00:00+00:00", "pnl": p} for p in pnls]}

    folds = [fold(0, "20210101-20210701", [300, -100], 2.0), fold(1, "20210701-20220101", [200, -100], 2.5),
             fold(2, "20220101-20220701", [150, -50], 2.0), fold(3, "20220701-20221001", [-50, 100], 2.0)]
    g = wf.wf_gates(folds, [Knob("rr", 1.0, 3.0)], wallet=10000)
    assert g["pf_oos"] == pytest.approx(750 / 300) and g["positive"] == 4 and g["positive_ok"] and g["stable_ok"]
    assert g["wfe"] is not None and g["wfe"] > 0.5 and g["passed"]
    assert sum(g["daily"].values()) == pytest.approx(450) and g["sortino_oos"] is not None
    skok = [dict(f) for f in folds]
    skok[1]["params"] = {"rr": 3.0}                                   # 2,0 -> 3,0 je ½ rozsahu (smie), späť 2,0 tiež
    assert wf.wf_gates(skok, [Knob("rr", 1.0, 3.0)])["stable_ok"]
    skok[2]["params"] = {"rr": 1.0}                                   # 3,0 -> 1,0 > ½ rozsahu
    assert not wf.wf_gates(skok, [Knob("rr", 1.0, 3.0)])["stable_ok"]
    zle = [dict(f) for f in folds]
    zle[3]["trades"] = [{"close": "2022-07-10T15:00:00+00:00", "pnl": -400}]
    gz = wf.wf_gates(zle, [Knob("rr", 1.0, 3.0)])
    assert gz["positive"] == 3 and gz["positive_ok"]                  # 3 zo 4 = 75 %
    assert not wf.wf_gates(zle, [], limits={"wf_positive_min": 0.8})["positive_ok"]
    assert "WALK-FORWARD DRZI" in wf.verdict(g)


def test_robust_ulozi_vysledok_do_profilu(tmp_path):
    p = tmp_path / "ZAKLAD_MNQ.json"
    p.write_text(json.dumps({"rr": 2.0, "_title": "X 1"}), encoding="utf-8")
    g = overfit.gates(dsr_neff=0.97, dsr_n=0.8, pbo=0.1, walk_forward={"passed": True}, pf=1.5, haircut_ratio=0.6,
                      sortino_oos=1.3)
    rep = robust.Report(profile=str(p), total={"pf": 1.5, "pf_fee2": 1.2, "pf_delay": 1.3, "trades_per_year": 120},
                        dsr={"dsr": 0.8}, dsr_neff={"dsr": 0.97}, haircut={"pf": 1.5, "pf_live": 1.3, "haircut": 0.4},
                        gates=g, status="🟡", status_reason="brány prešli")
    assert robust.save_to_profile(str(p), rep, 1234, {"pbo": 0.1, "n_eff": 40, "walk_forward": {"passed": True, "wfe": 0.7}})
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["rr"] == 2.0 and data["_title"] == "X 1"
    r = data["_robust"]
    assert (r["smernica"], r["trials"], r["n_eff"], r["dsr_neff"], r["pbo"], r["walk_forward"], r["wfe"], r["status"]) == \
        ("V2", 1234, 40, 0.97, 0.1, True, 0.7, "🟡")
    assert not robust.save_to_profile(str(tmp_path / "nie.json"), rep, 1, {})


def test_robust_berie_walk_forward_v2_a_pbo(tmp_path):
    s, w = tmp_path / "s.json", tmp_path / "w.json"
    s.write_text(json.dumps({"mode": "search", "pbo": {"pbo": 0.11}}), encoding="utf-8")
    w.write_text(json.dumps({"mode": "walkforward_v2", "verdict": "WALK-FORWARD DRZI: x",
                             "gates": {"passed": True, "sortino_oos": 1.4, "wfe": 0.6, "daily": {"2020-01-01": 1}}}),
                 encoding="utf-8")
    out = robust.from_hyperopt([s, w])
    assert out["pbo"] == 0.11 and out["sortino"] == 1.4
    assert out["walk_forward"]["passed"] is True and "daily" not in out["walk_forward"]


def test_webapp_v2_stlpce_pomlcka_cervena_a_poradie_bez_roka_a():
    """Nespočítané = None („—“, nikdy 0). §13: DSR, PBO, haircut a Sortino sú info (nikdy fail), roky L a obchody
    za rok z udalosti `robust`; poradie stav -> PF v2 na L, rok A nie."""
    from tester.webapp.api.catalog import profile_haircut, profile_order, v2_view

    empty = v2_view(None)
    assert empty["stav"] is None and empty["pf_live"] is None and empty["dsr"] is None and not any(empty["fail"].values())
    assert profile_haircut({"pf": 1.5}, {"profit_factor": 1.4}, None) is None             # žiadny odhad ½
    years = rules.years_summary({"2021": {"pf": 1.3, "trades": 90, "months": 12}, "2022": {"pf": 0.9, "trades": 40, "months": 12},
                                 "2023": {"pf": 1.2, "trades": 80, "months": 12}})
    r = {"smernica": "V2", "source": "register", "hypothesis": "h", "status": "🟡", "pf_live": 1.05, "dsr_neff": 0.97,
         "dsr": 0.4, "pbo": 0.3, "trials": 120, "n_eff": 30, "sortino": 0.5, "trades_per_year": 70, "year_a_pf": 1.3,
         "legacy": True, "info": ["dsr", "pbo", "haircut"], "years": years, "pf": 1.3, "pf_v2": 1.3}
    v = v2_view(r)
    assert not any(v["fail"].get(k) for k in ("pf_live", "dsr", "pbo", "sortino"))        # info brány nie sú červené
    assert set(rules.INFO) <= set(v["info"]) and v["n"] == 120 and v["n_eff"] == 30
    assert v["years"]["positive"] == 2 and v["years"]["need"] == 2 and not v["fail"]["years"]
    assert v["fail"]["trades_year"] and v["years"]["min_year"] == 40.0                    # rok pod 50
    a = v2_view({**r, "status": "🟡", "pf_v2": 1.3})
    b = v2_view({**r, "status": "⏳", "pf_v2": 1.9})
    c = v2_view({**r, "status": "🟡", "pf_v2": 1.2})
    assert sorted([b, c, a], key=profile_order) == [a, c, b]
    a2 = v2_view({**r, "status": "🟡", "pf_v2": 1.3, "year_a_pf": 0.5})                    # zmena len roka A
    c2 = v2_view({**r, "status": "🟡", "pf_v2": 1.2, "year_a_pf": 9.0})
    assert sorted([c2, a2], key=profile_order) == [a2, c2]
    assert v2_view({"status": "✅"})["stav"] is None                                       # starý `_robust` (pred V2) sa neukazuje
    assert v2_view({**r, "status": "✅", "source": None})["stav"] is None                  # ✅ mimo registra sa neukazuje
    assert v2_view({**r, "status": "✅", "hypothesis": None})["stav"] is None


def _rep(pf=1.4, fill="v2", skip_roll="auto"):
    return robust.Report(profile="p", total={"pf": pf, "trades": 400, "pf_fee2": 1.2, "pf_delay": 1.3},
                         dsr={"dsr": 0.6, "trials": 1}, dsr_neff={"dsr": 0.97}, haircut={"ratio": 0.5, "pf_live": 1.2},
                         verdict={"fee2": True, "delay": True, "atr": True}, fill=fill, skip_roll=skip_roll)


def test_stav_viazany_na_konfiguraciu_a_podmienky_odolnosti(tmp_path):
    """41_C3 C3-5 a C3-7: udalosti robust sa nezlievajú naprieč profilmi, trezor patrí konfigurácii behu,
    podpis zanikne po novom výsledku; miernejší náklad, podmnožina L a skip-roll off nie sú brána."""
    from tester import register as rg

    reg = tmp_path
    (reg / "h.jsonl").write_text("", encoding="utf-8")
    A = {"key": "orb", "pair": "MNQ/USD", "tf": "3m", "params": {"rrRatio": 1.0}}
    B = {**A, "params": {"rrRatio": 2.0}}
    L = rg.l_windows("MNQ")
    extra = {"breakeven": 0.03, "candidate": True, "nulltest": 0.99, "plateau": True}
    ea = overfit.record_robust("h", _rep(), cost=0.01, extra=extra, config=A, fee_mult=2.0, windows=L, market="MNQ",
                               root=reg)
    overfit.record_robust("h", _rep(pf=0.5), cost=0.01, extra={**extra, "plateau": False}, config=B, fee_mult=2.0,
                          windows=L, market="MNQ", root=reg)
    ca, cb = ea["config_id"], rg.config_of("orb", "MNQ/USD", "3m", {"rrRatio": 2.0})
    assert ca != cb
    sa = overfit.status_of_register("h", reg, config=ca)
    sb = overfit.status_of_register("h", reg, config=cb)
    assert sa["gates"]["plateau"] is True and sb["gates"]["plateau"] is False         # nezliate
    assert sb["status"] == "⏳" and sa["config_id"] == ca          # §14: PF 0,5 na L už nie je ❌, nie je plató -> ⏳
    # 99_A A4: 🟡 pred trezorom pri slabom východisku (prvá úplná udalosť robust = krok 3) to povie v dôvode
    r2 = tmp_path / "r2"
    r2.mkdir()
    (r2 / "h.jsonl").write_text("", encoding="utf-8")
    overfit.record_robust("h", _rep(pf=0.5), cost=0.01, extra={**extra, "candidate": False}, config=B, fee_mult=2.0,
                          windows=L, market="MNQ", root=r2)
    e2 = overfit.record_robust("h", _rep(), cost=0.01, extra=extra, config=A, fee_mult=2.0, windows=L, market="MNQ",
                               root=r2)
    rg.append_event("h", "wf_result", {"gates": {"passed": True, "mode": "walkforward_v2", "sortino_oos": 2.0}}, r2)
    s2 = overfit.status_of_register("h", r2, config=e2["config_id"], record=False)
    assert s2["status"] == "🟡" and "slabé východisko (krok 3 PF 0.50)" in s2["reason"], s2
    s0 = overfit.status_of_register("h", r2, config=cb, record=False)
    assert s0["status"] != "❌"                     # 99_A A1: východisko PF 0,5 ani jeho odolnosť stav neuzavrú
    # trezor (raz na hypotézu) patrí konfigurácii svojho behu: do stavu inej konfigurácie sa nezaráta
    rg.append_event("h", "vault_result", {"market": "MNQ", "vault": "B", "run": "q", "status": "✅", "config_id": ca}, reg)
    assert overfit.status_of_register("h", reg, config=cb, record=False)["vault_green"] is False
    assert overfit.status_of_register("h", reg, config=ca, record=False)["vault_green"] is True
    # podpis: neplatí po novom výsledku
    rg.append_event("h", "year_a", {"run": "y", "pf": 1.2, "config_id": ca}, reg)
    st = overfit.status_of_register("h", reg, config=ca)
    rg.sign("h", by="Martin", status_row=st, root=reg)
    assert rg.context("h", reg, config=ca)["signed"] is not None
    overfit.record_robust("h", _rep(), cost=0.01, extra=extra, config=A, fee_mult=2.0, windows=L, market="MNQ", root=reg)
    assert rg.context("h", reg, config=ca)["signed"] is None
    # podmienky odolnosti (C3-7)
    for kw, why in (({"fee_mult": 1.5}, "miernejší"), ({"windows": L[:1]}, "celé L"), ({}, "skip-roll")):
        base = {"fee_mult": 2.0, "windows": L, "market": "MNQ"}
        rep = _rep(skip_roll="off") if why == "skip-roll" else _rep()
        ev = overfit.record_robust("h", rep, cost=0.01, extra=extra, config={**A, "params": {"rrRatio": 9.0}},
                                   root=reg, **{**base, **kw})
        st = overfit.status_of_register("h", reg, config=ev["config_id"], record=False)
        assert any(why in n for n in st["notes"]) and "robust" in st["missing"], why


def test_studia_z_hlavicky_ktora_videla_trezor_najviac_zlta(tmp_path):
    """41_C3 C3-8: hypotéza, ktorej hlavička menuje štúdiu, ktorá videla trezor trhu, má najviac 🟡."""
    from tester import register as rg

    text = ("# H\n\n## Dôvod edge\nx\n\n## Zdroj\nx\n\n## Štúdie a výskumy\nNASDAQ-STUDIUM (2019–2026)\n\n## Mriežka\nx\n\n"
            "## Trhy\nMNQ\n\n## Obdobie L\nx\n\n## Hranice brán\nx\n\n## Typ vstupu a filter IBS + pin bar\nx\n")
    (tmp_path / "h.md").write_text(text, encoding="utf-8")
    f = rg.header_flags("h", tmp_path)
    assert f["studies"] == ["NASDAQ-STUDIUM"] and f["studies_vault"] == {"MNQ": ["NASDAQ-STUDIUM"]}
    assert rg.context("h", tmp_path)["from_study"]
    g = overfit.gates(**_OK)
    assert overfit.status(g, vault="✅", year_a_pf=1.2, signed=_PODPIS, from_study=True)[0] == "🟡"


def test_chybajuci_nasobok_nakladu_alebo_okna_nie_je_prešlo():
    """41_C3 kolo 3: robust bez zapísaného `fee_mult` / `window_names` sa za bránu neberie (fail-closed)."""
    from tester import register as rg

    p = overfit.robust_problems({"fill": "v2", "market": "MNQ"})
    assert any("násobok" in x for x in p) and any("okná nie sú zapísané" in x for x in p)
    assert overfit.robust_problems({"fill": "v2", "market": "MNQ", "fee_mult": 2.0,
                                    "window_names": rg.l_windows("MNQ")}) == []


def test_publikovana_hypoteza_bez_hladania_najviac_zlta():
    """§7 T6 (rozhodnutie 30. 11. 2026): kandidát, plató a PBO sa neaplikujú; T6 neprešiel -> ❌, nebežal -> ⏳,
    prešiel -> najviac 🟡; ✅ len trezor C ✅ a podpis."""
    bez = {k: v for k, v in _OK.items() if k not in ("candidate", "plateau", "pbo")}
    g = overfit.gates(**bez, no_search=True)
    assert g["passed"] and g["na"] == ["candidate", "plateau", "pbo"]
    assert not overfit.gates(**bez)["passed"]                                       # bez príznaku chýbajú
    assert overfit.gates(**bez, candidate=False, no_search=True)["passed"]          # krok 4 sa nehodnotí
    assert overfit.status(g, published=True)[0] == "⏳"
    ok, zle = {"passed": True, "pf": 1.2, "t": 2.3, "trades": 400}, {"passed": False, "pf": 1.05, "t": 1.1, "trades": 400}
    assert overfit.status(g, published=True, published_result=zle)[0] == "❌"
    assert overfit.status(g, published=True, published_result=ok)[0] == "🟡"
    assert overfit.status(g, published=True, published_result=ok, signed=_PODPIS)[0] == "🟡"      # bez C ✅ nie
    assert overfit.status(g, published=True, published_result=ok, vault="✅")[0] == "🟡"           # bez podpisu nie
    assert overfit.status(g, published=True, published_result=ok, vault="✅", signed=_PODPIS)[0] == "✅"
    # neúspech T6 je ❌ aj pri chýbajúcich bránach
    assert overfit.status(overfit.gates(no_search=True), published=True, published_result=zle)[0] == "❌"


def test_publikovana_8c_iny_typ_trhu_pred_zelenou():
    bez = {k: v for k, v in _OK.items() if k not in ("candidate", "plateau", "pbo")}
    g = overfit.gates(**bez, no_search=True)
    ok = {"passed": True, "pf": 1.2, "t": 2.3, "trades": 400}
    slaby = [{"related": False, "pf": 1.04, "market": "MGC"}]
    assert overfit.status(g, published=True, published_result=ok, vault="✅", signed=_PODPIS,
                          other_markets=slaby)[0] == "🟡"


# BUG 02 (13. 12. 2026): haircut pri extrémnej t-štatistike — `1 − cdf(t)` = 0 a `inv_cdf(1)` padlo
def test_log_norm_sf_a_inverzia_proti_scipy():
    stats = pytest.importorskip("scipy.stats")
    for t in (-3.0, 0.0, 0.5, 1.96, 5.0, 8.0, 8.3, 9.0, 15.0, 29.999, 30.0, 30.001, 37.0, 38.5, 50.0, 100.0, 1e3):
        ref = float(stats.norm.logsf(t))
        assert overfit.log_norm_sf(t) == pytest.approx(ref, rel=1e-12, abs=1e-14)
        if t > 0:
            assert overfit.norm_isf_log(ref) == pytest.approx(t, rel=1e-11)
    for q in (0.4, 0.05, 1e-10, 1e-100, 1e-300):
        assert overfit.norm_isf_log(math.log(q)) == pytest.approx(float(stats.norm.isf(q)), rel=1e-11)


def test_haircut_pri_extremnej_t_nepadne_a_je_spojity_a_monotonny():
    stats = pytest.importorskip("scipy.stats")
    days, m = 2000, 200
    years = days / 252
    c = sum(1 / i for i in range(1, m + 1))
    prev = None
    for sr in [x / 100 for x in range(1, 4000)]:          # t od 0,03 po ~110
        h = overfit.haircut_hl(sr, days, m)
        t = sr * math.sqrt(years)
        # referencia: rovnaký vzorec v log-priestore cez scipy
        log_adj = min(0.0, math.log(2) + float(stats.norm.logsf(t)) + math.log(m * c))
        t_ref = float(stats.norm.isf(math.exp(log_adj - math.log(2)))) if log_adj < 0 and log_adj > -700 else None
        if t_ref is not None:
            assert h["sr_haircut"] == pytest.approx(max(0.0, t_ref) / math.sqrt(years), rel=1e-9, abs=1e-12)
        assert 0.0 <= h["ratio"] <= 1.0 and math.isfinite(h["sr_haircut"])
        if prev is not None:
            assert h["sr_haircut"] >= prev["sr_haircut"] - 1e-12           # monotónne v Sharpe
            assert abs(h["sr_haircut"] - prev["sr_haircut"]) < 0.06        # spojité (krok SR 0,01; strmé pri p_BHY → 1)
        prev = h
    # hranica vetiev `log_norm_sf` (t = 30) bez skoku
    a, b = overfit.log_norm_sf(30.0 - 1e-9), overfit.log_norm_sf(30.0)
    assert abs(a - b) < 1e-7
    # pri obrovskej t sa haircut blíži k 0 (Bonferroniho posun je zanedbateľný voči t)
    assert overfit.haircut_hl(40.0, 2000, m)["ratio"] > 0.99


def test_haircut_s_ostatnymi_p_v_log_priestore_sedi_s_bhy_adjust():
    rng = random.Random(3)
    for _ in range(50):
        sr, days, m = rng.uniform(0.3, 3.0), rng.randint(300, 3000), rng.randint(2, 60)
        others = [rng.random() ** 4 for _ in range(rng.randint(1, 80))]
        h = overfit.haircut_hl(sr, days, m, others=others)
        p = 2 * NormalDist().cdf(-sr * math.sqrt(days / 252))
        ref = overfit.bhy_adjust([p] + overfit._others_for(others, m))[0]
        assert h["p_bhy"] == pytest.approx(ref, rel=1e-9)
    # extrémne p prvej skúšky: výsledok je konečný a ostatné skúšky ho nezhoršia oproti poradiu 1
    hx = overfit.haircut_hl(25.0, 2500, 50, others=[1e-3] * 49)
    h1 = overfit.haircut_hl(25.0, 2500, 50)
    assert math.isfinite(hx["sr_haircut"]) and hx["sr_haircut"] >= h1["sr_haircut"] - 1e-12


def _haircut_ratio_pred_bug02(sr, days, m):
    """Vzorec `haircut_hl` pred BUG 02 (bez ostatných skúšok): presný len tam, kde `1 − cdf(t)` nestráca číslice."""
    nd, years = NormalDist(), days / 252
    p = 2 * (1 - nd.cdf(sr * math.sqrt(years)))
    p_adj = min(1.0, p * m * sum(1.0 / i for i in range(1, m + 1)))
    t_adj = nd.inv_cdf(1 - p_adj / 2) if p_adj < 1.0 else 0.0
    return max(0.0, t_adj / math.sqrt(years)) / sr


def test_haircut_zhoda_so_starym_vzorcom_len_kde_bol_presny():
    """A1: so starým vzorcom sa zhoduje pri t ≤ 5 (tam bol presný); pri t > ~6 starý strácal číslice a rozdiel
    je oprava presnosti — tam platí len zhoda so scipy (`test_haircut_pri_extremnej_t_…`)."""
    days = 2520
    for m in (1, 2, 10, 200, 5000):
        for k in range(1, 51):
            t = k / 10
            sr = t / math.sqrt(days / 252)
            assert overfit.haircut_hl(sr, days, m)["ratio"] == pytest.approx(
                _haircut_ratio_pred_bug02(sr, days, m), rel=1e-9, abs=1e-12)


def test_register_pvalues_stabilne_pri_extremnej_t():
    """A2: p ostatných skúšok v log-priestore — pri |t| ~9 nie 0 (starý `1 − cdf`), pri podtečení 0.0 a haircut
    s nulou v `others` funguje."""
    stats = pytest.importorskip("scipy.stats")
    months = [f"20{y:02d}-{m:02d}" for y in range(20, 25) for m in range(1, 13)]
    def rows_for(scale):
        return [{"source": "grid", "key": "x", "params": {"a": 0},
                 "monthly": [{"month": mo, "pnl": 10.0 + scale * (-1) ** i} for i, mo in enumerate(months)]}]
    for scale in (8.0, 1.0, 0.25):   # t = 10/s · √60 ≈ 9,7 / 77 / 310
        (p,) = overfit.register_pvalues(rows_for(scale))
        xs = [10.0 + scale * (-1) ** i for i in range(60)]
        mean = sum(xs) / 60
        sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / 59)
        ref = 2 * float(stats.norm.sf(mean / sd * math.sqrt(60)))
        assert p == pytest.approx(ref, rel=1e-10, abs=0.0)
    assert overfit.register_pvalues(rows_for(8.0))[0] > 0.0   # predtým presne 0
    h = overfit.haircut_hl(3.0, 2500, 10, others=[0.0, 1e-19, 0.5])
    assert math.isfinite(h["sr_haircut"]) and 0.0 < h["ratio"] <= 1.0


def test_poznamka_s17_z_indexu_stav_nemeni(tmp_path):
    """SMERNICA §20 bod 5 (18. 12. 2026, „Len zobraziť“): beh so značkou §17 dá poznámku s počtom z indexu lokálnej
    histórie; stav, udalosť `status` ani `_robust` sa nemenia."""
    from tester import register as rg
    from tester.webapp.store import RunStore

    reg, runs = tmp_path / "reg", tmp_path / "runs"
    reg.mkdir()
    ids = ["20261218-100000-aaaaaa", "20261218-100000-bbbbbb", "20261218-100000-cccccc"]
    with open(reg / "h.jsonl", "w", encoding="utf-8") as f:
        for i, rid in enumerate(ids + ["r-bez-tvaru", ids[0]]):
            f.write(json.dumps({"source": "grid", "key": "x", "market": "MNQ", "tf": "3m", "params": {"a": i},
                                "run": rid, "monthly": []}) + "\n")
    store = RunStore(runs)
    for rid, res in zip(ids[:2], ({"trades": 0, "skipped_risk": 4, "risk_untestable": "§17"},
                                  {"trades": 80, "skipped_risk": 1})):
        store.save({"id": rid, "status": "done", "settings": {}, "result": res})
    assert overfit.untestable_s17("h", reg, tmp_path / "prazdne") is None
    s17 = overfit.untestable_s17("h", reg, runs)
    assert s17["runs"] == [ids[0]] and s17["of"] == 2                          # tretí beh v histórii nie je
    assert s17["note"].startswith("netestovateľná podľa §17: 1 z 2 behov v lokálnej histórii")
    assert overfit.untestable_s17("h", ids=ids[1:], index=store.index) is None   # hotové id a index volajúceho
    st = overfit.status_of_register("h", reg)
    assert "untestable_s17" not in st and not any(overfit.S17_NOTE in n for n in st["notes"])
    assert "untestable_s17" not in rg.events("h", "status", reg)[-1]          # do registra nejde
    assert "untestable_s17" not in overfit.profile_view("h", st, reg)         # ani do profilu


def test_status_cli_vypise_poznamku_s17(tmp_path, monkeypatch, capsys):
    """`tester.overfit status` vypíše poznámku §17 z indexu lokálnej histórie pod stavom (SMERNICA §20 bod 5)."""
    from tester.webapp.store import RunStore
    from tradebot.core import paths

    reg, runs = tmp_path / "reg", tmp_path / "runs"
    reg.mkdir()
    rid = "20261218-100000-aaaaaa"
    (reg / "h.jsonl").write_text(json.dumps({"source": "grid", "key": "x", "market": "MNQ", "tf": "3m",
                                             "params": {}, "run": rid, "monthly": []}) + "\n", encoding="utf-8")
    RunStore(runs).save({"id": rid, "status": "done", "settings": {},
                         "result": {"trades": 0, "skipped_risk": 2, "risk_untestable": "§17"}})
    monkeypatch.setattr(paths, "REGISTER_DIR", reg)
    monkeypatch.setattr(paths, "RUNS_DIR", runs)
    monkeypatch.setattr("tester.register.REGISTER_DIR", reg)
    assert overfit.main(["status", "h", "--dry-run"]) == 0
    assert "netestovateľná podľa §17: 1 z 1 behov" in capsys.readouterr().out
