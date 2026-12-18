"""`PyMath.FormatG` v C# dáva to isté ako Python `f"{x:g}"`.

- Python zaokrúhľuje podľa presnej binárnej hodnoty double; C# číta hodnotu cez G17, ktorý je už zaokrúhlený.
- Keď G17 padne presne do polovice medzi 6 platnými ciframi (napríklad 14550.85), C# rozhodne podľa presnej hodnoty.
- Chybu našiel test parity sigma (dôvod „pásmo 14495.6–14550.9“ proti „…14550.8“), 17. 12. 2026.
- Od 18. 12. 2026 C# počíta v celých číslach bez obmedzenia veľkosti, takže sedí pre všetky konečné double.
- Test preto kryje polovice a náhodné hodnoty od 1e-320 po 1e308, subnormálne čísla, ±0, inf a nan.
"""

from __future__ import annotations

import math
import random
import struct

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
    # rady -12 až 20: oba formáty (pevná čiarka aj exponent)
    for scale in (10.0 ** s for s in range(-12, 21)):
        for _ in range(400):
            t = (rnd.randrange(100000, 1000000) * 10 + 5) * scale / 1e6
            out += [t, -t]
    # všetky rady double: najbližší double k desatinnej polovici a jeho susedia
    for exp in range(-329, 303):
        for _ in range(20):
            t = float(f"{rnd.randrange(100000, 1000000)}5e{exp}")
            if t == 0.0 or math.isinf(t):
                continue
            out += [t, -t, math.nextafter(t, 0.0), math.nextafter(t, math.inf)]
    return out


def _from_bits(bits: int) -> float:
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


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


def test_cely_rozsah_ako_python(fmt):
    rnd = random.Random(13)
    xs = [rnd.uniform(-1, 1) * 10.0 ** rnd.randint(-307, 308) for _ in range(5000)]
    xs += [rnd.uniform(1, 10) * 1e-320 * 10.0 ** rnd.randint(0, 12) for _ in range(1000)]
    # náhodné bity: všetky exponenty aj subnormálne (exponent 0) s oboma znamienkami
    xs += [_from_bits(rnd.getrandbits(64)) for _ in range(5000)]
    xs += [_from_bits(rnd.getrandbits(52) | (rnd.getrandbits(1) << 63)) for _ in range(2000)]
    # mocniny 10 a ich susedia: hranica radu a prechod medzi pevnou čiarkou a exponentom
    for k in range(-323, 309):
        t = float(f"1e{k}")
        xs += [t, math.nextafter(t, 0.0), math.nextafter(t, math.inf)]
        xs += [float(f"9.999995e{k}"), float(f"9.999985e{k}")]
    xs += [5e-324, -5e-324, 2.2250738585072014e-308, 2.225073858507201e-308, 1.7976931348623157e308,
           -1.7976931348623157e308, 1e29, 5.9e28, 1e-28, 1e-13, 0.0, -0.0,
           float("inf"), float("-inf"), float("nan"), -float("nan")]
    xs = [x for x in xs if not math.isinf(x) or x in (math.inf, -math.inf)]
    bad = [(x, f"{x:g}", fmt(x)) for x in xs if f"{x:g}" != fmt(x)]
    assert not bad, bad[:10]
