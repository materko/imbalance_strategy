"""Série k_eff bez miešania režimov `--roll-adjust` (U5.2 plán zvyšku, úloha 4).

- Kľúč, ktorý režim mení, hotový v inom režime (aj starý stav bez kľúča = off), sa prepočíta; ostatné nie.
- `--roll-adjust` dostane len kľúč, ktorý režim mení; kľúč BTC na Freqtrade ho nedostane a `_prepare` ho prijme.
- Stav nesie režim, v ktorom beh naozaj išiel; súbor sérií nesie režim kľúčov, ktoré režim menia.
- `compute_k_eff` zmiešané režimy odmietne a výsledok nesie režim; súbor bez režimu je `off`.
- `k-eff --write` série `off` pri kľúčoch s rollmi nezapíše bez `--allow-off`.
- Kľúč bez obchodu so značkou §17 vypadne z k aj z k_eff (SMERNICA §20 bod 8); kľúč s chybou ide znova najviac 2-krát.
- Trh s vyhodnoteným trezorom B (§12 bod 6) rady do registra nezapíše.
- S `keys` bežia len tieto kľúče; súbor sérií ostane úplný, so stavom a značkami ostatných kľúčov trhu.
- S `--remote` ide každé zadanie s `--plan-total` = počet kľúčov dávky; bez `--remote` nie.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tester import register as rg
from tester.smernica import keff

CAP, CAP2, PLAIN = "orb15es", "nyvaesnet", "ibsentryesnet"     # na ES: dva so `roll_adjusted`, jeden bez neho
RAD = {f"2020-{m:02d}": float(m % 3 - 1) for m in range(1, 13)}


@pytest.fixture(autouse=True)
def _kluce_es(monkeypatch):
    """Kľúče trhu ES v testoch sú CAP, CAP2 a PLAIN (skutočné k0 ES ich má iné)."""
    orig = keff.keys_of
    monkeypatch.setattr(keff, "keys_of",
                        lambda market, data=None: [CAP, CAP2, PLAIN] if market == "ES" else orig(market, data))


def test_kluce_trhu_es():
    assert rg.roll_capable(CAP, "ES/USD") and rg.roll_capable(CAP2, "ES/USD")
    assert not rg.roll_capable(PLAIN, "ES/USD")


def test_rezim_len_pre_kluc_s_rollmi_a_prepare_ho_prijme():
    from tester.webapp.cli.parser import build_parser
    from tester.webapp.cli.run import _prepare

    ap = build_parser("k_eff")
    btc = keff.keys_of("BTC")[0]
    for key, market, want in ((btc, "BTC", None), (CAP, "ES", "on"), (PLAIN, "ES", None)):
        argv = keff._argv(key, market, False, "on")
        assert (argv[argv.index("--roll-adjust") + 1] if "--roll-adjust" in argv else None) == want, key
        _params, settings = _prepare(ap.parse_args(argv))        # Freqtrade by `--roll-adjust on` odmietol
        assert (settings.get("roll_adjust") or "off") == (want or "off"), key
    assert [x["argv"] for x in keff.plan("ES", [CAP])] == [keff._argv(CAP, "ES", False, "on")]


def _run(tmp_path: Path, calls: list, effective: str | None = None, **kw) -> dict:
    def runner(items, remote, on_done):
        for key, argv in items:
            calls.append([key, *argv])
            res = {"run": f"r-{key}", "status": "done"}
            if effective and key == CAP:
                res["roll_adjust"] = effective              # režim z nastavení behu (`_default_runner`)
            on_done(key, res)

    months = {f"r-{k}": {"2020-01": 1.0, "2020-02": -2.0} for k in (CAP, PLAIN)}
    return keff.build_series("ES", runner=runner, keys=[CAP, PLAIN], work=tmp_path, out=tmp_path / "ES.json",
                             monthly=months.get, log=lambda m: None, **kw)


def test_kluc_v_inom_rezime_sa_prepocita(tmp_path: Path):
    sp = keff.state_path("ES", tmp_path)
    sp.parent.mkdir(parents=True)
    old = {"run": "stary", "status": "done", "monthly": {"2020-01": 5.0}}            # stav pred U5.2: bez režimu
    sp.write_text(json.dumps({"market": "ES", "timerange": rg.l_timerange("ES"), "keys": {CAP: old, PLAIN: old}}),
                  encoding="utf-8")
    calls: list = []
    out = _run(tmp_path, calls)
    assert [c[0] for c in calls] == [CAP]                    # PLAIN režim nemení: starý rad platí
    argv = calls[0][1:]
    assert argv[argv.index("--roll-adjust") + 1] == "on"
    assert out["roll_adjust"] == {CAP: "on"} and out["series"][PLAIN] == {"2020-01": 5.0}
    disk = json.loads((tmp_path / "ES.json").read_text(encoding="utf-8"))
    assert disk[rg.K_EFF_ROLL_META] == {CAP: "on"}
    assert json.loads(sp.read_text(encoding="utf-8"))["keys"][CAP]["roll_adjust"] == "on"
    calls.clear()
    _run(tmp_path, calls)
    assert calls == []                                       # v tom istom režime sa nič nespúšťa
    out = _run(tmp_path, calls, roll_adjust="off")
    assert [c[0] for c in calls] == [CAP] and out["roll_adjust"] == {CAP: "off"}
    with pytest.raises(rg.RegisterError, match="roll_adjust"):
        _run(tmp_path, calls, roll_adjust="zle")


def test_stav_nesie_rezim_behu(tmp_path: Path):
    """Beh, ktorý išiel off (napr. kľúč dostal príznak až neskôr), sa zapíše off a dávka v on ho prepočíta."""
    calls: list = []
    out = _run(tmp_path, calls, effective="off")
    assert out["roll_adjust"] == {CAP: "off"}
    calls.clear()
    out = _run(tmp_path, calls)
    assert [c[0] for c in calls] == [CAP] and out["roll_adjust"] == {CAP: "on"}


def test_k_eff_odmietne_zmiesane_rezimy():
    data = {"markets": {"ES": {"k0": {"B": {"k": 3, "keys": [CAP, CAP2, PLAIN]}}}}}
    series = {CAP: RAD, CAP2: RAD, PLAIN: RAD}
    r = rg.compute_k_eff("ES", dict(series), data)                                    # starý súbor = off
    assert r["roll_adjust"] == "off" and r["roll_keys"] == 2
    r = rg.compute_k_eff("ES", {**series, rg.K_EFF_ROLL_META: {CAP: "on", CAP2: "on"}}, data)
    assert r["roll_adjust"] == "on" and r["k_eff"] >= 1
    for meta in ({CAP: "on", CAP2: "off"}, {CAP: "on"}):     # kľúč s rollmi bez záznamu = off
        with pytest.raises(rg.RegisterError, match="zmiešaných režimoch"):
            rg.compute_k_eff("ES", {**series, rg.K_EFF_ROLL_META: meta}, data)
    # kľúč bez série režim neurčuje
    r = rg.compute_k_eff("ES", {CAP: RAD, CAP2: None, PLAIN: RAD, rg.K_EFF_ROLL_META: {CAP: "on"}}, data)
    assert r["roll_adjust"] == "on" and r["roll_keys"] == 1


def test_k_eff_zapis_off_len_s_allow_off(tmp_path: Path, capsys):
    rg.save_vaults({"version": 1, "markets": {"ES": {"k0": {"B": {"k": 3, "keys": [CAP, CAP2, PLAIN]}}}}, "wf": {}},
                   tmp_path)
    f = tmp_path / "ES_series.json"
    f.write_text(json.dumps({CAP: RAD, CAP2: RAD, PLAIN: RAD}), encoding="utf-8")
    base = ["--root", str(tmp_path), "k-eff", "ES", "--series", str(f), "--write"]
    assert rg.main(base) == 2 and "--allow-off" in capsys.readouterr().err
    assert "k_eff" not in rg.load_vaults(tmp_path)["markets"]["ES"]
    assert rg.main([*base, "--allow-off"]) == 0
    assert rg.load_vaults(tmp_path)["markets"]["ES"]["k_eff"]["B"]["roll_adjust"] == "off"
    f.write_text(json.dumps({CAP: RAD, CAP2: RAD, PLAIN: RAD, rg.K_EFF_ROLL_META: {CAP: "on", CAP2: "on"}}),
                 encoding="utf-8")
    assert rg.main(base) == 0 and rg.load_vaults(tmp_path)["markets"]["ES"]["k_eff"]["B"]["roll_adjust"] == "on"


def test_k_eff_bez_klucov_netestovatelnych_podla_s17():
    """SMERNICA §20 bod 8: kľúč s 0 obchodmi a `risk_untestable` §17 vypadne z k aj zo zhlukov."""
    data = {"markets": {"ES": {"k0": {"B": {"k": 4, "keys": [CAP, CAP2, PLAIN]}}}}}
    series = {CAP: RAD, CAP2: None, PLAIN: RAD, rg.K_EFF_ROLL_META: {CAP: "on"}}
    r = rg.compute_k_eff("ES", dict(series), data)
    assert r["k"] == 4 and CAP2 in r["alone"] and r["untestable_s17"] == []
    r2 = rg.compute_k_eff("ES", {**series, rg.K_EFF_UNTESTABLE_META: [CAP2]}, data)
    assert r2["k"] == 3 and CAP2 not in r2["alone"] and r2["untestable_s17"] == [CAP2]
    assert r2["k_eff"] == r["k_eff"] - 1 and r2["units"] == r["units"]


def _runner_s(results: dict, calls: list):
    def runner(items, remote, on_done):
        for key, _argv in items:
            calls.append(key)
            on_done(key, results[key])
    return runner


def test_seria_zapise_netestovatelne_a_pusti_kluc_s_chybou(tmp_path: Path):
    calls: list = []
    results = {CAP: {"run": "r1", "status": "done", "trades": 0, "risk_untestable": "§17"},
               CAP2: {"error": "freqtrade skončil, ale nevytvoril výsledkový zip"},
               PLAIN: {"run": "r3", "status": "done", "trades": 5}}
    kw = dict(keys=[CAP, CAP2, PLAIN], work=tmp_path, out=tmp_path / "ES.json", log=lambda m: None,
              monthly={"r3": RAD}.get, outcome=lambda run: {})
    out = keff.build_series("ES", runner=_runner_s(results, calls), **kw)
    assert out["untestable"] == [CAP] and out["missing"] == [CAP2]
    disk = json.loads((tmp_path / "ES.json").read_text(encoding="utf-8"))
    assert disk[rg.K_EFF_UNTESTABLE_META] == [CAP]
    calls.clear()
    keff.build_series("ES", runner=_runner_s(results, calls), **kw)
    assert calls == [CAP2]                                   # len kľúč s chybou ide znova
    calls.clear()
    keff.build_series("ES", runner=_runner_s(results, calls), **kw)
    assert calls == []                                       # po MAX_ATTEMPTS pokusoch už nie


def test_opakovanie_kluca_s_chybou():
    assert keff._retry({"status": "failed"}) and keff._retry({"error": "timeout"})
    assert not keff._retry({"error": "timeout", "attempts": keff.MAX_ATTEMPTS})
    assert not keff._retry({"error": "neznáma stratégia 'va80'; známe: …"})
    assert not keff._retry({"run": "r", "status": "done"})


def test_vysledok_behu_a_kluc_s_obchodmi_ostava_v_k():
    rec = {"result": {"trades": 0, "risk_untestable": "§17", "skipped_risk": 4}}
    assert keff._outcome_of(rec) == {"trades": 0, "risk_untestable": "§17"}
    assert keff._untestable({"status": "done", **keff._outcome_of(rec)})
    assert not keff._untestable({"status": "done", "trades": 3, "risk_untestable": "§17"})   # obchoduje = test
    assert not keff._untestable({"status": "done", "trades": 0, "risk_untestable": None})
    assert not keff._untestable({"status": "failed", "trades": 0, "risk_untestable": "§17"})


def test_s17_mimo_k0_nic_nemeni_a_k_of_odpocita():
    data = {"markets": {"ES": {"k0": {"B": {"k": 4, "keys": [CAP, PLAIN]}}}}}
    series = {CAP: RAD, PLAIN: RAD}
    r = rg.compute_k_eff("ES", {**series, rg.K_EFF_UNTESTABLE_META: ["inykluc"]}, data)
    r0 = rg.compute_k_eff("ES", dict(series), data)
    assert r["k"] == 4 and r["untestable_s17"] == [] and r["k_eff"] == r0["k_eff"] and r["clusters"] == r0["clusters"]
    assert rg.k_of("ES", "B", data) == 4
    data["markets"]["ES"]["k_eff"] = {"B": rg.compute_k_eff("ES", {**series, rg.K_EFF_UNTESTABLE_META: [CAP]}, data)}
    assert data["markets"]["ES"]["k_eff"]["B"]["k"] == 3 and rg.k_of("ES", "B", data) == 3
    assert rg.k_of("ES", "C", data) is None


def test_stary_stav_doplni_obchody_zo_suhrnu(tmp_path: Path):
    sp = keff.state_path("ES", tmp_path)
    sp.parent.mkdir(parents=True)
    old = {"run": "r1", "status": "done", "monthly": None, "roll_adjust": "on"}
    sp.write_text(json.dumps({"market": "ES", "timerange": rg.l_timerange("ES"), "keys": {CAP: old}}),
                  encoding="utf-8")
    out = keff.build_series("ES", runner=_runner_s({}, []), keys=[CAP], work=tmp_path, out=tmp_path / "ES.json",
                            log=lambda m: None, outcome=lambda run: {"trades": 0, "risk_untestable": "§17"})
    assert out["untestable"] == [CAP]
    assert json.loads(sp.read_text(encoding="utf-8"))["keys"][CAP]["trades"] == 0


def test_zamrznuty_trezor_nezapise_register(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(rg, "vault_b_evaluated", lambda market, data=None: True)
    monkeypatch.setattr(rg, "k_eff_series_path", lambda market: tmp_path / "register" / f"{market}.json")
    out = keff.build_series("ES", runner=_runner_s({CAP: {"run": "r1", "status": "done", "trades": 3}}, []),
                            keys=[CAP], work=tmp_path, log=lambda m: None, monthly={"r1": RAD}.get,
                            outcome=lambda run: {})
    assert out["path"] == keff.state_path("ES", tmp_path).with_name("ES.series.json") and out["path"].exists()
    assert not (tmp_path / "register" / "ES.json").exists()


def test_trezor_b_vyhodnoteny():
    assert rg.vault_b_evaluated("X", {"markets": {"X": {"opened": [{"vault": "B", "result": {"t": 1}}]}}}) is True
    assert not rg.vault_b_evaluated("X", {"markets": {"X": {"opened": [{"vault": "B"}, {"vault": "C", "result": {"t": 1}}]}}})
    assert not rg.vault_b_evaluated("X", {"markets": {}})


def test_chybajuci_zaznam_behu_necha_kluc_v_k(tmp_path: Path):
    sp = keff.state_path("ES", tmp_path)
    sp.parent.mkdir(parents=True)
    old = {"run": "r1", "status": "done", "monthly": None, "roll_adjust": "on"}
    sp.write_text(json.dumps({"market": "ES", "timerange": rg.l_timerange("ES"), "keys": {CAP: old}}),
                  encoding="utf-8")
    logs: list = []
    out = keff.build_series("ES", runner=_runner_s({}, []), keys=[CAP], work=tmp_path, out=tmp_path / "ES.json",
                            log=logs.append, outcome=lambda run: None)
    assert out["untestable"] == [] and CAP in out["missing"] and any("nie je v histórii" in x for x in logs)
    assert "trades" not in json.loads(sp.read_text(encoding="utf-8"))["keys"][CAP]


def test_retry_errors_pusti_zastaveny_kluc_znova(tmp_path: Path):
    calls: list = []
    results = {CAP: {"error": "requires 6912 candles to start"}}
    kw = dict(keys=[CAP], work=tmp_path, out=tmp_path / "ES.json", log=lambda m: None, outcome=lambda run: {})
    for _ in range(3):
        keff.build_series("ES", runner=_runner_s(results, calls), **kw)
    assert calls == [CAP, CAP]                                   # po MAX_ATTEMPTS zastavený
    results[CAP] = {"run": "r1", "status": "done", "trades": 4}
    keff.build_series("ES", runner=_runner_s(results, calls), monthly={"r1": RAD}.get, retry_errors=True, **kw)
    assert calls == [CAP, CAP, CAP]
    st = json.loads(keff.state_path("ES", tmp_path).read_text(encoding="utf-8"))
    assert st["keys"][CAP]["status"] == "done" and "attempts" not in st["keys"][CAP]


def test_retry_errors_neznama_strategia_nejde_a_dalsia_chyba_zastavi(tmp_path: Path):
    calls: list = []
    results = {CAP: {"error": "neznáma stratégia 'x'"}, PLAIN: {"error": "timeout"}}
    kw = dict(keys=[CAP, PLAIN], work=tmp_path, out=tmp_path / "ES.json", log=lambda m: None, outcome=lambda run: {})
    for _ in range(3):
        keff.build_series("ES", runner=_runner_s(results, calls), **kw)
    assert calls == [CAP, PLAIN, PLAIN]
    calls.clear()
    keff.build_series("ES", runner=_runner_s(results, calls), retry_errors=True, **kw)
    keff.build_series("ES", runner=_runner_s(results, calls), **kw)
    assert calls == [PLAIN]                    # jeden nový pokus; neznáma stratégia znova nejde


def test_cast_klucov_necha_subor_serii_uplny(tmp_path: Path):
    """`--keys` spustí len svoje kľúče; rady, režim a značka §17 ostatných kľúčov ostanú v súbore."""
    calls: list = []
    results = {CAP: {"run": "r1", "status": "done", "trades": 4, "roll_adjust": "on"},
               CAP2: {"run": "r2", "status": "done", "trades": 0, "risk_untestable": "§17", "roll_adjust": "on"},
               PLAIN: {"run": "r3", "status": "done", "trades": 5}}
    kw = dict(work=tmp_path, out=tmp_path / "ES.json", log=lambda m: None, monthly={"r1": RAD, "r3": RAD}.get,
              outcome=lambda run: {})
    keff.build_series("ES", runner=_runner_s(results, calls), **kw)
    assert calls == [CAP, CAP2, PLAIN]
    disk_full = json.loads((tmp_path / "ES.json").read_text(encoding="utf-8"))
    results[PLAIN] = {"run": "r4", "status": "done", "trades": 6}
    calls.clear()
    out = keff.build_series("ES", runner=_runner_s(results, calls), keys=[PLAIN],
                            **{**kw, "monthly": {"r4": {"2020-01": 9.0}}.get})
    assert calls == []                                       # hotový kľúč sa nespúšťa ani s `keys`
    st = json.loads(keff.state_path("ES", tmp_path).read_text(encoding="utf-8"))
    st["keys"].pop(PLAIN)                                    # PLAIN nehotový: s `keys` beží len on
    keff.state_path("ES", tmp_path).write_text(json.dumps(st), encoding="utf-8")
    out = keff.build_series("ES", runner=_runner_s(results, calls), keys=[PLAIN],
                            **{**kw, "monthly": {"r4": {"2020-01": 9.0}}.get})
    assert calls == [PLAIN]
    disk = json.loads((tmp_path / "ES.json").read_text(encoding="utf-8"))
    assert sorted(disk) == sorted(disk_full) == sorted([CAP, CAP2, PLAIN, rg.K_EFF_ROLL_META, rg.K_EFF_UNTESTABLE_META])
    assert disk[CAP] == RAD and disk[CAP2] is None and disk[PLAIN] == {"2020-01": 9.0}
    assert disk[rg.K_EFF_ROLL_META] == disk_full[rg.K_EFF_ROLL_META] == {CAP: "on", CAP2: "on"}
    assert disk[rg.K_EFF_UNTESTABLE_META] == disk_full[rg.K_EFF_UNTESTABLE_META] == [CAP2]
    assert out["untestable"] == [CAP2] and out["missing"] == [] and set(out["series"]) == {CAP, CAP2, PLAIN}


def test_cast_klucov_bez_stavu_ostatnych(tmp_path: Path):
    """Kľúč trhu bez stavu je v súbore bez radu a bez režimu (režim neurčuje), nie je netestovateľný."""
    out = keff.build_series("ES", runner=_runner_s({CAP: {"run": "r1", "status": "done", "trades": 4}}, []),
                            keys=[CAP], work=tmp_path, out=tmp_path / "ES.json", log=lambda m: None,
                            monthly={"r1": RAD}.get, outcome=lambda run: {})
    disk = json.loads((tmp_path / "ES.json").read_text(encoding="utf-8"))
    assert disk[CAP] == RAD and disk[CAP2] is None and disk[PLAIN] is None
    assert disk[rg.K_EFF_ROLL_META] == {CAP: "on"} and disk[rg.K_EFF_UNTESTABLE_META] == []
    assert out["missing"] == sorted([CAP2, PLAIN])
    data = {"markets": {"ES": {"k0": {"B": {"k": 3, "keys": [CAP, CAP2, PLAIN]}}}}}
    assert rg.compute_k_eff("ES", disk, data)["roll_adjust"] == "on"       # zmiešané režimy to nie sú


def test_remote_nesie_plan_total(tmp_path: Path):
    """Karta Hub: každé zadanie dávky nesie `--plan-total` = počet kľúčov, ktoré bežia; lokálny beh nie."""
    from tester.webapp.cli.parser import build_parser

    sp = keff.state_path("ES", tmp_path)
    sp.parent.mkdir(parents=True)
    hotovy = {"run": "r0", "status": "done", "trades": 3, "roll_adjust": "on", "monthly": RAD}
    sp.write_text(json.dumps({"market": "ES", "timerange": rg.l_timerange("ES"), "keys": {CAP: hotovy}}),
                  encoding="utf-8")
    seen: list = []

    def runner(items, remote, on_done):
        seen.extend((remote, argv) for _key, argv in items)

    kw = dict(runner=runner, work=tmp_path, out=tmp_path / "ES.json", log=lambda m: None, outcome=lambda run: {})
    keff.build_series("ES", remote=True, **kw)
    assert len(seen) == 2 and all(remote for remote, _ in seen)
    ap = build_parser("k_eff")
    for _remote, argv in seen:
        args = ap.parse_args(argv)
        assert args.remote and args.queue and args.plan_total == 2 and args.plan_done is None
    seen.clear()
    keff.build_series("ES", **kw)
    assert len(seen) == 2 and not any("--plan-total" in argv or "--remote" in argv for _, argv in seen)
    assert "--plan-total" not in keff.plan("ES")[0]["argv"]


def test_cast_klucov_bez_stavu_vezme_rad_zo_suboru_serii(tmp_path: Path):
    """Iný stroj alebo čerstvý klon: kľúč bez stavu si rad, režim a značku §17 vezme z doterajšieho súboru sérií."""
    f = tmp_path / "ES.json"
    f.write_text(json.dumps({CAP: None, CAP2: RAD, PLAIN: {"2020-01": 3.0}, rg.K_EFF_ROLL_META: {CAP2: "on"},
                             rg.K_EFF_UNTESTABLE_META: [CAP]}), encoding="utf-8")
    logs: list = []
    out = keff.build_series("ES", runner=_runner_s({PLAIN: {"run": "r1", "status": "done", "trades": 4}}, []),
                            keys=[PLAIN], work=tmp_path, out=f, log=logs.append,
                            monthly={"r1": RAD}.get, outcome=lambda run: {})
    disk = json.loads(f.read_text(encoding="utf-8"))
    assert disk[CAP] is None and disk[CAP2] == RAD and disk[PLAIN] == RAD
    assert disk[rg.K_EFF_ROLL_META] == {CAP2: "on"} and disk[rg.K_EFF_UNTESTABLE_META] == [CAP]
    assert out["missing"] == [] and any("bez stavu na tomto stroji" in x for x in logs)


def test_cast_klucov_mimo_k0_odmietne(tmp_path: Path):
    with pytest.raises(rg.RegisterError, match="mimo k0"):
        keff.build_series("ES", runner=_runner_s({}, []), keys=[CAP, "preklep"], work=tmp_path,
                          out=tmp_path / "ES.json", log=lambda m: None, outcome=lambda run: {})


def test_retry_errors_necha_kluce_mimo_keys(tmp_path: Path):
    calls: list = []
    results = {CAP: {"error": "timeout"}, PLAIN: {"error": "timeout"}}
    kw = dict(work=tmp_path, out=tmp_path / "ES.json", log=lambda m: None, outcome=lambda run: {})
    for _ in range(2):
        keff.build_series("ES", runner=_runner_s(results, calls), keys=[CAP, PLAIN], **kw)
    calls.clear()
    keff.build_series("ES", runner=_runner_s(results, calls), keys=[CAP], retry_errors=True, **kw)
    assert calls == [CAP]
    st = json.loads(keff.state_path("ES", tmp_path).read_text(encoding="utf-8"))
    assert st["keys"][PLAIN]["attempts"] == 2


def test_plan_total_len_zadania_po_prepare(monkeypatch):
    """Kľúč, ktorý `_prepare` odmietne, na hub nejde a do `--plan-total` sa nepočíta."""
    import tester.webapp.cli.remote as remote_mod
    import tester.webapp.cli.run as run_mod

    def prepare(args):
        if args.strategy == PLAIN:
            raise RuntimeError("bez dát")
        return {}, {}

    seen: list = []
    monkeypatch.setattr(keff, "PLAN_MIN", 2)
    monkeypatch.setattr(run_mod, "_prepare", prepare)
    monkeypatch.setattr(run_mod, "_execute", lambda args, *a, **k: seen.append(args.plan_total) or {"id": "r"})
    monkeypatch.setattr(remote_mod, "_remote_prefetch", lambda *a, **k: None)
    got: dict = {}
    items = [(k, keff._argv(k, "ES", True, "on", plan_total=3)) for k in (CAP, CAP2, PLAIN)]
    keff._default_runner(items, True, lambda key, res: got.setdefault(key, res))
    assert seen == [2, 2] and "bez dát" in got[PLAIN]["error"]
    seen.clear()
    keff._default_runner(items[:1], True, lambda key, res: None)
    assert seen == [None]                                    # jedno zadanie (opakovanie chyby) plán nemá


def test_zmenene_l_nezoberie_stary_subor_serii(tmp_path: Path):
    """Stav z iného L: starý súbor sérií je z iného okna, kľúč bez stavu ostane bez série."""
    f = tmp_path / "ES.json"
    f.write_text(json.dumps({CAP: RAD, CAP2: RAD, PLAIN: RAD, rg.K_EFF_ROLL_META: {CAP: "on", CAP2: "on"},
                             rg.K_EFF_UNTESTABLE_META: []}), encoding="utf-8")
    sp = keff.state_path("ES", tmp_path)
    sp.parent.mkdir(parents=True)
    sp.write_text(json.dumps({"market": "ES", "timerange": "20100101-20150101", "keys": {}}), encoding="utf-8")
    keff.build_series("ES", runner=_runner_s({PLAIN: {"run": "r1", "status": "done", "trades": 4}}, []),
                      keys=[PLAIN], work=tmp_path, out=f, log=lambda m: None,
                      monthly={"r1": RAD}.get, outcome=lambda run: {})
    disk = json.loads(f.read_text(encoding="utf-8"))
    assert disk[CAP] is None and disk[CAP2] is None and disk[rg.K_EFF_ROLL_META] == {}


def test_prerusena_davka_po_zmene_l_drzi_znacku(tmp_path: Path):
    """Prerušenie po prvom kľúči: stav má nové L, súbor sérií ešte staré; ďalší beh zálohu nevezme."""
    f = tmp_path / "ES.json"
    f.write_text(json.dumps({CAP: RAD, CAP2: RAD, PLAIN: RAD}), encoding="utf-8")
    sp = keff.state_path("ES", tmp_path)
    sp.parent.mkdir(parents=True)
    sp.write_text(json.dumps({"market": "ES", "timerange": "20100101-20150101", "keys": {}}), encoding="utf-8")

    def runner(items, remote, on_done):
        on_done(items[0][0], {"run": "r1", "status": "done", "trades": 4})
        raise KeyboardInterrupt

    kw = dict(work=tmp_path, out=f, log=lambda m: None, monthly={"r1": RAD}.get, outcome=lambda run: {})
    with pytest.raises(KeyboardInterrupt):
        keff.build_series("ES", runner=runner, keys=[PLAIN], **kw)
    assert json.loads(sp.read_text(encoding="utf-8"))["series_stale"] is True
    keff.build_series("ES", runner=_runner_s({}, []), keys=[PLAIN], **kw)
    disk = json.loads(f.read_text(encoding="utf-8"))
    assert disk[CAP] is None and disk[CAP2] is None and disk[PLAIN] == RAD
    assert "series_stale" not in json.loads(sp.read_text(encoding="utf-8"))
