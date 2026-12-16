"""Fill v2 (SMERNICA V2 §3, zadanie U4): každý riadok oboch tabuliek vzorcov, okraj presne na hranici, gap cez úroveň,
CFD okná v čase New York a parita Python = C# na v2 pre každú C# stratégiu."""

from __future__ import annotations

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from tradebot.core.fill import FillModel, model_for

NY = ZoneInfo("America/New_York")
T = 0.25
FUT = FillModel(kind="futures", instrument="mnq", tick=T, cost_ticks=1.75, slip_ticks=2, pass_ticks=1)
S = 2.0
CFD = FillModel(kind="cfd", instrument="us100", spread=S, off_mult=2, pass_sell=0.25, slip_sl=1.0, slip_mkt=0.5,
                open_mult=2, open_slip=2.0, news_mult=4, news_slip=4.0)


def ny(y, m, d, hh, mm) -> int:
    return int(datetime(y, m, d, hh, mm, tzinfo=NY).timestamp() * 1000)


RTH = ny(2026, 11, 25, 11, 0)        # streda 11:00 NY - hlavná seansa


# -- futures ----------------------------------------------------------------- #

def test_futures_limit_vstup_a_tp_az_pri_prechode_o_tick():
    P = 100.0
    # long limit: L ≤ P − pass·T, cena P (bez zlepšenia aj pri gape)
    assert FUT.entry(RTH, 101, 102, P - T, is_long=True, kind="limit", price=P, first_minute=False) == (P, False)
    assert FUT.entry(RTH, 101, 102, P - T + 1e-9, is_long=True, kind="limit", price=P, first_minute=False) is None
    assert FUT.entry(RTH, 98, 99, 97, is_long=True, kind="limit", price=P, first_minute=True) == (P, False)   # gap pod
    # short limit: H ≥ P + pass·T
    assert FUT.entry(RTH, 99, P + T, 98, is_long=False, kind="limit", price=P, first_minute=False) == (P, False)
    assert FUT.entry(RTH, 99, P + T - 1e-9, 98, is_long=False, kind="limit", price=P, first_minute=False) is None
    # TP: long H ≥ TP + pass·T, short L ≤ TP − pass·T; cena presne TP
    assert FUT.exit(RTH, 100, 110 + T, 99, is_long=True, stop=90, tp=110) == (110, False, False)
    assert FUT.exit(RTH, 100, 110 + T - 1e-9, 99, is_long=True, stop=90, tp=110) is None
    assert FUT.exit(RTH, 100, 101, 90 - T, is_long=False, stop=110, tp=90) == (90, False, False)


def test_futures_sl_a_stop_vstup_so_sklzom_a_gap():
    sl = 2 * T
    assert FUT.exit(RTH, 100, 101, 95, is_long=True, stop=95, tp=110) == (95 - sl, True, False)       # presne na SL
    assert FUT.exit(RTH, 93, 94, 92, is_long=True, stop=95, tp=110) == (93 - sl, True, False)         # gap pod SL
    assert FUT.exit(RTH, 100, 105, 99, is_long=False, stop=105, tp=90) == (105 + sl, True, False)
    assert FUT.exit(RTH, 107, 108, 106, is_long=False, stop=105, tp=90) == (107 + sl, True, False)
    # SL aj TP v jednej minúte -> SL, nerozhodnuteľné
    assert FUT.exit(RTH, 100, 111, 94, is_long=True, stop=95, tp=110) == (95 - sl, True, True)
    # stop vstup: long H ≥ E -> max(E, O) + slip; gap nad E sa plní na otvorení
    assert FUT.entry(RTH, 99, 100, 98, is_long=True, kind="stop", price=100, first_minute=False) == (100 + sl, False)
    assert FUT.entry(RTH, 101, 102, 100.5, is_long=True, kind="stop", price=100, first_minute=True) == (101 + sl, True)
    assert FUT.entry(RTH, 101, 102, 100.5, is_long=False, kind="stop", price=100, first_minute=False) is None
    assert FUT.entry(RTH, 99, 99.5, 98, is_long=False, kind="stop", price=100, first_minute=True) == (99 - sl, True)


def test_futures_market_a_naklad():
    sl = 2 * T
    assert FUT.entry(RTH, 100, 101, 99, is_long=True, kind="market", price=0, first_minute=True) == (100 + sl, True)
    assert FUT.entry(RTH, 100, 101, 99, is_long=False, kind="market", price=0, first_minute=True) == (100 - sl, True)
    assert FUT.entry(RTH, 100, 101, 99, is_long=True, kind="market", price=0, first_minute=False) is None
    assert FUT.market(RTH, 100, buy=False) == 100 - sl
    # náklad strany: cost_ticks · T · hodnota bodu = podiel nominálu × cena × qty × pv
    f = FUT.side_fee(20000.0, maker=False)
    assert f * 20000.0 * 2.0 == pytest.approx(1.75 * T * 2.0)
    btc = model_for("btcusdt_binance")
    assert (btc.side_fee(60000, maker=True), btc.side_fee(60000, maker=False)) == (0.0002, 0.0005)
    assert btc.market(RTH, 60000, buy=True) == pytest.approx(60000 * 1.0002)


# -- CFD --------------------------------------------------------------------- #

def test_cfd_okna_new_york_a_spravy():
    assert CFD.window(RTH) == (S, 0.0)
    assert CFD.window(ny(2026, 11, 25, 9, 35)) == (2 * S, 2.0)                   # otvorenie 9:30–9:40
    assert CFD.window(ny(2026, 11, 25, 9, 40)) == (S, 0.0)
    assert CFD.window(ny(2026, 11, 25, 16, 0)) == (2 * S, 0.0)                   # po seanse
    assert CFD.window(ny(2026, 11, 28, 11, 0)) == (2 * S, 0.0)                   # sobota
    news = FillModel(**{**CFD.to_dict(), "news": [ny(2026, 11, 25, 10, 0)]}) if False else \
        FillModel.from_dict({**CFD.to_dict(), "news": [ny(2026, 11, 25, 10, 0)]})
    assert news.window(ny(2026, 11, 25, 10, 5)) == (4 * S, 4.0)                  # ±5 min
    assert news.window(ny(2026, 11, 25, 10, 6)) == (S, 0.0)
    # letný čas: 9:35 NY v júli je 13:35 UTC, v novembri 14:35 UTC
    assert CFD.window(int(datetime(2026, 7, 15, 13, 35, tzinfo=timezone.utc).timestamp() * 1000))[0] == 2 * S
    assert CFD.window(int(datetime(2026, 11, 25, 14, 35, tzinfo=timezone.utc).timestamp() * 1000))[0] == 2 * S


def test_cfd_vzorce_kazdy_riadok():
    P = 100.0
    # long limit (nákup): L ≤ P − S, cena P
    assert CFD.entry(RTH, 105, 106, P - S, is_long=True, kind="limit", price=P, first_minute=False) == (P, False)
    assert CFD.entry(RTH, 105, 106, P - S + 1e-9, is_long=True, kind="limit", price=P, first_minute=False) is None
    # short limit (predaj): H ≥ P + pass_sell
    assert CFD.entry(RTH, 99, P + 0.25, 98, is_long=False, kind="limit", price=P, first_minute=False) == (P, False)
    # limit za trhom pri PRVOM odoslaní -> market so sklzom (živý EA, 33_A A2): long P ≥ O + S, short P ≤ O
    assert CFD.entry(RTH, 98, 99, 97, is_long=True, kind="limit", price=P, first_minute=True,
                     first_send=True) == (98 + S + 0.5, True)
    assert CFD.entry(RTH, 101, 102, 100.5, is_long=False, kind="limit", price=P, first_minute=True,
                     first_send=True) == (101 - 0.5, True)
    # ... ležiaca limitka (nie prvé odoslanie) s gapom cez úroveň sa plní na úrovni, bez zlepšenia
    assert CFD.entry(RTH, 98, 99, 97, is_long=True, kind="limit", price=P, first_minute=True) == (P, False)
    assert CFD.entry(RTH, 101, 102, 100.5, is_long=False, kind="limit", price=P, first_minute=True) == (P, False)
    # long TP (predaj): H ≥ TP + pass_sell; short TP (nákup): L ≤ TP − S
    assert CFD.exit(RTH, 100, 110.25, 99, is_long=True, stop=90, tp=110) == (110, False, False)
    assert CFD.exit(RTH, 100, 101, 90 - S, is_long=False, stop=110, tp=90) == (90, False, False)
    assert CFD.exit(RTH, 100, 101, 90 - S + 1e-9, is_long=False, stop=110, tp=90) is None
    # long SL (predaj): L ≤ SL -> min(SL, O) − slip_sl; short SL (nákup): H + S ≥ SL -> max(SL, O + S) + slip_sl
    assert CFD.exit(RTH, 100, 101, 95, is_long=True, stop=95, tp=110) == (94.0, True, False)
    assert CFD.exit(RTH, 100, 103, 99, is_long=False, stop=105, tp=90) == (106.0, True, False)        # 103 + 2 ≥ 105
    assert CFD.exit(RTH, 100, 102.9, 99, is_long=False, stop=105, tp=90) is None
    assert CFD.exit(RTH, 106, 107, 105.5, is_long=False, stop=105, tp=90) == (109.0, True, False)     # gap: O + S
    # stop vstup: long (nákup) H + S ≥ E -> max(E, O + S) + slip_sl; short (predaj) L ≤ E -> min(E, O) − slip_sl
    assert CFD.entry(RTH, 97, 98, 96, is_long=True, kind="stop", price=100, first_minute=False) == (101.0, False)
    assert CFD.entry(RTH, 99, 99.5, 98, is_long=True, kind="stop", price=100, first_minute=True) == (102.0, True)
    assert CFD.entry(RTH, 101, 102, 99, is_long=False, kind="stop", price=100, first_minute=False) == (99.0, False)
    # market: nákup O + S + slip_mkt, predaj O − slip_mkt; v otvorení NY S×2 a sklz +2
    assert CFD.entry(RTH, 100, 101, 99, is_long=True, kind="market", price=0, first_minute=True) == (102.5, True)
    assert CFD.market(RTH, 100, buy=False) == 99.5
    assert CFD.market(ny(2026, 11, 25, 9, 31), 100, buy=True) == 100 + 4 + 0.5 + 2


def test_swap_noci_a_tabulka():
    # rollover 17:00 New York (DST podľa NY), streda trojnásobná, víkend bez rolloveru (33_A A12)
    po = ny(2026, 11, 23, 12, 0)                     # pondelok 12:00 NY
    assert CFD.nights(po, ny(2026, 11, 23, 16, 59)) == 0
    assert CFD.nights(po, ny(2026, 11, 23, 17, 0)) == 1           # rollover presne pri zatvorení sa počíta
    assert CFD.nights(ny(2026, 11, 23, 17, 0), ny(2026, 11, 24, 12, 0)) == 0   # ... pri otvorení nie
    assert CFD.nights(po, ny(2026, 11, 25, 18, 0)) == 1 + 1 + 3   # po, ut, st (×3)
    assert CFD.nights(ny(2026, 11, 27, 12, 0), ny(2026, 11, 30, 12, 0)) == 1   # piatok -> pondelok: len piatok
    from dataclasses import replace

    pia = replace(CFD, swap_triple_weekday=4)                    # indexy / kovy: trojitý v piatok (C2-6)
    assert pia.nights(ny(2026, 11, 27, 12, 0), ny(2026, 11, 30, 12, 0)) == 3
    assert pia.nights(po, ny(2026, 11, 25, 18, 0)) == 3
    assert FillModel.from_dict(pia.to_dict()).swap_triple_weekday == 4
    # DST: 17:00 NY v júli = 21:00 UTC, v januári 22:00 UTC
    jul = int(datetime(2026, 7, 14, 21, 0, tzinfo=timezone.utc).timestamp() * 1000)
    assert CFD.nights(jul - 60_000, jul) == 1
    jan = int(datetime(2026, 1, 13, 21, 30, tzinfo=timezone.utc).timestamp() * 1000)
    assert CFD.nights(jan - 60_000, jan) == 0 and CFD.nights(jan, jan + 3_600_000) == 1
    for key in ("mnq_databento", "mym_databento", "es_databento", "mgc_databento", "6e_databento", "btcusdt_binance",
                "nas100_dukascopy", "us500_dukascopy", "xau_dukascopy"):
        assert model_for(key, news=()) is not None
    assert model_for("mnq_databento", "v1") is None
    with pytest.raises(ValueError):
        model_for("aapl_ibkr")
    with pytest.raises(ValueError, match="vylúčený"):
        model_for("btc_dukascopy")                    # BTCUSD CFD bez zmluvy (33_A A13)
    m = model_for("nas100_dukascopy", news=(1, 2))
    assert FillModel.from_dict(m.to_dict()) == m


# -- emulátor a parita Python = C# na v2 ------------------------------------ #

def test_emulator_v2_je_horsi_nez_v1_a_v1_sa_nemeni():
    """Ten istý beh s fill v2 má náklad aj sklz (PF nie vyšší), v1 ostáva bit po bite (golden testy na v1)."""
    from tradebot.core.candles import timeframe_minutes
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import get_spec
    from tester import engines
    from tester.compare.csharp_backtest import run_python

    inst = INSTRUMENTS["mnq_databento"]
    if not engines.one_minute_file(inst).exists():
        pytest.skip("chýbajú 1m dáta MNQ")
    tf = timeframe_minutes(get_spec("noanet").default_timeframe)
    # okno v L trhu MNQ (SMERNICA V2: testy nečítajú trezor B ani rok A)
    a, b = int(datetime(2022, 1, 1, tzinfo=timezone.utc).timestamp() * 1000), int(datetime(2022, 3, 1, tzinfo=timezone.utc).timestamp() * 1000)
    v1 = run_python("noanet", None, inst, tf, a, b, 0.0, {})
    v1b = run_python("noanet", None, inst, tf, a, b, 0.0, {})
    v2 = run_python("noanet", None, inst, tf, a, b, 0.0, {}, fill=model_for("mnq_databento"))
    assert v1 == v1b and v1 and v2
    assert all("fee_open" not in t for t in v1) and all(t["fee_open"] > 0 for t in v2)

    # PnL na 1 kontrakt: v2 dáva iné qty ako v1 (v okne 2022 3 proti 1), takže súčet s qty by pri ziskovom okne
    # rástol s veľkosťou pozície a nie s fill modelom; obchody sú tie isté (order_id), líši sa len cena
    assert [t["order_id"] for t in v1] == [t["order_id"] for t in v2]

    def pnl(t):
        return (t["exit"] - t["entry"]) * t["dir"]

    assert all(pnl(b) <= pnl(a) + 1e-9 for a, b in zip(v1, v2))     # obchod po obchode: v2 nikdy lepšia cena


#: Poistný stop v % stratégií, ktoré stop nemajú (sigma, wpr: 0 = 10 % od vstupu; noa: 1 %). Pri riziku testu 1000 $
#: (§17) by na futures aj 1 kontrakt stratil na takom stope viac (ES 1 % ≈ 3000 $), takže by okno nemalo ani jeden
#: obchod a parita by nič neoverila; 0,2 % sa zmestí na každom trhu testu.
_POISTNE_STOPY = ("slPct", "stopPct", "hardStopPct")


def _poistny_stop(sp) -> dict:
    from dataclasses import fields

    default = {f.name: f.default for f in fields(sp.config_cls)}
    # `slPct` / `stopPct` len pri 0 (inde, napr. onbiasorb, je `slPct` % rozpätia, nie poistka)
    return {n: 0.2 for n in _POISTNE_STOPY if n in default and (default[n] == 0.0 or n == "hardStopPct")}


def _v2_cases() -> list[tuple]:
    """Všetky C# stratégie (`[TradeBotEngine]`) na svojom trhu (bez trhu = MNQ) plus CFD US100, US500, XAU, US30 a EURUSD
    (33_A A4). Okno obsahuje rolovanie (marec posledného roka L trhu), TF ≥ 1 h dlhšie, aby okno nebolo prázdne.
    Každé okno leží v L trhu nástroja (SMERNICA V2: testy nečítajú trezor B ani rok A)."""
    from tradebot.core.candles import timeframe_minutes
    from tradebot.strategies import STRATEGIES
    from tester import register as rg
    from tester.native import csharp_key

    def okno_l(inst_key: str, dlhe: bool) -> tuple[str, str]:
        """Január až marec (TF ≥ 1 h apríl až marec) posledného roka, ktorého 1. apríl je ešte v L trhu."""
        koniec = rg.l_timerange(rg.market_of_instrument(inst_key)).split("-")[1]
        y = int(koniec[:4]) if koniec[4:] >= "0401" else int(koniec[:4]) - 1
        return (f"{y - 1}-04-01" if dlhe else f"{y}-01-01"), f"{y}-04-01"

    trh = {None: "mnq_databento", "MNQ": "mnq_databento", "ES": "es_databento", "MGC": "mgc_databento",
           "MYM": "mym_databento", "6E": "6e_databento", "BTC": "btcusdt_binance"}
    out = []
    for k, sp in sorted(STRATEGIES.items()):
        if csharp_key(k) is None or sp.base_key in (k,):
            continue
        dlhe = timeframe_minutes(sp.default_timeframe) >= 60
        inst_key = trh.get(sp.market, "mnq_databento")
        od, do = okno_l(inst_key, dlhe)
        if k.startswith("vwaporb"):          # ZAKLAD_MNQ obchoduje riedko (8 obchodov za 2021); 2021 je L trhu MNQ
            od, do = "2021-01-01", "2022-01-01"
        out.append((k, None, inst_key, od, do, _poistny_stop(sp)))
    # CFD: okno v L trhu podkladu (NAS100 -> MNQ, US500 -> ES, XAU -> MGC, DJ30 -> MYM, EURUSD -> 6E); Dukascopy od 2021
    out += [
        ("orbnet", None, "nas100_dukascopy", "2022-01-01", "2022-03-01", {}),
        ("ibsentrynet", "multicharts_mnq_3m", "nas100_dukascopy", "2022-01-01", "2022-03-01", {}),
        ("nyvaesnet", None, "us500_dukascopy", "2024-01-01", "2024-04-01", {}),
        ("spravynet", None, "xau_dukascopy", "2024-01-01", "2024-07-01", {}),
        ("noanet", None, "dj30_dukascopy", "2022-01-01", "2022-03-01", {}),
        ("sdeurnet", None, "eurusd_dukascopy", "2021-01-01", "2021-04-01", {}),
        ("spravyeurnet", None, "eurusd_dukascopy", "2021-01-01", "2021-07-01", {}),
    ]
    for c in out:                            # žiadne okno nesiaha na trezor B ani rok A svojho trhu
        tr = f"{c[3].replace('-', '')}-{c[4].replace('-', '')}"
        assert rg.zones(tr, rg.market_of_instrument(c[2])) == ["L"], (c[0], c[2], tr)
    return out


V2_CASES = _v2_cases()


@pytest.mark.parametrize("strategy,profile,inst_key,day_from,day_to,sets", V2_CASES,
                         ids=[f"{c[0]}-{c[2]}-v2" for c in V2_CASES])
def test_v2_native_matches_python_emulator(strategy, profile, inst_key, day_from, day_to, sets):
    from tradebot.adapters.csharp import bridge
    from tradebot.core.candles import timeframe_minutes
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import get_spec
    from tester import engines
    from tester.compare.csharp_backtest import compare_trades, run_csharp, run_python

    try:
        bridge._load_clr()
    except bridge.BridgeError as exc:
        pytest.skip(f"pythonnet/CLR nie je k dispozícii: {exc}")
    inst = INSTRUMENTS[inst_key]
    if not engines.one_minute_file(inst).exists():
        pytest.skip(f"chýbajú 1m dáta {engines.one_minute_file(inst)}")
    fill = model_for(inst_key)
    tf = timeframe_minutes(get_spec(strategy).default_timeframe)
    ms = lambda d: int(datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp() * 1000)  # noqa: E731
    args = (strategy, profile, inst, tf, ms(day_from), ms(day_to), 0.0005, sets)
    meta: dict = {}
    py = run_python(*args, fill=fill, meta=meta)
    cs = run_csharp(*args, fill=fill)
    assert py, "okno bez obchodov nič neoverí — zvoľ iné"
    assert compare_trades(py, cs["trades"]) == []
    for k in ("rejected", "rejected_windows", "limit_as_market", "roll_windows", "ambiguous"):
        assert meta[k] == cs[k], k
    for p, c in zip(py, cs["trades"]):
        assert p.get("fee_open") == pytest.approx(c.get("fee_open"), rel=1e-12)
        assert p.get("fee_close") == pytest.approx(c.get("fee_close"), rel=1e-12)
        assert p.get("extra_cost", 0.0) == pytest.approx(c.get("extra_cost", 0.0), rel=1e-12)


def test_rolovanie_okna_bez_vstupov_a_parita():
    """U5: deň rolovania + 1 seansa bez vstupov; auto len pre stratégie, ktoré čítajú predošlú seansu; Python = C#."""
    from tradebot.core.rolls import blocked_ranges, in_blocked, load_rolls, resolve
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import reads_prior_session

    r = blocked_ranges([{"date": "2025-03-14", "contract": "MNQH5"}, {"date": "2025-03-14", "contract": "MNQM5"},
                        {"date": "2025-06-13", "contract": "MNQU5"}])
    # okno v čase burzy (34_A A10): seansa piatka od štvrtka 18:00 NY do seansy pondelka 17:00 NY
    od, do = ny(2025, 3, 13, 18, 0), ny(2025, 3, 17, 17, 0)
    assert r[0] == (od, do)
    assert in_blocked(r, od) and in_blocked(r, do - 1) and not in_blocked(r, do) and not in_blocked(r, od - 1)
    # sviatok sa za seansu nepočíta: rolovanie v piatok pred Dňom pamiatky -> okno do utorka 17:00
    r2 = blocked_ranges([{"date": "2024-01-01"}, {"date": "2024-05-24"}])
    assert r2 == [(ny(2024, 5, 23, 18, 0), ny(2024, 5, 28, 17, 0))]
    # dátum rollu v nedeľu (UTC deň nedeľného otvorenia, MYM 2019-06-16) = rolovanie v pondelok: okno do utorka 17:00
    # (deň rolovania + 1 seansa), nie len pondelok (40_C2 C2-1)
    r4 = blocked_ranges([{"date": "2019-01-01"}, {"date": "2019-06-16"}])
    assert r4 == [(ny(2019, 6, 15, 18, 0), ny(2019, 6, 18, 17, 0))]
    assert in_blocked(r4, ny(2019, 6, 16, 18, 1)) and in_blocked(r4, ny(2019, 6, 18, 16, 59))
    assert not in_blocked(r4, ny(2019, 6, 18, 18, 0))
    # sviatky CME v jadre (bez testera): Veľký piatok, Deň vďakyvzdania, Juneteenth až od 2022
    from tradebot.core.rolls import _holidays

    assert {date(2024, 3, 29), date(2024, 11, 28), date(2024, 6, 19)} <= _holidays(2024)
    assert date(2021, 6, 18) not in _holidays(2021) and date(2021, 12, 31) not in _holidays(2021)
    # prekrývajúce sa okná sa zlúčia (MGC 1/2011)
    r3 = blocked_ranges([{"date": "2011-01-01"}, {"date": "2011-01-10"}, {"date": "2011-01-11"}])
    assert r3 == [(ny(2011, 1, 9, 18, 0), ny(2011, 1, 12, 17, 0))]
    assert reads_prior_session("noanet") and reads_prior_session("tksbtcnet") and not reads_prior_session("ibsentrynet")
    # hraničné prípady podľa merania 30. 11. (docs/merania/2026-11-30-skip-roll-hranicne.md): mtkzone a kópie áno
    assert all(reads_prior_session(k) for k in ("mtkzone", "mtkzoneeur", "mtkzonenet"))
    assert not any(reads_prior_session(k) for k in ("liquidity", "sdzone", "orb", "ibs"))
    inst = INSTRUMENTS["mnq_databento"]
    assert load_rolls(inst) and resolve("auto", "noanet", inst) and resolve("auto", "ibsentrynet", inst) == []
    assert resolve("off", "noanet", inst) == [] and resolve("on", "ibsentrynet", inst)


@pytest.mark.parametrize("strategy", ["noanet", "tksnet"])
def test_rolovanie_parita_python_csharp(strategy):
    """U5 akceptácia + 34_A A1: parita so skip-roll zapnutým aj vypnutým; vstup v okne broker zamietne, takže nič sa
    neotvorí v okne ani na jeho konci a po okne nevznikne obchod, ktorý beh bez skip-roll nemá."""
    from tradebot.adapters.csharp import bridge
    from tradebot.core.candles import timeframe_minutes
    from tradebot.core.rolls import in_blocked, resolve
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import get_spec
    from tester import engines
    from tester.compare.csharp_backtest import compare_trades, run_csharp, run_python

    try:
        bridge._load_clr()
    except bridge.BridgeError as exc:
        pytest.skip(f"pythonnet/CLR nie je k dispozícii: {exc}")
    inst = INSTRUMENTS["mnq_databento"]
    if not engines.one_minute_file(inst).exists():
        pytest.skip("chýbajú 1m dáta MNQ")
    blocked = resolve("on", strategy, inst)
    tf = timeframe_minutes(get_spec(strategy).default_timeframe)
    # okno v L trhu MNQ (SMERNICA V2: testy nečítajú trezor B ani rok A)
    a = int(datetime(2021, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    b = int(datetime(2022, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
    meta: dict = {}
    bez = run_python(strategy, None, inst, tf, a, b, 0.0005, {}, blocked=[])
    py = run_python(strategy, None, inst, tf, a, b, 0.0005, {}, blocked=blocked, meta=meta)
    cs = run_csharp(strategy, None, inst, tf, a, b, 0.0005, {}, blocked=blocked)
    cs_bez = run_csharp(strategy, None, inst, tf, a, b, 0.0005, {}, blocked=[])
    assert py and bez
    assert compare_trades(py, cs["trades"]) == [] and compare_trades(bez, cs_bez["trades"]) == []
    assert meta["rejected"] == cs["rejected"] and meta["roll_windows"] == cs["roll_windows"] == len(blocked)
    assert not any(in_blocked(blocked, t["open_ms"]) for t in py)
    konce = {e for _a, e in blocked}
    assert not any(t["open_ms"] in konce for t in py)              # nič neotvorené presne na konci okna
    assert any(in_blocked(blocked, t["open_ms"]) for t in bez)     # bez okien by v nich obchod bol
    off = {(t["order_id"], t["open_ms"]) for t in bez}
    navyse = [t for t in py if (t["order_id"], t["open_ms"]) not in off]
    # obchod navyše smie vzniknúť len závislosťou od cesty: v behu bez skip-roll vtedy ešte držala pozícia otvorená
    # v okne (40_C2: tks*). Fantómový vstup (order z okna vyplnený po ňom) by takú pozíciu v behu off nemal.
    def drzala(t):
        return any(b["open_ms"] < t["open_ms"] <= b["close_ms"] and in_blocked(blocked, b["open_ms"]) for b in bez)

    fantom = [t for t in navyse if not drzala(t)]
    assert fantom == [], f"skip-roll pridal obchody, ktoré beh bez neho nemá: {fantom[:3]}"


def test_detektor_navratov_kontraktu_rok_z_datumu():
    """U5.4: ESH0 v 2010 a v 2020 nie je návrat; MGCM1 -> MGCG1 v 1/2011 je."""
    from tester.rolls_check import returns

    rolls = [{"date": "2010-03-12", "contract": "ESM0"}, {"date": "2010-06-11", "contract": "ESU0"},
             {"date": "2019-12-13", "contract": "ESH0"}, {"date": "2020-03-13", "contract": "ESM0"}]
    assert returns(rolls) == []
    mgc = [{"date": "2010-12-28", "contract": "MGCG1"}, {"date": "2011-01-10", "contract": "MGCM1"},
           {"date": "2011-01-17", "contract": "MGCG1"}]
    r = returns(mgc)
    assert len(r) == 1 and r[0]["date"] == "2011-01-17" and r[0]["after"] == "MGCM1"


# -- doplnené riadky tabuliek (33_A A5) --------------------------------------- #

def test_futures_gap_short_limit_tp_a_okraje():
    P = 100.0
    # short limit s gapom nad úroveň: plní sa P (bez zlepšenia); okraj H = P + T presne
    assert FUT.entry(RTH, 102, 103, 101, is_long=False, kind="limit", price=P, first_minute=True) == (P, False)
    # gap cez TP: plní sa TP, nie lepšie otvorenie
    assert FUT.exit(RTH, 115, 116, 114, is_long=True, stop=90, tp=110) == (110, False, False)
    assert FUT.exit(RTH, 85, 86, 84, is_long=False, stop=110, tp=90) == (90, False, False)
    # short TP: záporný okraj (L o kúsok nad TP − T) nič
    assert FUT.exit(RTH, 100, 101, 90 - T + 1e-9, is_long=False, stop=110, tp=90) is None
    # futures limitka za trhom pri prvom odoslaní = marketable limit (NT8): O + sklz, nikdy horšie ako P (C2-9)
    assert FUT.entry(RTH, 98, 99, 97, is_long=True, kind="limit", price=P, first_minute=True, first_send=True) == (98 + 0.5, True)
    assert FUT.entry(RTH, 99.75, 101, 99, is_long=True, kind="limit", price=P, first_minute=True, first_send=True) == (P, True)
    # P == O nie je za trhom (C2-12): limitka na úrovni, plní sa až pri prechode o tick
    assert FUT.entry(RTH, 100, 101, 99.9, is_long=True, kind="limit", price=P, first_minute=True, first_send=True) is None
    assert FUT.entry(RTH, 100, 101, 99.75, is_long=True, kind="limit", price=P, first_minute=True, first_send=True) == (P, False)
    assert FUT.entry(RTH, 100, 100.1, 99, is_long=False, kind="limit", price=P, first_minute=True, first_send=True) is None
    assert FUT.entry(RTH, 102, 103, 101, is_long=False, kind="limit", price=P, first_minute=True, first_send=True) == (101.5, True)
    # ... ležiaca (nie prvé odoslanie) ostáva na P bez zlepšenia
    assert FUT.entry(RTH, 98, 99, 97, is_long=True, kind="limit", price=P, first_minute=True) == (P, False)


def test_cfd_doplnene_riadky():
    P = 100.0
    # short limit: okraj presne H = P + pass_sell áno, o kúsok menej nie
    assert CFD.entry(RTH, 99, P + 0.25 - 1e-9, 98, is_long=False, kind="limit", price=P, first_minute=False) is None
    # gap long SL: min(SL, O) − slip_sl
    assert CFD.exit(RTH, 93, 94, 92, is_long=True, stop=95, tp=110) == (92.0, True, False)
    # short stop vstup: okraj L = E áno (cena E − slip_sl), gap pod E -> O − slip_sl
    assert CFD.entry(RTH, 101, 102, 100, is_long=False, kind="stop", price=100, first_minute=False) == (99.0, False)
    assert CFD.entry(RTH, 101, 102, 100 + 1e-9, is_long=False, kind="stop", price=100, first_minute=False) is None
    assert CFD.entry(RTH, 98, 99, 97, is_long=False, kind="stop", price=100, first_minute=True) == (97.0, True)
    # okraj „za trhom“ pri prvom odoslaní: long P == O + S je za trhom, short P == O tiež
    assert CFD.limit_crossed(RTH, 98, is_long=True, price=100) and not CFD.limit_crossed(RTH, 98.01, is_long=True, price=100)
    assert CFD.limit_crossed(RTH, 100, is_long=False, price=100)
    assert not CFD.limit_crossed(RTH, 99.99, is_long=False, price=100)
    assert FUT.limit_crossed(RTH, 99.75, is_long=True, price=100) and not FUT.limit_crossed(RTH, 100, is_long=True, price=100)
    assert FUT.limit_crossed(RTH, 100.25, is_long=False, price=100) and not FUT.limit_crossed(RTH, 100, is_long=False, price=100)


def test_kalendar_sprav_pokrytie_varuje():
    from tradebot.core.fill import coverage_warning, news_coverage_ms

    cov = news_coverage_ms()
    assert cov is not None
    w = coverage_warning(CFD, ny(2008, 1, 2, 0, 0), ny(2009, 1, 1, 0, 0))
    assert w and "pred 2010-01-01" in w
    assert coverage_warning(CFD, ny(2015, 1, 2, 0, 0), ny(2016, 1, 1, 0, 0)) is None
    assert coverage_warning(CFD, ny(2023, 1, 2, 0, 0), ny(2024, 1, 1, 0, 0)) is None
    assert coverage_warning(FUT, ny(2015, 1, 2, 0, 0), ny(2016, 1, 1, 0, 0)) is None
    assert coverage_warning(None, None, None) is None


def test_predvoleny_fill_je_v2_a_v1_len_vyslovne():
    from tradebot.core.fill import DEFAULT_MODE, resolve

    assert DEFAULT_MODE == "v2"
    assert resolve(None, "mnq_databento", news=())[1] == "v2"
    assert resolve("v1", "mnq_databento") == (None, "v1")
    zapis = []
    assert resolve(None, "aapl_ibkr", log=zapis.append) == (None, "v1") and zapis   # bez tabuľky: v1 s varovaním
    with pytest.raises(ValueError):
        resolve("v2", "aapl_ibkr")


# -- emulátor na syntetických 1m dátach (33_A A1, A5, A10, A11; 34_A A1) -------- #

def _frame(t0, rows):
    pd = pytest.importorskip("pandas")
    return pd.DataFrame({
        "date": [pd.Timestamp(t0 + m * 60_000, unit="ms", tz="UTC") for m, *_ in rows],
        "open": [r[1] for r in rows], "high": [r[2] for r in rows], "low": [r[3] for r in rows],
        "close": [r[4] for r in rows], "volume": [1.0] * len(rows),
    })


def _flat(minutes, price):
    return [(m, price, price, price, price) for m in minutes]


def _live(order_id, *, long=True, entry=100.0, sl=90.0, tp=120.0, market=False, stop=False):
    from tradebot.adapters.multicharts.runner import LiveOrder
    from tradebot.core.risk import TradePlan
    from tradebot.core.types import Direction

    d = Direction.LONG if long else Direction.SHORT
    p = TradePlan(direction=d, entry=entry, stop_loss=sl, take_profit=tp, qty=1.0, sl_distance=abs(entry - sl))
    return LiveOrder(order_id=order_id, source_id=1, direction=d, plan=p, market=market, stop=stop)


def _cfg():
    from tradebot.core import IBSConfig

    return IBSConfig(sess1On=True, sess1TZ="UTC", weekdaysOnly=False,
                     sess1ZoneStartH=0, sess1ZoneEndH=23, sess1TradeStartH=0, sess1TradeEndH=23)


def _scripted(monkeypatch, outputs):
    from tradebot.adapters.multicharts import runner as runner_mod
    from tradebot.adapters.multicharts.runner import BarOutput

    n = [0]

    def on_bar(self, bar, *, position_size=0.0, closed_trades=None, closed_trade_pnls=None, filled_order_id=None):
        self.last_ts = bar.time
        n[0] += 1
        return outputs(n[0] - 1, position_size) if callable(outputs) else outputs.get(n[0] - 1, BarOutput())

    monkeypatch.setattr(runner_mod.MCRunner, "on_bar", on_bar)


T0 = 1_736_121_600_000  # 2025-01-06 00:00 UTC (nedeľa 19:00 NY: CFD mimo seansy, S × 2)
NAS = FillModel(kind="cfd", instrument="nas100_dukascopy", spread=2.0, off_mult=2, pass_sell=0.25, slip_sl=1.0,
                slip_mkt=0.5, open_mult=2, open_slip=2.0, news_mult=4, news_slip=4.0)


def test_emulator_cfd_limitka_za_trhom_pri_prvom_odoslani_je_market(monkeypatch):
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import BarOutput
    from tradebot.core.types import INSTRUMENTS

    rows = _flat([0, 1, 2], 101) + [(3, 95, 96, 94, 95)] + _flat([4, 5, 6, 7, 8], 95)
    _scripted(monkeypatch, {0: BarOutput(entries=[_live("L1", entry=100.0)])})
    res, _ = emulate(_cfg(), INSTRUMENTS["nas100_dukascopy"], _frame(T0, rows), 3, fill=NAS, blocked=[])
    assert res.trades[0].entry == 95 + 4 + 0.5 and res.limit_as_market == 1 and res.rejected == 0


def test_emulator_lezica_limitka_s_gapom_sa_plni_na_urovni(monkeypatch):
    """33_A A1: limitka, ktorá leží od predošlého baru a otvorenie ju preskočí, sa neodmietne ani nemení na market."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import BarOutput
    from tradebot.core.types import INSTRUMENTS

    rows = _flat([0, 1, 2], 110) + _flat([3, 4, 5], 110) + [(6, 95, 96, 94, 95)] + _flat([7, 8], 95)
    o = _live("L1", entry=100.0)
    _scripted(monkeypatch, {0: BarOutput(entries=[o]), 1: BarOutput(entries=[o])})
    res, _ = emulate(_cfg(), INSTRUMENTS["nas100_dukascopy"], _frame(T0, rows), 3, fill=NAS, blocked=[])
    assert len(res.trades) == 1 and res.trades[0].entry == 100.0 and res.trades[0].open_ms == T0 + 6 * 60_000
    assert res.limit_as_market == 0 and res.rejected == 0


def test_emulator_rolovanie_zamietne_vstup_a_po_okne_sa_nevyplni(monkeypatch):
    """34_A A1: market vstup v okne rolovania sa nevyplní ani po okne, hoci ho engine posiela ďalej."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import BarOutput
    from tradebot.core.types import INSTRUMENTS

    rows = _flat(range(12), 100)
    o = _live("M1", market=True)
    _scripted(monkeypatch, lambda i, pos: BarOutput(entries=[o]) if pos == 0 else BarOutput())
    okno = [(T0 + 3 * 60_000, T0 + 6 * 60_000)]
    res, runner = emulate(_cfg(), INSTRUMENTS["mnq"], _frame(T0, rows), 3, blocked=okno)
    assert res.trades == [] and res.rejected == 1 and res.rejected_windows == 1 and res.roll_windows == 1
    assert "M1" in runner.dead
    _scripted(monkeypatch, lambda i, pos: BarOutput(entries=[o]) if pos == 0 else BarOutput())
    bez, _ = emulate(_cfg(), INSTRUMENTS["mnq"], _frame(T0, rows), 3, blocked=[])
    assert len(bez.trades) == 1 and bez.trades[0].open_ms == T0 + 3 * 60_000


def test_runner_zamietnuty_order_sa_neposiela_kym_ho_engine_nezrusi():
    from tradebot.adapters.multicharts.runner import MCRunner

    r = MCRunner.__new__(MCRunner)
    r._live = {"A": object()}
    r.dead = set()
    r.reject("A")
    assert r._live == {} and r.dead == {"A"}


def test_emulator_sl_a_tp_v_jednej_minute_je_sl(monkeypatch):
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import BarOutput
    from tradebot.core.types import INSTRUMENTS

    fut = model_for("mnq")
    rows = _flat([0, 1, 2], 100) + [(3, 100, 100, 100, 100), (4, 100, 125, 85, 100)] + _flat([5, 6, 7, 8], 100)
    _scripted(monkeypatch, {0: BarOutput(entries=[_live("M1", market=True)])})
    res, _ = emulate(_cfg(), INSTRUMENTS["mnq"], _frame(T0, rows), 3, fill=fut, blocked=[])
    t = res.trades[0]
    assert t.reason == "stop_loss" and t.exit == 90 - 2 * 0.25 and res.ambiguous == 1


def test_emulator_stop_vstup_uprostred_minuty_a_sl_v_tej_istej_minute(monkeypatch):
    """33_A A11: stop vstup vyplnený uprostred minúty, low minúty pod SL -> konzervatívne SL a nerozhodnuteľná minúta."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import BarOutput
    from tradebot.core.types import INSTRUMENTS

    fut = model_for("mnq")
    rows = _flat([0, 1, 2], 99) + [(3, 99, 101, 97, 100)] + _flat([4, 5, 6, 7, 8], 100)
    _scripted(monkeypatch, {0: BarOutput(entries=[_live("S1", entry=100.0, sl=98.0, stop=True)])})
    res, _ = emulate(_cfg(), INSTRUMENTS["mnq"], _frame(T0, rows), 3, fill=fut, blocked=[])
    t = res.trades[0]
    assert t.entry == 100 + 0.5 and t.reason == "stop_loss" and t.close_ms == t.open_ms and res.ambiguous == 1
    _scripted(monkeypatch, {0: BarOutput(entries=[_live("S1", entry=100.0, sl=98.0, stop=True)])})
    v1, _ = emulate(_cfg(), INSTRUMENTS["mnq"], _frame(T0, rows), 3, blocked=[])   # v1 sa nemení
    assert v1.trades[0].close_ms != v1.trades[0].open_ms


def test_emulator_session_end_okno_podla_poslednej_minuty_baru(monkeypatch):
    """33_A A10: zatvorenie na close baru 15:57–16:00 NY je ešte hlavná seansa (S, nie S × 2)."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import BarOutput
    from tradebot.core.types import INSTRUMENTS

    t0 = ny(2025, 1, 6, 15, 45)
    rows = _flat(range(15), 100)
    _scripted(monkeypatch, {0: BarOutput(entries=[_live("M1", long=False, sl=110, tp=80, market=True)]),
                            4: BarOutput(close_session=True)})
    res, _ = emulate(_cfg(), INSTRUMENTS["nas100_dukascopy"], _frame(t0, rows), 3, fill=NAS, blocked=[])
    t = res.trades[0]
    assert t.reason == "session_end" and t.exit == 100 + 2.0 + 0.5


def test_emulator_swap_cfd(monkeypatch):
    from dataclasses import replace

    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import BarOutput
    from tradebot.core.types import INSTRUMENTS

    t0 = ny(2025, 1, 7, 15, 0)                      # utorok 15:00 NY; do stredy 18:00 -> ut (1) + st (3)
    rows = [(m, 100, 100, 100, 100) for m in range(0, 27 * 60 + 1)]
    _scripted(monkeypatch, {0: BarOutput(entries=[_live("M1", market=True)]), 26 * 20: BarOutput(close_session=True)})
    res, _ = emulate(_cfg(), INSTRUMENTS["nas100_dukascopy"], _frame(t0, rows), 3, fill=replace(NAS, swap=1.5), blocked=[])
    t = res.trades[0]
    assert t.extra_cost == pytest.approx(1.5 * 1.0 * 4)


def test_emulator_session_end_ma_cas_poslednej_minuty_baru(monkeypatch):
    """BUG 01: limitka vyplnená 1m detailom uprostred baru, koniec seansy na close toho istého baru — výstup
    nesmie mať čas pred vstupom (predtým `bar.time` = otvorenie baru)."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import BarOutput
    from tradebot.core.types import INSTRUMENTS

    rows = _flat([0, 1, 2, 3], 101) + [(4, 101, 101, 99, 100)] + _flat([5, 6, 7, 8], 100)
    _scripted(monkeypatch, {0: BarOutput(entries=[_live("L1", entry=100.0)]), 1: BarOutput(close_session=True)})
    for fill in (None, model_for("mnq")):
        res, _ = emulate(_cfg(), INSTRUMENTS["mnq"], _frame(T0, rows), 3, fill=fill, blocked=[])
        t = res.trades[0]
        assert t.reason == "session_end" and t.open_ms == T0 + 4 * 60_000
        assert t.close_ms == T0 + 5 * 60_000 >= t.open_ms
        _scripted(monkeypatch, {0: BarOutput(entries=[_live("L1", entry=100.0)]), 1: BarOutput(close_session=True)})


def test_emulator_vystup_na_close_baru_ma_cas_poslednej_realnej_minuty(monkeypatch):
    """BUG 01 / A7: chýba posledná minúta baru (seansa ho uťala) — čas `session_end` je posledná reálna minúta,
    nie `bar.time + step − 1 min` v prestávke; `force_exit` na konci dát nie je za koncom okna. Okno plnenia v2
    (`fill.market`) ostáva na `bar.time + step − 1 min`, cena sa nemení."""
    from tradebot.adapters.multicharts.emulator import emulate
    from tradebot.adapters.multicharts.runner import BarOutput
    from tradebot.core.types import INSTRUMENTS

    # bar 3–5 má len minúty 3 a 4 (5 chýba)
    rows = _flat([0, 1, 2, 3], 101) + [(4, 101, 101, 99, 100)] + _flat([6, 7], 100)
    for fill in (None, model_for("mnq")):
        _scripted(monkeypatch, {0: BarOutput(entries=[_live("L1", entry=100.0)]), 1: BarOutput(close_session=True)})
        res, _ = emulate(_cfg(), INSTRUMENTS["mnq"], _frame(T0, rows), 3, fill=fill, blocked=[])
        t = res.trades[0]
        assert t.reason == "session_end" and t.open_ms == t.close_ms == T0 + 4 * 60_000
    # force_exit: posledný bar 6–8 je neúplný (dáta končia minútou 7) — čas 7, nie 8
    for fill in (None, model_for("mnq")):
        _scripted(monkeypatch, {0: BarOutput(entries=[_live("L1", entry=100.0)])})
        res, _ = emulate(_cfg(), INSTRUMENTS["mnq"], _frame(T0, rows), 3, fill=fill, blocked=[])
        t = res.trades[-1]
        assert t.reason == "force_exit" and t.close_ms == T0 + 7 * 60_000


def test_exit_minute_bez_detailu_ohranicena_koncom_dat():
    from tradebot.adapters.multicharts.emulator import Bar, _exit_minute

    week = 7 * 1440 * 60_000
    bar = Bar(time=T0, open=1.0, high=1.0, low=1.0, close=1.0, volume=1.0)
    assert _exit_minute(bar, None, week, None) == T0 + week - 60_000
    assert _exit_minute(bar, None, week, T0 + 3 * 1440 * 60_000) == T0 + 3 * 1440 * 60_000 - 60_000
    assert _exit_minute(bar, [bar], week, None) == T0
