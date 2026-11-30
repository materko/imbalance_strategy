"""Register pokusov, rozpočet, trezory a zámky (`tester.register`, SMERNICA V2 §1–2, zadanie U6 a U7)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tester import hyperopt as ho
from tester import register as rg

def _ok(*_a, **_k) -> bool:
    return True


def _nie(*_a, **_k) -> bool:
    return False


HLAVICKA = """# Hypotéza `orb-test`

## Dôvod edge
Ráno po otvorení NY sa rozsah prvých minút prerazí v smere toku príkazov. Inštitúcie dokupujú. Platí len v seanse.

## Zdroj
Článok X (2019).

## Štúdie a výskumy
žiadne

## Mriežka
rr 1,5:3:0,5; orMinutes 5,15

## Trhy
MNQ, ES

## Obdobie L
podľa §1

## Hranice brán
podľa SMERNICE V2 krok 7–8

## Typ vstupu a filter IBS + pin bar
stop vstup, bez IBS a pin baru

## Pevné parametre
`entryType`, `ibsFilter`

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 0.9–1.4 %: 2022Q4; pokles B 33.0 % / L 27.0 %)
"""


@pytest.fixture
def reg(tmp_path):
    (tmp_path / "orb-test.md").write_text(HLAVICKA, encoding="utf-8")
    return tmp_path


def _pokus(i: int, **extra):
    row = {"source": "grid", "key": "orb", "pair": "MNQ/USD", "tf": "3m", "timerange": "20200101-20210101",
           "params": {"rr": 1.5 + i}, "pf": 1.1, "trades": 100, "git": "abc"}
    row.update(extra)
    return row


# -- rozdelenie ---------------------------------------------------------------- #

def test_rozdelenie_trhov_podla_paragrafu_1():
    assert rg.market_of("MNQ/USD") == "MNQ" and rg.market_of("BTC/USDT:USDT") == "BTC"
    # náhradné nástroje toho istého podkladu = ten istý trh a trezor (32_A A3a); ETH len na L BTC (8c)
    for pair, m in (("NAS100/USD", "MNQ"), ("US500/USD", "ES"), ("DJ30/USD", "MYM"), ("XAU/USD", "MGC"),
                    ("EURUSD/USD", "6E"), ("BTC/USD", "BTC"), ("BTC-USD", "BTC"), ("ETH/USDT:USDT", "BTC")):
        assert rg.market_of(pair) == m and rg.is_proxy(pair), pair
    assert not rg.is_proxy("MNQ/USD") and rg.market_of("AAPL/USD") is None and rg.market_of("SYNTH-MNQ/USD") is None
    assert rg.market_of_instrument("mnq_databento") == "MNQ" and rg.market_of_instrument("nas100_dukascopy") == "MNQ"
    assert rg.l_timerange("MNQ") == "20190505-20221001"
    okna = rg.l_windows("MNQ")
    assert okna[0] == "20190505-20200505" and okna[-1].endswith("-20221001")
    assert all(okna[i].split("-")[1] == okna[i + 1].split("-")[0] for i in range(len(okna) - 1))
    assert rg.zones("20221001-20231001", "MNQ") == ["B"]
    assert rg.zones("20250904-20260904", "MNQ") == ["A"]
    assert rg.zones("20210101-20230101", "MNQ") == ["L", "B"]
    assert rg.zones("20120101-20130101", "ES") == ["B"]
    assert rg.zones("20230101-20240101", "MGC") == ["L"]         # MGC je obrátené: trezor 2020–22 pred L


def test_hladanie_nikdy_nesiahne_na_trezor_ani_rok_a():
    rg.check_search("20200101-20210101", "MNQ/USD")
    for zle in ("20221001-20231001", "20250904-20260904", "20220101-20230101"):
        with pytest.raises(rg.RegisterError, match="mimo L"):
            rg.check_search(zle, "MNQ/USD")
    for zle in ("20221001-20231001", "20250904-20260904"):       # CFD toho istého podkladu = ten istý trezor
        with pytest.raises(rg.RegisterError, match="mimo L"):
            rg.check_search(zle, "NAS100/USD")
    with pytest.raises(rg.RegisterError, match="mimo L"):
        rg.check_search("20230101-20240101", "ETH/USDT:USDT")       # ETH len na L BTC
    # checkup a hyperopt bez prepínača: okná L po rokoch, nie päť referenčných (tie ležia v trezore MNQ)
    assert ho.windows_for("MNQ/USD") == rg.l_windows("MNQ")
    assert ho.windows_for("NAS100/USD") == rg.l_windows("MNQ")
    # trh mimo §1: referenčné okná bez roka A (32_A A17)
    assert ho.windows_for("AAPL/USD") == [w for w in ho.REFERENCE_WINDOWS if w != "20250904-20260904"]
    assert ho.search_problem(None, ho.REFERENCE_WINDOWS, "MNQ/USD")
    assert ho.search_problem(None, ho.windows_for("MNQ/USD"), "MNQ/USD") is None
    assert ho.search_problem("20250904-20260904", None, "ES/USD")


def test_t_req_tabulka_smernice():
    for k, t in ((1, 1.96), (5, 2.58), (10, 2.81), (20, 3.02), (50, 3.29), (100, 3.48), (160, 3.61)):
        assert rg.t_req(k) == pytest.approx(t, abs=0.011)
    assert rg.t_req(10, economic=True) == pytest.approx(rg.t_req(10) - 0.3)
    assert rg.t_req(10, few_trades=True, skew=True) == pytest.approx(rg.t_req(10) + 0.8)


def test_dlzka_trezoru():
    for m in rg.MARKETS:
        assert rg.vault_length_ok(m)[0], m


# -- hlavička a pokusy --------------------------------------------------------- #

def test_hlavicka_musi_byt_hotova_a_commitnuta(reg):
    assert rg.header_problems(rg.header_template("x"))                      # šablóna nie je hotová
    assert rg.header_problems(HLAVICKA) == []
    assert rg.header_markets("orb-test", reg) == ["ES", "MNQ"]
    assert rg.header_fixed("orb-test", reg) == {"entryType", "ibsFilter"}
    with pytest.raises(rg.RegisterError, match="commitnutá"):
        rg.require_header("orb-test", reg, committed=_nie)
    rg.require_header("orb-test", reg, committed=_ok)
    with pytest.raises(rg.RegisterError, match="chýba hlavička"):
        rg.append("ina", _pokus(0), reg, committed=_ok)
    with pytest.raises(rg.RegisterError):
        rg.header_path("Zle Meno")


def test_beh_bez_hlavicky_alebo_mimo_l_je_odmietnuty(reg):
    with pytest.raises(rg.RegisterError, match="commitnutá"):
        rg.append("orb-test", _pokus(0), reg, committed=_nie)
    with pytest.raises(rg.RegisterError, match="mimo L"):
        rg.append("orb-test", _pokus(0, timerange="20221001-20231001"), reg, committed=_ok)
    with pytest.raises(rg.RegisterError, match="zdroj"):
        rg.append("orb-test", _pokus(0, source="nahoda"), reg, committed=_ok)
    assert rg.attempts("orb-test", reg) == []


def test_rozpocet_300_konfiguracii(reg, monkeypatch):
    monkeypatch.setattr(rg, "BUDGET", 3)
    for i in range(3):
        rg.append("orb-test", _pokus(i), reg, committed=_ok)
    rg.append("orb-test", _pokus(0, timerange="20210101-20220101"), reg, committed=_ok)   # tá istá konfigurácia
    rg.append("orb-test", _pokus(9, source="wf"), reg, committed=_ok)                     # WF sa do 300 neráta
    with pytest.raises(rg.RegisterError, match="rozpočet"):
        rg.append("orb-test", _pokus(3), reg, committed=_ok)
    st = rg.status("orb-test", reg)
    assert st["budget_used"] == 3 and st["N"] == 3 and st["attempts"] == 5


def test_najviac_5_volnych_parametrov(reg):
    params = {}
    rg.append("orb-test", _pokus(0, params={}), reg, committed=_ok)       # východisko: všetko default
    for i, name in enumerate(["a", "b", "c", "d", "e"]):
        params = {**params, name: i}
        rg.append("orb-test", _pokus(0, params=dict(params)), reg, committed=_ok)
    # entryType je v hlavičke pevný -> nerátá sa
    rg.append("orb-test", _pokus(0, params={**params, "entryType": "Limit"}), reg, committed=_ok)
    with pytest.raises(rg.RegisterError, match="voľných parametrov"):
        rg.append("orb-test", _pokus(0, params={**params, "f": 1}), reg, committed=_ok)
    with pytest.raises(rg.RegisterError, match="voľných parametrov"):          # TF je tiež parameter
        rg.append("orb-test", _pokus(0, params=dict(params), tf="5m"), reg, committed=_ok)


def test_strop_novych_hypotez_za_stvrtrok(reg, monkeypatch):
    monkeypatch.setattr(rg, "MAX_NEW_PER_QUARTER", 1)
    (reg / "druha.md").write_text(HLAVICKA, encoding="utf-8")
    t = datetime(2026, 12, 1, tzinfo=timezone.utc)
    rg.append("orb-test", _pokus(0), reg, committed=_ok, now=t)
    with pytest.raises(rg.RegisterError, match="nových hypotéz"):
        rg.append("druha", _pokus(0), reg, committed=_ok, now=t)
    rg.append("druha", _pokus(0), reg, committed=_ok, now=datetime(2027, 1, 2, tzinfo=timezone.utc))


def test_n_a_n_eff():
    rast = [{"month": f"2020-{m:02d}", "pnl": float(m)} for m in range(1, 13)]
    sum_ = [{"month": f"2020-{m:02d}", "pnl": (-1) ** m * 5.0} for m in range(1, 13)]
    rows = [{"source": "grid", "key": "x", "params": {"a": i}, "monthly": rast} for i in range(10)]
    rows += [{"source": "grid", "key": "x", "params": {"b": 1}, "monthly": sum_},
             {"source": "wf", "key": "x", "params": {"c": 1}},
             {"source": "legacy", "n": 40}]
    assert rg.n_trials(rows) == 11 + 40                  # WF nie, legacy odhadom
    assert rg.n_eff(rows) == 2                           # 10 rovnakých kriviek = 1 zhluk, + šum; podlaha 51/50 → 2
    assert rg.n_eff([{"source": "legacy", "n": 500}]) == 10


def test_mesacny_pnl_a_pokus_z_behu():
    trades = [{"close_date": "2020-01-05T10:00:00+00:00", "profit_abs": 10},
              {"close_date": "2020-01-20T10:00:00+00:00", "profit_abs": -4},
              {"close_date": "2020-03-01T10:00:00+00:00", "profit_abs": 7}]
    assert rg.monthly_pnl(trades) == [{"month": "2020-01", "pnl": 6.0}, {"month": "2020-03", "pnl": 7.0}]
    rec = {"id": "r1", "settings": {"strategy": "orb", "pair": "MNQ/USD", "timeframe": "3m",
                                    "timerange": "20200101-20210101"},
           "params": {"rr": 2}, "result": {"profit_factor": 1.3, "trades": 3}}
    row = rg.attempt_of_run(rec, trades)
    assert (row["market"], row["pf"], row["trades"], row["source"]) == ("MNQ", 1.3, 3, "manual")


# -- trezory -------------------------------------------------------------------- #

def _k0(reg, market="MNQ", k=160):
    data = rg.load_vaults(reg)
    data.setdefault("markets", {}).setdefault(market, {}).setdefault("k0", {})["B"] = {"k": k}
    rg.save_vaults(data, reg)


def test_trezor_sa_otvara_raz_a_k_rastie(reg):
    kw = {"committed": _ok, "k0_committed": _ok}
    with pytest.raises(rg.RegisterError, match="počiatočné k nie je spočítané"):
        rg.open_vault("orb-test", "MNQ", "B", ["orb"], reg, **kw)
    _k0(reg)
    with pytest.raises(rg.RegisterError, match="nie je commitnuté"):
        rg.open_vault("orb-test", "MNQ", "B", ["orb"], reg, committed=_ok, k0_committed=_nie)
    r = rg.open_vault("orb-test", "MNQ", "B", ["orb", "orbnet"], reg, **kw)
    assert r["k"] == 162 and r["t_req"] == pytest.approx(rg.t_req(162)) and r["regime_measured"]
    assert r["period"] == ["2022-10-01", "2025-09-03"]
    with pytest.raises(rg.RegisterError, match="už trezor"):
        rg.open_vault("orb-test", "MNQ", "B", ["orb"], reg, **kw)
    (reg / "druha.md").write_text(HLAVICKA, encoding="utf-8")
    assert rg.open_vault("druha", "MNQ", "B", ["x"], reg, **kw)["k"] == 163
    assert rg.k_of("MNQ", "B", rg.load_vaults(reg)) == 163
    with pytest.raises(rg.RegisterError, match="c_from"):
        rg.open_vault("orb-test", "MNQ", "C", ["orb"], reg, **kw)
    _k0(reg, "MGC")
    with pytest.raises(rg.RegisterError, match="nie je v hlavičke"):
        rg.open_vault("orb-test", "MGC", "B", ["orb"], reg, **kw)
    with pytest.raises(rg.RegisterError, match="commitnutá"):
        rg.open_vault("orb-test", "ES", "B", ["orb"], reg, committed=_nie, k0_committed=_ok)
    assert rg.vault_timerange("MNQ", "B", rg.load_vaults(reg)) == "20221001-20250904"


def test_walk_forward_raz_na_hypotezu(reg):
    rg.lock_wf("orb-test", reg)
    with pytest.raises(rg.RegisterError, match="walk-forward už bežal"):
        rg.lock_wf("orb-test", reg)
    assert rg.status("orb-test", reg)["wf"]


def test_pociatocne_k_z_historie_behov():
    behy = [{"strategy": "a", "pair": "ES/USD", "timerange": "20120101-20130101"},
            {"strategy": "b", "pair": "ES/USD", "timerange": "20100701-20150101"},
            {"strategy": "c", "pair": "ES/USD", "timerange": "20200101-20210101"},       # L, nie trezor
            {"strategy": "z", "pair": "MNQ/USD", "timerange": "20221001-20231001"},
            {"strategy": "q", "pair": "NAS100/USD", "timerange": "20221001-20231001"}]
    k = rg.initial_k(settings=behy, registry_keys=["a", "x", "y"])
    assert k["ES"]["k"] == rg.TRIEDENIE_FAMILIES and k["ES"]["keys"] == ["a", "b"]    # triedenie: najmenej 11 rodín
    # trezor MNQ leží v referenčných oknách -> všetky kľúče registra + nájdené + štúdie
    assert k["MNQ"]["keys"] == ["a", "q", "x", "y", "z"]                              # NAS100 = trezor MNQ
    assert k["MNQ"]["k"] == 5 + len(k["MNQ"]["studies"]) and "NASDAQ-STUDIUM" in k["MNQ"]["studies"]


# -- obyčajný beh, pozretie, udalosti, hlavička (32_A A3b, A5, A8, A16; 34_A A5, A11, A12) -------------------- #

def test_obycajny_beh_na_trezor_alebo_rok_a_bez_peek_odmietnuty(reg):
    assert rg.guard_run("20200101-20210101", "MNQ/USD", root=reg) is None             # L
    assert rg.guard_run("20221001-20231001", "AAPL/USD", root=reg) is None            # trh mimo §1
    for tr, pair in (("20221001-20231001", "MNQ/USD"), ("20250904-20260904", "ES/USD"),
                     ("20230101-20240101", "NAS100/USD")):
        with pytest.raises(rg.RegisterError, match="--peek"):
            rg.guard_run(tr, pair, root=reg)
    _k0(reg)
    k_pred = rg.k_of("MNQ", "B", rg.load_vaults(reg))
    burn = rg.guard_run("20221001-20231001", "NAS100/USD", peek=True, keys=["orb", "orbnet"], root=reg)
    assert burn["zones"] == ["B"]
    assert rg.k_of("MNQ", "B", rg.load_vaults(reg)) == k_pred + 2                     # spálenie zvýši k
    rg.guard_run("20250904-20260904", "MNQ/USD", peek=True, keys=["orb"], root=reg)  # rok A: zápis, k B nie
    assert rg.k_of("MNQ", "B", rg.load_vaults(reg)) == k_pred + 2
    with pytest.raises(rg.RegisterError, match="neotvorila"):
        rg.guard_run("20221001-20250904", "MNQ/USD", hypothesis="orb-test", vault="B", root=reg)


def test_rok_a_z_behu_raz_a_nemenny(reg):
    rec = {"id": "r1", "settings": {"timerange": rg.year_a_timerange(), "pair": "MNQ/USD", "strategy": "orb"}}
    tr = [{"profit_abs": 3}, {"profit_abs": -2}]
    with pytest.raises(rg.RegisterError, match="year_a_run"):                       # beh mimo otvorenia roka A
        rg.record_year_a("orb-test", rec, tr, reg)
    cid = rg.config_of("orb", "MNQ/USD", None, None)
    rg.append_event("orb-test", "year_a_run", {"run": "r1", "config_id": cid}, reg)
    r = rg.record_year_a("orb-test", rec, tr, reg)
    assert r["pf"] == pytest.approx(1.5) and r["trades"] == 2
    assert rg.record_year_a("orb-test", rec, tr, reg)["time"] == r["time"]           # idempotentne
    rg.append_event("orb-test", "year_a_run", {"run": "r2", "config_id": cid}, reg)
    with pytest.raises(rg.RegisterError, match="neprepisuje"):
        rg.record_year_a("orb-test", {**rec, "id": "r2"}, [{"profit_abs": -1}], reg)
    with pytest.raises(rg.RegisterError, match="nie je na roku A"):
        rg.record_year_a("orb-test", {"id": "x", "settings": {"timerange": "20240101-20250101"}}, tr, reg)
    assert rg.attempts("orb-test", reg) == []                                         # udalosti nie sú pokusy


def test_8c_len_na_l_ineho_trhu_a_bodove_prahy(reg):
    ok = {"id": "e1", "settings": {"pair": "ES/USD", "timerange": "20160101-20170101"},
          "params": {"slPoints": 10, "rr": 2}}
    r = rg.record_other_market("orb-test", ok, [{"profit_abs": 2}, {"profit_abs": -1}], home="MNQ", root=reg)
    assert r["related"] and r["points"] == ["slPoints"]
    with pytest.raises(rg.RegisterError, match="mimo L"):
        rg.record_other_market("orb-test", {**ok, "settings": {"pair": "ES/USD", "timerange": "20120101-20130101"}},
                               [], home="MNQ", root=reg)
    eth = {"id": "e2", "settings": {"pair": "ETH/USDT:USDT", "timerange": "20200101-20210101"}, "params": {}}
    assert rg.record_other_market("orb-test", eth, [{"profit_abs": 1}], home="BTC", root=reg)["related"]


def test_mesacny_rad_konfiguracie_zo_vsetkych_riadkov():
    rows = []
    for i, rok in enumerate((2019, 2020, 2021)):                      # tá istá konfigurácia po rokoch L
        rows.append({"source": "grid", "key": "x", "params": {"a": 1}, "timerange": f"{rok}0101-{rok + 1}0101",
                     "monthly": [{"month": f"{rok}-{m:02d}", "pnl": float(m + i)} for m in range(1, 13)]})
    by = rg.monthly_by_config(rows)
    assert len(by) == 1 and len(next(iter(by.values()))) == 36
    # prekryv okien: mesiac sa ráta raz — z riadku, ktorý z neho pokrýva viac dní (41_C3 C3-14)
    rows.append({"source": "grid", "key": "x", "params": {"a": 1}, "timerange": "20190129-20190201",
                 "monthly": [{"month": "2019-01", "pnl": 999.0}]})
    assert rg.monthly_by_config(rows)[rg.config_id(rows[0])]["2019-01"] == 1.0
    okraj = [{"source": "grid", "key": "y", "params": {}, "timerange": "20231001-20241001",
              "monthly": [{"month": "2024-09", "pnl": 3.0}]},                         # celý september
             {"source": "grid", "key": "y", "params": {}, "timerange": "20240927-20250904",
              "monthly": [{"month": "2024-09", "pnl": 50.0}]}]                         # 4 dni
    assert rg.monthly_by_config(okraj)[rg.config_id(okraj[0])]["2024-09"] == 3.0
    okraj[0]["timerange"] = "20231001-20240904"                                         # 3 dni proti 4 dňom
    assert rg.monthly_by_config(okraj)[rg.config_id(okraj[0])]["2024-09"] == 50.0
    assert rg.full_months([{"2020-01": 1.0, "2020-04": 2.0}]) == ["2020-01", "2020-02", "2020-03", "2020-04"]


def test_hlavicka_bonus_vynimka_hranice_a_rezim(reg):
    f = rg.header_flags("orb-test", reg)
    assert f["regime"]["MNQ"]["other"] and not f["economic"] and not f["few_trades"]
    text = HLAVICKA.replace("podľa SMERNICE V2 krok 7–8", "`pbo_max` = 0.10, `vault_pf_min` = 1.0") + \
        "\n## Bonus za ekonomický dôvod\nVonkajší zdroj X (2015), publikovaný pred prvým pohľadom.\n" \
        "\n## Výnimka\nMenej než 75 obchodov za rok (správy).\n"
    (reg / "orb-test.md").write_text(text, encoding="utf-8")
    f = rg.header_flags("orb-test", reg)
    assert f["economic"] and f["few_trades"]
    assert f["limits"] == {"pbo_max": 0.10}                                          # zmiernenie (1.0 < 1,10) sa ignoruje


def test_otvorenie_trezoru_nesie_podmienky_a_kontroluje_head(reg):
    _k0(reg)
    kw = {"committed": _ok, "k0_committed": _ok}
    head = {"markets": {"MNQ": {"opened": [{"hypothesis": "orb-test", "vault": "B"}]}}}
    with pytest.raises(rg.RegisterError, match="už trezor"):                       # zámok je v commitnutom HEAD
        rg.open_vault("orb-test", "MNQ", "B", ["orb"], reg, head_vaults=lambda *_: head, **kw)
    r = rg.open_vault("orb-test", "MNQ", "B", ["orb"], reg, head_vaults=lambda *_: None, **kw)
    o = rg.opening("orb-test", "MNQ", "B", reg)
    assert o["timerange"] == r["timerange"] == "20221001-20250904"
    assert o["regime_measured"] and o["regime_other"] and o["economic"] is False


def test_meranie_ineho_rezimu():
    import numpy as np
    import pandas as pd

    idx = pd.date_range("2019-05-05", "2025-09-03", freq="D", tz="UTC")
    close = pd.Series(100.0, index=idx)
    rng = np.random.default_rng(1)
    spread = pd.Series(1.0 + 0.05 * rng.standard_normal(len(idx)), index=idx).abs()
    spread[(idx >= "2023-01-01") & (idx < "2023-04-01")] = 5.0       # štvrťrok trezoru s vysokým ATR
    df = pd.DataFrame({"high": close + spread / 2, "low": close - spread / 2, "close": close})
    r = rg.measure_regime("MNQ", df)
    assert r["other"] and "2023Q1" in r["quarters_outside"] and not r["drop"]
    assert rg.regime_line(r).startswith("- režim MNQ: iný")
    df2 = pd.DataFrame({"high": close + 0.5, "low": close - 0.5, "close": close})
    assert not rg.measure_regime("MNQ", df2)["other"]


def test_legacy_all_zo_stavovych_suborov(tmp_path, monkeypatch):
    import json

    st = tmp_path / "state"
    st.mkdir()
    (st / "gl_state.json").write_text(json.dumps({"orb": {"combos": 100, "seen": [1, 2]}, "tks": {"seen": [1, 2, 3]}}))
    (st / "hyper_state.json").write_text(json.dumps({"trials": {"orb": 40}}))
    (st / "wr_state.json").write_text(json.dumps({"tks": {"trials": 7}}))
    (st / "rr_state.json").write_text(json.dumps({"1@0.6": {"done": 5}, "2@0.7": {"done": 6}}))
    c = rg.legacy_counts(st)
    assert c["orb"] == {"gl_state": 100, "hyper_state": 40} and c["tks"] == {"gl_state": 3, "glwr": 7}
    assert c["ibsentry"] == {"glrr": 11}
    monkeypatch.setattr(rg, "history_n", lambda keys, *a, **k: {k_: 1 for k_ in keys})
    reg_dir = tmp_path / "reg"
    rows = rg.legacy_all(st, keys=["orb"], write=True, root=reg_dir)
    assert len(rows) == 1 and rows[0]["hypothesis"] == "legacy-orb" and rows[0]["n"] >= 140
    assert rg.legacy_all(st, keys=["orb"], write=True, root=reg_dir)[0].get("written") is None   # raz



def test_token_otvorenia_trezoru_a_roka_a_raz_a_s_tou_istou_konfiguraciou(reg):
    """41_C3 C3-19: po otvorení trezoru prejde len jeden beh — s tokenom a konfiguráciou otvorenia; zapíše sa
    `vault_run`. Druhý beh (aj s inými parametrami) sa odmietne. Rok A to isté."""
    _k0(reg)
    kw = {"committed": _ok, "k0_committed": _ok, "head_vaults": lambda *_: None}
    ca = rg.config_of("orb", "MNQ/USD", "3m", {"rrRatio": 1.0})
    cb = rg.config_of("orb", "MNQ/USD", "3m", {"rrRatio": 2.0})
    o = rg.open_vault("orb-test", "MNQ", "B", ["orb"], reg, config_id=ca, **kw)
    tr = o["timerange"]
    info = {"hypothesis": "orb-test", "vault": "B", "run_token": o["run_token"]}
    with pytest.raises(rg.RegisterError, match="tokenu"):
        rg.check_run_request(tr, "MNQ/USD", {**info, "run_token": "zly"}, root=reg, config=ca)
    with pytest.raises(rg.RegisterError, match="konfigurácia"):
        rg.check_run_request(tr, "MNQ/USD", info, root=reg, config=cb)
    rg.check_run_request(tr, "MNQ/USD", info, root=reg, config=ca, consume=True, run_id="20261201-120000-aaaaaa")
    ev = rg.events("orb-test", "vault_run", reg)
    assert ev[-1]["run"] == "20261201-120000-aaaaaa" and ev[-1]["config_id"] == ca
    for c in (ca, cb):                                                                  # druhý beh -> odmietnutý
        with pytest.raises(rg.RegisterError, match="už bežal"):
            rg.check_run_request(tr, "MNQ/USD", info, root=reg, config=c, consume=True, run_id="x")
    # rok A: raz na hypotézu, token, druhý beh odmietnutý
    monkey = rg.require_header
    try:
        rg.require_header = lambda h, root=None, committed=None: None                  # type: ignore[assignment]
        y = rg.open_year_a("orb-test", ca, reg, committed=_ok)
        with pytest.raises(rg.RegisterError, match="raz"):
            rg.open_year_a("orb-test", ca, reg, committed=_ok)
        yi = {"hypothesis": "orb-test", "year_a": True, "run_token": y["run_token"]}
        rg.check_run_request(rg.year_a_timerange(), "MNQ/USD", yi, root=reg, config=ca, consume=True, run_id="r-a")
        assert rg.events("orb-test", "year_a_run", reg)[-1]["run"] == "r-a"
        with pytest.raises(rg.RegisterError, match="už bežal"):
            rg.check_run_request(rg.year_a_timerange(), "MNQ/USD", yi, root=reg, config=ca, consume=True, run_id="r-b")
    finally:
        rg.require_header = monkey
