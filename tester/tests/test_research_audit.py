"""Testy opráv auditu výskumu udalostí (docs/audity/2026-12-13-vyskum).

- Každý test menuje nález prokurátora A (A1.x dáta a výpočet, A2.x štatistika).
- Dáta sú syntetické; nič nečíta archív ani register repozitára.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from tester.research import barrier as br
from tester.research import decision as dc
from tester.research import engine, quality, regimes, registry, signals, stability, stats
from tester.research import features as ft
from tester.research import hypothesis as hy
from tester.research import outcome as oc
from tester.tests.test_research import _cfg, _inst, _run, _walk


def _flat(n=100, tf=1):
    t = pd.date_range("2016-01-05 15:00", periods=n, freq="1min", tz="UTC")
    c = np.full(n, 100.0)
    df = pd.DataFrame({"date": t, "open": c, "high": c + 0.25, "low": c - 0.25, "close": c, "volume": 1.0})
    return df


def test_a1_1_roll_records_without_from_and_quality_needs_rolls():
    rw = oc.roll_windows([{"date": "2016-03-10"}, {"date": "2016-06-09", "contract": "ESU6"}])
    assert len(rw) == 2
    df = _walk("2016-01-04", "2016-05-01")
    rows = {r["check"]: r["status"] for r in quality.check(df, market="ES", inst=_inst(), rolls=[])}
    assert rows["rolls"] == "error"
    rows = {r["check"]: r["status"] for r in quality.check(df, market="ES", inst=_inst(),
                                                             rolls=[{"date": "2016-03-10", "contract": "ESM6"}])}
    assert rows["rolls"] == "ok"


def test_a1_2_signal_run_needs_l_timerange_and_order_type(tmp_path):
    df = _walk("2016-01-04", "2016-01-08")
    fr = ft.Frame(ft.resample_ohlcv(df, 5), tf_minutes=5, m1=df)
    fr.market = "ES"
    d = fr.bars["date"]
    runs = tmp_path / "runs"
    for rid, tr, trades in (("rb", "20250910-20251001", [{"open_date": str(d.iloc[50]), "is_short": False,
                                                          "order_type": "market"}]),
                            ("ro", "20160104-20160109", [{"open_date": str(d.iloc[50]), "is_short": False}])):
        (runs / rid).mkdir(parents=True)
        (runs / rid / "run.json").write_text(json.dumps({"settings": {"pair": "ES/USD", "timerange": tr}}),
                                             encoding="utf-8")
        (runs / rid / "trades.json").write_text(json.dumps(trades), encoding="utf-8")
    with pytest.raises(signals.SignalError, match="L"):
        signals.signal_mask(fr, "rb", runs_dir=str(runs))
    with pytest.raises(signals.SignalError, match="order_type"):
        signals.signal_mask(fr, "ro", runs_dir=str(runs))
    assert np.flatnonzero(signals.signal_mask(fr, "ro", include_non_market=True, runs_dir=str(runs))).tolist() == [49]


def test_a1_3_a1_5_a1_6_engine_gates(tmp_path):
    df = _walk()
    with pytest.raises(engine.ResearchError, match="task run"):
        _run(_cfg(task="rt-x"), df, tmp_path)
    _run(_cfg(), df, tmp_path)
    with pytest.raises(engine.ResearchError, match="min_effect"):
        _run(_cfg(min_effect=0.1), df, tmp_path)

    def bad(m, tr):
        raise OSError("chýba súbor")
    with pytest.raises(engine.ResearchError, match="dáta"):
        engine.run(_cfg(), root=tmp_path / "reg", out_dir=tmp_path / "out", loader=bad, free=True,
                   instrument=lambda m: _inst(), code="test")
    st = [e["status"] for e in registry.experiments("rs-test-hour-open", tmp_path / "reg")]
    assert st == ["rejected", "started", "done", "rejected", "rejected"]


def test_a1_7_roll_inside_warmup():
    df = _walk("2016-01-04", "2016-01-12")
    fr = ft.Frame(df, tf_minutes=1)
    rw = oc.roll_windows([{"date": "2016-01-07"}])          # okno 6. až 8. 1., skok 7. 1. 00:00
    d = fr.bars["date"]
    i_in = int(d.searchsorted(pd.Timestamp("2016-01-08 06:00", tz="UTC")))
    warm = i_in - int(d.searchsorted(pd.Timestamp("2016-01-06 12:00", tz="UTC")))   # zahriatie od 6. 1. 12:00
    i_out = int(d.searchsorted(pd.Timestamp("2016-01-11 12:00", tz="UTC")))
    m = oc.roll_in_warmup(fr, np.array([i_in, i_out]), warm, rw)
    assert m.tolist() == [True, False]


def test_a1_8_gap_loss_from_open():
    df = _flat()
    df.loc[52, ["open", "high", "low", "close"]] = [95.0, 95.25, 94.75, 95.0]
    fr = ft.Frame(df, tf_minutes=1)
    ev = pd.DataFrame({"signal_index": [49], "entry_index": [50], "entry_price": [100.0], "atr": [1.0],
                       "direction": [1], "entry_time": [df["date"].iloc[50]]})
    out = br.analyze(fr, ev, horizon=5, valid=np.array([True]), gross_atr=np.array([-5.0]),
                     cost_atr=np.array([0.0]), fav=[1.0], adv=[1.0])
    assert out["rows"][0]["exp_conservative"] == pytest.approx(-5.0)


def test_a1_9_latency_entry_bar_uses_1m_after_entry():
    df = _flat(100)
    df.loc[50, "high"] = 110.0                     # prvá minúta 5m baru 10, pred vstupom
    fr = ft.Frame(ft.resample_ohlcv(df, 5), tf_minutes=5, m1=df)
    ev = pd.DataFrame({"signal_index": [9], "entry_index": [10], "entry_price": [100.0], "atr": [1.0],
                       "direction": [1], "entry_time": [df["date"].iloc[52]]})
    ex, _ = oc.excursions(fr, ev, [1])
    assert ex["mfe_atr_h1"].iloc[0] == pytest.approx(0.25)


def test_a1_12_id_needs_two_chars():
    assert any("hypothesis_id" in e for e in hy.validate(_cfg(hypothesis_id="rs-a")))
    assert not any("hypothesis_id" in e for e in hy.validate(_cfg(hypothesis_id="rs-a1")))


def test_a2_1_clustered_null_keeps_size():
    rng = np.random.default_rng(21)
    hits = reps = 0
    for _ in range(200):
        r = rng.normal(0, 1, 3000)
        starts = np.sort(rng.choice(np.arange(5, 2950, 40), 30, replace=False))
        idx = np.unique((starts[:, None] + np.arange(10)[None, :]).ravel())
        fwd = np.array([r[i + 1:i + 11].sum() for i in idx])
        st = stats.describe(fwd, idx, 10, bootstrap=50)
        hits += st["p_hac"] < 0.05
        reps += 1
    assert hits / reps <= 0.075


def test_a2_2_a2_3_circular_shift_required():
    cfg = _cfg(baseline={"methods": ["random", "unconditional"], "iterations": 200, "seed": 1})
    assert any("circular_shift" in e for e in hy.validate(cfg))
    st = {"n": 1000, "n_eff": 900, "mean": 0.3, "ci": [0.2, 0.4], "mean_without_top1pct": 0.25}
    d = dc.decide(quality_error=False, st=st, p_adj=0.001, gross_p_adj=0.0001, baselines={"unconditional": {}},
                  cfg=_cfg(), net_metric=True, stability={"years_ok": True})
    assert d["state"] == "INCONCLUSIVE"


def test_a2_4_abs_atr_is_centered():
    df = _walk("2016-01-04", "2016-01-20")
    fr = ft.Frame(df, tf_minutes=1)
    en = {"bar": np.arange(len(df)) + 1, "price": df["open"].shift(-1).to_numpy(),
          "time": df["date"].shift(-1).to_numpy(dtype="datetime64[ns]"), "theoretical": df["open"].shift(-1).to_numpy()}
    en["bar"][-1] = -1
    bo = oc.BarOutcomes(fr, 10, en, _inst())
    el = np.flatnonzero(bo.eligible)
    x = bo.values("abs_atr", el, np.zeros(len(el)))
    assert bo.centered_on("abs_atr") > 0 and abs(np.nanmean(x)) < 1e-9


def test_a2_6_regime_cell_against_rest():
    n = 400
    idx = np.arange(n)
    rng = np.random.default_rng(2)
    lab = {d: np.array(["a"] * n, dtype=object) for d in regimes.DIMENSIONS}
    lab["vol"] = np.array(["low", "high"] * (n // 2), dtype=object)
    lab["trend"] = np.array(["flat"] * n, dtype=object)
    x = rng.normal(0.5, 1, n) + np.where(lab["vol"] == "high", 1.0, 0.0)
    out = regimes.breakdown(lab, idx, x, 1)
    cell = {(c["dimension"], c["value"]): c for c in out["cells"]}
    assert cell[("vol", "high")]["p_diff_adj"] < 0.01 and cell[("vol", "low")]["p_diff"] > 0.5
    assert cell[("trend", "flat")]["p_diff"] is None        # bunka so všetkými udalosťami


def test_a2_7_check_points_always_measured():
    r = stability.rules({"stability": {"cost_multipliers": [1.0, 2.0], "entry_delays": [0, 3]}})
    assert 1.5 in r["cost_multipliers"] and 1 in r["entry_delays"]


def test_a2_8_best_breaks_ties_by_plateau_then_p():
    def row(key, p, ok):
        return {"variant_key": key, "plateau": {"ok": ok},
                "decision": {"state": "UNSTABLE_EDGE", "p_decision": p, "mean_primary": 0.1}}
    assert dc.best([row("a", 0.001, False), row("b", 0.01, True)])["variant"] == "b"
    assert dc.best([row("a", 0.01, True), row("b", 0.001, True)])["variant"] == "b"


def test_a1_10_btc_quality_has_no_cme_errors():
    from tester.research import guard
    t = pd.date_range("2020-01-06", "2020-01-20", freq="1min", tz="UTC", inclusive="left")
    c = np.full(len(t), 9000.0)
    df = pd.DataFrame({"date": t, "open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 1.0})
    rows = quality.check(df, market="BTC", inst=guard.instrument("BTC"), rolls=[])
    assert not [r["check"] for r in rows if r["status"] == "error"]


def test_btc_old_finer_tick_is_warning_and_off_grid_is_error():
    from tester.research import guard
    t = pd.date_range("2020-01-06", "2020-01-20", freq="1min", tz="UTC", inclusive="left")
    c = 9000.0 + (np.arange(len(t)) % 7) * 0.01                     # Binance BTCUSDT do 12. 5. 2022: tick 0,01
    df = pd.DataFrame({"date": t, "open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 1.0})
    rows = {r["check"]: r for r in quality.check(df, market="BTC", inst=guard.instrument("BTC"), rolls=[])}
    assert rows["tick"]["status"] == "warning" and rows["tick"]["value"]["on_finer_tick"]
    df[["open", "close"]] = df[["open", "close"]] + 0.003            # mimo aj jemnejšej mriežky
    rows = {r["check"]: r for r in quality.check(df, market="BTC", inst=guard.instrument("BTC"), rolls=[])}
    v = rows["tick"]["value"]
    assert rows["tick"]["status"] == "error" and v["on_finer_tick"] < v["off_tick"]   # open a close mimo oboch mriežok


def test_c_a2_5_cost_sensitive_needs_circular_shift():
    st = {"n": 1000, "n_eff": 900, "mean": -0.1, "ci": [-0.2, 0.0], "mean_without_top1pct": -0.1}
    kw = dict(quality_error=False, st=st, p_adj=0.9, gross_p_adj=0.001, cfg=_cfg(), net_metric=True)
    assert dc.decide(baselines={"circular_shift": {"iterations": 200, "p_value": 0.01}}, **kw)["state"] == "COST_SENSITIVE"
    assert dc.decide(baselines={"circular_shift": {"iterations": 200, "p_value": 0.3}}, **kw)["state"] != "COST_SENSITIVE"


def test_c4_event_columns_are_raw():
    df = _walk("2016-01-04", "2016-01-12")
    fr = ft.Frame(df, tf_minutes=1)
    en = {"bar": np.arange(len(df)) + 1, "price": df["open"].shift(-1).to_numpy(),
          "time": df["date"].shift(-1).to_numpy(dtype="datetime64[ns]"), "theoretical": df["open"].shift(-1).to_numpy()}
    en["bar"][-1] = -1
    bo = oc.BarOutcomes(fr, 10, en, _inst())
    ev = pd.DataFrame({"signal_index": [100, 200], "direction": [1, -1]})
    out = oc.event_outcomes(ev, {10: bo}, {"direction": "both"})
    assert (out["abs_atr_h10"] >= 0).all()


def test_c5_kernel_matches_pairwise_sum_and_zero_bootstrap():
    rng = np.random.default_rng(4)
    idx = np.sort(rng.choice(np.arange(3000), 400, replace=False))
    x = rng.normal(size=len(idx))
    e = x - x.mean()
    near = np.abs(idx[:, None] - idx[None, :]) < 10
    assert stats.bar_kernel_var(x, idx, 10) == pytest.approx(float(e @ near @ e) / len(x) ** 2, rel=1e-9)
    assert stats.block_bootstrap(x, 5, 0, 1).size == 0
    assert stats.describe(x, idx, 10, bootstrap=0)["n"] == len(x)


def test_a2_2_clusters_split_by_gap_and_span():
    from tester.research import baseline
    cid, off = baseline.clusters(np.array([0, 3, 9, 30, 31, 100]), 10, max_span=8)
    assert cid.tolist() == [0, 0, 1, 2, 2, 3] and off.tolist() == [0, 3, 0, 0, 1, 0]


def test_a2_2_random_baseline_keeps_size_on_clusters():
    from tester.research import baseline
    df = _walk("2016-01-04", "2016-03-01", seed=5)
    fr = ft.Frame(df, tf_minutes=1)
    n = len(df)
    en = {"bar": np.arange(n) + 1, "price": df["open"].shift(-1).to_numpy(),
          "time": df["date"].shift(-1).to_numpy(dtype="datetime64[ns]"), "theoretical": df["open"].shift(-1).to_numpy()}
    en["bar"][-1] = -1
    bo = oc.BarOutcomes(fr, 10, en, _inst())
    rng = np.random.default_rng(3)
    hits = 0
    for r in range(60):
        starts = np.sort(rng.choice(np.arange(100, n - 200, 30), 40, replace=False))
        idx = np.unique((starts[:, None] + np.arange(10)[None, :]).ravel())
        res = baseline.run(bo, "gross_atr", idx, np.ones(len(idx)), methods=["random"], iterations=200, seed=r)
        hits += res["random"]["p_value"] < 0.05
        assert res["clusters"] == 40
    assert hits / 60 <= 0.12


def test_day_feature_history_is_in_minutes():
    """História premenných dňa je v 1m baroch; na 30m je 2000 / 30 barov (oprava po prvej úlohe 13. 12. 2026)."""
    node = {"op": "gt", "args": ["close", {"f": "prev_day_close"}]}
    assert hy.history(node, None, {}, 1) == 2000
    assert hy.history(node, None, {}, 30) == 67
    assert hy.history({"f": "sma", "length": 50}, None, {}, 30) == hy.history({"f": "sma", "length": 50}, None, {}, 1)


# -- námietky A po kontrole C (06_A_po_C.md) ------------------------------------------------------------- #

def test_a1_tick_relief_only_for_btc_before_change():
    from tester.research import guard
    es = _walk("2016-01-04", "2016-01-12")
    for c in ("open", "high", "low", "close"):
        es[c] = es[c] + 0.125                                          # pol ticku ES mimo mriežky 0,25
    rows = {r["check"]: r for r in quality.check(es, market="ES", inst=_inst(), rolls=[])}
    assert rows["tick"]["status"] == "error" and rows["tick"]["value"]["on_finer_tick"] == 0

    def btc(start):
        t = pd.date_range(start, periods=3 * 1440, freq="1min", tz="UTC")
        c = 30000.0 + (np.arange(len(t)) % 7) * 0.01                   # mriežka 0,01
        return pd.DataFrame({"date": t, "open": c, "high": c + 1, "low": c - 1, "close": c, "volume": 1.0})

    inst = guard.instrument("BTC")
    before = {r["check"]: r for r in quality.check(btc("2022-05-10"), market="BTC", inst=inst, rolls=[])}
    assert before["tick"]["status"] == "warning"                       # 10. až 12. 5. 2022 vrátane
    after = {r["check"]: r for r in quality.check(btc("2022-05-13"), market="BTC", inst=inst, rolls=[])}
    assert after["tick"]["status"] == "error" and after["tick"]["value"]["on_finer_tick"] == 0
    cross = {r["check"]: r for r in quality.check(btc("2022-05-11"), market="BTC", inst=inst, rolls=[])}
    assert cross["tick"]["status"] == "error"                          # 13. 5. a ďalej mimo mriežky 0,1


def test_a2_fomc_plan_for_research_and_actual_for_fill_v2():
    from tradebot.core import fill
    from tester import calendar, spread

    blok = calendar._raw()["events"]["FOMC"]
    assert "2020-03-18" not in blok["dates"] and "2020-03-18" in blok["cancelled"]
    ny = "America/New_York"
    actual = sorted(pd.Timestamp(f"{d} {(blok.get('times') or {}).get(d) or blok['time_et']}", tz=ny).value // 10**6
                    for d in blok["dates"])
    assert spread.news_events()["FOMC"] == actual                      # spread berie len `dates`
    ms = set(fill.news_events_ms())
    assert set(actual) <= ms
    for ts in ("2020-03-18 14:00", "2020-03-03 10:00", "2020-03-15 17:00"):
        assert pd.Timestamp(ts, tz=ny).value // 10**6 not in ms        # fill v2 bez zmeny (audit A2)
    days = {t.tz_convert(ny).strftime("%Y-%m-%d %H:%M") for t, _ in ft.fomc_plan()}
    assert "2020-03-18 14:00" in days
    assert not {"2020-03-03 10:00", "2020-03-15 17:00"} & days


def test_a3_thresholds_reject_nan_inf_and_need_unconditional():
    from tester.research import task as tk
    from tester.tests.test_research_task import _task

    nan = json.loads('{"a": NaN, "b": Infinity}')
    assert any("alpha" in e for e in hy.validate(_cfg(criteria={"alpha": nan["a"], "min_n_eff": 30})))
    assert any("min_n_eff" in e for e in hy.validate(_cfg(criteria={"alpha": 0.05, "min_n_eff": nan["b"]})))
    assert any("cost_check" in e for e in hy.validate(_cfg(stability={"cost_check": nan["a"]})))
    assert any("min_effect" in e for e in hy.validate(_cfg(min_effect=nan["b"])))
    assert any("power" in e for e in hy.validate(_cfg(criteria={"alpha": 0.05, "power": nan["a"]})))
    no_unc = {"methods": ["random", "circular_shift"], "iterations": 200, "seed": 1}
    assert any("unconditional" in e for e in hy.validate(_cfg(baseline=no_unc)))
    assert any("unconditional" in e for e in tk.validate(_task(baseline=no_unc)))
    assert any("min_n_eff" in e for e in tk.validate(_task(criteria={**_task()["criteria"], "min_n_eff": nan["a"]})))


def test_a3_committed_hypotheses_pass_validate():
    from tradebot.core.paths import RESEARCH_HYPOTHESES

    files = sorted(RESEARCH_HYPOTHESES.glob("rs-*.json"))
    assert files
    for p in files:
        assert hy.validate(hy.load(p)) == [], p.name


def test_a4_prev_day_roll_window_reaches_previous_day_start():
    node = {"op": "gt", "args": ["close", {"f": "prev_day_close"}]}
    assert hy.history(node, None, {}, 30) == 67                        # zahriatie skenera bez zmeny
    assert hy.history(node, None, {}, 30, roll=True) == 97              # 2 900 minút
    assert hy.history({"f": "prev_week_high"}, None, {}, 30, roll=True) == 467
    assert hy.history({"f": "sma", "length": 50}, None, {}, 30, roll=True) == 50
    df = _walk("2016-01-04", "2016-01-14")
    fr = ft.Frame(ft.resample_ohlcv(df, 30), tf_minutes=30, m1=df)
    rw = oc.roll_windows([{"date": "2016-01-07"}])          # prepnutie 7. 1. 00:00 UTC v obchodnom dni 7. 1.
    d = fr.bars["date"]
    i = int(d.searchsorted(pd.Timestamp("2016-01-08 20:30", tz="UTC")))   # 15:30 New York 8. 1.
    assert fr.trading_day[i] == pd.Timestamp("2016-01-08").date()
    assert not oc.roll_in_warmup(fr, np.array([i]), 67 + 1, rw)[0]      # krátke okno skok nevidí
    assert oc.roll_in_warmup(fr, np.array([i]), 97 + 1, rw)[0]


def test_a5_without_jump_uses_engine_rule():
    df = _walk("2016-01-04", "2016-05-01")
    rolls = [{"date": "2016-03-10", "contract": "ESM6", "jump": "x"}, {"date": "2016-04-01", "contract": "ESM6",
                                                                       "jump": -1.0}]
    q = {r["check"]: r for r in quality.check(df, market="ES", inst=_inst(), rolls=rolls, roll_mode="adjust")}
    assert q["rolls"]["value"]["without_jump"] == 2


@pytest.mark.parametrize("method", ["hour_matched", "vol_matched", "regime_matched"])
def test_a7_matched_baselines_keep_size_on_clusters(method):
    from tester.research import baseline
    from tester.research import scanner as sc

    df = _walk("2016-01-04", "2016-03-01", seed=5)
    fr = ft.Frame(df, tf_minutes=1)
    n = len(df)
    en = {"bar": np.arange(n) + 1, "price": df["open"].shift(-1).to_numpy(),
          "time": df["date"].shift(-1).to_numpy(dtype="datetime64[ns]"), "theoretical": df["open"].shift(-1).to_numpy()}
    en["bar"][-1] = -1
    bo = oc.BarOutcomes(fr, 10, en, _inst())
    vb = np.floor(fr.series("atr_percentile", **sc.REGIME_ATR).to_numpy() / 10)
    rb = regimes.regime_bucket(fr)
    rng = np.random.default_rng(3)
    hits = 0
    reps = 120
    for r in range(reps):
        starts = np.sort(rng.choice(np.arange(3000, n - 200, 30), 40, replace=False))
        idx = np.unique((starts[:, None] + np.arange(10)[None, :]).ravel())
        res = baseline.run(bo, "gross_atr", idx, np.ones(len(idx)), methods=[method], iterations=200, seed=r,
                           vol_bucket=vb, regime_bucket=rb)
        assert res[method]["iterations"] == 200 and res["clusters"] == 40
        hits += res[method]["p_value"] < 0.05
    assert hits / reps <= 0.12                     # 300 opakovaní: 0,07 pri všetkých troch (random 0,073)


def test_c1_cancelled_fomc_counts_only_before_cancellation_known():
    """C1: zrušené FOMC 18. 3. 2020 platí len pre bar zatvorený pred oznámením zrušenia (15. 3. 2020 17:00 New York)."""
    t = pd.DatetimeIndex(["2020-03-13 18:00", "2020-03-16 12:00", "2020-03-17 17:00"], tz="UTC")
    df = pd.DataFrame({"date": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0})
    v = ft.Frame(df, tf_minutes=30).series("minutes_to_fomc").to_numpy()
    to = lambda a, b: (pd.Timestamp(b, tz="UTC") - pd.Timestamp(a, tz="UTC")) / pd.Timedelta(minutes=1)  # noqa: E731
    assert v[0] == to("2020-03-13 18:30", "2020-03-18 18:00")       # plán 18. 3. ešte platí
    assert v[1] == to("2020-03-16 12:30", "2020-04-29 18:00")       # po zrušení najbližšie riadne 29. 4.
    assert v[2] == to("2020-03-17 17:30", "2020-04-29 18:00")       # signál rs-prefomc-long 17. 3. už 18. 3. nevidí
    assert dict(ft.fomc_plan())[pd.Timestamp("2020-03-18 14:00", tz=ft.NY)] == pd.Timestamp("2020-03-15 17:00", tz=ft.NY)


def test_c1_plan_with_only_cancelled_fomc_does_not_crash(monkeypatch):
    """Nález C po C1: plán len so zrušeným zasadnutím (prázdny zoznam riadnych) nesmie zhodiť minutes_to_fomc."""
    plan = [(pd.Timestamp("2020-03-18 14:00", tz=ft.NY), pd.Timestamp("2020-03-15 17:00", tz=ft.NY))]
    monkeypatch.setattr(ft, "fomc_plan", lambda: plan)
    t = pd.DatetimeIndex(["2020-03-13 18:00", "2020-03-16 12:00"], tz="UTC")
    df = pd.DataFrame({"date": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0})
    v = ft.Frame(df, tf_minutes=30).series("minutes_to_fomc").to_numpy()
    assert v[0] == (pd.Timestamp("2020-03-18 18:00", tz="UTC") - pd.Timestamp("2020-03-13 18:30", tz="UTC")) / pd.Timedelta(minutes=1)
    assert np.isnan(v[1])


def test_entry_is_pinned_after_first_experiment(tmp_path):
    """Zmena vstupu po prvom experimente je nová hypotéza; skorší zápis bez `entry` znamená `next_open`."""
    cfg = {"hypothesis_id": "rs-pin-entry", "family_id": "fam", "entry": {"mode": "next_open"}}
    registry.start(cfg, experiment="rx-1", data={}, variants_planned=1, seed=1, root=tmp_path, code="abc")
    assert registry.pinned_change(cfg, tmp_path) == []
    assert registry.pinned_change({**cfg, "entry": None}, tmp_path) == []          # None = next_open
    order = {"mode": "order", "type": "limit", "offset_atr": 0.5, "valid_minutes": 30}
    assert registry.pinned_change({**cfg, "entry": order}, tmp_path) == ["entry"]
    old = {**cfg, "hypothesis_id": "rs-pin-old"}
    from tester import register as rg
    rg.append_event("rs-pin-old", registry.KIND, {"hypothesis": "rs-pin-old", "status": "started",
                    "pinned": {k: v for k, v in registry.pinned(old).items() if k != "entry"}}, tmp_path)
    assert registry.pinned_change(old, tmp_path) == []
    assert registry.pinned_change({**old, "entry": order}, tmp_path) == ["entry"]
    # ten istý vstup zapísaný inak (predvolené hodnoty, int a float) nie je zmena
    lat = {**cfg, "hypothesis_id": "rs-pin-lat", "entry": {"mode": "latency"}}
    registry.start(lat, experiment="rx-2", data={}, variants_planned=1, seed=1, root=tmp_path, code="abc")
    assert registry.pinned_change({**lat, "entry": {"mode": "latency", "latency_minutes": 1.0}}, tmp_path) == []
    assert registry.pinned_change({**lat, "entry": {"mode": "latency", "latency_minutes": 2}}, tmp_path) == ["entry"]
    no_off = {k: v for k, v in order.items() if k != "offset_atr"}
    od = {**cfg, "hypothesis_id": "rs-pin-ord", "entry": no_off}
    registry.start(od, experiment="rx-3", data={}, variants_planned=1, seed=1, root=tmp_path, code="abc")
    assert registry.pinned_change({**od, "entry": {**no_off, "offset_atr": 0.0}}, tmp_path) == []


def test_nan_in_lists_and_iterations_is_rejected():
    from tester.research import task as tk
    from tester.tests.test_research_task import _task

    nan = json.loads('{"a": NaN}')["a"]
    for bad in ([0, nan], [0, -1], [0, 1.5], [0, True], [0, "1"], [0, 10**30], 5, "0123"):
        assert any("entry_delays" in e for e in hy.validate(_cfg(stability={"entry_delays": bad}))), bad
    assert any("cost_multipliers" in e for e in hy.validate(_cfg(stability={"cost_multipliers": [1.0, nan]})))
    assert any("cost_multipliers" in e for e in hy.validate(_cfg(stability={"cost_multipliers": "15"})))
    for dlc in (2.5, True, 10**20, 0):
        assert any("delay_check" in e for e in hy.validate(_cfg(stability={"delay_check": dlc}))), dlc
    assert hy.validate(_cfg(stability={"entry_delays": [0, 1, 2]})) == []
    assert any("`stability` je" in e for e in hy.validate(_cfg(stability=[1])))
    for k, v, word in (("entry", "next_open", "`entry` je"), ("criteria", {"alpha": "x"}, "alpha"),
                       ("criteria", {"alpha": None}, "alpha"), ("criteria", {"bootstrap": 0}, "bootstrap"),
                       ("criteria", {"bootstrap": 1.5}, "bootstrap"), ("repeat", {"mode": "cooldown", "bars": "x"}, "bars"),
                       ("repeat", {"mode": "cooldown", "bars": nan}, "bars"),
                       ("baseline", {**_cfg()["baseline"], "seed": "x"}, "seed"),
                       ("baseline", {**_cfg()["baseline"], "seed": nan}, "seed")):
        assert any(word in e for e in hy.validate(_cfg(**{k: v}))), (k, v)
    for lat in ("abc", -30, nan, 1e12, 0):
        assert any("latency_minutes" in e for e in hy.validate(_cfg(entry={"mode": "latency", "latency_minutes": lat})))
    assert hy.validate(_cfg(entry={"mode": "latency", "latency_minutes": 5})) == []
    for it in (nan, 1000.0, True, None, 50):
        assert any("baseline.iterations" in e for e in hy.validate(_cfg(baseline={**_cfg()["baseline"], "iterations": it})))
        assert any("baseline.iterations" in e for e in tk.validate(_task(baseline={**_task()["baseline"], "iterations": it})))


def test_cli_run_takes_code_version_before_plugins(monkeypatch):
    """`research run` a `task run` zachytia verziu kódu pred načítaním pluginov (§17.1)."""
    from tester.research import __main__ as cli

    seen = []

    def stop():
        seen.append(dict(registry._FIRST))
        raise SystemExit(0)

    monkeypatch.setattr(registry, "_git", lambda *a: "" if a[0] == "status" else "abc123")    # bez gitu v klone
    for argv in (["run", "x.json"], ["task", "run", "rt-x"], ["features"]):
        monkeypatch.setattr(registry, "_FIRST", {})
        monkeypatch.setattr(hy, "load_plugins", stop)
        with pytest.raises(SystemExit):
            cli.main(argv)
    assert [bool(s) for s in seen] == [True, True, False]


def test_task_validate_checks_bootstrap_seed_and_blocks():
    from tester.research import task as tk
    from tester.tests.test_research_task import _task

    assert tk.validate(_task()) == []
    for crit in ({**_task()["criteria"], "bootstrap": 0}, {**_task()["criteria"], "bootstrap": 1.5}):
        assert any("bootstrap" in e for e in tk.validate(_task(criteria=crit)))
    assert any("seed" in e for e in tk.validate(_task(baseline={**_task()["baseline"], "seed": "x"})))
    for k in ("criteria", "baseline", "stability"):
        assert any(f"`{k}` je slovník" in e for e in tk.validate(_task(**{k: [1]})))
