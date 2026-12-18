"""Natívny C# backtest (`tradebot/core/ports/csharp/TradeBot.Backtest/McEmulator.cs`) = Python emulátor MultiCharts, obchod po obchode.

C# strana nepoužije nič z Pythonu: feather číta sama, TF skladá sama (`CandleOps` = `resample_ohlcv`),
seeduje predhistóriu (`seed_engine`), kŕmi HTF feeder a emuluje brokera (`MCRunner` + `emulate`). Keby sa
čokoľvek z toho rozišlo, hyperopt v C# by optimalizoval inú stratégiu, než akú webapp ukazuje.
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from tradebot.core.candles import timeframe_minutes
from tradebot.core.types import INSTRUMENTS
from tradebot.strategies import get_spec
from tester import engines
from tester.compare.csharp_backtest import compare_trades, run_csharp, run_python


def _ms(day: str) -> int:
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


#: (stratégia, profil, inštrument, od, do, --set) — každá C# stratégia, HTF + seeding (IBS), EOD obal,
#: trailing a denný limit výhier. Krátke okná: celé roky prechádza CLI `tester.compare.csharp_backtest`.
#: Okná ležia v L trhu inštrumentu (BTC, MNQ pre NAS100 aj MNQ, ES, MGC, 6E) — SMERNICA V2: testy nečítajú
#: trezor B ani rok A (`tester.register`).
CASES = [
    ("ibsnet", None, "btcusdt_binance", "2021-06-01", "2021-08-01", {}),
    ("ibsnet", None, "btcusdt_binance", "2021-02-01", "2021-04-01",
     {"enableTrailing": True, "rrRatio": 3, "trailActivationR": 1, "trailOffsetR": 0.5, "maxDailyWins": 1}),
    ("ibsentrynet", None, "btcusdt_binance", "2021-06-01", "2021-08-01", {}),
    ("ibsnet", "multicharts_mnq_3m", "mnq_databento", "2021-01-01", "2021-03-01", {}),
    ("orbnet", None, "nas100_dukascopy", "2022-01-01", "2022-03-01", {}),
    ("vwaporbnet", None, "mnq_databento", "2021-01-01", "2022-01-01", {}),   # ZAKLAD_MNQ: riedke obchody
    ("vwaporbneteod", None, "mnq_databento", "2021-01-01", "2022-01-01", {}),   # ZAKLAD_MNQ: riedke obchody
    ("vwapadxnet", None, "mnq_databento", "2021-01-01", "2021-02-01", {}),
    ("noanet", None, "mnq_databento", "2021-01-01", "2021-03-01", {}),
    ("tksnet", None, "mnq_databento", "2021-01-01", "2021-03-01", {}),
    ("tksneteod", None, "mnq_databento", "2021-01-01", "2021-03-01", {}),
    # audit N-CS-6: každá C# stratégia aj EOD kópia, nie len pôvodná sada
    ("ibsentryneteod", "multicharts_mnq_3m", "mnq_databento", "2021-01-01", "2021-03-01", {}),
    ("noaneteod", None, "mnq_databento", "2021-01-01", "2021-03-01", {}),
    ("vwapadxneteod", None, "mnq_databento", "2021-01-01", "2021-02-01", {}),
    ("ibsentryesnet", None, "es_databento", "2025-01-01", "2025-03-01", {}),
    ("nyvaesnet", None, "es_databento", "2025-01-01", "2025-03-01", {}),
    ("fibomgcnet", None, "mgc_databento", "2025-01-01", "2025-03-01", {}),
    ("sdeurnet", None, "6e_databento", "2021-01-01", "2021-03-01", {}),
]


def test_okna_su_v_l_trhu():
    """SMERNICA V2: okno každého prípadu leží v L trhu svojho inštrumentu (nie v trezore B ani v roku A)."""
    from tester import register as rg

    for strategy, _p, inst_key, od, do, _s in CASES + [(s, p, "mnq_databento", *BUG01_WINDOW, {})
                                                       for s, p in BUG01_CASES]:
        tr = f"{od.replace('-', '')}-{do.replace('-', '')}"
        assert rg.zones(tr, rg.market_of_instrument(inst_key)) == ["L"], (strategy, inst_key, tr)


@pytest.fixture(scope="module", autouse=True)
def _clr():
    from tradebot.adapters.csharp import bridge

    try:
        bridge._load_clr()
    except bridge.BridgeError as exc:
        pytest.skip(f"pythonnet/CLR nie je k dispozícii: {exc}")


@pytest.mark.parametrize("strategy,profile,inst_key,day_from,day_to,sets", CASES,
                         ids=[f"{c[0]}-{c[2]}" + ("-set" if c[5] else "") for c in CASES])
def test_native_matches_python_emulator(strategy, profile, inst_key, day_from, day_to, sets):
    inst = INSTRUMENTS[inst_key]
    if not engines.one_minute_file(inst).exists():
        pytest.skip(f"chýbajú 1m dáta {engines.one_minute_file(inst)}")
    tf = timeframe_minutes(get_spec(strategy).default_timeframe)
    args = (strategy, profile, inst, tf, _ms(day_from), _ms(day_to), 0.0005, sets)
    py = run_python(*args)
    cs = run_csharp(*args)
    assert py, "okno bez obchodov nič neoverí — zvoľ iné"
    assert compare_trades(py, cs["trades"]) == []
    if sets.get("enableTrailing"):
        assert any(t["reason"] == "trailing_stop" for t in py), "trailing sa v okne neprejavil"


@pytest.mark.parametrize("minutes", [3, 5, 15, 60, 240, 1440, 10080])
def test_resample_matches_pandas(minutes):
    """`CandleOps.Resample` = `resample_ohlcv` na bit — aj s dierami, NaN a týždňom od pondelka."""
    import numpy as np
    import pandas as pd
    from System import Array, Double, Int64
    from TradeBot.Backtest import CandleOps, Candles

    from tradebot.core.candles import resample_ohlcv

    rng = np.random.default_rng(minutes)
    n = 40_000
    t = 1_600_000_000_000 // 60_000 * 60_000 + 60_000 * np.cumsum(rng.integers(1, 4, n))   # diery v dátach
    df = pd.DataFrame({"date": pd.to_datetime(t, unit="ms", utc=True),
                       "open": rng.normal(100, 1, n), "high": rng.normal(101, 1, n), "low": rng.normal(99, 1, n),
                       "close": rng.normal(100, 1, n), "volume": rng.random(n) * 10.0 ** rng.integers(-3, 6, n)})
    df.loc[rng.random(n) < 0.02, ["open", "volume"]] = np.nan
    c = Candles()
    c.Time = Array[Int64]([int(x) for x in t])
    for name in ("open", "high", "low", "close", "volume"):
        setattr(c, name.capitalize(), Array[Double](df[name].tolist()))
    got = CandleOps.Resample(c, minutes)
    want = resample_ohlcv(df, minutes)
    assert got.Count == len(want)
    want_t = (want["date"].astype("datetime64[ns, UTC]").astype("int64") // 1_000_000).tolist()
    assert list(got.Time) == want_t
    for name in ("open", "high", "low", "close", "volume"):
        a = np.array(list(getattr(got, name.capitalize())))
        b = want[name].to_numpy(np.float64)
        nan = np.isnan(b)
        assert np.array_equal(np.isnan(a), nan), name
        assert np.array_equal(a[~nan].view(np.int64), b[~nan].view(np.int64)), name


def test_register_enginov_sa_po_nacitani_assembly_obnovi():
    """NinjaTrader po rekompilácii načíta novú generáciu assembly a stará ostane v AppDomain — register sa
    musí zabudnúť sám, nie až po ručnom `Reset()` (audit N-CS-3); duplicitné kľúče vie vymenovať."""
    import System
    from TradeBot.Core import EngineRegistry

    known = EngineRegistry.Known()
    assert known.ContainsKey("ibsnet") and list(EngineRegistry.Duplicates()) == []
    assert System.Object.ReferenceEquals(EngineRegistry.Known(), known)       # bez novej assembly cache drží
    System.Reflection.Assembly.Load("System.Data.OracleClient, Version=4.0.0.0, Culture=neutral, "
                                    "PublicKeyToken=b77a5c561934e089")     # nová assembly v AppDomain
    assert not System.Object.ReferenceEquals(EngineRegistry.Known(), known)


#: BUG 01 (13. 12. 2026): výstup `session_end` mal čas otvorenia baru, takže pri vstupe z 1m detailu vnútri toho
#: istého baru bol výstup pred vstupom (41 obchodov legacy NOA). Python aj C# musia mať close_ms ≥ open_ms a výstup
#: na close baru čas poslednej reálnej minúty baru (`emulator._exit_minute` = `McEmulator.ExitMinute`), zhodne.
BUG01_WINDOW = ("2021-01-01", "2021-03-01")         # v L MNQ (SMERNICA V2)
BUG01_CASES = [("noanet", None), ("noaneteod", None), ("ibsentryneteod", "multicharts_mnq_3m"), ("orb15net", None)]


@pytest.mark.parametrize("strategy,profile", BUG01_CASES, ids=[c[0] for c in BUG01_CASES])
def test_ziadny_vystup_pred_vstupom(strategy, profile):
    inst = INSTRUMENTS["mnq_databento"]   # okno v L MNQ (SMERNICA V2: test nečíta trezor B ani rok A)
    if not engines.one_minute_file(inst).exists():
        pytest.skip(f"chýbajú 1m dáta {engines.one_minute_file(inst)}")
    tf = timeframe_minutes(get_spec(strategy).default_timeframe)
    args = (strategy, profile, inst, tf, _ms(BUG01_WINDOW[0]), _ms(BUG01_WINDOW[1]), 0.0005, {})
    py, cs = run_python(*args), run_csharp(*args)["trades"]
    for side, trades in (("python", py), ("csharp", cs)):
        assert trades, f"{side}: okno bez obchodov"
        bad = [t for t in trades if t["close_ms"] < t["open_ms"]]
        assert not bad, f"{side}: {len(bad)} výstupov pred vstupom, prvý {bad[0]}"
        assert any(t["reason"] in ("session_end", "force_exit") for t in trades), f"{side}: bez výstupu na close baru"
    assert [(t["open_ms"], t["close_ms"], t["reason"]) for t in py] == \
        [(t["open_ms"], t["close_ms"], t["reason"]) for t in cs]


def test_backtest_odmietne_okno_mimo_l():
    """SMERNICA V2: `run_python` a `run_csharp` na trhu §1 odmietnu okno mimo L a chýbajúce okno pred čítaním dát."""
    from tester import register as rg
    from tester.compare.csharp_backtest import _check_window
    from tradebot.core.types import INSTRUMENTS

    _check_window(INSTRUMENTS["mnq_databento"], _ms("2021-01-01"), _ms("2021-03-01"))
    _check_window(INSTRUMENTS["mnq_databento"], _ms("2022-09-01"), _ms("2022-10-01"))      # koniec L (bez neho)
    for inst_key, od, do in (("mnq_databento", "2022-09-01", "2022-10-02"), ("nas100_dukascopy", "2025-01-01",
                             "2025-03-01"), ("btcusdt_binance", "2026-06-01", "2026-08-01"),
                             ("mgc_databento", "2022-06-01", "2022-07-01"), ("es_databento", None, None)):
        with pytest.raises(rg.RegisterError):
            run_python("noanet", None, INSTRUMENTS[inst_key], 5, _ms(od) if od else None, _ms(do) if do else None,
                       0.0, {})
        with pytest.raises(rg.RegisterError):
            run_csharp("noanet", None, INSTRUMENTS[inst_key], 5, _ms(od) if od else None, _ms(do) if do else None,
                       0.0, {})


def test_backtest_odmietne_zarazku_a_obratene_okno():
    """`-1` je v C# „bez hranice“: stráž ho odmietne, rovnako okno s from ≥ to; riadky ES a MGC mimo L sa zahodia."""
    import pandas as pd

    from tester import register as rg
    from tester.compare.csharp_backtest import _check_window, _l_rows
    from tradebot.core.types import INSTRUMENTS

    mnq = INSTRUMENTS["mnq_databento"]
    for od, do in ((_ms("2021-01-01"), -1), (-1, -1), (_ms("2021-03-01"), _ms("2021-01-01"))):
        with pytest.raises(rg.RegisterError):
            _check_window(mnq, od, do)
    m1 = pd.DataFrame({"date": pd.to_datetime(["2022-12-31 23:59", "2023-01-01 00:00", "2025-09-04 00:00"], utc=True)})
    assert list(_l_rows(m1, "MGC")["date"].dt.year) == [2023]


def test_l_subor_sa_znova_pouzije_a_po_zmene_zdroja_nahradi(tmp_path, monkeypatch):
    """ES a MGC: ten istý zdroj dá tú istú cestu (cache C# podľa cesty), zmenený zdroj novú a starý súbor zmizne."""
    import os
    import tempfile

    import pandas as pd

    from tester.compare import csharp_backtest as cb

    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    src = tmp_path / "MGC_USD-1m.feather"
    dates = pd.date_range("2022-12-30", "2023-01-02", freq="1h", tz="UTC")
    pd.DataFrame({"date": dates, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1.0}).to_feather(src)
    a = cb._l_file(src, "MGC")
    assert cb._l_file(src, "MGC") == a
    assert pd.to_datetime(pd.read_feather(a)["date"], utc=True).min() >= pd.Timestamp("2023-01-01", tz="UTC")
    st = src.stat()
    os.utime(src, ns=(st.st_atime_ns, st.st_mtime_ns + 10**9))
    b = cb._l_file(src, "MGC")
    assert b != a and b.exists() and not a.exists()
    assert sorted(p.name for p in (tmp_path / "tmp").iterdir()) == [b.name]
