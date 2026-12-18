"""E3-C (52_METODIKA_E3C.md § 2.3): generátor `ProfileWorld`, Markov obchodov, syntetický trh, plán a seedy.
Seedy testov sú z dymového rozsahu 4 960 000+ (nikdy výskum)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, replace

import numpy as np
import pytest

from tester.calibration import e3c
from tester.calibration.world import Scenario

T0 = e3c.TEST_SEED0


def _gp(prof: str, f: float) -> dict:
    p = e3c.params().get("gen", {}).get(e3c.gen_key(prof, f))
    return p or {"day_cap": prof == "intraday", "nb_k": None, "lam_acc": min(f / 261 * 1.2, 3.0)}


def _w(prof: str = "hodinovy", f: float = 163, seed: int = T0, **kw) -> e3c.ProfileWorld:
    return e3c._probe(prof, f, _gp(prof, f), seed, **kw)


def _fp(arrs: list[np.ndarray]) -> str:
    h = hashlib.sha256()
    for a in arrs:
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()[:16]


#: odtlačky svetov existujúcich stage (E2, E3, E5) — spočítané pred zavedením E3-C; zmena = zmena generátora
#: existujúcich stage, ktorá nesmie nastať (52 § 2.3 bod 1)
LEGACY = {"e2": "abed411c2b7071de", "e3": "d5ca1adbe7690291", "e5": "cd353d4c0489957d"}


def _legacy_fp(kind: str) -> str:
    from tester.calibration import e2, e5
    from tester.calibration.e3 import _scn

    arrs = []
    for i in range(20):
        s = 4_961_000 + i
        if kind == "e2":
            w = e2.DegradedWorld(e2.base_scenario(), s, amp=0.07, shape="linear", onset="inside", level=1.0)
        elif kind == "e3":
            w = e2.DegradedWorld(Scenario(**_scn(1.50, 300)), s, amp=0.07)
        else:
            job = next(j for j in e5.plan(("vyvoj",)) if j["regime"] == "gap_early")
            w = e5._world({**job, "seed": s}, 0.07)
        idx, r = w.r_gross(w.opt_params())
        arrs += [w.t_open, w.t_close, w.u, w._m, idx, r]
    return _fp(arrs)


@pytest.mark.parametrize("kind", ("e2", "e3", "e5"))
def test_legacy_worlds_unchanged(kind: str) -> None:
    assert _legacy_fp(kind) == LEGACY[kind]


def test_markov_hits_rho_and_keeps_marginal() -> None:
    rng = np.random.default_rng([T0, 1])
    for rho in (0.05, 0.10, -0.10, 0.0):
        u = rng.uniform(size=400_000)
        p = np.full(len(u), 0.42)
        w = e3c.markov_wins(u, p, rho).astype(float)
        x = w - w.mean()
        assert abs(w.mean() - 0.42) < 0.004
        assert abs(float(x[1:] @ x[:-1] / (x @ x)) - rho) < 0.006


def test_one_position_no_overlap_and_overnight_blocks_next_day() -> None:
    w = _w("swing", 47)
    op = w.opt_params()
    idx, _ = w.r_gross(op)
    m = w._one_position(op, idx)
    k = idx[m]
    k = k[np.argsort(w.t_open[k])]
    from tester.calibration.emulated import MS, TF

    step = TF * MS          # vstup emulátora = open baru po signáli (`one_position_mask`)
    entry = ((w.t_open[k] * 1000).astype(np.int64) // step * step + step) / 1000.0
    assert (entry[1:] > w.t_close[k][:-1]).all()                   # pozícia sa neprekrýva s ďalšou
    ovn = np.floor((w.t_close[k] + 7200) / 86400) != w.tday[k]
    assert ovn.mean() > 0.3                                        # swing: väčšina cez noc
    nxt = np.nonzero(ovn[:-1])[0]
    assert (entry[nxt + 1] > w.t_close[k][nxt]).all()               # overnight obchod blokuje ďalší deň


def test_day_cap_and_eod() -> None:
    w = _w("intraday", 255)
    op = w.opt_params()
    idx, _ = w.r_gross(op)
    assert len(np.unique(w.tday[idx])) == len(idx)                  # najviac jeden obchod konfigurácie za deň
    assert w.eod and (np.floor((w.t_close + 7200) / 86400) == w.tday).all()   # zatvorenie v tom istom obchodnom dni


def test_no_edge_zero_mean_all_families_and_dependence() -> None:
    from tester.calibration.world import _net_of

    for fam in ("binary", "garch", "regime"):
        for rho in ((0.0, 0.10, -0.10) if fam == "binary" else (0.0,)):
            ws = [_w("rychly", 371, T0 + 100 + i, family=fam, pf=1.00, rho=rho, scale=4.0) for i in range(6)]
            g = np.concatenate([_net_of([x], "L", gross=True) for x in ws])
            mcse = g.std() / np.sqrt(len(g))
            assert abs(g.mean()) < 3 * mcse + 1e-3, (fam, rho, g.mean(), mcse)


def test_null_scenario_amplitude_has_zero_net_mean() -> None:
    """Nulový scenár behu (amplitúda `binary|1.00|0.0329`, hrubý PF ≈ 1,06): čistá stredná hodnota optima ≈ 0."""
    from tester.calibration.world import _net_of

    amps = e3c.params().get("amps") or {}
    a = (amps.get(e3c.amp_key("binary", 1.00, e3c.BASE_COST)) or {}).get("amp")
    if a is None:
        pytest.skip("e3c_params.json bez amplitúd")
    ws = [_w("rychly", 371, T0 + 400 + i, pf=1.00, amp=a, scale=4.0) for i in range(8)]
    x = np.concatenate([_net_of([w], "L") for w in ws])
    assert abs(x.mean()) < 3 * x.std() / np.sqrt(len(x)) + 2e-3


def test_deterministic_and_cost_does_not_change_world() -> None:
    a = _w(seed=T0 + 7, pf=1.50, cost=0.0329, amp=0.07)
    b = _w(seed=T0 + 7, pf=1.50, cost=0.06, amp=0.07)
    c = _w(seed=T0 + 7, pf=1.50, cost=0.0329, amp=0.07, rho=0.10)
    for x in ("t_open", "t_close", "u", "v"):
        assert np.array_equal(getattr(a, x), getattr(b, x)) and np.array_equal(getattr(a, x), getattr(c, x))
    op = a.opt_params()
    assert np.array_equal(a.r_gross(op)[1], b.r_gross(op)[1])


def test_synthetic_market_scoped_and_windows() -> None:
    from tester.calibration import pipeline
    from tester.register import MARKETS

    before = json.dumps({k: asdict(v) for k, v in MARKETS.items()}, sort_keys=True)
    with e3c.synthetic_market(5.0) as name:
        m = MARKETS[name]
        mc = pipeline.market_constants(name)
        assert m.wf == (18, 6) and len(mc["L"]) == 5
        mnq = pipeline.market_constants("MNQ")
        assert mc["k"] == mnq["k"] and mc["t_req_base"] == mnq["t_req_base"]
        from datetime import date
        lyr = ((date.fromisoformat(m.L[1]) - date.fromisoformat(m.L[0])).days + 1) / 365.25
        byr = ((date.fromisoformat(m.B[1]) - date.fromisoformat(m.B[0])).days + 1) / 365.25
        assert abs(lyr - 5.0) < 0.01 and abs(byr / lyr - e3c.B_RATIO) < 0.01
    assert json.dumps({k: asdict(v) for k, v in MARKETS.items()}, sort_keys=True) == before
    assert name not in pipeline._MARKET


def test_plan_seeds_and_pairing() -> None:
    jobs = e3c.plan()
    seeds = {j["seed"] for j in jobs}
    assert min(seeds) >= 5_000_000 and max(seeds) <= 5_299_999
    assert len({j["key"] for j in jobs}) == len(jobs)
    c1 = [j for j in jobs if j["part"] == "C1"]
    by = {}
    for j in c1:
        by.setdefault(j["world_seed"], set()).add(j["dep"])
    assert all(v == set(e3c.DEP) for v in by.values())            # každá závislosť na tom istom svete
    c5 = [j for j in jobs if j["part"] == "C5"]
    assert {j["world_seed"] for j in c5} <= {j["world_seed"] for j in c1 if j["pf_target"] > 1.0}
    other = {j["seed"] for j in jobs if j["part"] != "C5"}
    parts = {}
    for j in jobs:
        if j["part"] in ("C1", "C5"):
            continue
        parts.setdefault(j["part"], set()).add(j["seed"])
    ps = list(parts.values())
    assert all(not (a & b) for i, a in enumerate(ps) for b in ps[i + 1:]) and other


def test_alt_job_defaults_unchanged() -> None:
    """Rozšírenie `alt_job` o výnimku nemení predvolené správanie (min 50 / bez výnimky)."""
    import inspect

    from tester.calibration.alternatives import alt_job

    sig = inspect.signature(alt_job)
    assert sig.parameters["min_trades"].default == 50 and sig.parameters["few_trades"].default is False


def test_scenario_replace_cost_keeps_id() -> None:
    s = Scenario(**e3c._scn(1.50))
    assert replace(s, cost_r=0.07).id == s.id                     # svet nezávisí od nákladu (Scenario.id bez nákladu)


def test_markov_variable_p_keeps_mean() -> None:
    rng = np.random.default_rng([T0, 2])
    p = rng.uniform(0.30, 0.55, 300_000)
    u = rng.uniform(size=len(p))
    for rho in (0.10, -0.10):
        w = e3c.markov_wins(u, p, rho).astype(float)
        assert abs(w.mean() - p.mean()) < 0.004


def test_exception_wf_uses_floor_20(monkeypatch: pytest.MonkeyPatch) -> None:
    """Výnimka § 16: krok 4 aj WF (krok 6) dostanú plán s dnom 20 za rok (kontrola A, B1); bez výnimky predvolené."""
    from tester import hyperopt
    from tester.calibration import alternatives

    seen: list = []
    real = hyperopt.build_plan

    def spy(space, **kw):
        seen.append(kw.get("min_trades"))
        return real(space, **kw)

    monkeypatch.setattr(hyperopt, "build_plan", spy)

    class Stop(Exception):
        pass

    def stop(*a, **k):
        raise Stop

    monkeypatch.setattr(alternatives, "wf_custom", stop)
    w = _w("hodinovy", 50, T0 + 300, amp=0.3, pf=2.0)
    for few, want in ((True, [20, 20]), (False, [50, None])):
        seen.clear()
        try:
            alternatives.alt_job(w.scenario, T0 + 300, 0.3, unified=True, epochs4=20, schemes=("prod",), world=w,
                                 min_trades=20 if few else 50, few_trades=few)
        except Stop:
            pass
        if seen and len(seen) == 1:          # kandidát nevznikol: WF sa nespustil, test nevypovedá
            pytest.skip("bez kandidáta kroku 4 na testovacom svete")
        assert seen[:2] == want
