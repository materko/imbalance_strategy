"""Back-adjust pomerom v stratégiách (SMERNICA V2 U5.2, bod 3): stav naprieč dňami × skok pri rolle.

- `BarHistory.roll`: bary a ATR po rolle × faktor = stav na rade `back_adjust`.
- Engine stratégie na surovom rade so `roll_jump` má stav × faktor teraz = stav enginu na rade `back_adjust`.
- Po poslednom rolle (faktor 1) dá engine na oboch radoch tie isté ordery.
- Emulátor: Python predloha a C# port s `roll_adjust on` dajú tie isté obchody; `on` sa líši od `off`.
- Čakajúcu limitku zo starého kontraktu `svp`, `nyva` a `EntryOrderEngine` na prvom bare nového kontraktu zrušia.
"""

from __future__ import annotations

import json

import pytest

from tester.tests import test_rolls_jump as _rj
from tester.tests.test_rolls_jump import EMU_ROLLS, _emu_csharp_key, _emu_python_profile, _trades_cs, _trades_py
from tradebot.core.candles import resample_ohlcv
from tradebot.core.history import BarHistory
from tradebot.core.orders import MarketContext
from tradebot.core.rolls import RollJumps, adjust_factors, roll_points
from tradebot.core.types import Bar, Direction, SizeSpec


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


def test_session_vwap_roll_v_rozpracovanej_periode_ako_back_adjust(_m1):
    """Perióda 7 minút a seansa celý deň New York: roll o 00:00 UTC padne do rozpracovanej periódy (`_bucket`)."""
    from tradebot.core.vwap import SessionVwap

    bars, f, j = _bars(_m1, 1)
    new = lambda: SessionVwap(1, start_minutes=0, end_minutes=24 * 60, period_minutes=7)   # noqa: E731
    raw, adj = new(), new()
    mid = 0
    for b, k, jump in zip(bars, f, j):
        if jump != 1.0:
            mid += raw._bucket is not None
            raw.roll(jump)
        raw.push(b)
        adj.push(_scaled(b, k))
        assert _close(raw.value, adj.value, k) and _close(raw._pv, adj._pv, k), b.time
        assert [x * k for x in raw.history] == pytest.approx(list(adj.history), rel=1e-9), b.time
    assert mid == 3


def test_rma_roll_pocas_rozbehu_ako_back_adjust():
    """Roll počas rozbehu RMA (`_seed`) aj po ňom: RMA na surovom rade × faktor = RMA radu × faktor."""
    from tradebot.strategies.ibs.ta.trend import _RMA

    xs = [3.0, 5.0, 4.0, 6.0, 2.0, 7.0, 5.0, 4.0]
    for at in (2, 6):                       # 2: rozbeh (n = 5), 6: hodnota
        jump = 1.07
        raw, adj = _RMA(5), _RMA(5)
        for i, x in enumerate(xs):
            k = 1.0 if i >= at else jump    # faktor back-adjustu: pred rollom × skok
            if i == at:
                raw.roll(jump)
            raw.push(x)
            adj.push(x * k)
            assert [s * k for s in raw._seed] == pytest.approx(adj._seed, rel=1e-12)
            assert _close(raw.value, adj.value, k)
        assert raw.value is not None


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


def _check_state(m1, strategy: str, profile: str, tf: int, sets: dict, prices: dict, ratios: dict = None,
                 roll_bar=None, grid: frozenset = frozenset(), common=None) -> tuple:
    """Surový rad so `roll_jump` proti radu `back_adjust`; `prices` sú ceny v stave (× faktor), `ratios` pomery.

    Po poslednom rolle (faktor 1) sú ordery rovnaké. Na bare posledného rollu ich namiesto toho overí `roll_bar(raw, adj,
    o_raw)`, ak ho stratégia dá (engine, ktorý na bare rollu precení čakajúcu limitku).

    Mená v `grid` (úrovne profilu s riadkami v tickoch a to, čo z nich vyplýva) sa porovnajú len pri faktore 1: mriežka
    riadkov nie je invariantná voči mierke, pred posledným rollom sa surový profil × faktor s profilom `back_adjust`
    rovnať nemôže. Od posledného rollu ho engine postaví z prenásobených barov a musí sedieť presne.

    `common(raw, adj)` porovná pri faktore 1 to, čo majú oba enginy spoločné, a vráti počet porovnaní. Je pre stratégiu,
    ktorej množina úrovní spred rollu závisí od mriežky (dotyky pred rollom zmažú iné zóny).

    Vráti (počet porovnaní nenulového pomeru, počet vstupov po poslednom rolle)."""
    bars, f, j = _bars(m1, tf)
    raw, adj = _engine(strategy, profile, tf, sets), _engine(strategy, profile, tf, sets)
    po_rolle = values = 0
    for b, k, jump in zip(bars, f, j):
        o_raw = raw.on_bar(b, None, MarketContext(in_trade_window=True, roll_jump=jump))
        o_adj = adj.on_bar(_scaled(b, k), None, MarketContext(in_trade_window=True))
        for name, get in prices.items():
            if name in grid and k != 1.0:
                continue
            a, c = get(raw), get(adj)
            if isinstance(a, (list, tuple)):
                assert [x * k for x in a] == pytest.approx(list(c), rel=1e-9), (name, b.time)
            else:
                assert _close(a, c, k), (name, b.time, a, c, k)
        for name, get in (ratios or {}).items():
            if name in grid and k != 1.0:
                continue
            a, c = get(raw), get(adj)
            assert (a is None) == (c is None), name
            if a is not None:
                values += 1 if a else 0
                assert a == pytest.approx(c, abs=1e-7), (name, b.time)
        if common is not None and k == 1.0:
            values += common(raw, adj)
        if k == 1.0 and jump != 1.0 and roll_bar is not None:
            roll_bar(raw, adj, o_raw)
        elif k == 1.0:
            p_raw, p_adj = _plans(o_raw), _plans(o_adj)
            assert [x[:2] for x in p_raw] == [x[:2] for x in p_adj], b.time
            for x, y in zip(p_raw, p_adj):
                assert x[2:] == pytest.approx(y[2:], abs=1e-6)
            po_rolle += sum(1 for x in p_raw if x[2] is not None)
    return values, po_rolle


def _check_emulator(m1, monkeypatch, strategy: str, net: str, profile: str, tf: int, sets: dict, min_trades: int = 3,
                    differs: bool = True, cancels: bool = False):
    """Python predloha a C# port v emulátore s `roll_adjust on`: tie isté obchody; `on` ≠ `off` pri `differs`, inak
    `on` = `off` (pozorovanie z okna testu); `differs=None` to nekontroluje."""
    on, cfg, inst, log = _emu_python_profile(m1, strategy, profile, "on", monkeypatch, sets, tf)
    off, _c, _i, _l = _emu_python_profile(m1, strategy, profile, "off", monkeypatch, sets, tf)
    assert any("back-adjust pomerom: 3 rollov" in s for s in log)
    assert len(on.trades) >= min_trades
    assert differs is None or (_trades_py(on) != _trades_py(off)) == differs
    raw_on = _emu_csharp_key(m1, net, cfg, inst, roll_points(EMU_ROLLS), tf)
    assert _trades_cs(raw_on) == _trades_py(on)
    assert raw_on["roll_cancelled"] == on.roll_cancelled    # vstupy zo starého kontraktu zruší aj C# (nález H1)
    assert raw_on["roll_held"] == on.roll_held              # obchody cez roll vo výstupe starého kontraktu (úloha 8)
    assert (on.roll_cancelled > 0) == cancels               # okno testu, v ktorom vstup cez roll naozaj čaká
    assert _trades_cs(_emu_csharp_key(m1, net, cfg, inst, None, tf)) == _trades_py(off)


_CS_MEMBERS: dict = {}


def _cs_member(t, name: str):
    from System.Reflection import BindingFlags

    key = (t.FullName, name)
    if key not in _CS_MEMBERS:
        flags = BindingFlags.NonPublic | BindingFlags.Public | BindingFlags.Instance
        member = None
        while t is not None and member is None:
            member = t.GetField(name, flags) or t.GetProperty(name, flags)
            t = t.BaseType
        _CS_MEMBERS[key] = member
    return _CS_MEMBERS[key]


def _cs(obj, *path):
    """Pole alebo vlastnosť C# objektu (aj súkromné, aj z predka) cez reflexiu; `path` ide do hĺbky."""
    for name in path:
        member = _cs_member(obj.GetType(), name)
        if member is None:
            raise KeyError(name)
        obj = member.GetValue(obj)
        if obj is None:
            return None
    return obj


def _flat(x) -> list:
    """Vnorené zoznamy, n-tice a C# zoznamy → plochý zoznam čísel; `None` ostane `None`."""
    if x is None:
        return [None]
    if isinstance(x, (int, float)):
        return [float(x)]
    return [y for v in x for y in _flat(v)]


def _hist_py(h) -> list:
    """Posledné 3 bary histórie, ATR a súčet true range (celá história cez reflexiu je pomalá)."""
    return [(b.open, b.high, b.low, b.close) for b in (h[i] for i in range(min(3, len(h))))] + [h.atr, h._tr_sum]


def _hist_cs(e) -> list:
    h = _cs(e, "History")
    return [(b.Open, b.High, b.Low, b.Close) for b in (h[i] for i in range(min(3, h.Count)))] + \
        [h.Atr, _cs(h, "_trSum")]


def _check_parity(m1, strategy: str, key: str, profile: str, tf: int, sets: dict, py_state, cs_state) -> int:
    """Python engine a C# engine (`EngineHost`) bar po bare so `roll_jump`: ten istý stav a ten istý počet orderov.

    Test emulátora vidí len obchody; tento test vidí aj stav, ktorý obchod zatiaľ nezmenil (SL zo swingu, ATR, ±DI).
    Vráti počet rollov."""
    from tradebot.adapters.csharp import bridge
    from tradebot.core import load_profile

    from tester.native import instrument_json

    py = _engine(strategy, profile, tf, sets)
    _c, inst = load_profile(profile, strategy=strategy)
    host = bridge._load_clr()(key, json.dumps(py.cfg.to_dict()), instrument_json(inst, None, None, None), tf)
    cs = host.Engine
    try:
        cs = _cs(cs, "Inner")                # obal EOD / vstupov
    except KeyError:
        pass
    bars, _f, jumps = _bars(m1, tf)
    rolls, since = 0, None
    for i, (b, jump) in enumerate(zip(bars, jumps)):
        o = py.on_bar(b, None, MarketContext(in_trade_window=True, roll_jump=jump))
        r = json.loads(host.OnBar(b.time, b.open, b.high, b.low, b.close, b.volume, None, None, 0.0, 0.0, False,
                                  "", float(jump)))
        assert len(o.orders) == len(r.get("o", [])), b.time
        if jump != 1.0:
            rolls, since = rolls + 1, i
        if not ((since is not None and i - since < 300) or i % 25 == 0):   # každý bar len 300 barov po rolle
            continue
        a, c = _flat(py_state(py)), _flat(cs_state(cs))
        assert len(a) == len(c) and [x is None for x in a] == [x is None for x in c], (b.time, len(a), len(c))
        assert [x for x in a if x is not None] == pytest.approx([x for x in c if x is not None], rel=1e-12, abs=1e-9), \
            b.time
    return rolls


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


def _tks_py(e) -> list:
    k = e.kompas
    return _hist_py(e.history) + [list(e.swing_hi), list(e.swing_lo), k.open, k.on_hi, k.on_lo, k.day_on_hi,
                                  k.day_on_lo, k.cpv, e.value]


def _tks_cs(e) -> list:
    k = _cs(e, "Kompas")
    return _hist_cs(e) + [list(_cs(e, "_swingHi")), list(_cs(e, "_swingLo"))] + \
        [_cs(k, n) for n in ("_open", "_onHi", "_onLo", "_dayOnHi", "_dayOnLo", "_cpv")] + [_cs(e, "Value")]


def test_tks_stav_python_a_csharp_bar_po_bare(_clr, _m1):
    assert _check_parity(_m1, "tks", "tksnet", "ZAKLAD_MNQ", 3, TKS_SETS, _tks_py, _tks_cs) == 3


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
             "noise_up": lambda e: e.noise_up}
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


def _avg_py(e) -> list:
    a, d = e.sess_atr, e.daily_atr
    return [a.s_h, a.s_l, a.s_c, a.prev_c, a.atr, list(a.hist), list(d._ohlc or []), d._prev_close, list(d._seed),
            d.atr, list(d.hist), d.value]


def _avg_cs(e) -> list:
    a, d = _cs(e, "_sessAtr"), _cs(e, "_dailyAtr")
    ohlc = [_cs(d, "_h"), _cs(d, "_l"), _cs(d, "_c")] if _cs(d, "_hasOhlc") else []
    return [_cs(a, n) for n in ("_sH", "_sL", "_sC", "_prevC", "_atr")] + [list(_cs(a, "_hist")), ohlc,
                                                                          _cs(d, "_prevClose"), list(_cs(d, "_seed")),
                                                                          _cs(d, "_atr"), list(_cs(d, "_hist")),
                                                                          _cs(d, "Value")]


def _vb_py(e) -> list:
    v = e.vwap
    return _hist_py(e.history) + _avg_py(e) + [v.value, list(v.history), v._pv, e.noise_up,
                                               e._last_vwap[1] if e._last_vwap else None]


def _vb_cs(e) -> list:
    v = _cs(e, "_vwap")
    return _hist_cs(e) + _avg_cs(e) + [_cs(v, "Value"), list(_cs(v, "History")), _cs(v, "_pv"), _cs(e, "_noiseUp"),
                                       _cs(e, "_lastVwapValue") if _cs(e, "_hasLastVwap") else None]


def _ob_py(e) -> list:
    d, p = e.dmi, e.dmi._prev
    return _hist_py(e.history) + _avg_py(e) + [e.on_h, e.on_l, e.or_h, e.or_l,
                                               [p.open, p.high, p.low, p.close] if p else None, d._tr.value,
                                               d._plus_dm.value, d._minus_dm.value, list(d._tr._seed), d.plus, d.minus,
                                               d.adx]


def _ob_cs(e) -> list:
    d = _cs(e, "_dmi")
    p = _cs(d, "_prev")
    return _hist_cs(e) + _avg_cs(e) + [_cs(e, n) for n in ("_onH", "_onL", "_orH", "_orL")] + \
        [[p.Open, p.High, p.Low, p.Close] if p else None, _cs(d, "_tr", "Value"), _cs(d, "_plusDm", "Value"),
         _cs(d, "_minusDm", "Value"), list(_cs(d, "_tr", "_seed")), _cs(d, "Plus"), _cs(d, "Minus"), _cs(d, "Adx")]


@pytest.mark.parametrize("strategy,net,tf,sets,py_state,cs_state", [
    ("voltbreak", "voltbreaknet", 30, VB_SETS, _vb_py, _vb_cs),
    ("voltbreak", "voltbreaknet", 30, {**VB_SETS, "atrSource": DAILY}, _vb_py, _vb_cs),
    ("onbiasorb", "onbiasorbnet", 15, OB_SETS, _ob_py, _ob_cs),
    ("onbiasorb", "onbiasorbnet", 15, {**OB_SETS, "atrSource": DAILY}, _ob_py, _ob_cs)],
    ids=["voltbreak", "voltbreak_denne", "onbiasorb", "onbiasorb_denne"])
def test_atr_strategie_stav_python_a_csharp_bar_po_bare(_clr, _m1, strategy, net, tf, sets, py_state, cs_state):
    assert _check_parity(_m1, strategy, net, "ZAKLAD_MNQ", tf, sets, py_state, cs_state) == 3


def test_onbiasorb_emulator_s_filtrom_adx(_clr, _m1, monkeypatch):
    """`adxMin` > 0: ADX filtruje vstup, takže chybný roll DMI v C# zmení obchody."""
    _check_emulator(_m1, monkeypatch, "onbiasorb", "onbiasorbnet", "ZAKLAD_MNQ", 15, {**OB_SETS, "adxMin": 20.0},
                    min_trades=2)


# --------------------------------------------------------------------------- #
# Sigma, ORB 15 a NOA (stav seansy a predošlého dňa)
# --------------------------------------------------------------------------- #

SIGMA_SETS = {"nSigmaDays": 4, "useVwap": True, "bandMult": 0.5}
SIGMA_PRICES = {"atr": lambda e: e.history.atr, "day_open": lambda e: e.day_open, "pv": lambda e: e.pv,
                "vwap_prev": lambda e: e.vwap_prev,
                "slots": lambda e: [x for k in sorted(e.slots) for x in e.slots[k]]}
ORB15_SETS = {"useDailyBias": True, "maxOrWidthMult": 3.0, "gapFilter": 0}
ORB15_PRICES = {"atr": lambda e: e.history.atr, "or_high": lambda e: e.or_high if e.or_high != float("-inf") else None,
                "or_low": lambda e: e.or_low if e.or_low != float("inf") else None,
                "rth_close": lambda e: e.rth_close, "prev_rth_close": lambda e: e.prev_rth_close,
                "tday_hl": lambda e: list(e.tday_hl or []), "prev_hl": lambda e: list(e.prev_hl or []),
                "widths": lambda e: list(e.widths)}
NOA_SETS = {"lookbackDays": 5, "checkEvery": 15, "maxTradesPerDay": 10, "gapAdjust": True}
NOA_PRICES = {"atr": lambda e: e.history.atr, "open": lambda e: e.open, "prev_close": lambda e: e.prev_close,
              "last_close": lambda e: e.last_close, "vwap_pv": lambda e: e.vwap.pv}
#: objem, smer gapu a pohyby |close / open − 1| sa nenásobia
SIGMA_RATIOS = {"vol": lambda e: e.vol}
ORB15_RATIOS = {"gap_dir": lambda e: e.gap_dir}
NOA_RATIOS = {"vwap_v": lambda e: e.vwap.v, "hist": lambda e: [x for k in sorted(e.hist) for x in e.hist[k]],
              "today": lambda e: [e.today[k] for k in sorted(e.today)]}


@pytest.mark.parametrize("strategy,sets,prices,ratios", [("sigma", SIGMA_SETS, SIGMA_PRICES, SIGMA_RATIOS),
                                                         ("orb15", ORB15_SETS, ORB15_PRICES, ORB15_RATIOS),
                                                         ("noa", NOA_SETS, NOA_PRICES, NOA_RATIOS)],
                         ids=["sigma", "orb15", "noa"])
def test_seansove_strategie_stav_po_rolle_ako_back_adjust(_m1, strategy, sets, prices, ratios):
    values, po_rolle = _check_state(_m1, strategy, "ZAKLAD_MNQ", 5, sets, prices, ratios)
    assert values > 100 and po_rolle >= 2


@pytest.mark.parametrize("strategy,net,sets", [("sigma", "sigmanet", SIGMA_SETS), ("orb15", "orb15net", ORB15_SETS),
                                               ("noa", "noanet", NOA_SETS)], ids=["sigma", "orb15", "noa"])
def test_seansove_strategie_emulator_python_a_csharp(_clr, _m1, monkeypatch, strategy, net, sets):
    _check_emulator(_m1, monkeypatch, strategy, net, "ZAKLAD_MNQ", 5, {**sets, "fixedQty": True, "qty": 1.0},
                    min_trades=2)


def _sigma_py(e) -> list:
    return _hist_py(e.history) + [[x for k in sorted(e.slots) for x in e.slots[k]], e.day_open, e.pv, e.vwap_prev]


def _sigma_cs(e) -> list:
    s = _cs(e, "_slots")
    return _hist_cs(e) + [[x for k in sorted(s.Keys) for x in s[k]], _cs(e, "_dayOpen"), _cs(e, "_pv"),
                          _cs(e, "_vwapPrev")]


def _orb15_py(e) -> list:
    return _hist_py(e.history) + [e.or_high, e.or_low, e.rth_close, e.prev_rth_close, list(e.tday_hl or []),
                                  list(e.prev_hl or []), list(e.widths)]


def _orb15_cs(e) -> list:
    tday = [_cs(e, "_tdayH"), _cs(e, "_tdayL")] if _cs(e, "_hasTdayHl") else []
    prev = [_cs(e, "_prevH"), _cs(e, "_prevL")] if _cs(e, "_hasPrevHl") else []
    return _hist_cs(e) + [_cs(e, "_orHigh"), _cs(e, "_orLow"), _cs(e, "_rthClose"), _cs(e, "_prevRthClose"), tday,
                          prev, list(_cs(e, "_widths"))]


def _noa_py(e) -> list:
    return _hist_py(e.history) + [e.open, e.prev_close, e.last_close, e.vwap.pv,
                                  e._vwap_pt[1] if e._vwap_pt else None]


def _noa_cs(e) -> list:
    return _hist_cs(e) + [_cs(e, "_open"), _cs(e, "_prevClose"), _cs(e, "_lastClose"), _cs(e, "_pv"),
                          _cs(e, "_vwapPtValue") if _cs(e, "_hasVwapPt") else None]


@pytest.mark.parametrize("strategy,net,sets,py_state,cs_state", [
    ("sigma", "sigmanet", SIGMA_SETS, _sigma_py, _sigma_cs), ("orb15", "orb15net", ORB15_SETS, _orb15_py, _orb15_cs),
    ("noa", "noanet", NOA_SETS, _noa_py, _noa_cs)], ids=["sigma", "orb15", "noa"])
def test_seansove_strategie_stav_python_a_csharp_bar_po_bare(_clr, _m1, strategy, net, sets, py_state, cs_state):
    assert _check_parity(_m1, strategy, net, "ZAKLAD_MNQ", 5, sets, py_state, cs_state) == 3


# --------------------------------------------------------------------------- #
# NY Value Area a VWAP ADX (profil rangu, DMI, VWAP, opening range)
# --------------------------------------------------------------------------- #

NYVA_SETS = {"maxTradesPerDay": 5, "confirmCloses": 1, "useVwap": True, "fixedQty": True, "qty": 1.0}
#: range 19:30–20:30 NY obsahuje roll (00:00 UTC v lete), vstupy do 23:00 NY: bary rangu zo starého aj nového kontraktu
NYVA_LATE = {**NYVA_SETS, "rangeStartH": 19, "rangeStartM": 30, "rangeEndH": 20, "rangeEndM": 30, "entryEndH": 23}
NYVA_PRICES = {"atr": lambda e: e.history.atr, "bars": lambda e: [x for h, lo, _v in e.bars for x in (h, lo)],
               "poc": lambda e: e.poc, "vah": lambda e: e.vah, "val": lambda e: e.val, "pv": lambda e: e.pv,
               "vwap": lambda e: e.pv / e.vv if e.vv else None}
NYVA_RATIOS = {"vv": lambda e: e.vv, "bars_v": lambda e: [v for _h, _lo, v in e.bars]}
# veľkosť z rizika potrebuje účet v kontexte; test parity bar po bare ho nemá, preto pevná veľkosť
VWAPADX_SETS = {"adxMin": 5.0, "maxTrades": 5, "legacyPineSizing": True}
VWAPADX_PRICES = {"atr": lambda e: e.history.atr, "vwap": lambda e: e.vwap.value, "vwap_pv": lambda e: e.vwap._pv,
                  "or_h": lambda e: e.or_h, "or_l": lambda e: e.or_l, "dmi_prev": lambda e: [] if e.dmi._prev is None else [e.dmi._prev.high, e.dmi._prev.low, e.dmi._prev.close],
                  "dmi_tr": lambda e: e.dmi._tr.value}
VWAPADX_RATIOS = {"adx": lambda e: e.dmi.adx}


@pytest.mark.parametrize("sets", [NYVA_SETS, NYVA_LATE], ids=["rano", "range_cez_roll"])
def test_nyva_stav_po_rolle_ako_back_adjust(_m1, sets):
    values, po_rolle = _check_state(_m1, "nyvaes", "ZAKLAD_ES", 3, sets, NYVA_PRICES, NYVA_RATIOS)
    assert values > 100 and po_rolle >= 1


def test_vwapadx_stav_po_rolle_ako_back_adjust(_m1):
    # 15m: na 1m až 5m má náhodná prechádzka bary s `up == down` presne; × faktor ich rozdelí o ulp a ±DM sa rozíde
    # už pred prvým rollom (artefakt porovnania s radom × faktor, nie rollu)
    values, po_rolle = _check_state(_m1, "vwapadx", "ZAKLAD_MNQ", 15, VWAPADX_SETS, VWAPADX_PRICES, VWAPADX_RATIOS)
    assert values > 0 and po_rolle >= 1


@pytest.mark.parametrize("strategy,net,profile,tf,sets,differs", [
    ("nyvaes", "nyvaesnet", "ZAKLAD_ES", 3, NYVA_SETS, False),
    ("nyvaes", "nyvaesnet", "ZAKLAD_ES", 3, NYVA_LATE, True),
    ("vwapadx", "vwapadxnet", "ZAKLAD_MNQ", 1, VWAPADX_SETS, False)], ids=["nyva", "nyva_range_cez_roll", "vwapadx"])
def test_va_vwap_strategie_emulator_python_a_csharp(_clr, _m1, monkeypatch, strategy, net, profile, tf, sets, differs):
    """`differs=False`: v okne testu dá `on` tie isté obchody ako `off` (nyva: range 9:30–10:30 NY sa postaví celý
    v novom kontrakte; vwapadx: VWAP RTH a DMI). Roll stavu overí test bar po bare."""
    _check_emulator(_m1, monkeypatch, strategy, net, profile, tf, sets, min_trades=2, differs=differs)


def _nyva_py(e) -> list:
    area = [e.poc, e.vah, e.val] if e.built else []
    return _hist_py(e.history) + [[x for h, lo, v in e.bars for x in (h, lo, v)], area, e.pv, e.vv]


def _nyva_cs(e) -> list:
    area = [_cs(e, "_poc"), _cs(e, "_vah"), _cs(e, "_val")] if _cs(e, "_built") else []
    return _hist_cs(e) + [[x for b in _cs(e, "_bars") for x in (b[0], b[1], b[2])], area, _cs(e, "_pv"), _cs(e, "_vv")]


def _vwapadx_py(e) -> list:
    d, p, v = e.dmi, e.dmi._prev, e.vwap
    return _hist_py(e.history) + [v.value, list(v.history), v._pv, e.or_h, e.or_l,
                                  e._last_vwap[1] if e._last_vwap else None,
                                  [p.open, p.high, p.low, p.close] if p else None, d._tr.value, d._plus_dm.value,
                                  d._minus_dm.value, d.adx]


def _vwapadx_cs(e) -> list:
    d, v = _cs(e, "Dmi"), _cs(e, "Vwap")
    p = _cs(d, "_prev")
    return _hist_cs(e) + [_cs(v, "Value"), list(_cs(v, "History")), _cs(v, "_pv"), _cs(e, "_orH"), _cs(e, "_orL"),
                          _cs(e, "_lastVwapValue") if _cs(e, "_hasLastVwap") else None,
                          [p.Open, p.High, p.Low, p.Close] if p else None, _cs(d, "_tr", "Value"),
                          _cs(d, "_plusDm", "Value"), _cs(d, "_minusDm", "Value"), _cs(d, "Adx")]


@pytest.mark.parametrize("strategy,net,profile,tf,sets,py_state,cs_state", [
    ("nyvaes", "nyvaesnet", "ZAKLAD_ES", 3, NYVA_SETS, _nyva_py, _nyva_cs),
    ("nyvaes", "nyvaesnet", "ZAKLAD_ES", 3, NYVA_LATE, _nyva_py, _nyva_cs),
    ("vwapadx", "vwapadxnet", "ZAKLAD_MNQ", 1, VWAPADX_SETS, _vwapadx_py, _vwapadx_cs)],
    ids=["nyva", "nyva_range_cez_roll", "vwapadx"])
def test_va_vwap_strategie_stav_python_a_csharp_bar_po_bare(_clr, _m1, strategy, net, profile, tf, sets, py_state,
                                                            cs_state):
    assert _check_parity(_m1, strategy, net, profile, tf, sets, py_state, cs_state) == 3


# --------------------------------------------------------------------------- #
# MTK ZONE (sviečky a ATR TF zón, zóny, úrovne IBS)
# --------------------------------------------------------------------------- #

MTK_SETS = {"minConf": 1, "minScore": 0.0, "volSpike": 1.3, "impMult": 0.8, "maxZones": 5, "usePocZone": True,
            "pocEvery": 7, "useZ2": True, "zoneTf2": 15, "useLimit": True, "useIBS": True, "usePin": True,
            "vwapMode": "with", "fixedQty": True, "qty": 1.0,
            # prahy v bodoch a tickoch sa s faktorom nenásobia (zámer U5.2); test ich vypne alebo dá do ATR
            "minImbSize": SizeSpec(0.3, "atr"), "pbMinRange": SizeSpec(0.3, "atr"), "imbMaxDistTicks": 2000,
            "st2ConfTicks": 0, "minEntryScore": 40.0}


def _mtk_slots(e) -> list[float]:
    out = []
    for s in e.slots:
        acc = s.agg._acc
        out += [] if acc is None else [acc.open, acc.high, acc.low, acc.close]
        out += [x for b in list(s.bars)[-3:] for x in (b.open, b.high, b.low, b.close)]   # celý rad je pomalý
        out += [a for a in list(s.atr)[-3:] if a is not None] + ([] if s._atr is None else [s._atr])
        out += list(s._trs) if s._atr is None else []
    return out


MTK_PRICES = {"atr": lambda e: e.history.atr, "vwap": lambda e: e.vwap.value, "vwap_pv": lambda e: e.vwap.pv,
              "slots": _mtk_slots,
              "zones": lambda e: [x for z in e.zones for x in (z.top, z.bot, z.imb_open, z.imb_bt, z.imb_bb)]}
MTK_RATIOS = {"zones": lambda e: [x for z in e.zones for x in (z.score, z.pk, z.rv)] or None,
              "vsma": lambda e: [v for s in e.slots for v in s.vsma if v is not None] or None}


def _mtk_roll_bar(raw, adj, o_raw) -> None:
    """Bar posledného rollu: surový engine zruší limitky a vloží nové; ich ceny sú tie, ktoré drží engine na rade
    `back_adjust`."""
    want = {kind: (v[1], v[2]) for kind, v in adj.pending.items()}
    got = {kind: (v[1], v[2]) for kind, v in raw.pending.items()}
    assert sorted(got) == sorted(want) and all(got[x] == pytest.approx(want[x], abs=1e-6) for x in want)
    entries = {o.plan.entry for o in o_raw.orders if o.plan is not None}
    assert {v[0] for v in got.values()} <= entries or not got


def test_mtkzone_stav_po_rolle_ako_back_adjust(_m1):
    values, po_rolle = _check_state(_m1, "mtkzone", "ZAKLAD_MNQ", 3, MTK_SETS, MTK_PRICES, MTK_RATIOS,
                                    roll_bar=_mtk_roll_bar)
    assert values > 100 and po_rolle >= 2


def test_mtkzone_emulator_python_a_csharp(_clr, _m1, monkeypatch):
    _check_emulator(_m1, monkeypatch, "mtkzone", "mtkzonenet", "ZAKLAD_MNQ", 3, MTK_SETS, min_trades=2, cancels=True)


def _mtk_py(e) -> list:
    v = e.vwap
    return _hist_py(e.history) + [_mtk_slots(e), v.value, v.pv,
                                  [x for z in e.zones for x in (z.top, z.bot, z.imb_open, z.imb_bt, z.imb_bb, z.score,
                                                                z.pk, z.rv)]]


def _mtk_cs(e) -> list:
    slots = []
    for s in _cs(e, "_slots"):
        acc = _cs(s, "_agg", "_acc")
        slots += [] if acc is None else [acc.Open, acc.High, acc.Low, acc.Close]
        bars, atr, cur = list(_cs(s, "Bars")), list(_cs(s, "AtrS")), _cs(s, "_atr")
        slots += [x for b in bars[-3:] for x in (b.Open, b.High, b.Low, b.Close)]
        slots += [a for a in atr[-3:] if a is not None] + ([] if cur is None else [cur])
        slots += list(_cs(s, "_trs")) if cur is None else []
    v = _cs(e, "_vwap")
    return _hist_cs(e) + [slots, _cs(v, "Value"), _cs(v, "_pv"),
                          [_cs(z, n) for z in _cs(e, "_zones")
                           for n in ("Top", "Bot", "ImbOpen", "ImbBt", "ImbBb", "Score", "Pk", "Rv")]]


def test_mtkzone_stav_python_a_csharp_bar_po_bare(_clr, _m1):
    assert _check_parity(_m1, "mtkzone", "mtkzonenet", "ZAKLAD_MNQ", 3, MTK_SETS, _mtk_py, _mtk_cs) == 3


def test_mtkzone_htf_roll_pocas_rozbehu_atr_ako_back_adjust(_m1):
    """Roll počas rozbehu ATR TF zón (`_trs`): sviečky a ATR na surovom rade × faktor = rad `back_adjust`."""
    from tradebot.strategies.mtkzone.engine import _HtfSeries

    bars, f, j = _bars(_m1, 3)
    first = next(i for i, x in enumerate(j) if x != 1.0)
    for start in (first - 45, first - 90):           # 3m bary: pri rolle má rozbeh 8 až 9 a 17 až 18 sviečok 15m z 20
        raw, adj = _HtfSeries(15, 20, 5, 10), _HtfSeries(15, 20, 5, 10)
        at_roll = None
        for b, k, jump in zip(bars[start:start + 600], f[start:start + 600], j[start:start + 600]):
            if jump != 1.0:
                at_roll = len(raw._trs) if at_roll is None and raw._atr is None else at_roll
                raw.roll(jump)
            raw.push(b)
            adj.push(_scaled(b, k))
            assert [x * k for x in raw._trs] == pytest.approx(adj._trs, rel=1e-9)
            assert _close(raw._atr, adj._atr, k)
        assert at_roll is not None and 5 <= at_roll < 20 and raw._atr is not None


def test_mtkzone_htf_roll_pocas_rozbehu_atr_python_a_csharp(_clr, _m1):
    """C# `HtfSeries.Roll` počas rozbehu ATR (`_trs`): ten istý stav ako Python `_HtfSeries` bar po bare.
    Trieda je `internal`, preto ide cez reflexiu."""
    import clr
    from System import Activator, Array, Double, Int32, Int64, Object
    from TradeBot.Core import Bar as CsBar
    from TradeBot.Strategies.MtkZoneNet import MtkZoneEngine

    from tradebot.strategies.mtkzone.engine import _HtfSeries

    t = clr.GetClrType(MtkZoneEngine).Assembly.GetType("TradeBot.Strategies.MtkZoneNet.HtfSeries")
    bars, _f, j = _bars(_m1, 3)
    first = next(i for i, x in enumerate(j) if x != 1.0)
    py = _HtfSeries(15, 20, 5, 10)
    cs = Activator.CreateInstance(t, Array[Object]([Int32(15), Int32(20), Int32(5), Int32(10)]))
    push, roll = t.GetMethod("Push"), t.GetMethod("Roll")
    at_roll = None
    for b, jump in zip(bars[first - 45:first + 600], j[first - 45:first + 600]):
        if jump != 1.0:
            at_roll = len(py._trs) if at_roll is None else at_roll
            py.roll(jump)
            roll.Invoke(cs, Array[Object]([Double(jump)]))
        py.push(b)
        push.Invoke(cs, Array[Object]([CsBar(Int64(b.time), b.open, b.high, b.low, b.close, b.volume)]))
        assert list(_cs(cs, "_trs")) == pytest.approx(py._trs, rel=1e-12)
        a = _cs(cs, "_atr")
        assert (a is None) == (py._atr is None) and (a is None or a == pytest.approx(py._atr, rel=1e-12))
    assert at_roll is not None and at_roll > 0


def test_net_spec_ma_ten_isty_roll_adjusted_ako_predloha():
    """`roll_adjusted` sa číta priamo zo specu; `…net` spec ho nededí cez `base_key`, musí ho mať sám."""
    from tradebot.strategies import STRATEGIES

    def root(s):
        while s.base_key and s.base_key in STRATEGIES:
            s = STRATEGIES[s.base_key]
        return s

    diff = {k: (s.roll_adjusted, root(s).key) for k, s in STRATEGIES.items() if s.roll_adjusted != root(s).roll_adjusted}
    assert not diff
    assert {"tksnet", "voltbreaknet", "onbiasorbnet", "sigmanet", "orb15net", "noanet", "nyvaesnet", "vwapadxnet",
            "mtkzonenet"} <= {k for k, s in STRATEGIES.items() if s.roll_adjusted}


# --------------------------------------------------------------------------- #
# Bod 4: stratégie len v Pythone — Gap, NOC/PON a TMR (predošlá seansa, denné zavretia)
# --------------------------------------------------------------------------- #

def _check_emulator_py(m1, monkeypatch, strategy: str, profile: str, tf: int, sets: dict, min_trades: int = 2,
                       differs: bool = True, cancels: bool | None = None):
    """Python engine v emulátore s `roll_adjust on`: 3 rolly v logu, dosť obchodov; `on` ≠ `off` pri `differs`, inak
    `on` = `off` (pozorovanie z okna testu, ktoré test drží, aby zmenu obchodov nikto neprehliadol). Pri `cancels`
    skontroluje aj, či emulátor zrušil vstup zo starého kontraktu (`roll_cancelled`)."""
    on, _cfg, _inst, log = _emu_python_profile(m1, strategy, profile, "on", monkeypatch, sets, tf)
    off = _emu_python_profile(m1, strategy, profile, "off", monkeypatch, sets, tf)[0]
    assert any("back-adjust pomerom: 3 rollov" in s for s in log)
    assert len(on.trades) >= min_trades and (_trades_py(on) != _trades_py(off)) == differs
    assert cancels is None or (on.roll_cancelled > 0) == cancels


#: medzera do 3 ATR: bez back-adjustu je medzera v deň rollu (skok 4 až 5 %) mimo pásma, s ním v pásme
GAP_SETS = {"fixedQty": True, "qty": 1.0, "maxGapAtr": SizeSpec(3.0, "atr")}
GAP_DAY = ("prev_close", "prev_high", "prev_low", "high", "low", "close", "open_price", "gap", "open_bar_high",
           "open_bar_low")
GAP_PRICES = {"atr": lambda e: e.history.atr,
              "day": lambda e: [v for v in (getattr(e.day, n) for n in GAP_DAY) if v is not None]}
GAP_RATIOS = {"ok": lambda e: float(e.day.ok)}
NOC_SETS = {"smaLen": 5, "skipRoll": False}
NOC_PRICES = {"atr": lambda e: e.history.atr, "closes": lambda e: list(e.closes), "sma": lambda e: e.sma}
NOC_RATIOS = {"trend": lambda e: float(e.trend)}
TMR_SETS = {"requireRedFriday": True}
TMR_PRICES = {"atr": lambda e: e.history.atr, "cur_open": lambda e: e.cur_open, "prev_close": lambda e: e.prev_close}
TMR_RATIOS = {"friday_red": lambda e: float(e.friday_red)}


@pytest.mark.parametrize("strategy,sets,prices,ratios", [("gap", GAP_SETS, GAP_PRICES, GAP_RATIOS),
                                                         ("nocpon", NOC_SETS, NOC_PRICES, NOC_RATIOS),
                                                         ("tmr", TMR_SETS, TMR_PRICES, TMR_RATIOS)],
                         ids=["gap", "nocpon", "tmr"])
def test_predosla_seansa_stav_po_rolle_ako_back_adjust(_m1, strategy, sets, prices, ratios):
    values, po_rolle = _check_state(_m1, strategy, "ZAKLAD_MNQ", 5, sets, prices, ratios)
    assert values > 100 and po_rolle >= 1


@pytest.mark.parametrize("strategy,sets,differs", [("gap", GAP_SETS, True), ("nocpon", NOC_SETS, True),
                                                   ("tmr", TMR_SETS, False)], ids=["gap", "nocpon", "tmr"])
def test_predosla_seansa_emulator_s_roll_adjust(_m1, monkeypatch, strategy, sets, differs):
    _check_emulator_py(_m1, monkeypatch, strategy, "ZAKLAD_MNQ", 5, sets, min_trades=1, differs=differs)


def test_tmr_roll_prenasobi_otvorenie_dna_a_posledne_zavretie():
    """Roll je o 00:00 UTC a T-MR počíta deň v UTC: otvorenie dňa a posledné zavretie sú vždy z jedného kontraktu,
    test stavu násobenie nevidí. `roll` ich aj tak drží ako rad `back_adjust`; piatok sa nenásobí."""
    e = _engine("tmr", "ZAKLAD_MNQ", 5, TMR_SETS)
    e.cur_open, e.prev_close, e.friday_red = 100.0, 90.0, True
    e.roll(1.05)
    assert (e.cur_open, e.prev_close, e.friday_red) == (pytest.approx(105.0), pytest.approx(94.5), True)


# --------------------------------------------------------------------------- #
# Bod 4, druhá dávka: profily — SVP, VA Reversion, Asia Sweep a Naked POC
# --------------------------------------------------------------------------- #

def _lohi(bars) -> list:
    return [x for b in bars for x in b[:2]]


def _legs(e) -> list:
    lg = e.legs
    if lg is None:
        return []
    out = [lg.atr, *lg._atr_seed, *(x for b in lg.bars for x in (b.open, b.high, b.low, b.close))]
    out += [p[0] for p in (lg.ph, lg.pl) if p is not None]
    out += [x for _d, leg in sorted(lg.legs.items(), key=lambda kv: kv[0].value) for x in (leg.start, leg.end)]
    if lg.agg.started:
        out += [lg.agg._o, lg.agg._h, lg.agg._l, lg.agg._c]
    return out


def _svp_prev(e) -> list:
    return [] if e.prev is None else [e.prev.poc, e.prev.val, e.prev.vah]


#: seansa profilu 17:00 až 23:00 NY: roll (19:00 alebo 20:00 NY) leží vnútri vyvíjajúceho sa profilu
SVP_SETS = {"fixedQty": True, "qty": 1.0}
SVP_NOC = {**SVP_SETS, "sessionStartH": 17, "sessionStartM": 0, "sessionEndH": 23, "pocSource": "developing",
           "useFibo": True, "useTradeWindow": False}
SVP_PRICES = {"atr": lambda e: e.history.atr, "prev": _svp_prev, "legs": _legs,
              "profile": lambda e: [] if e.profile is None else _lohi(e.profile.bars),
              "poc": lambda e: [] if e.profile is None or e.profile.poc is None else [e.profile.poc]}
SVP_RATIOS = {"side": lambda e: float(e._side), "armed": lambda e: float(e._armed),
              "total": lambda e: 0.0 if e.profile is None else e.profile.total}
VAREV_SETS = {"fixedQty": True, "qty": 1.0}
VAREV_PRICES = {"atr": lambda e: e.history.atr, "bars": lambda e: _lohi(e._bars),
                "prev_levels": lambda e: list(e.prev_levels or ()), "levels": lambda e: list(e.levels or ()),
                "prev_close": lambda e: e._prev_close,
                "escape": lambda e: [] if e.escape is None else [e.escape.extreme],
                "seg": lambda e: [] if e._seg is None else list(e._seg[1])}
VAREV_RATIOS = {"vols": lambda e: [b[2] for b in e._bars], "escape": lambda e: 0.0 if e.escape is None else 1.0}
ASIA_SETS = {"fixedQty": True, "qty": 1.0, "useNpoc": True, "npocDays": 5, "vpRowTicks": 20000}
ASIA_PRICES = {"atr": lambda e: e.history.atr, "range": lambda e: [x for x in (e.range_hi, e.range_lo) if x is not None],
               "extreme": lambda e: [s.extreme for s in (e.hi, e.lo) if s.started],
               "vp": lambda e: [] if e._vp is None else _lohi(e._vp.bars), "npocs": lambda e: [n.price for n in e.npocs]}
ASIA_RATIOS = {"range_ok": lambda e: float(e._range_ok), "npocs": lambda e: float(len(e.npocs))}
NP_SETS = {"sizingMode": "Fixed Contracts", "qty": 1.0}
NP_PRICES = {"atr": lambda e: e.history.atr, "prev_atr": lambda e: e.prev_atr,
             "swings": lambda e: [v for v in (e.ah, e.al, e.bh, e.bl) if v is not None],
             "piv": lambda e: [*e.piv_a._h, *e.piv_a._l, *e.piv_b._h, *e.piv_b._l],
             "profile": lambda e: _lohi(e._prof_bars), "poc": lambda e: list(e._poc() or ())}
#: zóny, setup a strana závisia od mriežky cez dotyky pred rollom, porovná ich `_np_common`; ordery po poslednom
#: rolle sa porovnajú (setup zo zóny spred rollu, ktorú surový rad zmazal inak, by ich rozbil, v okne testu nie je)
NP_RATIOS = {"trend": lambda e: float(e.trend), "ext_trend": lambda e: float(e.ext_trend)}
SVP_GRID = frozenset({"prev", "poc", "side", "armed"})
ASIA_GRID = frozenset({"npocs"})
NP_GRID = frozenset({"poc"})


_LAST_ROLL_MS = roll_points(EMU_ROLLS)[-1][0]


def _np_common(raw, adj) -> int:
    """Zóny s tým istým začiatkom majú tie isté hrany, setup z tej istej zóny tie isté ceny (faktor 1). Zóny narodené
    na bare posledného rollu a po ňom sú v oboch enginoch tie isté."""
    a = {z.origin_ms: (z.top, z.bottom) for z in raw.zones}
    c = {z.origin_ms: (z.top, z.bottom) for z in adj.zones}
    assert {t for t in a if t >= _LAST_ROLL_MS} == {t for t in c if t >= _LAST_ROLL_MS}
    same = sorted(a.keys() & c.keys())
    assert [x for t in same for x in a[t]] == pytest.approx([x for t in same for x in c[t]], rel=1e-12)
    za, zc = raw._setup_zone, adj._setup_zone
    if za is not None and zc is not None and za.origin_ms == zc.origin_ms:
        assert [raw.poc_mid, raw.poc_top, raw.poc_bottom] == pytest.approx([adj.poc_mid, adj.poc_top, adj.poc_bottom],
                                                                           rel=1e-12)
        if raw.side != 0 and raw.side == adj.side and raw.touched == adj.touched:
            assert [raw.react_hi, raw.react_lo] == pytest.approx([adj.react_hi, adj.react_lo], rel=1e-12)
    return len(same)
PROFILE_CASES = [("svp", "ZAKLAD_MNQ", SVP_SETS, SVP_PRICES, SVP_RATIOS, SVP_GRID, None),
                 ("svp", "ZAKLAD_MNQ", SVP_NOC, SVP_PRICES, SVP_RATIOS, SVP_GRID, None),
                 ("varev", "ZAKLAD_MNQ", VAREV_SETS, VAREV_PRICES, VAREV_RATIOS, frozenset(), None),
                 ("asiasweep", "ZAKLAD_6E", ASIA_SETS, ASIA_PRICES, ASIA_RATIOS, ASIA_GRID, None),
                 ("nakedpoc", "ZAKLAD_MNQ", NP_SETS, NP_PRICES, NP_RATIOS, NP_GRID, _np_common)]
PROFILE_IDS = ["svp", "svp-noc", "varev", "asiasweep", "nakedpoc"]


@pytest.mark.parametrize("strategy,profile,sets,prices,ratios,grid,common", PROFILE_CASES, ids=PROFILE_IDS)
def test_profil_stav_po_rolle_ako_back_adjust(_m1, strategy, profile, sets, prices, ratios, grid, common):
    values, po_rolle = _check_state(_m1, strategy, profile, 5, sets, prices, ratios, grid=grid, common=common)
    assert values > 100 and (po_rolle >= 1 or common is not None)


def _roll_varev(e) -> tuple:
    from tradebot.strategies.varev.engine import _Escape

    e._prev_close, e.escape, e._seg = 100.0, _Escape(Direction.LONG, 3, 90.0, [5.0]), [0, (110.0, 90.0, 100.0)]
    e.roll(1.05)
    return [e._prev_close, e.escape.extreme, *e._seg[1]], [105.0, 94.5, 115.5, 94.5, 105.0], e.escape.vols == [5.0]


def _roll_asia(e) -> tuple:
    e.range_hi, e.range_lo, e.hi.extreme, e.lo.extreme = 110.0, 90.0, 112.0, 88.0
    e.roll(1.05)
    return [e.range_hi, e.range_lo, e.hi.extreme, e.lo.extreme], [115.5, 94.5, 117.6, 92.4], True


def _roll_np(e) -> tuple:
    e.prev_atr, e.react_hi, e.react_lo = 10.0, 110.0, 90.0
    e._prof_bars = [(100.0, 101.0, 10.0)]
    e.roll(1.05)
    expect = e._profile_of([(105.0, 106.05, 10.0)])
    return [e.prev_atr, e.react_hi, e.react_lo], [10.5, 115.5, 94.5], e.profile == pytest.approx(expect)


@pytest.mark.parametrize("strategy,profile,sets,case", [("varev", "ZAKLAD_MNQ", VAREV_SETS, _roll_varev),
                                                        ("asiasweep", "ZAKLAD_6E", ASIA_SETS, _roll_asia),
                                                        ("nakedpoc", "ZAKLAD_MNQ", NP_SETS, _roll_np)],
                         ids=["varev", "asiasweep", "nakedpoc"])
def test_profil_roll_prenasobi_stav_mimo_okna_testu(strategy, profile, sets, case):
    """Polia, ktoré engine číta len na bare rollu alebo v setupe, čo v okne testu cez roll neprejde (únik, sweep,
    reakcia na zónu, ATR predošlého baru), a profil vyššieho TF, ktorého hranica pri M15 padne na roll."""
    got, expect, other = case(_engine(strategy, profile, 5, sets))
    assert got == pytest.approx(expect) and other


def test_agregator_swingov_roll_prenasobi_rozpracovany_bar():
    """Perióda TF swingov, ktorý delí deň, začína o 00:00 UTC s rollom; rozpracovaný bar cez roll má len TF, ktorý
    deň nedelí. `roll` násobí ceny, objem nie; `SwingLegs.roll` ho volá."""
    from tradebot.strategies.fibo.legs import SwingLegs
    from tradebot.strategies.jss.engine import StructAggregator

    legs = SwingLegs(7, 1, 2, 3, 0.0)
    legs.on_bar(Bar(0, 100.0, 102.0, 99.0, 101.0, 7.0))
    legs.roll(1.05)
    assert [legs.agg._o, legs.agg._c, legs.agg._v] == pytest.approx([105.0, 106.05, 7.0])

    agg = StructAggregator(7, 1)
    agg.push(Bar(0, 100.0, 102.0, 99.0, 101.0, 7.0))
    agg.roll(1.05)
    b = agg.push(Bar(60_000, 106.0, 106.5, 105.5, 106.0, 3.0))
    assert not b and [agg._o, agg._h, agg._l, agg._c, agg._v] == pytest.approx([105.0, 107.1, 103.95, 106.0, 10.0])


#: SVP v okne testu dá `on` = `off` aj so seansou cez roll; ostatné `on` ≠ `off`
PROFILE_DIFFERS = [False, False, True, True, True]


@pytest.mark.parametrize("strategy,profile,sets,differs", [(*c[:3], d) for c, d in zip(PROFILE_CASES, PROFILE_DIFFERS)],
                         ids=PROFILE_IDS)
def test_profil_emulator_s_roll_adjust(_m1, monkeypatch, strategy, profile, sets, differs):
    # SVP (úloha 7 plánu zvyšku U5.2): so seansou cez roll čaká limitka na POC zo starého kontraktu, emulátor ju zruší
    # a engine ju na tom bare zahodí tiež; obchody `on` = `off`. Ranná seansa cez roll nič nečaká.
    _check_emulator_py(_m1, monkeypatch, strategy, profile, 5, sets, min_trades=1, differs=differs,
                       cancels=(sets is SVP_NOC) if strategy == "svp" else None)


# --------------------------------------------------------------------------- #
# Bod 4, tretia dávka: IVB, MAG7 a Silver Bullet
# --------------------------------------------------------------------------- #

IVB_SETS: dict = {}
IVB_PRICES = {"atr": lambda e: e.history.atr, "ib_ranges": lambda e: list(e.ib_ranges),
              "ib": lambda e: [x for x in (e.ib_high, e.ib_low) if abs(x) != float("inf")]}
IVB_RATIOS = {"rth_volumes": lambda e: list(e.rth_volumes), "ib_built": lambda e: float(e.ib_built)}
#: seansa NY do 23:00: roll (19:00 alebo 20:00 NY) leží v nej; bez snímky akcií (htf) sila nie je a čiara sily tiež
MAG7_SETS = {"sessEndH": 23, "sessEndM": 0}
MAG7_PRICES = {"atr": lambda e: e.history.atr, "ema": lambda e: e.ema.value,
               "ema_seed": lambda e: list(e.ema._seed._q), "ny_open": lambda e: e.ny_open, "pv": lambda e: e._pv,
               "vwap": lambda e: e.vwap}
MAG7_RATIOS = {"vol": lambda e: e._vol}
SB_SETS = {"fixedQty": True, "qty": 1.0}
#: okno Silver Bullet večer cez roll (19:45 až 22:00 NY): sweep a setup žijú na bare rollu
SB_EVENING = {**SB_SETS, "liqFromH": 17, "sbStartH": 19, "sbStartM": 45, "sbEndH": 22, "tpMode": "rr",
              "weekdaysOnly": False, "maxTradesPerDay": 5}
#: priemer IB beží cez dni: roll posunie pomer IB k priemeru, pri užšom pásme to zmení obchody
IVB_TIGHT = {"maxContractionRatio": 0.8, "maxTradesPerDay": 5}
SB_PRICES = {"atr": lambda e: e.history.atr, "levels": lambda e: [lv.price for lv in e.levels],
             "range": lambda e: [x for x in (e.range_hi, e.range_lo) if x is not None],
             "win": lambda e: [x for b in e._win for x in (b.open, b.high, b.low, b.close)],
             "struct": lambda e: [p for _t, p in (*e.struct_hi, *e.struct_lo)],
             "sweeps": lambda e: [x for _d, s in sorted(e.sweeps.items(), key=lambda kv: kv[0].value)
                                  for x in (s.extreme, *(() if s.mss_level is None else (s.mss_level,)))],
             "setup": lambda e: [] if e.setup is None else [e.setup.extreme, e.setup.top, e.setup.bottom]}
SB_RATIOS = {"levels": lambda e: float(len(e.levels)), "mss": lambda e: [float(s.mss) for s in e.sweeps.values()]}
LAST_CASES = [("ivb", IVB_SETS, IVB_PRICES, IVB_RATIOS), ("mag7", MAG7_SETS, MAG7_PRICES, MAG7_RATIOS),
              ("silverbullet", SB_SETS, SB_PRICES, SB_RATIOS), ("silverbullet", SB_EVENING, SB_PRICES, SB_RATIOS)]


@pytest.mark.parametrize("strategy,sets,prices,ratios", LAST_CASES,
                         ids=["ivb", "mag7", "silverbullet", "silverbullet-vecer"])
def test_posledna_davka_stav_po_rolle_ako_back_adjust(_m1, strategy, sets, prices, ratios):
    values, po_rolle = _check_state(_m1, strategy, "ZAKLAD_MNQ", 5, sets, prices, ratios)
    # MAG7 bez snímky akcií nevstúpi (sila nie je), test stavu porovná EMA, otvorenie NY a VWAP
    assert values > 100 and (po_rolle >= 1 or strategy == "mag7")


@pytest.mark.parametrize("strategy,sets,differs", [("ivb", IVB_SETS, False), ("ivb", IVB_TIGHT, True),
                                                   ("silverbullet", SB_SETS, False), ("silverbullet", SB_EVENING, True)],
                         ids=["ivb", "ivb-uzke", "silverbullet", "silverbullet-vecer"])
def test_posledna_davka_emulator_s_roll_adjust(_m1, monkeypatch, strategy, sets, differs):
    """Predvolené IVB a Silver Bullet dajú v okne testu `on` = `off`; užšie pásmo IB a okno Silver Bullet cez roll
    `on` ≠ `off`. MAG7 v emulátore potrebuje snímku akcií (htf), test ju nemá."""
    _check_emulator_py(_m1, monkeypatch, strategy, "ZAKLAD_MNQ", 5, sets, min_trades=3, differs=differs)


def test_mag7_roll_prenasobi_ciaru_sily():
    """Čiara sily potrebuje snímku akcií, ktorú test stavu nemá."""
    e = _engine("mag7", "ZAKLAD_MNQ", 5, MAG7_SETS)
    e.mag_line = 100.0
    e.roll(1.05)
    assert e.mag_line == pytest.approx(105.0)


def test_silverbullet_roll_prenasobi_sweep_a_setup():
    """Sweep a setup žijú len v okne Silver Bullet (predvolene 10:00 až 11:00 NY). Okno sa dá posunúť (`sbStartH`,
    `sbEndH`), `roll` ich preto násobí; MSS, časy a úroveň sweepu (nikto ju nečíta) nie."""
    from tradebot.strategies.silverbullet.engine import _Setup, _Sweep

    e = _engine("silverbullet", "ZAKLAD_MNQ", 5, SB_SETS)
    e.sweeps = {Direction.LONG: _Sweep(Direction.LONG, 100.0, 98.0, 7, 3, 102.0, True)}
    e.setup = _Setup(Direction.LONG, 98.0, 101.0, 100.0, 7, 3)
    e.roll(1.05)
    s, st = e.sweeps[Direction.LONG], e.setup
    assert [s.level, s.extreme, s.mss_level, st.extreme, st.top, st.bottom] == pytest.approx(
        [100.0, 102.9, 107.1, 102.9, 106.05, 105.0]) and s.mss and (s.extreme_ms, st.t0) == (7, 7)


def test_klzave_priemery_roll_prenasobi_okno_sucet_a_hodnotu():
    """SMA násobí okno aj súčet, EMA a RMA hodnotu aj rozbeh z SMA (`tradebot.core.ma`)."""
    from tradebot.core.ma import EMA, SMA

    sma = SMA(3)
    for v in (1.0, 2.0):
        sma.push(v)
    sma.roll(2.0)
    assert sma.push(6.0) == pytest.approx(4.0)
    ema = EMA(2)
    seeded = EMA(2)
    for v in (1.0, 3.0, 5.0):
        seeded.push(v)
    ema.push(1.0)
    ema.roll(2.0)
    seeded.roll(2.0)
    assert ema.push(6.0) == pytest.approx(4.0) and seeded.value == pytest.approx(2 * (2.0 + 2 / 3 * 3.0))


def test_nakedpoc_zona_z_tickov_na_bare_rollu_x_skok():
    """Perióda M15 skončí o 00:00 UTC s rollom: zóna z tickov starého kontraktu vznikne na bare rollu a × skok ako
    zóny, ktoré už sú. Ticky test nečíta, `_tick_poc` vráti pevný POC."""
    e = _engine("nakedpoc", "ZAKLAD_MNQ", 5, {**NP_SETS, "pocFromTicks": True})
    e._tick_poc = lambda key: (101.0, 100.0)
    t0 = _LAST_ROLL_MS - 10 * 60_000
    e.on_bar(Bar(t0, 100.0, 101.0, 99.0, 100.5, 5.0), None, MarketContext(in_trade_window=True))
    e.on_bar(Bar(t0 + 5 * 60_000, 100.5, 101.0, 100.0, 100.5, 5.0), None, MarketContext(in_trade_window=True))
    e.on_bar(Bar(_LAST_ROLL_MS, 111.0, 112.0, 110.0, 111.5, 5.0), None,   # mimo zóny: dotyk by ju zmazal
             MarketContext(in_trade_window=True, roll_jump=1.05))
    assert [(z.top, z.bottom) for z in e.zones] == [pytest.approx((106.05, 105.0))]


# --------------------------------------------------------------------------- #
# Úloha 7 plánu zvyšku U5.2: čakajúci vstup zo starého kontraktu zahodí engine sám (svp, nyva, EntryOrderEngine)
# --------------------------------------------------------------------------- #

#: skok, ktorý test vloží na bar, kde by čakajúca limitka zo starého kontraktu vyplnila dotykom; malý, aby stav
#: stratégie ostal v mierke radu (skok je len značka prvého baru nového kontraktu)
ROLL_MARK = 1.001
NYVA_RETEST = {**NYVA_SETS, "entryMode": "retest"}
#: vstupy IBS a pin baru sú market; `EntryOrderEngine` z nich robí limitky (vlastné limitky zón vypnuté)
MTK_ORDER = {**MTK_SETS, "useLimit": False, "entryOrderType": "limit", "limitOffsetPct": 50, "limitValidBars": 3}


def _layered(strategy: str, profile: str, tf: int, sets: dict):
    """Engine s obalmi vstupov v poradí `MCRunner` (C# `EntryLayers.Wrap` rovnako)."""
    from tradebot.core.entry_confirm import wrap_entry_confirm
    from tradebot.core.entry_filter import wrap_entry_filter
    from tradebot.core.entry_order import wrap_entry_order
    from tradebot.core.entry_sizing import wrap_entry_sizing

    e = _engine(strategy, profile, tf, sets)
    cfg = e.cfg
    return wrap_entry_sizing(wrap_entry_order(wrap_entry_confirm(wrap_entry_filter(e, cfg, tf), cfg), cfg), cfg)


def _py_layer(e, name: str):
    """Obal alebo engine stratégie (`name` = meno triedy) v reťazi Python obalov."""
    while type(e).__name__ != name:
        e = e.__dict__["engine"]
    return e


def _cs_layer(e, name: str):
    while e.GetType().Name != name:
        e = _cs(e, "Inner")
    return e


def _svp_pend(e):
    p = _py_layer(e, "SvpEngine")._pending
    return None if p is None else (p.order_id, p.price, p.long)


def _nyva_pend(e):
    p = _py_layer(e, "NyVaEngine").pending
    return None if p is None else (p[0], p[3], p[2])


def _order_pend(e):
    p = _py_layer(e, "EntryOrderEngine")._pending
    return None if p is None else (p[0], p[2], p[4] is Direction.LONG)


def _check_roll_drop(m1, strategy: str, profile: str, tf: int, sets: dict, pend, reason: str, count=None,
                     key: str = None, py_state=None, cs_state=None, n: int = 3) -> int:
    """Na bar, ktorý by čakajúcu limitku vyplnil dotykom, test vloží `roll_jump` (prvý bar nového kontraktu).

    - Engine limitku na tom bare zruší (CANCEL s dôvodom `reason`, ako pri nevyplnení), nečaká ďalej a obchod
      nezapočíta (`count`). Emulátor ju zrušil už pred plnením baru, engine tým zosúladí svoj stav.
    - Pri `key` beží bar po bare aj C# engine (`EngineHost`) s tým istým skokom: tie isté ordery (akcia, id) a ten istý
      stav (`py_state`, `cs_state`) na každom bare.
    - Bar bez skoku ide ako doteraz: pri `n` vložených skokoch test skontroluje aj kópiu enginu s `roll_jump` 1, ktorá
      limitku dotykom vyplní.

    Vráti počet vložených skokov."""
    import copy

    py = _layered(strategy, profile, tf, sets)
    host = None
    if key is not None:
        from tradebot.adapters.csharp import bridge
        from tradebot.core import load_profile

        from tester.native import instrument_json

        _c, inst = load_profile(profile, strategy=strategy)
        host = bridge._load_clr()(key, json.dumps(py.cfg.to_dict()), instrument_json(inst, None, None, None), tf)
    bars, _f, jumps = _bars(m1, tf)
    injected = 0
    for b, jump in zip(bars, jumps):
        p = pend(py)
        hit = p is not None and (b.low <= p[1] if p[2] else b.high >= p[1])
        mark = hit and jump == 1.0 and injected < n
        if mark:
            jump, injected = ROLL_MARK, injected + 1
            before = count(py) if count is not None else None
            plain = copy.deepcopy(py)
            o_plain = plain.on_bar(b, None, MarketContext(in_trade_window=True))
            assert pend(plain) is None, b.time   # vyplnená
            if count is not None:   # SVP pri vyplnení a zavretí v jednom bare pošle CANCEL tiež, rozhodne počet
                assert count(plain) == before + 1 or count(plain) <= 1, b.time   # pri novom dni od 1
            else:
                assert p[0] not in {x.order_id for x in o_plain.orders}, b.time
        o = py.on_bar(b, None, MarketContext(in_trade_window=True, roll_jump=jump))
        if mark:
            assert (pend(py) or (None,))[0] != p[0], b.time
            assert [x.reason for x in o.orders if x.order_id == p[0] and x.action.name == "CANCEL"] == [reason], b.time
            if count is not None:
                assert count(py) <= before, b.time
        if host is not None:
            r = json.loads(host.OnBar(b.time, b.open, b.high, b.low, b.close, b.volume, None, None, 0.0, 0.0, False,
                                      "", float(jump)))
            assert len(o.orders) == len(r.get("o", [])), b.time
            assert [(x.action.value, x.order_id) for x in o.orders] == [(x["a"], x["id"]) for x in r.get("o", [])], \
                b.time
            a, c = _flat(py_state(py)), _flat(cs_state(host.Engine))
            assert len(a) == len(c) and [x is None for x in a] == [x is None for x in c], (b.time, len(a), len(c))
            assert [x for x in a if x is not None] == \
                pytest.approx([x for x in c if x is not None], rel=1e-12, abs=1e-9), b.time
    return injected


def test_svp_zahodi_cakajucu_limitku_pri_rolle(_m1):
    """SVP nemá C# port: kontrola len Python predlohy. Dôvod CANCEL odlíši zrušenie od vyplnenia a zavretia v jednom
    bare (aj to pošle CANCEL)."""
    assert _check_roll_drop(_m1, "svp", "ZAKLAD_MNQ", 5, SVP_SETS, _svp_pend, "nevyplnené",
                            count=lambda e: _py_layer(e, "SvpEngine")._trades_today) >= 1


def _nyva_pend_py(e) -> list:
    inner = _py_layer(e, "NyVaEngine")
    p = inner.pending
    return _nyva_py(inner) + [inner.trades, [] if p is None else [p[1], p[3]]]


def _nyva_pend_cs(e) -> list:
    inner = _cs_layer(e, "NyVaEngine")
    pid = _cs(inner, "_pendingId")
    return _nyva_cs(inner) + [_cs(inner, "_trades"),
                              [] if pid is None else [_cs(inner, "_pendingAt"), _cs(inner, "_pendingEntry")]]


def test_nyva_zahodi_cakajucu_limitku_pri_rolle_python_a_csharp(_clr, _m1):
    assert _check_roll_drop(_m1, "nyvaes", "ZAKLAD_ES", 3, NYVA_RETEST, _nyva_pend, "retest nevyplnený",
                            count=lambda e: _py_layer(e, "NyVaEngine").trades, key="nyvaesnet",
                            py_state=_nyva_pend_py, cs_state=_nyva_pend_cs) >= 1


def _mtk_order_py(e) -> list:
    lay = _py_layer(e, "EntryOrderEngine")
    p = lay._pending
    return _mtk_py(_py_layer(e, "MtkZoneEngine")) + [[] if p is None else [p[1], p[2]]]


def _mtk_order_cs(e) -> list:
    lay = _cs_layer(e, "EntryOrderEngine")
    pid = _cs(lay, "_pendingId")
    return _mtk_cs(_cs_layer(e, "MtkZoneEngine")) + [[] if pid is None else [_cs(lay, "_pendingAt"),
                                                                             _cs(lay, "_pendingPrice")]]


def test_entry_order_zahodi_cakajucu_limitku_pri_rolle_python_a_csharp(_clr, _m1):
    """`EntryOrderEngine` (Python `entry_order.py`, C# `EntryLayers.cs`) nad MTK ZONE."""
    assert _check_roll_drop(_m1, "mtkzone", "ZAKLAD_MNQ", 3, MTK_ORDER, _order_pend, "limitka nevyplnená",
                            key="mtkzonenet", py_state=_mtk_order_py, cs_state=_mtk_order_cs) >= 1


#: retest z rangu 18:00–19:00 NY so vstupmi do 23:00 NY: limitka čaká cez roll o 00:00 UTC (20:00 NY)
NYVA_CEZ_ROLL = {**NYVA_RETEST, "rangeStartH": 18, "rangeStartM": 0, "rangeEndH": 19, "rangeEndM": 0, "entryEndH": 23,
                 "retestBars": 40}


@pytest.mark.parametrize("strategy,net,profile,tf,sets,cancels", [
    ("nyvaes", "nyvaesnet", "ZAKLAD_ES", 3, NYVA_RETEST, False),
    ("nyvaes", "nyvaesnet", "ZAKLAD_ES", 3, {**NYVA_LATE, "entryMode": "retest"}, False),
    ("nyvaes", "nyvaesnet", "ZAKLAD_ES", 3, NYVA_CEZ_ROLL, True),
    ("mtkzone", "mtkzonenet", "ZAKLAD_MNQ", 3, MTK_ORDER, False)],
    ids=["nyva_retest", "nyva_retest_range_cez_roll", "nyva_retest_limitka_cez_roll", "mtk_limit"])
def test_cakajuca_limitka_emulator_python_a_csharp(_clr, _m1, monkeypatch, strategy, net, profile, tf, sets, cancels):
    """Emulátor s limitkami retestu a `EntryOrderEngine`: Python a C# tie isté obchody.

    - `cancels=False`: v okne testu vstup cez roll nečaká, `roll_cancelled` je 0.
    - `cancels=True`: limitka retestu čaká cez roll. Emulátor ju zruší na začiatku baru rollu, pred plnením
      (`roll_cancelled > 0`), engine ju na tom bare zahodí tiež."""
    _check_emulator(_m1, monkeypatch, strategy, net, profile, tf, sets, min_trades=1, differs=None, cancels=cancels)


#: roll každý deň okna (skok 1,0005) k rollom `EMU_ROLLS`; rad posunutý o 15 h, aby limitka `EntryOrderEngine`
#: čakala cez roll o 00:00 UTC (na neposunutom rade v okne testu nečaká žiadna)
DAILY_ROLLS = [EMU_ROLLS[0]] + sorted(EMU_ROLLS[1:] + [{"date": f"2026-04-{d:02d}", "jump": 1.0005}
                                                       for d in range(17, 31) if d != 22], key=lambda r: r["date"])
MTK_ORDER_CEZ_ROLL = {**MTK_ORDER, "limitValidBars": 10}


def test_entry_order_limitka_cez_roll_emulator_python_a_csharp(_clr, _m1, monkeypatch):
    """`EntryOrderEngine` nad MTK ZONE: limitka čaká cez roll, emulátor ju zruší (`roll_cancelled > 0`, Python aj C#)
    a Python a C# dajú tie isté obchody. Skok v rade na bodoch rollov nie je, porovnanie Python s C# ho nepotrebuje."""
    import pandas as pd

    m1 = _m1.copy()
    m1["date"] = m1["date"] + pd.Timedelta(hours=15)
    on, cfg, inst, _log = _emu_python_profile(m1, "mtkzone", "ZAKLAD_MNQ", "on", monkeypatch, MTK_ORDER_CEZ_ROLL, 3,
                                              roll_list=DAILY_ROLLS)
    raw = _emu_csharp_key(m1, "mtkzonenet", cfg, inst, roll_points(DAILY_ROLLS), 3)
    assert on.roll_cancelled > 0 and raw["roll_cancelled"] == on.roll_cancelled
    assert len(on.trades) >= 10 and _trades_cs(raw) == _trades_py(on)
