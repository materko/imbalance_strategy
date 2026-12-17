"""ORBNet (C# jadro) proti ORB (Python) — bar po bare, na rovnosť.

To isté ako `test_csharp_parity.py` pre IBSNet: C# jadro je prepis, nie nová stratégia, takže
na rovnakých vstupoch musí dať rovnaké ordery a kresby do posledného bitu. Syntetické bary bežia
vždy, okno NAS100 len keď sú v sklade sviečky. Bez C# kompilátora (csc / Mono) sa preskočí.
"""

from __future__ import annotations

import pytest

from tradebot.adapters.csharp import build as csbuild

try:
    csbuild.ensure_built()
except csbuild.BuildError as exc:  # pragma: no cover - stroj bez C# kompilátora
    pytest.skip(f"C# jadro sa nedá preložiť: {exc}", allow_module_level=True)

from tester.compare import csharp_parity  # noqa: E402
from tester.tests.test_csharp_parity import _random_walk, _with_ts  # noqa: E402
from tradebot.core.entry_confirm import EntryConfirm  # noqa: E402
from tradebot.core.entry_filter import TrendFilter, VolFilter  # noqa: E402
from tradebot.core.entry_order import EntryOrderType  # noqa: E402
from tradebot.core.types import SizeSpec  # noqa: E402
from tradebot.strategies.orb.config import (  # noqa: E402
    EntryMode, SessionMode, SlMode, TpMode, TradeDirection,
)

PROFILE = "nas100_dukascopy_3m"

#: Na náhodnej prechádzke s cenou 50 000 by Pine prahy šírky rangu nepustili nič — preto voľné
#: filtre, obe seansy, viac obchodov denne a víkendy, nech sa naozaj vstupuje.
LOOSE = {
    "sessionMode": SessionMode.BOTH, "weekdaysOnly": False, "minRangePct": 0.0, "maxRangePct": 10.0,
    "maxTradesPerDay": 4, "entryWindowMinutes": 0, "minClosePosPct": 0,
}

VARIANTS = {
    "close_opposite_rr": {"entryMode": EntryMode.CLOSE, "slMode": SlMode.OPPOSITE, "tpMode": TpMode.RR},
    "retest_range_pct_measured": {"entryMode": EntryMode.RETEST, "slMode": SlMode.RANGE_PCT,
                                  "tpMode": TpMode.MEASURED, "retestMaxBars": 4},
    "stop_break_candle_atr": {"entryMode": EntryMode.STOP, "slMode": SlMode.BREAK_CANDLE, "tpMode": TpMode.ATR},
    "mid_trailing_volume": {"slMode": SlMode.MID, "enableTrailing": True, "useVolumeFilter": True,
                            "volMultiplier": 1.0, "nyRangeMinutes": 30, "lonRangeMinutes": 7},
    "atr_long_only_legacy": {"slMode": SlMode.ATR, "tradeDirection": TradeDirection.LONG_ONLY,
                             "legacyPineSizing": True, "closeAtSessionEnd": False,
                             "minSlDistance": SizeSpec(0.02, "pct")},
    "ema_filter_exit_kreslenie": {"emaLen": 30, "emaFilter": True, "emaExit": True, "showEma": True},
    "ema_filter_dna": {"emaLen": 50, "emaRangeFilter": True, "entryMode": EntryMode.RETEST, "retestMaxBars": 6},
    # obaly vstupov (C# `EntryLayers`, v Pythone `tradebot.core.entry_*`) — C# ich nasadzuje sám, aby platili aj naživo
    "obal_filter_trendu_a_volatility": {"trendFilter": TrendFilter.WITH, "trendTF": 15, "trendEmaLen": 20,
                                        "volFilter": VolFilter.HIGH, "volLookback": 30},
    "obal_proti_trendu": {"trendFilter": TrendFilter.AGAINST, "trendTF": 240, "trendEmaLen": 3},
    "obal_potvrdenie_any": {"entryConfirm": EntryConfirm.ANY, "confirmBars": 8, "confirmPbWickPct": 40},
    "obal_limitka_potvrdenie_pinbar": {"entryOrderType": EntryOrderType.LIMIT, "limitOffsetPct": 40,
                                       "limitValidBars": 4, "limitKeepRR": False,
                                       "entryConfirm": EntryConfirm.PINBAR, "confirmBars": 12,
                                       "confirmPbWickPct": 40, "confirmPbBodyPct": 40},
    "obal_imbalance_nizka_volatilita": {"entryConfirm": EntryConfirm.IMBALANCE, "confirmImbMinAtr": 0.0,
                                        "volFilter": VolFilter.LOW, "volLookback": 20,
                                        # pevný kontrakt: v pokojnom trhu by strop straty (počet z rizika) vynechal skoro všetko
                                        "legacyPineSizing": True},
    # strop straty vynechá zhruba polovicu vstupov (široký SL, pri ktorom aj 1 kontrakt stojí viac než 100 $)
    "obal_strop_straty": {"skipOverRisk": True, "riskDollar": 100.0},
    "obal_pevny_pocet_limitka_strop": {"fixedQty": True, "qty": 2.0, "skipOverRisk": True, "riskDollar": 200.0,
                                       "entryOrderType": EntryOrderType.LIMIT, "limitOffsetPct": 40},
}


@pytest.fixture(scope="module")
def frames():
    base = _random_walk(10 * 1440)
    return {m: _with_ts(base if m == 1 else _resample(base, m)) for m in (1, 3)}


def _resample(df, minutes):
    from tradebot.core.candles import resample_ohlcv

    return resample_ohlcv(df, minutes)


@pytest.mark.parametrize("name", sorted(VARIANTS))
def test_synteticke_bary(frames, name):
    res = csharp_parity.compare_frames(
        "orb", "orbnet", PROFILE, frames[3], lambda tf: frames[int(tf.rstrip("m"))], 3,
        "2026-03-28", None, {**LOOSE, **VARIANTS[name]}, 10,
    )
    assert res["mismatches"] == [], res["mismatches"][:3]
    # bez vstupov by zhoda nič neznamenala
    assert res["counts"]["entries"] > 5 and res["counts"]["drawings"] > 20, res["counts"]


def test_stdio_transport_dava_to_iste(frames, monkeypatch):
    """Samostatný proces (`TradeBot.Host.exe`) musí dať to isté čo pythonnet."""
    monkeypatch.setenv("TRADEBOT_CSHARP_BRIDGE", "stdio")
    res = csharp_parity.compare_frames(
        "orb", "orbnet", PROFILE, frames[3], lambda tf: frames[int(tf.rstrip("m"))], 3,
        "2026-03-28", None, {**LOOSE, **VARIANTS["mid_trailing_volume"]}, 10,
    )
    assert res["mismatches"] == [], res["mismatches"][:3]


def test_okno_nas100():
    try:
        # v L trhu MNQ, Dukascopy od 2021 (SMERNICA V2: testy nečítajú trezor B ani rok A)
        res = csharp_parity.compare("orb", "orbnet", PROFILE, "nas100", 3, "2021-09-04", "2022-09-03")
    except (SystemExit, FileNotFoundError, KeyError) as exc:  # chýbajúce dáta
        pytest.skip(f"dáta nie sú k dispozícii: {exc}")
    assert res["mismatches"] == [], res["mismatches"][:3]
    assert res["counts"]["entries"] > 100
