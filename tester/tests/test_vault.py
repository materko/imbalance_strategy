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


# -- opravy 34_A (A4–A7, A14, A15) a denný stop (informačne) ----------------------------------------------------- #

def _nw_numpy(xs):
    """Nezávislá implementácia Newey–West (numpy, autokovariancie cez np.correlate, Bartlettove váhy)."""
    import numpy as np

    x = np.asarray(xs, dtype=float)
    n = len(x)
    e = x - x.mean()
    lag = int(np.floor(4 * (n / 100) ** (2 / 9)))
    ac = np.correlate(e, e, mode="full")[n - 1:] / n          # γ_0, γ_1, …
    w = 1 - np.arange(1, lag + 1) / (lag + 1)
    s = ac[0] + 2 * np.sum(w * ac[1:lag + 1])
    return x.mean() / np.sqrt(s / n)


def test_newey_west_proti_nezavislej_implementacii_na_ar1():
    rng = random.Random(11)
    for phi in (0.0, 0.3, 0.6, -0.4):
        xs, prev = [], 0.0
        for _ in range(800):
            prev = phi * prev + rng.gauss(0.05, 1)
            xs.append(prev)
        assert vault.newey_west_t(xs) == pytest.approx(_nw_numpy(xs), rel=0.01)


def test_mesacne_t_zo_vsetkych_mesiacov_trezoru():
    rows = _rows(_edge(240, seed=3, win=0.55, rr=1.8), per_month=10)            # 24 mesiacov s obchodmi 2022–2023
    st_bez = vault.t_stats(vault.r_multiples(rows))
    st = vault.t_stats(vault.r_multiples(rows), vault.months_of("20220101-20250101"))   # 36 mesiacov, 12 prázdnych = 0
    assert st_bez["months"] == 24 and st["months"] == 36 and st["t_monthly"] != st_bez["t_monthly"]
    assert vault.months_of("20221001-20250904")[0] == "2022-10" and vault.months_of("20221001-20250904")[-1] == "2025-09"
    assert len(vault.months_of("20220101-20230101")) == 12


def test_k_chyba_rezim_bodove_prahy_a_neuplne_roky():
    silny = _rows(_edge(220, seed=3, win=0.55, rr=1.8), per_month=8)
    with pytest.raises(ValueError, match="k trezoru"):
        vault.evaluate(silny, k=0, market="MNQ", mc_paths=0)
    ok = vault.evaluate(silny, k=10, market="MNQ", related_pf=1.0, mc_paths=300)
    assert ok["status"] == "✅"
    for kw in ({"regime_ok": False}, {"regime_ok": None}, {"points": True}):
        r = vault.evaluate(silny, k=10, market="MNQ", related_pf=1.0, mc_paths=300, **kw)
        assert r["status"] == "⏳", kw
    # obchody bez SL sa nahlásia
    bez = [dict(x) for x in silny]
    bez[0]["initial_stop_loss_abs"] = None
    r = vault.evaluate(bez, k=10, market="MNQ", related_pf=1.0, mc_paths=0)
    assert r["no_sl"] == 1 and any("bez počiatočného SL" in x for x in r["reasons"])
    # neúplný rok sa ráta pomerne: 2 mesiace straty v roku 2025 nezhodia „60 % rokov“
    zisk = _rows([1.0, -0.5] * 120, start_year=2022, per_month=10)              # 2022–2023
    strata = _rows([-1.0] * 20, start_year=2024, per_month=10)                  # 2024-01..02
    r = vault.evaluate(zisk + strata, k=1, market="MGC", mc_paths=0, timerange="20220101-20240301")
    assert r["years_positive"] == pytest.approx(24 / 26)
    # hranice z hlavičky (len prísnejšie): PF 1,15 -> 1,30 na 🟡
    r = vault.evaluate(silny, k=10, market="MNQ", related_pf=1.0, mc_paths=0, limits={"vault_pf_min": 10.0})
    assert r["status"] == "❌"


def test_beh_musi_byt_beh_otvorenia():
    o = {"timerange": "20221001-20250904"}
    rec = {"note": "[h: trezor MNQ B, k 160, t_req 3.61] x", "status": "done",
           "settings": {"timerange": "20221001-20250904", "fill": "v2"}}
    assert vault.check_run(rec, o, "h", "MNQ", "B") == []
    for zle in ({"settings": {**rec["settings"], "timerange": "20221001-20250903"}},
                {"settings": {**rec["settings"], "fill": "v1"}},
                {"settings": {"timerange": "20221001-20250904"}},
                {"settings": {**rec["settings"], "skip_roll": "off"}},
                {"note": "bez značky"}):
        assert vault.check_run({**rec, **zle}, o, "h", "MNQ", "B"), zle


def test_portfolio_vsetky_obchodne_dni_p99_a_kluc_days():
    from tester import account_risk as ar

    # 1 obchod týždenne: Sortino zo všetkých pracovných dní je nižšie ako len z dní s obchodom
    rows = []
    from datetime import date, timedelta
    d = date(2024, 1, 1)
    rng = random.Random(4)
    for i in range(60):
        dd = d + timedelta(days=7 * i)
        r = 1.5 if rng.random() < 0.6 else -1.0
        rows.append({"open_date": f"{dd}T14:00:00+00:00", "close_date": f"{dd}T15:00:00+00:00", "open_rate": 100.0,
                     "initial_stop_loss_abs": 99.0, "amount": 1.0, "point_value": 100.0, "profit_abs": 100.0 * r})
    m = [ar.Member("A", rows, 0.5, "US")]
    days, pnl, _mae = ar.daily_matrix(m)
    assert len(days) == len(ar._business_days(days[0], days[-1])) and len(days) > 60 * 4
    res = ar.check(m, paths=100)
    assert res["days"] == len(days) and res["sim_days"] == 252 and "days" not in {k for k in res if k == "sim"}
    assert res["p99_loss"] is not None and res["gates"]["p99_loss"]
    assert res["gates"]["members_oos"] is None
    assert "daily_stop_info" in res and "daily_stop_info" not in res["gates"]


def test_portfolio_mae_z_1m():
    import pandas as pd

    from tester import account_risk as ar

    idx = pd.date_range("2024-01-02 14:00", "2024-01-03 15:00", freq="1min", tz="UTC")
    m1 = pd.DataFrame({"high": 100.2, "low": 99.9}, index=idx)
    m1.loc["2024-01-03 10:00":"2024-01-03 10:05", "low"] = 99.2           # druhý deň pokles 0,8 R
    row = {"open_date": "2024-01-02T14:00:00+00:00", "close_date": "2024-01-03T15:00:00+00:00", "open_rate": 100.0,
           "initial_stop_loss_abs": 99.0, "amount": 1.0, "point_value": 100.0, "profit_abs": 50.0}
    by = ar.intraday_mae(row, m1)
    assert by["2024-01-02"] == pytest.approx(0.1) and by["2024-01-03"] == pytest.approx(0.8)


def test_denny_stop_len_informacne():
    from tester import account_risk as ar

    def t(day, h, r, risk=1.0):
        return {"open_date": f"{day}T{h:02d}:00:00+00:00", "close_date": f"{day}T{h:02d}:30:00+00:00",
                "open_rate": 100.0, "initial_stop_loss_abs": 99.0, "amount": 1.0, "point_value": 100.0,
                "profit_abs": 100.0 * r}

    # 2024-01-02: tri straty po −2 R pri riziku 1 % -> −4 % po druhej, tretia sa zahodí; potom zisk iný deň
    a = [t("2024-01-02", 9, -2.0), t("2024-01-02", 10, -2.0), t("2024-01-02", 12, -2.0), t("2024-01-03", 9, 3.0)]
    # dlhý obchod otvorený pri stope so ziskom -> zisk sa zahodí
    b = [{**t("2024-01-02", 8, 1.0), "close_date": "2024-01-02T13:00:00+00:00"}]
    res = ar.daily_stop_sim([ar.Member("A", a, 1.0, "US"), ar.Member("B", b, 1.0, "US")])
    assert res["info"] and res["days_stopped"] == ["2024-01-02"] and res["dropped_trades"] == 1
    assert res["without"]["pnl_pct"] == pytest.approx(-6 + 3 + 1)
    assert res["with"]["pnl_pct"] == pytest.approx(-4 + 3 + 0)
    assert res["with"]["max_dd_pct"] < res["without"]["max_dd_pct"]
    # pozícia otvorená pri stope, zatvorená až v ďalší deň so ziskom: orezaná (zisk zahodený), patrí dňu stopu
    cez = [{**t("2024-01-02", 8, 2.0), "close_date": "2024-01-03T09:00:00+00:00"}]
    r2 = ar.daily_stop_sim([ar.Member("A", a, 1.0, "US"), ar.Member("D", cez, 1.0, "US")])
    assert r2["with"]["pnl_pct"] == pytest.approx(-4 + 3 + 0)
    # Praha: 23:30 UTC 1. 1. je už 2. 1. v Prahe
    assert ar.daily_stop_sim([ar.Member("C", [t("2024-01-01", 23, -1.0)], 1.0, "US")])["without"]["trades"] == 1


def test_plato_v2_neplatny_sused_vypadne_neuspesny_ma_pf_0():
    from tester import plateau as pl

    assert pl.v2_gate(1.5, [1.3, 1.3, None, 1.28, 1.06])["neighbours"] == 4          # neplatný (mimo CONSTRAINTS)
    assert not pl.v2_gate(1.5, [1.3, 1.3, 0.0, 1.28, 1.06])["passed"]               # dobehol bez obchodov = PF 0


def test_vyhodnotenie_m_z_otvorenia_a_nahrada_k(tmp_path, monkeypatch, capsys):
    """Vyhodnotenie berie m z otvorenia (`k_m`); starý zápis bez neho počíta teraz s režimom behu a pri k_eff
    v inom režime dá k bez zhlukov — výsledok nesie `k_fallback` a varovanie."""
    import json

    from tester import register as rg
    from tester.webapp import store as st

    path = tmp_path / "vaults.json"
    opened = {"hypothesis": "h", "vault": "B", "keys": ["tks"], "timerange": "20221001-20250904", "economic": False,
              "few_trades": False}
    data = {"markets": {"MNQ": {"k0": {"B": {"k": 160}}, "opened": [opened],
                                "k_eff": {"B": {"k_eff": 20, "roll_adjust": "on", "roll_keys": 3}}}}}
    rec = {"id": "r1", "settings": {"strategy": "tks", "pair": "MNQ/USD", "timeframe": "3m"}, "params": {}}
    rows = _rows(_edge(220, seed=3, win=0.55, rr=1.8), start_year=2023, per_month=8)

    class _Store:
        def get(self, run_id):
            return rec

        def trades(self, run_id):
            return rows

    monkeypatch.setattr(st, "RunStore", _Store)
    monkeypatch.setattr(rg, "load_vaults", lambda root=None: json.loads(path.read_text(encoding="utf-8")))
    monkeypatch.setattr(rg, "save_vaults", lambda d, root=None: path.write_text(json.dumps(d), encoding="utf-8"))
    monkeypatch.setattr(rg, "opening_committed", lambda *a, **k: True)
    monkeypatch.setattr(rg, "roll_regime", lambda h, root=None: None)                  # režim dá beh trezoru (off)
    monkeypatch.setattr(rg, "events", lambda *a, **k: [])
    monkeypatch.setattr(rg, "append_event", lambda *a, **k: None)
    monkeypatch.setattr(vault, "check_run", lambda *a, **k: [])
    monkeypatch.setattr(vault, "run_problems", lambda *a, **k: [])
    for stored, k, fallback in ((None, 161, True), ({"k_m": 30, "k_added": 1, "k_warning": None}, 30, False)):
        o = {**opened, **(stored or {})}
        path.write_text(json.dumps({"markets": {"MNQ": {**data["markets"]["MNQ"], "opened": [o]}}}), encoding="utf-8")
        assert vault.main(["r1", "--hypothesis", "h", "--paths", "0"]) == 0
        out = capsys.readouterr().out
        res = json.loads(path.read_text(encoding="utf-8"))["markets"]["MNQ"]["opened"][0]["result"]
        assert res["k"] == k and res["k_fallback"] is fallback and f"(k {k})" in out
        assert ("varovanie: k_eff MNQ B" in out) is fallback and bool(res["k_warning"]) is fallback
