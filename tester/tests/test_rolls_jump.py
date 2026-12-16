"""Back-adjust pomerom v behu (SMERNICA V2 U5.2, body 1 a 2 návrhu `U52_NAVRH.md`).

- `RollJumps`: skok dostane bar, ktorý roll obsahuje (aj TF, ktorý nedelí deň), súčin pri diere v dátach;
- `adjust_active` a `resolve`: bez `--roll-adjust on` a `StrategySpec.roll_adjusted` sa nič nemení; config s HTF
  ≥ 1 deň má okná aj pri back-adjuste;
- filter špičky, trendu a volatility a potvrdenie sviečkou: stav po rolle × faktor = stav na rade `back_adjust`;
- predhistória (`seed`) z `scale_to` = predhistória z radu `back_adjust`;
- Python a C# dávajú ten istý skok, tú istú predhistóriu (`scale_to`) a tie isté obchody emulátora;
- čakajúci vstup zo starého kontraktu emulátor na prvom bare nového zruší (nález H1 bodu 5).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pytest

from tradebot.core import Bar, MarketContext
from tradebot.core.engine import EngineOutput
from tradebot.core.entry_confirm import EntryConfirm, EntryConfirmEngine, EntryConfirmFields
from tradebot.core.entry_filter import EntryFilterEngine, EntryFilterFields, TrendFilter, VolFilter
from tradebot.core.rolls import RollJumps, adjust_active, adjust_factors, resolve, roll_points, scale_to


def _ms(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=timezone.utc).timestamp() * 1000)


def test_roll_jumps_prvy_bar_novy_kontrakt_a_sucin():
    a, b = _ms("2024-03-15"), _ms("2024-06-14")
    pts = [(a, 1.01), (b, 0.98)]
    j = RollJumps(pts, a - 3_600_000, 60_000)
    assert [j.at(a - 3_600_000), j.at(a - 60_000), j.at(a), j.at(a + 60_000)] == [1.0, 1.0, 1.01, 1.0]
    assert j.at(b + 60_000) == 0.98                       # prvý bar po rolle, aj keď nezačína presne v jeho čase
    gap = RollJumps(pts, a - 60_000, 60_000)
    assert gap.at(a - 60_000) == 1.0 and gap.at(b) == 1.0 * 1.01 * 0.98   # diera v dátach: súčin
    assert RollJumps(pts, a, 60_000).at(a) == 1.0         # roll v čase prvého baru je už v predhistórii


def test_roll_jumps_bar_ktory_roll_obsahuje():
    """TF 7m nedelí deň: roll o 00:00 UTC leží vnútri baru, skok dostane ten bar (nie až nasledujúci)."""
    step = 7 * 60_000
    a = _ms("2024-03-15")
    inside = a // step * step                             # bar 23:5x–00:0x obsahuje začiatok rollu
    assert inside < a < inside + step
    j = RollJumps([(a, 1.01)], inside - 10 * step, step)
    assert [j.at(inside - step), j.at(inside), j.at(inside + step)] == [1.0, 1.01, 1.0]
    assert RollJumps([(a, 1.01)], inside, step).at(inside) == 1.01   # aj prvý bar, keď roll nie je v predhistórii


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


def test_back_adjust_necha_okna_configu_s_dennym_htf(monkeypatch):
    """HTF bary ≥ 1 deň idú do stratégie zo surového radu: pri back-adjuste ostanú okná `auto` (A1)."""
    import tradebot.core.rolls as rolls

    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: [{"date": "2024-01-01"},
                                                            {"date": "2024-03-15", "jump": 1.01}])

    @dataclass
    class Cfg:
        spikeFilter: bool = True
        htfTF: int = 60

    assert resolve("auto", "orb", None, Cfg(), adjusted=True) == []           # filter špičky rieši jadro
    assert resolve("auto", "orb", None, Cfg(htfTF=1440), adjusted=True)      # denná HTF sviečka nie
    assert resolve("auto", "orb", None, Cfg(htfTF=1440))                      # bez back-adjustu ako doteraz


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


@dataclass
class _Cfg(EntryFilterFields, EntryConfirmFields):
    pass


def _filter() -> EntryConfirmEngine:
    """Potvrdenie sviečkou nad filtrom trendu, volatility a špičky (poradie ako `MCRunner`)."""
    cfg = _Cfg(trendFilter=TrendFilter.WITH, trendTF=1440, trendEmaLen=5, spikeFilter=True, spikeShortDays=3,
               spikeLongDays=10, volFilter=VolFilter.LOW, volLookback=50, entryConfirm=EntryConfirm.ANY)
    return EntryConfirmEngine(EntryFilterEngine(_Nic(), cfg, 60), cfg)


def _scaled(bar: Bar, k: float) -> Bar:
    return Bar(bar.time, bar.open * k, bar.high * k, bar.low * k, bar.close * k, bar.volume)


def test_filter_stav_po_rolle_ako_back_adjust():
    bars, f = _hodinove(70)
    c_raw, c_adj, c_bez = _filter(), _filter(), _filter()
    raw, adj, bez = c_raw.engine, c_adj.engine, c_bez.engine
    jumps = RollJumps(roll_points(ROLLS), bars[0].time, 3_600_000)
    ema_po, rozdiel = 0, 0.0
    for b, k in zip(bars, f):
        j = jumps.at(b.time)
        c_raw.on_bar(b, None, MarketContext(in_trade_window=True, roll_jump=j))
        c_bez.on_bar(b, None, MarketContext(in_trade_window=True))
        c_adj.on_bar(_scaled(b, k), None, MarketContext(in_trade_window=True))
        # ceny v stave: surový stav × faktor teraz = stav na upravenom rade
        for obj_raw, obj_adj, names in ((raw, adj, ("ema", "_last_close", "_dh", "_dl", "_dc", "_prev_close", "atr",
                                                     "_atr_sum")),
                                        (c_raw, c_adj, ("_atr",))):
            for name in names:
                a, c = getattr(obj_raw, name), getattr(obj_adj, name)
                assert (a is None) == (c is None), name
                if a is not None:
                    assert a * k == pytest.approx(c, rel=1e-12), (name, b.time)
        for a_list, c_list in ((raw._tr, adj._tr), (list(raw._atrs), list(adj._atrs)), (c_raw._tr, c_adj._tr),
                               ([x for bb in c_raw._bars for x in (bb.open, bb.high, bb.low, bb.close)],
                                [x for bb in c_adj._bars for x in (bb.open, bb.high, bb.low, bb.close)])):
            assert [x * k for x in a_list] == pytest.approx(c_list, rel=1e-12)
        if raw.ema is None:
            assert raw._sum * k == pytest.approx(adj._sum, rel=1e-12)
        # pomery (denné rozsahy v %, špička) sa nenásobia
        assert list(raw._ranges) == pytest.approx(list(adj._ranges), rel=1e-12)
        assert (raw.spike is None and adj.spike is None) or raw.spike == pytest.approx(adj.spike, rel=1e-12)
        if b.time >= _ms("2026-02-10") and raw.ema is not None:
            ema_po += 1
            rozdiel = max(rozdiel, abs(bez.ema / raw.ema - 1))
    assert ema_po > 100 and raw.spike is not None and len(raw._atrs) == 50 and len(c_raw._bars) == 3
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
        for step in (60_000, 7 * 60_000):
            py_j, cs_jumps = RollJumps(pts, first, step), CsJumps(cs_s, cs_j, first, step)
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
#: to isté s filtrom volatility a potvrdením sviečkou (obe vrstvy prenásobia stav pri rolle, A2)
EMU_SETS_VSETKO = {**EMU_SETS, "volFilter": "high", "volLookback": 30, "entryConfirm": "any", "confirmBars": 6,
                   "confirmImbMinAtr": 0.0, "confirmPbWickPct": 40, "confirmPbBodyPct": 40, "legacyPineSizing": True}


@pytest.fixture(scope="module")
def _m1():
    from tester.tests.test_csharp_parity import _random_walk

    base = _random_walk(35 * 1440)
    t = base["date"].astype("datetime64[ns, UTC]").astype("int64").to_numpy() // 1_000_000
    f = adjust_factors(t, roll_points(EMU_ROLLS))
    for col in ("open", "high", "low", "close"):
        base[col] = base[col].to_numpy(np.float64) / f       # surový front-month: skok pri každom rolle
    return base


def _emu_python(m1, strategy: str, roll_adjust: str, monkeypatch, sets=None, blocked=(), roll_adjusted=True):
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.core import load_profile
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import get_spec
    import tradebot.core.rolls as rolls

    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: EMU_ROLLS)
    spec = replace(get_spec(strategy), roll_adjusted=roll_adjusted)
    cfg, _ = load_profile("nas100_dukascopy_3m", strategy=strategy, engine="multicharts")
    cfg = type(cfg).from_dict({**cfg.to_dict(), **(sets or EMU_SETS)})
    log: list[str] = []
    res, _r = emulate(cfg, INSTRUMENTS["nas100_dukascopy"], m1, 3, from_ms=EMU_FROM, to_ms=EMU_TO, spec=spec,
                      blocked=None if blocked is None else list(blocked), roll_adjust=roll_adjust, log=log.append)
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


def _emu_python_profile(m1, strategy: str, profile: str, roll_adjust: str, monkeypatch, sets, tf: int = 3,
                        roll_list=None, fill=None):
    """Python emulátor stratégie s jej profilom a inštrumentom (`test_rolls_strategies`); `roll_list` nahradí
    `EMU_ROLLS`."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.core import load_profile
    from tradebot.strategies import get_spec
    import tradebot.core.rolls as rolls

    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: roll_list or EMU_ROLLS)
    cfg, inst = load_profile(profile, strategy=strategy, engine="multicharts")
    cfg = type(cfg).from_dict({**cfg.to_dict(), **sets})
    log: list[str] = []
    res, _r = emulate(cfg, inst, m1, tf, from_ms=EMU_FROM, to_ms=EMU_TO, spec=get_spec(strategy), blocked=[],
                      roll_adjust=roll_adjust, log=log.append, fill=fill)
    return res, cfg, inst, log


def _emu_csharp_key(m1, key: str, cfg, inst, points, tf: int = 3, fill=None) -> dict:
    """Natívny C# emulátor stratégie `key` (`test_rolls_strategies`)."""
    from System import Array, Double, Int64
    from TradeBot.Backtest import Candles, NativeBacktest

    from tester.native import instrument_json

    c = Candles()
    c.Time = Array[Int64]((m1["date"].astype("datetime64[ns, UTC]").astype("int64") // 1_000_000).tolist())
    for name in ("open", "high", "low", "close", "volume"):
        setattr(c, name.capitalize(), Array[Double](m1[name].astype(float).tolist()))
    r = NativeBacktest.Run(key, json.dumps(cfg.to_dict()), instrument_json(inst, fill, None, points), c, tf,
                           EMU_FROM, EMU_TO, 0.0)
    return json.loads(NativeBacktest.ToJson(r))


def _trades_cs(raw: dict) -> list[tuple]:
    return [(t["order_id"], t["open_ms"], t["entry"], t["close_ms"], t["exit"], t["reason"], t["qty"])
            for t in raw["trades"]]


@pytest.mark.parametrize("sets", [EMU_SETS, EMU_SETS_VSETKO], ids=["spicka_trend", "aj_volatilita_potvrdenie"])
def test_emulator_python_a_csharp_s_roll_adjust(_clr, _m1, monkeypatch, sets):
    """Python `orb` (Python obaly vstupov) a C# `orbnet` (natívny emulátor) s `roll_adjust on`: tie isté obchody."""
    on, cfg, log = _emu_python(_m1, "orb", "on", monkeypatch, sets)
    off, _cfg, _log = _emu_python(_m1, "orb", "off", monkeypatch, sets)
    assert any("back-adjust pomerom: 3 rollov" in s for s in log)
    assert len(on.trades) >= 5 and _trades_py(on) != _trades_py(off)   # skok rollu mení rozhodnutie filtrov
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


def test_cli_a_json_instrumentu(monkeypatch, capsys):
    """`--roll-adjust` je predvolene on (U5.2 bod 6); do nastavení behu ide efektívny stav (`on` len so
    `roll_adjusted`, výslovný `on` bez príznaku s varovaním, Freqtrade len off); hypotéza s pokusmi dosadí svoj režim
    a iný odmietne; body rollov idú do C# na bit (A3, A4)."""
    import struct

    from tester.native import instrument_json
    from tester.webapp.cli.parser import build_parser
    from tester.webapp.cli.run import _prepare
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import STRATEGIES

    p = build_parser("test")
    base = ["run", "--strategy", "orb", "--pair", "NAS100/USD", "--engine", "multicharts", "--timerange", "20240101-20240201"]
    from tester import register as rg

    assert p.parse_args(base).roll_adjust is None
    _params, s_def = _prepare(p.parse_args(base), check_engine=False)
    assert "roll_adjust" not in s_def and "nemá roll_adjusted" not in capsys.readouterr().err   # bez príznaku ticho
    _params, s_bez = _prepare(p.parse_args([*base, "--roll-adjust", "on"]), check_engine=False)
    assert "roll_adjust" not in s_bez
    assert "nemá roll_adjusted" in capsys.readouterr().err
    monkeypatch.setitem(STRATEGIES, "orb", replace(STRATEGIES["orb"], roll_adjusted=True))
    assert "roll_adjust" not in _prepare(p.parse_args(base), check_engine=False)[1]     # NAS100 CFD rolly nemá
    base = ["run", "--strategy", "orb", "--pair", "MNQ/USD", "--engine", "multicharts", "--timerange", "20240101-20240201"]
    _params, s_on = _prepare(p.parse_args(base), check_engine=False)
    assert s_on["roll_adjust"] == "on"
    _params, s_off = _prepare(p.parse_args([*base, "--roll-adjust", "off"]), check_engine=False)
    assert "roll_adjust" not in s_off
    ft = ["run", "--strategy", "orb", "--pair", "BTC/USDT:USDT", "--engine", "freqtrade", "--timerange", "20240101-20240201"]
    assert "roll_adjust" not in _prepare(p.parse_args(ft), check_engine=False)[1]
    with pytest.raises(SystemExit, match="len pre emulátor"):
        _prepare(p.parse_args([*ft, "--roll-adjust", "on"]), check_engine=False)
    monkeypatch.setattr(rg, "roll_regime", lambda h, *a, **k: "off" if h == "stara" else None)
    _params, s_h = _prepare(p.parse_args([*base, "--hypothesis", "stara"]), check_engine=False)
    assert "roll_adjust" not in s_h
    with pytest.raises(SystemExit, match="režime --roll-adjust off"):
        _prepare(p.parse_args([*base, "--hypothesis", "stara", "--roll-adjust", "on"]), check_engine=False)
    assert _prepare(p.parse_args([*base, "--hypothesis", "nova"]), check_engine=False)[1]["roll_adjust"] == "on"
    monkeypatch.setattr(rg, "roll_regime", lambda h, *a, **k: "on")
    assert "roll_adjust" not in _prepare(p.parse_args([*ft, "--hypothesis", "h"]), check_engine=False)[1]   # BTC: bez rollov
    with pytest.raises(SystemExit, match="ide v režime on"):
        _prepare(p.parse_args([*base[:-4], "--engine", "freqtrade", "--timerange", "20240101-20240201",
                               "--hypothesis", "h"]), check_engine=False)
    assert "POZOR" not in capsys.readouterr().err
    inst = INSTRUMENTS["nas100_dukascopy"]
    assert "roll_points" not in json.loads(instrument_json(inst, None, None, []))
    d = json.loads(instrument_json(inst, None, None, [(1_700_000_000_000, 1.0123456789012345)]))
    assert d["roll_points"] == [[1_700_000_000_000, struct.pack(">d", 1.0123456789012345).hex()]]


def test_emulator_bez_okien_s_cestou_cez_resolve(_m1, monkeypatch):
    """`blocked=None`: emulátor si okná vypýta z `resolve` — pri back-adjuste žiadne, pri off a pri stratégii bez
    príznaku okná dnešného `skip_roll` „auto“ (filter špičky číta predošlé dni), s varovaním v logu (A3, A6)."""
    on, _cfg, _log = _emu_python(_m1, "orb", "on", monkeypatch, blocked=None)
    off, _cfg, _log = _emu_python(_m1, "orb", "off", monkeypatch, blocked=None)
    bez, _cfg, log = _emu_python(_m1, "orb", "on", monkeypatch, blocked=None, roll_adjusted=False)
    assert on.roll_windows == 0 and off.roll_windows > 0 and bez.roll_windows == off.roll_windows
    assert _trades_py(bez) == _trades_py(off)
    assert any(s.startswith("POZOR: --roll-adjust on, ale orb nemá roll_adjusted") for s in log)


def test_native_runner_posle_body_rollov(monkeypatch, tmp_path):
    """`NativeRunner(roll_adjust="on")`: JSON inštrumentu má `roll_points` a nemá okná; bez príznaku off s varovaním."""
    import tester.native as native
    import tradebot.core.rolls as rolls
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import get_spec

    m1 = tmp_path / "m1.feather"
    m1.write_bytes(b"")
    monkeypatch.setattr(native.engines, "one_minute_file", lambda _inst: m1)
    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: EMU_ROLLS)
    inst = INSTRUMENTS["nas100_dukascopy"]
    monkeypatch.setattr(native, "get_spec", lambda k: replace(get_spec(k), roll_adjusted=True))
    on = native.NativeRunner("orbnet", inst, 3, 0.0, fill=None, roll_adjust="on")
    d = json.loads(on._inst_json)
    assert on.adjusted and on.blocked == [] and "blocked" not in d and len(d["roll_points"]) == 3
    assert on.roll_warning is None
    monkeypatch.setattr(native, "get_spec", get_spec)
    bez = native.NativeRunner("orbnet", inst, 3, 0.0, fill=None, roll_adjust="on")
    assert not bez.adjusted and "roll_points" not in json.loads(bez._inst_json) and bez.roll_warning


def test_seed_zo_scale_to_ako_back_adjust(_m1):
    """Predhistória filtrov zo surového radu so `scale_to` = predhistória z radu `back_adjust` (mierka prvého baru)."""
    from tradebot.adapters.multicharts.emulator import _seed_before
    from tradebot.adapters.multicharts.runner import MCRunner
    from tradebot.core import load_profile
    from tradebot.core.rolls import back_adjust
    from tradebot.core.types import INSTRUMENTS

    cfg, _ = load_profile("nas100_dukascopy_3m", strategy="orb", engine="multicharts")
    cfg = type(cfg).from_dict({**cfg.to_dict(), **EMU_SETS_VSETKO})

    def filt(runner):
        e = runner.engine
        while not isinstance(e, EntryFilterEngine):
            e = e.engine
        return e

    inst = INSTRUMENTS["nas100_dukascopy"]
    raw, adj = MCRunner(cfg, inst, 3), MCRunner(cfg, inst, 3)
    _seed_before(raw, _m1, EMU_FROM, lambda _s: None, roll_points(EMU_ROLLS))
    _seed_before(adj, back_adjust(_m1, EMU_ROLLS), EMU_FROM, lambda _s: None)
    k = float(adjust_factors([EMU_FROM], roll_points(EMU_ROLLS))[0])
    assert k != 1.0
    a, b = filt(raw), filt(adj)
    assert a.ema is not None and a.ema * k == pytest.approx(b.ema, rel=1e-12)
    assert a.atr * k == pytest.approx(b.atr, rel=1e-12) and a._dh * k == pytest.approx(b._dh, rel=1e-12)
    assert list(a._ranges) == pytest.approx(list(b._ranges), rel=1e-12) and len(a._ranges) >= 8


def test_potvrdenie_zahodi_cakajuci_signal_pri_rolle():
    """C3 kontroly C: signál čakajúci na potvrdenie má ceny starého kontraktu; prvý bar nového ho zahodí."""
    from tradebot.core import OrderAction
    from tradebot.core.orders import OrderIntent
    from tradebot.core.risk import TradePlan
    from tradebot.core.types import INSTRUMENTS, Direction, OrderType

    class _Eng:
        inst = INSTRUMENTS["mnq_databento"]

        def on_bar(self, bar, htf=None, ctx=None):
            out = EngineOutput()
            if bar.time == 0:
                plan = TradePlan(direction=Direction.LONG, entry=110.0, stop_loss=100.0, take_profit=130.0, qty=1.0,
                                 sl_distance=10.0)
                out.orders.append(OrderIntent(OrderAction.ENTRY, "e0", 0, direction=Direction.LONG, plan=plan,
                                              order_type=OrderType.MARKET))
            return out

    @dataclass
    class _C(EntryConfirmFields):
        pass

    plain = (108, 111, 107, 110)    # plné telo: nie je pin bar ani imbalance, signál čaká
    for jump, waits in ((1.0, True), (1.01, False)):
        e = EntryConfirmEngine(_Eng(), _C(entryConfirm=EntryConfirm.PINBAR, confirmBars=5))
        e.on_bar(Bar(0, *plain, 1), None, MarketContext(in_trade_window=True))
        assert e._wait is not None
        e.on_bar(Bar(60_000, *plain, 1), None, MarketContext(in_trade_window=True, roll_jump=jump))
        assert (e._wait is not None) is waits
        assert ("e0" in e._dropped) is (not waits)


def _emu_s_limitkou_pred_rollom(m1, monkeypatch, roll_adjust: str, entry_delay: int = 0):
    """Runner ORB (`_emu_python`) bez vlastných vstupov a so short limitkou 3 % nad trhom, ktorú posiela 6 h pred rollom
    22. 4. (skok 1,05): surový rad na rolle stúpne o 5 % a limitka zo starého kontraktu by sa vyplnila na novom."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import LiveOrder, MCRunner
    from tradebot.core import load_profile
    from tradebot.core.risk import TradePlan
    from tradebot.core.types import INSTRUMENTS, Direction
    from tradebot.strategies import get_spec
    import tradebot.core.rolls as rolls

    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: EMU_ROLLS)
    roll = _ms("2026-04-22")
    original = MCRunner.on_bar
    order: dict = {}

    def spy(self, bar, **kw):
        out = original(self, bar, **kw)
        out.entries = []                                   # vlastné vstupy ORB von: pozícia ostane prázdna
        if roll - 6 * 3_600_000 <= bar.time < roll:
            if not order:
                p = bar.close
                order["plan"] = TradePlan(direction=Direction.SHORT, entry=round(p * 1.03, 2),
                                          stop_loss=round(p * 1.10, 2), take_profit=round(p * 0.90, 2), qty=1.0,
                                          sl_distance=round(p * 0.07, 2))
            out.entries = [LiveOrder("roll-test", 0, Direction.SHORT, order["plan"])]
        return out

    monkeypatch.setattr(MCRunner, "on_bar", spy)
    cfg, _ = load_profile("nas100_dukascopy_3m", strategy="orb", engine="multicharts")
    cfg = type(cfg).from_dict({**cfg.to_dict(), **EMU_SETS})
    short = m1[m1["date"] < pd.Timestamp("2026-04-24", tz="UTC")]
    log: list[str] = []
    res, _r = emulate(cfg, INSTRUMENTS["nas100_dukascopy"], short, 3, from_ms=_ms("2026-04-21"), to_ms=_ms("2026-04-24"),
                      spec=replace(get_spec("orb"), roll_adjusted=True), blocked=[], roll_adjust=roll_adjust,
                      log=log.append, entry_delay=entry_delay)
    return res, log, roll


def test_back_adjust_zrusi_vstup_zo_stareho_kontraktu_na_prvom_bare_noveho(_m1, monkeypatch):
    """Nález H1 (U5.2 bod 5): ležiaci vstup zo starého kontraktu broker na prvom bare nového zruší (runner ho
    odmietne); bez back-adjustu ostáva dnešné správanie — limitka sa vyplní na rolle za cenu starého kontraktu."""
    on, log, roll = _emu_s_limitkou_pred_rollom(_m1, monkeypatch, "on")
    assert not [t for t in on.trades if t.order_id == "roll-test"]
    assert on.roll_cancelled == 1
    assert any("zrusenych vstupov na prvom bare noveho kontraktu" in s for s in log)
    off, _log, _roll = _emu_s_limitkou_pred_rollom(_m1, monkeypatch, "off")
    hit = [t for t in off.trades if t.order_id == "roll-test"]
    assert len(hit) == 1 and roll <= hit[0].open_ms < roll + 3 * 60_000 and off.roll_cancelled == 0


@pytest.mark.parametrize("delay", [1, 2])
def test_back_adjust_zrusi_aj_vstup_vo_fronte_entry_delay(_m1, monkeypatch, delay):
    """Vstup, ktorý broker pri `entry_delay` ešte nedostal, zruší emulátor na prvom bare nového kontraktu tiež."""
    on, _log, _roll = _emu_s_limitkou_pred_rollom(_m1, monkeypatch, "on", entry_delay=delay)
    assert not [t for t in on.trades if t.order_id == "roll-test"] and on.roll_cancelled == 1
