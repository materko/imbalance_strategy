"""Back-adjust pomerom (SMERNICA V2 U5.2): `tradebot.core.rolls.back_adjust` a C# `RollAdjust`.

- syntetický rad so skokom pri rolle: upravený rad je spojitý, surový sa nemení;
- bar po poslednom rolle má faktor presne 1,0 (obchod a fill na surovom rade sa primitívom nemenia);
- Python a C# dávajú ten istý faktor a ten istý upravený rad na bit;
- `rolls.json` všetkých futures v archíve má pri každom rolle platný skok.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from tradebot.core.rolls import adjust_factors, back_adjust, roll_points

ROLLS = [
    {"date": "2024-01-01", "contract": "XH4"},
    {"date": "2024-03-15", "contract": "XM4", "from": "XH4", "jump": 1.01},
    {"date": "2024-06-14", "contract": "XU4", "from": "XM4", "jump": 0.98},
]


def _ms(day: str) -> int:
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() * 1000)


def _synthetic() -> tuple[pd.DataFrame, np.ndarray]:
    """Front-month rad z dvoch rollov: podklad `u` je spojitý, kontrakt k = podklad × pomer kontraktu k."""
    t = np.arange(_ms("2024-03-14"), _ms("2024-06-16"), 60_000 * 30, dtype=np.int64)
    u = 100.0 + np.sin(np.arange(len(t)) / 50.0)
    scale = np.where(t < _ms("2024-03-15"), 1 / (1.01 * 0.98), np.where(t < _ms("2024-06-14"), 1 / 0.98, 1.0))
    raw = u * scale
    df = pd.DataFrame({"date": pd.to_datetime(t, unit="ms", utc=True), "open": raw, "high": raw * 1.001,
                       "low": raw * 0.999, "close": raw, "volume": np.arange(len(t), dtype=np.float64)})
    return df, u


def test_roll_points_od_polnoci_utc():
    assert roll_points(ROLLS) == [(_ms("2024-03-15"), 1.01), (_ms("2024-06-14"), 0.98)]
    assert roll_points(ROLLS[:1]) == []
    with pytest.raises(ValueError):
        roll_points([*ROLLS, {"date": "2024-09-13", "contract": "XZ4"}])
    with pytest.raises(ValueError):
        roll_points([*ROLLS, {"date": "2024-09-13", "contract": "XZ4", "jump": 0}])


def test_faktory_su_suffix_sucin():
    p = roll_points(ROLLS)
    t = [_ms("2024-03-14"), _ms("2024-03-15") - 1, _ms("2024-03-15"), _ms("2024-06-14") - 1, _ms("2024-06-14")]
    f = adjust_factors(t, p)
    assert f.tolist() == [1.01 * 0.98, 1.01 * 0.98, 0.98, 0.98, 1.0]


def test_upraveny_rad_je_spojity_a_surovy_sa_nemeni():
    df, u = _synthetic()
    before = df.copy(deep=True)
    adj = back_adjust(df, ROLLS)
    pd.testing.assert_frame_equal(df, before)                      # surový rad (obchod, fill) nedotknutý
    assert np.allclose(adj["close"].to_numpy(), u, rtol=0, atol=1e-9)   # podklad bez skokov
    raw_steps = np.abs(np.diff(np.log(df["close"].to_numpy())))
    adj_steps = np.abs(np.diff(np.log(adj["close"].to_numpy())))
    assert raw_steps.max() > 0.009 and adj_steps.max() < 0.001
    last = df["date"] >= pd.Timestamp("2024-06-14", tz="UTC")
    for col in ("open", "high", "low", "close", "volume"):        # po poslednom rolle bit po bite surový
        assert adj.loc[last, col].to_numpy().view(np.int64).tolist() == df.loc[last, col].to_numpy().view(np.int64).tolist()
    assert adj["volume"].equals(df["volume"]) and adj["date"].equals(df["date"])


def test_bez_rollov_je_kopia():
    df, _ = _synthetic()
    adj = back_adjust(df, ROLLS[:1])
    assert adj is not df
    pd.testing.assert_frame_equal(adj, df)


def test_rolls_json_archivu_maju_skoky():
    from tradebot.core.paths import TESTER_ARCHIVE

    files = sorted((TESTER_ARCHIVE / "databento" / "futures").glob("*-1m.rolls.json"))
    if not files:
        pytest.skip("archív bez rolls.json")
    import json

    for f in files:
        pts = roll_points(json.loads(f.read_text(encoding="utf-8")))
        assert pts, f.name
        assert all(0.9 < j < 1.1 for _t, j in pts), f.name


@pytest.fixture()
def _clr():
    from tradebot.adapters.csharp import bridge

    try:
        bridge._load_clr()
    except bridge.BridgeError as exc:
        pytest.skip(f"pythonnet/CLR nie je k dispozícii: {exc}")


def test_parita_csharp(_clr):
    """`RollAdjust.Factors` a `BackAdjust` = Python na bit (aj čas presne na začiatku rollu)."""
    from System import Array, Double, Int64
    from TradeBot.Backtest import Candles, RollAdjust

    rng = np.random.default_rng(7)
    n_rolls = 40
    starts = np.sort(rng.choice(np.arange(1_262_304_000_000, 1_790_000_000_000, 86_400_000), n_rolls, replace=False))
    jumps = rng.uniform(0.98, 1.025, n_rolls)
    rolls = [{"date": "2009-12-31"}] + [
        {"date": datetime.fromtimestamp(int(s) / 1000, tz=timezone.utc).date().isoformat(), "jump": float(j)}
        for s, j in zip(starts, jumps)]
    points = roll_points(rolls)
    t = np.sort(np.concatenate([rng.integers(1_262_000_000_000, 1_800_000_000_000, 20_000), starts, starts - 60_000]))
    t = np.unique(t // 60_000 * 60_000)
    want_f = adjust_factors(t, points)
    cs_start = Array[Int64]([p[0] for p in points])
    cs_jump = Array[Double]([p[1] for p in points])
    got_f = np.array(list(RollAdjust.Factors(cs_start, cs_jump, Array[Int64]([int(x) for x in t]))))
    assert got_f.view(np.int64).tolist() == want_f.view(np.int64).tolist()

    px = rng.normal(5000, 300, len(t))
    df = pd.DataFrame({"date": pd.to_datetime(t, unit="ms", utc=True), "open": px, "high": px + 3, "low": px - 3,
                       "close": px + 1, "volume": rng.random(len(t))})
    want = back_adjust(df, rolls)
    c = Candles()
    c.Time = Array[Int64]([int(x) for x in t])
    for name in ("open", "high", "low", "close", "volume"):
        setattr(c, name.capitalize(), Array[Double](df[name].tolist()))
    got = RollAdjust.BackAdjust(c, cs_start, cs_jump)
    assert list(got.Time) == t.tolist()
    for name in ("open", "high", "low", "close", "volume"):
        a = np.array(list(getattr(got, name.capitalize())))
        assert a.view(np.int64).tolist() == want[name].to_numpy(np.float64).view(np.int64).tolist(), name
    assert list(c.Close) == df["close"].tolist()                    # surový rad v C# nedotknutý
