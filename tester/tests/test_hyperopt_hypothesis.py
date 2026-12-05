"""`cli hyperopt --hypothesis` (83_B): brány pred štartom, väzby hlavičky, zápis epoch do registra, hub."""

from __future__ import annotations

import pytest

from tester import register as rg
from tester.hyperopt import build_plan
from tester.native_hyperopt import config_json, run_search
from tradebot.core.paths import REPO

ZAKLAD = "tradebot/strategies/vwapdrift/configs/ZAKLAD_MNQ.json"

HLAVICKA = f"""# Hypotéza `hyp-test`

## Dôvod edge
Drift k VWAP po otvorení; dôvod je tok príkazov inštitúcií v prvej hodine seansy.

## Zdroj
Test.

## Štúdie a výskumy
žiadne

## Východisko (krok 3a.1)
`{ZAKLAD}` (predvolené hodnoty kódu)

## Mriežka
5 voľných parametrov:
1. `timeframe` {{3m, **5m**}};
2. `slPointsLong` 60–100 abs, krok 10 (**80**);
3. `slPointsShort` = `slPointsLong` (ladí sa spolu);
4. `tpPointsLong` 40–80 abs, krok 10 (**40**);
5. `tpPointsShort` 40–80 abs, krok 10 (**50**).
Väzba RR: tp / sl mimo 0,5–2,0 sa nespúšťa. `trendMovePct` je pevné.

## Trhy
MNQ

## Obdobie L
podľa §1

## Hranice brán
podľa SMERNICE V2

## Typ vstupu a filter IBS + pin bar
market, bez IBS

## Pevné parametre
`trendMovePct`
"""


def _ok(*_a, **_k) -> bool:
    return True


@pytest.fixture
def reg(tmp_path):
    (tmp_path / "hyp-test.md").write_text(HLAVICKA, encoding="utf-8")
    return tmp_path


def _knobs(space):
    return build_plan(space, strategy="vwapdrift").to_dict()["knobs"]


def _check(reg, space=None, *, ties=None, rr=None, epochs=50, extra=0, pair="MNQ/USD", tf="5m", profile=None):
    space = space if space is not None else {"slPointsLong": "60:100:10", "tpPointsLong": "40:80:10"}
    return rg.check_hyperopt("hyp-test", strategy="vwapdrift", pair=pair, timeframe=tf,
                             profile=profile or (REPO / ZAKLAD), knobs=_knobs(space),
                             ties={"slPointsShort": "slPointsLong"} if ties is None else ties,
                             rr=[["tpPointsLong", "slPointsLong"]] if rr is None else rr,
                             epochs=epochs, extra=extra, root=reg, committed=_ok)


def test_hlavicka_mriezka_a_vazby(reg):
    g = rg.header_grid("hyp-test", reg)
    assert list(g) == ["timeframe", "slPointsLong", "slPointsShort", "tpPointsLong", "tpPointsShort"]
    assert g["slPointsLong"]["low"] == 60 and g["slPointsLong"]["step"] == 10 and g["slPointsLong"]["unit"] == "abs"
    assert rg.header_ties("hyp-test", reg) == {frozenset(("slPointsLong", "slPointsShort"))}
    assert rg.header_requires_rr("hyp-test", reg) and rg.header_base("hyp-test", reg) == REPO / ZAKLAD


def test_brany_pred_startom(reg):
    assert _check(reg) == rg.BUDGET
    with pytest.raises(rg.RegisterError, match="commitnutá"):
        rg.check_hyperopt("hyp-test", strategy="vwapdrift", pair="MNQ/USD", timeframe="5m", profile=REPO / ZAKLAD,
                          knobs={}, ties={}, rr=[], epochs=1, root=reg, committed=lambda *_a: False)
    with pytest.raises(rg.RegisterError, match="Trhy"):
        _check(reg, pair="ES/USD")
    with pytest.raises(rg.RegisterError, match="východisko"):
        _check(reg, profile=REPO / "tradebot/strategies/vwapdrift/configs/iny.json")
    with pytest.raises(rg.RegisterError, match="TF"):
        _check(reg, tf="15m")
    with pytest.raises(rg.RegisterError, match="nie je voľné pole"):
        _check(reg, {"slPointsLong": "60:100:10", "trendMovePct": "0.1:0.3:0.1"})
    with pytest.raises(rg.RegisterError, match="mimo"):
        _check(reg, {"slPointsLong": "50:100:10"})
    with pytest.raises(rg.RegisterError, match="krok"):
        _check(reg, {"slPointsLong": "60:100:5"})
    with pytest.raises(rg.RegisterError, match="--tie"):
        _check(reg, ties={})
    with pytest.raises(rg.RegisterError, match="väzbu"):
        _check(reg, ties={"slPointsShort": "slPointsLong", "tpPointsShort": "tpPointsLong"})
    with pytest.raises(rg.RegisterError, match="--rr"):
        _check(reg, rr=[])
    with pytest.raises(rg.RegisterError, match="rozpočtu"):
        _check(reg, epochs=290, extra=20)


def test_nad_zvysok_rozpoctu_a_sest_poli(reg):
    for i in range(rg.BUDGET - 10):
        rg.append("hyp-test", {"source": "hyperopt", "key": "vwapdrift", "pair": "MNQ/USD", "tf": "5m",
                               "timerange": "20200101-20210101", "params": {"slPointsLong": 60 + i}}, reg, committed=_ok)
    assert _check(reg, epochs=10) == 10
    with pytest.raises(rg.RegisterError, match="rozpočtu"):
        _check(reg, epochs=11)
    # skorší pokus menil aj maxLossesPerDay: s ním, 3m po 5m (timeframe) a ladenými/viazanými poľami je to 6
    rg.append("hyp-test", {"source": "manual", "key": "vwapdrift", "pair": "MNQ/USD", "tf": "5m",
                           "timerange": "20200101-20210101", "params": {"slPointsLong": 60, "maxLossesPerDay": 3}},
              reg, committed=_ok)
    with pytest.raises(rg.RegisterError, match="6 voľných"):
        _check(reg, {"slPointsLong": "60:100:10", "tpPointsLong": "40:80:10", "tpPointsShort": "40:80:10"},
               epochs=1, tf="3m")


def test_vazba_a_rr_v_configu():
    from tradebot.core import load_profile
    from tester import engines

    plan = build_plan({"slPointsLong": "60:100:10", "tpPointsLong": "40:80:10"}, strategy="vwapdrift",
                      meta={"ties": {"slPointsShort": "slPointsLong"}, "rr": [["tpPointsLong", "slPointsLong"]]})
    cfg, _ = load_profile(REPO / ZAKLAD, strategy="vwapdrift", engine=engines.MULTICHARTS)
    import json

    d = json.loads(config_json(cfg.to_dict(), type(cfg), plan, {"hp_slPointsLong": 70, "hp_tpPointsLong": 60}))
    assert d["slPointsShort"] == d["slPointsLong"] == 70
    with pytest.raises(ValueError, match="RR"):
        config_json(cfg.to_dict(), type(cfg), plan, {"hp_slPointsLong": 100, "hp_tpPointsLong": 40})   # 0,4


class _Fake:
    """Rozhranie runnera: jeden obchod v mesiaci podľa SL, záznam spustených configov."""

    def __init__(self):
        from tradebot.core.types import INSTRUMENTS
        from tradebot.strategies import get_spec

        self.spec = get_spec("vwapdrift")
        self.inst = INSTRUMENTS["mnq_databento"]
        self.fee = 0.0
        self.workers = 4
        self.seen: list[dict] = []

    def run_many(self, tasks):
        import json

        out = []
        for c, w in tasks:
            d = json.loads(c)
            self.seen.append(d)
            out.append({"rows": [{"open_date": f"{w[:4]}-0{1 + i % 2}-01T10:00:00+00:00",
                                  "close_date": f"{w[:4]}-0{1 + i % 2}-01T11:00:00+00:00",
                                  "profit_abs": (d["tpPointsLong"] if i % 3 else -d["slPointsLong"] / 2),
                                  "profit_ratio": 0.01, "stake_amount": 1000.0, "is_short": False}
                                 for i in range(120)]})
        return out


def test_epochy_bez_porusenia_vazby_a_s_mesacnymi(reg):
    plan = build_plan({"slPointsLong": "60:100:10", "tpPointsLong": "40:80:10"}, strategy="vwapdrift", goal="pf",
                      meta={"ties": {"slPointsShort": "slPointsLong"}, "rr": [["tpPointsLong", "slPointsLong"]]})
    fake = _Fake()
    okna = rg.l_windows("MNQ")
    s = run_search(fake, plan, str(REPO / ZAKLAD), okna[-1], epochs=30, batch=5, seed=2, windows=okna,
                   select="plateau", log=lambda _s: None)
    assert all(0.5 <= d["tpPointsLong"] / d["slPointsLong"] <= 2 and d["slPointsShort"] == d["slPointsLong"]
               for d in fake.seen)
    assert any(e.skipped for e in s.epochs) or all(
        e.params["hp_tpPointsLong"] / e.params["hp_slPointsLong"] >= 0.5 for e in s.epochs)
    hotove = [e for e in s.epochs if not e.skipped]
    assert hotove and all(len(e.monthly) == 2 * len(okna) for e in hotove)
    assert s.neighbours

    rec = {"id": "20261205-000000-hyp", "params": {"trendMovePct": 0.2},
           "settings": {"strategy": "vwapdrift", "pair": "MNQ/USD", "timeframe": "5m", "fill": "v2",
                        "hyperopt": {"knobs": {"slPointsLong": "60:100:10", "tpPointsLong": "40:80:10"},
                                     "ties": {"slPointsShort": "slPointsLong"},
                                     "rr": [["tpPointsLong", "slPointsLong"]], "hypothesis": "hyp-test"}}}
    epochs = [e.to_dict() for e in s.epochs]
    susedia = [e.to_dict() for e in s.neighbours]
    n = rg.record_hyperopt("hyp-test", rec, epochs, susedia, reg, committed=_ok)
    assert n == len(hotove) + sum(1 for e in s.neighbours if not e.skipped)
    rows = rg.attempts("hyp-test", reg)
    assert {r["source"] for r in rows} == {"hyperopt", "plateau"}
    r0 = next(r for r in rows if r["source"] == "hyperopt")
    assert r0["timerange"] == rg.l_timerange("MNQ") and r0["monthly"] and r0["fill"] == "v2"
    assert r0["params"]["slPointsShort"] == r0["params"]["slPointsLong"] and r0["params"]["trendMovePct"] == 0.2
    # opakované stiahnutie (hub) nič nezapíše druhý raz
    assert rg.record_hyperopt("hyp-test", rec, epochs, susedia, reg, committed=_ok) == 0
    assert len(rg.attempts("hyp-test", reg)) == len(rows)


def _args(*extra):
    from tester.webapp.cli.parser import build_parser

    return build_parser("t").parse_args(["hyperopt", "--strategy", "vwapdrift", "--pair", "MNQ/USD",
                                         "--timerange", "20190505-20221001", "--param", "slPointsLong=60:100:10",
                                         "--hypothesis", "hyp-test", *extra])


@pytest.mark.parametrize("extra,msg", [
    (("--windows", "20190505-20200505"), "--windows ref"),
    (("--windows", "ref", "--seeds", "3", "--remote"), "--seeds"),
    (("--windows", "ref", "--walk-forward"), "walk-forward"),
    (("--windows", "ref", "--continue", "x"), "--continue"),
    (("--windows", "ref", "--set", "trendMovePct=0.3"), "--set"),
])
def test_cli_odmietne(extra, msg):
    from tester.webapp.cli import hyperopt as cli

    a = _args(*extra)
    plan = build_plan({"slPointsLong": "60:100:10"}, strategy="vwapdrift")
    with pytest.raises(SystemExit, match=msg):
        cli._check_hypothesis(a, "hyp-test", {"pair": "MNQ/USD", "timeframe": "5m"}, plan, {}, [], True)


def test_cli_zapis_u_zadavatela(reg, monkeypatch, tmp_path):
    """Remote aj lokálne: register zapisuje `_record` z behu v histórii zadávateľa, idempotentne."""
    from tester.webapp.cli import hyperopt as cli

    monkeypatch.setattr(rg, "REGISTER_DIR", reg)
    monkeypatch.setattr(rg, "_committed", _ok)

    class Store:
        def get(self, _i):
            return {"id": "r1", "params": {}, "settings": {"strategy": "vwapdrift", "pair": "MNQ/USD", "timeframe": "5m",
                                                           "hyperopt": {"knobs": {"slPointsLong": "60:100:10"}}}}

        def extra(self, _i, name):
            return [{"epoch": 1, "params": {"hp_slPointsLong": 70}, "trades": 5, "profit_factor": 1.2,
                     "monthly": [{"month": "2020-02", "pnl": 1.0}]},
                    {"epoch": 2, "params": {"hp_slPointsLong": 100}, "skipped": True}] if name == "epochs.json" else None

    cli._record("hyp-test", Store(), "r1")
    cli._record("hyp-test", Store(), "r1")
    rows = rg.attempts("hyp-test", reg)
    assert len(rows) == 1 and rows[0]["epoch"] == 1 and rows[0]["params"]["slPointsLong"] == 70


def test_hub_okna_hypotezy(tmp_path):
    from fastapi import HTTPException

    from tester.hub.server import _period_check

    s = {"pair": "MNQ/USD", "timerange": "20190505-20221001", "strategy": "vwapdrift",
         "hyperopt": {"hypothesis": "hyp-test", "windows": rg.l_windows("MNQ"), "epochs": 100}}
    _period_check("hyperopt", {"settings": s}, "t", tmp_path)
    with pytest.raises(HTTPException):
        _period_check("hyperopt", {"settings": {**s, "hyperopt": {**s["hyperopt"], "windows": rg.l_windows("MNQ")[:1]}}},
                      "t", tmp_path)
    with pytest.raises(HTTPException):
        _period_check("hyperopt", {"settings": {**s, "hyperopt": {**s["hyperopt"], "epochs": 400}}}, "t", tmp_path)


def test_python_runner_pre_strategiu_bez_csharp():
    """Stratégia bez C# jadra: `make_runner` dá Python emulátor; procesy = to isté ako jeden proces = `emulate`."""
    import json

    import pandas as pd

    from tradebot.adapters.multicharts.emulator import emulate, rows_from_trades
    from tradebot.core import load_profile
    from tradebot.core.fill import resolve
    from tradebot.core.types import INSTRUMENTS
    from tester import engines
    from tester.native import window_ms
    from tester.native_hyperopt import PythonRunner, make_runner, run_summary

    inst = INSTRUMENTS["es_databento"]
    if not engines.one_minute_file(inst).exists():
        pytest.skip("chýbajú 1m dáta ES")
    r = make_runner("structure", inst, 5, 0.0, 2)
    assert isinstance(r, PythonRunner) and r.fill_mode == "v2"
    cfg, _ = load_profile(REPO / "tradebot/strategies/structure/configs/ZAKLAD_ES.json", strategy="structure",
                          engine=engines.MULTICHARTS)
    c = json.dumps(cfg.to_dict())
    okno = "20210104-20210301"
    dva = r.run_many([(c, okno), (c, okno)])
    r.workers = 1
    assert dva == r.run_many([(c, okno)]) * 2 and "error" not in dva[0] and dva[0]["rows"]
    od, do = window_ms(okno)
    res, _ = emulate(cfg, inst, pd.read_feather(engines.one_minute_file(inst)), 5, from_ms=od, to_ms=do,
                     fill=resolve(None, "es_databento")[0], skip_roll="auto")
    assert dva[0]["rows"] == rows_from_trades(res.trades, inst, 0.0)
    assert run_summary(r, dva[0], 10000)["trades"] == len(dva[0]["rows"])
