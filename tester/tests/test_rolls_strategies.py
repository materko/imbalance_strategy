"""Back-adjust pomerom v stratégiách (SMERNICA V2 U5.2, bod 3): stav naprieč dňami × skok pri rolle.

- `BarHistory.roll`: bary a ATR po rolle × faktor = stav na rade `back_adjust`.
- Engine stratégie na surovom rade so `roll_jump` má stav × faktor teraz = stav enginu na rade `back_adjust`.
- Po poslednom rolle (faktor 1) dá engine na oboch radoch tie isté ordery.
- Emulátor: Python predloha a C# port s `roll_adjust on` dajú tie isté obchody; `on` sa líši od `off`.
"""

from __future__ import annotations

import pytest

from tester.tests import test_rolls_jump as _rj
from tester.tests.test_rolls_jump import EMU_ROLLS, _emu_csharp_key, _emu_python_profile, _trades_cs, _trades_py
from tradebot.core.candles import resample_ohlcv
from tradebot.core.history import BarHistory
from tradebot.core.orders import MarketContext
from tradebot.core.rolls import RollJumps, adjust_factors, roll_points
from tradebot.core.types import Bar


@pytest.fixture(scope="module")
def _clr():
    from tradebot.adapters.csharp import bridge, build

    try:
        build.ensure_built()
        bridge._load_clr()
    except (bridge.BridgeError, build.BuildError) as exc:
        pytest.skip(f"C# jadro alebo pythonnet nie je k dispozícii: {exc}")


@pytest.fixture(scope="module")
def _m1():
    """1m surový front-month rad so skokom pri rolloch `EMU_ROLLS` (ten istý ako v `test_rolls_jump`)."""
    return _rj._m1.__wrapped__()


def _scaled(bar: Bar, k: float) -> Bar:
    return Bar(bar.time, bar.open * k, bar.high * k, bar.low * k, bar.close * k, bar.volume)


def _bars(m1, tf: int) -> tuple[list[Bar], list[float], list[float]]:
    """Bary grafu surového radu, faktor back-adjustu každého baru a skok `roll_jump` každého baru."""
    df = resample_ohlcv(m1, tf)
    t = (df["date"].astype("datetime64[ns, UTC]").astype("int64") // 1_000_000).to_numpy()
    bars = [Bar(int(t[i]), float(r.open), float(r.high), float(r.low), float(r.close), float(r.volume))
            for i, r in enumerate(df.itertuples(index=False))]
    pts = roll_points(EMU_ROLLS)
    f = adjust_factors(t, pts)
    jumps = RollJumps(pts, bars[0].time, tf * 60_000)
    return bars, [float(x) for x in f], [jumps.at(b.time) for b in bars]


def _close(a: float | None, b: float | None, k: float) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return a * k == pytest.approx(b, rel=1e-9)


def test_bar_history_roll_ako_back_adjust(_m1):
    bars, f, j = _bars(_m1, 15)
    raw, adj = BarHistory(maxlen=6, atr_len=5), BarHistory(maxlen=6, atr_len=5)
    for b, k, jump in zip(bars, f, j):
        if jump != 1.0:
            raw.roll(jump)
        raw.append(b)
        adj.append(_scaled(b, k))
        assert raw.atr * k == pytest.approx(adj.atr, rel=1e-9)
        assert raw._tr_sum * k == pytest.approx(adj._tr_sum, rel=1e-9)
        assert [x * k for i in range(len(raw)) for x in (raw[i].open, raw[i].high, raw[i].low, raw[i].close)] == \
            pytest.approx([x for i in range(len(adj)) for x in (adj[i].open, adj[i].high, adj[i].low, adj[i].close)],
                          rel=1e-12)
    assert sum(x != 1.0 for x in j) == 3


# --------------------------------------------------------------------------- #
# spoločná kontrola: stav × faktor = stav na rade back_adjust, po poslednom rolle tie isté ordery
# --------------------------------------------------------------------------- #


def _engine(strategy: str, profile: str, tf: int, sets: dict):
    from tradebot.core import load_profile
    from tradebot.strategies import get_spec

    cfg, inst = load_profile(profile, strategy=strategy)
    cfg = type(cfg).from_dict({**cfg.to_dict(), **sets})
    return get_spec(strategy).engine_factory(cfg, inst, tf)


def _plans(out) -> list[tuple]:
    return [(o.action, o.plan.direction if o.plan else None, o.plan.entry if o.plan else None,
             o.plan.stop_loss if o.plan else None) for o in out.orders]


def _check_state(m1, strategy: str, profile: str, tf: int, sets: dict, prices: dict, ratios: dict = None) -> tuple:
    """Surový rad so `roll_jump` proti radu `back_adjust`; `prices` sú ceny v stave (× faktor), `ratios` pomery.

    Vráti (počet barov s pomerom, počet vstupov po poslednom rolle)."""
    bars, f, j = _bars(m1, tf)
    raw, adj = _engine(strategy, profile, tf, sets), _engine(strategy, profile, tf, sets)
    po_rolle = values = 0
    for b, k, jump in zip(bars, f, j):
        o_raw = raw.on_bar(b, None, MarketContext(in_trade_window=True, roll_jump=jump))
        o_adj = adj.on_bar(_scaled(b, k), None, MarketContext(in_trade_window=True))
        for name, get in prices.items():
            a, c = get(raw), get(adj)
            if isinstance(a, (list, tuple)):
                assert [x * k for x in a] == pytest.approx(list(c), rel=1e-9), (name, b.time)
            else:
                assert _close(a, c, k), (name, b.time, a, c, k)
        for name, get in (ratios or {}).items():
            a, c = get(raw), get(adj)
            assert (a is None) == (c is None), name
            if a is not None:
                values += 1
                assert a == pytest.approx(c, abs=1e-7), (name, b.time)
        if k == 1.0:
            p_raw, p_adj = _plans(o_raw), _plans(o_adj)
            assert [x[:2] for x in p_raw] == [x[:2] for x in p_adj], b.time
            for x, y in zip(p_raw, p_adj):
                assert x[2:] == pytest.approx(y[2:], abs=1e-6)
            po_rolle += sum(1 for x in p_raw if x[2] is not None)
    return values, po_rolle


def _check_emulator(m1, monkeypatch, strategy: str, net: str, profile: str, tf: int, sets: dict, min_trades: int = 3):
    """Python predloha a C# port v emulátore s `roll_adjust on`: tie isté obchody; `on` ≠ `off`."""
    on, cfg, inst, log = _emu_python_profile(m1, strategy, profile, "on", monkeypatch, sets, tf)
    off, _c, _i, _l = _emu_python_profile(m1, strategy, profile, "off", monkeypatch, sets, tf)
    assert any("back-adjust pomerom: 3 rollov" in s for s in log)
    assert len(on.trades) >= min_trades and _trades_py(on) != _trades_py(off)
    assert _trades_cs(_emu_csharp_key(m1, net, cfg, inst, roll_points(EMU_ROLLS), tf)) == _trades_py(on)
    assert _trades_cs(_emu_csharp_key(m1, net, cfg, inst, None, tf)) == _trades_py(off)


# --------------------------------------------------------------------------- #
# TKS
# --------------------------------------------------------------------------- #

TKS_SETS = {"lookbackDays": 5, "loLevel": 25.0, "hiLevel": 75.0, "nConf": 2, "rrRatio": 0.5, "pivLen": 5,
            "entryStartMin": 15, "entryEndMin": 300}
TKS_PRICES = {
    **{n: (lambda e, n=n: getattr(e.kompas, n)) for n in ("open", "on_hi", "on_lo", "day_on_hi", "day_on_lo", "cpv")},
    "swing_hi": lambda e: list(e.swing_hi), "swing_lo": lambda e: list(e.swing_lo), "atr": lambda e: e.history.atr,
}


def test_tks_stav_po_rolle_ako_back_adjust(_m1):
    values, po_rolle = _check_state(_m1, "tks", "ZAKLAD_MNQ", 3, {**TKS_SETS, "maxSlPoints": 0.0, "maxSlAtr": 0.0},
                                    TKS_PRICES, {"kompas": lambda e: e.value})
    assert values > 500 and po_rolle >= 3


def test_tks_emulator_python_a_csharp_s_roll_adjust(_clr, _m1, monkeypatch):
    _check_emulator(_m1, monkeypatch, "tks", "tksnet", "ZAKLAD_MNQ", 3, TKS_SETS)


# --------------------------------------------------------------------------- #
# Volt Break a Overnight Bias ORB (priemer ATR za N seáns / dní)
# --------------------------------------------------------------------------- #

DAILY = "Denné sviečky burzy"
ATR_PRICES = {
    "atr": lambda e: e.history.atr, "s_h": lambda e: e.sess_atr.s_h, "s_l": lambda e: e.sess_atr.s_l,
    "s_c": lambda e: e.sess_atr.s_c, "prev_c": lambda e: e.sess_atr.prev_c, "sess_atr": lambda e: e.sess_atr.atr,
    "sess_hist": lambda e: list(e.sess_atr.hist), "daily_value": lambda e: e.daily_atr.value,
    "daily_atr": lambda e: e.daily_atr.atr, "daily_prev": lambda e: e.daily_atr._prev_close,
    "daily_seed": lambda e: list(e.daily_atr._seed), "daily_ohlc": lambda e: list(e.daily_atr._ohlc or []),
}
VB_SETS = {"atrLen": 3, "avgLen": 3, "noisePct": 30.0}          # Noise Up citlivý na priemer ATR
VB_PRICES = {**ATR_PRICES, "vwap": lambda e: e.vwap.value, "vwap_pv": lambda e: e.vwap._pv,
             "noise_up": lambda e: e.noise_up, "sess_open": lambda e: e.sess_open}
OB_SETS = {"atrLen": 3, "avgLen": 3, "adxMin": 0.0, "fixedQty": True, "qty": 1.0}   # riziko 300 $ na náhodnej prechádzke nedá obchod
OB_PRICES = {**ATR_PRICES, **{n: (lambda e, n=n: getattr(e, n)) for n in ("on_h", "on_l", "or_h", "or_l")},
             "dmi_tr": lambda e: e.dmi._tr.value, "dmi_plus": lambda e: e.dmi._plus_dm.value,
             "dmi_minus": lambda e: e.dmi._minus_dm.value, "dmi_prev": lambda e: e.dmi._prev.close if e.dmi._prev else None}


@pytest.mark.parametrize("source", ["seansa", "denne"])
def test_voltbreak_stav_po_rolle_ako_back_adjust(_m1, source):
    sets = {**VB_SETS, **({"atrSource": DAILY} if source == "denne" else {})}
    _values, po_rolle = _check_state(_m1, "voltbreak", "ZAKLAD_MNQ", 30, sets, VB_PRICES)
    assert po_rolle >= 2


@pytest.mark.parametrize("source", ["seansa", "denne"])
def test_onbiasorb_stav_po_rolle_ako_back_adjust(_m1, source):
    sets = {**OB_SETS, **({"atrSource": DAILY} if source == "denne" else {})}
    values, po_rolle = _check_state(_m1, "onbiasorb", "ZAKLAD_MNQ", 15, sets, OB_PRICES, {"adx": lambda e: e.dmi.adx})
    assert values > 100 and po_rolle >= 2


@pytest.mark.parametrize("strategy,net,tf,sets", [("voltbreak", "voltbreaknet", 30, VB_SETS),
                                                  ("voltbreak", "voltbreaknet", 30, {**VB_SETS, "atrSource": DAILY}),
                                                  ("onbiasorb", "onbiasorbnet", 15, OB_SETS),
                                                  ("onbiasorb", "onbiasorbnet", 15, {**OB_SETS, "atrSource": DAILY})],
                         ids=["voltbreak", "voltbreak_denne", "onbiasorb", "onbiasorb_denne"])
def test_atr_strategie_emulator_python_a_csharp(_clr, _m1, monkeypatch, strategy, net, tf, sets):
    _check_emulator(_m1, monkeypatch, strategy, net, "ZAKLAD_MNQ", tf, sets, min_trades=2)
