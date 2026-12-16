"""Počítadlo vstupov vynechaných stropom straty (`skipped_risk`, úloha 6 plánu zvyšku U5.2, krok 1).

- `EntrySizingEngine` vynechá vstup, keď by strata na stope aj pri 1 kontrakte prekročila riziko, a započíta ho:
  `skipped_risk_orders` = ordery, `skipped_risk` = signály (súvislý rad barov s vynechaným vstupom; sigma pošle nové
  id každý bar mimo pásma).
- Python emulátor, natívny C# emulátor aj Python emulátor s C# enginom cez most dajú tie isté počty a obchody.
- Predhistória grafu sa nepočíta (počet za celý beh obalu je väčší než počet okna); aj kópia `…eod` počíta.
- Súhrn behu (`summarize`, `native.summary_of`) nesie kľúče len pri počte > 0; pri 0 sa súhrn nemení.
"""

from __future__ import annotations

import json

import pandas as pd
import pytest

from tester.tests.test_rolls_jump import EMU_SETS, _trades_cs, _trades_py

_FROM = int(pd.Timestamp("2026-03-30", tz="UTC").timestamp() * 1000)
_TO = int(pd.Timestamp("2026-04-06", tz="UTC").timestamp() * 1000)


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
    from tester.tests.test_csharp_parity import _random_walk

    return _random_walk(10 * 1440)


#: sigma s 2-dňovou históriou pásma, počet z rizika; okno od 17:00 UTC (počas RTH), predhistória 300 barov 5m
#: má vynechané vstupy z predošlého dňa
_SIGMA = {"riskDollar": 1.0, "fixedQty": False, "nSigmaDays": 2}
_SIGMA_FROM = int(pd.Timestamp("2026-04-01T17:00", tz="UTC").timestamp() * 1000)


def _cfg(risk: float):
    from tradebot.core import load_profile

    cfg, _ = load_profile("nas100_dukascopy_3m", strategy="orb", engine="multicharts")
    return type(cfg).from_dict({**cfg.to_dict(), **EMU_SETS, "riskDollar": risk})


def _zaklad(strategy: str, sets: dict):
    """Config a inštrument zo `ZAKLAD_MNQ.json` stratégie s `sets`."""
    from tradebot.core import load_profile
    from tradebot.core.paths import REPO

    path = REPO / "tradebot" / "strategies" / strategy / "configs" / "ZAKLAD_MNQ.json"
    cfg, inst = load_profile(path, strategy=strategy, engine="multicharts")
    return type(cfg).from_dict({**cfg.to_dict(), **sets}), inst


def _python(m1, cfg, strategy: str = "orb", inst=None, tf: int = 3, from_ms: int = _FROM):
    """Python emulátor; pri C# kľúči ide engine cez most. Vráti (výsledok, runner)."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import get_spec

    return emulate(cfg, inst or INSTRUMENTS["nas100_dukascopy"], m1, tf, from_ms=from_ms, to_ms=_TO,
                   spec=get_spec(strategy), blocked=[], roll_adjust="off")


def _csharp(m1, cfg, key: str = "orbnet", inst=None, tf: int = 3, from_ms: int = _FROM) -> dict:
    from System import Array, Double, Int64
    from TradeBot.Backtest import Candles, NativeBacktest

    from tester.native import instrument_json
    from tradebot.core.types import INSTRUMENTS

    c = Candles()
    c.Time = Array[Int64]((m1["date"].astype("datetime64[ns, UTC]").astype("int64") // 1_000_000).tolist())
    for name in ("open", "high", "low", "close", "volume"):
        setattr(c, name.capitalize(), Array[Double](m1[name].astype(float).tolist()))
    r = NativeBacktest.Run(key, json.dumps(cfg.to_dict()), instrument_json(inst or INSTRUMENTS["nas100_dukascopy"]),
                           c, tf, from_ms, _TO, 0.0)
    return json.loads(NativeBacktest.ToJson(r))


def _counts(res) -> tuple[int, int]:
    return res.skipped_risk, res.skipped_risk_orders


@pytest.mark.parametrize("risk, trades", [(1.0, False), (100.0, True), (1000.0, None)],
                         ids=["vsetky_nad_riziko", "cast_nad_riziko", "ziadny_nad_riziko"])
def test_skipped_risk_python_a_csharp(_clr, _m1, risk, trades):
    """ORB na náhodnej prechádzke: riziko 1 $ vynechá každý vstup (0 obchodov), 100 $ časť, 1000 $ žiadny."""
    cfg = _cfg(risk)
    py, _r = _python(_m1, cfg)
    cs = _csharp(_m1, cfg)
    assert _trades_cs(cs) == _trades_py(py)
    assert (cs["skipped_risk"], cs["skipped_risk_orders"]) == _counts(py)
    if trades is None:
        assert _counts(py) == (0, 0) and py.trades
    else:
        assert 0 < py.skipped_risk <= py.skipped_risk_orders and bool(py.trades) == trades
    assert ("vynechanych signalov nad riziko" in cs["log"]) == (py.skipped_risk > 0)


def test_skipped_risk_sigma_signaly_a_predhistoria(_clr, _m1):
    """Sigma posiela nové id každý bar mimo pásma: signálov je menej než orderov. Python predloha, natívny `sigmanet`
    a `sigmanet` cez most v Python emulátore dajú tie isté počty okna; obal za celý beh (aj predhistória) má viac."""
    cfg, inst = _zaklad("sigma", _SIGMA)
    py, run_py = _python(_m1, cfg, "sigma", inst, 5, _SIGMA_FROM)
    cfg_net, inst_net = _zaklad("sigmanet", _SIGMA)
    cs = _csharp(_m1, cfg_net, "sigmanet", inst_net, 5, _SIGMA_FROM)
    most, run_most = _python(_m1, cfg_net, "sigmanet", inst_net, 5, _SIGMA_FROM)
    assert 0 < py.skipped_risk < py.skipped_risk_orders and not py.trades
    assert (cs["skipped_risk"], cs["skipped_risk_orders"]) == _counts(py) == _counts(most)
    assert _trades_cs(cs) == _trades_py(py) == _trades_py(most)
    total = (run_py.engine.skipped_risk, run_py.engine.skipped_risk_orders)
    assert total == (run_most.engine.skipped_risk, run_most.engine.skipped_risk_orders)
    assert total[0] > py.skipped_risk and total[1] > py.skipped_risk_orders   # predhistória sa do okna nepočíta


def test_skipped_risk_eod_kopia(_clr, _m1):
    """Kópia `…eod` (`EodCloseEngine` nad obalom veľkosti): natívny emulátor aj most počet nájdu."""
    cfg, inst = _zaklad("vwaporbneteod", {"riskDollar": 1.0, "fixedQty": False})
    cs = _csharp(_m1, cfg, "vwaporbneteod", inst, 5)
    most, _r = _python(_m1, cfg, "vwaporbneteod", inst, 5)
    assert cs["skipped_risk"] > 0 and not cs["trades"]
    assert (cs["skipped_risk"], cs["skipped_risk_orders"]) == _counts(most)


def test_skipped_risk_v_suhrne(_m1):
    """`summarize` a `native.summary_of` dajú počty do súhrnu len pri > 0; C# JSON prejde cez `emulation_of`."""
    from dataclasses import replace

    from tester.native import emulation_of, summary_of
    from tradebot.adapters.multicharts.emulator import summarize
    from tradebot.core.types import INSTRUMENTS

    res, _r = _python(_m1, _cfg(1.0))
    summary, _series = summarize([], 10_000.0, res)
    assert (summary["skipped_risk"], summary["skipped_risk_orders"]) == _counts(res) and res.skipped_risk > 0
    summary0, _series0 = summarize([], 10_000.0, replace(res, skipped_risk=0, skipped_risk_orders=0))
    assert "skipped_risk" not in summary0 and "skipped_risk_orders" not in summary0
    raw = {"bars": 1, "first_ms": 0, "last_ms": 0, "trades": [], "skipped_risk": 5, "skipped_risk_orders": 9}
    assert _counts(emulation_of(raw)) == (5, 9)
    assert _counts(emulation_of({**raw, "skipped_risk": None, "skipped_risk_orders": 0})) == (0, 0)
    inst = INSTRUMENTS["nas100_dukascopy"]
    s = summary_of(raw, inst, 0.0, 10_000.0)
    assert (s["skipped_risk"], s["skipped_risk_orders"]) == (5, 9)
    s0 = summary_of({**raw, "skipped_risk": 0, "skipped_risk_orders": 0}, inst, 0.0, 10_000.0)
    assert "skipped_risk" not in s0 and "skipped_risk_orders" not in s0


def test_risk_untestable_pravidlo_s20(_m1):
    """SMERNICA §20: `risk_untestable` = `§17` pri behu bez obchodu alebo s ≥ 50 % vynechaných signálov."""
    from tester.native import summary_of
    from tradebot.adapters.multicharts.emulator import rows_from_trades, skipped_risk_keys, summarize
    from tradebot.core.types import INSTRUMENTS

    assert skipped_risk_keys(3, 7, 0)["risk_untestable"] == "§17"
    assert skipped_risk_keys(3, 7, 3)["risk_untestable"] == "§17"        # 3 / 6 = 50 %
    assert "risk_untestable" not in skipped_risk_keys(3, 7, 4)          # 3 / 7 < 50 %
    assert "risk_untestable" not in skipped_risk_keys(3, 7)
    assert "risk_untestable" not in skipped_risk_keys(0, 2, 0)          # ordery bez signálu
    assert skipped_risk_keys(0, 0, 0) == {}
    res0, _r = _python(_m1, _cfg(1.0))                 # riziko 1 USD: všetko vynechané, 0 obchodov
    assert not res0.trades and res0.skipped_risk > 0
    assert summarize([], 10_000.0, res0)[0]["risk_untestable"] == "§17"
    res, _r = _python(_m1, _cfg(100.0))                # obchody aj vynechané signály (7 obchodov, 6 signálov)
    assert res.trades and 0 < res.skipped_risk / (res.skipped_risk + len(res.trades)) < 0.5
    rows = rows_from_trades(res.trades, INSTRUMENTS["nas100_dukascopy"], 0.0)
    assert "risk_untestable" not in summarize(rows, 10_000.0, res)[0]
    raw = {"bars": 1, "first_ms": 0, "last_ms": 0, "trades": [], "skipped_risk": 5, "skipped_risk_orders": 9}
    assert summary_of(raw, INSTRUMENTS["nas100_dukascopy"], 0.0, 10_000.0)["risk_untestable"] == "§17"
