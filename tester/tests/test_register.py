"""Register pokusov, rozpočet, trezory a zámky (`tester.register`, SMERNICA V2 §1–2, zadanie U6 a U7)."""

from __future__ import annotations

import json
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


def test_strop_novych_hypotez_zruseny(reg):
    """§15 (6. 12. 2026): strop 10 nových hypotéz za štvrťrok na trezor sa nevymáha, ostáva len informácia."""
    assert rg.MAX_NEW_PER_QUARTER is None
    t = datetime(2026, 12, 1, tzinfo=timezone.utc)
    for i in range(12):
        (reg / f"h{i}.md").write_text(HLAVICKA, encoding="utf-8")
        rg.append(f"h{i}", _pokus(0), reg, committed=_ok, now=t)
    m = rg.attempts("h0", reg)[0]["market"]
    assert len(rg.new_in_quarter(m, "2026Q4", reg)) == 12


def test_nova_hypoteza_legacy_rodiny_bezna_cesta(reg):
    """§15: nová hypotéza s kľúčom legacy rodiny (bez „## Krok 10“) ide bežnou cestou — hľadanie aj robust/step1."""
    (reg / "mnq-noa.md").write_text(HLAVICKA, encoding="utf-8")
    assert rg.header_krok10("mnq-noa", reg) is None
    rg.check_krok10("mnq-noa", config="abc", source="hyperopt", root=reg)
    rg.append("mnq-noa", {**_pokus(0), "source": "hyperopt", "key": "noa"}, reg, committed=_ok)
    rg.append_event("mnq-noa", "step1", {"config_id": "abc", "key": "noa"}, reg)


def test_n_rodiny_z_hlavicky_len_informacia(reg):
    """§15 (104_A bod 1): N rodiny z „## Štúdie a výskumy“ (legacy-*.jsonl + pokusy príbuzných hypotéz) je
    informačné pole `N_family` / `N_total`; `N` hypotézy, `legacy` ani stav nemení."""
    text = HLAVICKA.replace("## Štúdie a výskumy\nžiadne", "## Štúdie a výskumy\nžiadne\n"
                            "- N rodiny (§15): `legacy-noa`, `legacy-sigma`\n- Príbuzné hypotézy (§15): `mnq-orb`", 1)
    assert "N rodiny (§15)" in text
    (reg / "mnq-noa.md").write_text(text, encoding="utf-8")
    (reg / "legacy-noa.jsonl").write_text(json.dumps({"source": "legacy", "n": 100}) + "\n", encoding="utf-8")
    (reg / "legacy-sigma.jsonl").write_text(json.dumps({"source": "legacy", "n": 20}) + "\n", encoding="utf-8")
    (reg / "mnq-orb.jsonl").write_text("".join(json.dumps({"source": "grid", "key": "orb", "params": {"a": i}}) + "\n"
                                               for i in range(3)), encoding="utf-8")
    fam = rg.family_n("mnq-noa", reg)
    assert fam["n"] == 123 and fam["parts"] == {"legacy-noa": 100, "legacy-sigma": 20, "mnq-orb": 3}
    rg.append("mnq-noa", {**_pokus(0), "source": "hyperopt", "key": "noa"}, reg, committed=_ok)
    ctx = rg.context("mnq-noa", reg)
    assert ctx["N"] == 1 and ctx["N_family"] == 123 and ctx["N_total"] == 124 and ctx["legacy"] is False
    assert rg.family_n("mnq-orb", reg)["n"] == 0             # bez hlavičky nič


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
    # §13 bod 2: prah z BHY (bez k_eff platí k), prísnejší ako Bonferroni pri tom istom k
    from tester.smernica import rules
    assert r["k"] == 162 and r["t_req"] == pytest.approx(rules.bhy_t_req(162)["t_req"]) and r["regime_measured"]
    assert r["t_req"] > rg.t_req(162) and r["t_req_info"]["method"] == "BHY"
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
    rg.lock_wf("orb-test", reg)          # WF spadol pred výpočtom (bez wf_result) — zámok sa smie vziať znova
    rg.append_event("orb-test", "wf_result", {"gates": {"passed": True}}, reg)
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
    ok = {"id": "e1", "settings": {"pair": "MYM/USD", "timerange": "20200101-20210101"},
          "params": {"slPoints": 10, "rr": 2}}
    r = rg.record_other_market("orb-test", ok, [{"profit_abs": 2}, {"profit_abs": -1}], home="MNQ", root=reg)
    assert r["related"] and r["points"] == ["slPoints"]
    with pytest.raises(rg.RegisterError, match="mimo L"):
        rg.record_other_market("orb-test", {**ok, "settings": {"pair": "MYM/USD", "timerange": "20230101-20240101"}},
                               [], home="MNQ", root=reg)
    es = {"id": "e3", "settings": {"pair": "ES/USD", "timerange": "20160101-20170101"}, "params": {}}
    with pytest.raises(rg.RegisterError, match="je v hlavičke"):                 # 54_A I1: ES je trh hypotézy
        rg.record_other_market("orb-test", es, [], home="MNQ", root=reg)
    with pytest.raises(rg.RegisterError, match="inom trhu"):                     # 54_A I3: malé písmená
        rg.record_other_market("orb-test", {**ok, "settings": {"pair": "MNQ/USD", "timerange": "20200101-20210101"}},
                               [], home="mnq", root=reg)
    with pytest.raises(rg.RegisterError, match="nemá hlavičku"):                 # 54_A I4
        rg.record_other_market("ziadna", ok, [], home="MNQ", root=reg)
    (reg / "cfd-test.md").write_text(HLAVICKA.replace("`orb-test`", "`cfd-test`").replace("## Trhy\nMNQ, ES",
                                                                                         "## Trhy\nNAS100"), encoding="utf-8")
    assert rg.header_market_set("cfd-test", reg) == {"MNQ"}                      # 54_A I2: CFD = trh podkladu
    with pytest.raises(rg.RegisterError, match="inom trhu"):
        rg.check_other_market("cfd-test", "NAS100/USD", "NAS100", reg)
    rg.check_other_market("cfd-test", "MYM/USD", "NAS100", reg)
    (reg / "mix-test.md").write_text(HLAVICKA.replace("`orb-test`", "`mix-test`").replace("## Trhy\nMNQ, ES",
                                                                                         "## Trhy\nMNQ, US500.cash, BTC"), encoding="utf-8")
    assert rg.header_market_set("mix-test", reg) == {"MNQ", "ES", "BTC"}        # 56_C J1: §1 aj CFD naraz
    for trhy, chcem in (("MNQ, DJ30", {"MNQ", "MYM"}), ("MNQ, US500", {"MNQ", "ES"}), ("MNQ, us500.cash", {"MNQ", "ES"}),
                        ("MNQ, SPX500", {"MNQ", "ES"}), ("MNQ, XAU/USD", {"MNQ", "MGC"}),
                        ("MNQ, EUR/USD", {"MNQ", "6E"}), ("US30.cash", {"MYM"}), ("BTC, ETH/USDT", {"BTC"}),
                        ("MNQ a DJ30.", {"MNQ", "MYM"}), ("MNQ, US500.cash.", {"MNQ", "ES"}),      # 60_C L1
                        ("MNQ, XAU.", {"MNQ", "MGC"}), ("MNQ, MES", {"MNQ", "ES"}),              # L3
                        ("MNQ (európsky čas, gc nie)", {"MNQ"}), ("dj30", {"MYM"})):                                  # L2
        (reg / "k1-test.md").write_text(HLAVICKA.replace("`orb-test`", "`k1-test`").replace("## Trhy\nMNQ, ES",
                                                                                           f"## Trhy\n{trhy}"), encoding="utf-8")
        assert rg.header_market_set("k1-test", reg) == chcem, trhy               # 58_C K1: všetky náhradné symboly
    (reg / "k1-test.md").write_text(HLAVICKA.replace("`orb-test`", "`k1-test`").replace("## Trhy\nMNQ, ES",
                                                                                       "## Trhy\nMNQ, DJ30"), encoding="utf-8")
    with pytest.raises(rg.RegisterError, match="je v hlavičke"):
        rg.check_other_market("k1-test", "MYM/USD", "MNQ", reg)
    with pytest.raises(rg.RegisterError, match="je v hlavičke"):
        rg.check_other_market("mix-test", "ES/USD", "MNQ", reg)
    with pytest.raises(rg.RegisterError, match="je v hlavičke"):                # 56_C J5: ETH = L BTC z hlavičky
        rg.check_other_market("mix-test", "ETH/USDT:USDT", "MNQ", reg)
    rg.check_other_market("mix-test", "ETH/USDT:USDT", "BTC", reg)
    rg.check_other_market("orb-test", "ETH/USDT:USDT", "MNQ", reg)               # BTC mimo hlavičky: iný typ trhu
    st = HLAVICKA.replace("`orb-test`", "`std-test`").replace("## Trhy\nMNQ, ES", "## Trhy\nNAS100")
    (reg / "std-test.md").write_text(st.replace("## Štúdie a výskumy\nžiadne", "## Štúdie a výskumy\nNASDAQ-STUDIUM"),
                                     encoding="utf-8")
    assert rg.header_flags("std-test", reg)["studies_vault"] == {"MNQ": ["NASDAQ-STUDIUM"]}   # 56_C J2
    assert rg.norm_market("nas100") == "MNQ" and rg.norm_market("US500.cash") == "ES"
    eth = {"id": "e2", "settings": {"pair": "ETH/USDT:USDT", "timerange": "20200101-20210101"}, "params": {}}
    with pytest.raises(rg.RegisterError, match="nie je v hlavičke"):              # 53_C H1: BTC nie je trh hypotézy
        rg.record_other_market("orb-test", eth, [{"profit_abs": 1}], home="BTC", root=reg)
    (reg / "orb-btc.md").write_text(HLAVICKA.replace("`orb-test`", "`orb-btc`").replace("## Trhy\nMNQ, ES", "## Trhy\nBTC"),
                                    encoding="utf-8")
    assert rg.record_other_market("orb-btc", eth, [{"profit_abs": 1}], home="BTC", root=reg)["related"]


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
    assert not f["no_delay"]
    (reg / "orb-test.md").write_text(HLAVICKA + "\n## Výnimka z odolnosti\nVstup o sviečku neskôr (súhlas používateľa).\n",
                                     encoding="utf-8")
    f = rg.header_flags("orb-test", reg)
    assert f["no_delay"] and not f["few_trades"]                                     # iná časť než „## Výnimka“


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


PUBLIKOVANA = HLAVICKA.replace("`orb-test`", "`pub-test`").replace("## Trhy\nMNQ, ES", "## Trhy\nMNQ") + """
## Publikovaná hypotéza
Test T6 (§7): `published_timerange` = 20240601-20260904, `published_n` = 3, `published_trades_min` = 30,
`published_pf_min` = 1,00 (miernejšie sa ignoruje)
"""


def _obchody(n: int, win: float, loss: float, every: int = 3) -> list[dict]:
    """Obchody s R (riziko 10 b × 2 $ = 20 $) rozložené po mesiacoch okna T6."""
    out = []
    for i in range(n):
        m = 6 + i % 27
        y, mo = 2024 + (m - 1) // 12, (m - 1) % 12 + 1
        p = win if i % every else loss
        out.append({"open_rate": 100.0, "initial_stop_loss_abs": 90.0, "amount": 1.0, "point_value": 2.0,
                    "profit_abs": p, "close_date": f"{y:04d}-{mo:02d}-15T15:00:00+00:00"})
    return out


@pytest.fixture
def pub(tmp_path):
    (tmp_path / "pub-test.md").write_text(PUBLIKOVANA, encoding="utf-8")
    return tmp_path


def test_publikovana_hlavicka_n_a_hranice(pub):
    p = rg.header_published("pub-test", pub)
    assert p["timerange"] == "20240601-20260904" and p["n"] == 3
    assert p["published_trades_min"] == 30 and p["published_pf_min"] == pytest.approx(1.10)   # zmiernenie ignorované
    assert rg.header_problems(PUBLIKOVANA) == []
    assert rg.header_flags("pub-test", pub)["few_trades"] is False and rg.header_flags("pub-test", pub)["published"]
    zle = PUBLIKOVANA.replace("`published_n` = 3", "`published_n` = 1")
    assert any("published_n" in x for x in rg.header_problems(zle))
    # N = 3 aj s jedným ručným pokusom, ďalšia konfigurácia ani mriežka sa nepripustí
    rg.append("pub-test", {"key": "noanet", "market": "MNQ", "tf": "5m", "params": {}, "source": "manual",
                           "timerange": "20190505-20221001"}, pub, committed=_ok)
    assert rg.status("pub-test", pub)["N"] == 3
    with pytest.raises(rg.RegisterError, match="jednu konfiguráciu"):
        rg.append("pub-test", {"key": "noanet", "market": "MNQ", "tf": "5m", "params": {"checkEvery": 15},
                               "source": "manual", "timerange": "20190505-20221001"}, pub, committed=_ok)
    with pytest.raises(rg.RegisterError, match="publikovaná"):
        rg.append("pub-test", {"key": "noanet", "market": "MNQ", "tf": "5m", "params": {}, "source": "grid",
                               "timerange": "20190505-20221001"}, pub, committed=_ok)


def test_publikovany_test_raz_token_spalenie_a_vysledok(pub):
    cid = rg.config_of("noanet", "MNQ/USD", "5m", {})
    data = rg.load_vaults(pub)
    data.setdefault("markets", {})["MNQ"] = {"k0": {"B": {"k": 164}}}
    rg.save_vaults(data, pub)
    with pytest.raises(rg.RegisterError, match="krok 3"):
        rg.open_published("pub-test", "MNQ", ["noanet"], cid, pub, committed=_ok, head_vaults=lambda *_: None)
    rg.append("pub-test", {"key": "noanet", "pair": "MNQ/USD", "tf": "5m", "params": {}, "source": "manual",
                           "timerange": "20190505-20221001"}, pub, committed=_ok)
    with pytest.raises(rg.RegisterError, match="jedinou konfiguráciou"):                # C2
        rg.open_published("pub-test", "MNQ", ["noanet"], rg.config_of("noanet", "MNQ/USD", "5m", {"volMult": 0.8}),
                          pub, committed=_ok, head_vaults=lambda *_: None)
    o = rg.open_published("pub-test", "MNQ", ["noanet"], cid, pub, committed=_ok, head_vaults=lambda *_: None)
    assert o["timerange"] == "20240601-20260904" and o["zones"] == ["B", "A"] and o["k"] == 165   # spálenie B +1
    with pytest.raises(rg.RegisterError, match="raz"):
        rg.open_published("pub-test", "MNQ", ["noanet"], cid, pub, committed=_ok, head_vaults=lambda *_: None)
    with pytest.raises(rg.RegisterError, match="publikovaná"):                       # rok A sa po T6 nepúšťa
        rg.open_year_a("pub-test", cid, pub, committed=_ok)
    with pytest.raises(rg.RegisterError, match="publikovaná"):                       # trezor B tiež nie
        rg.open_vault("pub-test", "MNQ", "B", ["noanet"], pub, config_id=cid, committed=_ok,
                      k0_committed=_ok, head_vaults=lambda *_: None)
    info = {"hypothesis": "pub-test", "published": True, "run_token": o["run_token"]}
    with pytest.raises(rg.RegisterError, match="nie MNQ"):                            # iné okno
        rg.check_run_request("20240601-20250101", "MNQ/USD", info, root=pub, config=cid)
    with pytest.raises(rg.RegisterError, match="lokálne"):                            # hub nie
        rg.check_run_request(o["timerange"], "MNQ/USD", info, root=pub, config=cid, local_peeks=False)
    with pytest.raises(rg.RegisterError, match="konfigurácia"):
        rg.check_run_request(o["timerange"], "MNQ/USD", info, root=pub, config="iny")
    with pytest.raises(rg.RegisterError, match="commitnutý"):                        # D3: bez commitu zámku nie
        rg.check_run_request(o["timerange"], "MNQ/USD", info, root=pub, config=cid, consume=True, run_id="t6")
    rg.check_run_request(o["timerange"], "MNQ/USD", info, root=pub, config=cid, consume=True, run_id="t6",
                         lock_committed=_ok)
    with pytest.raises(rg.RegisterError, match="už bežal"):
        rg.check_run_request(o["timerange"], "MNQ/USD", info, root=pub, config=cid, consume=True, run_id="t6b",
                             lock_committed=_ok)
    rec = {"id": "t6", "settings": {"timerange": o["timerange"], "pair": "MNQ/USD", "strategy": "noanet",
                                    "timeframe": "5m", "fill": "v2"}, "params": {}}
    with pytest.raises(rg.RegisterError, match="published_run"):
        rg.record_published("pub-test", {**rec, "id": "iny"}, _obchody(60, 30, -20), pub)
    r = rg.record_published("pub-test", rec, _obchody(60, 30, -20), pub)          # PF 3, t vysoké -> prešiel
    assert r["passed"] and r["pf"] == pytest.approx(3.0) and r["trades"] == 60 and r["months"] == 28
    with pytest.raises(rg.RegisterError, match="neprepisuje"):
        rg.record_published("pub-test", rec, _obchody(60, 10, -20), pub)
    assert len(rg.attempts("pub-test", pub)) == 1                                   # len krok 3; udalosti nie sú pokusy


def test_publikovany_test_nesmie_na_trezor_c(pub):
    (pub / "pub-test.md").write_text(PUBLIKOVANA.replace("20240601-20260904", "20240601-20261101"), encoding="utf-8")
    rg.append("pub-test", {"key": "noanet", "pair": "MNQ/USD", "tf": "5m", "params": {}, "source": "manual",
                           "timerange": "20190505-20221001"}, pub, committed=_ok)
    with pytest.raises(rg.RegisterError, match="trezor C"):
        rg.open_published("pub-test", "MNQ", ["noanet"], rg.config_of("noanet", "MNQ/USD", "5m", {}), pub, committed=_ok, head_vaults=lambda *_: None)


def _krok3(root, hyp="pub-test"):
    rg.append(hyp, {"key": "noanet", "pair": "MNQ/USD", "tf": "5m", "params": {}, "source": "manual",
                    "timerange": "20190505-20221001"}, root, committed=_ok)


def test_publikovana_zdroje_peek_kopia_a_spadnuty_beh(pub):
    """44_C C3, C4, C10: legacy/štúdia odmietnuté, pozretie okna pred T6 a kópia hypotézy blokujú, beh bez v2 /
    spadnutý sa nezapíše."""
    for src in ("legacy", "study"):
        with pytest.raises(rg.RegisterError, match="nepripúšťa"):
            rg.append("pub-test", {"key": "noanet", "market": "MNQ", "source": src, "n": 10}, pub, committed=_ok)
    _krok3(pub)
    cid = rg.config_of("noanet", "MNQ/USD", "5m", {})
    kw = {"committed": _ok, "head_vaults": lambda *_: None}
    data = rg.load_vaults(pub)
    data.setdefault("markets", {})["MNQ"] = {"k0": {"B": {"k": 164}}, "peeks": [
        {"id": "p1", "date": "2026-11-30", "timerange": "20250101-20250201", "zones": ["B"], "keys": ["noa"]}]}
    rg.save_vaults(data, pub)
    with pytest.raises(rg.RegisterError, match="pozrel"):
        rg.open_published("pub-test", "MNQ", ["noanet"], cid, pub, **kw)
    data["markets"]["MNQ"]["peeks"] = []
    data["published"] = {"ina": {"market": "MNQ", "timerange": "20240601-20260904", "keys": ["noanet"], "config_id": cid}}
    rg.save_vaults(data, pub)
    with pytest.raises(rg.RegisterError, match="kópia"):
        rg.open_published("pub-test", "MNQ", ["noanet"], cid, pub, **kw)
    data["published"] = {}
    rg.save_vaults(data, pub)
    o = rg.open_published("pub-test", "MNQ", ["noanet"], cid, pub, **kw)
    rg.check_run_request(o["timerange"], "MNQ/USD", {"hypothesis": "pub-test", "published": True,
                                                    "run_token": o["run_token"]}, root=pub, config=cid, consume=True,
                         run_id="t6", lock_committed=_ok)
    rec = {"id": "t6", "status": "done", "settings": {"timerange": o["timerange"], "pair": "MNQ/USD",
                                                       "strategy": "noanet", "timeframe": "5m", "fill": "v2"}, "params": {}}
    for zly, vzor in (({"status": "failed"}, "nedobehol"), ({"settings": {**rec["settings"], "fill": "v1"}}, "fill v2"),
                      ({"settings": {**rec["settings"], "skip_roll": "off"}}, "skip-roll")):
        with pytest.raises(rg.RegisterError, match=vzor):
            rg.record_published("pub-test", {**rec, **zly}, _obchody(60, 30, -20), pub)
    assert rg.events("pub-test", "published_result", pub) == []
    r = rg.record_published("pub-test", rec, _obchody(60, 10, -25), pub)
    assert not r["passed"]
    # C1: neúspech T6 je ❌ aj keď posledná odolnosť patrí inej konfigurácii
    from tester import overfit
    rg.append_event("pub-test", "robust", {"config_id": rg.config_of("noanet", "MNQ/USD", "3m", {}), "pf": 1.3}, pub)
    assert overfit.status_of_register("pub-test", pub, record=False)["status"] == "❌"


def _vrat(root, snap):
    """„git checkout“ registra: vaults.json a .jsonl na uložený stav (denník v .git ostáva)."""
    for name in ("vaults.json", "orb-test.jsonl", "pub-test.jsonl"):
        f = root / name
        if name in snap:
            f.write_text(snap[name], encoding="utf-8")
        elif f.exists():
            f.unlink()


def _snap(root):
    return {f.name: f.read_text(encoding="utf-8") for f in root.iterdir()
            if f.name in ("vaults.json", "orb-test.jsonl", "pub-test.jsonl")}


def test_vrateny_register_trezor_ani_rok_a_neotvori_znova(reg):
    """47_B D2, 49_A F1: po behu trezoru B / roka A vrátený register (aj na stav **pred otvorením**) nepustí druhé
    otvorenie ani druhý beh — denník v spoločnom .git ich pozná; beh z denníka sa vráti do udalostí (F2)."""
    _k0(reg)
    kw = {"committed": _ok, "k0_committed": _ok, "head_vaults": lambda *_: None}
    ca = rg.config_of("orb", "MNQ/USD", "3m", {"rrRatio": 1.0})
    pred_otvorenim = _snap(reg)
    o = rg.open_vault("orb-test", "MNQ", "B", ["orb"], reg, config_id=ca, **kw)
    info = {"hypothesis": "orb-test", "vault": "B", "run_token": o["run_token"]}
    po_otvoreni = _snap(reg)
    rg.check_run_request(o["timerange"], "MNQ/USD", info, root=reg, config=ca, consume=True, run_id="r1")
    _vrat(reg, po_otvoreni)                                   # zámok bez run_token_used, .jsonl bez vault_run
    with pytest.raises(rg.RegisterError, match="lokálny denník"):
        rg.check_run_request(o["timerange"], "MNQ/USD", info, root=reg, config=ca, consume=True, run_id="r2")
    runs = rg.events("orb-test", "vault_run", reg)            # beh r1 je späť z denníka
    assert [r["run"] for r in runs] == ["r1"] and runs[0]["from_ledger"]
    assert [p["run"] for p in rg.context("orb-test", reg, config=ca)["pending_runs"]] == ["r1"]
    _vrat(reg, pred_otvorenim)                                # zámok úplne preč -> nový token by prešiel
    with pytest.raises(rg.RegisterError, match="otvorený"):
        rg.open_vault("orb-test", "MNQ", "B", ["orb"], reg, config_id=ca, **kw)
    # rok A: to isté
    monkey = rg.require_header
    try:
        rg.require_header = lambda h, root=None, committed=None: None                  # type: ignore[assignment]
        pred = _snap(reg)
        y = rg.open_year_a("orb-test", ca, reg, committed=_ok)
        yi = {"hypothesis": "orb-test", "year_a": True, "run_token": y["run_token"]}
        rg.check_run_request(rg.year_a_timerange(), "MNQ/USD", yi, root=reg, config=ca, consume=True, run_id="ra")
        _vrat(reg, pred)
        with pytest.raises(rg.RegisterError, match="rok A už bol na tomto klone otvorený"):
            rg.open_year_a("orb-test", ca, reg, committed=_ok)
        assert [r["run"] for r in rg.events("orb-test", "year_a_run", reg)] == ["ra"]
    finally:
        rg.require_header = monkey


def test_token_zo_vzdialenej_vetvy(reg):
    """47_B D2: iný klon bez denníka zastaví zámok s run_token_used vo vzdialenej vetve; bez upstreamu nič."""
    hore = {"markets": {"MNQ": {"opened": [{"run_token": "abc", "run_token_used": "2026-12-01T10:00:00+00:00",
                                            "run": "r1"}]}},
            "year_a": {"h": {"run_token": "ya", "run_token_used": None}}}
    assert rg.token_spent("abc", reg, upstream=lambda *_: hore)["where"] == "vzdialená vetva"
    assert rg.token_spent("ya", reg, upstream=lambda *_: hore) is None                 # nepoužitý
    assert rg.token_spent("abc", reg, upstream=lambda *_: None) is None
    assert rg.token_spent(None, reg) is None
    assert rg._upstream_vaults(reg) is None                   # register mimo repa -> bez vzdialenej vetvy
    from tradebot.core import paths
    assert rg._ledger_path(paths.REGISTER_DIR) == rg._ledger_path(None)    # 51_C G4: `--root` skutočného registra
    assert rg._ledger_path(reg) == reg.resolve() / ".ledger.jsonl"


def test_publikovany_vrateny_pred_commitom_neotvori_znova(pub):
    """49_A F1: `git reset` zámku T6 pred commitom (zámok preč) nepustí druhé otvorenie ani druhé spálenie;
    po behu a vrátení .jsonl ide výsledok zapísať z behu v denníku (F2) a stav kým nie je zapísaný je ⏳."""
    data = rg.load_vaults(pub)
    data.setdefault("markets", {})["MNQ"] = {"k0": {"B": {"k": 164}}}
    rg.save_vaults(data, pub)
    _krok3(pub)
    cid = rg.config_of("noanet", "MNQ/USD", "5m", {})
    pred = _snap(pub)
    o = rg.open_published("pub-test", "MNQ", ["noanet"], cid, pub, committed=_ok, head_vaults=lambda *_: None)
    po = _snap(pub)
    _vrat(pub, pred)
    with pytest.raises(rg.RegisterError, match="publikovaný test už bol na tomto klone otvorený"):
        rg.open_published("pub-test", "MNQ", ["noanet"], cid, pub, committed=_ok, head_vaults=lambda *_: None)
    _vrat(pub, po)
    info = {"hypothesis": "pub-test", "published": True, "run_token": o["run_token"]}
    with pytest.raises(rg.RegisterError, match="ručný beh"):                         # F7: zdroj pred behom
        rg.check_run_request(o["timerange"], "MNQ/USD", {**info, "source": "grid"}, root=pub, config=cid,
                             lock_committed=_ok)
    rg.check_run_request(o["timerange"], "MNQ/USD", info, root=pub, config=cid, consume=True, run_id="t6",
                         lock_committed=_ok)
    _vrat(pub, po)                                            # .jsonl bez published_run, zámok nepoužitý
    with pytest.raises(rg.RegisterError, match="už bežal"):
        rg.check_run_request(o["timerange"], "MNQ/USD", info, root=pub, config=cid, consume=True, run_id="t6b",
                             lock_committed=_ok)
    pend = rg.context("pub-test", pub)["pending_runs"]
    assert [p["run"] for p in pend] == ["t6"] and pend[0]["from_ledger"]
    rec = {"id": "t6", "settings": {"timerange": o["timerange"], "pair": "MNQ/USD", "strategy": "noanet",
                                    "timeframe": "5m", "fill": "v2"}, "params": {}}
    r = rg.record_published("pub-test", rec, _obchody(60, 10, -20), pub)          # PF 1,0 -> neprešiel, zapíše sa
    assert r["passed"] is False
    assert rg.context("pub-test", pub)["pending_runs"] == []


def test_publikovana_ina_konfiguracia_odmietnuta_pred_behom(pub, monkeypatch):
    """47_B D8, 49_A F6, F7: ručný beh inej konfigurácie publikovanej hypotézy na L sa odmietne pred behom,
    nie až pri zápise pokusu; zdroj hľadania tiež; 8c len na inom trhu a s parametrami domáceho trhu."""
    monkeypatch.setattr(rg, "require_header", lambda *a, **k: None)
    cid = rg.config_of("noanet", "MNQ/USD", "5m", {})
    ina = rg.config_of("noanet", "MNQ/USD", "5m", {"volMult": 0.8})
    info = {"hypothesis": "pub-test"}
    rg.check_run_request("20190505-20221001", "MNQ/USD", info, root=pub, config=ina)   # pred krokom 3 hocičo
    _krok3(pub)
    rg.check_run_request("20190505-20221001", "MNQ/USD", info, root=pub, config=cid)
    with pytest.raises(rg.RegisterError, match="jednu konfiguráciu"):
        rg.check_run_request("20190505-20221001", "MNQ/USD", info, root=pub, config=ina)
    with pytest.raises(rg.RegisterError, match="nepripúšťa"):
        rg.check_run_request("20190505-20221001", "MNQ/USD", {**info, "source": "grid"}, root=pub, config=cid)
    o8 = {**info, "other_market": "MNQ"}
    with pytest.raises(rg.RegisterError, match="inom trhu"):                         # 8c na domácom trhu
        rg.check_run_request("20190505-20221001", "MNQ/USD", o8, root=pub, config=ina, home_config=ina)
    with pytest.raises(rg.RegisterError, match="nie je v hlavičke"):             # 53_C H1: vymyslený domovský trh
        rg.check_run_request("20200101-20220101", "ETH/USDT:USDT", {"hypothesis": "pub-test", "other_market": "BTC"},
                             root=pub)
    es = rg.config_of("noanet", "ES/USD", "5m", {})
    rg.check_run_request("20150101-20210901", "ES/USD", o8, root=pub, config=es, home_config=cid)
    with pytest.raises(rg.RegisterError, match="domáceho trhu"):
        rg.check_run_request("20150101-20210901", "ES/USD", o8, root=pub, config=es,
                             home_config=rg.config_of("noanet", "MNQ", "5m", {"volMult": 0.8}))


def test_hub_posiela_konfiguraciu(monkeypatch, tmp_path):
    """49_A F5: hub overí beh s konfiguráciou z `params` (aj domácou pre 8c), nie bez nej."""
    from tester.hub.server import _period_check

    videl = {}
    monkeypatch.setattr(rg, "check_run_request", lambda *a, **k: videl.update(k))
    pay = {"params": {"volMult": 0.8}, "settings": {"timerange": "20190505-20221001", "pair": "MNQ/USD",
                                                    "strategy": "noanet", "timeframe": "5m",
                                                    "register_info": {"hypothesis": "pub-test"}}}
    _period_check("backtest", pay, "t", tmp_path)
    assert videl["config"] == rg.config_of("noanet", "MNQ/USD", "5m", {"volMult": 0.8}) and videl["home_config"] is None
    pay["settings"]["register_info"]["other_market"] = "ES"
    _period_check("backtest", pay, "t", tmp_path)
    assert videl["home_config"] == rg.config_of("noanet", "ES", "5m", {"volMult": 0.8})


def test_8c_eth_pre_btc_publikovanej_hypotezy(tmp_path, monkeypatch):
    """51_C G1, 53_C H2: 8c na ETH pre BTC hypotézu prejde (ETH nie je domáci trh) a pri publikovanej hypotéze ho
    viaže domáca konfigurácia (`home_config`) na jedinú konfiguráciu z kroku 3."""
    monkeypatch.setattr(rg, "require_header", lambda *a, **k: None)
    (tmp_path / "pub-btc.md").write_text(PUBLIKOVANA.replace("`pub-test`", "`pub-btc`")
                                         .replace("## Trhy\nMNQ", "## Trhy\nBTC"), encoding="utf-8")
    assert rg.header_markets("pub-btc", tmp_path) == ["BTC"]
    rg.append("pub-btc", {"key": "noanet", "pair": "BTC/USDT:USDT", "tf": "5m", "params": {}, "source": "manual",
                          "timerange": "20190908-20221001"}, tmp_path, committed=_ok)
    cid = rg.config_of("noanet", "BTC", "5m", {})
    eth = rg.config_of("noanet", "ETH/USDT:USDT", "5m", {})
    info = {"hypothesis": "pub-btc", "other_market": "BTC"}
    rg.check_run_request("20200101-20220101", "ETH/USDT:USDT", info, root=tmp_path, config=eth, home_config=cid)
    with pytest.raises(rg.RegisterError, match="domáceho trhu"):
        rg.check_run_request("20200101-20220101", "ETH/USDT:USDT", info, root=tmp_path, config=eth,
                             home_config=rg.config_of("noanet", "BTC", "5m", {"volMult": 0.8}))
    with pytest.raises(rg.RegisterError, match="inom trhu"):                    # BTC pár na BTC hypotéze nie je 8c
        rg.check_run_request("20200101-20220101", "BTC/USDT:USDT", info, root=tmp_path, config=cid, home_config=cid)


def test_family_root_pravidlo():
    """64_A A4: koreň = base_key, inak logic_of len pri trhovej kópii, inak kľúč; zmazané podľa DELETED_FAMILIES."""
    assert rg.family_root("noanet") == "noa"                  # base_key
    assert rg.family_root("noaes") == "noa"                   # logic_of + market
    assert rg.family_root("ibsentry") == "ibsentry"           # logic_of bez market = samostatná
    assert rg.family_root("vwaporb") == "vwaporb"
    assert rg.family_root("sdeur") == "sdeur"                 # market bez logic_of
    assert rg.family_root("spravy") == "spravy"
    assert rg.family_root("nyvaes") == "nyva"                 # koreň vypadol z registra
    assert rg.family_root("ibretmgc") == "ibret"              # zmazaná rodina
    assert rg.family_root("ibsninja") == "ibs"                # alias -> ibsnet -> ibs
    assert {"noaes", "noa"} <= rg._family(["noaes"]) and "ibs" not in rg._family(["ibsentry"])


def test_legacy_all_historia_raz_a_zmazane(tmp_path, monkeypatch):
    """64_A A3/A6: history_n jediným volaním (aj so zmazanými kľúčmi a aliasom), výsledok = volanie po rodinách."""
    import json

    st = tmp_path / "state"
    st.mkdir()
    (st / "gl_state.json").write_text(json.dumps({"noaes": {"combos": 10}, "ibretmgc": {"combos": 4}}))
    runs = tmp_path / "runs"
    for i, (k, p) in enumerate([("ibsninja", 1), ("ibsnet", 2), ("noa", 1), ("noaes", 1), ("ibretmym", 3)]):
        d = runs / f"r{i}"
        d.mkdir(parents=True)
        (d / "run.json").write_text(json.dumps({"settings": {"strategy": k, "pair": "X", "timeframe": "5m"},
                                                "params": {"p": p}}))
    monkeypatch.setattr(rg, "RUNS_DIR", runs)
    monkeypatch.setattr(rg, "ARCHIVE_DIR", tmp_path / "nic")
    calls = []
    orig = rg.history_n
    monkeypatch.setattr(rg, "history_n", lambda keys, *a, **k: calls.append(list(keys)) or orig(keys, *a, **k))
    rep: dict = {}
    rows = {r["hypothesis"]: r for r in rg.legacy_all(st, report=rep)}
    assert len(calls) == 1 and rep["outside_families"] == []
    assert rows["legacy-ibs"]["history"]["ibsnet"] == 2                       # alias ibsninja = ibsnet, p 1 a 2
    assert rows["legacy-noa"]["n"] == 2 + 10 and "noaes" in rows["legacy-noa"]["keys"]
    assert rows["legacy-ibret"]["n"] == 1 + 4 and "legacy-ibretmgc" not in rows
    for h, r in rows.items():
        assert r["history"] == orig(r["keys"]), h


def test_legacy_all_write_odmietne_prazdny_stav(tmp_path, monkeypatch):
    """65_C C1: --write bez niektorého stavového súboru alebo s 0 pokusmi automatu nič nezapíše."""
    import json

    monkeypatch.setattr(rg, "history_n", lambda keys, *a, **k: {k_: 1 for k_ in keys})
    st = tmp_path / "state"
    st.mkdir()
    reg_dir = tmp_path / "reg"
    (st / "gl_state.json").write_text(json.dumps({"orb": {"combos": 5}}))
    with pytest.raises(rg.RegisterError, match="chýba"):
        rg.legacy_all(st, keys=["orb"], write=True, root=reg_dir)
    for n in ("hyper_state.json", "wr_state.json", "rr_state.json"):
        (st / n).write_text("{}")
    (st / "gl_state.json").write_text("{}")
    with pytest.raises(rg.RegisterError, match="0 pokusov"):
        rg.legacy_all(st, keys=["orb"], write=True, root=reg_dir)
    assert not rg.attempts("legacy-orb", reg_dir)
    assert rg.legacy_all(st, keys=["orb"])[0]["n"] >= 1          # suchý beh prejde
    assert rg.family_root("ibretmgcnet") == "ibret" and rg.family_root("nyvashape") == "nyva"


def test_hypoteza_drzi_rezim_roll_adjust(reg):
    """U5.2 bod 6: režim = prvý pokus stratégie s `roll_adjusted` (bez kľúča off); iný režim = nová hypotéza."""
    from tradebot.core.rolls import DEFAULT_ADJUST

    assert DEFAULT_ADJUST == "on"
    assert rg.roll_regime("orb-test", reg) is None
    assert rg.roll_adjust_for("orb-test", None, reg) == "on" and rg.roll_adjust_for(None, "off", reg) == "off"
    rg.append("orb-test", _pokus(0), reg, committed=_ok)                       # orb bez príznaku: režim neurčí
    assert rg.roll_regime("orb-test", reg) is None
    rg.append("orb-test", _pokus(1, key="tks"), reg, committed=_ok)            # starý pokus bez kľúča = off
    assert rg.roll_regime("orb-test", reg) == "off"
    assert rg.roll_adjust_for("orb-test", None, reg) == "off"
    with pytest.raises(rg.RegisterError, match="režime --roll-adjust off"):
        rg.roll_adjust_for("orb-test", "on", reg)
    # beh, ktorý režim nemení (CFD bez rollov, stratégia bez príznaku), režim hypotézy nekontroluje
    assert rg.roll_adjust_for("orb-test", "on", reg, key="tks", pair="NAS100/USD") == "on"
    assert rg.roll_adjust_for("orb-test", None, reg, key="orb", pair="MNQ/USD") == "on"
    assert rg.roll_adjust_for("orb-test", None, reg, key="tks", pair="MNQ/USD") == "off"
    with pytest.raises(rg.RegisterError, match="nová hypotéza"):
        rg.append("orb-test", _pokus(2, key="tks", roll_adjust="on"), reg, committed=_ok)
    rg.append("orb-test", _pokus(3, roll_adjust="on"), reg, committed=_ok)    # orb: oba režimy sú ten istý beh
    rg.check_roll_regime("orb-test", {"strategy": "tks", "pair": "MNQ/USD"}, "trezor", reg)
    rg.check_roll_regime("orb-test", {"strategy": "orb", "pair": "MNQ/USD", "roll_adjust": "on"}, "trezor", reg)
    with pytest.raises(rg.RegisterError, match="trezor: beh má --roll-adjust on"):
        rg.check_roll_regime("orb-test", {"strategy": "tks", "pair": "MNQ/USD", "roll_adjust": "on"}, "trezor", reg)
    from tester.vault import check_run

    beh = {"settings": {"strategy": "tks", "pair": "MNQ/USD", "roll_adjust": "on", "fill": "v2"},
           "note": "[orb-test: trezor MNQ B", "status": "done"}
    assert check_run(beh, {}, "orb-test", "MNQ", "B") == []          # register testu nie je REGISTER_DIR
    monkeypatch_regime = rg.roll_regime
    try:
        rg.roll_regime = lambda h, root=None: monkeypatch_regime(h, reg)
        assert any("--roll-adjust on" in x for x in check_run(beh, {}, "orb-test", "MNQ", "B"))
    finally:
        rg.roll_regime = monkeypatch_regime
    rec = {"id": "r1", "settings": {"timerange": rg.year_a_timerange(), "strategy": "tks", "pair": "MNQ/USD",
                                    "roll_adjust": "on"}}
    with pytest.raises(rg.RegisterError, match="rok A, beh r1"):
        rg.record_year_a("orb-test", rec, [], root=reg)
    row = rg.attempt_of_run({"id": "r2", "settings": {"strategy": "tks", "roll_adjust": "on"}}, [])
    assert row["roll_adjust"] == "on" and "roll_adjust" not in rg.attempt_of_run({"settings": {}}, [])
    # výsledok behu má prednosť: agent so starším kódom `on` z nastavení nepočítal
    assert "roll_adjust" not in rg.attempt_of_run({"settings": {"roll_adjust": "on"}, "result": {"trades": 1}}, [])


def test_rezim_len_pre_beh_s_rollmi_a_aj_z_udalosti(reg):
    """U5.2 bod 6, kontrola A: BTC a CFD režim neurčia ani nekontrolujú; výsledok (robust) režim určí ako pokus;
    kľúč legacy rodiny `a,b` sa delí čiarkou."""
    assert rg.has_rolls("MNQ/USD") and not rg.has_rolls("NAS100/USD") and not rg.has_rolls("BTC/USDT:USDT")
    assert rg.has_rolls(None, "MGC") and rg.roll_capable("orb,tks", None, "MNQ") and not rg.roll_capable("orb", "MNQ/USD")
    rg.append("orb-test", _pokus(0, key="tks", pair="NAS100/USD", market="MNQ"), reg, committed=_ok)   # CFD bez rollov
    assert rg.roll_regime("orb-test", reg) is None
    rg.append_event("orb-test", "robust", {"key": "tks", "pair": "MNQ/USD", "pf": 1.2, "partial": True}, reg)
    assert rg.roll_regime("orb-test", reg) == "off"                      # robust bez kľúča = off
    with pytest.raises(rg.RegisterError, match="nová hypotéza"):
        rg.append("orb-test", _pokus(1, key="tks", roll_adjust="on"), reg, committed=_ok)
    rg.append("orb-test", _pokus(2, key="tks", pair="NAS100/USD", market="MNQ", roll_adjust="on"), reg, committed=_ok)
    rg.check_roll_regime("orb-test", {"strategy": "tks", "pair": "BTC/USDT:USDT", "roll_adjust": "on"}, "8c", reg)
    # výsledok behu má prednosť pred nastaveniami: on v nastaveniach, výsledok bez kľúča = off = režim hypotézy
    rg.check_roll_regime("orb-test", {"strategy": "tks", "pair": "MNQ/USD", "roll_adjust": "on"}, "trezor", reg,
                         {"trades": 3})
    with pytest.raises(rg.RegisterError, match="trezor: beh má --roll-adjust on"):
        rg.check_roll_regime("orb-test", {"strategy": "tks", "pair": "MNQ/USD"}, "trezor", reg, {"roll_adjust": "on"})


def test_k_eff_v_inom_rezime_roll_adjust_nezniži_prah(reg):
    """U5.2 bod 6: k_eff z radov v inom režime --roll-adjust, než drží hypotéza, prah nepočíta; platí k bez zhlukov
    (prah nie je nižší) s varovaním. Záznam bez `roll_adjust` je off; trh bez kľúčov s rollmi (`roll_keys` 0) režim
    nekontroluje."""
    import copy

    from tester.smernica import rules

    _k0(reg)
    data = rg.load_vaults(reg)
    data["markets"]["MNQ"]["k_eff"] = {"B": {"k_eff": 20, "roll_adjust": "on", "roll_keys": 3}}
    rg.save_vaults(data, reg)
    rg.append("orb-test", _pokus(0, key="tks"), reg, committed=_ok)          # hypotéza ide v režime off
    assert rg.roll_regime("orb-test", reg) == "off"
    r = rg.vault_t_req("MNQ", "B", rg.load_vaults(reg), hypothesis="orb-test", root=reg)
    assert r["k_eff"] == 160 and r["t_req"] == pytest.approx(rules.bhy_t_req(160)["t_req"])
    assert "--roll-adjust on" in r["warning"] and "k-eff-series MNQ" in r["warning"]
    assert r["t_req"] > rg.vault_t_req("MNQ", "B", rg.load_vaults(reg))["t_req"]     # bez hypotézy platí k_eff 20
    for ke in ({"k_eff": 20, "roll_keys": 3}, {"k_eff": 20, "roll_adjust": "on", "roll_keys": 0}):
        d = copy.deepcopy(data)
        d["markets"]["MNQ"]["k_eff"]["B"] = ke
        r = rg.vault_t_req("MNQ", "B", d, hypothesis="orb-test", root=reg)
        assert r["k_eff"] == 20 and r["warning"] is None
    # otvorenie: k aj prah z k vrátane otvorenia, varovanie v návrate
    head = copy.deepcopy(rg.load_vaults(reg))
    o = rg.open_vault("orb-test", "MNQ", "B", ["tks"], reg, committed=_ok, k0_committed=_ok,
                      head_vaults=lambda *_: head)
    assert o["k"] == 161 and o["t_req"] == pytest.approx(rules.bhy_t_req(161)["t_req"]) and o["warning"]
    # otvorenie zapíše m, prah a varovanie; prepis k_eff po otvorení m vyhodnotenia nemení, pozretie po ňom +1
    op = rg.opening("orb-test", "MNQ", "B", reg)
    assert op["k_m"] == 161 and op["k_fallback"] and op["k_warning"] == o["warning"] and op["t_req"] == o["t_req"]
    d = rg.load_vaults(reg)
    d["markets"]["MNQ"]["k_eff"]["B"] = {"k_eff": 5, "roll_adjust": "off", "roll_keys": 3}
    r = rg.vault_t_req("MNQ", "B", d, hypothesis="orb-test", root=reg, opening=op)
    assert r["k_eff"] == 161 and r["k_fallback"] and r["warning"] == op["k_warning"]
    d["markets"]["MNQ"]["peeks"] = [{"zones": ["B"], "keys": ["x"]}]
    assert rg.vault_t_req("MNQ", "B", d, hypothesis="orb-test", root=reg, opening=op)["k_eff"] == 162


def test_k_eff_bez_roll_keys_rezim_behu_a_s17(reg):
    """Záznam bez `roll_adjust` aj `roll_keys` (MGC) je off a kontroluje sa; hypotéza bez režimu berie režim behu
    trezoru; pri zamrznutom k_eff (vyhodnotený trezor B) varovanie prepočet neradí; m pri náhrade nemá odpočet §17."""
    _k0(reg)
    data = rg.load_vaults(reg)
    data["markets"]["MNQ"]["k_eff"] = {"B": {"k_eff": 20}}
    rg.append("orb-test", _pokus(0, key="tks", roll_adjust="on"), reg, committed=_ok)      # hypotéza ide v on
    r = rg.vault_t_req("MNQ", "B", data, hypothesis="orb-test", root=reg)
    assert r["k_eff"] == 160 and "--roll-adjust off" in r["warning"] and "prepočítaj" in r["warning"]
    data["markets"]["MNQ"]["opened"] = [{"hypothesis": "ina", "vault": "B", "keys": ["a"], "result": {"t": 1.0}}]
    r = rg.vault_t_req("MNQ", "B", data, hypothesis="orb-test", root=reg)
    assert r["k_eff"] == 161 and "zamrznuté" in r["warning"] and "prepočítaj" not in r["warning"]
    # hypotéza bez režimu (len CFD pokus): režim behu trezoru na futures
    (reg / "cfd-test.md").write_text(HLAVICKA.replace("orb-test", "cfd-test"), encoding="utf-8")
    rg.append("cfd-test", _pokus(0, key="tks", pair="NAS100/USD", market="MNQ"), reg, committed=_ok)
    assert rg.roll_regime("cfd-test", reg) is None
    del data["markets"]["MNQ"]["opened"]
    data["markets"]["MNQ"]["k_eff"]["B"] = {"k_eff": 20, "roll_adjust": "on", "roll_keys": 3, "untestable_s17": ["u1", "u2"]}
    assert rg.vault_t_req("MNQ", "B", data, hypothesis="cfd-test", root=reg)["k_eff"] == 20           # bez režimu behu: k_eff
    mode = rg.run_roll_mode({"strategy": "tks", "pair": "MNQ/USD"})
    assert mode == "off" and rg.run_roll_mode({"strategy": "tks", "pair": "NAS100/USD"}) is None
    r = rg.vault_t_req("MNQ", "B", data, hypothesis="cfd-test", root=reg, run_mode=mode)
    assert r["k_fallback"] and r["k_eff"] == 160 == rg.k_of("MNQ", "B", data) + 2                  # bez odpočtu §17
    assert rg.vault_t_req("MNQ", "B", data, hypothesis="cfd-test", root=reg, run_mode="on")["warning"] is None


def test_cli_run_trezor_vypise_varovanie_a_nesie_ho(reg, monkeypatch, capsys):
    """`cli run --vault` (webapp, automat 8b): varovanie k_eff v inom režime ide na výstup, do poznámky aj záznamu."""
    import argparse
    import copy

    from tester.webapp.cli import run as cli_run

    _k0(reg)
    data = rg.load_vaults(reg)
    data["markets"]["MNQ"]["k_eff"] = {"B": {"k_eff": 20, "roll_adjust": "on", "roll_keys": 3}}
    rg.save_vaults(data, reg)
    head = copy.deepcopy(data)
    real = rg.open_vault
    monkeypatch.setattr(rg, "open_vault", lambda *a, **k: real(*a, root=reg, committed=_ok, k0_committed=_ok,
                                                               head_vaults=lambda *_: head, **k))
    monkeypatch.setattr(rg, "check_krok10", lambda *a, **k: None)
    monkeypatch.setattr(rg, "config_of", lambda *a, **k: "cfg")
    settings = {"strategy": "tks", "pair": "MNQ/USD", "timeframe": "3m", "fill": "v2"}
    monkeypatch.setattr(cli_run, "_prepare", lambda args: ({}, settings))
    seen = {}

    def _execute(args, params, s, note):
        seen.update(note=note, settings=s)
        return {"status": "queued"}

    monkeypatch.setattr(cli_run, "_execute", _execute)
    args = argparse.Namespace(vault="B", hypothesis="orb-test", year_a=False, other_market=None, peek=False,
                              published=False, timerange=None, keys=None, strategy="tks", remote=False,
                              source="manual", note="x")
    assert cli_run.cmd_run(args) == 0
    out = capsys.readouterr().out
    assert "POZOR: k_eff MNQ B je z radov --roll-adjust on" in out and "k 161" in out
    assert "k 161 bez zhlukov" in seen["note"]
    assert "--roll-adjust on" in seen["settings"]["register_info"]["k_warning"]


def test_trezor_c_s_zoznamom_nepouzije_ulozene_k_m():
    """Trezor C so zoznamom: m = dĺžka zoznamu (+ pozretia), aj keď otvorenie nesie `k_m` a C otvorila ďalšia hypotéza."""
    data = {"markets": {"MNQ": {"c_from": "2026-09-04", "c_list": {"keys": ["a", "b", "c"]},
                                "opened": [{"vault": "C", "hypothesis": "h1", "keys": ["a"]},
                                           {"vault": "C", "hypothesis": "h2", "keys": ["b"]}]}}}
    opening = {"vault": "C", "hypothesis": "h1", "keys": ["a"], "k_m": 3, "k_added": 1}
    r = rg.vault_t_req("MNQ", "C", data, hypothesis="h1", opening=opening)
    assert r["k_eff"] == rg.k_of("MNQ", "C", data) == 3
