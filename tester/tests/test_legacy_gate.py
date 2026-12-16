"""Krok 10 (legacy brána) SMERNICE V2: brány 10.1, verdikty §7, hlavička bez hľadania, dávka `tester.legacy_gate`
(rozhodnutie 4. 12. 2026, `66_A` → `67_B`). Nič tu nepúšťa emulátor — výpočty sú podstrčené."""

from __future__ import annotations

import json

import pytest

from tester import legacy_gate as lg
from tester import overfit, robust
from tester import register as rg

E = 1e-9
_ROBUST_OK = {"fee2": True, "delay": True, "atr": True}
_ROKY_OK = {"20190505-20200505": {"pf": 1.3, "trades": 90, "months": 12},
            "20200505-20210505": {"pf": 1.2, "trades": 80, "months": 12}}
_LEG = dict(dsr_neff=0.1, dsr_n=0.1, pbo=0.9, haircut_ratio=0.0, pf=1.3, step3_pf=1.3, step3_trades=400,
            robust=_ROBUST_OK, t2={"tp_touch_share": 0.1, "pf_after": 1.2}, step1=True, step3_years=_ROKY_OK,
            legacy=True, krok10=True)


def _st(**over):
    return overfit.status(overfit.gates(**{**_LEG, **over}))


def test_legacy_brana_je_presne_krok_10_1():
    g = overfit.gates(**_LEG)
    assert g["passed"] and set(g["required"]) == set(overfit.LEGACY_REQUIRED)
    assert set(g["na"]) == {"candidate", "plateau", "walk_forward", "sortino", "breakeven", "nulltest"}
    assert set(g["info"]) == {"dsr", "pbo", "haircut", "haircut_zero"}
    assert overfit.status(g)[0] == "🟡"                                   # kandidát, plató, WF, Sortino netreba
    # povinné: krok 1, krok 3 (PF, ≥ 50 obch v každom roku L), krok 9, T2
    assert _st(step1=None)[0] == "⏳" and _st(step1=False)[0] == "⏳"
    assert _st(step3_pf=1.15 - E)[0] == "⏳" and _st(step3_pf=1.15)[0] == "🟡"
    assert _st(step3_pf=0.95 - E, step3_trades=200)[0] == "❌"
    # §16: ≥ 50 obch v každom roku L (pomerne): rok 16,9 mes. so 70 obch < 50 × 16,9 / 12 = 70,4
    malo = {**_ROKY_OK, "20210505-20221001": {"pf": 1.3, "trades": 70, "months": 16.9}}
    assert overfit.years_ok({**_ROKY_OK, "20210505-20221001": {"pf": 1.3, "trades": 104, "months": 16.9}})
    assert overfit.years_ok({"a": {"trades": 50, "months": 12}, "b": {"trades": 50, "months": 12}})     # §16: priemer 75 netreba
    assert not overfit.years_ok({"a": {"trades": 49, "months": 12}, "b": {"trades": 200, "months": 12}})
    assert _st(step3_years=malo)[0] == "⏳" and "step3_years" in overfit.gates(**{**_LEG, "step3_years": malo})["failed"]
    assert _st(step3_years=None)[0] == "⏳"
    assert _st(robust={**_ROBUST_OK, "delay": False})[0] == "❌"
    assert _st(t2={"tp_touch_share": 0.31, "pf_after": 1.2})[0] == "❌"
    # výnimka pod 50 obchodov z hlavičky: počet za rok len informácia
    g = overfit.gates(**{**_LEG, "step3_years": malo}, few_trades=True)
    assert g["passed"] and "step3_years" in g["info"]
    # WF pri legacy = negatívny filter: neprešiel -> ❌, prešiel ani nezmeraný nič nemení
    wf = {"mode": "walkforward_v2", "passed": False}
    assert _st(walk_forward=wf)[0] == "❌"
    assert _st(walk_forward={**wf, "passed": True})[0] == "🟡"
    # bežná (nie legacy) hypotéza sa nemení: krok 1 ani roky v nej nie sú
    assert "step1" not in overfit.gates(step3_pf=1.3)["required"]
    # 68_C C3: legacy N v hypotéze bez „## Krok 10“ = pôvodná legacy brána (kandidát, plató, WF povinné)
    stara = overfit.gates(**{**_LEG, "krok10": False})
    assert {"candidate", "plateau", "walk_forward", "t2"} <= set(stara["required"]) and "step1" not in stara["required"]
    assert overfit.status(stara)[0] == "⏳"


def test_verdikt_smernice_ma_prednost():
    g = overfit.gates(**_LEG)
    v = {"reason": "x", "source": "SMERNICA §7"}
    assert overfit.status(g, verdict={**v, "status": "❌"})[0] == "❌"
    assert overfit.status(g, verdict={**v, "status": "⚠"})[0] == "⚠"
    assert overfit.status(g, verdict={**v, "status": "⏳"})[0] == "⏳"
    assert overfit.status(g, verdict={**v, "status": ""})[0] == "🟡"           # zrušený verdikt
    zle = overfit.gates(**{**_LEG, "t2": {"tp_touch_share": 0.5, "pf_after": 1.2}})
    assert overfit.status(zle, verdict={**v, "status": "⚠"})[0] == "❌"        # vypočítaný ❌ ostáva ❌
    assert overfit.status(overfit.gates(**{**_LEG, "step1": None}), verdict={**v, "status": "⚠"})[0] == "⚠"


def _hdr(root, hyp, cids):
    """Hlavička s „## Krok 10“ (len to, čo číta `header_krok10`)."""
    (root / f"{hyp}.md").write_text("# h\n\n## Krok 10\n" + "".join(f"- config_id: `{c}`\n" for c in cids),
                                    encoding="utf-8")


def _cid(params, key="noanet"):
    return rg.config_of(key, "MNQ/USD", "5m", params)


def _reg(tmp_path, hyp="legacy-x"):
    rg.append(hyp, {"source": "legacy", "key": "x", "n": 500}, tmp_path)
    _hdr(tmp_path, hyp, [_cid({"a": 1}), _cid({"a": 2}), _cid({"a": 3}, "noaneteod")])
    return hyp


def _rep(pf=1.3):
    return robust.Report(profile="p", total={"pf": pf, "trades": 400, "pf_fee2": 1.2, "pf_delay": 1.25},
                         dsr={"dsr": 0.1, "trials": 500}, dsr_neff={"dsr": 0.1}, haircut={"ratio": 0.0},
                         verdict=dict(_ROBUST_OK), fill="v2")


def _record(hyp, root, cid_params=None, key="noanet", step1=True):
    cfg = {"key": key, "pair": "MNQ/USD", "tf": "5m", "params": cid_params or {"a": 1}}
    ev = overfit.record_robust(hyp, _rep(), cost=0.01, root=root, config=cfg, fee_mult=2.0,
                               windows=rg.l_windows("MNQ"), market="MNQ",
                               extra={"step3_pf": 1.3, "step3_trades": 400, "step3_years": _ROKY_OK,
                                      "t2": {"tp_touch_share": 0.1, "pf_after": 1.2}})
    if step1 is not None:
        rg.append_event(hyp, "step1", {"key": key, "config_id": ev["config_id"], "passed": step1}, root)
    return ev["config_id"]


def test_stav_legacy_z_registra_verdikt_a_konfiguracie(tmp_path):
    hyp = _reg(tmp_path)
    cid = _record(hyp, tmp_path)
    st = overfit.status_of_register(hyp, tmp_path, config=cid)
    assert st["status"] == "🟡" and st["legacy"] and "walk_forward" in st["na"], st
    # druhá konfigurácia rodiny bez kroku 1 -> ⏳; prvá ostáva 🟡 (stav patrí konfigurácii, 66_A A4)
    cid2 = _record(hyp, tmp_path, {"a": 2}, step1=None)
    assert overfit.status_of_register(hyp, tmp_path, config=cid2)["status"] == "⏳"
    assert overfit.status_of_register(hyp, tmp_path, config=cid)["status"] == "🟡"
    # ❌ zo smernice pre kľúč: krok 10 ho nezdvihne; iný kľúč rodiny sa ho netýka
    rg.append_event(hyp, "verdict", {"key": "noanet", "status": "❌", "reason": "staré roky", "source": "§7"}, tmp_path)
    assert overfit.status_of_register(hyp, tmp_path, config=cid)["status"] == "❌"
    cid3 = _record(hyp, tmp_path, {"a": 3}, key="noaneteod")
    assert overfit.status_of_register(hyp, tmp_path, config=cid3)["status"] == "🟡"
    # zrušenie verdiktu (prázdny stav) neskorším zápisom
    rg.append_event(hyp, "verdict", {"key": "noanet", "status": "", "reason": "T1 prešiel", "source": "C"}, tmp_path)
    assert overfit.status_of_register(hyp, tmp_path, config=cid)["status"] == "🟡"
    with pytest.raises(rg.RegisterError):
        rg.append_event(hyp, "verdict", {"key": "noanet", "status": "✅", "reason": "x", "source": "y"}, tmp_path)
    with pytest.raises(rg.RegisterError):
        rg.append_event(hyp, "verdict", {"key": "noanet", "status": "❌"}, tmp_path)   # bez dôvodu a zdroja


def test_status_cli_vsetky_konfiguracie(tmp_path, monkeypatch, capsys):
    hyp = _reg(tmp_path)
    _record(hyp, tmp_path)
    _record(hyp, tmp_path, {"a": 2}, step1=None)
    monkeypatch.setattr(rg, "REGISTER_DIR", tmp_path)
    assert overfit.main(["status", hyp, "--all-configs", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert out.count(hyp) == 2 and "🟡" in out and "⏳" in out and "neaplikuje sa" in out


def _job(**over):
    base = dict(key="noanet", profile="p.json", name="P1", family="noa", hypothesis="legacy-noa", pair="MNQ/USD",
                tf="5m", market="MNQ", config_id="ab5896171b1e5a32", params={"a": 1})
    return lg.Job(**{**base, **over})


def test_hlavicka_kroku_10_prejde_kontrolou_a_obmedzi_register(tmp_path):
    text = lg.header_text("legacy-noa", [_job(), _job(key="noaneteod", config_id="f243583a7953349a")], "git x")
    assert rg.header_problems(text) == []
    (tmp_path / "legacy-noa.md").write_text(text, encoding="utf-8")
    assert rg.header_krok10("legacy-noa", tmp_path) == {"ab5896171b1e5a32", "f243583a7953349a"}
    fl = rg.header_flags("legacy-noa", tmp_path)
    assert not fl["few_trades"] and not fl["economic"] and not fl["studies"] and not fl["limits"]
    # register pripustí len ručný pokus s konfiguráciou z hlavičky, žiadne hľadanie
    with pytest.raises(rg.RegisterError, match="bez hľadania"):
        rg.append("legacy-noa", {"source": "grid", "key": "noanet", "pair": "MNQ/USD", "tf": "5m", "params": {"a": 1},
                                 "timerange": "20190505-20200505"}, tmp_path, committed=lambda p: True)
    with pytest.raises(rg.RegisterError, match="nie je v"):
        rg.append("legacy-noa", {"source": "manual", "key": "noanet", "pair": "MNQ/USD", "tf": "5m", "params": {"a": 2},
                                 "timerange": "20190505-20200505"}, tmp_path, committed=lambda p: True)
    rg.append("legacy-noa", {"source": "legacy", "key": "noa", "n": 10}, tmp_path)      # legacy N ide vždy


def test_plan_profilov(tmp_path):
    def prof(name, **data):
        p = tmp_path / f"{name}.json"
        p.write_text(json.dumps({"_instrument": "mnq_databento", "_timeframe": "5m", **data}), encoding="utf-8")
        return str(p)

    ok = prof("OK")
    items = [{"key": "noanet", "profile": ok},
             {"key": "noanet", "profile": prof("RR", rrRatio=0.4)},
             {"key": "noanet", "profile": prof("M1", _timeframe="1m")},
             {"key": "noamgcnet", "profile": prof("ZLY_TRH")},                  # MGC stratégia s MNQ profilom
             {"key": "noanet", "profile": ok, "sha256": "0" * 64},
             {"key": "noanet", "profile": prof("SMERNICE_CS_IBS_Entry_Zone_11")}]
    jobs = lg.plan(items, root=tmp_path)
    assert jobs[0].runnable and jobs[0].hypothesis == "legacy-noa" and jobs[0].market == "MNQ" and jobs[0].config_id
    assert any("čisté" in f for f in jobs[0].flags)
    assert "RR nikdy pod 0,5" in jobs[1].skip[0]
    assert "1m graf" in jobs[2].skip[0]
    assert "zlý súbor profilu" in " ".join(jobs[3].skip)
    assert "hash" in jobs[4].skip[0]
    assert "živom novembri" in jobs[5].skip[0]
    # ❌ zo smernice v registri -> nespustí sa (len s --include-closed)
    rg.append("legacy-noa", {"source": "legacy", "key": "noa", "n": 10}, tmp_path)
    rg.append_event("legacy-noa", "verdict", {"key": "noanet", "status": "❌", "reason": "r", "source": "§7"}, tmp_path)
    assert "smernica ❌" in lg.plan(items[:1], root=tmp_path)[0].skip[0]
    assert lg.plan(items[:1], root=tmp_path, include_closed=True)[0].runnable
    # kalendár správ od 2021 a L 6E od 2016 -> netestovateľný
    eur = prof("EUR", _instrument="6e_databento")
    assert "kalendár" in " ".join(lg.plan([{"key": "spravyeurnet", "profile": eur}], root=tmp_path)[0].skip)


def test_rr_z_dvojice_tp_sl(tmp_path):
    """94_A A1: RR = tpAtrMult/slAtrMult (IVB) a atrTpMult/atrSlMult (NQ Precision); pod 0,5 sa nespúšťa."""
    def prof(name, inst, **data):
        p = tmp_path / f"{name}.json"
        p.write_text(json.dumps({"_instrument": inst, "_timeframe": "5m", **data}), encoding="utf-8")
        return str(p)

    jobs = lg.plan([{"key": "ivb", "profile": prof("IVB_LO", "mnq_databento", tpAtrMult=0.5, slAtrMult=4.0)},
                    {"key": "ivb", "profile": prof("IVB_OK", "mnq_databento", tpAtrMult=2.0, slAtrMult=4.0)},
                    {"key": "nqprecmgc", "profile": prof("NQP_LO", "mgc_databento", atrTpMult=0.3, atrSlMult=2.2)},
                    {"key": "nqprecmgc", "profile": prof("NQP_OK", "mgc_databento", atrTpMult=1.0, atrSlMult=1.0)}],
                   root=tmp_path)
    assert not jobs[0].runnable and "RR 0.125 < 0.5" in " ".join(jobs[0].skip)
    assert jobs[1].runnable, jobs[1].skip
    assert not jobs[2].runnable and "atrTpMult/atrSlMult" in " ".join(jobs[2].skip)
    assert jobs[3].runnable, jobs[3].skip


def test_zoznam_profilov(tmp_path):
    f = tmp_path / "z.json"
    f.write_text(json.dumps({"source": "git 4929f9510^", "profiles": [
        {"key": "noanet", "profile": "SMERNICE_CS_NOA_1", "fixture": [str(f)]}, "crt=c.json"]}), encoding="utf-8")
    items, src = lg.load_list(str(f))
    assert src == "git 4929f9510^" and items[0]["profile"] == str(f) and items[1] == {"key": "crt", "profile": "c.json"}
    assert lg.load_list("a=x.json,b=y.json")[0] == [{"key": "a", "profile": "x.json"}, {"key": "b", "profile": "y.json"}]


def test_krok_1_len_vnutri_l_a_parita():
    for m in rg.MARKETS:
        a, b = lg.step1_window(m)
        assert rg.zones(f"{a}-{b}", m) == ["L"]
    assert lg._parity_keys("noanet") == ("noa", "noanet")
    assert lg._parity_keys("noaneteod") == ("noa", "noanet")                 # EOD: C# základ bez EOD
    assert lg._parity_keys("crt") is None
    calls = {}

    def la(key, a, b, profile, roll_adjust):
        calls["la"] = (a, b, roll_adjust)
        return {"status": "OK", "cuts": [1, 2], "diffs": []}

    def par(py, cs, profile, ex, tf, a, b, roll_adjust):
        calls["par"] = (py, cs, ex, tf, a, b, roll_adjust)
        return {"mismatches": [], "counts": {"entries": 5}}

    job = _job()
    r = lg.run_step1(job, lookahead=la, parity=par)
    assert r["passed"] is True and calls["par"][:4] == ("noa", "noanet", "mnq", 5)
    assert rg.zones(f"{calls['la'][0]}-{calls['la'][1]}", "MNQ") == ["L"]
    # utnutie aj parita idú v režime hypotézy (U5.2 bod 6)
    mode = rg.roll_adjust_for(job.hypothesis, None, key=job.key, pair=job.pair)
    assert calls["la"][2] == calls["par"][6] == r["roll_adjust"] == mode
    assert lg.run_step1(_job(), lookahead=lambda *a, **k: {"status": "LOOKAHEAD"}, parity=par)["passed"] is False
    assert lg.run_step1(_job(), lookahead=la, parity=lambda *a, **k: {"mismatches": [1]})["passed"] is False

    def boom(*a, **k):
        raise SystemExit("v zadanom okne nie sú žiadne bary")

    assert lg.run_step1(_job(), lookahead=la, parity=boom)["passed"] is None     # nezmerané, nie prešlo
    assert lg.run_step1(_job(key="crt"), lookahead=la)["parity"] is None


def test_davka_zapise_do_registra_len_s_hlavickou(tmp_path):
    hyp = "legacy-noa"
    rg.append(hyp, {"source": "legacy", "key": "noa", "n": 100}, tmp_path)
    job = _job()
    job.config_id = rg.config_of("noanet", "MNQ/USD", "5m", job.params)

    def worker(j, ctx):
        assert ctx["N"] >= 100
        rep = _rep()
        rep.extra = {"step3_pf": 1.3, "step3_trades": 400, "step3_years": _ROKY_OK, "cost": 0.01,
                     "t2": {"tp_touch_share": 0.1, "pf_after": 1.2}, "pre_reference": {"pf": 1.1, "trades": 300}}
        return {"job": {}, "step1": {"key": j.key, "passed": True, "window": "x"}, "report": rep,
                "windows": rg.l_windows("MNQ")}

    # bez hlavičky sa nespustí nič
    out = lg.run([job], root=tmp_path, worker=worker, log=lambda *_: None)
    assert out == [] and "chýba hlavička" in job.skip[-1]
    job.skip.clear()
    (tmp_path / f"{hyp}.md").write_text(lg.header_text(hyp, [job]), encoding="utf-8")
    out = lg.run([job], root=tmp_path, worker=worker, log=lambda *_: None, require=lambda h, r: None)
    assert out[0]["status"]["status"] == "🟡", out[0]["status"]
    ev = rg.events(hyp, "robust", tmp_path)[-1]
    assert ev["krok10"]["profile"] == "P1" and ev["pre_reference"]["pf"] == 1.1 and ev["config_id"] == job.config_id
    assert rg.events(hyp, "step1", tmp_path)[-1]["config_id"] == job.config_id
    # konfigurácia mimo „## Krok 10“ sa nespustí
    iny = _job(config_id="0" * 16)
    assert lg.run([iny], root=tmp_path, worker=worker, log=lambda *_: None, require=lambda h, r: None) == []
    assert "nie je v „## Krok 10“" in iny.skip[-1]


def test_verdikty_smernice_7(tmp_path):
    rg.append("legacy-tks", {"source": "legacy", "key": "tks", "n": 10}, tmp_path)
    rows = lg.verdict_rows(tmp_path)
    tks = [r for r in rows if r["key"] == "tksnet"][0]
    assert tks["status"] == "❌" and tks["registered"] and tks["hypothesis"] == "legacy-tks"
    assert not [r for r in rows if r["key"] == "noamgcnet"][0]["registered"]
    n = lg.apply_verdicts(rows, tmp_path)
    assert n == sum(1 for r in rows if r["registered"]) and n >= 3
    assert not [r for r in lg.verdict_rows(tmp_path) if r["hypothesis"] == "legacy-tks"]      # raz


# -- kolo 2 (68_C) -------------------------------------------------------------- #

def test_c1_parita_konci_poslednym_dnom_l():
    """`compare` berie `date_to` vrátane celého dňa: posiela sa posledný deň L, nikdy prvý deň trezoru / roka A."""
    from datetime import date, timedelta

    for m in ("MGC", "ES", "6E", "MNQ"):
        seen = {}

        def par(py, cs, profile, ex, tf, a, b, **k):
            seen["to"] = b
            return {"mismatches": []}

        job = _job(market=m, pair={"MGC": "MGC/USD", "ES": "ES/USD", "6E": "6E/USD", "MNQ": "MNQ/USD"}[m])
        lg.run_step1(job, lookahead=lambda *a, **k: {"status": "OK"}, parity=par)
        posledny = date.fromisoformat(rg.MARKETS[m].L[1])
        assert date.fromisoformat(seen["to"]) == posledny, (m, seen)
        assert date.fromisoformat(seen["to"]) + timedelta(days=1) <= date.fromisoformat(rg.periods(m)["A"][0].isoformat()) \
            or m == "6E" or m == "MNQ"
        assert rg.zones(f"{seen['to'].replace('-', '')}-"
                        f"{(posledny + timedelta(days=1)).strftime('%Y%m%d')}", m) == ["L"]


def test_c2_krok10_odmietne_pred_behom(tmp_path, monkeypatch):
    hyp = _reg(tmp_path)
    ok, zly = _cid({"a": 1}), "0" * 16
    tr = "20190601-20200601"
    # cli run / webapp / hub: check_run_request so zdrojom a konfiguráciou
    monkeypatch.setattr(rg, "require_header", lambda *a, **k: None)          # hlavička tu nie je úplná ani v gite
    rg.check_run_request(tr, "MNQ/USD", {"hypothesis": hyp}, config=ok, root=tmp_path)
    with pytest.raises(rg.RegisterError, match="nie je v"):
        rg.check_run_request(tr, "MNQ/USD", {"hypothesis": hyp}, config=zly, root=tmp_path)
    for src in ("grid", "hyperopt", "plateau", "study"):
        with pytest.raises(rg.RegisterError, match="bez hľadania"):
            rg.check_run_request(tr, "MNQ/USD", {"hypothesis": hyp, "source": src}, config=ok, root=tmp_path)
    with pytest.raises(rg.RegisterError, match="8c"):
        rg.check_krok10(hyp, config=ok, other_market=True, root=tmp_path)
    with pytest.raises(rg.RegisterError, match="bez odtlačku"):
        rg.check_krok10(hyp, root=tmp_path, need_config=True)
    rg.check_krok10("bez-hlavicky", source="grid", root=tmp_path)            # bežná hypotéza: nič
    # robust / step1 / WF s reoptimalizáciou do registra: len konfigurácia z hlavičky, WF len pevný
    with pytest.raises(rg.RegisterError):
        rg.append_event(hyp, "robust", {"config_id": zly, "pf": 1.2}, tmp_path)
    with pytest.raises(rg.RegisterError):
        rg.append_event(hyp, "step1", {"config_id": zly, "passed": True}, tmp_path)
    with pytest.raises(rg.RegisterError, match="pevnou"):
        rg.append_event(hyp, "wf_result", {"gates": {}, "fixed": False}, tmp_path)
    rg.append_event(hyp, "wf_result", {"gates": {}, "fixed": True, "config_id": ok}, tmp_path)
    # legacy-* bez hlavičky kroku 10: robust ani step1 nejde
    rg.append("legacy-y", {"source": "legacy", "key": "y", "n": 5}, tmp_path)
    with pytest.raises(rg.RegisterError, match="krok 10"):
        rg.append_event("legacy-y", "robust", {"config_id": ok}, tmp_path)


def test_c2_walkforward_a_robust_cli(tmp_path, monkeypatch, capsys):
    from tester import walkforward as wf

    hyp = _reg(tmp_path)
    monkeypatch.setattr(rg, "REGISTER_DIR", tmp_path)
    with pytest.raises(SystemExit):        # krok 10 nemá mriežku: WF s --param (reoptimalizácia) sa odmietne
        wf.main(["--hypothesis", hyp, "--strategy", "noanet", "--instrument", "mnq_databento", "--param", "volMult=1:2:0.5",
                 "--dry-run"])
    prof = tmp_path / "p.json"
    prof.write_text(json.dumps({"_instrument": "mnq_databento", "_timeframe": "5m", "volMult": 2.5}), encoding="utf-8")
    # robust s konfiguráciou mimo hlavičky skončí ešte pred načítaním dát
    assert robust.main(["--hypothesis", hyp, "--strategy", "noanet", "--profile", str(prof), "--pair", "MNQ/USD",
                        "--timeframe", "5m"]) == 2
    assert "nie je v" in capsys.readouterr().out
    assert robust.main(["--hypothesis", hyp, "--profile", str(prof)]) == 2          # bez _strategy a --strategy
    assert "_strategy" in capsys.readouterr().out


def test_c4_verdikt_cli_a_apply_raz(tmp_path):
    rg.append("legacy-ibsentry", {"source": "legacy", "key": "ibsentry", "n": 10}, tmp_path)
    rows = [r for r in lg.verdict_rows(tmp_path) if r["hypothesis"] == "legacy-ibsentry"]
    assert rows and all(r["status"] == "⚠" for r in rows if r["key"] == "ibsentrynet")
    lg.apply_verdicts(rows, tmp_path)
    assert lg.main(["--root", str(tmp_path), "verdict", "--hypothesis", "legacy-ibsentry", "--key", "ibsentrynet",
                    "--clear", "--reason", "T1 prešiel", "--source", "T1"]) == 0
    assert rg.events("legacy-ibsentry", "verdict", tmp_path)[-1]["status"] == ""
    # opätovný --apply ⚠ „do T1“ nevráti (kľúč už verdikt má)
    assert not [r for r in lg.verdict_rows(tmp_path) if r["hypothesis"] == "legacy-ibsentry"]
    assert lg.main(["--root", str(tmp_path), "verdict", "--hypothesis", "legacy-nic", "--key", "x", "--status", "❌",
                    "--reason", "r", "--source", "s"]) == 2


def test_c5_vynimka_spravy_v_hlavicke(tmp_path):
    text = lg.header_text("legacy-spravy", [_job(key="spravynet", family="spravy", hypothesis="legacy-spravy",
                                                 market="MGC", pair="MGC/USD")])
    assert rg.header_problems(text) == []
    (tmp_path / "legacy-spravy.md").write_text(text, encoding="utf-8")
    assert rg.header_flags("legacy-spravy", tmp_path)["few_trades"]
    (tmp_path / "legacy-noa.md").write_text(lg.header_text("legacy-noa", [_job()]), encoding="utf-8")
    assert not rg.header_flags("legacy-noa", tmp_path)["few_trades"]


def test_c6_zoznam_v_repe():
    from tradebot.core.paths import REPO

    items, src = lg.load_list(str(REPO / "docs/audity/2026-11-27-smernica-v2/krok10_profily.json"))
    assert len(items) == 41 and "4929f9510^" in src and all(i.get("sha256") for i in items)
    eur = [i for i in items if i["key"] == "spravyeurnet"][0]
    assert "spravyeur" in eur["profile"] and "_tester" not in eur["profile"]


def test_c9_vysledok_ide_cez_proces():
    import pickle

    res = {"job": {}, "report": _rep(), "step1": {"passed": True}}
    assert pickle.loads(pickle.dumps(res))["report"].total["pf"] == 1.3
    assert pickle.loads(pickle.dumps(_job())).config_id == _job().config_id


def test_t1_t4b_verdikty():
    def beh(pfs, pnls):
        def run(profile, key, pair, windows, over, roll_adjust):
            run.over = over
            return {"pf": pfs[key], "trades": 300, "windows": [{"window": w, "pnl": p} for w, p in zip(windows, pnls[key])]}
        return run

    dobre = beh({"ibsentrynet": 1.2, "ibsentrymymnet": 1.15}, {"ibsentrynet": [1, 1, -1], "ibsentrymymnet": [1, -1, 1]})
    r = lg.t1(dobre)
    assert r["passed"] and {v["status"] for v in r["verdicts"]} == {""} and len(r["verdicts"]) == 5
    assert all(v["hypothesis"] == "legacy-ibsentry" for v in r["verdicts"])
    mnq = r["markets"][0]
    assert any(z.startswith("imbMaxDistTicks: 40 → 27") for z in mnq["scaled"])         # 40 × 0,686 = 27,4
    assert any(z.startswith("minImbSizePoints: 8 → 5.488") for z in mnq["scaled"])
    assert not r["markets"][1]["scaled"]                     # MYM profil má prahy v ATR — nič sa neprepočíta
    zle = beh({"ibsentrynet": 1.2, "ibsentrymymnet": 1.15}, {"ibsentrynet": [1, -1, -1], "ibsentrymymnet": [1, 1, 1]})
    assert {v["status"] for v in lg.t1(zle)["verdicts"]} == {"❌"}
    assert {v["status"] for v in lg.t1(beh({"ibsentrynet": 1.10 - E, "ibsentrymymnet": 2.0},
                                           {"ibsentrynet": [1, 1, 1], "ibsentrymymnet": [1, 1, 1]}))["verdicts"]} == {"❌"}
    for pf, st in ((0.99, "❌"), (1.0, "⏳"), (1.03 - E, "⏳"), (1.03, "")):
        v = lg.t4b(lambda *a, pf=pf, **k: {"pf": pf, "trades": 500, "windows": []})["verdicts"]
        assert [x["status"] for x in v] == [st] and v[0]["key"] == "orb15es" and v[0]["hypothesis"] == "legacy-orb15"
    for t in (*lg.T1, lg.T4B):                 # okná T1 aj T4b sú celé v L (nikdy trezor ani rok A)
        rg.check_windows(t["windows"], t["market"], "T")


def test_t1_t4b_v_rezime_hypotezy(tmp_path, monkeypatch):
    """U5.2 plán zvyšku, úloha 3: T1/T4b idú v režime `--roll-adjust` legacy rodiny; `on` len so `roll_adjusted`."""
    from types import SimpleNamespace

    import tradebot.adapters.multicharts.emulator as emu

    seen: dict = {}

    def run(profile, key, pair, windows, over, roll_adjust):
        seen[key] = roll_adjust
        return {"pf": 1.2, "trades": 300, "roll_adjust": roll_adjust,
                "windows": [{"window": w, "pnl": 1} for w in windows]}

    v = lg.t4b(run, root=tmp_path)["verdicts"][0]
    assert seen["orb15es"] == "on"                                   # nová rodina: predvolené on
    assert v["reason"].endswith("--roll-adjust on")                  # verdikt nesie režim, z ktorého je PF
    rg.append("legacy-orb15", {"source": "legacy", "key": "orb15es", "pair": "ES/USD", "n": 10}, tmp_path)
    lg.t4b(run, root=tmp_path)
    assert seen["orb15es"] == "off"                                  # rodina s pokusmi off drží off
    lg.t1(run, root=tmp_path)
    assert seen["ibsentrynet"] == seen["ibsentrymymnet"] == "on"     # bez príznaku režim nekontroluje

    calls: list = []

    def emulate(cfg, inst, m1, tf, **k):
        calls.append((k["roll_adjust"], k["blocked"]))
        return SimpleNamespace(trades=[]), None

    monkeypatch.setattr(emu, "emulate", emulate)
    t, t1m = lg.T4B, lg.T1[0]
    on = lg.emulate_windows(t["profile"], t["key"], t["pair"], t["windows"][:1], m1=object(), roll_adjust="on")
    assert on["roll_adjust"] == "on" and calls[-1] == ("on", [])     # back-adjust: okná rollu auto nedá
    off = lg.emulate_windows(t["profile"], t["key"], t["pair"], t["windows"][:1], m1=object(), roll_adjust="off")
    assert off["roll_adjust"] == "off" and calls[-1][0] == "off" and calls[-1][1]   # orb15es číta predošlú seansu
    bez = lg.emulate_windows(t1m["profile"], t1m["key"], t1m["pair"], t1m["windows"][:1], m1=object(),
                             roll_adjust="on")
    assert bez["roll_adjust"] == "off" and calls[-1][0] == "off"     # ibsentrynet bez roll_adjusted


# -- kolo 3 (73_B): stav na stránku a do webapp ----------------------------------- #

def test_report_a_webapp_len_metadata(tmp_path):
    root = tmp_path / "reg"
    root.mkdir()
    rg.append("legacy-noa", {"source": "legacy", "key": "noa", "n": 10}, root)
    prof = tmp_path / "P.json"
    orig = {"_strategy": "noanet", "_instrument": "mnq_databento", "_timeframe": "5m", "_title": "stary · posl. rok PF 9",
            "volMult": 2.5}
    prof.write_text(json.dumps(orig), encoding="utf-8")
    item = {"key": "noanet", "profile": str(prof), "origin": "tester/profiles/P.json"}
    cid = lg.plan_one(item, root=root).config_id
    _hdr(root, "legacy-noa", [cid])
    overfit.record_robust("legacy-noa", _rep(), cost=0.01, root=root, fee_mult=2.0, windows=rg.l_windows("MNQ"),
                          market="MNQ", config={"key": "noanet", "pair": "MNQ/USD", "tf": "5m",
                                                "params": lg.plan_one(item, root=root).params},
                          extra={"step3_pf": 1.3, "step3_trades": 400, "step3_years": _ROKY_OK, "wr": 41.0,
                                 "t2": {"tp_touch_share": 0.1, "pf_after": 1.2}, "pre_reference": {"pf": 1.1, "trades": 50}})
    rg.append_event("legacy-noa", "step1", {"key": "noanet", "config_id": cid, "passed": True}, root)
    rows = lg.report([item], root=root)
    r = rows[0]
    assert r["status"] == "🟡" and r["pf"] == 1.3 and r["pf_pre"] == 1.1 and r["run"]
    # nespustený profil s ❌ kľúča: stav z registra aj bez udalostí konfigurácie (verdikt podľa kľúča)
    rg.append_event("legacy-noa", "verdict", {"key": "noaneteod", "status": "❌", "reason": "r", "source": "§7"}, root)
    p2 = tmp_path / "P2.json"
    p2.write_text(json.dumps({k: v for k, v in orig.items() if k != "_strategy"}), encoding="utf-8")
    r2 = lg.report([{**item, "key": "noaneteod", "profile": str(p2)}], root=root)[0]
    assert r2["status"] == "❌" and not r2["run"]
    # webapp: mení sa len _title, _robust, _krok10; profil sa obnoví z gitu, ak chýba; výber dostane meno
    repo = tmp_path / "repo"
    sel = tmp_path / "vyber.json"
    sel.write_text(json.dumps({"strategies": {"noanet": ["ZAKLAD_MNQ"]}}), encoding="utf-8")
    lg.publish_webapp(rows, root=root, repo=repo, selection=sel, origin_text=lambda row: json.dumps(orig), write=True,
                      log=lambda *_: None)
    d = json.loads((repo / "tester/profiles/P.json").read_text(encoding="utf-8"))
    assert {k: v for k, v in d.items() if not k.startswith("_")} == {"volMult": 2.5}
    assert d["_title"].startswith("KROK 10 🟡") and "posl. rok" not in d["_title"] and d["_krok10"]["old_title"]
    assert d["_robust"]["source"] == "register" and d["_robust"]["status"] == "🟡"
    from tester.webapp.api.catalog import v2_view          # čísla z titulu webapp nečíta (§13), stav je z registra

    assert v2_view(d["_robust"])["stav"] == "🟡"
    assert json.loads(sel.read_text(encoding="utf-8"))["strategies"]["noanet"] == ["ZAKLAD_MNQ", "P"]
    # zmenené parametre profilu = odmietnuté, nič sa neprepíše
    d["volMult"] = 3.0
    (repo / "tester/profiles/P.json").write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(RuntimeError, match="parametre"):
        lg.publish_webapp(rows, root=root, repo=repo, selection=sel, origin_text=lambda row: json.dumps(orig),
                          write=True, log=lambda *_: None)


def test_davka_na_hube_meria_vzdialene_a_zapisuje_lokalne(tmp_path):
    """`run --remote`: zadania merania idú na hub všetky hneď, register zapíše zadávateľ v poradí zoznamu."""
    hyp = "legacy-noa"
    rg.append(hyp, {"source": "legacy", "key": "noa", "n": 100}, tmp_path)
    prof = tmp_path / "p.json"
    prof.write_text(json.dumps({"_strategy": "noanet", "a": 1}), encoding="utf-8")
    job = _job(profile=str(prof))
    job.config_id = rg.config_of("noanet", "MNQ/USD", "5m", job.params)
    (tmp_path / f"{hyp}.md").write_text(lg.header_text(hyp, [job]), encoding="utf-8")

    class Batch:
        def __init__(self):
            self.added, self.taken = {}, []

        def add(self, key, payload):
            assert not self.taken          # všetko sa zadá pred prvým výsledkom
            self.added[key] = payload

        def result(self, key):
            self.taken.append(key)
            return {"measurement": {"m": key}, "job": {"agent": "srvnas"}}

    seen = []

    def worker(j, ctx, measurement=None):
        seen.append(measurement())
        rep = _rep()
        rep.extra = {"step3_pf": 1.3, "step3_trades": 400, "step3_years": _ROKY_OK, "cost": 0.01,
                     "t2": {"tp_touch_share": 0.1, "pf_after": 1.2}, "pre_reference": {"pf": 1.1, "trades": 300}}
        return {"job": {}, "step1": {"key": j.key, "passed": True, "window": "x"}, "report": rep,
                "windows": rg.l_windows("MNQ")}

    b = Batch()
    out = lg.run([job], root=tmp_path, worker=worker, log=lambda *_: None, require=lambda h, r: None, remote=b)
    s = b.added[0]["settings"]
    assert s["robust"] and s["windows"] == rg.l_windows("MNQ") and s["strategy"] == "noanet"
    assert s["fill"] is None and s["skip_roll"] == "auto" and s["fee_mult"] == 2.0 and s["nulltest"] is None
    assert b.added[0]["params"] == {"_strategy": "noanet", "a": 1}
    assert b.taken == [0] and seen[0]["measurement"] == {"m": 0}
    assert out[0]["status"]["status"] == "🟡"
    assert rg.events(hyp, "robust", tmp_path)[-1]["config_id"] == job.config_id


def test_run_job_s_meranim_z_hubu_overi_data():
    """Meranie z hubu ide do `robustness(measurement=…)` len s tými istými 1m dátami ako u zadávateľa."""
    import pandas as pd

    okna = rg.l_windows("MNQ")
    od = pd.Timestamp(okna[0].split("-")[0], tz="UTC")
    m1 = pd.DataFrame({"date": pd.date_range(od, periods=50, freq="1min"), "open": 1.0, "high": 1.0, "low": 1.0,
                       "close": 1.0, "volume": 1.0})
    st = robust.data_stamp(m1, okna)
    seen = {}

    def fake_rob(*a, **kw):
        seen.update(kw)
        return _rep()

    def step1(j):
        return {"passed": True}

    res = lg.run_job(_job(), {"N": 5, "N_eff": 2}, robustness_fn=fake_rob, step1_fn=step1, m1=m1,
                     measurement=lambda: {"measurement": {"x": 1}, "data": st, "job": {"agent": "srvnas"}})
    assert "error" not in res and seen["measurement"] == {"x": 1} and res["hub"]["agent"] == "srvnas"
    assert seen["fill"] is None and seen["skip_roll"] == "auto" and seen["windows"] == okna
    res = lg.run_job(_job(), {"N": 5, "N_eff": 2}, robustness_fn=fake_rob, step1_fn=step1, m1=m1,
                     measurement=lambda: {"measurement": {"x": 1}, "data": {**st, "sha256": "iny"},
                                          "job": {"agent": "srvnas"}})
    assert "líšia" in res["error"] and "report" not in res
