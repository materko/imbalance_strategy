"""Knižnica šablón hypotéz (P12, §15 zadania).

- Šablóna je čiastočná konfigurácia: udalosť, smer, filtre, mriežka parametrov, výsledky a primárna metrika.
- Každá šablóna používa len univerzálny Hypothesis Engine (premenné, operátory, `signal`); vlastný kód nemá.
- `make()` doplní trhy, TF, horizonty, kontrolné vzorky, test a kritériá a vráti úplnú konfiguráciu.
- Pole `explanation` dostane zástupný text `DOPLŇ:`; `hypothesis.validate` ho odmietne, kým ho človek neprepíše.
- Šablóna nič nespúšťa a nič nezapisuje do registra; súbor zapíše až príkaz `template new`.
- Medzitrhové šablóny berú druhý trh z argumentu `other` (predvolene MNQ, pri MYM šablóne MYM).
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from tradebot.core.paths import RESEARCH_HYPOTHESES

__all__ = ["TEMPLATES", "GROUPS", "catalog", "make", "write", "PLACEHOLDER"]

PLACEHOLDER = "DOPLŇ:"

GROUPS = ("trend", "momentum", "mean_reversion", "breakout", "volatility", "volume", "seasonality", "intermarket",
          "strategy")

DIRECTIONAL_OUT = ["directional_return", "absolute_return", "target_hit", "time_to_target", "barrier_outcome"]
NONDIR_OUT = ["absolute_return", "future_volatility", "continuation", "reversal"]


def F(name: str, **p: Any) -> dict[str, Any]:
    return {"f": name, **p}


def O(op: str, *args: Any, **kw: Any) -> dict[str, Any]:  # noqa: E743
    return {"op": op, "args": list(args), **kw}


def _sh(node: dict[str, Any], n: int = 1) -> dict[str, Any]:
    return O("shift", node, n=n)


TEMPLATES: dict[str, dict[str, Any]] = {}


def _t(name: str, group: str, title: str, *, direction: str, event: Any, event_short: Any = None,
       params: dict[str, list[Any]] | None = None, filters: list[dict[str, Any]] | None = None,
       outcome: list[str] | None = None, metric: str | None = None, repeat: dict[str, Any] | None = None,
       outcome_params: dict[str, Any] | None = None, needs_other: bool = False, note: str = "") -> None:
    nd = direction == "nondirectional"
    t: dict[str, Any] = {"group": group, "title": title, "direction": direction, "event": event,
                         "params": params or {}, "filters": filters or [],
                         "outcome": outcome or (NONDIR_OUT if nd else DIRECTIONAL_OUT),
                         "primary_metric": metric or ("abs_atr@10" if nd else "net_atr@10"),
                         "repeat": repeat or {"mode": "cooldown", "bars": 10}, "needs_other": needs_other, "note": note}
    if event_short is not None:
        t["event_short"] = event_short
    if outcome_params:
        t["outcome_params"] = outcome_params
    TEMPLATES[name] = t


RTH = {"name": "hlavná seansa", "expr": O("eq", F("rth"), 1)}
LEN = {"len": [20, 50, 100, 200]}

# ---------- trend ----------
_t("trend_sma_break", "trend", "Prerazenie SMA", direction="both",
   event=O("cross_above", "close", F("sma", length="$len")), event_short=O("cross_below", "close", F("sma", length="$len")),
   params=LEN)
_t("trend_ema_break", "trend", "Prerazenie EMA", direction="both",
   event=O("cross_above", "close", F("ema", length="$len")), event_short=O("cross_below", "close", F("ema", length="$len")),
   params=LEN)
_t("trend_ohlc4_ma_break", "trend", "Prerazenie OHLC4 MA", direction="both",
   event=O("cross_above", "close", F("sma", source="ohlc4", length="$len")),
   event_short=O("cross_below", "close", F("sma", source="ohlc4", length="$len")), params=LEN)
_t("trend_vwap_break", "trend", "Prerazenie VWAP", direction="both",
   event=O("cross_above", "close", F("vwap")), event_short=O("cross_below", "close", F("vwap")), filters=[RTH])
_t("trend_ma_cross", "trend", "Prekríženie priemerov", direction="both",
   event=O("cross_above", F("ema", length="$fast"), F("ema", length="$slow")),
   event_short=O("cross_below", F("ema", length="$fast"), F("ema", length="$slow")),
   params={"fast": [10, 20], "slow": [50, 100, 200]})
_t("trend_ma_pullback", "trend", "Pullback k priemeru", direction="both",
   event=O("and", O("gt", F("ema", length="$fast"), F("ema", length="$slow")), O("le", "low", F("ema", length="$fast")),
           O("gt", "close", F("ema", length="$fast"))),
   event_short=O("and", O("lt", F("ema", length="$fast"), F("ema", length="$slow")),
                 O("ge", "high", F("ema", length="$fast")), O("lt", "close", F("ema", length="$fast"))),
   params={"fast": [20, 50], "slow": [100, 200]})
_t("trend_ma_retest", "trend", "Retest priemeru po prerazení", direction="both",
   event=O("sequence", O("cross_above", "close", F("sma", length="$len")),
           O("and", O("le", "low", F("sma", length="$len")), O("gt", "close", F("sma", length="$len"))), n="$within"),
   event_short=O("sequence", O("cross_below", "close", F("sma", length="$len")),
                 O("and", O("ge", "high", F("sma", length="$len")), O("lt", "close", F("sma", length="$len"))),
                 n="$within"),
   params={"len": [50, 100, 200], "within": [5, 10, 20]})
_t("trend_ma_slope_change", "trend", "Zmena sklonu priemeru", direction="both",
   event=O("cross_above", F("ma_slope", kind="ema", length="$len", lag=5), 0),
   event_short=O("cross_below", F("ma_slope", kind="ema", length="$len", lag=5), 0), params=LEN)
_t("trend_donchian_breakout", "trend", "Donchian breakout", direction="both",
   event=O("gt", "close", F("donchian_high", length="$len", shift=1)),
   event_short=O("lt", "close", F("donchian_low", length="$len", shift=1)), params=LEN)
_t("trend_regime_change", "trend", "Zmena trendového režimu", direction="both",
   event=O("and", O("eq", F("regime_trend"), 1), O("lt", F("regime_trend", shift=1), 1)),
   event_short=O("and", O("eq", F("regime_trend"), -1), O("gt", F("regime_trend", shift=1), -1)),
   outcome=DIRECTIONAL_OUT + ["regime_transition"])
_t("trend_supertrend_flip", "trend", "Zmena smeru Supertrendu", direction="both",
   event=O("cross_above", F("supertrend_dir", length="$len", mult="$mult"), 0),
   event_short=O("cross_below", F("supertrend_dir", length="$len", mult="$mult"), 0),
   params={"len": [10, 20], "mult": [2.0, 3.0]})

# ---------- momentum ----------
_MC_L = O("and", O("gt", F("norm_range"), "$k"), O("gt", F("close_location"), 0.8), O("gt", "close", "open"))
_MC_S = O("and", O("gt", F("norm_range"), "$k"), O("lt", F("close_location"), 0.2), O("lt", "close", "open"))
_t("momentum_candle", "momentum", "Momentová sviečka", direction="both", event=_MC_L, event_short=_MC_S,
   params={"k": [1.5, 2.0, 2.5]})
_t("momentum_series", "momentum", "Séria smerových sviečok", direction="both",
   event=O("eq", F("consecutive_up"), "$n"), event_short=O("eq", F("consecutive_down"), "$n"), params={"n": [3, 4, 5]})
_t("momentum_extreme_roc", "momentum", "Extrémny ROC", direction="both",
   event=O("gt", O("zscore", F("roc", length="$len"), n=200), "$z"),
   event_short=O("lt", O("zscore", F("roc", length="$len"), n=200), O("neg", "$z")),
   params={"len": [5, 10, 20], "z": [2.0, 2.5]})
_t("momentum_acceleration", "momentum", "Zrýchlenie ceny", direction="both",
   event=O("and", O("gt", F("momentum", length="$len"), 0), O("cross_above", F("acceleration", length="$len"), 0)),
   event_short=O("and", O("lt", F("momentum", length="$len"), 0), O("cross_below", F("acceleration", length="$len"), 0)),
   params={"len": [5, 10, 20]})
_t("momentum_rsi_midpoint", "momentum", "RSI midpoint cross", direction="both",
   event=O("cross_above", F("rsi", length="$len"), 50), event_short=O("cross_below", F("rsi", length="$len"), 50),
   params={"len": [7, 14, 21]})
_t("momentum_macd", "momentum", "MACD momentum", direction="both",
   event=O("cross_above", F("macd_hist"), 0), event_short=O("cross_below", F("macd_hist"), 0))
_t("momentum_high_volume", "momentum", "Momentum s nadpriemerným objemom", direction="both",
   event=O("and", _MC_L, O("gt", F("rel_volume"), "$rv")), event_short=O("and", _MC_S, O("gt", F("rel_volume"), "$rv")),
   params={"k": [1.5, 2.0], "rv": [1.5, 2.0]})
_t("momentum_after_consolidation", "momentum", "Momentum po konsolidácii", direction="both",
   event=O("and", O("lt", F("atr_ratio", shift=1), "$c"), _MC_L),
   event_short=O("and", O("lt", F("atr_ratio", shift=1), "$c"), _MC_S), params={"c": [0.7, 0.8], "k": [1.5, 2.0]})

# ---------- mean reversion ----------
_t("mr_vwap_deviation", "mean_reversion", "VWAP deviation", direction="both",
   event=O("cross_below", F("vwap_z"), O("neg", "$z")), event_short=O("cross_above", F("vwap_z"), "$z"),
   params={"z": [1.5, 2.0, 2.5]}, filters=[RTH], outcome=DIRECTIONAL_OUT + ["mean_reversion"],
   outcome_params={"reference": F("vwap")})
_t("mr_bollinger", "mean_reversion", "Bollinger Band deviation", direction="both",
   event=O("cross_below", "close", F("bb_lower", length="$len", mult="$mult")),
   event_short=O("cross_above", "close", F("bb_upper", length="$len", mult="$mult")),
   params={"len": [20, 50], "mult": [2.0, 2.5]}, outcome=DIRECTIONAL_OUT + ["mean_reversion"],
   outcome_params={"reference": F("bb_mid", length="$len", mult="$mult")})
_t("mr_zscore", "mean_reversion", "Extrémny Z-Score", direction="both",
   event=O("cross_below", O("zscore", "close", n="$len"), O("neg", "$z")),
   event_short=O("cross_above", O("zscore", "close", n="$len"), "$z"),
   params={"len": [20, 50, 100], "z": [2.0, 2.5]}, outcome=DIRECTIONAL_OUT + ["mean_reversion"],
   outcome_params={"reference": F("sma", length="$len")})
_t("mr_rsi_extreme", "mean_reversion", "Extrémny RSI", direction="both",
   event=O("cross_below", F("rsi", length="$len"), "$lo"), event_short=O("cross_above", F("rsi", length="$len"),
                                                                       O("sub", 100, "$lo")),
   params={"len": [2, 7, 14], "lo": [10, 20, 30]})
_t("mr_ema_deviation", "mean_reversion", "Odchýlka od EMA", direction="both",
   event=O("cross_below", F("dist_ma_atr", kind="ema", length="$len"), O("neg", "$k")),
   event_short=O("cross_above", F("dist_ma_atr", kind="ema", length="$len"), "$k"),
   params={"len": [20, 50], "k": [2.0, 3.0]}, outcome=DIRECTIONAL_OUT + ["mean_reversion"],
   outcome_params={"reference": F("ema", length="$len")})
_t("mr_extreme_candle", "mean_reversion", "Návrat po extrémnej sviečke", direction="both",
   event=O("and", O("gt", F("norm_range"), "$k"), O("lt", "close", "open")),
   event_short=O("and", O("gt", F("norm_range"), "$k"), O("gt", "close", "open")), params={"k": [2.0, 2.5, 3.0]})
_t("mr_series", "mean_reversion", "Návrat po sérii smerových sviečok", direction="both",
   event=O("eq", F("consecutive_down"), "$n"), event_short=O("eq", F("consecutive_up"), "$n"), params={"n": [4, 5, 6]})
_t("mr_range_reentry", "mean_reversion", "Návrat do predchádzajúceho rozsahu dňa", direction="both",
   event=O("cross_above", "close", F("prev_day_low")), event_short=O("cross_below", "close", F("prev_day_high")),
   repeat={"mode": "session_once"})

# ---------- breakout ----------
_t("bo_high_n", "breakout", "Prerazenie maxima N barov", direction="long",
   event=O("cross_above", "close", F("donchian_high", length="$len", shift=1)), params=LEN)
_t("bo_low_n", "breakout", "Prerazenie minima N barov", direction="short",
   event=O("cross_below", "close", F("donchian_low", length="$len", shift=1)), params=LEN)
_t("bo_opening_range", "breakout", "Opening Range Breakout", direction="both",
   event=O("cross_above", "close", F("or_high", minutes="$min")),
   event_short=O("cross_below", "close", F("or_low", minutes="$min")), params={"min": [15, 30, 60]}, filters=[RTH],
   repeat={"mode": "session_once"})
_t("bo_day_high", "breakout", "Prerazenie denného maxima", direction="long",
   event=O("cross_above", "close", F("prev_day_high")), repeat={"mode": "session_once"})
_t("bo_day_low", "breakout", "Prerazenie denného minima", direction="short",
   event=O("cross_below", "close", F("prev_day_low")), repeat={"mode": "session_once"})
_t("bo_week_range", "breakout", "Prerazenie týždenného rozsahu", direction="both",
   event=O("cross_above", "close", F("prev_week_high")), event_short=O("cross_below", "close", F("prev_week_low")),
   repeat={"mode": "session_once"})
_INSIDE1 = O("and", O("lt", F("high", shift=1), F("high", shift=2)), O("gt", F("low", shift=1), F("low", shift=2)))
_t("bo_inside_bar", "breakout", "Inside Bar Breakout", direction="both",
   event=O("and", _INSIDE1, O("gt", "close", F("high", shift=1))),
   event_short=O("and", _INSIDE1, O("lt", "close", F("low", shift=1))))
_t("bo_consolidation", "breakout", "Prerazenie konsolidácie", direction="both",
   event=O("and", O("lt", O("percentile", F("bb_width", shift=1), n=500), "$p"),
           O("gt", "close", F("donchian_high", length="$len", shift=1))),
   event_short=O("and", O("lt", O("percentile", F("bb_width", shift=1), n=500), "$p"),
                 O("lt", "close", F("donchian_low", length="$len", shift=1))),
   params={"len": [20, 50], "p": [10, 20]})
_t("bo_false_breakout", "breakout", "False Breakout", direction="both",
   event=O("and", O("lt", "low", F("donchian_low", length="$len", shift=1)),
           O("gt", "close", F("donchian_low", length="$len", shift=1))),
   event_short=O("and", O("gt", "high", F("donchian_high", length="$len", shift=1)),
                 O("lt", "close", F("donchian_high", length="$len", shift=1))), params=LEN)

# ---------- volatilita ----------
_t("vol_atr_compression", "volatility", "ATR kompresia", direction="nondirectional",
   event=O("cross_below", F("atr_ratio", fast=5, slow=50), "$c"), params={"c": [0.6, 0.7, 0.8]})
_t("vol_atr_expansion", "volatility", "ATR expanzia", direction="nondirectional",
   event=O("cross_above", F("atr_ratio", fast=5, slow=50), "$e"), params={"e": [1.3, 1.5, 2.0]})
_SQ = O("and", O("lt", F("bb_upper"), F("keltner_upper")), O("gt", F("bb_lower"), F("keltner_lower")))
_t("vol_bollinger_squeeze", "volatility", "Bollinger Squeeze (uvoľnenie)", direction="nondirectional",
   event=O("and", O("not", _SQ), O("shift", _SQ, n=1)))
_t("vol_low_rv", "volatility", "Nízka realizovaná volatilita", direction="nondirectional",
   event=O("cross_below", O("percentile", F("realized_vol", length="$len"), n=500), "$p"),
   params={"len": [20, 50], "p": [10, 20]})
_t("vol_high_rv", "volatility", "Vysoká realizovaná volatilita", direction="nondirectional",
   event=O("cross_above", O("percentile", F("realized_vol", length="$len"), n=500), "$p"),
   params={"len": [20, 50], "p": [80, 90]})
_t("vol_narrow_range", "volatility", "Narrow Range (NR-n)", direction="nondirectional",
   event=O("eq", F("range"), O("lowest", F("range"), n="$n")), params={"n": [4, 7]})
_t("vol_wide_range", "volatility", "Wide Range", direction="nondirectional",
   event=O("gt", F("norm_range"), "$k"), params={"k": [2.0, 2.5, 3.0]})
_t("vol_regime_transition", "volatility", "Volatility regime transition", direction="nondirectional",
   event=O("and", O("ge", F("regime_vol"), 1), O("eq", F("regime_vol", shift=1), 0)),
   outcome=NONDIR_OUT + ["regime_transition"])

# ---------- objem ----------
_t("volume_spike", "volume", "Relative Volume Spike", direction="both",
   event=O("and", O("gt", F("rel_volume"), "$k"), O("gt", "close", "open")),
   event_short=O("and", O("gt", F("rel_volume"), "$k"), O("lt", "close", "open")), params={"k": [2.0, 3.0]})
_t("volume_low", "volume", "Nízky relatívny objem", direction="nondirectional",
   event=O("cross_below", F("rel_volume"), "$k"), params={"k": [0.3, 0.5]})
_ZROC = O("zscore", F("roc", length=5), n=200)
_t("volume_momentum_high", "volume", "Cenové momentum s vysokým objemom", direction="both",
   event=O("and", O("gt", _ZROC, "$z"), O("gt", F("rel_volume"), "$k")),
   event_short=O("and", O("lt", _ZROC, O("neg", "$z")), O("gt", F("rel_volume"), "$k")),
   params={"z": [1.5, 2.0], "k": [1.5, 2.0]})
_t("volume_momentum_low", "volume", "Cenové momentum s nízkym objemom", direction="both",
   event=O("and", O("gt", _ZROC, "$z"), O("lt", F("rel_volume"), "$k")),
   event_short=O("and", O("lt", _ZROC, O("neg", "$z")), O("lt", F("rel_volume"), "$k")),
   params={"z": [1.5, 2.0], "k": [0.7, 1.0]})
_t("volume_divergence", "volume", "Objemová divergencia (OBV)", direction="both",
   event=O("and", O("le", "low", F("donchian_low", length="$len", shift=1)),
           O("gt", F("obv"), O("lowest", F("obv", shift=1), n="$len"))),
   event_short=O("and", O("ge", "high", F("donchian_high", length="$len", shift=1)),
                 O("lt", F("obv"), O("highest", F("obv", shift=1), n="$len"))), params={"len": [20, 50]})
_t("volume_breakout_confirm", "volume", "Prerazenie s objemovým potvrdením", direction="both",
   event=O("and", O("cross_above", "close", F("donchian_high", length="$len", shift=1)), O("gt", F("rel_volume"), "$k")),
   event_short=O("and", O("cross_below", "close", F("donchian_low", length="$len", shift=1)),
                 O("gt", F("rel_volume"), "$k")), params={"len": [20, 50], "k": [1.5, 2.0]})

# ---------- časová sezónnosť ----------
_OPEN = O("and", O("eq", F("rth"), 1), O("eq", F("rth", shift=1), 0))
_t("season_session_open", "seasonality", "Otvorenie hlavnej seansy (drift)", direction="long", event=_OPEN,
   repeat={"mode": "session_once"}, note="smer long meria drift; pre veľkosť pohybu použi absolute_return")
_t("season_session_close", "seasonality", "Zatvorenie seansy (posledných N minút)", direction="long",
   event=O("and", O("eq", F("rth"), 1), O("le", F("minutes_to_close"), "$min"),
           O("gt", F("minutes_to_close", shift=1), "$min")), params={"min": [15, 30, 60]},
   repeat={"mode": "session_once"})
_GAPK = O("div", F("day_gap"), F("atr", shift=1))
_t("season_overnight_gap", "seasonality", "Overnight gap (pokračovanie)", direction="both",
   event=O("and", _OPEN, O("gt", _GAPK, "$k")), event_short=O("and", _OPEN, O("lt", _GAPK, O("neg", "$k"))),
   params={"k": [0.5, 1.0]}, repeat={"mode": "session_once"},
   note="gap je voči close predošlého obchodného dňa CME; udalosť je prvý bar hlavnej seansy")
_t("season_gap_fill", "seasonality", "Gap fill (návrat)", direction="both",
   event=O("and", _OPEN, O("lt", _GAPK, O("neg", "$k"))), event_short=O("and", _OPEN, O("gt", _GAPK, "$k")),
   params={"k": [0.5, 1.0]}, repeat={"mode": "session_once"}, outcome=DIRECTIONAL_OUT + ["mean_reversion"],
   outcome_params={"reference": F("prev_day_close")})
_t("season_first_hour", "seasonality", "Prvá hodina obchodovania", direction="long", event=_OPEN,
   repeat={"mode": "session_once"}, metric="net_atr@4", note="primárny horizont 4 bary = 60 min pri 15m TF")
_t("season_last_hour", "seasonality", "Posledná hodina obchodovania", direction="long",
   event=O("and", O("eq", F("rth"), 1), O("le", F("minutes_to_close"), 60), O("gt", F("minutes_to_close", shift=1), 60)),
   repeat={"mode": "session_once"})
_t("season_hour_of_day", "seasonality", "Denná sezónnosť (hodina)", direction="long",
   event=O("and", O("eq", F("hour"), "$hour"), O("not", O("eq", F("hour", shift=1), "$hour"))),
   params={"hour": list(range(0, 24))}, repeat={"mode": "session_once"})
_t("season_day_of_week", "seasonality", "Týždenná sezónnosť (deň)", direction="long",
   event=O("and", _OPEN, O("eq", F("dow"), "$dow")), params={"dow": [0, 1, 2, 3, 4]}, repeat={"mode": "session_once"})
_t("season_month", "seasonality", "Mesačná sezónnosť (mesiac)", direction="long",
   event=O("and", _OPEN, O("eq", F("month"), "$month")), params={"month": list(range(1, 13))},
   repeat={"mode": "session_once"})

# ---------- intermarket ----------
_t("xm_divergence", "intermarket", "Divergencia s druhým indexom", direction="both", needs_other=True,
   event=O("and", O("eq", F("xm_divergence", other="$OTHER", length="$len"), 1),
           O("lt", F("xm_rel_perf", other="$OTHER", length="$len"), 0)),
   event_short=O("and", O("eq", F("xm_divergence", other="$OTHER", length="$len"), 1),
                 O("gt", F("xm_rel_perf", other="$OTHER", length="$len"), 0)),
   params={"len": [5, 10, 20]}, outcome=DIRECTIONAL_OUT + ["relative_return"])
_t("xm_es_mym_divergence", "intermarket", "ES/MYM divergencia", direction="both", needs_other=True,
   event=O("and", O("eq", F("xm_divergence", other="$OTHER", length="$len"), 1),
           O("lt", F("xm_rel_perf", other="$OTHER", length="$len"), 0)),
   event_short=O("and", O("eq", F("xm_divergence", other="$OTHER", length="$len"), 1),
                 O("gt", F("xm_rel_perf", other="$OTHER", length="$len"), 0)),
   params={"len": [5, 10, 20]}, outcome=DIRECTIONAL_OUT + ["relative_return"], note="predvolený druhý trh MYM")
_t("xm_relative_momentum", "intermarket", "Relatívne momentum indexov", direction="both", needs_other=True,
   event=O("cross_above", F("xm_rel_perf", other="$OTHER", length="$len"), "$k"),
   event_short=O("cross_below", F("xm_rel_perf", other="$OTHER", length="$len"), O("neg", "$k")),
   params={"len": [10, 20], "k": [0.3, 0.5]}, outcome=DIRECTIONAL_OUT + ["relative_return"])
_OTH_Z = O("zscore", F("pct_change", market="$OTHER"), n=200)
_t("xm_lead_lag", "intermarket", "Lead-lag: pohyb druhého trhu", direction="both", needs_other=True,
   event=O("and", O("gt", F("xm_lead_lag", other="$OTHER", length=100, lag=1), "$c"), O("gt", _OTH_Z, "$z")),
   event_short=O("and", O("gt", F("xm_lead_lag", other="$OTHER", length=100, lag=1), "$c"),
                 O("lt", _OTH_Z, O("neg", "$z"))),
   params={"c": [0.1, 0.2], "z": [2.0, 2.5]})
_t("xm_spread_z", "intermarket", "Normalizovaný spread", direction="both", needs_other=True,
   event=O("cross_below", F("xm_spread_z", other="$OTHER", length="$len"), O("neg", "$z")),
   event_short=O("cross_above", F("xm_spread_z", other="$OTHER", length="$len"), "$z"),
   params={"len": [100, 200], "z": [2.0, 2.5]}, outcome=DIRECTIONAL_OUT + ["relative_return"], metric="rel_pct@10")
_t("xm_correlation_change", "intermarket", "Zmena korelácie", direction="nondirectional", needs_other=True,
   event=O("cross_below", F("xm_corr", other="$OTHER", length="$len"), "$c"),
   params={"len": [50, 100], "c": [0.3, 0.5]})
_t("xm_mean_reversion", "intermarket", "Medzitrhová mean reversion", direction="both", needs_other=True,
   event=O("cross_below", F("xm_rel_perf", other="$OTHER", length="$len"), O("neg", "$k")),
   event_short=O("cross_above", F("xm_rel_perf", other="$OTHER", length="$len"), "$k"),
   params={"len": [10, 20], "k": [0.3, 0.5]}, outcome=DIRECTIONAL_OUT + ["relative_return"], metric="rel_pct@10")

# ---------- existujúce stratégie ----------
_t("strategy_signal", "strategy", "Vstupný signál existujúcej AOS", direction="both",
   event=O("signal", run="$RUN", side="long"), event_short=O("signal", run="$RUN", side="short"),
   repeat={"mode": "every"},
   note="signál sa skúma bez pôvodného SL, TP a trailingu; beh musí byť na tom istom trhu a TF")


def catalog() -> list[dict[str, Any]]:
    """Zoznam šablón (meno, skupina, názov, smer, parametre, poznámka)."""
    return [{"name": k, "group": t["group"], "title": t["title"], "direction": t["direction"],
             "params": t["params"], "needs_other": t["needs_other"], "note": t["note"]} for k, t in TEMPLATES.items()]


def _subst(node: Any, rep: dict[str, Any]) -> Any:
    if isinstance(node, str) and node in rep:
        return rep[node]
    if isinstance(node, dict):
        return {k: _subst(v, rep) for k, v in node.items()}
    if isinstance(node, list):
        return [_subst(v, rep) for v in node]
    return node


def make(name: str, *, hypothesis_id: str, family_id: str | None = None, markets: list[str] | None = None,
         timeframes: list[str] | None = None, other: str | None = None, run: str | None = None,
         explanation: str | None = None) -> dict[str, Any]:
    """Úplná konfigurácia hypotézy zo šablóny (bez zápisu)."""
    if name not in TEMPLATES:
        raise KeyError(f"neznáma šablóna {name!r}")
    t = copy.deepcopy(TEMPLATES[name])
    mk = [m.upper() for m in (markets or ["ES"])]
    oth = (other or ("MYM" if name == "xm_es_mym_divergence" else "MNQ")).upper()
    if t["needs_other"] and oth in mk:
        raise ValueError(f"druhý trh {oth} je aj trh udalosti; zvoľ iný `other`")
    if name == "strategy_signal" and not run:
        raise ValueError("šablóna strategy_signal potrebuje `run` (id behu v tester/runs)")
    rep = {"$OTHER": oth, "$RUN": run}
    cfg: dict[str, Any] = {
        "hypothesis_id": hypothesis_id,
        "family_id": family_id or f"tpl-{name}",
        "explanation": explanation or f"{PLACEHOLDER} prečo by mala udalosť „{t['title']}“ mať výhodu (kto je na druhej "
                                      "strane a prečo); šablóna sama nie je hypotéza.",
        "template": name,
        "event": _subst(t["event"], rep),
        "direction": t["direction"],
        "outcome": t["outcome"],
        "markets": mk,
        "timeframes": timeframes or ["15m"],
        "params": t["params"],
        "filters": _subst(t["filters"], rep),
        "horizons": [1, 2, 3, 5, 10, 20, 50, 100],
        "repeat": t["repeat"],
        "entry": {"mode": "next_open"},
        "baseline": {"methods": ["random", "hour_matched", "vol_matched", "regime_matched", "unconditional",
                                 "time_shift", "circular_shift"], "iterations": 1000, "seed": 20261213},
        "primary_metric": t["primary_metric"],
        "test": "hac_t",
        "min_effect": 0.05,
        "criteria": {"alpha": 0.05, "min_n_eff": 30, "power": 0.8, "bootstrap": 1000},
        "data": {"timerange": None},
    }
    ph = int(str(t["primary_metric"]).split("@")[1])
    if ph not in cfg["horizons"]:
        cfg["horizons"] = sorted(cfg["horizons"] + [ph])
    if "event_short" in t:
        cfg["event_short"] = _subst(t["event_short"], rep)
    op = _subst(t.get("outcome_params") or {}, rep)
    if "relative_return" in cfg["outcome"]:
        op["relative_to"] = oth
    if op:
        cfg["outcome_params"] = op
    return cfg


def write(cfg: dict[str, Any], *, directory: Path | None = None, overwrite: bool = False) -> Path:
    """Zapíše konfiguráciu do `tester/research/hypotheses/<id>.json`; existujúci súbor neprepíše."""
    d = Path(directory or RESEARCH_HYPOTHESES)
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{cfg['hypothesis_id']}.json"
    if p.exists() and not overwrite:
        raise FileExistsError(f"{p} už existuje")
    p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p
