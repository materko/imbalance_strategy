"""Krok 1 smernice s back-adjustom futures (`--roll-adjust on`, U5.2 plán zvyšku, úloha 2).

- Utnutie dát (`tester.lookahead.cut_test`) utína aj na prvom bare nového kontraktu a utnutý beh dá to isté ako plný.
- Utnutie s `off` alebo pri stratégii bez `roll_adjusted` na bare rollu neutína a engine skok nedostane.
- Testy sledujú `roll_jump`, ktorý engine naozaj dostal, aby zlyhali, keď sa režim nedostane do behu.
- Parita C# s predlohou (`tester.compare.csharp_parity.compare_frames`) s `on`: predhistória v mierke kontraktu
  prvého baru, `roll_jump` na bare rollu, zhoda bar po bare.
- Rad je syntetický surový front-month so skokom pri rolloch `test_rolls_jump.EMU_ROLLS`.
"""

from __future__ import annotations

import pytest

from tester.tests import test_rolls_jump as _rj
from tester.tests.test_rolls_jump import EMU_ROLLS, _ms
from tester.tests.test_rolls_strategies import GAP_SETS, TKS_SETS
from tradebot.core.rolls import roll_points

#: od 10. 4.: roll 5. 4. je v predhistórii, rolly 16. 4. a 22. 4. sú v okne
FROM, TO = _ms("2026-04-10"), _ms("2026-05-01")


@pytest.fixture(scope="module")
def _m1():
    return _rj._m1.__wrapped__()


@pytest.fixture(scope="module")
def _clr():
    from tradebot.adapters.csharp import bridge, build

    try:
        build.ensure_built()
        bridge._load_clr()
    except (bridge.BridgeError, build.BuildError) as exc:
        pytest.skip(f"C# jadro alebo pythonnet nie je k dispozícii: {exc}")


def _roll_bars(tf: int) -> list[int]:
    """Prvý bar nového kontraktu každého rollu v okne (bar, ktorý dostane `roll_jump`)."""
    step = tf * 60_000
    return [(s // step) * step for s, _j in roll_points(EMU_ROLLS) if FROM < s < TO]


def _cut(m1, monkeypatch, key: str, base: str, tf: int, sets: dict, roll_adjust: str, roll_adjusted: bool = True):
    from dataclasses import replace

    import tradebot.adapters.multicharts.emulator as emu
    import tradebot.core.rolls as rolls
    from tester.lookahead import _iso, cut_test
    from tradebot.core import load_profile
    from tradebot.strategies import get_spec

    monkeypatch.setattr(rolls, "load_rolls", lambda _inst: EMU_ROLLS)
    jumps: list[list[float]] = []      # roll_jump != 1.0, ktoré engine naozaj dostal v každom behu
    original_emulate, original_kw = emu.emulate, emu._jump

    def emulate(*a, **k):
        jumps.append([])
        return original_emulate(*a, **k)

    def roll_kw(*a, **k):
        kw = original_kw(*a, **k)
        if kw.get("roll_jump", 1.0) != 1.0:
            jumps[-1].append(kw["roll_jump"])
        return kw

    monkeypatch.setattr(emu, "emulate", emulate)
    monkeypatch.setattr(emu, "_jump", roll_kw)
    cfg, inst = load_profile("ZAKLAD_MNQ", strategy=base, engine="multicharts")
    cfg = type(cfg).from_dict({**cfg.to_dict(), **sets})
    rep = cut_test(cfg, inst, m1, tf, FROM, TO, spec=replace(get_spec(key), roll_adjusted=roll_adjusted),
                   signal_cuts=2, random_cuts=1, roll_adjust=roll_adjust)
    return rep, [_iso(t) for t in _roll_bars(tf)], jumps


@pytest.mark.parametrize("key,base,tf,sets", [("tks", "tks", 3, TKS_SETS), ("tksnet", "tks", 3, TKS_SETS),
                                              ("gap", "gap", 5, GAP_SETS)], ids=["tks", "tksnet", "gap"])
def test_utnutie_na_bare_rollu(request, _m1, monkeypatch, key, base, tf, sets):
    if key.endswith("net"):
        request.getfixturevalue("_clr")
    rep, rolls_iso, jumps = _cut(_m1, monkeypatch, key, base, tf, sets, "on")
    assert rep.roll_bars == len(rolls_iso) == 2 and rep.roll_adjust == "on"
    assert set(rolls_iso) <= set(rep.cuts), (rolls_iso, rep.cuts)
    assert rep.ok, rep.diffs
    # engine naozaj dostal skok: plný beh oba rolly okna (dlhá predhistória tks má aj roll 5. 4.), beh utnutý
    # na prvom bare rollu skončí jeho skokom
    assert jumps[0][-2:] == pytest.approx([0.96, 1.05]) and len(jumps[0]) <= 3
    assert any(j and j[-1] == pytest.approx(0.96) for j in jumps[1:]), jumps


@pytest.mark.parametrize("mode,flag", [("off", True), ("on", False)], ids=["off", "bez_priznaku"])
def test_utnutie_bez_back_adjustu_na_bare_rollu_neutina(_m1, monkeypatch, mode, flag):
    rep, rolls_iso, jumps = _cut(_m1, monkeypatch, "gap", "gap", 5, GAP_SETS, mode, roll_adjusted=flag)
    assert rep.roll_bars == 0 and rep.roll_adjust == "off" and not set(rolls_iso) & set(rep.cuts) and rep.ok
    assert not any(jumps)


def test_parita_csharp_s_roll_adjust(_clr, _m1, monkeypatch):
    from tester.compare import csharp_parity
    from tester.tests.test_csharp_parity import _with_ts
    from tradebot.adapters.freqtrade.runner import EngineRunner
    from tradebot.core.candles import resample_ohlcv, timeframe_minutes

    got: dict[str, list[float]] = {}        # roll_jump != 1.0, ktorý dostala každá strana
    scaled: list[int] = []
    original_process, original_scale = EngineRunner.process, csharp_parity.rolls.scale_to

    def process(self, bar, htf=None, roll_jump=1.0):
        if roll_jump != 1.0:
            got.setdefault(type(self.engine).__module__, []).append(roll_jump)
        return original_process(self, bar, htf, roll_jump)

    def scale_to(df, points, at_ms):
        scaled.append(at_ms)
        return original_scale(df, points, at_ms)

    monkeypatch.setattr(EngineRunner, "process", process)
    monkeypatch.setattr(csharp_parity.rolls, "scale_to", scale_to)

    frames = {m: _with_ts(_m1 if m == 1 else resample_ohlcv(_m1, m)) for m in (1, 3)}

    def htf(tf: str):
        m = timeframe_minutes(tf)
        return frames.get(m) if m in frames else _with_ts(resample_ohlcv(_m1, m))

    def run(mode: str) -> dict:
        return csharp_parity.compare_frames("tks", "tksnet", "ZAKLAD_MNQ", frames[3], htf, 3, "2026-04-10", None,
                                            TKS_SETS, 10, roll_adjust=mode, roll_points=roll_points(EMU_ROLLS))

    on = run("on")
    # obe strany dostali oba skoky a predhistóriu v mierke kontraktu prvého baru
    assert len(got) == 2 and all(v == pytest.approx([0.96, 1.05]) for v in got.values()), got
    assert len(scaled) == 2 and len(set(scaled)) == 1
    got.clear()
    off = run("off")
    assert not got
    assert on["mismatches"] == [], on["mismatches"][:3]
    assert off["mismatches"] == [], off["mismatches"][:3]
    assert on["counts"]["roll_bars"] == 2 and off["counts"]["roll_bars"] == 0
    assert on["counts"]["entries"] > 0 and on["seeded"]["tks"] == on["seeded"]["tksnet"]
