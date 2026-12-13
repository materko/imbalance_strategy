"""Plnenie príkazov **fill v2** (SMERNICA V2 §3, zadanie U4) — Python aj C# (`TradeBot.Backtest.FillV2`) rovnako.

`v1` je dnešné plnenie emulátora MultiCharts (golden testy proti TradingView, porovnanie). `v2` ho nahrádza tam,
kde smernica hovorí, ako sa naozaj plní (m = 1m sviečka, O/H/L, T = tick):

**Futures** (MNQ, MYM, ES/MES, MGC, 6E, BTC perp):

| udalosť | podmienka v minúte | cena |
|---|---|---|
| long limit vstup P | L ≤ P − pass·T | P |
| short limit vstup P | H ≥ P + pass·T | P |
| long TP | H ≥ TP + pass·T | TP |
| short TP | L ≤ TP − pass·T | TP |
| long SL | L ≤ SL | min(SL, O) − slip·T |
| short SL | H ≥ SL | max(SL, O) + slip·T |
| long stop vstup E | H ≥ E | max(E, O) + slip·T |
| short stop vstup E | L ≤ E | min(E, O) − slip·T |
| market / výstup v čase | open | nákup O + slip·T, predaj O − slip·T |

Náklad `cost_ticks · T · hodnota bodu` na každú stranu (BTC: maker % pri limite a TP, taker % inak).

**CFD** (graf je bid, ask = bid + S; S podľa okna v čase New York — hlavná seansa 9:30–16:00, mimo nej S × off,
otvorenie 9:30–9:40 S × open a sklz navyše, ±5 min okolo správ `calendar_us.json` S × news a sklz navyše):

| udalosť | strana | podmienka | cena |
|---|---|---|---|
| long limit vstup P | nákup | L ≤ P − S | P |
| short limit vstup P | predaj | H ≥ P + pass_sell | P |
| long TP | predaj | H ≥ TP + pass_sell | TP |
| short TP | nákup | L ≤ TP − S | TP |
| long SL | predaj | L ≤ SL | min(SL, O) − slip_sl |
| short SL | nákup | H + S ≥ SL | max(SL, O + S) + slip_sl |
| long stop vstup E | nákup | H + S ≥ E | max(E, O + S) + slip_sl |
| short stop vstup E | predaj | L ≤ E | min(E, O) − slip_sl |
| market nákup / predaj | — | open | O + S + slip_mkt / O − slip_mkt |

Limit, ktorý je pri **prvom odoslaní** už za trhom (long P ≥ O + S, short P ≤ O v prvej minúte baru, v ktorom ho
broker dostal prvýkrát), sa vyplní **ako market so sklzom** (long O + S + slip_mkt, short O − slip_mkt; rozhodnutie
používateľa 29. 11. 2026 k `33_A` A2) — rovnako ako živý EA (`TradeBotExecutor.mqh`, „za trhom - posielam trhom“).
Limitka, ktorá už leží a otvorenie ďalšieho baru ju preskočí, sa plní normálne na úrovni (bez zlepšenia).
Futures limitka za trhom pri prvom odoslaní (long P ≥ O + tick, short P ≤ O − tick) je na burze marketable limit — NinjaTrader 8
ju posiela bez úpravy a burza ju vyplní hneď: cena `min(P, O + slip·T)` pri nákupe, `max(P, O − slip·T)` pri
predaji (40_C2 C2-9).
Swap za každý rollover 17:00 New York (DST podľa NY), v stredu trojnásobný, podľa konfigurácie, predvolene 0
s varovaním.

Obom: SL aj TP v tej istej minúte → SL; lepšia cena (price improvement) sa nepočíta. Výstup v čase (koniec seansy,
koniec dát) sa plní na close baru = open nasledujúcej minúty, so sklzom marketu. Hodnoty sú v `fill_v2.json`
(`tradebot.core.paths.FILL_V2_FILE`), nie v kóde.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Sequence
from zoneinfo import ZoneInfo

__all__ = ["FillModel", "model_for", "resolve", "load_table", "MODES", "DEFAULT_MODE", "news_events_ms",
           "news_coverage_ms", "coverage_warning"]

MODES = ("v1", "v2")
#: predvolené plnenie emulátora MultiCharts a C# jadra (rozhodnutie používateľa 29. 11. 2026); `v1` len výslovne
#: (golden testy proti TradingView, parita v1)
DEFAULT_MODE = "v2"
_NY = ZoneInfo("America/New_York")
_RTH = (9 * 60 + 30, 16 * 60)
_OPEN = (9 * 60 + 30, 9 * 60 + 40)
#: rollover swapu CFD: 17:00 New York (Po–Pi), v stredu trojnásobný (víkend)
_ROLL_NY = 17
_TRIPLE_WEEKDAY = 2


def load_table() -> dict[str, Any]:
    from .paths import FILL_V2_FILE

    return json.loads(FILL_V2_FILE.read_text(encoding="utf-8"))


def news_events_ms() -> tuple[int, ...]:
    """Časy udalostí `tester/calendar_us.json` (všetky typy) v UTC ms — okno ±5 min pre CFD."""
    from .paths import TESTER_DIR

    path = TESTER_DIR / "calendar_us.json"
    if not path.exists():
        return ()
    raw = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for blok in (raw.get("events") or {}).values():
        if not blok.get("time_et"):
            continue            # udalosť bez času by sa inak potichu posunula na 08:30 (33_A A6)
        vynimky = blok.get("times") or {}
        for d in blok.get("dates") or ():
            try:
                y, m, dd = (int(x) for x in d.split("-"))
            except ValueError:
                continue
            hh, mm = (vynimky.get(d) or blok["time_et"]).split(":")
            out.append(int(datetime(y, m, dd, int(hh), int(mm), tzinfo=_NY).timestamp() * 1000))
    return tuple(sorted(out))


_INT_FIELDS = ("swap_triple_weekday", "news_min")


def news_coverage_ms() -> tuple[int, int] | None:
    """`coverage` kalendára `calendar_us.json` ako UTC ms `[od, do)` (celé dni), alebo None."""
    from .paths import TESTER_DIR

    path = TESTER_DIR / "calendar_us.json"
    if not path.exists():
        return None
    cov = json.loads(path.read_text(encoding="utf-8")).get("coverage") or {}
    try:
        a = datetime.fromisoformat(str(cov["from"])).replace(tzinfo=_NY)
        b = datetime.fromisoformat(str(cov["to"])).replace(tzinfo=_NY)
    except (KeyError, ValueError):
        return None
    return int(a.timestamp() * 1000), int(b.timestamp() * 1000) + 86_400_000


def coverage_warning(fill: "FillModel | None", from_ms: int | None, to_ms: int | None) -> str | None:
    """Varovanie, keď beh CFD na fill v2 siaha mimo pokrytia kalendára správ — tam okno ±5 min chýba (S×news
    a sklz navyše sa neuplatnia), čo plnenie zlepšuje (33_A A6). None = v poriadku alebo nejde o CFD."""
    if fill is None or not fill.cfd:
        return None
    cov = news_coverage_ms()
    if cov is None:
        return f"fill v2 {fill.instrument}: kalendár správ tester/calendar_us.json chýba - okno správ sa neuplatní"
    lo, hi = cov
    out = []
    if from_ms is None or from_ms < lo:
        out.append("pred " + datetime.fromtimestamp(lo / 1000, _NY).date().isoformat())
    if to_ms is None or to_ms > hi:
        out.append("po " + datetime.fromtimestamp((hi - 1) / 1000, _NY).date().isoformat())
    if not out:
        return None
    return (f"fill v2 {fill.instrument}: beh siaha {' a '.join(out)}, kam kalendár správ (FOMC, CPI, NFP) nesiaha - "
            "tam sa okno správ (S×news, sklz navyše) neuplatní a plnenie je optimistickejšie")


@dataclass(frozen=True)
class FillModel:
    """Parametre fill v2 jedného nástroja. `kind` = `futures` alebo `cfd`."""

    kind: str
    instrument: str = ""
    tick: float = 0.0
    cost_ticks: float = 0.0
    slip_ticks: float = 0.0
    pass_ticks: float = 0.0
    cost_pct_maker: float = 0.0
    cost_pct_taker: float = 0.0
    slip_pct: float = 0.0
    spread: float = 0.0
    off_mult: float = 2.0
    pass_sell: float = 0.0
    slip_sl: float = 0.0
    slip_mkt: float = 0.0
    open_mult: float = 2.0
    open_slip: float = 0.0
    news_mult: float = 4.0
    news_slip: float = 0.0
    commission: float = 0.0
    swap: float = 0.0
    #: deň v týždni trojitého swapu (0 = pondelok … 4 = piatok); FX konvencia streda, indexy / kovy u brokera často
    #: piatok (`SYMBOL_SWAP_ROLLOVER3DAYS`) — na nástroj v `fill_v2.json` (40_C2 C2-6)
    swap_triple_weekday: int = _TRIPLE_WEEKDAY
    news_min: int = 5
    news: tuple[int, ...] = field(default=(), repr=False)

    # -- JSON (aj pre C#: `instrument_json(..., fill)`) -----------------------
    def to_dict(self) -> dict[str, Any]:
        d = {k: getattr(self, k) for k in self.__dataclass_fields__ if k != "news"}
        d["news"] = list(self.news)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "FillModel":
        known = {k: d[k] for k in cls.__dataclass_fields__ if k in d and k != "news"}
        return cls(**known, news=tuple(int(x) for x in d.get("news") or ()))

    # -- pomocné --------------------------------------------------------------
    @property
    def cfd(self) -> bool:
        return self.kind == "cfd"

    def _slip(self, price: float) -> float:
        return self.slip_ticks * self.tick + self.slip_pct * price

    def _pass(self) -> float:
        return self.pass_ticks * self.tick

    def window(self, ms: int) -> tuple[float, float]:
        """(S, sklz navyše) v minúte `ms` (CFD): správy > otvorenie NY > hlavná seansa > mimo seansy."""
        s = self.spread
        if self.news:
            import bisect

            i = bisect.bisect_left(self.news, ms)
            near = min((abs(ms - self.news[j]) for j in (i - 1, i) if 0 <= j < len(self.news)), default=None)
            if near is not None and near <= self.news_min * 60_000:
                return s * self.news_mult, self.news_slip
        t = datetime.fromtimestamp(ms / 1000, _NY)
        m = t.hour * 60 + t.minute
        if t.weekday() < 5 and _OPEN[0] <= m < _OPEN[1]:
            return s * self.open_mult, self.open_slip
        if t.weekday() < 5 and _RTH[0] <= m < _RTH[1]:
            return s, 0.0
        return s * self.off_mult, 0.0

    # -- vstup ----------------------------------------------------------------
    def limit_crossed(self, ms: int, o: float, *, is_long: bool, price: float) -> bool:
        """Limitka je pri odoslaní za trhom. CFD: long P ≥ ask = O + S, short P ≤ bid = O — EA ju pošle trhom.
        Futures: long P ≥ O + tick, short P ≤ O − tick (P == O je limitka na úrovni, plní sa pri prechode; 40_C2
        C2-12) — burza (NinjaTrader 8 limitku posiela tak, ako je) ju vyplní hneď za trh,
        nie horšie ako P (40_C2 C2-9)."""
        if not self.cfd:
            t = self.tick
            return (is_long and price >= o + t) or (not is_long and price <= o - t)
        s, _extra = self.window(ms)
        return (is_long and price >= o + s) or (not is_long and price <= o)

    def entry(self, ms: int, o: float, h: float, l: float, *, is_long: bool, kind: str, price: float,
              first_minute: bool, first_send: bool = False) -> tuple[float, bool] | None:
        """(cena, na otvorení?) alebo None (nevyplnené). `kind` = market / stop / limit; `first_minute` = prvá
        minúta baru; `first_send` = prvá minúta baru, v ktorom broker order dostal prvýkrát — CFD limitka za trhom
        sa vtedy vyplní ako market so sklzom (živý EA, 33_A A2)."""
        if kind == "market":
            if not first_minute:
                return None
            return self.market(ms, o, buy=is_long), True
        if self.cfd:
            s, extra = self.window(ms)
            if kind == "stop":
                if is_long:
                    if h + s >= price:
                        return max(price, o + s) + self.slip_sl + extra, o + s >= price
                    return None
                if l <= price:
                    return min(price, o) - self.slip_sl - extra, o <= price
                return None
            if first_send and ((is_long and price >= o + s) or (not is_long and price <= o)):
                return self.market(ms, o, buy=is_long), True
            if is_long:
                return (price, False) if l <= price - s else None
            return (price, False) if h >= price + self.pass_sell else None
        if kind == "stop":
            sl = self._slip(price)
            if is_long:
                return (max(price, o) + sl, o >= price) if h >= price else None
            return (min(price, o) - sl, o <= price) if l <= price else None
        if first_send and ((is_long and price >= o + self.tick) or (not is_long and price <= o - self.tick)):
            # futures: limitka za trhom pri prvom odoslaní = marketable limit na burze (NT8): ako market so sklzom,
            # ale nikdy horšie ako limit P (40_C2 C2-9)
            sl = self._slip(o)
            return (min(price, o + sl), True) if is_long else (max(price, o - sl), True)
        p = self._pass()
        if is_long:
            return (price, False) if l <= price - p else None
        return (price, False) if h >= price + p else None

    # -- výstup ---------------------------------------------------------------
    def exit(self, ms: int, o: float, h: float, l: float, *, is_long: bool, stop: float,
             tp: float) -> tuple[float, bool, bool] | None:
        """(cena, je to SL, nerozhodnuteľné) alebo None. SL aj TP v jednej minúte -> SL."""
        if self.cfd:
            s, extra = self.window(ms)
            if is_long:
                hit_sl = l <= stop
                hit_tp = h >= tp + self.pass_sell
                sl_px = min(stop, o) - self.slip_sl - extra
            else:
                hit_sl = h + s >= stop
                hit_tp = l <= tp - s
                sl_px = max(stop, o + s) + self.slip_sl + extra
        else:
            p = self._pass()
            if is_long:
                hit_sl = l <= stop
                hit_tp = h >= tp + p
                sl_px = min(stop, o) - self._slip(stop)
            else:
                hit_sl = h >= stop
                hit_tp = l <= tp - p
                sl_px = max(stop, o) + self._slip(stop)
        if hit_sl:
            return sl_px, True, hit_tp
        if hit_tp:
            return tp, False, False
        return None

    def market(self, ms: int, price: float, *, buy: bool) -> float:
        """Trhový príkaz (aj výstup v čase) na cene `price` (bid pri CFD)."""
        if self.cfd:
            s, extra = self.window(ms)
            return price + s + self.slip_mkt + extra if buy else price - self.slip_mkt - extra
        sl = self._slip(price)
        return price + sl if buy else price - sl

    # -- náklad ---------------------------------------------------------------
    def side_fee(self, price: float, *, maker: bool) -> float:
        """Náklad jednej strany ako podiel nominálu (pre `trade_money`): futures `cost_ticks · T / cena`,
        BTC maker / taker %, CFD provízia / cena (spread je už v cene plnenia)."""
        if price <= 0:
            return 0.0
        if self.cfd:
            return self.commission / price
        if self.cost_pct_maker or self.cost_pct_taker:
            return self.cost_pct_maker if maker else self.cost_pct_taker
        return self.cost_ticks * self.tick / price

    def nights(self, open_ms: int, close_ms: int) -> int:
        """Počet nocí swapu CFD: rollovery 17:00 New York (Po–Pi, DST podľa NY) s `open_ms < rollover ≤ close_ms`;
        rollover v deň `swap_triple_weekday` (predvolene streda) sa počíta trikrát (víkend), sobota a nedeľa nemajú
        žiadny (33_A A12, 40_C2 C2-6)."""
        from datetime import timedelta

        if close_ms <= open_ms:
            return 0
        d = datetime.fromtimestamp(open_ms / 1000, _NY).date()
        end = datetime.fromtimestamp(close_ms / 1000, _NY).date()
        n = 0
        while d <= end:
            if d.weekday() < 5:
                r = int(datetime(d.year, d.month, d.day, _ROLL_NY, tzinfo=_NY).timestamp() * 1000)
                if open_ms < r <= close_ms:
                    n += 3 if d.weekday() == self.swap_triple_weekday else 1
            d += timedelta(days=1)
        return n


def model_for(instrument_key: str, mode: str = "v2", *, news: Sequence[int] | None = None) -> FillModel | None:
    """Fill model nástroja pre `mode` (`v1` = None, dnešné plnenie). Nástroj bez riadku v tabuľke v2 = chyba."""
    if mode in (None, "", "v1"):
        return None
    if mode != "v2":
        raise ValueError(f"fill {mode!r}: {', '.join(MODES)}")
    t = load_table()
    excluded = (t.get("excluded") or {}).get(instrument_key)
    if excluded:
        raise ValueError(f"fill v2: nástroj {instrument_key} je z tabuľky vylúčený - {excluded}")
    if instrument_key in (t.get("futures") or {}):
        d = dict(t["futures"][instrument_key])
        return FillModel(kind="futures", instrument=instrument_key, **{k: float(v) for k, v in d.items()})
    if instrument_key in (t.get("cfd") or {}):
        d = {k: v for k, v in t["cfd"][instrument_key].items() if k != "as"}
        ev = tuple(news) if news is not None else news_events_ms()
        return FillModel(kind="cfd", instrument=instrument_key, news=ev,
                         **{k: (int(v) if k in _INT_FIELDS else float(v)) for k, v in d.items()})
    raise ValueError(f"fill v2: nástroj {instrument_key} nemá v tradebot/core/fill_v2.json parametre (SMERNICA V2 §3)")


def resolve(mode: str | None, instrument_key: str, *, log=None, news: Sequence[int] | None = None,
            ) -> tuple[FillModel | None, str]:
    """(model, efektívny režim) pre beh emulátora: `mode` None/"" = predvolený `DEFAULT_MODE` (v2). Výslovný v2 na
    nástroji bez parametrov je chyba; predvolený tam spadne na v1 s varovaním (`log`), aby beh nezlyhal — efektívny
    režim sa zapisuje do nastavení behu."""
    explicit = mode not in (None, "")
    m = mode if explicit else DEFAULT_MODE
    if m == "v1":
        return None, "v1"
    try:
        return model_for(instrument_key, m, news=news), "v2"
    except ValueError as exc:
        if explicit:
            raise
        if log is not None:
            log(f"{exc} - beh ide na fill v1")
        return None, "v1"
