"""Testy poľa hypotézy `roll` (horizont cez rolovanie futures, `tester.research.outcome`).

- `roll: exclude` (predvolené) vylúči horizont cez rolovanie ako doteraz.
- `roll: adjust` vydelí ceny nového kontraktu skokom `jump` a udalosť započíta s výnosom starého kontraktu.
- Rolovanie bez `jump` ostane vylúčené aj pri `roll: adjust`.
- Pole s predvolenou hodnotou nemení `config_sha` existujúcich hypotéz.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tester.research import engine, registry, scanner
from tester.research import features as ft
from tester.research import hypothesis as hy
from tester.research import outcome as oc
from tester.tests.test_research import _cfg, _inst, _run, _walk

ROOT = Path(__file__).resolve().parents[2]
T = pd.Timestamp("2016-01-07", tz="UTC")
JUMP = 1.1


def _jumped(n=480):
    """1m rad 20:00 až 04:00 UTC s rastom 0,01 za minútu; od 7. 1. 00:00 je nový kontrakt `JUMP`× drahší."""
    t = pd.date_range("2016-01-06 20:00", periods=n, freq="1min", tz="UTC")
    true = 100 + 0.01 * np.arange(n)
    f = np.where(t >= T, JUMP, 1.0)
    prev = np.concatenate([[true[0]], true[:-1]])
    df = pd.DataFrame({"date": t, "open": prev * f, "high": (true + 0.05) * f, "low": (prev - 0.05) * f,
                       "close": true * f, "volume": 1.0})
    return df, true


def _rolls(jump=True):
    r = {"date": "2016-01-07", "contract": "ESH6", "from": "ESZ5"}
    if jump:
        r["jump"] = JUMP
    return [r]


def test_roll_switches_read_jump():
    sw = oc.roll_switches(_rolls() + [{"date": "2016-03-10"}, {"date": "2016-06-09", "jump": "x"}])
    assert sw[0] == (np.datetime64("2016-01-07T00:00", "ns"), JUMP)
    assert sw[1][1] is None and sw[2][1] is None


@pytest.mark.parametrize("jump", [True, False])
def test_exclude_marks_roll_cross(jump):
    df, _ = _jumped()
    fr = ft.Frame(df, tf_minutes=1, m1=df)
    en = scanner.entries(fr, {"mode": "next_open"})
    rolls = _rolls(jump)
    bo = oc.BarOutcomes(fr, 60, en, _inst(), oc.roll_windows(rolls))
    i = int(df["date"].searchsorted(pd.Timestamp("2016-01-06 23:30", tz="UTC")))
    assert bo.roll[i] and not bo.eligible[i]
    assert bo.adjust is None and bo.roll_divisor is None


def test_adjust_counts_cross_with_old_contract_return():
    df, true = _jumped()
    fr = ft.Frame(df, tf_minutes=1, m1=df)
    en = scanner.entries(fr, {"mode": "next_open"})
    rolls = _rolls()
    h = 60
    bo = oc.BarOutcomes(fr, h, en, _inst(), oc.roll_windows(rolls), switches=oc.roll_switches(rolls))
    d = df["date"]
    i = int(d.searchsorted(pd.Timestamp("2016-01-06 23:30", tz="UTC")))     # vstup starý, výstup nový kontrakt
    k = int(d.searchsorted(pd.Timestamp("2016-01-07 01:00", tz="UTC")))     # celý horizont na novom kontrakte
    assert not bo.roll[i] and bo.eligible[i]
    assert bo.roll_divisor[i] == pytest.approx(JUMP) and bo.roll_divisor[k] == 1.0
    assert bo.gross_pts[i] == pytest.approx(true[i + h] - true[i])
    assert bo.gross_pts[k] == pytest.approx((true[k + h] - true[k]) * JUMP)
    # budúca volatilita bez skoku rolovania: rovnaká ako na rade starého kontraktu
    want = pd.Series(np.log(true)).diff().rolling(h).std().shift(-h).to_numpy()
    assert bo.fvol[i] == pytest.approx(want[i])
    # cesta (MAE, MFE, bariéry) je na úrovni starého kontraktu
    ev = pd.DataFrame({"signal_index": [i], "entry_index": [i + 1], "entry_price": [bo.entry_price[i]],
                       "entry_time": [en["time"][i]]})
    hi, lo, op, _ = oc.path_prices(fr, ev, h, adjust=bo.adjust)
    np.testing.assert_allclose(hi[0], true[i + 1:i + h + 1] + 0.05)
    np.testing.assert_allclose(op[0], true[i:i + h])
    hi0, *_ = oc.path_prices(fr, ev, h)
    assert hi0[0, -1] == pytest.approx((true[i + h] + 0.05) * JUMP)


def test_adjust_without_jump_stays_excluded():
    df, _ = _jumped()
    fr = ft.Frame(df, tf_minutes=1, m1=df)
    en = scanner.entries(fr, {"mode": "next_open"})
    rolls = _rolls(jump=False)
    bo = oc.BarOutcomes(fr, 60, en, _inst(), oc.roll_windows(rolls), switches=oc.roll_switches(rolls))
    i = int(df["date"].searchsorted(pd.Timestamp("2016-01-06 23:30", tz="UTC")))
    assert bo.roll[i] and not bo.eligible[i]
    assert (bo.roll_divisor == 1.0).all()


def test_adjust_signal_close_entry_is_old_contract():
    """Close signálneho baru so zatvorením o 00:00 je cena starého kontraktu; open ďalšieho baru je nový kontrakt."""
    df, true = _jumped()
    fr = ft.Frame(df, tf_minutes=1, m1=df)
    rolls = _rolls()
    i = int(df["date"].searchsorted(T)) - 1
    sc_ = oc.BarOutcomes(fr, 30, scanner.entries(fr, {"mode": "signal_close"}), _inst(), oc.roll_windows(rolls),
                         switches=oc.roll_switches(rolls))
    no = oc.BarOutcomes(fr, 30, scanner.entries(fr, {"mode": "next_open"}), _inst(), oc.roll_windows(rolls),
                        switches=oc.roll_switches(rolls))
    assert sc_.roll_divisor[i] == pytest.approx(JUMP) and no.roll_divisor[i] == 1.0
    assert sc_.gross_pts[i] == pytest.approx(true[i + 30] - true[i])
    assert no.gross_pts[i] == pytest.approx((true[i + 30] - true[i]) * JUMP)


def _engine_cfg(**kw):
    return _cfg(hypothesis_id="rs-test-roll", horizons=[5, 90], primary_metric="net_atr@90",
                data={"timerange": "20160104-20160220"}, **kw)


def test_engine_adjust_matches_series_without_jump(tmp_path):
    base = _walk()
    day = pd.Timestamp("2016-01-20", tz="UTC")
    jumped = base.copy()
    after = jumped["date"] >= day
    for c in ("open", "high", "low", "close"):
        jumped.loc[after, c] *= 2.0                    # skok 2× drží mriežku ticku 0,25
    rolls = [{"date": "2016-01-20", "contract": "ESH6", "from": "ESZ5", "jump": 2.0}]
    ref = _run(_engine_cfg(), base, tmp_path / "ref")["result"]["events"].set_index("timestamp")
    exc = _run(_engine_cfg(), jumped, tmp_path / "exc", rolls=rolls)["result"]
    adj = _run(_engine_cfg(roll="adjust"), jumped, tmp_path / "adj", rolls=rolls)["result"]
    ee, ea = exc["events"], adj["events"]
    assert "roll_adj_h90" not in ee.columns
    cross = ea[(ea["roll_adj_h90"] == 2.0) & ea["complete_h90"] & ~ea["roll_h90"]]
    assert len(cross) >= 1
    for ts, r in cross.set_index("timestamp").iterrows():
        assert r["gross_pts_h90"] == pytest.approx(ref.loc[ts, "gross_pts_h90"])
        assert r["exit_price_h90"] == pytest.approx(ref.loc[ts, "exit_price_h90"])
    assert ee.loc[ee["timestamp"].isin(cross["timestamp"]), "roll_h90"].all()
    n_exc = int((ee["complete_h90"] & ~ee["roll_h90"]).sum())
    n_adj = int((ea["complete_h90"] & ~ea["roll_h90"]).sum())
    assert n_adj > n_exc
    assert adj["rows"][0]["scan"]["roll_adjusted"] == len(cross)
    assert "roll_adjusted" not in exc["rows"][0]["scan"]
    q = {r["check"]: r for r in adj["quality"]["ES"]}["rolls"]
    assert "adjust" in q["detail"] and q["value"]["without_jump"] == 0


def test_explicit_exclude_equals_missing_field(tmp_path):
    df = _walk()
    rolls = [{"date": "2016-01-20", "contract": "ESH6", "from": "ESZ5", "jump": 1.001}]
    a = _run(_engine_cfg(), df, tmp_path / "a", rolls=rolls)["result"]
    b = _run(_engine_cfg(roll="exclude"), df, tmp_path / "b", rolls=rolls)["result"]
    drop = [c for c in a["events"].columns if c in ("experiment", "experiment_id", "event_id")]
    pd.testing.assert_frame_equal(a["events"].drop(columns=drop), b["events"].drop(columns=drop))
    assert json.dumps(a["quality"], default=str) == json.dumps(b["quality"], default=str)


def test_validate_roll_field(tmp_path):
    assert not hy.validate(_engine_cfg(roll="adjust"))
    assert not hy.validate(_engine_cfg(roll="exclude"))
    assert any("`roll`" in e for e in hy.validate(_engine_cfg(roll="ratio")))
    with pytest.raises(engine.ResearchError, match="roll"):
        _run(_engine_cfg(roll="ratio"), _walk(), tmp_path)


@pytest.mark.parametrize("path", sorted((ROOT / "tester" / "research" / "hypotheses").glob("rs-*.json")),
                         ids=lambda p: p.stem)
def test_existing_hypotheses_keep_config_sha(path):
    cfg = hy.load(path)
    before = registry.config_hash(copy.deepcopy(cfg))
    hy.validate(cfg)
    # načítanie ani validate pole `roll` nepridajú; v konfigurácii je len vtedy, keď je v súbore (rs-*-r2 s `adjust`)
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert ("roll" in cfg) == ("roll" in raw) and registry.config_hash(cfg) == before
    reg = ROOT / "tester" / "register" / f"{cfg['hypothesis_id']}.jsonl"
    if reg.exists():
        shas = {json.loads(line).get("config_sha") for line in reg.read_text(encoding="utf-8").splitlines() if line.strip()}
        assert before in shas
