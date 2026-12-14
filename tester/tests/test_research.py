"""Akceptačné testy výskumu udalostí (Etapa 1, §20 zadania) na syntetických dátach.

- Data Guard odmietne trezor B, rok A a C a zapíše odmietnutie do registra.
- Každý experiment má v registri začiatok a koniec, aj neúspešný.
- Premenné sedia s ručným výpočtom a nepozerajú do budúcnosti, ani na vyššom TF.
- Vstup, náklady, rolovanie, MAE/MFE a prekrývajúce sa udalosti sú správne.
- HAC sa zhoduje s `tester.vault.newey_west_t` a BHY je `tester.overfit.bhy_adjust`.
- Na náhodných dátach je podiel falošných objavov na úrovni alfa; vložený efekt sa nájde.
- Nová hypotéza s vlastným operátorom z pluginu nepotrebuje zmenu jadra.
- Výsledok sa dá zopakovať s tým istým seedom.
"""

from __future__ import annotations

import copy
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from tester import overfit, register, vault
from tester.research import baseline as bl
from tester.research import engine, guard, quality, registry, scanner, stats
from tester.research import features as ft
from tester.research import hypothesis as hy
from tester.research import outcome as oc

NY = "America/New_York"


def _globex(start: str, end: str) -> pd.DatetimeIndex:
    idx = pd.date_range(start, end, freq="1min", tz="UTC", inclusive="left")
    closed = quality._closed(pd.Series(idx.tz_convert(NY)))
    return idx[~closed.to_numpy()]


def _walk(start="2016-01-04", end="2016-02-20", seed=1, sigma=0.5, drift=None) -> pd.DataFrame:
    """1m sviečky na mriežke ticku 0,25; `drift(ts) -> pole` pridá vložený efekt k výnosom."""
    rng = np.random.default_rng(seed)
    t = _globex(start, end)
    r = rng.normal(0, sigma, len(t))
    if drift is not None:
        r = r + drift(t)
    close = 2000 + np.cumsum(r)
    open_ = np.concatenate([[2000.0], close[:-1]])
    hi = np.maximum(open_, close) + np.abs(rng.normal(0, sigma / 2, len(t)))
    lo = np.minimum(open_, close) - np.abs(rng.normal(0, sigma / 2, len(t)))
    q = lambda x: np.round(x / 0.25) * 0.25     # noqa: E731
    o, c = q(open_), q(close)
    return pd.DataFrame({"date": t, "open": o, "high": np.maximum(q(hi), np.maximum(o, c)),
                         "low": np.minimum(q(lo), np.minimum(o, c)), "close": c,
                         "volume": rng.integers(1, 500, len(t)).astype(float)})


def _inst(cost=0.01):
    return replace(guard.instrument("ES"), cost_side=cost)


def _cfg(**kw):
    cfg = {
        "hypothesis_id": "rs-test-hour-open", "family_id": "test-time", "explanation": "test",
        "event": {"op": "eq", "args": [{"f": "minute"}, 0]}, "direction": "long",
        "outcome": ["directional_return", "absolute_return", "target_hit"], "markets": ["ES"], "timeframes": ["1m"],
        "params": {}, "filters": [], "horizons": [1, 5, 10], "repeat": {"mode": "every"},
        "entry": {"mode": "next_open"},
        "baseline": {"methods": ["random", "hour_matched", "unconditional", "circular_shift"], "iterations": 200,
                     "seed": 7},
        "primary_metric": "net_atr@10", "test": "hac_t", "min_effect": 0.0,
        "criteria": {"alpha": 0.05, "min_n_eff": 30, "bootstrap": 300}, "data": {"timerange": "20160104-20160220"},
    }
    cfg.update(kw)
    return cfg


#: rolovanie ES v decembri 2016 (dáta dlhšie ako 100 dní bez rolovania sú chyba kvality, audit A1.1)
ES_ROLLS_2016 = [{"date": "2016-12-08", "contract": "ESH7"}]


def _run(cfg, df, tmp_path, rolls=(), cost=0.01, loader_map=None, **kw):
    return engine.run(cfg, root=tmp_path / "reg", out_dir=tmp_path / "out",
                      loader=lambda m, tr: ((loader_map or {}).get(m, df), {"data_version": "synthetic", "files": []},
                                            list(rolls)),
                      instrument=lambda m: _inst(cost), code="test", **{"free": True, **kw})


# -- Data Guard a register ---------------------------------------------------- #

@pytest.mark.parametrize("market,tr", [("ES", "20120101-20130101"), ("ES", "20250910-20251001"),
                                       ("ES", "20140101-20160101"), ("MNQ", "20221001-20230101"),
                                       ("ES", "20260910-20261001"), ("MGC", "20200101-20210101")])
def test_guard_refuses_protected_data(market, tr):
    with pytest.raises(guard.GuardError):
        guard.check(market, tr)


def test_guard_refuses_unknown_market():
    with pytest.raises(guard.GuardError):
        guard.check("NAS100")


def test_guard_default_is_l_and_clip_drops_outside():
    assert guard.check("ES") == register.l_timerange("ES")
    df = pd.concat([_walk("2014-12-29", "2015-01-03"), _walk("2016-01-04", "2016-01-06")], ignore_index=True)
    out = guard.clip(df, "ES")
    assert len(out) and out["date"].min() >= pd.Timestamp("2015-01-01", tz="UTC")


def test_rejected_experiments_are_registered(tmp_path):
    df = _walk()
    with pytest.raises(guard.GuardError):
        _run(_cfg(data={"timerange": "20120101-20130101"}), df, tmp_path)
    with pytest.raises(engine.ResearchError):
        _run(_cfg(horizons=[]), df, tmp_path)
    ev = registry.experiments("rs-test-hour-open", tmp_path / "reg")
    assert [e["status"] for e in ev] == ["rejected", "rejected"]
    assert all(e["reason"] for e in ev)


@pytest.mark.parametrize("body", [b"{zl\xc3\xbd json", b"[1, 2]", b'{"hypothesis_id": "rs-ine-meno"}',
                                  '{"explanation": "ľšč"}'.encode("cp1250")])
def test_unloadable_config_is_rejected_under_file_name(tmp_path, body):
    """§3.2: zlý JSON, kódovanie, iný typ alebo iné meno súboru ide do registra ako zamietnutie (audit zadania, nález 10)."""
    p = tmp_path / "rs-zly.json"
    p.write_bytes(body)
    with pytest.raises(engine.ResearchError):
        engine.run(p, root=tmp_path / "reg", out_dir=tmp_path / "out", code="test")
    ev = registry.experiments("rs-zly", tmp_path / "reg")
    assert [e["status"] for e in ev] == ["rejected"] and ev[0]["load_error"] and ev[0]["reason"]
    with pytest.raises(engine.ResearchError):                          # chýbajúci súbor sa nezapíše
        engine.run(tmp_path / "rs-nie-je.json", root=tmp_path / "reg", out_dir=tmp_path / "out", code="test")
    assert registry.experiments("rs-nie-je", tmp_path / "reg") == []
    for name in ("config", "legacy-x"):                                 # meno bez tvaru rs-… sa nezapíše (kontrola A)
        q = tmp_path / f"{name}.json"
        q.write_text('{"hypothesis_id": "rs-ine"}', encoding="utf-8")
        with pytest.raises(engine.ResearchError):
            engine.run(q, root=tmp_path / "reg", out_dir=tmp_path / "out", code="test")
        assert registry.experiments(name, tmp_path / "reg") == []


def test_hypothesis_without_task_needs_free(tmp_path):
    """§19 (audit zadania, nález 4): hypotéza bez úlohy ide len s `free`; register zapíše voľný beh."""
    df = _walk()
    with pytest.raises(engine.ResearchError, match="--free"):
        _run(_cfg(), df, tmp_path, free=False)
    ev = registry.experiments("rs-test-hour-open", tmp_path / "reg")
    assert [e["status"] for e in ev] == ["rejected"]
    _run(_cfg(), df, tmp_path)
    started = [e for e in registry.experiments("rs-test-hour-open", tmp_path / "reg") if e["status"] == "started"]
    assert started and started[-1]["free"] is True


def test_uncommitted_config_is_rejected(tmp_path):
    p = tmp_path / "rs-test-hour-open.json"
    import json
    p.write_text(json.dumps(_cfg()), encoding="utf-8")
    with pytest.raises(engine.ResearchError, match="commit"):
        engine.run(p, root=tmp_path / "reg", committed=lambda _p: False)
    assert registry.experiments("rs-test-hour-open", tmp_path / "reg")[0]["status"] == "rejected"


def test_experiment_registered_before_and_after(tmp_path):
    res = _run(_cfg(params={"n": [1, 2]}, event={"op": "and", "args": [
        {"op": "eq", "args": [{"f": "minute"}, 0]}, {"op": "ge", "args": [{"f": "consecutive_up"}, 0]}]},
        filters=[{"name": "dummy", "expr": {"op": "ge", "args": ["$n", 0]}}]), _walk(), tmp_path)
    ev = registry.experiments("rs-test-hour-open", tmp_path / "reg")
    assert [e["status"] for e in ev] == ["started", "done"]
    assert ev[0]["variants_planned"] == 2 and ev[1]["variants_done"] == 2
    assert ev[0]["data"]["ES"]["timerange"] == "20160104-20160220" and ev[0]["seed"] == 7
    assert ev[1]["experiment"] == res["experiment"] == ev[0]["experiment"]
    # varianty idú do N rodiny, do rozpočtu 300 ani do N pre DSR nie
    assert register.research_variants("rs-test-hour-open", tmp_path / "reg") == 2
    assert register.n_trials(register.attempts("rs-test-hour-open", tmp_path / "reg")) == 0


def test_failed_experiment_registered(tmp_path):
    def boom(m):
        raise RuntimeError("bez nástroja")
    with pytest.raises(RuntimeError):
        engine.run(_cfg(), root=tmp_path / "reg", out_dir=tmp_path / "out", free=True,
                   loader=lambda m, tr: (_walk(), {}, []), instrument=boom, code="test")
    ev = registry.experiments("rs-test-hour-open", tmp_path / "reg")
    assert [e["status"] for e in ev] == ["started", "failed"] and "bez nástroja" in ev[1]["reason"]


# -- kvalita dát ---------------------------------------------------------------- #

def test_quality_clean_synthetic_has_no_errors():
    rows = quality.check(_walk(), market="ES", inst=_inst(), rolls=[])
    assert not quality.has_errors(rows), [r for r in rows if r["status"] == "error"]


def test_quality_detects_duplicates_order_ohlc_and_timezone():
    df = _walk()
    bad = pd.concat([df.iloc[:100], df.iloc[50:60], df.iloc[100:]], ignore_index=True)
    bad.loc[5, "high"] = bad.loc[5, "low"] - 1
    rows = {r["check"]: r["status"] for r in quality.check(bad, market="ES", inst=_inst(), rolls=[])}
    assert rows["duplicates"] == "error" and rows["chronology"] == "error" and rows["ohlc"] != "ok"
    shifted = df.copy()
    shifted["date"] = shifted["date"] + pd.Timedelta(hours=1)       # zlé časové pásmo
    rows = {r["check"]: r["status"] for r in quality.check(shifted, market="ES", inst=_inst(), rolls=[])}
    assert rows["trading_hours"] == "warning" or rows["dst"] == "error"


# -- premenné a look-ahead ----------------------------------------------------- #

def _frame(df=None, tf=1):
    df = _walk() if df is None else df
    bars = df if tf == 1 else ft.resample_ohlcv(df, tf)
    return ft.Frame(bars, tf_minutes=tf, m1=df)


def test_features_match_manual():
    fr = _frame()
    c = fr.bars["close"].to_numpy()
    np.testing.assert_allclose(fr.series("sma", length=5).to_numpy()[4:20],
                               [c[i - 4:i + 1].mean() for i in range(4, 20)])
    e = [c[0]]
    for x in c[1:30]:
        e.append(e[-1] + 2 / 11 * (x - e[-1]))
    np.testing.assert_allclose(fr.series("ema", length=10).to_numpy()[9:30], e[9:30])
    d = np.diff(c[:60])
    up, dn = np.clip(d, 0, None), np.clip(-d, 0, None)
    au, ad = up[:14].mean(), dn[:14].mean()          # Pine ta.rma: začiatok z SMA
    assert fr.series("rsi", length=14).to_numpy()[14] == pytest.approx(100 - 100 / (1 + au / ad))
    au, ad = au + (up[14] - au) / 14, ad + (dn[14] - ad) / 14
    assert fr.series("rsi", length=14).to_numpy()[15] == pytest.approx(100 - 100 / (1 + au / ad))
    assert np.isnan(fr.series("rsi", length=14).to_numpy()[13])
    tr = fr.series("tr").to_numpy()
    assert fr.series("atr", length=14).to_numpy()[13] == pytest.approx(tr[:14].mean())
    w = np.arange(1, 6)
    assert fr.series("wma", length=5).to_numpy()[10] == pytest.approx((c[6:11] * w).sum() / w.sum())
    m = hy.evaluate({"op": "cross_above", "args": ["close", {"f": "sma", "length": 5}]}, fr, {}).to_numpy()
    s = fr.series("sma", length=5).to_numpy()
    want = (c > s) & (np.roll(c, 1) <= np.roll(s, 1))
    want[:5] = False
    assert np.array_equal(m == 1, want)


def _same_prefix(a: np.ndarray, b: np.ndarray, k: int) -> bool:
    a, b = np.asarray(a, dtype="float64")[:k], np.asarray(b, dtype="float64")[:k]
    return bool(np.all((np.isnan(a) & np.isnan(b)) | np.isclose(a, b, rtol=1e-9, atol=1e-9)))


@pytest.mark.parametrize("name", sorted(ft.REGISTRY))
def test_no_lookahead_every_feature(name):
    df = _walk(end="2016-01-20")
    full = _frame(df, 5)
    k = len(full) * 2 // 3
    cut = ft.Frame(full.bars.iloc[:k].copy(), tf_minutes=5, m1=df[df["date"] < full.close_time.iloc[k - 1]].copy())
    if name in ft.XM_FEATURES:          # druhý trh je orezaný na ten istý čas ako prvý
        o = _walk(end="2016-01-20", seed=9)
        full.others["ES"] = _frame(o, 5)
        oc_ = o[o["date"] < full.close_time.iloc[k - 1]].reset_index(drop=True)
        cut.others["ES"] = _frame(oc_, 5)
    assert _same_prefix(full.series(name).to_numpy(), cut.series(name).to_numpy(), k), name


def test_higher_tf_only_after_close():
    df = _walk(end="2016-01-12")
    fr = _frame(df, 5)
    v = fr.series_htf("1h", "close").to_numpy()
    h1 = ft.resample_ohlcv(df, 60).set_index("date")["close"]
    for i in range(50, 400, 37):
        t_close = fr.close_time.iloc[i]
        done = h1[h1.index + pd.Timedelta(hours=1) <= t_close]
        assert v[i] == done.iloc[-1]
    k = len(fr) // 2
    cut = ft.Frame(fr.bars.iloc[:k].copy(), tf_minutes=5, m1=df[df["date"] < fr.close_time.iloc[k - 1]].copy())
    assert _same_prefix(v, cut.series_htf("1h", "close").to_numpy(), k)
    assert _same_prefix(fr.series_htf("1h", "rsi").to_numpy(), cut.series_htf("1h", "rsi").to_numpy(), k)


def test_resampling_matches_1m():
    df = _walk(end="2016-01-08")
    b5 = ft.resample_ohlcv(df, 5)
    g = df.set_index("date").resample("5min", origin="epoch").agg({"high": "max", "low": "min", "volume": "sum"}).dropna()
    j = b5.set_index("date").join(g.add_suffix("_1m"), how="inner")
    assert (j["high"] == j["high_1m"]).all() and (j["low"] == j["low_1m"]).all() and (j["volume"] == j["volume_1m"]).all()


def test_operators_three_valued_and_sequence():
    fr = _frame()
    n = hy.evaluate({"op": "not", "args": [{"op": "gt", "args": [{"f": "sma", "length": 50}, 0]}]}, fr, {}).to_numpy()
    assert np.isnan(n[:49]).all() and (n[49:] == 0).all()
    seq = hy.evaluate({"op": "sequence", "n": 3, "args": [{"op": "eq", "args": [{"f": "minute"}, 0]},
                                                         {"op": "eq", "args": [{"f": "minute"}, 2]}]}, fr, {}).to_numpy()
    mins = fr.ny.dt.minute.to_numpy()
    prev0 = np.array([any(mins[max(0, i - 3):i] == 0) for i in range(len(mins))])
    assert np.array_equal(seq == 1, (mins == 2) & prev0)
    with pytest.raises(hy.HypothesisError):
        hy.evaluate({"f": "close", "shift": -1}, fr, {})


# -- skener, vstup, výsledky ---------------------------------------------------- #

def test_entry_timing_next_open_and_signal_close():
    fr = _frame(tf=5)
    cfg = _cfg(timeframes=["5m"])
    ev, _ = scanner.scan(fr, cfg, {}, market="ES", tf="5m", experiment="x", variant_id="v", warmup=50, max_horizon=10)
    i = ev["signal_index"].to_numpy()
    assert np.array_equal(ev["entry_price"].to_numpy(), fr.bars["open"].to_numpy()[i + 1])
    assert (pd.to_datetime(ev["signal_available"]) == pd.to_datetime(ev["timestamp"]) + pd.Timedelta(minutes=5)).all()
    en = scanner.entries(fr, {"mode": "signal_close"})
    assert en["theoretical"].all() and np.array_equal(en["price"][:-1], fr.bars["close"].to_numpy()[:-1])
    lat = scanner.entries(fr, {"mode": "latency", "latency_minutes": 2})
    t = pd.to_datetime(lat["time"][100])
    assert t >= pd.to_datetime(fr.close_time.iloc[100]).tz_localize(None) + pd.Timedelta(minutes=2)


def _flat_1m(n=80):
    t = pd.date_range("2016-01-05 15:00", periods=n, freq="1min", tz="UTC")
    c = np.full(n, 100.0)
    return pd.DataFrame({"date": t, "open": c, "high": c + 0.25, "low": c - 0.25, "close": c, "volume": 1.0})


def test_order_entry_limit_and_stop_fill_on_1m():
    """§8.2: limitný a stop príkaz z close ∓ k × ATR signálneho baru, plnený v prvej 1m sviečke, ktorá úroveň dosiahne."""
    i = 40                                                  # signálny bar; ATR(14) rovnej rady je 0,5
    lim = {"mode": "order", "type": "limit", "offset_atr": 1.0, "valid_minutes": 5}
    df = _flat_1m()
    df.loc[i + 3, "low"] = 99.0                             # long limit 99,5 sa naplní v 3. minúte za úroveň
    en = scanner.entries(ft.Frame(df, tf_minutes=1), lim, "long")
    assert en["price"][i] == pytest.approx(99.5) and en["bar"][i] == i + 3
    assert pd.Timestamp(en["time"][i]) == df["date"].iloc[i + 3].tz_localize(None)
    assert np.isnan(scanner.entries(ft.Frame(df, tf_minutes=1), {**lim, "valid_minutes": 2}, "long")["price"][i])
    df.loc[i + 2, ["open", "low"]] = [99.0, 98.9]           # medzera pod úroveň: limit dostane lepší open
    assert scanner.entries(ft.Frame(df, tf_minutes=1), lim, "long")["price"][i] == pytest.approx(99.0)
    stop = {"mode": "order", "type": "stop", "offset_atr": 1.0, "valid_minutes": 5}
    df = _flat_1m()
    df.loc[i + 2, "high"] = 101.0                           # long stop 100,5
    assert scanner.entries(ft.Frame(df, tf_minutes=1), stop, "long")["price"][i] == pytest.approx(100.5)
    df.loc[i + 2, "open"] = 101.0                           # medzera cez stop: horší open
    assert scanner.entries(ft.Frame(df, tf_minutes=1), stop, "long")["price"][i] == pytest.approx(101.0)
    df = _flat_1m()
    df.loc[i + 4, "high"] = 100.6                           # short limit 100,5 nad close
    en = scanner.entries(ft.Frame(df, tf_minutes=1), lim, "short")
    assert en["price"][i] == pytest.approx(100.5) and en["bar"][i] == i + 4
    with pytest.raises(hy.HypothesisError, match="smer"):
        scanner.entries(ft.Frame(df, tf_minutes=1), lim, "both")


def test_order_entry_pass_ticks_roll_and_short_stop():
    """§8.2 po kontrole C: limit chce prechod o `pass_pts`, úroveň po rolovaní × jump, short stop s medzerou."""
    i = 40
    lim = {"mode": "order", "type": "limit", "offset_atr": 1.0, "valid_minutes": 5}
    df = _flat_1m()
    df.loc[i + 2, "low"] = 99.4                             # dotyk pod úroveň 99,5, ale nie o 0,25
    fr = ft.Frame(df, tf_minutes=1)
    assert scanner.entries(fr, lim, "long")["price"][i] == pytest.approx(99.5)
    assert np.isnan(scanner.entries(fr, lim, "long", pass_pts=0.25)["price"][i])
    df.loc[i + 3, "low"] = 99.2
    assert scanner.entries(ft.Frame(df, tf_minutes=1), lim, "long", pass_pts=0.25)["bar"][i] == i + 3
    # prepnutie kontraktu v okne: nový kontrakt o 1 % vyššie, úroveň 99,5 × 1,01 = 100,495; low 100,3 ju dosiahne
    df = _flat_1m()
    t_sw = df["date"].iloc[i + 2].tz_localize(None).to_datetime64()
    df.loc[i + 2:, ["open", "high", "low", "close"]] = df.loc[i + 2:, ["open", "high", "low", "close"]] * 1.01
    df.loc[i + 3, "low"] = 100.3
    en = scanner.entries(ft.Frame(df, tf_minutes=1), lim, "long", switches=[(t_sw, 1.01)])
    assert en["price"][i] == pytest.approx(99.5 * 1.01) and en["bar"][i] == i + 3
    assert np.isnan(scanner.entries(ft.Frame(df, tf_minutes=1), lim, "long")["price"][i])
    stop = {"mode": "order", "type": "stop", "offset_atr": 1.0, "valid_minutes": 5}
    df = _flat_1m()
    df.loc[i + 2, ["open", "low"]] = [99.0, 98.9]           # short stop 99,5: medzera dole, horší open 99,0
    assert scanner.entries(ft.Frame(df, tf_minutes=1), stop, "short")["price"][i] == pytest.approx(99.0)


def test_order_entry_path_ignores_extreme_before_fill_and_tf5():
    """Kontrola C: MFE v minúte plnenia limitu nevidí high pred plnením; pri TF 5m je bar vstupu bar plnenia."""
    df = _flat_1m(120)
    df.loc[84, ["high", "low", "close"]] = [101.0, 99.0, 99.4]   # minúta 84: najprv hore 101, potom limit 99,5
    fr5 = ft.Frame(ft.resample_ohlcv(df, 5), tf_minutes=5, m1=df)
    i = 15                                                         # bar 15 = minúty 75 až 79, zatvorenie 80
    lim = {"mode": "order", "type": "limit", "offset_atr": 1.0, "valid_minutes": 10}
    en = scanner.entries(fr5, lim, "long")
    atr = fr5.series("atr", length=14).to_numpy()[i]
    assert en["bar"][i] == 16 and en["price"][i] == pytest.approx(100.0 - atr)
    ev = pd.DataFrame({"signal_index": [i], "entry_index": [en["bar"][i]], "entry_price": [en["price"][i]],
                       "entry_time": [en["time"][i]], "atr": [atr], "direction": [1],
                       "fill_hi": [en["fill_hi"][i]], "fill_lo": [en["fill_lo"][i]]})
    ex, _ = oc.excursions(fr5, ev, [1])
    assert ex["mfe_atr_h1"].iloc[0] < (101.0 - en["price"][i]) / atr      # high 101 bol pred plnením
    assert ex["mae_atr_h1"].iloc[0] == pytest.approx((en["price"][i] - 99.0) / atr)


def test_order_entry_fill_extremes_survive_roll_bar_recompute():
    """Kontrola C, kolo 2: bar TF cez prepnutie kontraktu (7m) pri `roll: adjust` zachová extrémy minúty plnenia."""
    t = pd.date_range("2016-01-05 22:00", periods=240, freq="1min", tz="UTC")
    c = np.full(240, 100.0)
    df = pd.DataFrame({"date": t, "open": c, "high": c + 0.25, "low": c - 0.25, "close": c, "volume": 1.0})
    df.loc[119, ["high", "low", "close"]] = [101.0, 99.0, 99.4]       # 23:59: najprv 101, potom limit 99,5
    fr = ft.Frame(ft.resample_ohlcv(df, 7), tf_minutes=7, m1=df)
    i = 16                                                            # 23:51 až 23:58; bar 17 obsahuje 00:00
    sw = ((pd.Timestamp("2016-01-06 00:00").to_datetime64(), 1.0),)
    lim = {"mode": "order", "type": "limit", "offset_atr": 1.0, "valid_minutes": 10}
    en = scanner.entries(fr, lim, "long", switches=sw)
    atr = fr.series("atr", length=14).to_numpy()[i]
    assert en["bar"][i] == 17
    ev = pd.DataFrame({"signal_index": [i], "entry_index": [17], "entry_price": [en["price"][i]],
                       "entry_time": [en["time"][i]], "atr": [atr], "direction": [1],
                       "fill_hi": [en["fill_hi"][i]], "fill_lo": [en["fill_lo"][i]]})
    ex, _ = oc.excursions(fr, ev, [1], adjust=oc.RollAdjust(en["time"], sw))
    assert ex["mfe_atr_h1"].iloc[0] == pytest.approx((100.25 - en["price"][i]) / atr)   # high 101 bol pred plnením


def test_order_entry_validation_and_engine_run(tmp_path):
    ok = {"mode": "order", "type": "limit", "offset_atr": 0.5, "valid_minutes": 30}
    assert hy.validate(_cfg(entry=ok)) == []
    for bad, msg in (({**ok, "type": "market"}, "entry.type"), ({**ok, "offset_atr": -1}, "offset_atr"),
                     ({**ok, "offset_atr": float("nan")}, "offset_atr"), ({**ok, "valid_minutes": 0}, "valid_minutes"),
                     ({**ok, "valid_minutes": 1.5}, "valid_minutes")):
        assert any(msg in x for x in hy.validate(_cfg(entry=bad))), bad
    assert any("jeden smer" in x for x in hy.validate(_cfg(entry=ok, direction="nondirectional",
                                                            primary_metric="abs_atr@10")))
    res = _run(_cfg(timeframes=["5m"], entry=ok), _walk(), tmp_path)
    ev = pd.read_csv(res["files"]["events_csv"])
    assert len(ev) and not ev["theoretical_entry"].any()
    assert res["result"]["rows"][0]["events"] == len(ev)


def test_repeat_rules():
    fr = _frame(tf=5)
    dirs = np.full(len(fr), np.nan)
    dirs[[100, 101, 102, 110, 130]] = 1
    cfg = _cfg()
    get = lambda mode, **kw: list(scanner.apply_repeat(dirs, fr, {**cfg, "repeat": {"mode": mode, **kw}}, {}, 20))  # noqa: E731
    assert get("every") == [100, 101, 102, 110, 130]
    assert get("first") == [100, 110, 130]
    assert get("cooldown", bars=5) == [100, 110, 130]
    assert get("non_overlapping") == [100, 130]


def test_costs_rolls_and_incomplete():
    fr = _frame(tf=5)
    inst = _inst(cost=0.5)
    en = scanner.entries(fr, {"mode": "next_open"})
    roll_day = pd.Timestamp(fr.bars["date"].iloc[len(fr) // 2]).normalize()
    rolls = [{"date": str(roll_day.date()), "contract": "ESH6", "from": "ESZ5"}]
    bo = oc.BarOutcomes(fr, 10, en, inst, oc.roll_windows(rolls))
    i = np.arange(100, 110)
    np.testing.assert_allclose(bo.values("net_pts", i, np.ones(10)), bo.gross_pts[i] - 1.0)
    np.testing.assert_allclose(bo.values("net_pts", i, -np.ones(10)), -bo.gross_pts[i] - 1.0)
    et = pd.to_datetime(en["time"])
    near = (et >= (roll_day - pd.Timedelta(days=1)).tz_localize(None)) & (et <= (roll_day + pd.Timedelta(days=1)).tz_localize(None))
    assert bo.roll[np.flatnonzero(near)[:-20]].all() and not bo.eligible[bo.roll].any()
    assert not bo.complete[-10:].any() and bo.complete[-12]


def test_mae_mfe_handcrafted():
    t = pd.date_range("2016-01-05 15:00", periods=60, freq="1min", tz="UTC")
    c = np.full(60, 100.0)
    df = pd.DataFrame({"date": t, "open": c, "high": c + 0.25, "low": c - 0.25, "close": c, "volume": 1.0})
    df.loc[51, ["high"]] = 103.0     # MFE +3 na 2. bare po signáli 49 (vstup 50)
    df.loc[53, ["low"]] = 98.0       # MAE −2 na 4. bare
    fr = ft.Frame(df, tf_minutes=1)
    ev = pd.DataFrame({"signal_index": [49], "entry_index": [50], "entry_price": [100.0], "atr": [1.0], "direction": [1]})
    ex, summ = oc.excursions(fr, ev, [1, 2, 5], targets=(1.0, 2.5))
    assert ex["mfe_atr_h1"].iloc[0] == pytest.approx(0.25) and ex["mfe_atr_h2"].iloc[0] == pytest.approx(3.0)
    assert ex["mae_atr_h2"].iloc[0] == pytest.approx(0.25) and ex["mae_atr_h5"].iloc[0] == pytest.approx(2.0)
    assert ex["t_mfe_h5"].iloc[0] == 2 and ex["t_mae_h5"].iloc[0] == 4 and ex["t_target_2.5atr"].iloc[0] == 2
    ev["direction"] = [-1]
    ex, _ = oc.excursions(fr, ev, [5])
    assert ex["mfe_atr_h5"].iloc[0] == pytest.approx(2.0) and ex["mae_atr_h5"].iloc[0] == pytest.approx(3.0)


def test_cumulative_mae_mfe_per_bar_in_summary():
    """§9: súhrn má kumulatívne MFE a MAE po každom bare do najdlhšieho horizontu (audit zadania, nález 9)."""
    t = pd.date_range("2016-01-05 15:00", periods=60, freq="1min", tz="UTC")
    c = np.full(60, 100.0)
    df = pd.DataFrame({"date": t, "open": c, "high": c + 0.25, "low": c - 0.25, "close": c, "volume": 1.0})
    df.loc[51, ["high"]] = 103.0
    df.loc[53, ["low"]] = 98.0
    fr = ft.Frame(df, tf_minutes=1)
    ev = pd.DataFrame({"signal_index": [49], "entry_index": [50], "entry_price": [100.0], "atr": [1.0], "direction": [1]})
    _, summ = oc.excursions(fr, ev, [1, 2, 5])
    path = summ["path"]
    assert path["bars"] == 5 and path["n"] == 1 and path["labels"] == ["mfe", "mae"]
    assert path["at"] == [1, 2, 3, 4, 5] and path["n_at"] == [1, 1, 1, 1, 1]
    assert path["fav_mean"] == pytest.approx([0.25, 3.0, 3.0, 3.0, 3.0])
    assert path["adv_mean"] == pytest.approx([0.25, 0.25, 0.25, 2.0, 2.0])
    assert path["fav_median"] == path["fav_mean"]
    # udalosť neúplná pri najdlhšom horizonte do krivky nejde
    _, summ = oc.excursions(fr, ev, [5], valid={5: np.array([False])})
    assert "path" not in summ
    # neskorší vstup jednej udalosti (latencia) nevynuluje bar 1 ostatných (kontrola A)
    ev2 = pd.DataFrame({"signal_index": [49, 30], "entry_index": [50, 32], "entry_price": [100.0, 100.0],
                        "atr": [1.0, 1.0], "direction": [1, 1]})
    _, summ = oc.excursions(fr, ev2, [5])
    assert summ["path"]["n_at"] == [1, 2, 2, 2, 2] and summ["path"]["fav_mean"][0] == pytest.approx(0.25)
    # dlhý horizont sa zredukuje na PATH_POINTS bodov
    t3 = pd.date_range("2016-01-05 15:00", periods=1500, freq="1min", tz="UTC")
    c3 = np.full(1500, 100.0)
    fr3 = ft.Frame(pd.DataFrame({"date": t3, "open": c3, "high": c3 + 0.25, "low": c3 - 0.25, "close": c3,
                                 "volume": 1.0}), tf_minutes=1)
    ev3 = pd.DataFrame({"signal_index": [5], "entry_index": [6], "entry_price": [100.0], "atr": [1.0], "direction": [1]})
    _, summ = oc.excursions(fr3, ev3, [7, 1200])
    at = summ["path"]["at"]
    assert at[0] == 1 and at[-1] == 1200 and 7 in at and len(summ["path"]["fav_mean"]) == len(at)
    assert oc.PATH_POINTS <= len(at) <= oc.PATH_POINTS + 2


# -- štatistika ------------------------------------------------------------------- #

def test_hac_matches_vault_and_bhy_is_overfit():
    x = np.random.default_rng(3).normal(0.1, 1, 400)
    var, _ = stats.hac(x, stats.nw_lag(len(x)))
    assert x.mean() / np.sqrt(var) == pytest.approx(vault.newey_west_t(list(x)), rel=1e-9)
    assert stats.bhy_adjust is overfit.bhy_adjust


def test_overlapping_events_reduce_n_eff():
    rng = np.random.default_rng(5)
    r = rng.normal(0, 1, 6000)
    fwd = np.convolve(r, np.ones(20), "valid")[1:]       # výnos 20 barov dopredu, každý bar
    idx = np.arange(len(fwd))
    st = stats.describe(fwd, idx, 20, bootstrap=200)
    assert st["hac_lag"] >= 19 and st["n_eff"] < st["n"] / 3
    assert st["non_overlapping"]["n"] == pytest.approx(len(fwd) / 20, abs=2)


def test_false_discovery_rate_on_null_overlapping():
    rng = np.random.default_rng(11)
    hits = 0
    reps = 300
    for _ in range(reps):
        r = rng.normal(0, 1, 2000)
        idx = np.sort(rng.choice(np.arange(5, 1980), 300, replace=False))
        fwd = np.array([r[i + 1:i + 11].sum() for i in idx])
        st = stats.describe(fwd, idx, 10, bootstrap=50)
        hits += st["p_hac"] < 0.05
    assert 0.01 <= hits / reps <= 0.09


def test_false_discovery_rate_after_bhy_across_variants_and_horizons():
    """§20: podiel falošných objavov po BHY cez varianty a horizonty jedného radu je ≤ 0,05 (audit zadania, nález 8).

    - Každé opakovanie má 18 nulových testov a 6 testov s vloženou výhodou na tom istom rade.
    - Závislosť je hlavne medzi horizontmi 5, 10 a 20 barov tých istých udalostí; varianty zdieľajú asi 8 % udalostí.
    - Test meria FDR celej cesty `describe` → `bhy_adjust`; vzorec BHY s faktorom c(m) overuje `test_overfit.py`.
    """
    rng = np.random.default_rng(23)
    reps, fdp, power, raw = 100, [], [], []
    for _ in range(reps):
        r = rng.normal(0, 1, 3000)
        ps, null = [], []
        for v in range(8):
            idx = np.sort(rng.choice(np.arange(5, 2970), 250, replace=False))
            edge = v < 2
            for h in (5, 10, 20):
                fwd = np.array([r[i + 1:i + 1 + h].sum() for i in idx]) + (0.35 * np.sqrt(h) if edge else 0.0)
                ps.append(stats.describe(fwd, idx, h, bootstrap=20)["p_hac"])
                null.append(not edge)
        adj = np.asarray(stats.bhy_adjust(ps))
        null = np.asarray(null)
        disc = adj < 0.05
        fdp.append((disc & null).sum() / max(int(disc.sum()), 1))
        power.append((disc & ~null).sum() / int((~null).sum()))
        bare = np.asarray(ps) < 0.05
        raw.append((bare & null).sum() / max(int(bare.sum()), 1))
    assert np.mean(fdp) <= 0.05
    assert np.mean(power) > 0.5
    assert np.mean(raw) > np.mean(fdp)               # korekcia podiel falošných objavov zníži


def test_baseline_matches_on_null_and_finds_selection():
    fr = _frame(tf=5)
    en = scanner.entries(fr, {"mode": "next_open"})
    bo = oc.BarOutcomes(fr, 5, en, _inst())
    elig = np.flatnonzero(bo.eligible)[60:]
    rng = np.random.default_rng(2)
    idx = np.sort(rng.choice(elig, 300, replace=False))
    res = bl.run(bo, "net_atr", idx, np.ones(len(idx)), methods=["random", "circular_shift"], iterations=300, seed=1)
    assert res["random"]["p_value"] > 0.01
    good = elig[np.argsort(bo.gross_pts[elig])[-300:]]       # vybrané podľa budúcnosti = umelá výhoda
    res = bl.run(bo, "net_atr", np.sort(good), np.ones(300), methods=["random", "hour_matched"], iterations=300, seed=1)
    assert res["random"]["p_value"] < 0.01 and res["hour_matched"]["excess"] > 0


# -- celý experiment -------------------------------------------------------------- #

def _drift(t, bump=0.25):
    """Vložený efekt: prvých 10 minút každej hodiny rastie cena o `bump` bodu za minútu."""
    m = t.tz_convert(NY).minute
    return np.where((m >= 1) & (m <= 10), bump, 0.0)


def test_injected_edge_is_detected_and_null_is_not(tmp_path):
    edge = _run(_cfg(), _walk(drift=_drift), tmp_path / "a")
    st = edge["result"]["rows"][0]["horizons"][10]
    assert st["p_adj"] < 0.001 and st["mean"] > 0
    assert edge["result"]["rows"][0]["baseline"]["random"]["p_value"] < 0.01
    assert edge["decision"] == "INCONCLUSIVE" and edge["pending_stability"]
    null = _run(_cfg(), _walk(seed=2), tmp_path / "b")
    assert null["decision"] in ("NO_EDGE_DETECTED", "INCONCLUSIVE", "INSUFFICIENT_SAMPLE")
    assert null["result"]["rows"][0]["horizons"][10]["p_adj"] > 0.05


def test_cost_sensitive_when_costs_eat_the_edge(tmp_path):
    res = _run(_cfg(), _walk(drift=lambda t: _drift(t, 0.05)), tmp_path, cost=3.0)
    assert res["decision"] == "COST_SENSITIVE"


def test_plugin_operator_without_core_change(tmp_path):
    hy.load_plugins()
    assert "inside_bar" in hy.CUSTOM
    cfg = _cfg(event={"op": "custom", "name": "inside_bar", "params": {}}, timeframes=["5m"])
    assert hy.validate(cfg) == []
    res = _run(cfg, _walk(), tmp_path)
    assert res["events"] > 0


def test_reproducible_with_same_seed(tmp_path):
    df = _walk(drift=_drift)
    a = _run(_cfg(), df, tmp_path / "a")["result"]["rows"][0]
    b = _run(_cfg(), df, tmp_path / "b")["result"]["rows"][0]
    for h in (1, 5, 10):
        assert a["horizons"][h]["mean"] == b["horizons"][h]["mean"] and a["horizons"][h]["ci"] == b["horizons"][h]["ci"]
    assert a["baseline"]["random"] == b["baseline"]["random"]


def test_validation_rejects_bad_config():
    errs = hy.validate(_cfg(outcome=["barrier_outcome", "footprint"], horizons=[1, 5], primary_metric="net_atr@10"))
    assert any("footprint" in e for e in errs) and any("horizont" in e for e in errs)
    assert not any("barrier_outcome" in e for e in errs)
    assert hy.validate({**_cfg(), "hypothesis_id": "bad id"})
    assert hy.validate(_cfg(event={"f": "close", "shift": -2}))
    assert hy.validate(_cfg(markets=["NAS100"]))
    c = copy.deepcopy(_cfg())
    del c["explanation"]
    assert "chýba `explanation`" in hy.validate(c)


def test_example_hypothesis_is_valid():
    from tradebot.core.paths import RESEARCH_HYPOTHESES

    for p in RESEARCH_HYPOTHESES.glob("*.json"):
        assert hy.validate(hy.load(p)) == [], p.name


def test_trading_day_of_month_uses_nyse_calendar():
    t = pd.date_range("2021-12-27 15:00", "2022-01-05 15:00", freq="1h", tz="UTC")
    df = pd.DataFrame({"date": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0})
    fr = ft.Frame(df, tf_minutes=60)
    out = pd.DataFrame({"td": fr.trading_day, "pos": fr.series("trading_day_of_month").to_numpy(),
                        "left": fr.series("trading_days_to_month_end").to_numpy()}).drop_duplicates("td").set_index("td")
    from datetime import date
    assert out.loc[date(2021, 12, 31)].tolist() == [22.0, 0.0]      # 24. 12. sviatok, 31. 12. obchodný deň
    assert out.loc[date(2022, 1, 1)].tolist() == [1.0, 19.0]       # víkend patrí k 3. 1.
    assert out.loc[date(2022, 1, 4)].tolist() == [2.0, 18.0]       # január má 20 dní (Deň M. L. Kinga)


def test_trading_days_to_holiday_uses_nyse_calendar():
    t = pd.date_range("2021-06-29 15:00", "2022-01-14 15:00", freq="1h", tz="UTC")
    df = pd.DataFrame({"date": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0})
    fr = ft.Frame(df, tf_minutes=60)
    out = pd.Series(fr.series("trading_days_to_holiday").to_numpy(), index=fr.trading_day).groupby(level=0).first()
    from datetime import date
    assert out[date(2021, 7, 2)] == 0.0 and out[date(2021, 7, 1)] == 1.0   # 4. 7. v nedeľu, sviatok v pondelok 5. 7.
    assert out[date(2021, 11, 24)] == 0.0                                   # streda pred Dňom vďakyvzdania
    assert out[date(2021, 12, 31)] == 10.0                                  # Nový rok 2022 v sobotu sa nedrží; ďalší je 17. 1.
    assert out[date(2022, 1, 14)] == 0.0


def test_minutes_to_ecb_uses_new_york_time_of_each_day():
    # 13:45 Frankfurt = 12:45 UTC v oba dni; New York 07:45 (10. 3. 2016, zimný čas) a 08:45 (12. 3. 2020, USA už letný)
    t = pd.DatetimeIndex(["2015-12-31 12:00", "2016-03-10 12:00", "2020-03-12 12:00", "2020-03-12 12:30"], tz="UTC")
    df = pd.DataFrame({"date": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0})
    v = ft.Frame(df, tf_minutes=30).series("minutes_to_ecb").to_numpy()
    assert np.isnan(v[0])
    assert v[1] == 15.0 and v[2] == 15.0 and v[3] > 0


def test_minutes_to_fomc_counts_to_next_scheduled_decision():
    times = [t for t, _ in ft.fomc_plan()]
    days = [t.tz_convert(ft.NY).date().isoformat() for t in times]
    assert "2020-03-03" not in days and "2020-03-15" not in days    # mimoriadne zasadnutia nie sú vopred známe
    assert "2020-03-18" in days                                     # plánované, zrušené 15. 3. 2020 (audit A2)
    assert "2020-12-16" in days and "2021-01-27" in days
    assert len([d for d in days if "2015" <= d < "2021"]) == 48
    assert all(len([d for d in days if d.startswith(str(y))]) == 8 for y in range(2010, 2027))
    assert times[0] == pd.Timestamp("2010-01-27 14:15", tz=ft.NY)       # čas zo zápisnice, pole `times`
    # 2020-12-16 14:00 New York = 19:00 UTC; bar 30m otvorený 18:00 UTC sa zatvorí 18:30 UTC, teda 30 minút pred
    t = pd.DatetimeIndex(["2009-12-31 12:00", "2020-12-16 18:00", "2020-12-16 18:30", "2020-12-16 19:00"], tz="UTC")
    df = pd.DataFrame({"date": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0})
    v = ft.Frame(df, tf_minutes=30).series("minutes_to_fomc").to_numpy()
    assert np.isnan(v[0])
    assert v[1] == 30.0 and v[2] == 0.0
    assert v[3] == pytest.approx((pd.Timestamp("2021-01-27 19:00", tz="UTC") - pd.Timestamp("2020-12-16 19:30", tz="UTC"))
                                 / pd.Timedelta(minutes=1))


def test_advice_warns_on_clock_event_with_hour_matched_and_on_small_min_effect():
    from tester.research import hypothesis as hy

    cfg = {"event": {"op": "eq", "args": [{"f": "minutes_to_close"}, 0]}, "baseline": {"methods": ["random", "hour_matched"]},
           "primary_metric": "net_atr@92", "min_effect": 0.05, "criteria": {"alpha": 0.05, "power": 0.8}}
    w = hy.advice(cfg)
    assert len(w) == 2 and "hour_matched" in w[0] and "INSUFFICIENT_SAMPLE" in w[1]
    cfg.update(baseline={"methods": ["random"]}, primary_metric="net_atr@46", min_effect=2.0)
    assert hy.advice(cfg) == []                                     # nastavenie úlohy rt-pre-fomc-idx
    cfg["event"] = {"op": "gt", "args": [{"f": "atr"}, 1]}
    cfg["baseline"] = {"methods": ["hour_matched"]}
    assert hy.advice(cfg) == []                                     # udalosť bez času dňa


def test_session_horizons_convert_to_bars_by_market():
    """§8.1: horizont v seansách je k × medián barov na obchodný deň CME v dátach (audit A: bez pevných 1380 minút)."""
    from tradebot.core.candles import resample_ohlcv
    one = lambda idx: pd.DataFrame({"date": idx, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0,  # noqa: E731
                                    "volume": 1.0})
    cme = one(_globex("2016-01-04", "2016-01-30"))
    assert ft.session_length(ft.Frame(cme, tf_minutes=1)) == 1380
    assert ft.session_length(ft.Frame(resample_ohlcv(cme, 30), tf_minutes=30)) == 46
    btc = one(pd.date_range("2020-01-01", "2020-01-20", freq="1h", tz="UTC", inclusive="left"))
    assert ft.session_length(ft.Frame(btc, tf_minutes=60)) == 24
    # CME s dennou prestávkou 16:15 až 16:30 (ES do 25. 6. 2021) má o 15 barov menej
    gap = pd.DatetimeIndex(_globex("2016-01-04", "2016-01-30"))
    nyt = gap.tz_convert(NY)
    keep = ~((nyt.hour == 16) & (nyt.minute >= 15) & (nyt.minute < 30))
    assert ft.session_length(ft.Frame(one(gap[keep]), tf_minutes=1)) == 1365
    assert hy.session_bars(3, 46) == 138
    cfg = _cfg(horizons=[1, 5], horizons_minutes=[60], horizons_sessions=[1, 2], primary_metric="net_atr@5")
    assert hy.horizons_of(cfg, 30, 46) == [1, 2, 5, 46, 92]
    with pytest.raises(hy.HypothesisError):
        hy.horizons_of(cfg, 30)
    assert hy.validate(cfg) == []


def test_session_horizon_runs_through_engine(tmp_path):
    """§8.1: experiment s `horizons_sessions` počíta horizont z dát a zapíše dĺžku seansy do `scan.session_bars`."""
    res = _run(_cfg(timeframes=["30m"], horizons_sessions=[1]), _walk(), tmp_path)
    row = res["result"]["rows"][0]
    assert sorted(row["horizons"]) == [1, 5, 10, 46] and row["scan"]["session_bars"] == 46


@pytest.mark.parametrize("bad", [[0], [1.5], "1", [True]])
def test_session_and_minute_horizons_reject_bad_values(bad):
    for key in ("horizons_sessions", "horizons_minutes"):
        assert any(key in x for x in hy.validate(_cfg(**{key: bad})))
