"""Trezor 8b, iný trh 8c, rok A a Monte Carlo veľkosti (`tester.vault`, SMERNICA V2 U9)."""

from __future__ import annotations

import math
import random

import pytest

from tester import vault


def _rows(rs, start_year=2022, per_month=8):
    """Obchody s R z `rs`: riziko 100 $ (vstup 100, SL 99, 100 ks), zatvorenie rozložené po mesiacoch."""
    out = []
    for i, r in enumerate(rs):
        m = i // per_month
        y, mo = start_year + m // 12, m % 12 + 1
        d = 1 + i % per_month * 3
        out.append({"open_date": f"{y}-{mo:02d}-{d:02d}T14:00:00+00:00", "close_date": f"{y}-{mo:02d}-{d:02d}T15:00:00+00:00",
                    "open_rate": 100.0, "initial_stop_loss_abs": 99.0, "amount": 100.0, "point_value": 1.0,
                    "profit_abs": 100.0 * r})
    return out


def _edge(n, seed=1, win=0.5, rr=1.6):
    rng = random.Random(seed)
    return [rr if rng.random() < win else -1.0 for _ in range(n)]


def test_r_a_t_z_obchodov_a_mesiacov():
    rows = _rows([1.0, -1.0, 2.0, -1.0] * 10)
    rs = vault.r_multiples(rows)
    assert [round(r["r"], 6) for r in rs[:4]] == [1.0, -1.0, 2.0, -1.0]
    st = vault.t_stats(rs)
    xs = [r["r"] for r in rs]
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))
    assert st["t_trades"] == pytest.approx(m / sd * math.sqrt(len(xs)))
    assert st["months"] == 5 and st["t_monthly"] is None and st["t"] == st["t_hac"]   # < 24 mesiacov -> HAC
    long_rows = _rows(_edge(300), per_month=10)                                     # 30 mesiacov
    st2 = vault.t_stats(vault.r_multiples(long_rows))
    assert st2["months"] == 30 and st2["t"] == min(st2["t_trades"], st2["t_monthly"])


def test_newey_west_bez_autokorelacie_blizko_obycajneho_t():
    rng = random.Random(5)
    xs = [rng.gauss(0.1, 1) for _ in range(2000)]
    m = sum(xs) / len(xs)
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))
    assert vault.newey_west_t(xs) == pytest.approx(m / sd * math.sqrt(len(xs)), rel=0.1)


def test_stavy_trezoru_na_hraniciach():
    k = 10          # t_req 2,81
    silny = _rows(_edge(220, seed=3, win=0.55, rr=1.8), per_month=8)
    r = vault.evaluate(silny, k=k, market="MNQ", related_pf=1.0, mc_paths=500)
    assert r["status"] == "✅", r["reasons"]
    assert r["t"] >= r["t_req"] == pytest.approx(2.81, abs=0.01) and r["mc"]["risk_pct"] > 0
    assert vault.evaluate(silny[:149], k=k, market="MNQ", mc_paths=0)["status"] == "⏳"          # < 150
    assert vault.evaluate(silny[:180], k=k, market="MNQ", related_pf=1.0, mc_paths=500)["status"] in ("🟡", "✅")
    assert vault.evaluate(silny, k=k, market="MNQ", related_pf=1.0, mc_paths=0)["status"] == "🟡"  # bez MC
    assert vault.evaluate(silny, k=k, market="MGC", mc_paths=500)["status"] == "🟡"               # bez príbuzného trhu
    assert vault.evaluate(silny, k=k, market="MNQ", related_pf=0.94, mc_paths=0)["status"] == "❌"
    assert vault.evaluate(silny, k=k, market="MNQ", year_a_pf=0.99, mc_paths=0)["status"] == "❌"
    slaby = _rows(_edge(220, seed=4, win=0.40, rr=1.6), per_month=8)
    assert vault.evaluate(slaby, k=k, market="MNQ", mc_paths=0)["status"] == "❌"                 # t < t_req
    assert vault.evaluate(silny, k=10**8, market="MNQ", mc_paths=0)["status"] == "❌"            # vysoké k


def test_monte_carlo_pf_mc_a_riziko():
    rs = vault.r_multiples(_rows(_edge(200, seed=2), per_month=10))
    mc = vault.monte_carlo(rs, trades_per_year=100, pf=1.6, paths=300)
    assert mc["horizon_trades"] == 200 and mc["pf_mc"] == pytest.approx(1.3)
    assert mc["dd95_r"] > 0 and mc["risk_pct"] == pytest.approx(5.0 / mc["dd95_r"])


def test_plato_v2_susedia_a_brana():
    from tester import plateau as pl

    knobs = {"rr": "1:3:0.5", "sl": "10:30:5", "be": "true,false", "tp": "1:9:1", "lb": "5:50:5"}
    n = pl.v2_neighbours(knobs, {"rr": 2.0, "sl": 20, "be": True, "tp": 5, "lb": 20}, random_pairs=20, seed=3)
    single = [x for x in n if len(x["params"]) == 1]
    pairs = [x for x in n if len(x["params"]) == 2]
    assert {tuple(x["params"].items())[0] for x in single} >= {("rr", 1.5), ("rr", 2.5), ("sl", 15), ("sl", 25), ("be", False)}
    assert len(pairs) == 20 and len({repr(sorted(x["params"].items())) for x in n}) == len(n)
    assert pl.v2_gate(1.5, [1.3, 1.3, 1.28, 1.06])["passed"]                  # medián 0,86 x, min 0,707 x
    assert not pl.v2_gate(1.5, [1.3, 1.3, 1.28, 1.04])["passed"]              # min 0,69 x
    assert pl.v2_gate(1.5, [1.2, 1.25, 1.3, 1.3])["passed"]                   # medián presne 0,85 x prejde
    assert not pl.v2_gate(1.5, [1.2, 1.2, 1.25, 1.3])["passed"]               # medián 0,82 x
    c = pl.v2_center([{"params": {"rr": 3}, "pf": 2.0, "neighbour_pfs": [1.0, 1.9, 1.9]},
                      {"params": {"rr": 2}, "pf": 1.6, "neighbour_pfs": [1.5, 1.45, 1.4]}])
    assert c["params"] == {"rr": 2}                                           # špička rr 3 neprejde (min 0,5 x)


def _member_rows(rs, hour=14, short=False, mae_r=0.5, start=(2024, 1, 2)):
    from datetime import date, timedelta

    d0 = date(*start)
    out = []
    for i, r in enumerate(rs):
        d = d0 + timedelta(days=i + 2 * (i // 5))           # len pracovné dni (5 + víkend)
        e = 100.0
        worst = e + mae_r if short else e - mae_r
        out.append({"open_date": f"{d.isoformat()}T{hour:02d}:00:00+00:00", "close_date": f"{d.isoformat()}T{hour + 1:02d}:00:00+00:00",
                    "open_rate": e, "initial_stop_loss_abs": e + 1 if short else e - 1, "amount": 1.0, "point_value": 100.0,
                    "profit_abs": 100.0 * r, "is_short": short, "max_rate": worst if short else e + 1,
                    "min_rate": e - 1 if short else worst})
    return out


def test_portfolio_krok_11_brany():
    from tester import account_risk as ar

    rng = random.Random(9)
    a = [1.5 if rng.random() < 0.5 else -1.0 for _ in range(250)]
    b = [1.5 if rng.random() < 0.5 else -1.0 for _ in range(250)]
    m = [ar.Member("A", _member_rows(a, hour=14), 0.5, "US"), ar.Member("B", _member_rows(b, hour=16), 0.5, "GOLD")]
    res = ar.check(m, paths=500)
    assert res["max_risk_pct"] == pytest.approx(0.5) and res["max_per_index"] == {"US": 1, "GOLD": 1}
    assert res["gates"]["risk"] and res["gates"]["per_index"] and abs(res["correlations"]["A × B"]) < 0.5
    assert 0 <= res["p_daily4"] <= 1 and 0 <= res["p_dd8"] <= 1
    # súčasné riziko: tri US stratégie naraz -> > 2 na index a 1,8 % > 1,5 %
    tri = [ar.Member(f"U{i}", _member_rows(a, hour=14), 0.6, "US") for i in range(3)]
    r3 = ar.check(tri, paths=200)
    assert r3["max_risk_pct"] == pytest.approx(1.8) and not r3["gates"]["risk"] and not r3["gates"]["per_index"]
    assert r3["correlations"]["U0 × U1"] == pytest.approx(1.0) and not r3["gates"]["corr"]
    # veľké riziko na obchod -> denný pokles 4 % a DD 8 % takmer isté
    big = ar.check([ar.Member("X", _member_rows([-1.0] * 30 + a, hour=14), 5.0, "US")], paths=300)
    assert big["p_daily4"] > 0.5 and big["p_dd8"] > 0.5 and not big["passed"]
