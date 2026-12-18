"""Automat smernice (`tester.smernica.pipeline`): zadanie z hlavičky, pevné poradie krokov, rovnaké príkazy pri
rovnakom zadaní a pokračovanie po páde tam, kde skončil (register je pravda, stav na disku len skracuje)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from tester import register as rg
from tester.legacy_gate import run_step1 as _REAL_STEP1
from tester.smernica import pipeline as pp
from tester.smernica.rules import RULES_VERSION

HYP = "mnq-vwapdrift"


@pytest.fixture
def reg(tmp_path: Path) -> Path:
    root = tmp_path / "register"
    root.mkdir()
    shutil.copy(rg.header_path(HYP), root / f"{HYP}.md")
    return root


class FakeStore:
    def __init__(self) -> None:
        self.runs: dict[str, dict[str, Any]] = {}

    def get(self, run_id: str) -> dict[str, Any] | None:
        return self.runs.get(run_id)


class FakeTester:
    """Namiesto príkazov testera zapíše do registra to, čo by zapísali ony. `crash_at` = príkaz, ktorý raz zlyhá."""

    def __init__(self, root: Path, store: FakeStore, *, crash_at: str | None = None, wf_pass: bool = True,
                 base_pf: float = 1.4) -> None:
        self.root, self.store = root, store
        self.calls: list[list[str]] = []
        self.crash_at = crash_at
        self.wf_pass = wf_pass
        self.base_pf = base_pf

    def __call__(self, argv, log: Path) -> tuple[int, str]:
        argv = list(argv)
        cmd = argv[0] if argv[0] != "tester.webapp.cli" else argv[1]
        if self.crash_at == cmd:
            self.crash_at = None
            return 2, "hub nedostupný"
        self.calls.append(argv)

        def opt(name: str) -> str:
            return argv[argv.index(name) + 1]

        if cmd == "tester.smernica":
            assert argv[1:] == ["step1", HYP]
            pp.step1(HYP, self.root)
            return 0, "{}"
        if cmd == "tester.robust":
            prof = opt("--profile")
            kand = "kandidat" in prof
            pf3 = 1.4 if kand else self.base_pf
            n3 = 400 if kand or self.base_pf else 0
            rg.append_event(HYP, "robust", {"profile": str(Path(prof).resolve()), "pf": pf3, "step3_pf": pf3,
                                            "trades": n3, "step3_trades": n3,
                                            "config_id": "kand" if kand else "zaklad"}, self.root)
            return 0, "ok"
        if cmd == "hyperopt":
            run_id = f"ho-{opt('--timeframe')}"
            pf = 1.5 if opt("--timeframe") == "5m" else 1.3
            self.store.runs[run_id] = {"result": {"profit_factor": pf},
                                       "params": {"slPointsLong": 70, "tpPointsLong": 50}}
            with open(self.root / f"{HYP}.jsonl", "a", encoding="utf-8") as f:     # epochy do registra
                f.write(json.dumps({"key": "vwapdrift", "source": "hyperopt", "run": run_id, "epoch": 1,
                                    "tf": opt("--timeframe"), "params": {}, "pf": pf}) + "\n")
            return 0, f"okolie vitaza:   python -m tester.webapp.cli plateau {run_id}\n"
        if cmd == "plateau":
            rg.append_event(HYP, "robust", {"plateau": True, "partial": True, "center_run": argv[2],
                                            "config_id": "kand"}, self.root)
            return 0, "plato V2: PRESLO"
        if cmd == "tester.walkforward":
            rg.append_event(HYP, "wf_result", {"gates": {"passed": self.wf_pass, "mode": "walkforward_v2"}},
                            self.root)
            return (0 if self.wf_pass else 1), "wf"
        raise AssertionError(f"neočakávaný príkaz {argv}")


def _pipeline(reg: Path, tmp_path: Path, tester: FakeTester, monkeypatch, stop_after: str = "krok6") -> pp.Pipeline:
    # skutočný krok 1 s falošným utnutím a paritou: job automatu musí mať všetky polia
    def step1(job, **k):
        return _REAL_STEP1(job, lookahead=lambda *a, **kw: {"status": "OK"}, parity=lambda *a, **kw: {"mismatches": []},
                    **k)

    monkeypatch.setattr("tester.legacy_gate.run_step1", step1)
    p = pp.Pipeline(HYP, executor=tester, committer=None, root=reg, work=tmp_path / "work", store=tester.store)
    # kroky po krok6 potrebujú stav registra s bránami — tu sa zastaví ⏳, aby test ostal pri automate
    monkeypatch.setattr(p, "krok9", lambda: ("stop", "test: koniec po kroku 6"))
    monkeypatch.setattr(p, "stav", lambda: ("done", "stav ⏳"))
    return p


def test_rel_nezavisi_od_pracovneho_adresara(tmp_path: Path, monkeypatch):
    """Hub nemusí bežať z koreňa: relatívna cesta profilu je voči koreňu repozitára (úloha 10 plánu zvyšku U5.2)."""
    rel = "tradebot/strategies/vwapdrift/configs/ZAKLAD_MNQ.json"
    for cwd in (Path(pp.REPO) / "tester" / "tests", tmp_path):      # podadresár repozitára chybu ukáže, tmp nie
        monkeypatch.chdir(cwd)
        assert pp._rel(rel) == rel and pp._rel(Path(pp.REPO) / rel) == rel, cwd


def test_zadanie_z_hlavicky():
    s = pp.spec_of(HYP)
    assert (s.key, s.market, s.pair, s.timeframe) == ("vwapdrift", "MNQ", "MNQ/USD", "5m")
    assert pp.param_specs(s.grid, s.ties) == {"slPointsLong": "60:100:10@abs", "tpPointsLong": "40:80:10@abs",
                                              "tpPointsShort": "40:80:10@abs"}
    assert s.ties == (("slPointsShort", "slPointsLong"),)
    assert s.rr == (("tpPointsLong", "slPointsLong"), ("tpPointsShort", "slPointsShort"))
    assert s.seed == pp.seed_of(HYP) == pp.spec_of(HYP).seed


def test_rovnake_zadanie_rovnake_prikazy(reg: Path, tmp_path: Path, monkeypatch):
    runs = []
    for i in range(2):
        r = tmp_path / f"r{i}"
        shutil.copytree(reg, r)
        t = FakeTester(r, FakeStore())
        out = _pipeline(r, tmp_path / f"w{i}", t, monkeypatch).run()
        assert out.status == "stop" and out.step == "krok9"
        runs.append([[x.replace(str(tmp_path / f"w{i}"), "W").replace(str(r), "R") for x in c] for c in t.calls])
    assert runs[0] == runs[1]
    ho = [c for c in runs[0] if c[1] == "hyperopt"]
    assert [c[c.index("--timeframe") + 1] for c in ho] == ["3m", "5m"]           # TF z mriežky, každý raz
    assert all("--seed" in c and c[c.index("--seed") + 1] == str(pp.seed_of(HYP)) for c in ho)
    assert all(c[c.index("--min-trades") + 1] == "50" for c in ho)            # §16: dno ladenia = brána 50/rok


def test_pokracuje_po_pade_tam_kde_skoncil(reg: Path, tmp_path: Path, monkeypatch):
    t = FakeTester(reg, FakeStore(), crash_at="tester.walkforward")
    out = _pipeline(reg, tmp_path, t, monkeypatch).run()
    assert out.status == "error" and out.step == "krok6" and "hub nedostupný" in out.reason
    pred = len(t.calls)
    # nový proces automatu (reštart hubu): stav sa načíta z disku, hotové kroky sa nespúšťajú znova
    out = _pipeline(reg, tmp_path, t, monkeypatch).run()
    assert out.step == "krok9"
    assert [c[0] for c in t.calls[pred:]] == ["tester.walkforward"]
    # aj bez stavu na disku (zmazaný adresár): kroky s verdiktom v registri sa nespúšťajú znova
    shutil.rmtree(tmp_path / "work" / HYP)
    pred = len(t.calls)
    out = _pipeline(reg, tmp_path, t, monkeypatch).run()
    assert t.calls[pred:] == [] and out.step == "krok9"          # hyperopt sa obnoví z epoch v registri


def test_walk_forward_neprejde_je_koniec(reg: Path, tmp_path: Path, monkeypatch):
    t = FakeTester(reg, FakeStore(), wf_pass=False)
    out = _pipeline(reg, tmp_path, t, monkeypatch).run()
    assert out.status == "fail" and out.step == "krok6"
    pred = len(t.calls)
    out = _pipeline(reg, tmp_path, t, monkeypatch).run()           # ❌ ostáva, nič sa nespúšťa
    assert out.status == "fail" and len(t.calls) == pred
    st = json.loads((tmp_path / "work" / HYP / "state.json").read_text(encoding="utf-8"))
    assert st["steps"]["krok6"]["status"] == "fail" and st["rules"] == RULES_VERSION


@pytest.mark.parametrize("base_pf", [0.80, 1.10])
def test_krok3_len_meria_vychodisko(reg: Path, tmp_path: Path, monkeypatch, base_pf: float):
    """§14 (5. 12. 2026): krok 3 pod 0,95 aj pod 1,15 hypotézu nezastaví — ide do kroku 4."""
    t = FakeTester(reg, FakeStore(), base_pf=base_pf)
    out = _pipeline(reg, tmp_path, t, monkeypatch).run()
    assert out.step == "krok9"
    assert "hyperopt" in [c[1] for c in t.calls if c[0] == "tester.webapp.cli"]
    st = json.loads((tmp_path / "work" / HYP / "state.json").read_text(encoding="utf-8"))
    assert st["steps"]["krok3"]["status"] == "done" and "meranie východiska" in st["steps"]["krok3"]["reason"]


def test_krok3_bez_obchodov_je_stop_nie_hladanie(reg: Path, tmp_path: Path, monkeypatch):
    """99_A A3: krok 3 bez obchodov (PF 0, 0 obchodov) = meranie neprebehlo — stop, nie ❌ a nie hľadanie."""
    t = FakeTester(reg, FakeStore(), base_pf=0.0)
    out = _pipeline(reg, tmp_path, t, monkeypatch).run()
    assert out.status == "stop" and out.step == "krok3" and "meranie neprebehlo" in out.reason
    assert "hyperopt" not in [c[1] for c in t.calls if c[0] == "tester.webapp.cli"]


def test_stara_zastavka_kroku3_pokracuje_krokom4(reg: Path, tmp_path: Path, monkeypatch):
    """Hypotéza zastavená krokom 3 podľa V2-13 pokračuje novým zadaním: zastávka sa prepočíta, robust sa nespúšťa."""
    t = FakeTester(reg, FakeStore(), base_pf=1.0)
    p = _pipeline(reg, tmp_path, t, monkeypatch)
    p.krok1()
    p.state.mark("krok1", "done", "krok 1 prešiel")
    p.krok3()                                        # udalosť robust ZAKLADu v registri
    p.state.mark("krok3", "stop", "krok 3: PF 1.0 < 1,15 na L — rýchly filter, ďalej nejde (⏳)")
    pred = len(t.calls)
    out = _pipeline(reg, tmp_path, t, monkeypatch).run()
    assert out.step == "krok9"
    assert "tester.robust" not in [c[0] for c in t.calls[pred:pred + 1]]
    assert t.calls[pred][:2] == ["tester.webapp.cli", "hyperopt"]


def test_prepocet_profilu_pre_iny_trh():
    home = {"slPoints": 80, "tpPoints": 40.0, "mode": "x", "riskDollar": 100}
    other = {"slPoints": 20, "tpPoints": 10.0, "mode": "x", "riskDollar": 100}
    out = pp.scale_profile({"slPoints": 70, "tpPoints": 50.0, "mode": "y", "_comment": "c"}, home, other)
    assert out == {"slPoints": 18, "tpPoints": 12.5, "mode": "y", "riskDollar": 100}


def test_trezor_po_restarte_nevola_druhy_beh(reg: Path, tmp_path: Path):
    """Otvorenie trezoru je v `vaults.json` a beh v registri, stav na disku chýba: automat len vyhodnotí ten beh."""
    s = pp.spec_of(HYP, reg)
    rg.save_vaults({"version": 1, "wf": {}, "markets": {s.market: {"opened": [{"hypothesis": HYP, "vault": "B"}]}}},
                   reg)
    rg.append_event(HYP, "vault_run", {"market": s.market, "vault": "B", "run": "beh-b"}, reg)
    calls: list[list[str]] = []

    def executor(argv, log):
        calls.append(list(argv))
        data = rg.load_vaults(reg)
        data["markets"][s.market]["opened"][0]["result"] = {"status": "🟡", "t": 2.1, "t_req": 1.9}
        rg.save_vaults(data, reg)
        return 0, "ok"

    p = pp.Pipeline(HYP, executor=executor, committer=None, root=reg, work=tmp_path / "work", store=FakeStore())
    assert p.krok8b()[0] == "done"
    assert calls == [["tester.vault", "beh-b", "--hypothesis", HYP]]           # žiadny druhý `cli run --vault B`
    assert p.krok8b()[0] == "done" and len(calls) == 1                          # vyhodnotené = nič sa nespúšťa


def test_trezor_otvoreny_bez_behu_rozhoduje_pouzivatel(reg: Path, tmp_path: Path):
    s = pp.spec_of(HYP, reg)
    rg.save_vaults({"version": 1, "wf": {}, "markets": {s.market: {"opened": [{"hypothesis": HYP, "vault": "B"}]}}},
                   reg)

    def executor(argv, log):
        raise AssertionError(f"nič sa nesmie spustiť: {argv}")

    p = pp.Pipeline(HYP, executor=executor, committer=None, root=reg, work=tmp_path / "work", store=FakeStore())
    status, reason = p.krok8b()
    assert status == "stop" and "rozhoduje používateľ" in reason


def test_k_eff_serie_pokracuju_po_pade(tmp_path: Path):
    """Dávka sérií k_eff: kľúč so sériou sa po reštarte nespúšťa znova; zlyhaný beh = bez série (vlastný zhluk)."""
    from tester.smernica import keff

    calls: list[list[str]] = []

    def runner(items, remote, on_done):
        for key, argv in items:
            calls.append([key, *argv])
            if key == "nyvaesnet":
                raise RuntimeError("pád uprostred dávky")
            on_done(key, {"run": f"r-{key}", "status": "done"} if key != "orbnet" else {"error": "bez dát"})

    months = {"r-ibsentryesnet": {"2020-01": 10.0, "2020-02": -5.0}}
    kw = dict(keys=["ibsentryesnet", "nyvaesnet", "orbnet"], work=tmp_path, out=tmp_path / "ES.json", monthly=months.get, log=lambda m: None)
    with pytest.raises(RuntimeError):
        keff.build_series("ES", runner=runner, **kw)
    assert [c[0] for c in calls] == ["ibsentryesnet", "nyvaesnet"]

    def runner2(items, remote, on_done):
        for key, argv in items:
            calls.append([key, *argv])
            on_done(key, {"run": f"r-{key}", "status": "done"})

    out = keff.build_series("ES", runner=runner2, **kw)
    assert [c[0] for c in calls[2:]] == ["nyvaesnet", "orbnet"]                       # „ibsentryesnet“ sa po páde nespúšťa znova
    assert out["series"]["ibsentryesnet"] == {"2020-01": 10.0, "2020-02": -5.0} and out["missing"] == ["nyvaesnet", "orbnet"]
    assert json.loads((tmp_path / "ES.json").read_text(encoding="utf-8"))["ibsentryesnet"]["2020-01"] == 10.0
    argv = calls[0][1:]
    assert argv[argv.index("--pair") + 1] == "ES/USD" and argv[argv.index("--timerange") + 1] == rg.l_timerange("ES")


def _s_odchylkami(reg: Path, riadky: str) -> None:
    p = reg / f"{HYP}.md"
    p.write_text(p.read_text(encoding="utf-8") + f"\n## {rg.DEVIATIONS_SECTION}\n{riadky}\n", encoding="utf-8")


def test_odchylky_idu_do_vychodiska_krokov_3_4_6_a_kandidata(reg: Path, tmp_path: Path, monkeypatch):
    """96_A N1: odchýlky z hlavičky dostanú robust (krok 3), hyperopt (krok 4), WF (krok 6) aj kandidát."""
    # starý záznam kroku 3 na holom ZAKLADe (bez odchýlok) sa nesmie použiť
    rg.append_event(HYP, "robust", {"profile": str(pp.spec_of(HYP).base), "pf": 0.0, "step3_pf": 0.0,
                                    "trades": 0, "config_id": "stary"}, reg)
    _s_odchylkami(reg, "- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod\n"
                       "- `closeAtSessionEnd` = false — §0")
    s = pp.spec_of(HYP, reg)
    assert {k: d["value"] for k, d in s.deviations.items()} == {"riskDollar": 500, "closeAtSessionEnd": False}
    t = FakeTester(reg, FakeStore())
    out = _pipeline(reg, tmp_path, t, monkeypatch).run()
    assert out.step == "krok9"
    start = tmp_path / "work" / HYP / "vychodisko.json"
    prof = json.loads(start.read_text(encoding="utf-8"))
    assert prof["riskDollar"] == 500 and prof["closeAtSessionEnd"] is False
    assert prof["_strategy"] == "vwapdrift" and prof["_timeframe"] == "5m"
    for cmd in ("tester.robust", "hyperopt", "tester.walkforward"):
        calls = [c for c in t.calls if cmd in c[:2]]
        assert calls and all(c[c.index("--profile") + 1] == str(start) for c in calls), cmd
    kand = json.loads((tmp_path / "work" / HYP / "kandidat.json").read_text(encoding="utf-8"))
    assert kand["riskDollar"] == 500 and kand["closeAtSessionEnd"] is False and kand["slPointsLong"] == 70
    # check_hyperopt prijme profil východiska podľa obsahu (agent ho má ako {in}/…), holý ZAKLAD už nie
    kw = dict(strategy="vwapdrift", pair="MNQ/USD", timeframe="5m", knobs={}, ties={}, rr=[("tpPointsLong", "slPointsLong")],
              epochs=1, root=reg, committed=lambda *a, **k: True)
    kopia = tmp_path / "in" / "vychodisko.json"
    kopia.parent.mkdir()
    shutil.copy(start, kopia)
    assert rg.check_hyperopt(HYP, profile=kopia, **kw) > 0
    with pytest.raises(rg.RegisterError):
        rg.check_hyperopt(HYP, profile=s.base, **kw)


def test_odchylky_bez_casti_ako_predtym_a_zle_riadky(reg: Path):
    s = pp.spec_of(HYP, reg)
    assert s.deviations == {} and pp.Pipeline(HYP, executor=None, committer=None, root=reg,
                                              work=reg.parent / "w").start == s.base
    _s_odchylkami(reg, "- `slPointsLong` = 55 — mimo mriežky 60–100")
    assert any("Odchýlky" in x for x in rg.header_problems((reg / f"{HYP}.md").read_text(encoding="utf-8")))


def test_prepocet_8c_necha_odchylky_okrem_cenovych():
    home = {"slPoints": 80, "riskDollar": 100}
    other = {"slPoints": 20, "riskDollar": 500}
    out = pp.scale_profile({"slPoints": 70, "riskDollar": 500}, home, other, keep=["riskDollar"])
    assert out == {"slPoints": 18, "riskDollar": 500}


def test_mriezka_len_s_tf_je_stop_nie_chyba(reg: Path, tmp_path: Path, monkeypatch):
    """Mriežka len s TF: hyperopt nemá parameter a plató nemá susedov — krok 4 skončí ⏳, neopakuje sa s chybou."""
    import dataclasses

    t = FakeTester(reg, FakeStore())
    p = _pipeline(reg, tmp_path, t, monkeypatch)
    p.spec = dataclasses.replace(p.spec, grid={"timeframe": p.spec.grid["timeframe"]}, ties=())
    out = p.run()
    assert out.status == "stop" and out.step == "krok4" and "okrem TF" in out.reason
    assert "hyperopt" not in [c[1] for c in t.calls if c[0] == "tester.webapp.cli"]


def test_vysledok_automatu_nesie_poznamku_s17(reg: Path, tmp_path: Path):
    """SMERNICA §20 bod 5: poznámka §17 z indexu histórie úlohy ide len do textu výsledku; dôvod kroku „stav“
    (commit registra) a stav sa nemenia."""
    from tester.webapp.store import RunStore

    store = RunStore(tmp_path / "runs")
    rid = "20261218-100000-aaaaaa"
    store.save({"id": rid, "status": "done", "settings": {},
                "result": {"trades": 0, "skipped_risk": 3, "risk_untestable": "§17"}})
    p = pp.Pipeline(HYP, executor=None, committer=None, root=reg, work=tmp_path / "work", store=store)
    _, bez = p.stav()
    assert p.state.data["untestable_s17"] is None and p._with_s17("x") == "x"
    with open(reg / f"{HYP}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"key": "vwapdrift", "source": "grid", "run": rid, "tf": "5m", "params": {}, "pf": 1.0,
                            "monthly": []}) + "\n")
    verdict = p.state.data["verdict"]
    status, reason = p.stav()
    assert status == "done" and "§17" not in reason and p.state.data["verdict"] == verdict
    note = p.state.data["untestable_s17"]
    assert note.startswith("netestovateľná podľa §17: 1 z 1 behov")
    assert p._with_s17(reason) == f"{reason}; {note}" and p._with_s17(f"{reason}; {note}") == f"{reason}; {note}"
    assert "untestable_s17" not in rg.events(HYP, "status", reg)[-1]
