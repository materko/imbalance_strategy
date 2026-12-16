"""Natívny hyperopt (`tester.native_hyperopt`): dávka C# na vláknach = Python emulátor, kritérium = TradebotPlanLoss.

Epocha je platná len vtedy, keď by ten istý config spustený vo webapp (emulátor MultiCharts) dal ten istý
súhrn. Preto sa tu dávka paralelných behov porovná s behmi po jednom aj s Python emulátorom, a loss
s pravidlami `TradebotPlanLoss` (dno na počet obchodov za rok, penalizácia za drawdown, smer kritéria).
"""

from __future__ import annotations


import pytest

from tradebot.adapters.multicharts.emulator import emulate, rows_from_trades, skipped_risk_keys
from tradebot.core import load_profile
from tradebot.core.money import summary_money
from tradebot.core.types import INSTRUMENTS
from tradebot.core.paths import TEST_PROFILES_DIR  # noqa: E402
from tester import engines
from tester.hyperopt import build_plan, overrides
from tester.native_hyperopt import (UNUSABLE, NativeRunner, config_json, loss_of, run_search, summary_of,
                                    uses_test_risk, verify)

INST = INSTRUMENTS["nas100_dukascopy"]
WINDOW = "20210601-20210901"              # L MNQ (NAS100 = MNQ); trezor B a rok A test nečíta
FEE = 0.0001


@pytest.fixture(scope="module")
def runner():
    from tradebot.adapters.csharp import bridge

    try:
        bridge._load_clr()
    except bridge.BridgeError as exc:
        pytest.skip(f"pythonnet/CLR nie je k dispozícii: {exc}")
    if not engines.one_minute_file(INST).exists():
        pytest.skip("chýbajú 1m dáta NAS100")
    return NativeRunner("orbnet", INST, 3, FEE, threads=4, fill=None)   # parita v1 s Python emulátorom


def _plan():
    return build_plan({"rrRatio": "0.5:4:0.25", "tradeDirection": "Both,Long only"}, strategy="orbnet")


def test_batch_on_threads_matches_single_runs_and_python(runner):
    plan = _plan()
    cfg, _ = load_profile(TEST_PROFILES_DIR / "orbnet" / "configs" / "nas100_dukascopy_3m.json", strategy="orbnet", engine=engines.MULTICHARTS)
    points = [{"hp_rrRatio": rr, "hp_tradeDirection": d} for rr in (0.5, 1.0, 2.5, 4.0) for d in ("Both", "Long only")]
    configs = [config_json(cfg.to_dict(), type(cfg), plan, p, uses_test_risk(runner)) for p in points]
    batch = runner.run(configs, WINDOW)
    singles = [runner.run([c], WINDOW)[0] for c in configs]
    assert batch == singles                                   # vlákna nič nezdieľajú ani nemenia

    import pandas as pd

    m1 = pd.read_feather(engines.one_minute_file(INST))
    for p, res in list(zip(points, batch))[::3]:              # pár bodov aj proti Python emulátoru
        cfg_p = type(cfg).from_dict({**cfg.to_dict(), **overrides(plan, p)})
        a, b = (int(pd.Timestamp(x, tz="UTC").timestamp() * 1000) for x in WINDOW.split("-"))
        py, _ = emulate(cfg_p, INST, m1, 3, from_ms=a, to_ms=b, fee=FEE)
        rows = rows_from_trades(py.trades, INST, FEE)
        want = {**summary_money(rows, 10000), **skipped_risk_keys(py.skipped_risk, py.skipped_risk_orders, len(rows))}
        assert summary_of(res, INST, FEE, 10000) == want, p


def test_search_and_verification(runner):
    plan = _plan()
    found = run_search(runner, plan, None, WINDOW, epochs=16, batch=4, seed=3, log=lambda _s: None)
    assert len(found.epochs) == 16 and found.best is not None and found.best.is_best
    assert found.best.loss == min(e.loss for e in found.epochs if e.usable)
    assert 0 < found.distinct <= 16
    records = verify(runner, plan, None, found.best.params, WINDOW, windows=("20211001-20220101",))
    assert [r["settings"]["timerange"] for r in records] == ["20211001-20220101", WINDOW]
    tuned = next(r for r in records if r["tuned"])
    assert -found.best.loss == pytest.approx(tuned["result"]["break_even_pct"])


def test_loss_follows_plan_loss_rules():
    s = {"trades": 100, "winrate": 55.0, "pnl_pct": 12.0, "max_drawdown_pct": 8.0, "break_even_pct": 0.03}
    year = 365
    assert loss_of(s, build_plan({"rrRatio": "1:3:0.5"}, strategy="orbnet"), year) == -0.03
    assert loss_of(s, build_plan({"rrRatio": "1:3:0.5"}, strategy="orbnet", goal="winrate"), year) == -55.0
    assert loss_of(s, build_plan({"rrRatio": "1:3:0.5"}, strategy="orbnet", goal="drawdown"), year) == 8.0
    assert loss_of({**s, "profit_factor": 1.8}, build_plan({"rrRatio": "1:3:0.5"}, strategy="orbnet", goal="pf"), year) == -1.8
    assert loss_of({**s, "profit_factor": 55.0}, build_plan({"rrRatio": "1:3:0.5"}, strategy="orbnet", goal="pf"), year) == -10.0
    # dno na obchody je za rok a prepočíta sa na okno; pod ním spojitá penalizácia
    plan = build_plan({"rrRatio": "1:3:0.5"}, strategy="orbnet", min_trades=200)
    assert loss_of(s, plan, year) == UNUSABLE + 100
    assert loss_of(s, plan, 182) == -0.03
    # drawdown nad stropom kritérium nemení, len pripočíta penalizáciu
    plan = build_plan({"rrRatio": "1:3:0.5"}, strategy="orbnet", max_dd=5)
    assert loss_of(s, plan, year) == pytest.approx(-0.03 + UNUSABLE + 3.0)
    assert loss_of(None, plan, year) == UNUSABLE
    assert loss_of({**s, "break_even_pct": None}, build_plan({"rrRatio": "1:3:0.5"}, strategy="orbnet"), year) == UNUSABLE


def test_webapp_queue_runs_native_hyperopt_into_history(runner, tmp_path, monkeypatch):
    """Hyperopt s engine `multicharts` ide vo fronte webapp natívne: epochy v C#, záznam ako pri Freqtrade."""
    from tester.webapp import runner as runner_mod
    from tester.webapp.store import RunStore, make_run_id

    monkeypatch.setattr("tester.webapp.command.TMP_PROFILES", tmp_path / "profiles")
    monkeypatch.setattr("tester.webapp.runner.TMP_PROFILES", tmp_path / "profiles")
    store = RunStore(tmp_path / "runs")
    br = runner_mod.BacktestRunner(store)
    zaradene = []
    monkeypatch.setattr(br, "submit", lambda params, settings, **kw: zaradene.append((params, settings, kw)))
    params = runner_mod.default_params("nas100_dukascopy_3m", strategy="orbnet", engine="multicharts")[0]
    settings = {"strategy": "orbnet", "pair": "NAS100/USD", "engine": "multicharts", "timeframe": "3m",
                "timerange": WINDOW, "fee": FEE, "wallet": 10000.0, "timeframe_detail": "1m",
                "profile": "nas100_dukascopy_3m",
                "hyperopt": {"knobs": {"rrRatio": "0.5:4:0.25", "tradeDirection": "Both,Long only"},
                             "goal": "break_even", "max_dd": None, "min_trades": None, "epochs": 12,
                             "seed": 5, "verify": True, "native": True, "sampler": "nsga2", "jobs": 4}}
    job = runner_mod.Job(id=make_run_id(params, settings), params=params, settings=settings, note="test", user="t")
    br._run(job)

    assert job.status == "done", job.error
    rec = store.get(job.id)
    z = rec["settings"]["hyperopt"]
    assert z["native"] and z["sampler"] == "nsga2" and z["epochs_done"] == 12 and z["best"]["is_best"]
    assert set(z["overrides"]) == {"rrRatio", "tradeDirection"}
    assert len(store.extra(job.id, "epochs.json")) == 12
    assert "natívny hyperopt orbnet" in store.log(job.id)
    # víťaz ide na okná overenia ako obyčajné behy emulátora (ladené okno prvé); NAS100 je podklad MNQ -> okná L MNQ
    from tester.register import l_windows

    okna = [s["timerange"] for _p, s, _kw in zaradene]
    assert okna[0] == WINDOW and okna[1:] == l_windows("MNQ")
    assert all(s["engine"] == "multicharts" and "hyperopt" not in s and s["hyperopt_run"]["id"] == job.id
               for _p, s, _kw in zaradene)


def test_hub_estimate_knows_native_epochs_are_fast():
    """Hub plánuje podľa odhadu: natívna epocha (C#) nesmie dostať čas Freqtrade epochy ani jeho históriu."""
    from tester.hub import protocol as P

    zaklad = {"timerange": "20210505-20220505", "timeframe_detail": "1m",
              "hyperopt": {"knobs": {"rrRatio": "1:3:0.5"}, "epochs": 400, "verify": False}}
    native = {**zaklad, "engine": "multicharts"}
    freqtrade = {**zaklad, "engine": "freqtrade"}
    assert P.estimate_seconds(native, [], cores=8) < P.estimate_seconds(freqtrade, [], cores=8) / 10
    stary = {"id": "1", "status": "done", "result": {"duration_s": 4000.0},
             "settings": {**freqtrade, "hyperopt": {**freqtrade["hyperopt"], "epochs_done": 400}}}
    assert P.seconds_per_epoch([stary], freqtrade) == 10.0
    assert P.seconds_per_epoch([stary], native) is None      # Freqtrade história natívny odhad nekazí


def test_worker_processes_match_in_process_threads(runner):
    """Pracovné procesy `TradeBot.Host.exe` (predvolené) = vlákna cez pythonnet, bit po bite."""
    plan = _plan()
    cfg, _ = load_profile(TEST_PROFILES_DIR / "orbnet" / "configs" / "nas100_dukascopy_3m.json", strategy="orbnet", engine=engines.MULTICHARTS)
    configs = [config_json(cfg.to_dict(), type(cfg), plan, {"hp_rrRatio": rr, "hp_tradeDirection": "Both"},
                           uses_test_risk(runner)) for rr in (0.75, 1.5, 3.0)]
    assert runner.mode == "processes"
    with NativeRunner("orbnet", INST, 3, FEE, threads=2, mode="threads", fill=None) as inproc:
        assert runner.run(configs, WINDOW) == inproc.run(configs, WINDOW)
    # pokazený config zhodí len svoj beh, nie pracovný proces
    out = runner.run(['{"rrRatio": "nie"}', configs[0]], WINDOW)
    assert "error" in out[0] and out[1] == runner.run(configs[:1], WINDOW)[0]


def test_progress_line_has_done_total_and_eta(runner):
    lines: list[str] = []
    progress: list[tuple[int, int]] = []
    run_search(runner, _plan(), None, WINDOW, epochs=12, batch=4, seed=1, log=lines.append,
               on_progress=lambda d, t: progress.append((d, t)))
    assert progress == [(4, 12), (8, 12), (12, 12)]
    assert lines[0].startswith("  4/12 epoch") and "ubehlo" in lines[0]
    assert "epoch/s" in lines[1] and "este ~" in lines[1]       # od druhej dávky tempo aj odhad
