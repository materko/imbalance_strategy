"""Akceptačné testy výskumu udalostí, Etapa 2 (bariéry, režimy, stabilita, trhy, šablóny, návrh hlavičky).

- Zásah oboch bariér v jednom bare rozhodne 1m; zásah v tej istej minúte je nejednoznačný.
- Režimy sú kauzálne a druhý trh sa zarovná podľa zatvorenia baru bez pohľadu dopredu a so stratou čerstvosti.
- Druhý trh prejde Data Guard so svojím L; experiment bez spoločného obdobia sa odmietne a zapíše.
- Import signálu z behu berie signálny bar pred vstupom a len market príkazy.
- Plató, náklad a oneskorenie vstupu rozhodnú o RESEARCH_CANDIDATE, COST_SENSITIVE a UNSTABLE_EDGE.
- Každá šablóna knižnice prejde kontrolou a dá sa vyhodnotiť; zástupné vysvetlenie sa odmietne.
- Návrh hlavičky vznikne len z kandidáta a jeho riadok o príbuzných hypotézach číta register.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tester import register
from tester.research import barrier as br
from tester.research import construct as cs
from tester.research import decision as dc
from tester.research import features as ft
from tester.research import engine, guard, regimes, registry, signals, stability
from tester.research import hypothesis as hy
from tester.research import library as lb
from tester.research import outcome as oc
from tester.research import report as rp
from tester.research import scanner as sc
from tester.tests.test_research import ES_ROLLS_2016, _cfg, _drift, _inst, _run, _walk


# -- bariéry ------------------------------------------------------------------------ #

def _bars_1m(rows):
    t = pd.date_range("2016-01-05 15:00", periods=len(rows), freq="1min", tz="UTC")
    o, h, lo, c = zip(*rows)
    return pd.DataFrame({"date": t, "open": o, "high": h, "low": lo, "close": c, "volume": 1.0})


def _barrier_case(minute_rows):
    """Signál na bare 0 (5m), vstup na open baru 1 = 100, ATR 1, cieľ a stop 2 ATR."""
    flat = [(100.0, 100.0, 100.0, 100.0)] * 5
    df = _bars_1m(flat + minute_rows + flat * 2)
    fr = ft.Frame(ft.resample_ohlcv(df, 5), tf_minutes=5, m1=df)
    ev = pd.DataFrame({"direction": [1.0], "signal_index": [0], "entry_index": [1], "entry_price": [100.0],
                       "entry_time": [fr.bars["date"].iloc[1]], "atr": [1.0]})
    res = br.analyze(fr, ev, horizon=3, valid=np.array([True]), gross_atr=np.array([0.0]), cost_atr=np.array([0.0]),
                     fav=(2.0,), adv=(2.0,))
    return res["rows"][0]


def test_barrier_same_bar_resolved_by_1m_and_ambiguous_in_same_minute():
    up_first = [(100, 100.5, 99.5, 100), (100, 102.5, 99.8, 102), (102, 102, 97.5, 98), (98, 98, 98, 98),
                (98, 98, 98, 98)]
    r = _barrier_case(up_first)
    assert r["p_fav_first"] == 1.0 and r["p_ambiguous"] == 0.0 and r["exp_conservative"] == 2.0
    down_first = [(100, 100.2, 97.5, 98), (98, 102.5, 98, 102)] + [(102, 102, 102, 102)] * 3
    assert _barrier_case(down_first)["p_adv_first"] == 1.0
    same_minute = [(100, 102.5, 97.5, 100)] + [(100, 100, 100, 100)] * 4
    r = _barrier_case(same_minute)
    assert r["p_ambiguous"] == 1.0 and r["exp_conservative"] == -2.0 and r["exp_optimistic"] == 2.0
    none = [(100, 101, 99, 100)] * 5
    assert _barrier_case(none)["p_none"] == 1.0


# -- režimy a druhý trh ------------------------------------------------------------- #

def test_regime_labels_are_causal():
    df = _walk(end="2016-03-20")
    full = regimes.labels(ft.Frame(ft.resample_ohlcv(df, 5), tf_minutes=5, m1=df))
    cut = df[df["date"] < "2016-02-25"].reset_index(drop=True)
    part = regimes.labels(ft.Frame(ft.resample_ohlcv(cut, 5), tf_minutes=5, m1=cut))
    k = len(part["vol"]) - 1
    for dim in regimes.DIMENSIONS:
        assert list(full[dim][:k]) == list(part[dim][:k]), dim


def _pair_frames(gap=("2020-01-08 15:00", "2020-01-08 16:00")):
    es = _walk("2020-01-06", "2020-01-20", seed=3)
    mnq = _walk("2020-01-06", "2020-01-20", seed=4)
    mnq = mnq[~mnq["date"].between(pd.Timestamp(gap[0], tz="UTC"), pd.Timestamp(gap[1], tz="UTC"),
                                   inclusive="left")].reset_index(drop=True)
    fr = ft.Frame(ft.resample_ohlcv(es, 5), tf_minutes=5, m1=es)
    fr.market = "ES"
    other = ft.Frame(ft.resample_ohlcv(mnq, 5), tf_minutes=5, m1=mnq)
    other.market = "MNQ"
    fr.others["MNQ"] = other
    return fr, other


def test_other_market_aligned_on_close_and_stale_is_nan():
    fr, other = _pair_frames()
    x = fr.series_other("MNQ", "close").to_numpy()
    ct = fr.close_time.to_numpy(dtype="datetime64[ns]")
    oc_ = other.close_time.to_numpy(dtype="datetime64[ns]")
    oclose = other.bars["close"].to_numpy()
    for i in (100, 500, 1500):
        j = np.searchsorted(oc_, ct[i], side="right") - 1
        assert x[i] == oclose[j] and oc_[j] <= ct[i]
    in_gap = (ct > np.datetime64("2020-01-08T15:20")) & (ct <= np.datetime64("2020-01-08T16:00"))
    assert in_gap.any() and np.isnan(x[in_gap]).all()
    assert not np.isnan(fr.series("xm_close", other="MNQ").to_numpy()[200:400]).all()


def test_reference_market_outside_its_l_is_rejected(tmp_path):
    cfg = _cfg(outcome=["directional_return", "relative_return"], outcome_params={"relative_to": "MNQ"})
    with pytest.raises(guard.GuardError):
        _run(cfg, _walk(), tmp_path)
    ev = registry.experiments("rs-test-hour-open", tmp_path / "reg")
    assert ev[-1]["status"] == "rejected" and "MNQ" in ev[-1]["reason"]


def test_relative_return_and_cross_market_run(tmp_path):
    es = _walk("2020-01-06", "2020-02-10", seed=5, drift=_drift)
    mnq = _walk("2020-01-06", "2020-02-10", seed=6)
    cfg = _cfg(markets=["ES", "MYM"], outcome=["directional_return", "relative_return"],
               outcome_params={"relative_to": "MNQ"}, data={"timerange": "20200106-20200210"},
               cross_market={"common_calendar": True})
    res = _run(cfg, None, tmp_path, loader_map={"ES": es, "MYM": es, "MNQ": mnq})
    data = res["result"]["data"]
    assert data["MNQ"]["role"] == "reference" and data["ES"]["role"] == "event"
    assert "rel_pct_h10" in res["result"]["events"].columns
    assert np.isfinite(res["result"]["events"]["rel_pct_h10"]).any()
    cm = res["result"]["cross_market"]
    g = next(iter(cm.values()))
    assert set(g["markets"]) == {"ES", "MYM"} and g["independent_confirmations"] <= 1


# -- import signálu ----------------------------------------------------------------- #

def test_signal_import_uses_bar_before_entry_and_market_orders(tmp_path):
    df = _walk("2016-01-04", "2016-01-08")
    fr = ft.Frame(ft.resample_ohlcv(df, 5), tf_minutes=5, m1=df)
    fr.market = "ES"
    d = fr.bars["date"]
    trades = [{"open_date": str(d.iloc[50]), "is_short": False, "order_type": "market"},
              {"open_date": str(d.iloc[80] + pd.Timedelta(minutes=1)), "is_short": True, "order_type": "market"},
              {"open_date": str(d.iloc[120]), "is_short": False, "order_type": "limit"}]
    run = tmp_path / "runs" / "r1"
    run.mkdir(parents=True)
    (run / "run.json").write_text(json.dumps({"settings": {"pair": "ES/USD", "timerange": "20160104-20160109"}}), encoding="utf-8")
    (run / "trades.json").write_text(json.dumps(trades), encoding="utf-8")
    m = signals.signal_mask(fr, "r1", runs_dir=str(tmp_path / "runs"))
    assert list(np.flatnonzero(m)) == [49, 80]
    assert list(np.flatnonzero(signals.signal_mask(fr, "r1", side="short", runs_dir=str(tmp_path / "runs")))) == [80]
    assert 119 in np.flatnonzero(signals.signal_mask(fr, "r1", include_non_market=True, runs_dir=str(tmp_path / "runs")))
    fr.market = "MNQ"
    with pytest.raises(signals.SignalError):
        signals.signal_mask(fr, "r1", runs_dir=str(tmp_path / "runs"))


# -- stabilita a rozhodnutie -------------------------------------------------------- #

def test_plateau_rule():
    rows = [{"market": "ES", "timeframe": "5m", "params": {"len": v}, "horizons": {10: {"mean": me}}}
            for v, me in ((10, 0.5), (20, 0.45), (30, -0.1))]
    stability.grid(rows, {"params": {"len": [10, 20, 30]}}, 10, stability.rules({}))
    assert [r["plateau"]["ok"] for r in rows] == [True, False, False]


def test_cost_and_delay_sensitivity_on_injected_edge():
    df = _walk(drift=_drift)
    fr = ft.Frame(df, tf_minutes=1, m1=df)
    en = sc.entries(fr, {"mode": "next_open"})
    bo = oc.BarOutcomes(fr, 10, en, _inst(0.5), [], prior_bars=1)
    m = fr.series("minute").to_numpy()
    idx = np.flatnonzero((m == 0) & bo.eligible)
    st = stability.variant(bo, "net_atr", idx, np.ones(len(idx)), years=np.full(len(idx), "2016"), monthly={},
                           alt={}, r=stability.rules({}))
    cost = [st["cost"][k] for k in sorted(st["cost"], key=float)]
    assert all(a > b for a, b in zip(cost, cost[1:]))
    assert st["break_even_cost_mult"] > 0
    assert st["entry_delay"]["0"]["mean"] > st["entry_delay"]["5"]["mean"]


_ST = {"n": 1000, "n_eff": 900, "mean": 0.3, "ci": [0.2, 0.4], "mean_without_top1pct": 0.25}
_BL_OK = {"circular_shift": {"iterations": 1000, "p_value": 0.001}}


@pytest.mark.parametrize("checks,state", [
    ({"years_ok": True, "cost_ok": True, "delay_ok": True, "plateau_ok": None, "concentration_ok": True},
     "RESEARCH_CANDIDATE"),
    ({"years_ok": True, "cost_ok": False, "delay_ok": True, "plateau_ok": True, "concentration_ok": True},
     "COST_SENSITIVE"),
    ({"years_ok": False, "cost_ok": True, "delay_ok": True, "plateau_ok": True, "concentration_ok": True},
     "UNSTABLE_EDGE"),
    ({"years_ok": True, "cost_ok": True, "delay_ok": True, "plateau_ok": False, "concentration_ok": True},
     "UNSTABLE_EDGE"),
    ({"years_ok": None, "cost_ok": True, "delay_ok": True, "plateau_ok": True, "concentration_ok": True},
     "INCONCLUSIVE"),
])
def test_stability_drives_decision(checks, state):
    d = dc.decide(quality_error=False, st=_ST, p_adj=0.001, gross_p_adj=0.0001, baselines=_BL_OK, cfg=_cfg(),
                  net_metric=True, stability=checks)
    assert d["state"] == state
    assert d.get("pending_stability", False) == (state == "INCONCLUSIVE")


@pytest.fixture(scope="module")
def candidate(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("cand")
    cfg = _cfg(data={"timerange": "20161101-20170220"}, outcome=["directional_return", "barrier_outcome"])
    return _run(cfg, _walk("2016-11-01", "2017-02-20", drift=_drift), tmp, rolls=ES_ROLLS_2016), tmp


def test_full_run_reaches_research_candidate(candidate):
    res, _ = candidate
    assert res["decision"] == "RESEARCH_CANDIDATE", res["result"]["decision"]
    row = res["result"]["rows"][0]
    assert set(row["stability"]["yearly"]) == {"2016", "2017"}
    assert row["barrier"]["rows"] and row["regimes"]["cells"]


def test_report_has_all_sections_filled(candidate):
    res, _ = candidate
    html = open(res["files"]["html"], encoding="utf-8").read()
    assert html.count("<h2>") == len(rp.SECTIONS) and "Nevyhodnotené" not in html
    for t in ("Barrier Analysis", "Regime Heatmap", "Cost Sensitivity", "Entry Delay Sensitivity"):
        assert t in html


def test_header_draft_from_candidate_only(candidate):
    res, _ = candidate
    open_dir = Path(res["files"]["html"]).parent
    d = cs.write_draft(open_dir)
    assert d.parent == open_dir and d.name == "header_draft.md"
    text = d.read_text(encoding="utf-8")
    assert "Príbuzné hypotézy (§15): rs-test-hour-open" in text and "DOPLŇ" in text
    fam = register.header_family(text.split("## Štúdie a výskumy", 1)[1].split("##", 1)[0])
    assert fam["related"] == ["rs-test-hour-open"]
    s = json.loads((open_dir / "summary.json").read_text(encoding="utf-8"))
    s["decision"]["state"] = "NO_EDGE_DETECTED"
    with pytest.raises(cs.ConstructError):
        cs.draft(s, json.loads((open_dir / "config.json").read_text(encoding="utf-8")))


# -- knižnica šablón ---------------------------------------------------------------- #

def test_every_template_validates_and_evaluates():
    hy.load_plugins()
    fr, _ = _pair_frames()
    mym = _walk("2020-01-06", "2020-01-20", seed=8)
    fr.others["MYM"] = ft.Frame(ft.resample_ohlcv(mym, 5), tf_minutes=5, m1=mym)
    fr.others["MYM"].market = "MYM"
    assert len(lb.TEMPLATES) >= 60 and {t["group"] for t in lb.TEMPLATES.values()} == set(lb.GROUPS)
    for name in lb.TEMPLATES:
        cfg = lb.make(name, hypothesis_id="rs-tpl-test", run="r1", explanation="test")
        assert hy.validate(cfg) == [], name
        if name == "strategy_signal":
            continue
        params = {k: v[0] for k, v in cfg["params"].items()}
        for key in ("event", "event_short"):
            if key in cfg:
                x = hy.evaluate(cfg[key], fr, params).to_numpy()
                assert set(np.unique(x[~np.isnan(x)])) <= {0.0, 1.0}, (name, key)


def test_template_placeholder_is_rejected_and_write_does_not_overwrite(tmp_path):
    cfg = lb.make("trend_sma_break", hypothesis_id="rs-tpl-sma")
    assert any("zástupný" in e for e in hy.validate(cfg))
    p = lb.write(cfg, directory=tmp_path)
    assert hy.load(p)["template"] == "trend_sma_break"
    with pytest.raises(FileExistsError):
        lb.write(cfg, directory=tmp_path)
    with pytest.raises(ValueError):
        lb.make("xm_divergence", hypothesis_id="rs-x", markets=["MNQ"], other="MNQ")


@pytest.mark.parametrize("code,ok", [("abc123", True), ("abc123+dirty", False), ("unknown", False), ("", False),
                                     (None, False)])
def test_reproducible_code_version(code, ok):
    assert dc.reproducible(code) is ok


def test_candidate_from_dirty_code_drops_to_inconclusive(tmp_path):
    """§17.1: kandidát potrebuje reprodukovateľný kód; verzia `+dirty` dá INCONCLUSIVE s dôvodom."""
    cfg = _cfg(data={"timerange": "20161101-20170220"}, outcome=["directional_return", "barrier_outcome"])
    df = _walk("2016-11-01", "2017-02-20", drift=_drift)
    res = engine.run(cfg, root=tmp_path / "reg", out_dir=tmp_path / "out", free=True,
                     loader=lambda m, tr: (df, {"data_version": "synthetic", "files": []}, list(ES_ROLLS_2016)),
                     instrument=lambda m: _inst(0.01), code="abc123+dirty")
    assert res["decision"] == "INCONCLUSIVE"
    d = res["result"]["rows"][0]["decision"]
    assert d["state"] == "INCONCLUSIVE" and "reprodukovateľná" in d["reasons"][-1]
    done = [e for e in registry.experiments(cfg["hypothesis_id"], tmp_path / "reg") if e["status"] == "done"]
    assert done[-1]["decision"] == "INCONCLUSIVE"


def _git_repo(tmp_path, monkeypatch):
    import subprocess

    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                       cwd=tmp_path, check=True, capture_output=True)
    for f in ("tester/research/engine.py", "tester/overfit.py", "tester/research/hypotheses/rs-a.json",
              "tradebot/strategies/spravy/calendar.json"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text("x\n", encoding="utf-8")
    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "init")
    monkeypatch.setattr(registry, "REPO", tmp_path)
    monkeypatch.setattr(registry, "_FIRST", {})
    return git


def test_code_version_ignores_uncommitted_hypotheses_but_not_code(tmp_path, monkeypatch):
    """Audit A k §17.1: necommitnutá hypotéza alebo úloha nedá `+dirty`, zmena kódu alebo nový plugin áno."""
    _git_repo(tmp_path, monkeypatch)
    assert not registry.code_version().endswith("+dirty")
    (tmp_path / "tester/research/hypotheses/rs-a.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "tester/research/hypotheses/rs-b.json").write_text("{}\n", encoding="utf-8")
    (tmp_path / "tester/research/tasks").mkdir()
    (tmp_path / "tester/research/tasks/rt-x.json").write_text("{}\n", encoding="utf-8")
    assert not registry.code_version().endswith("+dirty")
    for f in ("tester/overfit.py", "tradebot/strategies/spravy/calendar.json", "tester/research/plugins/p.py"):
        monkeypatch.setattr(registry, "_FIRST", {})
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text("y\n", encoding="utf-8")
        assert registry.code_version().endswith("+dirty"), f
        (tmp_path / f).unlink()


def test_code_version_stays_dirty_in_process_and_sees_code_commits(tmp_path, monkeypatch):
    """Kontrola C k §17.1: proces počíta s kódom zo začiatku; vrátená zmena ani commit kódu ho nevyčistí."""
    git = _git_repo(tmp_path, monkeypatch)
    (tmp_path / "tester/overfit.py").write_text("y\n", encoding="utf-8")
    assert registry.code_version().endswith("+dirty")
    git("checkout", "-q", "--", "tester/overfit.py")
    assert registry.code_version().endswith("+dirty")              # moduly v procese sú stále upravené
    monkeypatch.setattr(registry, "_FIRST", {})
    assert not registry.code_version().endswith("+dirty")
    (tmp_path / "tester/research/hypotheses/rs-c.json").write_text("{}\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "hypoteza")
    assert not registry.code_version().endswith("+dirty")          # commit hypotézy kód nemení
    (tmp_path / "tester/research/engine.py").write_text("z\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "kod")
    assert registry.code_version().endswith("+dirty")              # nový kód platí až v novom procese
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "nie-je-repo"))          # git skončí s chybou
    monkeypatch.setattr(registry, "_FIRST", {})
    assert registry.code_version() == "unknown"


def test_not_reproducible_candidate_ranks_above_unstable_and_cost_sensitive():
    """Audit A k §17.1: znížený kandidát ostane stavom experimentu aj pri iných variantoch, s dôvodom."""
    rows = [{"variant_key": "A", "decision": {"state": "RESEARCH_CANDIDATE", "reasons": ["ok"], "p_decision": 0.01}},
            {"variant_key": "B", "decision": {"state": "UNSTABLE_EDGE", "reasons": ["roky"], "p_decision": 0.001}},
            {"variant_key": "C", "decision": {"state": "COST_SENSITIVE", "reasons": ["náklad"], "p_decision": 0.001}},
            {"variant_key": "D", "decision": {"state": "INCONCLUSIVE", "pending_stability": True, "reasons": ["?"],
                                              "p_decision": 0.001}}]
    assert dc.require_reproducible(rows, "abc+dirty") == 1
    top = dc.best(rows)
    assert top["variant"] == "A" and top["state"] == "INCONCLUSIVE" and top["not_reproducible"]
    assert "reprodukovateľná" in top["reasons"][-1]
