"""Emulátor backtestu MultiCharts nad 1m dátami — ten istý `MCRunner`, ale bez MultiCharts.

Webapp „burza" **MultiCharts** (Dukascopy dáta v `data/`) nejde cez
Freqtrade: Dukascopy nie je burza v ccxt a Freqtrade by pár odmietol. Beh sa preto počíta
tu, cez presne tú istú cestu ako študia v MultiCharts (`MCRunner` -> engine stratégie),
a broker MultiCharts sa emuluje podľa toho, ako sa naozaj správa:

* order zadaný na close baru platí na **ďalší bar**; market sa vyplní na jeho otvorení,
  limitka pri dotyku ceny (alebo na otvorení, ak je cena už za limitom);
* naraz je **jedna pozícia**; ďalší vstup sa neplní, kým beží;
* SL a TP platia od vyplnenia (adaptér ich posiela spolu so vstupom) a rozhodujú sa po
  **1m sviečkach**, teda ako Freqtrade `--timeframe-detail 1m` a ako MultiCharts s
  Bar Magnifier 1m; SL aj TP v tej istej minúte = nerozhodnuteľné, berie sa SL a počíta sa;
* koniec seansy zavrie pozíciu na **close aktuálneho baru** (`MarketThisBar`);
* trailing stop prepočíta runner na close každého baru (ako v študii).

Predhistória grafu sa neemuluje (engine začína na `from_ms`, ako doteraz). Indikátory
s vlastnou predhistóriou na svojom TF (IBS Supertrend/ADX, vyššie TF divergencie) sa však
pred prvým barom seedujú z 1m dát **pred** `from_ms` (`tradebot.core.warmup.seed_engine`) —
rovnako ako vo Freqtrade adaptéri, takže oba enginy majú na prvom bare ten istý stav.

Poplatok je percento z nominálu na stranu (nominál = cena × množstvo × hodnota bodu),
`wallet` je len základ pre percentá — sizing robí stratégia (`maxLossDollar`, prípadne
`legacyPineSizing`). Výsledok má rovnaký tvar ako Freqtrade beh (`result_from_zip`),
takže história webapp vie oba druhy behov ukázať vedľa seba.
"""

from __future__ import annotations

import gzip
import json
import logging
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from ...core import Bar, DrawRegistry, InstrumentSpec
from ...core.config import StrategyConfig
from ...core.drawing import objects_to_dicts
from ...core.money import summary_money, trade_money
from ...core.types import Direction
from ...core.candles import resample_ohlcv, timeframe_minutes
from ...core.warmup import seed_engine
from ...core.fill import FillModel, coverage_warning
from .runner import LiveOrder, MCRunner

__all__ = ["EmuTrade", "EmulationResult", "emulate", "bars_from_frame", "BarCache", "rows_from_trades", "summarize",
           "equity_series", "write_chart"]

MIN_MS = 60_000


@dataclass
class EmuTrade:
    order_id: str
    direction: Direction
    qty: float
    entry: float
    open_ms: int
    stop_initial: float
    take_profit: float
    market: bool
    stop_last: float = 0.0
    exit: float | None = None
    close_ms: int | None = None
    reason: str = ""
    max_price: float = 0.0
    min_price: float = 0.0
    #: fill v2: náklad strany ako podiel nominálu (None = poplatok behu `fee`) a peniaze navyše (swap CFD)
    fee_open: float | None = None
    fee_close: float | None = None
    extra_cost: float = 0.0
    #: back-adjust (U5.2, úloha 8): súčin skokov rollov, cez ktoré pozícia prešla (nový ≈ starý × `roll_scale`);
    #: výstup, max/min a posledný stop obchodu sú v mierke starého kontraktu (cena radu / `roll_scale`)
    roll_scale: float = 1.0
    #: počet rollov, cez ktoré pozícia prešla (`roll_held`, `_stop_moved`; súčin skokov môže dať presne 1.0)
    rolls_crossed: int = 0

    @property
    def is_long(self) -> bool:
        return self.direction is Direction.LONG

    @property
    def sign(self) -> float:
        return 1.0 if self.is_long else -1.0

    @property
    def points(self) -> float:
        return (self.exit - self.entry) * self.sign if self.exit is not None else 0.0


@dataclass
class EmulationResult:
    trades: list[EmuTrade]
    bars: int
    first_ms: int | None
    last_ms: int | None
    first_close: float | None
    last_close: float | None
    ambiguous: int
    chart_header: dict[str, Any] | None = None
    daily_closes: list[tuple[int, float]] = field(default_factory=list)
    #: vstupné ordery zamietnuté brokerom (unikátne `order_id`): dnes len vstup v okne rolovania (skip-roll, U5) —
    #: runner ich zruší a znova sa nepošlú
    rejected: int = 0
    #: fill v2 CFD: limitky za trhom pri prvom odoslaní vyplnené ako market so sklzom (unikátne `order_id`)
    limit_as_market: int = 0
    #: počet okien rolovania bez vstupov, ktoré beh použil (0 = skip-roll vypnutý alebo bez rolovania)
    roll_windows: int = 0
    #: v koľkých oknách rolovania broker zamietol aspoň jeden vstup — počet „signálov“ nezávislý od toho, či stratégia
    #: posiela nové `order_id` každý bar (sigma: stovky id na jeden signál; 40_C2 C2-10)
    rejected_windows: int = 0
    #: back-adjust (U5.2): vstupy zadané na starom kontrakte, ktoré broker zrušil na prvom bare nového kontraktu
    roll_cancelled: int = 0
    #: signály, ktorých vstup `EntrySizingEngine` vynechal, lebo strata na stope by prekročila riziko (§17): prvý bar
    #: súvislého radu barov s vynechaným vstupom; `skipped_risk_orders` = vynechané vstupné ordery (sigma: nové id
    #: každý bar), ako `rejected_windows` a `rejected`
    skipped_risk: int = 0
    skipped_risk_orders: int = 0
    #: back-adjust (U5.2, úloha 8): obchody držané cez aspoň jeden roll (výstup prepočítaný do mierky starého kontraktu)
    roll_held: int = 0


# --------------------------------------------------------------------------- #
# dáta
# --------------------------------------------------------------------------- #


def _window(m1, from_ms: int | None, to_ms: int | None):
    """Riadky 1m rámca s `from_ms <= date < to_ms`.

    Zoradený rámec (sklad sviečok je vždy zoradený) sa reže dvoma `searchsorted` bez masky cez všetky
    riadky — emulátor reže ten istý m1 4–5× na beh a test utnutia ho púšťa 11× (audit 11/2026, §5 bod 4).
    Nezoradený ide pôvodnou maskou; výsledok je v oboch prípadoch ten istý.
    """
    if from_ms is None and to_ms is None:
        return m1
    import pandas as pd

    dates = m1["date"]
    lo_ts = None if from_ms is None else pd.Timestamp(from_ms, unit="ms", tz="UTC")
    hi_ts = None if to_ms is None else pd.Timestamp(to_ms, unit="ms", tz="UTC")
    if dates.is_monotonic_increasing:
        lo = 0 if lo_ts is None else int(dates.searchsorted(lo_ts, side="left"))
        hi = len(dates) if hi_ts is None else int(dates.searchsorted(hi_ts, side="left"))
        return m1.iloc[lo:max(lo, hi)]
    df = m1
    if lo_ts is not None:
        df = df[df["date"] >= lo_ts]
    if hi_ts is not None:
        df = df[df["date"] < hi_ts]
    return df


class BarCache:
    """Bary z jedného 1m rámca, každý výrez `(TF, od, do)` poskladaný raz.

    Jeden beh emulátora si ho založí sám; kto púšťa viac behov nad tými istými dátami (`tester.robust`
    dva na okno, `tester.lookahead` jedenásť), podá ten istý `emulate(..., bars=...)` a zhodné výrezy
    (predhistória, graf, 1m detail) sa neskladajú znova. Zoznamy sú zdieľané — **nemeniť ich**.
    Utnutý beh má iný koniec okna, teda iný kľúč: nič z dát za utnutím sa mu z cache nedostane.
    """

    def __init__(self, m1) -> None:
        self.m1 = m1
        self._bars: dict[tuple[int, int | None, int | None], list[Bar]] = {}

    def bars(self, minutes: int, from_ms: int | None = None, to_ms: int | None = None) -> list[Bar]:
        key = (int(minutes), from_ms, to_ms)
        got = self._bars.get(key)
        if got is None:
            got = self._bars[key] = bars_from_frame(self.m1, minutes, from_ms, to_ms)
        return got


def bars_from_frame(m1, minutes: int, from_ms: int | None = None, to_ms: int | None = None) -> list[Bar]:
    """1m DataFrame (`date`, OHLCV) → uzavreté bary `minutes` zarovnané na epochu."""
    df = resample_ohlcv(_window(m1, from_ms, to_ms), minutes)
    ts = (df["date"].astype("datetime64[ns, UTC]").astype("int64") // 1_000_000).to_numpy()
    o, h, l, c, v = (df[k].astype(float).to_numpy() for k in ("open", "high", "low", "close", "volume"))
    return [Bar(time=int(ts[i]), open=float(o[i]), high=float(h[i]), low=float(l[i]), close=float(c[i]), volume=float(v[i]))
            for i in range(len(ts))]


#: Predhistória grafu pred oknom behu v baroch — ako Freqtrade `startup_candle_count` (`max(300, required_history)`),
#: aby prvý deň okna mal ATR, zóny a HTF okno ako na Freqtrade a naživo (audit N-CORE-3). C#: `McEmulator.WarmupBars`.
WARMUP_BARS = 300


def warmup_bars(m1, chart_tf: int, first_ms: int, n: int, *, bars: BarCache | None = None) -> list[Bar]:
    """Posledných `n` uzavretých barov grafu pred `first_ms` (víkendy a sviatky sa preskočia)."""
    step = chart_tf * MIN_MS
    lo = first_ms - 3 * n * step - 7 * 86_400_000
    if n <= 0:
        return []
    src = bars if bars is not None else BarCache(m1)
    return src.bars(chart_tf, lo, first_ms)[-n:]


def _seed_before(runner: MCRunner, m1, first_ms: int, log: Callable[[str], None],
                 points: list[tuple[int, float]] | None = None) -> None:
    """Indikátory s vlastnou predhistóriou z 1m dát pred prvým barom grafu (bez pohľadu dopredu). S `points`
    (`--roll-adjust on`) z radu `back_adjust` v mierke kontraktu prvého baru (`rolls.scale_to`, U5.2)."""
    warmup = getattr(runner.engine, "warmup", None)
    if warmup is None or not warmup.seeds:
        return
    before = _window(m1, first_ms - warmup.seed_span_ms, first_ms)
    if points:
        from ...core.rolls import scale_to

        before = scale_to(before, points, first_ms)
    got = seed_engine(runner.engine, before, first_ms)
    parts = [f"{n.name} @{n.tf_minutes}m {got.get(n.name, 0)}/{n.bars}" for n in warmup.seeds]
    log("predhistoria indikatorov z dat pred behom: " + ", ".join(parts))


# --------------------------------------------------------------------------- #
# broker
# --------------------------------------------------------------------------- #


def _entry_fill(sub: Bar, live: LiveOrder, first_minute: bool) -> float | None:
    """Cena vyplnenia vstupu v 1m sviečke, alebo None.

    Tri druhy vstupu:

    - **market** — plní sa na otvorení prvej minúty po signáli,
    - **limit** — čaká na *návrat* ceny k úrovni (long zospodu, short zhora),
    - **stop** — čaká na *prienik* úrovne (long nad ňu, short pod ňu). Je to zrkadlo
      limitky; pri ORB je to prirodzený vstup, lebo prerazenie hranice rangu je práve
      ten moment, na ktorý sa čaká.

    V oboch čakajúcich druhoch platí to isté pravidlo o medzere: keď je otvorenie minúty
    už za úrovňou, plní sa na otvorení (horšia cena, ale reálna), inak presne na úrovni.
    """
    price = float(live.plan.entry)
    if live.market:
        return sub.open if first_minute else None
    if live.stop:
        if live.is_long:
            if sub.open >= price:      # medzera cez úroveň — plní sa na otvorení
                return sub.open
            return price if sub.high >= price else None
        if sub.open <= price:
            return sub.open
        return price if sub.low <= price else None
    if live.is_long:
        if sub.open <= price:
            return sub.open
        return price if sub.low <= price else None
    if sub.open >= price:
        return sub.open
    return price if sub.high >= price else None


def _fees(trade: EmuTrade, fee: float) -> tuple[float, float]:
    """(poplatok vstupu, výstupu) ako podiel nominálu: bez fill v2 `fee` behu, výstup bez vlastného = vstupu.
    Jedna definícia pre `_net_pnl`, `rows_from_trades` aj C# `McEmulator.NetPnl` (33_A A14)."""
    fo = fee if trade.fee_open is None else trade.fee_open
    fc = fo if trade.fee_close is None else trade.fee_close
    return fo, fc


def _net_pnl(trade: EmuTrade, inst: InstrumentSpec, fee: float) -> float:
    """Zisk uzavretého obchodu po poplatku — to isté číslo ako `profit_abs` v `rows_from_trades`."""
    if trade.exit is None:
        return 0.0
    fo, fc = _fees(trade, fee)
    return trade_money(trade.entry, trade.exit, trade.qty, is_short=not trade.is_long, point_value=inst.point_value,
                       fee_open=fo, fee_close=fc).net - trade.extra_cost


def _exit_fill(sub: Bar, trade: EmuTrade, stop: float, tp: float) -> tuple[float, str, bool] | None:
    """(cena, dôvod, nerozhodnuteľné) alebo None. Pri SL aj TP v jednej minúte berie SL."""
    if trade.is_long:
        hit_sl = sub.low <= stop
        hit_tp = sub.high >= tp
        sl_px = min(stop, sub.open) if hit_sl else None
        tp_px = max(tp, sub.open) if hit_tp else None
    else:
        hit_sl = sub.high >= stop
        hit_tp = sub.low <= tp
        sl_px = max(stop, sub.open) if hit_sl else None
        tp_px = min(tp, sub.open) if hit_tp else None
    if not (hit_sl or hit_tp):
        return None
    if hit_sl:
        reason = "trailing_stop" if _stop_moved(stop, trade) else "stop_loss"
        return float(sl_px), reason, bool(hit_tp)
    return float(tp_px), "take_profit", False


def _stop_moved(stop: float, trade: EmuTrade) -> bool:
    """Posunul sa stop od pôvodného (`trailing_stop`)? Po rolle je stop v mierke nového kontraktu (`roll_scale`)."""
    if trade.rolls_crossed == 0:
        return stop != trade.stop_initial
    return abs(stop / trade.roll_scale - trade.stop_initial) > 1e-9 * max(1.0, abs(trade.stop_initial))


def _swap(trade: EmuTrade, fill: FillModel) -> None:
    """Swap CFD za každú noc (rollover 17:00 New York, v stredu trojnásobný) — peniaze navyše k nákladu obchodu."""
    if fill.cfd and fill.swap and trade.close_ms is not None:
        trade.extra_cost += fill.swap * trade.qty * fill.nights(trade.open_ms, trade.close_ms)


def _jump(jumps: Any, bar: Bar) -> dict[str, float]:
    """`roll_jump` pre `MCRunner.on_bar` len pri back-adjuste (`rolls.RollJumps`); inak nič — volanie je to isté ako
    pred U5.2 (testy si runner nahrádzajú vlastným `on_bar`)."""
    return {"roll_jump": jumps.at(bar.time)} if jumps is not None else {}


def _exit_minute(bar: Bar, detail: list[Bar] | None, step: int, to_ms: int | None) -> int:
    """Čas výstupu na close baru (`session_end`, `force_exit`): posledná reálna minúta baru (BUG 01, 13. 12. 2026).

    Konvencia ako pri výstupe z 1m detailu: čas = začiatok minúty, v ktorej sa plní, teda minúta, ktorej close je
    close baru. `bar.time` (otvorenie) dával výstup pred vstupom z detailu toho istého baru; `bar.time + step` by bol
    už začiatok ďalšieho baru (a pri dennom bare ďalší deň). Bar bez 1m detailu: `bar.time + step − 1 min`, ohraničené
    koncom dát `to_ms`, aby čas nebol za koncom okna (neúplný bar, 1w). C#: `McEmulator.ExitMinute`."""
    if detail:
        return detail[-1].time
    end = bar.time + step if to_ms is None else min(bar.time + step, to_ms)
    return max(bar.time, end - MIN_MS)


def _skipped(engine: Any) -> tuple[int, int]:
    """(signály, ordery) vynechané stropom straty doteraz — Python `EntrySizingEngine` aj C# engine cez most."""
    return int(getattr(engine, "skipped_risk", 0) or 0), int(getattr(engine, "skipped_risk_orders", 0) or 0)


def skipped_risk_keys(signals: int, orders: int, trades: int | None = None) -> dict[str, Any]:
    """Kľúče súhrnu behu s vynechanými vstupmi nad riziko; pri 0 žiadne, aby sa súhrn bez nich nezmenil.

    - `risk_untestable` = `"§17"` (SMERNICA §20), keď riziko testu vynechalo aspoň 1 signál a beh nemá obchod alebo
      vynechané signály sú aspoň `UNTESTABLE_SHARE` zo signálov a obchodov spolu.
    """
    if not (signals or orders):
        return {}
    out: dict[str, Any] = {"skipped_risk": signals, "skipped_risk_orders": orders}
    if trades is not None and signals and (trades == 0 or signals / (signals + trades) >= UNTESTABLE_SHARE):
        out["risk_untestable"] = "§17"
    return out


#: SMERNICA §20 (rozhodnutie používateľa 16. 12. 2026): podiel vynechaných signálov, od ktorého je beh netestovateľný
UNTESTABLE_SHARE = 0.5


def emulate(
    cfg: StrategyConfig,
    inst: InstrumentSpec,
    m1,
    chart_tf: int,
    *,
    from_ms: int | None = None,
    to_ms: int | None = None,
    log: Callable[[str], None] | None = None,
    should_stop: Callable[[], bool] | None = None,
    registry: DrawRegistry | None = None,
    spec=None,
    fee: float = 0.0,
    entry_delay: int = 0,
    observe: Callable[[Bar, Any], None] | None = None,
    bars: BarCache | None = None,
    fill: FillModel | None = None,
    blocked: list[tuple[int, int]] | None = None,
    skip_roll: str | None = "auto",
    roll_adjust: str | None = "off",
) -> tuple[EmulationResult, MCRunner]:
    """Prehrá stratégiu cez `MCRunner` s emulovaným brokerom MultiCharts.

    `m1` je 1m DataFrame (`date` UTC, OHLCV). Vracia výsledok a runner (kvôli kresbám).
    `fee` je poplatok na stranu ako v `rows_from_trades`; tu slúži len na zisk uzavretého
    obchodu pre denný limit výhier (Pine `strategy.closedtrades.profit` je po poplatku).
    `entry_delay` (test robustnosti, smernica): vstupné ordery stratégie dostane broker o toľko barov
    neskôr — zadanie aj zrušenie, ako latencia; 0 = presne ako platforma.
    `observe(bar, výstup)` sa zavolá po `on_bar` na každom bare okna (nie predhistórie) — len na čítanie,
    beh nemení (test utnutia dát `tester.lookahead`).
    `bars` je `BarCache` nad tým istým `m1` zdieľaná medzi behmi (len rýchlosť, výsledok je ten istý).
    `fill` = plnenie fill v2 (`tradebot.core.fill.model_for`, SMERNICA V2 §3); None = v1 (dnešné, golden testy).
    `blocked` = okná `[od, do)` v ms, v ktorých sa vstup neplní (deň rolovania a 1 seansa po ňom, `tradebot.core.rolls`);
    None = podľa `skip_roll` (`auto` predvolené: zapnuté pre stratégiu, ktorá číta predošlú seansu — `rolls.resolve`
    zo `spec` a `inst`, aby každá cesta k emulátoru dala tie isté obchody ako C#; `[]` alebo `skip_roll="off"` vypne).
    Vstup, ktorý by sa v okne vyplnil, broker **zamietne**: runner order zruší (`MCRunner.reject`), znova sa nepošle
    a po okne sa nevyplní (34_A A1).
    `roll_adjust` = `off` (predvolené tejto funkcie; vstupné body CLI, webapp a hubu dosadia `on`, U5.2 bod 6) | `on`
    (SMERNICA V2 U5.2): pri `on` a stratégii s `StrategySpec.roll_adjusted`
    dostane engine na prvom bare nového kontraktu `MarketContext.roll_jump` (`rolls.RollJumps`, aj v predhistórii
    grafu), predhistória indikátorov ide z `rolls.scale_to` a `skip_roll` „auto“ nedá okná. Ordery a fill ostávajú
    na surovom rade; čakajúci vstup zo starého kontraktu broker na prvom bare nového zruší (`roll_cancelled`, U5.2
    bod 5). Otvorenej pozícii emulátor a runner na tom bare prenásobia SL a TP skokom; obchod zapíše výstup v mierke
    starého kontraktu (cena / `EmuTrade.roll_scale`, `roll_held`, úloha 8 U5.2). Inak je `roll_jump` vždy 1.0.
    """
    out_log = log or (lambda _s: None)
    src = bars if bars is not None and bars.m1 is m1 else BarCache(m1)
    chart = src.bars(chart_tf, from_ms, to_ms)
    detail = src.bars(1, from_ms, to_ms)
    step = chart_tf * MIN_MS
    by_bar: dict[int, list[Bar]] = {}
    for b in detail:
        by_bar.setdefault(b.time // step * step, []).append(b)

    if fill is not None:   # test podľa smernice (fill v2): riziko na obchod natvrdo (`TEST_RISK_DOLLAR`)
        from ...core.entry_sizing import test_risk_config

        cfg = test_risk_config(cfg)
    runner = MCRunner(cfg, inst, chart_tf, spec=spec)
    from ...core.rolls import RollJumps, adjust_active

    adjusted = adjust_active(roll_adjust, getattr(runner.spec, "roll_adjusted", False))
    if blocked is None:
        from ...core.rolls import resolve as _rolls

        blocked = _rolls(skip_roll, runner.spec.key, inst, cfg, adjusted=adjusted)
    points: list[tuple[int, float]] = []
    if adjusted:
        from ...core.rolls import load_rolls, roll_points

        points = roll_points(load_rolls(inst))
        out_log(f"back-adjust pomerom: {len(points)} rollov, roll_jump na prvom bare nového kontraktu (SMERNICA V2 U5.2)")
    elif roll_adjust == "on":
        out_log(f"POZOR: --roll-adjust on, ale {runner.spec.key} nemá roll_adjusted - beh ide bez back-adjustu (off)")
    pre: list[Bar] = []
    if chart and from_ms is not None:
        pre = warmup_bars(m1, chart_tf, chart[0].time,
                          max(WARMUP_BARS, int(getattr(runner.engine, "required_history", 0) or 0)), bars=src)
    jumps: RollJumps | None = None
    if chart:
        _seed_before(runner, m1, pre[0].time if pre else chart[0].time, out_log, points)
        if points:
            jumps = RollJumps(points, pre[0].time if pre else chart[0].time, step)
    htf_bars: list[Bar] = []
    htf_closes: list[int] = []
    htf_pos = 0
    if runner.htf is not None and runner.spec.informative_tfs:
        htf_minutes = timeframe_minutes(runner.spec.informative_tfs(cfg)[0])
        htf_bars = src.bars(htf_minutes, pre[0].time if pre else from_ms, to_ms)
        htf_closes = [b.time + htf_minutes * MIN_MS for b in htf_bars]
    registry = registry if registry is not None else DrawRegistry()

    # Predhistória: engine vidí bary pred oknom, ale nič sa neobchoduje — ordery z nej broker nedostane
    # (ako `ready:false` v NinjaTraderi a MT5). Platný vstup engine po štarte okna pošle znova.
    for bar in pre:
        if htf_bars:
            end = bisect_right(htf_closes, bar.time + step)
            for hb in htf_bars[htf_pos:end]:
                runner.feed_htf(hb)
            htf_pos = max(htf_pos, end)
        registry.extend(runner.on_bar(bar, position_size=0.0, closed_trades=0, closed_trade_pnls=[],
                                      **_jump(jumps, bar)).drawings)
    if pre:
        runner.forget_orders()
        out_log(f"predhistoria grafu: {len(pre)} barov pred oknom (bez obchodov)")

    trades: list[EmuTrade] = []
    open_trade: EmuTrade | None = None
    active_stop = active_tp = 0.0
    pending_entries: list[LiveOrder] = []
    delayed: list[list[LiveOrder]] = []
    #: koľko uzavretých obchodov už runner dostal (`closed_trade_pnls` = len nové)
    reported = 0
    #: order poslednej otvorenej pozície - runner podľa neho prevezme SL/TP (N-CORE-2)
    filled_id: str | None = None
    ambiguous = 0
    rejected: set[str] = set()
    rejected_win: set[int] = set()
    #: vstupy zrušené na prvom bare nového kontraktu pri back-adjuste
    roll_cancelled = 0
    as_market: set[str] = set()
    #: ordery, ktoré broker už dostal (prvá minúta baru) — limitka za trhom sa posudzuje len pri prvom odoslaní
    sent: set[str] = set()
    from ...core.rolls import merge as _merge

    blocked = _merge(blocked or [])
    block_starts = [a for a, _b in blocked]
    if blocked:
        out_log(f"rolovanie: {len(blocked)} okien bez vstupov (deň rolovania + 1 seansa, SMERNICA V2 U5)")
    first_close = last_close = None
    if fill is not None and fill.cfd and not fill.swap:
        out_log(f"fill v2 {fill.instrument}: swap za noc nie je v konfigurácii (0) - obchody cez noc sú bez neho")
    varovanie = coverage_warning(fill, chart[0].time if chart else from_ms, (chart[-1].time + step) if chart else to_ms)
    if varovanie:
        out_log(varovanie)
    daily: dict[int, float] = {}
    out_log(f"emulacia MultiCharts: {len(chart)} barov {chart_tf}m, {len(detail)} 1m, {len(htf_bars)} HTF")

    #: vynechané vstupy nad riziko z predhistórie sa nerátajú (Python obal aj C# engine cez most, C# `SkippedRisk`)
    skipped0 = _skipped(runner.engine)
    exit_ms: int | None = None
    for i, bar in enumerate(chart):
        if should_stop is not None and should_stop():
            out_log("zrusene")
            break
        subs = by_bar.get(bar.time) or [bar]
        exit_ms = _exit_minute(bar, by_bar.get(bar.time), step, to_ms)
        roll_kw = _jump(jumps, bar)
        if roll_kw and roll_kw["roll_jump"] != 1.0 and open_trade is None:
            # back-adjust: vstup zadaný na starom kontrakte broker pri rolle zruší - na novom by sa vyplnil za cenu
            # starého (U5.2 bod 5, nález H1); runner ho odmietne ako vstup v okne skip-roll. Aj vstupy, ktoré
            # broker pri `entry_delay` ešte nedostal (C# `entry_delay` nemá).
            stare = {o.order_id for o in pending_entries} | {o.order_id for q in delayed for o in q}
            for order_id in stare:
                runner.reject(order_id)
            roll_cancelled += len(stare)
            pending_entries = [o for o in pending_entries if o.order_id not in stare]
            delayed = [[o for o in q if o.order_id not in stare] for q in delayed]
        if roll_kw and roll_kw["roll_jump"] != 1.0 and open_trade is not None:
            # back-adjust: pozícia drží starý kontrakt (naživo `OldContractCheck`); SL a TP sa na tomto bare plnia
            # v mierke nového radu, obchod si pamätá súčin skokov a výstup zapíše v mierke starého (úloha 8 U5.2)
            active_stop *= roll_kw["roll_jump"]
            active_tp *= roll_kw["roll_jump"]
            open_trade.roll_scale *= roll_kw["roll_jump"]
            open_trade.rolls_crossed += 1
        poslane = [o.order_id for o in pending_entries]

        # -- broker: vyplnenie orderov zadaných na predchádzajúcom bare -------------
        for k, sub in enumerate(subs):
            filled_now = False
            if blocked and open_trade is None and pending_entries:
                bi = bisect_right(block_starts, sub.time) - 1
                if bi >= 0 and sub.time < blocked[bi][1]:
                    # rolovanie: vstup v okne broker zamietne a runner ho zruší - po okne sa nevyplní (34_A A1)
                    rejected_win.add(bi)
                    for live in pending_entries:
                        rejected.add(live.order_id)
                        runner.reject(live.order_id)
                    pending_entries = []
            if open_trade is None and pending_entries and fill is not None:
                for live in pending_entries:
                    kind = "market" if live.market else "stop" if live.stop else "limit"
                    first_send = k == 0 and live.order_id not in sent
                    crossed = kind == "limit" and first_send and fill.limit_crossed(
                        sub.time, sub.open, is_long=live.is_long, price=float(live.plan.entry))
                    got = fill.entry(sub.time, sub.open, sub.high, sub.low, is_long=live.is_long, kind=kind,
                                     price=float(live.plan.entry), first_minute=(k == 0), first_send=first_send)
                    if got is None:
                        continue
                    px, filled_now = got
                    if crossed:
                        as_market.add(live.order_id)
                    open_trade = EmuTrade(
                        order_id=live.order_id, direction=live.direction, qty=float(live.plan.qty),
                        entry=px, open_ms=sub.time, stop_initial=float(live.plan.stop_loss),
                        take_profit=float(live.plan.take_profit), market=live.market,
                        stop_last=float(live.plan.stop_loss), max_price=px, min_price=px,
                        fee_open=fill.side_fee(px, maker=kind == "limit" and not crossed),
                    )
                    active_stop, active_tp = float(live.plan.stop_loss), float(live.plan.take_profit)
                    filled_id = live.order_id
                    pending_entries = []
                    if not filled_now and kind in ("limit", "stop"):
                        # Vstup uprostred minúty. Limitka: cena išla proti nej, SL za low/high minúty je zásah PO
                        # vyplnení (N-CORE-2). Stop vstup: poradie low/high v minúte nepoznáme - SL na opačnej strane
                        # sa berie konzervatívne ako zásah a minúta je nerozhodnuteľná (33_A A11).
                        hit = fill.exit(sub.time, sub.open, sub.high, sub.low, is_long=open_trade.is_long,
                                        stop=active_stop, tp=float("inf") if open_trade.is_long else float("-inf"))
                        if hit is not None and hit[1]:
                            ambiguous += int(kind == "stop")
                            open_trade.max_price = max(open_trade.max_price, sub.high)
                            open_trade.min_price = min(open_trade.min_price, sub.low)
                            open_trade.exit, open_trade.close_ms, open_trade.reason = hit[0], sub.time, "stop_loss"
                            open_trade.fee_close = fill.side_fee(hit[0], maker=False)
                            trades.append(open_trade)
                            open_trade = None
                    break
            elif open_trade is None and pending_entries:
                for live in pending_entries:
                    px = _entry_fill(sub, live, first_minute=(k == 0))
                    if px is None:
                        continue
                    open_trade = EmuTrade(
                        order_id=live.order_id, direction=live.direction, qty=float(live.plan.qty),
                        entry=px, open_ms=sub.time, stop_initial=float(live.plan.stop_loss),
                        take_profit=float(live.plan.take_profit), market=live.market,
                        stop_last=float(live.plan.stop_loss), max_price=px, min_price=px,
                    )
                    active_stop, active_tp = float(live.plan.stop_loss), float(live.plan.take_profit)
                    filled_now = px == sub.open  # limitka uprostred minúty: výstup až od ďalšej
                    filled_id = live.order_id
                    pending_entries = []
                    if not filled_now and not live.market and not live.stop:
                        # Limitka sa vyplnila cestou ceny proti nej (long: z open dolu k vstupu). Stop leží ďalej
                        # tým istým smerom, takže low / high minúty za ním je zásah PO vyplnení - jednoznačne
                        # (N-CORE-2). TP je na druhej strane a ten v tej minúte rozhodnúť nejde.
                        hit_sl = sub.low <= active_stop if open_trade.is_long else sub.high >= active_stop
                        if hit_sl:
                            open_trade.max_price = max(open_trade.max_price, sub.high)
                            open_trade.min_price = min(open_trade.min_price, sub.low)
                            open_trade.exit, open_trade.close_ms, open_trade.reason = active_stop, sub.time, "stop_loss"
                            trades.append(open_trade)
                            open_trade = None
                    break
            if open_trade is None:
                continue
            open_trade.max_price = max(open_trade.max_price, sub.high / open_trade.roll_scale)
            open_trade.min_price = min(open_trade.min_price, sub.low / open_trade.roll_scale)
            if open_trade.open_ms == sub.time and not filled_now:
                continue
            if fill is not None:
                h2 = fill.exit(sub.time, sub.open, sub.high, sub.low, is_long=open_trade.is_long, stop=active_stop,
                               tp=active_tp)
                if h2 is None:
                    continue
                px, is_sl, amb = h2
                px /= open_trade.roll_scale
                reason = ("trailing_stop" if _stop_moved(active_stop, open_trade) else "stop_loss") if is_sl else "take_profit"
                open_trade.fee_close = fill.side_fee(px, maker=not is_sl)
                ambiguous += int(amb)
                open_trade.exit, open_trade.close_ms, open_trade.reason = px, sub.time, reason
                open_trade.stop_last = active_stop / open_trade.roll_scale
                _swap(open_trade, fill)
                trades.append(open_trade)
                open_trade = None
                continue
            hit = _exit_fill(sub, open_trade, active_stop, active_tp)
            if hit is None:
                continue
            px, reason, amb = hit
            ambiguous += int(amb)
            open_trade.exit, open_trade.close_ms, open_trade.reason = px / open_trade.roll_scale, sub.time, reason
            open_trade.stop_last = active_stop / open_trade.roll_scale
            trades.append(open_trade)
            open_trade = None
        sent.update(poslane)

        # -- stratégia na close baru ---------------------------------------------
        # HTF bary uzavreté najneskôr v čase uzavretia tohto baru idú do feedera PRED
        # `on_bar` — tak ako v študii (`signal._feed_htf` pred `runner.on_bar`). Pine
        # offset [1] stráži feeder (`htf_window_opens`), nie poradie kŕmenia: pri grafe
        # väčšom než detekčný TF (10m/5m) okno potrebuje bar, ktorý sa uzavrel práve
        # počas tohto baru, a kŕmenie až po `on_bar` dávalo 0 okien.
        if htf_bars:
            end = bisect_right(htf_closes, bar.time + step)
            for hb in htf_bars[htf_pos:end]:
                runner.feed_htf(hb)
            htf_pos = max(htf_pos, end)
        position = open_trade.qty * open_trade.sign if open_trade is not None else 0.0
        out = runner.on_bar(bar, position_size=position, closed_trades=len(trades),
                            closed_trade_pnls=[_net_pnl(t, inst, fee) for t in trades[reported:]],
                            filled_order_id=filled_id, **roll_kw)
        reported = len(trades)
        for note in runner.roll_notes:
            out_log(note)
        runner.roll_notes.clear()
        registry.extend(out.drawings)
        if observe is not None:
            observe(bar, out)

        if out.close_session and open_trade is not None:
            # čas výstupu = posledná reálna minúta baru (BUG 01, 13. 12. 2026, `_exit_minute`)
            open_trade.exit, open_trade.close_ms, open_trade.reason = bar.close / open_trade.roll_scale, exit_ms, "session_end"
            open_trade.stop_last = active_stop / open_trade.roll_scale
            if fill is not None:
                # výstup v čase na close baru (MarketThisBar) so sklzom marketu; okno CFD podľa poslednej minúty baru
                # (bar 15:55-16:00 je ešte hlavná seansa), nie podľa nasledujúcej (33_A A10)
                open_trade.exit = fill.market(bar.time + step - MIN_MS, bar.close,
                                              buy=not open_trade.is_long) / open_trade.roll_scale
                open_trade.fee_close = fill.side_fee(open_trade.exit, maker=False)
                _swap(open_trade, fill)
            trades.append(open_trade)
            open_trade = None
        if open_trade is not None and out.exit_plan is not None:
            active_stop = float(out.exit_stop if out.exit_stop is not None else out.exit_plan.stop_loss)
            active_tp = float(out.exit_plan.take_profit)
        pending_entries = list(out.entries) if open_trade is None else []
        if runner.dead and pending_entries:
            pending_entries = [o for o in pending_entries if o.order_id not in runner.dead]
        if entry_delay > 0:
            # broker vidí stav orderov spred `entry_delay` barov; už vyplnený order sa znova neotvorí
            delayed.append(pending_entries)
            pending_entries = delayed.pop(0) if len(delayed) > entry_delay else []
            done = {t.order_id for t in trades} | ({open_trade.order_id} if open_trade is not None else set())
            pending_entries = [] if open_trade is not None else [o for o in pending_entries
                                                                 if o.order_id not in done and o.order_id not in runner.dead]

        if first_close is None:
            first_close = bar.close
        last_close = bar.close
        daily[bar.time // 86_400_000] = bar.close
        if i and i % 20000 == 0:
            out_log(f"  {i}/{len(chart)} barov, {len(trades)} obchodov")

    if open_trade is not None:  # koniec dát s otvorenou pozíciou -> zavrieť na poslednom close
        # čas = posledná reálna minúta posledného spracovaného baru (cena je jeho close), nie za koncom dát (A7)
        open_trade.exit, open_trade.close_ms, open_trade.reason = last_close / open_trade.roll_scale, exit_ms, "force_exit"
        open_trade.stop_last = active_stop / open_trade.roll_scale
        if fill is not None:
            open_trade.exit = fill.market(chart[-1].time + step - MIN_MS, last_close,
                                          buy=not open_trade.is_long) / open_trade.roll_scale
            open_trade.fee_close = fill.side_fee(open_trade.exit, maker=False)
            _swap(open_trade, fill)
        trades.append(open_trade)

    skipped_risk, skipped_orders = (a - b for a, b in zip(_skipped(runner.engine), skipped0))
    roll_held = sum(1 for t in trades if t.rolls_crossed > 0)
    out_log(f"hotovo: {len(trades)} obchodov, nerozhodnutelnych minut {ambiguous}"
            + (f", zamietnutych vstupov pri rolovani {len(rejected)} orderov v {len(rejected_win)} oknach" if rejected else "")
            + (f", limitiek za trhom vyplnenych ako market {len(as_market)}" if as_market else "")
            + (f", zrusenych vstupov na prvom bare noveho kontraktu {roll_cancelled}" if roll_cancelled else "")
            + (f", vynechanych signalov nad riziko {skipped_risk} ({skipped_orders} orderov)" if skipped_risk else "")
            + (f", obchodov drzanych cez roll {roll_held}" if roll_held else "")
            + (f" (fill v2 {fill.instrument})" if fill is not None else ""))
    result = EmulationResult(
        trades=trades, bars=len(chart), first_ms=chart[0].time if chart else None,
        last_ms=chart[-1].time if chart else None, first_close=first_close, last_close=last_close,
        ambiguous=ambiguous, daily_closes=[(d * 86_400_000, c) for d, c in sorted(daily.items())],
        rejected=len(rejected), limit_as_market=len(as_market), roll_windows=len(blocked),
        rejected_windows=len(rejected_win), roll_cancelled=roll_cancelled, skipped_risk=skipped_risk,
        skipped_risk_orders=skipped_orders, roll_held=roll_held,
    )
    return result, runner


# --------------------------------------------------------------------------- #
# výsledok v tvare Freqtrade behu
# --------------------------------------------------------------------------- #


def _iso(ms: int | None) -> str | None:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat() if ms is not None else None


def rows_from_trades(trades: list[EmuTrade], inst: InstrumentSpec, fee: float, leverage: float = 1.0) -> list[dict[str, Any]]:
    """Riadky ako `trades.json` z Freqtrade behu — históriu webapp číta jeden formát."""
    rows = []
    lev = max(float(leverage or 1.0), 1.0)
    for t in trades:
        if t.exit is None or t.close_ms is None:
            continue
        # peniaze obchodu: jedna definícia pre oba enginy (tradebot.core.money)
        f_open, f_close = _fees(t, fee)
        m = trade_money(t.entry, t.exit, t.qty, is_short=not t.is_long,
                        point_value=inst.point_value, fee_open=f_open, fee_close=f_close)
        profit = m.net - t.extra_cost
        stake = m.notional_open / lev
        rows.append({
            "open_date": _iso(t.open_ms), "close_date": _iso(t.close_ms),
            # 10 miest, nie 6: stop mimo mriežky ticku × lot 100 000 by inak stratil doláre
            "open_rate": round(t.entry, 10), "close_rate": round(t.exit, 10),
            "amount": t.qty, "point_value": float(inst.point_value),
            "stake_amount": round(stake, 4), "leverage": lev,
            "profit_abs": round(profit, 4), "profit_ratio": round(profit / stake, 6) if stake else 0.0,
            "exit_reason": t.reason, "enter_tag": t.order_id, "is_short": not t.is_long,
            "fee_open": f_open, "fee_close": f_close, "funding_fees": 0.0,
            "trade_duration": int((t.close_ms - t.open_ms) / MIN_MS),
            "initial_stop_loss_abs": t.stop_initial, "stop_loss_abs": t.stop_last,
            "initial_take_profit_abs": t.take_profit,
            "max_rate": t.max_price, "min_rate": t.min_price,
            "gross_abs": round(m.gross, 4), "fees_abs": round(m.fees + t.extra_cost, 4),
            "order_type": "market" if t.market else "limit",
        })
    return rows


def equity_series(rows: list[dict[str, Any]], wallet: float) -> list[list[Any]]:
    """Krivka `[čas, zisk obchodu %, kumulatívne %]` z uložených obchodov (percentá z peňaženky)."""
    out = []
    cum = 0.0
    for r in rows:
        p = float(r.get("profit_abs") or 0.0)
        cum += p
        out.append([r["close_date"], round(p / wallet * 100.0, 4), round(cum / wallet * 100.0, 4)])
    return out


def summarize(rows: list[dict[str, Any]], wallet: float, result: EmulationResult,
              currency: str = "USD") -> tuple[dict[str, Any], dict[str, Any]]:
    """(súhrn, série) s rovnakými kľúčmi ako `webapp.runner.result_from_zip`."""
    money = summary_money(rows, wallet)  # gross, objem, break-even, drawdown: tradebot.core.money
    equity = equity_series(rows, wallet)
    durations = [r["trade_duration"] for r in rows]
    avg_min = sum(durations) / len(durations) if durations else 0.0
    market_change = ((result.last_close / result.first_close - 1.0) * 100.0) if result.first_close and result.last_close else 0.0

    summary = {
        **money, "stake_currency": currency,
        "market_change_pct": round(market_change, 3),
        "backtest_start": _iso(result.first_ms), "backtest_end": _iso(result.last_ms),
        "holding_avg": f"{int(avg_min // 60)}:{int(avg_min % 60):02d}:00" if rows else "",
        "bars": result.bars, "ambiguous_minutes": result.ambiguous,
        # zamietnuté ordery (unikátne id) nie sú počet signálov - stratégia môže posielať nové id každý bar;
        # počet signálov približuje `rejected_roll_windows` (okná rolovania so zamietnutím)
        "rejected_orders": result.rejected, "rejected_roll_windows": result.rejected_windows,
        "limit_as_market": result.limit_as_market, "roll_windows": result.roll_windows,
        **({"roll_cancelled": result.roll_cancelled} if result.roll_cancelled else {}),   # pri off bez kľúča
        **skipped_risk_keys(result.skipped_risk, result.skipped_risk_orders, len(rows)),   # pri 0 bez kľúčov
        **({"roll_held": result.roll_held} if result.roll_held else {}),   # pri off bez kľúča
        "engine": "multicharts-emulator",
    }
    series = {
        "equity": equity,
        "market": [[_iso(ms), round((c / result.first_close - 1.0) * 100.0, 4)] for ms, c in result.daily_closes]
        if result.first_close else [],
    }
    return summary, series


def write_chart(runner: MCRunner, registry: DrawRegistry, result: EmulationResult, pair: str,
                timeframe: str, path: Path | str) -> dict[str, Any]:
    """Kresby behu v tom istom formáte ako `freqtrade.runner.export_chart` (`chart.json.gz`)."""
    objects = list(registry.objects())
    last = result.last_ms
    if last is not None and hasattr(runner.engine, "final_drawings"):
        from ...core import Bar as _Bar

        try:
            objects.extend(runner.engine.final_drawings(_Bar(time=last, open=result.last_close, high=result.last_close,
                                                             low=result.last_close, close=result.last_close, volume=0.0)))
        except Exception:  # noqa: BLE001 - záverečné kresby sú bonus, ale chyba v nich sa nesmie stratiť
            logging.getLogger(__name__).warning("%s: záverečné kresby (final_drawings) zlyhali, graf je bez nich",
                                                runner.spec.key, exc_info=True)
    dicts = objects_to_dicts(objects)
    counts: dict[str, int] = {}
    for d in dicts:
        counts[d["k"]] = counts.get(d["k"], 0) + 1
    data = {
        "version": 1, "strategy": runner.spec.key, "pair": pair, "timeframe": timeframe,
        "from_ms": result.first_ms, "to_ms": result.last_ms, "bars": result.bars, "counts": counts, "objects": dicts,
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if path.suffix == ".gz":
        with gzip.open(path, "wb", compresslevel=6) as fh:
            fh.write(raw)
    else:
        path.write_bytes(raw)
    return {k: v for k, v in data.items() if k != "objects"}
