"""Série k_eff bez miešania režimov `--roll-adjust` (U5.2 plán zvyšku, úloha 4).

- Kľúč, ktorý režim mení, hotový v inom režime (aj starý stav bez kľúča = off), sa prepočíta; ostatné nie.
- `--roll-adjust` dostane len kľúč, ktorý režim mení; kľúč BTC na Freqtrade ho nedostane a `_prepare` ho prijme.
- Stav nesie režim, v ktorom beh naozaj išiel; súbor sérií nesie režim kľúčov, ktoré režim menia.
- `compute_k_eff` zmiešané režimy odmietne a výsledok nesie režim; súbor bez režimu je `off`.
- `k-eff --write` série `off` pri kľúčoch s rollmi nezapíše bez `--allow-off`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tester import register as rg
from tester.smernica import keff

CAP, CAP2, PLAIN = "orb15es", "nyvaesnet", "ibsentryesnet"     # na ES: dva so `roll_adjusted`, jeden bez neho
RAD = {f"2020-{m:02d}": float(m % 3 - 1) for m in range(1, 13)}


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
