"""Pozícia držaná cez roll pri back-adjuste (úloha 8 plánu zvyšku U5.2, rozhodnutie (b) 16. 12. 2026).

- Naživo pozícia ostáva na starom kontrakte (`OldContractCheck`), skok rollu v PnL nemá.
- Emulátor na prvom bare nového kontraktu prenásobí SL a TP otvorenej pozície skokom. Runner prenásobí plán pozície.
- Obchod drží časy vstupu a výstupu; výstup, max/min a posledný stop zapíše v mierke starého kontraktu (cena / skok).
- Súhrn počíta také obchody (`roll_held`); pri `off` ostáva výsledok ako pred úlohou 8.
- Python a C# emulátor dávajú tie isté obchody a ten istý počet `roll_held` (fill v1 aj v2, trailing cez roll).
- Obchod cez dva rolly má súčin skokov; obyčajný trailing runner prenásobí, potomka zapíše do logu.
- Stratégia s `roll_adjusted` nesmie použiť potomka `TrailingPlan` (test registry).
"""

from __future__ import annotations

from dataclasses import replace

import pandas as pd
import pytest

from tester.tests.test_rolls_jump import (EMU_ROLLS, EMU_SETS, _clr, _emu_csharp_key, _emu_python_profile, _m1,
                                          _ms, _trades_cs, _trades_py)
from tester.tests.test_rolls_strategies import MTK_SETS
from tradebot.core.rolls import roll_points

__all__ = ["_clr", "_m1"]   # fixtures z test_rolls_jump

ROLL = _ms("2026-04-22")   # roll so skokom 1,05: surový rad stúpne o 5 % (nový ≈ starý × 1,05)
JUMP = 1.05
TF = 3


H = 3_600_000


def _emu_s_poziciou_cez_roll(m1, monkeypatch, roll_adjust: str, fill=None, *, from_ms: int = _ms("2026-04-21"),
                             send_from: int = ROLL - 6 * H, send_to: int = ROLL, close_at: int | None = ROLL + 6 * H,
                             stop_pct: float = 0.03, tp_pct: float = 0.10, trailing=None):
    """Runner ORB bez vlastných vstupov: short market v okne `[send_from, send_to)` so SL `stop_pct` nad trhom
    (predvolene 3 %, skok 5 % by ho zasiahol), TP `tp_pct` pod trhom a voliteľným `trailing`; pozíciu zavrie
    `close_session` v `close_at` (None = nezavrie)."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import LiveOrder, MCRunner
    from tradebot.core import load_profile
    from tradebot.core.risk import TradePlan
    from tradebot.core.types import INSTRUMENTS, Direction
    from tradebot.strategies import get_spec
    import tradebot.core.rolls as rolls

    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: EMU_ROLLS)
    original = MCRunner.on_bar
    state: dict = {}

    def spy(self, bar, **kw):
        send = kw.get("position_size", 0.0) == 0.0 and "sent" not in state and send_from <= bar.time < send_to
        if send:
            p = bar.close
            state["sent"] = bar.time
            state["plan"] = TradePlan(direction=Direction.SHORT, entry=p, stop_loss=round(p * (1 + stop_pct), 1),
                                      take_profit=round(p * (1 - tp_pct), 1), qty=1.0,
                                      sl_distance=round(p * stop_pct, 1), trailing=trailing)
            self._live["held"] = LiveOrder("held", 0, Direction.SHORT, state["plan"], market=True)
        out = original(self, bar, **kw)
        out.entries = [o for o in out.entries if o.order_id == "held"]
        if out.exit_stop is not None and bar.time < ROLL:
            state["stop_before"] = out.exit_stop               # posledný stop na starom kontrakte
        out.close_session = close_at is not None and bar.time >= close_at and "closed" not in state
        if out.close_session and kw.get("position_size", 0.0) != 0.0:
            state["closed"] = bar
        return out

    monkeypatch.setattr(MCRunner, "on_bar", spy)
    cfg, _ = load_profile("nas100_dukascopy_3m", strategy="orb", engine="multicharts")
    cfg = type(cfg).from_dict({**cfg.to_dict(), **EMU_SETS})
    short = m1[m1["date"] < pd.Timestamp("2026-04-24", tz="UTC")]
    log: list[str] = []
    res, _r = emulate(cfg, INSTRUMENTS["nas100_dukascopy"], short, TF, from_ms=from_ms,
                      to_ms=_ms("2026-04-24"), spec=replace(get_spec("orb"), roll_adjusted=True), blocked=[],
                      roll_adjust=roll_adjust, log=log.append, fill=fill)
    return res, state, log


def test_vystup_v_mierke_stareho_kontraktu(_m1, monkeypatch):
    """Pozícia cez roll: výstup = cena nového kontraktu / skok, PnL bez skoku, `roll_held` = 1."""
    from tradebot.adapters.multicharts.emulator import summarize

    on, state, log = _emu_s_poziciou_cez_roll(_m1, monkeypatch, "on")
    [t] = [t for t in on.trades if t.order_id == "held"]
    bar = state["closed"]
    assert t.open_ms < ROLL < t.close_ms and t.reason == "session_end"
    assert t.roll_scale == JUMP and t.rolls_crossed == 1 and on.roll_held == 1
    assert t.exit == bar.close / JUMP                          # close baru je na novom kontrakte
    assert t.stop_last == pytest.approx(state["plan"].stop_loss, rel=1e-12)   # runner prenásobil plán pozície
    assert t.max_price < state["plan"].stop_loss and t.min_price > state["plan"].take_profit
    assert abs(t.points) < 0.01 * t.entry                      # skok 5 % v PnL nie je
    assert any("obchodov drzanych cez roll 1" in s for s in log)
    summary, _series = summarize([], 10_000.0, on)
    assert summary["roll_held"] == 1


def test_skok_na_bare_rollu_nezasiahne_stop(_m1, monkeypatch):
    """Stop 3 % nad trhom: pri `on` ho skok 5 % na bare rollu nezasiahne; pri `off` ostáva dnešné správanie — surový
    rad prejde stop v mierke starého kontraktu a obchod sa zavrie na bare rollu."""
    on, _state, _log = _emu_s_poziciou_cez_roll(_m1, monkeypatch, "on")
    [t_on] = [t for t in on.trades if t.order_id == "held"]
    assert t_on.close_ms >= ROLL + TF * 60_000 and t_on.reason == "session_end"
    off, state, _log = _emu_s_poziciou_cez_roll(_m1, monkeypatch, "off")
    [t_off] = [t for t in off.trades if t.order_id == "held"]
    assert ROLL <= t_off.close_ms < ROLL + TF * 60_000 and t_off.reason == "stop_loss"
    assert t_off.exit >= state["plan"].stop_loss and t_off.roll_scale == 1.0 and off.roll_held == 0


def test_fill_v2_vystup_a_poplatok_v_mierke_stareho(_m1, monkeypatch):
    """fill v2: výstup so sklzom / skok a poplatok výstupu z výstupu v mierke starého kontraktu."""
    from tradebot.core.fill import model_for

    fill = model_for("mnq_databento")
    on, state, _log = _emu_s_poziciou_cez_roll(_m1, monkeypatch, "on", fill=fill)
    [t] = [t for t in on.trades if t.order_id == "held"]
    bar = state["closed"]
    assert t.reason == "session_end" and on.roll_held == 1
    assert t.exit == fill.market(bar.time + TF * 60_000 - 60_000, bar.close, buy=True) / JUMP
    assert t.fee_close == fill.side_fee(t.exit, maker=False)


def test_obchod_cez_dva_rolly(_m1, monkeypatch):
    """Pozícia od 15. 4. do 22. 4. prejde rollmi 16. 4. (skok 0,96) a 22. 4. (1,05): výstup = close / súčin skokov."""
    on, state, _log = _emu_s_poziciou_cez_roll(_m1, monkeypatch, "on", from_ms=_ms("2026-04-15"),
                                               send_from=_ms("2026-04-15T12:00:00"), send_to=_ms("2026-04-16"),
                                               stop_pct=0.10, tp_pct=0.30)
    [t] = [t for t in on.trades if t.order_id == "held"]
    assert t.open_ms < _ms("2026-04-16") and ROLL < t.close_ms and t.reason == "session_end"
    assert t.rolls_crossed == 2 and t.roll_scale == pytest.approx(0.96 * 1.05, rel=1e-15) and on.roll_held == 1
    assert t.exit == state["closed"].close / t.roll_scale
    assert t.stop_last == pytest.approx(state["plan"].stop_loss, rel=1e-12)


def test_trailing_aktivny_pred_rollom(_m1, monkeypatch):
    """Obyčajný `TrailingPlan` sa aktivuje pred rollom: runner prenásobí vzdialenosti aj extrém, skok trailing
    nezasiahne; výstup `trailing_stop` po rolle s posledným stopom v mierke starého kontraktu."""
    from tradebot.core.risk import TrailingPlan

    trail = TrailingPlan(activation_price_distance=25.0, offset_price_distance=400.0, activation_ticks=250.0,
                         offset_ticks=4000.0)
    on, state, _log = _emu_s_poziciou_cez_roll(_m1, monkeypatch, "on", send_from=ROLL - 3 * H, close_at=None,
                                               stop_pct=0.03, tp_pct=0.30, trailing=trail)
    [t] = [t for t in on.trades if t.order_id == "held"]
    assert t.open_ms < ROLL and t.close_ms >= ROLL + TF * 60_000 and t.reason == "trailing_stop"
    assert t.rolls_crossed == 1 and on.roll_held == 1
    assert state["stop_before"] < state["plan"].stop_loss              # trailing je aktívny už pred rollom
    assert t.stop_last <= state["stop_before"] * (1 + 1e-12)            # short: po rolle nanajvýš nižšie, stará mierka
    assert t.stop_last <= t.exit <= t.stop_last + 30.0                 # výstup na stope (gap ≤ 25 bodov), stará mierka
    assert t.stop_last == pytest.approx(t.min_price + 400.0, abs=60.0)  # odstup od extrému v starej mierke


def test_runner_zapise_potomka_trailingu_pri_rolle():
    """Potomok `TrailingPlan` runner pri rolle nenásobí a zapíše to do `roll_notes` (emulátor ich dá do logu)."""
    from dataclasses import dataclass

    from tradebot.adapters.multicharts.runner import MCRunner
    from tradebot.core.risk import TradePlan, TrailingPlan
    from tradebot.core.types import Direction

    @dataclass(frozen=True, slots=True)
    class Vlastny(TrailingPlan):
        pass

    r = MCRunner.__new__(MCRunner)
    r.roll_notes, r._open_id, r._open_extreme = [], "x", 100.0
    plain = TrailingPlan(activation_price_distance=1.0, offset_price_distance=2.0, activation_ticks=4.0,
                         offset_ticks=8.0)
    r._open_plan = TradePlan(direction=Direction.LONG, entry=100.0, stop_loss=90.0, take_profit=120.0, qty=1.0,
                             sl_distance=10.0, trailing=plain)
    r._roll_open_plan(1.05)
    assert r._open_plan.trailing.offset_price_distance == 2.0 * 1.05 and not r.roll_notes
    assert r._open_plan.stop_loss == 90.0 * 1.05 and r._open_extreme == 100.0 * 1.05
    vl = Vlastny(activation_price_distance=1.0, offset_price_distance=2.0, activation_ticks=4.0, offset_ticks=8.0)
    r._open_plan = replace(r._open_plan, trailing=vl)
    r._roll_open_plan(1.05)
    assert r._open_plan.trailing is vl and len(r.roll_notes) == 1 and "Vlastny" in r.roll_notes[0]


def test_strategia_s_roll_adjusted_nema_potomka_trailingu():
    """Runner pri rolle násobí len obyčajný `TrailingPlan`: stratégia s `roll_adjusted` (Python ani C# port v jej
    adresári) nesmie použiť jeho potomka. Dnes ho majú aoscandle, divergence, nyrange, scalp3ma, vwapop a vwaporb."""
    import re
    from pathlib import Path

    import tradebot.strategies as reg

    root = Path(reg.__file__).parent
    files = {p: p.read_text(encoding="utf-8") for p in [*root.rglob("*.py"), *root.rglob("*.cs")]}
    names, base = set(), {"TrailingPlan"}
    while base:   # potomkovia aj potomkovia potomkov
        alt = "|".join(sorted(base))
        found = {m for text in files.values()
                 for m in re.findall(rf"class\s+(\w+)\s*(?:\(\s*(?:[\w.]+\.)?(?:{alt})\s*\)|:\s*(?:{alt})\b)", text)}
        base = found - names - {"TrailingPlan"}
        names |= base
    assert {"CandleTrailing", "TwoStageTrailing", "MaStopTrailing", "BreakEven", "_BreakevenPlan",
            "VwapTrailing"} <= names
    bad = {}
    for key, spec in reg.STRATEGIES.items():
        if not spec.roll_adjusted:
            continue
        text = "\n".join(t for p, t in files.items() if (root / key) in p.parents)
        used = sorted(n for n in names if re.search(rf"\b{n}\b", text))
        if used:
            bad[key] = used
    assert not bad


#: denné rolly s malým skokom: ORB s trailingom drží pozíciu cez polnoc UTC (C# parita trailingu cez roll)
DAILY_ROLLS = [{"date": "2026-03-01"}] + [{"date": f"2026-04-{d:02d}", "jump": (1.006 if d % 2 else 0.995)}
                                          for d in range(10, 30)]
ORB_TRAIL = {**EMU_SETS, "closeAtSessionEnd": False, "enableTrailing": True, "trailActivationR": 1.0,
             "trailOffsetR": 4.0, "rrRatio": 10.0}


def test_python_a_csharp_trailing_cez_roll(_clr, monkeypatch):
    """`orb` (Python, `roll_adjusted` zapnutý v teste) a `orbnet` (natívny C# emulátor) s trailingom a dennými rollmi:
    tie isté obchody, `roll_held` a posledný stop; aspoň jeden `trailing_stop` cez roll."""
    import numpy as np

    from tester.tests.test_csharp_parity import _random_walk
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.core import load_profile
    from tradebot.core.rolls import adjust_factors
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import get_spec
    import tradebot.core.rolls as rolls

    m1 = _random_walk(35 * 1440)
    t = m1["date"].astype("datetime64[ns, UTC]").astype("int64").to_numpy() // 1_000_000
    f = adjust_factors(t, roll_points(DAILY_ROLLS))
    for col in ("open", "high", "low", "close"):
        m1[col] = m1[col].to_numpy(np.float64) / f
    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: DAILY_ROLLS)
    cfg, _ = load_profile("nas100_dukascopy_3m", strategy="orb", engine="multicharts")
    cfg = type(cfg).from_dict({**cfg.to_dict(), **ORB_TRAIL})
    inst = INSTRUMENTS["nas100_dukascopy"]
    a, b = _ms("2026-04-12"), _ms("2026-05-01")
    on, _r = emulate(cfg, inst, m1, TF, from_ms=a, to_ms=b, spec=replace(get_spec("orb"), roll_adjusted=True),
                     blocked=[], roll_adjust="on")
    assert [(x.rolls_crossed, x.reason) for x in on.trades if x.rolls_crossed] == [(1, "trailing_stop")]

    from System import Array, Double, Int64
    from TradeBot.Backtest import Candles, NativeBacktest
    import json

    from tester.native import instrument_json

    c = Candles()
    c.Time = Array[Int64](t.tolist())
    for name in ("open", "high", "low", "close", "volume"):
        setattr(c, name.capitalize(), Array[Double](m1[name].astype(float).tolist()))
    raw = json.loads(NativeBacktest.ToJson(NativeBacktest.Run(
        "orbnet", json.dumps(cfg.to_dict()), instrument_json(inst, None, None, roll_points(DAILY_ROLLS)), c, TF, a, b,
        0.0)))
    assert _trades_cs(raw) == _trades_py(on) and raw["roll_held"] == on.roll_held == 1
    assert [x["stop_last"] for x in raw["trades"]] == [x.stop_last for x in on.trades]
    assert [(x["max_price"], x["min_price"]) for x in raw["trades"]] == [(x.max_price, x.min_price) for x in on.trades]


#: MTK ZONE s ďalekým SL a TP: pozícia drží cez roll 22. 4.
MTK_HELD = {**MTK_SETS, "slBufTicks": 200, "rrRatio": 20.0}


@pytest.mark.parametrize("mode", ["v1", "v2"])
def test_python_a_csharp_rovnake_obchody_cez_roll(_clr, _m1, monkeypatch, mode):
    """`mtkzone` (Python) a `mtkzonenet` (natívny C# emulátor): tie isté obchody aj `roll_held` pri `on` aj `off`."""
    from tradebot.core.entry_sizing import test_risk_config
    from tradebot.core.fill import model_for

    fill = model_for("mnq_databento", mode)
    on, cfg, inst, _log = _emu_python_profile(_m1, "mtkzone", "ZAKLAD_MNQ", "on", monkeypatch, MTK_HELD, TF,
                                              fill=fill)
    off, _c, _i, _l = _emu_python_profile(_m1, "mtkzone", "ZAKLAD_MNQ", "off", monkeypatch, MTK_HELD, TF, fill=fill)
    assert on.roll_held >= 1 and off.roll_held == 0
    cfg = test_risk_config(cfg) if fill is not None else cfg   # riziko obchodu pri fill v2 ako `emulate` a `NativeRunner`
    raw_on = _emu_csharp_key(_m1, "mtkzonenet", cfg, inst, roll_points(EMU_ROLLS), TF, fill=fill)
    raw_off = _emu_csharp_key(_m1, "mtkzonenet", cfg, inst, None, TF, fill=fill)
    assert _trades_cs(raw_on) == _trades_py(on) and raw_on["roll_held"] == on.roll_held
    assert _trades_cs(raw_off) == _trades_py(off) and raw_off["roll_held"] == 0
    held = [t for t in on.trades if t.roll_scale != 1.0]
    cs = {t["order_id"]: t for t in raw_on["trades"]}
    for t in held:
        assert cs[t.order_id]["fee_close" if fill else "exit"] == (t.fee_close if fill else t.exit)
        assert cs[t.order_id]["max_price"] == t.max_price and cs[t.order_id]["min_price"] == t.min_price
        assert cs[t.order_id]["stop_last"] == t.stop_last
