"""Walk-forward V2 (`tester.walkforward`, krok 6): zápis `wf_result` do registra, fill a skip-roll vo výstupe,
stabilita parametrov a odmietnutie nástroja mimo §1 (40_C2 C2-5). C# a register sú nahradené — test meria len
to, čo robí `main` s výsledkom."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest


class _Runner:
    def __init__(self, strategy, inst, tf, fee, jobs, fill="default", skip_roll="auto", roll_adjust="off"):
        self.fill_mode = "v2" if fill in ("default", "v2") else "v1"
        self.blocked = [(1, 2)] if skip_roll != "off" else []
        self.adjusted = roll_adjust == "on"
        self.args = dict(strategy=strategy, fill=fill, skip_roll=skip_roll, roll_adjust=roll_adjust)


def _patch(monkeypatch, tmp_path, folds):
    from tester import native_hyperopt, register as rg

    events, appended = [], []
    monkeypatch.setattr(rg, "require_header", lambda h: None)
    monkeypatch.setattr(rg, "header_path", lambda h: SimpleNamespace(read_text=lambda **k: "## Mriežka\nrrRatio\n"))
    monkeypatch.setattr(rg, "header_krok10", lambda h, root=None: None)          # nie legacy krok 10
    monkeypatch.setattr(rg, "lock_wf", lambda h: None)
    monkeypatch.setattr(rg, "published_n_of", lambda h: None)
    monkeypatch.setattr(rg, "append", lambda h, rec: appended.append(rec))
    monkeypatch.setattr(rg, "append_event", lambda h, kind, data: events.append((kind, data)))
    monkeypatch.setattr(native_hyperopt, "NativeRunner", _Runner)
    monkeypatch.setattr(native_hyperopt, "walk_forward",
                        lambda *a, **k: SimpleNamespace(folds=folds, epochs=[]))
    return events, appended


def _folds(*params):
    return [{"fold": i, "params": p, "test": "20210101-20210701", "oos_days": 180, "is_days": 540, "is_pnl_pct": 10.0,
             "trades": [{"pnl": 50.0, "close": "2021-02-01T15:00:00+00:00"},
                        {"pnl": -20.0, "close": "2021-03-01T15:00:00+00:00"}]} for i, p in enumerate(params)]


def test_wf_zapise_wf_result_s_fill_v2_a_out(monkeypatch, tmp_path):
    from tester import walkforward as wf

    events, _ = _patch(monkeypatch, tmp_path, _folds({"rrRatio": 1.0}, {"rrRatio": 1.5}, {"rrRatio": 1.5}))
    out = tmp_path / "wf.json"
    wf.main(["--hypothesis", "h", "--strategy", "orbnet", "--instrument", "mnq_databento",
             "--param", "rrRatio=1:3:0.5", "--out", str(out)])
    kind, data = events[-1]
    assert kind == "wf_result" and data["gates"]["mode"] == "walkforward_v2" and data["fill"] == "v2"
    assert data["skip_roll"] == "auto" and "daily" not in data["gates"] and data["gates"]["stable_ok"]
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["mode"] == "walkforward_v2" and d["fill"] == "v2" and d["skip_roll"] == "auto"


def test_wf_vyslovne_v1_a_skok_parametra(monkeypatch, tmp_path):
    from tester import walkforward as wf

    events, _ = _patch(monkeypatch, tmp_path, _folds({"rrRatio": 1.0}, {"rrRatio": 3.0}))
    wf.main(["--hypothesis", "h", "--strategy", "orbnet", "--instrument", "mnq_databento",
             "--param", "rrRatio=1:3:0.5", "--fill", "v1", "--skip-roll", "off"])
    _kind, data = events[-1]
    assert data["fill"] == "v1" and data["skip_roll"] == "off"
    assert not data["gates"]["stable_ok"] and not data["gates"]["passed"] and data["gates"]["param_jumps"]


def test_wf_mimo_par_1_odmietnute():
    from tester import walkforward as wf

    with pytest.raises(SystemExit):
        wf.main(["--hypothesis", "h", "--strategy", "orbnet", "--instrument", "aapl_ibkr", "--param", "rrRatio=1:3:0.5"])


def test_pevny_walk_forward_publikovanej_hypotezy(monkeypatch):
    """44_C C6: publikovaná hypotéza (jedna konfigurácia) — foldy bez reoptimalizácie v tvare pre `wf_gates`."""
    from tester import walkforward as wfm

    okna = ["20190505-20191105", "20191105-20200505", "20200505-20201105", "20201105-20210505"]
    pnl = {w: 100.0 * (i + 1) for i, w in enumerate(okna)}

    class Runner:
        spec = type("S", (), {"key": "noanet", "default_profile": "ZAKLAD_MNQ"})()
        inst, fee = None, 0.0

        def run_many(self, tasks):
            return [{"w": w} for _cj, w in tasks]

    from tester import native_hyperopt

    monkeypatch.setattr(native_hyperopt, "_rows",
                        lambda runner, r: [{"close_date": r["w"][9:13] + "-01-15", "profit_abs": pnl[r["w"]]}])
    monkeypatch.setattr(native_hyperopt, "run_summary", lambda runner, r, wallet: {"pnl_pct": pnl[r["w"]] / wallet * 100})
    folds = wfm.fixed_folds(Runner(), "ZAKLAD_MNQ", okna, 3, wallet=10000)
    assert len(folds) == 1 and folds[0]["test"] == okna[3] and folds[0]["train"] == okna[:3]
    assert folds[0]["is_pnl_pct"] == 6.0 and folds[0]["trades"][0]["pnl"] == 400.0 and folds[0]["params"] == {}
    g = wfm.wf_gates(folds, (), wallet=10000)
    assert g["stable_ok"] and g["positive_ok"] and g["folds"] == 1



def test_pevny_walk_forward_spadnute_okno_nie_je_nula():
    """46_C D6: spadnutý beh okna nesmie prejsť ako PnL 0."""
    from tester import walkforward as wfm

    class Runner:
        spec = type("S", (), {"key": "noanet", "default_profile": "ZAKLAD_MNQ"})()
        inst, fee = None, 0.0

        def run_many(self, tasks):
            return [{"error": "boom"} for _ in tasks]

    with pytest.raises(RuntimeError, match="spadol"):
        wfm.fixed_folds(Runner(), "ZAKLAD_MNQ", ["20190505-20191105", "20191105-20200505"], 1)


def _patch_pevny(monkeypatch, sole="cfgA", wf="cfgA"):
    from tester import register as rg

    zamky = []
    monkeypatch.setattr(rg, "require_header", lambda h: None)
    monkeypatch.setattr(rg, "header_path", lambda h: SimpleNamespace(read_text=lambda **k: "## Mriežka\nŽiadna\n"))
    monkeypatch.setattr(rg, "header_krok10", lambda h, root=None: None)          # nie legacy krok 10
    monkeypatch.setattr(rg, "published_n_of", lambda h: 3)
    monkeypatch.setattr(rg, "attempts", lambda h, *a: [])
    monkeypatch.setattr(rg, "_sole_config", lambda rows: sole)
    monkeypatch.setattr(rg, "config_of", lambda *a, **k: wf)
    monkeypatch.setattr(rg, "lock_wf", lambda h: zamky.append(h))
    return zamky


_ARGV = ["--hypothesis", "h", "--strategy", "noanet", "--instrument", "mnq_databento",
         "--profile", "ZAKLAD_MNQ", "--timeframe", "5m"]


def test_pevny_walk_forward_len_jedina_konfiguracia(monkeypatch, capsys):
    """48_C E1 (46_C D4): iný profil / TF než jediná konfigurácia z registra sa odmietne pred zámkom WF."""
    from tester import register as rg
    from tester import walkforward as wfm

    zamky = _patch_pevny(monkeypatch, sole="cfgA", wf="cfgB")
    assert wfm.main(_ARGV) == 2
    assert "jediná konfigurácia" in capsys.readouterr().out
    assert zamky == []

    zamky = _patch_pevny(monkeypatch, sole="cfgA", wf="cfgA")
    assert wfm.main(_ARGV + ["--dry-run"]) == 0

    def zamok(h):                      # zhodná konfigurácia prejde kontrolami až k zámku; ďalej nič nespúšťať
        zamky.append(h)
        raise rg.RegisterError("stop po zámku")

    monkeypatch.setattr(rg, "lock_wf", zamok)
    assert wfm.main(_ARGV) == 2
    assert zamky == ["h"]


@pytest.mark.parametrize("extra", [["--fill", "v1"], ["--skip-roll", "off"]])
def test_pevny_walk_forward_fill_a_skip_roll(monkeypatch, capsys, extra):
    from tester import walkforward as wfm

    zamky = _patch_pevny(monkeypatch)
    assert wfm.main(_ARGV + extra) == 2
    assert "fill v2" in capsys.readouterr().out and zamky == []


def test_pevny_walk_forward_len_data_trhu(monkeypatch, capsys):
    """48_C E2: walk-forward publikovanej hypotézy na MNQ ide na Databento MNQ, nie na CFD NAS100."""
    from tester import walkforward as wfm

    zamky = _patch_pevny(monkeypatch)
    argv = ["nas100_dukascopy" if x == "mnq_databento" else x for x in _ARGV]
    assert wfm.main(argv) == 2
    assert "mnq_databento" in capsys.readouterr().out and zamky == []
