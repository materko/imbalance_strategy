"""`PyMath.FormatG` v C# dáva to isté ako Python `f"{x:g}"`.

- Python zaokrúhľuje podľa presnej binárnej hodnoty double; C# číta hodnotu cez G17, ktorý je už zaokrúhlený.
- Keď G17 padne presne do polovice medzi 6 platnými ciframi (napríklad 14550.85), C# rozhodne podľa presnej hodnoty.
- Chybu našiel test parity sigma (dôvod „pásmo 14495.6–14550.9“ proti „…14550.8“), 17. 12. 2026.
"""

from __future__ import annotations

import random

import pytest


@pytest.fixture(scope="module")
def fmt():
    from tradebot.adapters.csharp import bridge

    try:
        bridge._load_clr()
    except bridge.BridgeError as exc:
        pytest.skip(f"pythonnet/CLR nie je k dispozícii: {exc}")
    from TradeBot.Core import PyMath

    return PyMath.FormatG


def _ties() -> list[float]:
    """Desatinné polovice so 7 platnými ciframi (posledná 5) v rôznych radoch — double leží nad aj pod nimi."""
    rnd = random.Random(7)
    out = []
    # rady -12 až 20: oba formáty (pevná čiarka aj exponent); pod 1e-12 BreakTie pretečie a ostáva staré správanie
    for scale in (10.0 ** s for s in range(-12, 21)):
        for _ in range(400):
            t = (rnd.randrange(100000, 1000000) * 10 + 5) * scale / 1e6
            out += [t, -t]
    return out


def test_polovice_ako_python(fmt):
    bad = [(x, f"{x:g}", fmt(x)) for x in _ties() if f"{x:g}" != fmt(x)]
    assert not bad, bad[:10]


def test_nahodne_hodnoty_ako_python(fmt):
    rnd = random.Random(11)
    xs = [rnd.uniform(-1, 1) * 10 ** rnd.randint(-8, 12) for _ in range(5000)]
    xs += [0.0, -0.0, 1.0, 0.5, 2.5, 1e-5, 123456.5, 1234565.0, 999999.5, 9.999995, float("inf"), float("-inf")]
    xs += [14550.85, 14495.65, 2.675, 1.0000005]
    bad = [(x, f"{x:g}", fmt(x)) for x in xs if f"{x:g}" != fmt(x)]
    assert not bad, bad[:10]
