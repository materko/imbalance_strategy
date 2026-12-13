"""Back-adjust pomerom v behu (SMERNICA V2 U5.2, body 1 a 2 návrhu `U52_NAVRH.md`).

- `RollJumps`: skok na prvom bare nového kontraktu, súčin pri diere v dátach, prvý bar behu 1.0;
- `adjust_active` a `resolve`: bez `--roll-adjust on` a `StrategySpec.roll_adjusted` sa nič nemení;
- filter špičky a filter trendu: stav po rolle × faktor = stav na rade `back_adjust` (rozmerová analýza);
- Python a C# dávajú ten istý skok, tú istú predhistóriu (`scale_to`) a tie isté obchody emulátora.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from tradebot.core import Bar, MarketContext
from tradebot.core.engine import EngineOutput
from tradebot.core.entry_filter import EntryFilterEngine, EntryFilterFields, TrendFilter
from tradebot.core.rolls import RollJumps, adjust_active, adjust_factors, resolve, roll_points, scale_to


def _ms(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp() * 1000)


def test_roll_jumps_prvy_bar_novy_kontrakt_a_sucin():
    a, b = _ms("2024-03-15"), _ms("2024-06-14")
    pts = [(a, 1.01), (b, 0.98)]
    j = RollJumps(pts, a - 3_600_000)
    assert [j.at(a - 3_600_000), j.at(a - 60_000), j.at(a), j.at(a + 60_000)] == [1.0, 1.0, 1.01, 1.0]
    assert j.at(b + 60_000) == 0.98                       # prvý bar po rolle, aj keď nezačína presne v jeho čase
    gap = RollJumps(pts, a - 60_000)
    assert gap.at(a - 60_000) == 1.0 and gap.at(b) == 1.0 * 1.01 * 0.98   # diera v dátach: súčin
    assert RollJumps(pts, a).at(a) == 1.0                 # roll v čase prvého baru je už v predhistórii


def test_adjust_active_a_resolve(monkeypatch):
    assert not adjust_active(None, True) and not adjust_active("off", True) and not adjust_active("on", False)
    assert adjust_active("on", True)
    with pytest.raises(ValueError):
        adjust_active("auto", True)
    import tradebot.core.rolls as rolls

    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: [{"date": "2024-01-01"},
                                                            {"date": "2024-03-15", "jump": 1.01}])
    monkeypatch.setattr("tradebot.strategies.reads_prior_session", lambda *_a: True)
    assert resolve("auto", "x", None) and resolve("auto", "x", None, adjusted=True) == []
    assert resolve("on", "x", None, adjusted=True)        # výslovné okná ostávajú


# --------------------------------------------------------------------------- #
# filter špičky a trendu: stav po rolle = stav na rade back_adjust
# --------------------------------------------------------------------------- #

ROLLS = [{"date": "2026-01-01"}, {"date": "2026-02-10", "jump": 1.04}, {"date": "2026-02-24", "jump": 0.96}]


class _Nic:
    def on_bar(self, bar, htf=None, ctx=None):
        return EngineOutput()


def _hodinove(days: int) -> tuple[list[Bar], np.ndarray]:
    """Hodinové bary surového front-month radu so skokom pri rolle a faktor back-adjustu každého baru."""
    rng = np.random.default_rng(3)
    t = np.arange(_ms("2026-01-05"), _ms("2026-01-05") + days * 86_400_000, 3_600_000, dtype=np.int64)
    u = 20_000.0 * np.exp(np.cumsum(rng.normal(0, 0.004, len(t))))
    f = adjust_factors(t, roll_points(ROLLS))
    raw = u / f
    bars = [Bar(int(t[i]), raw[i], raw[i] * (1 + rng.uniform(0, 0.004)), raw[i] * (1 - rng.uniform(0, 0.004)),
                raw[i] * (1 + rng.normal(0, 0.001)), 1.0) for i in range(len(t))]
    return bars, f


def _filter() -> EntryFilterEngine:
    cfg = EntryFilterFields(trendFilter=TrendFilter.WITH, trendTF=1440, trendEmaLen=5, spikeFilter=True,
                            spikeShortDays=3, spikeLongDays=10)
    return EntryFilterEngine(_Nic(), cfg, 60)


def _scaled(bar: Bar, k: float) -> Bar:
    return Bar(bar.time, bar.open * k, bar.high * k, bar.low * k, bar.close * k, bar.volume)


def test_filter_stav_po_rolle_ako_back_adjust():
    bars, f = _hodinove(70)
    raw, adj, bez = _filter(), _filter(), _filter()
    jumps = RollJumps(roll_points(ROLLS), bars[0].time)
    ema_po, rozdiel = 0, 0.0
    for b, k in zip(bars, f):
        j = jumps.at(b.time)
        raw.on_bar(b, None, MarketContext(in_trade_window=True, roll_jump=j))
        bez.on_bar(b, None, MarketContext(in_trade_window=True))
        adj.on_bar(_scaled(b, k), None, MarketContext(in_trade_window=True))
        # ceny v stave: surový stav × faktor teraz = stav na upravenom rade
        for name in ("ema", "_last_close", "_dh", "_dl", "_dc"):
            a, c = getattr(raw, name), getattr(adj, name)
            assert (a is None) == (c is None), name
            if a is not None:
                assert a * k == pytest.approx(c, rel=1e-12), (name, b.time)
        if raw.ema is None:
            assert raw._sum * k == pytest.approx(adj._sum, rel=1e-12)
        # pomery (denné rozsahy v %, špička) sa nenásobia
        assert list(raw._ranges) == pytest.approx(list(adj._ranges), rel=1e-12)
        assert (raw.spike is None and adj.spike is None) or raw.spike == pytest.approx(adj.spike, rel=1e-12)
        if b.time >= _ms("2026-02-10") and raw.ema is not None:
            ema_po += 1
            rozdiel = max(rozdiel, abs(bez.ema / raw.ema - 1))
    assert ema_po > 100 and raw.spike is not None
    assert rozdiel > 0.02                                  # bez roll_jump by EMA niesla skok rollu


# --------------------------------------------------------------------------- #
# Python ↔ C#: primitívy na bit, emulátor obchod po obchode
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def _clr():
    from tradebot.adapters.csharp import bridge, build

    try:
        build.ensure_built()
        bridge._load_clr()
    except (bridge.BridgeError, build.BuildError) as exc:
        pytest.skip(f"C# jadro alebo pythonnet nie je k dispozícii: {exc}")


def test_parita_csharp_jumps_a_scale_to(_clr):
    from System import Array, Double, Int64
    from TradeBot.Backtest import Candles, RollAdjust, RollJumps as CsJumps

    rng = np.random.default_rng(11)
    starts = np.sort(rng.choice(np.arange(1_600_000_000_000, 1_700_000_000_000, 86_400_000), 12, replace=False))
    pts = [(int(s), float(j)) for s, j in zip(starts, rng.uniform(0.97, 1.03, len(starts)))]
    t = np.unique(np.concatenate([rng.integers(1_590_000_000_000, 1_710_000_000_000, 3000) // 60_000 * 60_000,
                                  starts, starts - 60_000]))
    cs_s, cs_j = Array[Int64]([p[0] for p in pts]), Array[Double]([p[1] for p in pts])
    for first in (int(t[0]), int(starts[3])):
        py_j, cs_jumps = RollJumps(pts, first), CsJumps(cs_s, cs_j, first)
        sel = [int(x) for x in t if x >= first]
        want = np.array([py_j.at(x) for x in sel])
        got = np.array([cs_jumps.At(x) for x in sel])
        assert got.view(np.int64).tolist() == want.view(np.int64).tolist()
        assert (want != 1.0).sum() >= 5

    px = rng.normal(5000, 300, len(t))
    df = pd.DataFrame({"date": pd.to_datetime(t, unit="ms", utc=True), "open": px, "high": px + 3, "low": px - 3,
                       "close": px + 1, "volume": rng.random(len(t))})
    at = int(starts[6]) + 3_600_000
    want = scale_to(df, pts, at)
    c = Candles()
    c.Time = Array[Int64]([int(x) for x in t])
    for name in ("open", "high", "low", "close", "volume"):
        setattr(c, name.capitalize(), Array[Double](df[name].tolist()))
    got = RollAdjust.ScaleTo(c, cs_s, cs_j, at)
    for name in ("open", "high", "low", "close", "volume"):
        a = np.array(list(getattr(got, name.capitalize())))
        assert a.view(np.int64).tolist() == want[name].to_numpy(np.float64).view(np.int64).tolist(), name
    row = int(np.searchsorted(t, at))
    assert want["close"].iloc[row] == df["close"].iloc[row]        # bar v čase `at` ostáva surový


#: rolly syntetického radu: v predhistórii indikátorov, v predhistórii grafu (300 barov pred oknom) a v okne
EMU_ROLLS = [{"date": "2026-03-01"}, {"date": "2026-04-05", "jump": 1.04}, {"date": "2026-04-16", "jump": 0.96},
             {"date": "2026-04-22", "jump": 1.05}]
EMU_FROM, EMU_TO = _ms("2026-04-16T08:00:00"), _ms("2026-05-01")
#: ORB na náhodnej prechádzke (ako `test_csharp_parity_orb.LOOSE`) s filtrom špičky a denným filtrom trendu
EMU_SETS = {"sessionMode": "both", "weekdaysOnly": False, "minRangePct": 0.0, "maxRangePct": 10.0,
            "maxTradesPerDay": 4, "entryWindowMinutes": 0, "minClosePosPct": 0,
            "spikeFilter": True, "spikeShortDays": 2, "spikeLongDays": 8, "spikeMax": 1.5,
            "trendFilter": "with", "trendTF": 1440, "trendEmaLen": 4}


@pytest.fixture(scope="module")
def _m1():
    from tester.tests.test_csharp_parity import _random_walk

    base = _random_walk(35 * 1440)
    t = base["date"].astype("datetime64[ns, UTC]").astype("int64").to_numpy() // 1_000_000
    f = adjust_factors(t, roll_points(EMU_ROLLS))
    for col in ("open", "high", "low", "close"):
        base[col] = base[col].to_numpy(np.float64) / f       # surový front-month: skok pri každom rolle
    return base


def _emu_python(m1, strategy: str, roll_adjust: str, monkeypatch):
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.core import load_profile
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import get_spec
    import tradebot.core.rolls as rolls

    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: EMU_ROLLS)
    spec = replace(get_spec(strategy), roll_adjusted=True)
    cfg, _ = load_profile("nas100_dukascopy_3m", strategy=strategy, engine="multicharts")
    cfg = type(cfg).from_dict({**cfg.to_dict(), **EMU_SETS})
    log: list[str] = []
    res, _r = emulate(cfg, INSTRUMENTS["nas100_dukascopy"], m1, 3, from_ms=EMU_FROM, to_ms=EMU_TO, spec=spec,
                      blocked=[], roll_adjust=roll_adjust, log=log.append)
    return res, cfg, log


def _trades_py(res) -> list[tuple]:
    return [(t.order_id, t.open_ms, t.entry, t.close_ms, t.exit, t.reason, t.qty) for t in res.trades]


def _emu_csharp(m1, cfg, points) -> dict:
    from System import Array, Double, Int64
    from TradeBot.Backtest import Candles, NativeBacktest

    from tester.native import instrument_json
    from tradebot.core.types import INSTRUMENTS

    c = Candles()
    c.Time = Array[Int64]((m1["date"].astype("datetime64[ns, UTC]").astype("int64") // 1_000_000).tolist())
    for name in ("open", "high", "low", "close", "volume"):
        setattr(c, name.capitalize(), Array[Double](m1[name].astype(float).tolist()))
    r = NativeBacktest.Run("orbnet", json.dumps(cfg.to_dict()),
                           instrument_json(INSTRUMENTS["nas100_dukascopy"], None, None, points), c, 3,
                           EMU_FROM, EMU_TO, 0.0)
    return json.loads(NativeBacktest.ToJson(r))


def _trades_cs(raw: dict) -> list[tuple]:
    return [(t["order_id"], t["open_ms"], t["entry"], t["close_ms"], t["exit"], t["reason"], t["qty"])
            for t in raw["trades"]]


def test_emulator_python_a_csharp_s_roll_adjust(_clr, _m1, monkeypatch):
    """Python `orb` (Python obaly vstupov) a C# `orbnet` (natívny emulátor) s `roll_adjust on`: tie isté obchody."""
    on, cfg, log = _emu_python(_m1, "orb", "on", monkeypatch)
    off, _cfg, _log = _emu_python(_m1, "orb", "off", monkeypatch)
    assert any("back-adjust pomerom: 3 rollov" in s for s in log)
    assert len(on.trades) >= 8 and _trades_py(on) != _trades_py(off)   # skok rollu mení rozhodnutie filtrov
    cs_on = _emu_csharp(_m1, cfg, roll_points(EMU_ROLLS))
    cs_off = _emu_csharp(_m1, cfg, None)
    assert _trades_cs(cs_on) == _trades_py(on)
    assert _trades_cs(cs_off) == _trades_py(off)
    assert "back-adjust pomerom: 3 rollov" in cs_on["log"] and "back-adjust" not in cs_off["log"]


@pytest.mark.parametrize("transport", ["pythonnet", "stdio"])
def test_most_posiela_roll_jump(_clr, _m1, monkeypatch, transport):
    """C# engine cez most (`orbnet` v Python emulátore) dostane ten istý skok ako natívny emulátor."""
    if transport == "stdio":
        monkeypatch.setenv("TRADEBOT_CSHARP_BRIDGE", "stdio")
    on, cfg, _log = _emu_python(_m1, "orbnet", "on", monkeypatch)
    assert on.trades
    assert _trades_py(on) == _trades_cs(_emu_csharp(_m1, cfg, roll_points(EMU_ROLLS)))


def test_bez_priznaku_strategia_dostane_1(monkeypatch, _m1):
    """`roll_adjust on` pri stratégii bez `roll_adjusted`: engine vidí len 1.0 a obchody sú ako pri `off`."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import MCRunner
    from tradebot.core import load_profile
    from tradebot.core.types import INSTRUMENTS
    import tradebot.core.rolls as rolls

    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: EMU_ROLLS)
    seen: set[float] = set()
    original = MCRunner.on_bar

    def spy(self, bar, **kw):
        seen.add(kw.get("roll_jump", 1.0))
        return original(self, bar, **kw)

    monkeypatch.setattr(MCRunner, "on_bar", spy)
    cfg, _ = load_profile("nas100_dukascopy_3m", strategy="orb", engine="multicharts")
    cfg = type(cfg).from_dict({**cfg.to_dict(), **EMU_SETS})
    short = _m1[_m1["date"] < pd.Timestamp("2026-04-24", tz="UTC")]
    args = dict(from_ms=EMU_FROM, to_ms=_ms("2026-04-24"), blocked=[])
    on, _ = emulate(cfg, INSTRUMENTS["nas100_dukascopy"], short, 3, roll_adjust="on", **args)
    assert seen == {1.0}
    off, _ = emulate(cfg, INSTRUMENTS["nas100_dukascopy"], short, 3, **args)
    assert _trades_py(on) == _trades_py(off)


def test_cli_a_json_instrumentu():
    """`--roll-adjust` je predvolene off a do nastavení behu ide len `on`; body rollov idú do C# na bit."""
    import struct

    from tester.native import instrument_json
    from tester.webapp.cli.parser import build_parser
    from tester.webapp.cli.run import _prepare
    from tradebot.core.types import INSTRUMENTS

    p = build_parser("test")
    base = ["run", "--strategy", "orb", "--pair", "NAS100/USD", "--engine", "multicharts", "--timerange", "20240101-20240201"]
    assert p.parse_args(base).roll_adjust == "off"
    _params, s_off = _prepare(p.parse_args(base), check_engine=False)
    _params, s_on = _prepare(p.parse_args([*base, "--roll-adjust", "on"]), check_engine=False)
    assert "roll_adjust" not in s_off and s_on["roll_adjust"] == "on"
    inst = INSTRUMENTS["nas100_dukascopy"]
    assert "roll_points" not in json.loads(instrument_json(inst, None, None, []))
    d = json.loads(instrument_json(inst, None, None, [(1_700_000_000_000, 1.0123456789012345)]))
    assert d["roll_points"] == [[1_700_000_000_000, struct.pack(">d", 1.0123456789012345).hex()]]
