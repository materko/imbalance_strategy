"""Feature Engine (P2): centrálna knižnica trhových premenných.

- Každá premenná má meno, definíciu, parametre, potrebnú históriu, čas dostupnosti, jednotku a verziu.
- Premenná sa počíta len z baru a barov pred ním, takže hodnota je známa pri zatvorení baru.
- Čas sviečky (`date`) je otvorenie baru v UTC; zatvorenie je `date` + TF.
- Vyšší TF sa skladá z 1m cez `tradebot.core.candles.resample_ohlcv` a použije sa až po zatvorení svojho baru.
- Časové premenné počítajú v čase New York (seansa CME a NYSE).
- VWAP z OHLCV je aproximácia z typickej ceny baru, footprint ani bid/ask delta sa nevytvárajú.
- Medzitrhová premenná berie bar druhého trhu až po jeho zatvorení a najviac `stale` minút starý (inak NaN).
- Premenné režimu sú kauzálne: hranice sú z kĺzavých percentilov, nie z celého obdobia.
- Nová premenná sa pridá dekorátorom `@feature` v module alebo v `tester/research/plugins/`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
import pandas as pd

from tradebot.core.candles import resample_ohlcv, timeframe_minutes

__all__ = ["Feature", "REGISTRY", "feature", "get", "catalog", "Frame", "NY", "PRICE_SOURCES", "XM_FEATURES"]

NY = "America/New_York"
PRICE_SOURCES = ("open", "high", "low", "close", "volume", "hl2", "hlc3", "ohlc4")


@dataclass(frozen=True)
class Feature:
    name: str
    func: Callable[..., pd.Series]
    group: str
    unit: str
    params: dict[str, Any] = field(default_factory=dict)
    #: potrebná história v baroch pre parametre (zahrievanie)
    history: Callable[[dict[str, Any]], int] = lambda p: 0
    version: int = 1
    description: str = ""
    #: kedy je hodnota známa: `close` = pri zatvorení baru
    available: str = "close"
    #: `minutes` = história je v 1m baroch a na TF experimentu sa delí (premenné dňa a týždňa)
    history_unit: str = "bars"
    #: dlhšia história len pre vylúčenie udalosti s rolovaním v zahriatí (premenné predošlého dňa a týždňa, audit A4)
    roll_history: Callable[[dict[str, Any]], int] | None = None

    def bars_of_history(self, params: dict[str, Any], tf_minutes: int, *, roll: bool = False) -> int:
        """Potrebná história v baroch TF `tf_minutes`; `roll` berie `roll_history`, keď ju premenná má."""
        fn = self.roll_history if roll and self.roll_history is not None else self.history
        h = int(fn({**self.params, **params}))
        return int(np.ceil(h / max(int(tf_minutes), 1))) if self.history_unit == "minutes" else h

    def describe(self) -> dict[str, Any]:
        return {"name": self.name, "group": self.group, "unit": self.unit, "params": self.params,
                "history_default": int(self.history(dict(self.params))), "version": self.version,
                "available": self.available, "description": self.description}


REGISTRY: dict[str, Feature] = {}


def feature(name: str, *, group: str, unit: str, params: dict[str, Any] | None = None,
            history: Callable[[dict[str, Any]], int] | None = None, version: int = 1, description: str = "",
            history_unit: str = "bars", roll_history: Callable[[dict[str, Any]], int] | None = None):
    """Zaregistruje premennú. Funkcia dostane `Frame` a parametre a vráti `Series` s indexom barov."""
    def wrap(fn: Callable[..., pd.Series]) -> Callable[..., pd.Series]:
        if name in REGISTRY and REGISTRY[name].func is not fn:
            raise ValueError(f"premenná {name!r} už existuje")
        REGISTRY[name] = Feature(name, fn, group, unit, dict(params or {}), history or (lambda p: 0), version,
                                 description or (fn.__doc__ or "").strip().splitlines()[0] if (description or fn.__doc__) else "",
                                 history_unit=history_unit, roll_history=roll_history)
        return fn
    return wrap


def get(name: str) -> Feature:
    try:
        return REGISTRY[name]
    except KeyError:
        raise KeyError(f"neznáma premenná {name!r}") from None


def catalog() -> list[dict[str, Any]]:
    return [REGISTRY[k].describe() for k in sorted(REGISTRY)]


def _key(name: str, params: dict[str, Any]) -> tuple:
    return (name, tuple(sorted((k, str(v)) for k, v in params.items())))


class Frame:
    """Bary jedného trhu a TF s vyrovnávacou pamäťou premenných.

    - `bars`: stĺpce `date` (otvorenie, UTC), `open`, `high`, `low`, `close`, `volume`, vzostupne.
    - `m1`: 1m sviečky toho istého obdobia (pre vyšší TF a vstup s latenciou).
    """

    def __init__(self, bars: pd.DataFrame, *, tf_minutes: int, m1: pd.DataFrame | None = None):
        self.bars = bars.reset_index(drop=True)
        self.tf_minutes = int(tf_minutes)
        self.m1 = m1
        self.close_time = self.bars["date"] + pd.Timedelta(minutes=self.tf_minutes)
        self._cache: dict[tuple, pd.Series] = {}
        self._ny: pd.Series | None = None
        self._htf: dict[int, Frame] = {}
        #: Frame-y iných trhov v tom istom TF (medzitrhové premenné, Cross-Market Engine)
        self.others: dict[str, Frame] = {}
        #: najväčší vek hodnoty druhého trhu v minútach (predvolene jeden bar tohto TF)
        self.stale_minutes = int(tf_minutes)

    def __len__(self) -> int:
        return len(self.bars)

    @property
    def ny(self) -> pd.Series:
        if self._ny is None:
            self._ny = self.bars["date"].dt.tz_convert(NY)
        return self._ny

    def series(self, name: str, **params: Any) -> pd.Series:
        """Hodnota premennej na každom bare (NaN, kým nie je dosť histórie)."""
        if name in PRICE_SOURCES and not params:
            return _source(self, name)
        f = get(name)
        p = {**f.params, **params}
        unknown = set(p) - set(f.params)
        if unknown:
            raise ValueError(f"premenná {name}: neznáme parametre {sorted(unknown)}")
        k = _key(name, p)
        if k not in self._cache:
            s = f.func(self, **p)
            s = pd.Series(np.asarray(s, dtype="float64"), index=self.bars.index, name=name)
            self._cache[k] = s
        return self._cache[k]

    def history(self, name: str, **params: Any) -> int:
        if name in PRICE_SOURCES:
            return 0
        return get(name).bars_of_history(params, self.tf_minutes)

    def higher(self, tf: str) -> "Frame":
        """Frame vyššieho TF poskladaný z 1m (alebo z barov, ak 1m chýba)."""
        m = timeframe_minutes(tf)
        if m <= self.tf_minutes:
            raise ValueError(f"vyšší TF {tf} musí byť dlhší ako {self.tf_minutes}m")
        if m not in self._htf:
            src = self.m1 if self.m1 is not None else self.bars
            if self.m1 is None and m % self.tf_minutes:
                raise ValueError(f"TF {tf} sa nedá poskladať z {self.tf_minutes}m")
            self._htf[m] = Frame(resample_ohlcv(src, m), tf_minutes=m, m1=self.m1)
        return self._htf[m]

    def series_htf(self, tf: str, name: str, **params: Any) -> pd.Series:
        """Hodnota premennej vyššieho TF, ktorá je známa pri zatvorení baru tohto TF.

        - Bar vyššieho TF sa použije až od svojho zatvorenia (`date` + TF), nedokončený bar nikdy.
        """
        hf = self.higher(tf)
        vals = hf.series(name, **params)
        right = pd.DataFrame({"avail": hf.close_time.to_numpy(dtype="datetime64[ns]"), "v": vals.to_numpy()}).sort_values("avail")
        left = pd.DataFrame({"t": self.close_time.to_numpy(dtype="datetime64[ns]"), "i": np.arange(len(self))})
        m = pd.merge_asof(left, right, left_on="t", right_on="avail", direction="backward", allow_exact_matches=True)
        return pd.Series(m.sort_values("i")["v"].values, index=self.bars.index)

    def series_other(self, market: str, name: str, tf: str | None = None, **params: Any) -> pd.Series:
        """Hodnota premennej iného trhu známa pri zatvorení baru tohto trhu.

        - Bar druhého trhu sa použije od svojho zatvorenia; hodnota staršia ako `stale_minutes` je NaN.
        """
        if market not in self.others:
            raise KeyError(f"druhý trh {market!r} nie je načítaný (uzol s `market` alebo parameter `other`)")
        of = self.others[market]
        vals = of.series_htf(tf, name, **params) if tf else of.series(name, **params)
        right = pd.DataFrame({"avail": of.close_time.to_numpy(dtype="datetime64[ns]"), "v": vals.to_numpy()})
        left = pd.DataFrame({"t": self.close_time.to_numpy(dtype="datetime64[ns]"), "i": np.arange(len(self))})
        m = pd.merge_asof(left, right.sort_values("avail"), left_on="t", right_on="avail", direction="backward",
                          tolerance=pd.Timedelta(minutes=self.stale_minutes), allow_exact_matches=True)
        return pd.Series(m.sort_values("i")["v"].to_numpy(), index=self.bars.index)

    # -- pomocné časové polia ------------------------------------------------ #
    @property
    def minute_of_day(self) -> pd.Series:
        return self.ny.dt.hour * 60 + self.ny.dt.minute

    @property
    def trading_day(self) -> pd.Series:
        """Obchodný deň CME (seansa od 18:00 New York patrí nasledujúcemu dňu)."""
        return (self.ny + pd.Timedelta(hours=6)).dt.date

    @property
    def rth(self) -> pd.Series:
        m = self.minute_of_day
        return (m >= 570) & (m < 960) & (self.ny.dt.day_of_week < 5)


def session_length(fr: Frame) -> int:
    """Medián počtu barov na obchodný deň CME v rámci (§8.1, horizont v seansách).

    - Obchodný deň je `Frame.trading_day` (seansa od 18:00 New York); BTC tak dostane 24-hodinové dni.
    - Medián meria skutočné bary: denná prestávka CME 16:15 až 16:30 (ES a MNQ do 25. 6. 2021) a riedke 1m dáta sa prejavia.
    - Jedna hodnota platí pre celý rámec (trh × TF × obdobie); po rokoch sa skutočná dĺžka líši, pri riedkych 1m dátach až o 10 % (MYM 2019).
    """
    if not len(fr.bars):
        return 0
    return int(round(float(pd.Series(fr.trading_day.to_numpy()).value_counts().median())))


def _source(fr: Frame, name: str) -> pd.Series:
    b = fr.bars
    if name in ("open", "high", "low", "close", "volume"):
        return b[name].astype(float)
    if name == "hl2":
        return (b["high"] + b["low"]) / 2
    if name == "hlc3":
        return (b["high"] + b["low"] + b["close"]) / 3
    if name == "ohlc4":
        return (b["open"] + b["high"] + b["low"] + b["close"]) / 4
    raise KeyError(name)


def _src(fr: Frame, source: str) -> pd.Series:
    return fr.series(source)


def _ma(fr: Frame, kind: str, source: str, length: int) -> pd.Series:
    return fr.series(kind, source=source, length=int(length))


def _nan_head(s: pd.Series, n: int) -> pd.Series:
    s = s.copy()
    s.iloc[: max(int(n) - 1, 0)] = np.nan
    return s


def _windows(x: np.ndarray, n: int) -> np.ndarray:
    return np.lib.stride_tricks.sliding_window_view(x, n)


def _rolling_dot(s: pd.Series, w: np.ndarray) -> pd.Series:
    """Vážený súčet posledných `len(w)` hodnôt (najstaršia prvá)."""
    n = len(w)
    x = s.to_numpy(dtype="float64")
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        out[n - 1:] = _windows(x, n) @ w
    return pd.Series(out, index=s.index)


def _rma(x: pd.Series, n: int) -> pd.Series:
    """Wilderov priemer ako Pine `ta.rma`: začne z SMA prvých `n` platných hodnôt, potom alfa 1 / n."""
    v = x.to_numpy(dtype="float64").copy()
    ok = np.flatnonzero(~np.isnan(v))
    out = np.full(len(v), np.nan)
    if len(ok) < n:
        return pd.Series(out, index=x.index)
    first = ok[0]
    seed = first + n - 1
    v[:seed] = np.nan
    v[seed] = np.nanmean(x.to_numpy(dtype="float64")[first:seed + 1])
    out = pd.Series(v, index=x.index).ewm(alpha=1.0 / n, adjust=False, ignore_na=True).mean()
    out.iloc[:seed] = np.nan
    return out


_L = {"source": "close", "length": 20}


def _h(mult: float = 1.0, add: int = 0):
    return lambda p: int(mult * int(p.get("length", 0))) + add


# -- 5.1 cenové ------------------------------------------------------------- #

@feature("change", group="price", unit="points", params={"source": "close", "length": 1}, history=_h(1, 1))
def _change(fr, source, length):
    """Absolútna zmena ceny za `length` barov."""
    s = _src(fr, source)
    return s - s.shift(int(length))


@feature("pct_change", group="price", unit="pct", params={"source": "close", "length": 1}, history=_h(1, 1))
def _pct_change(fr, source, length):
    """Percentuálna zmena ceny za `length` barov."""
    s = _src(fr, source)
    return (s / s.shift(int(length)) - 1) * 100


@feature("log_return", group="price", unit="ratio", params={"source": "close", "length": 1}, history=_h(1, 1))
def _log_return(fr, source, length):
    """Logaritmický výnos za `length` barov."""
    s = _src(fr, source)
    return np.log(s / s.shift(int(length)))


@feature("range", group="price", unit="points")
def _range(fr):
    """Rozsah sviečky high − low."""
    return fr.bars["high"] - fr.bars["low"]


@feature("body", group="price", unit="points")
def _body(fr):
    """Veľkosť tela |close − open|."""
    return (fr.bars["close"] - fr.bars["open"]).abs()


@feature("upper_wick", group="price", unit="points")
def _upper_wick(fr):
    """Horný knôt high − max(open, close)."""
    b = fr.bars
    return b["high"] - np.maximum(b["open"], b["close"])


@feature("lower_wick", group="price", unit="points")
def _lower_wick(fr):
    """Dolný knôt min(open, close) − low."""
    b = fr.bars
    return np.minimum(b["open"], b["close"]) - b["low"]


@feature("close_location", group="price", unit="ratio")
def _close_location(fr):
    """Poloha close v rozsahu sviečky (0 = low, 1 = high)."""
    b = fr.bars
    r = (b["high"] - b["low"]).replace(0, np.nan)
    return (b["close"] - b["low"]) / r


@feature("gap", group="price", unit="points")
def _gap(fr):
    """Gap open baru voči close predošlého baru."""
    return fr.bars["open"] - fr.bars["close"].shift(1)


@feature("day_gap", group="price", unit="points", history=lambda p: 2000, history_unit="minutes",
         roll_history=lambda p: _PREV_DAY_SPAN)
def _day_gap(fr):
    """Gap prvého baru obchodného dňa voči close predošlého obchodného dňa; platí celý deň."""
    td = fr.trading_day
    first_open = fr.bars["open"].groupby(td).transform("first")
    last_close = fr.bars["close"].groupby(td).last()
    prev = pd.Series(td.map(last_close.shift(1)), index=fr.bars.index).astype(float)
    return first_open - prev


@feature("dist_high", group="price", unit="points", params={"length": 100}, history=_h())
def _dist_high(fr, length):
    """Vzdialenosť close od maxima high za `length` barov (≤ 0)."""
    return fr.bars["close"] - fr.bars["high"].rolling(int(length), min_periods=int(length)).max()


@feature("dist_low", group="price", unit="points", params={"length": 100}, history=_h())
def _dist_low(fr, length):
    """Vzdialenosť close od minima low za `length` barov (≥ 0)."""
    return fr.bars["close"] - fr.bars["low"].rolling(int(length), min_periods=int(length)).min()


# -- 5.2 trendové ----------------------------------------------------------- #

@feature("sma", group="trend", unit="price", params=_L, history=_h())
def _sma(fr, source, length):
    """Jednoduchý kĺzavý priemer."""
    n = int(length)
    return _src(fr, source).rolling(n, min_periods=n).mean()


@feature("ema", group="trend", unit="price", params=_L, history=_h(3))
def _ema(fr, source, length):
    """Exponenciálny priemer (alfa 2 / (n + 1)), prvých n − 1 barov NaN."""
    n = int(length)
    return _nan_head(_src(fr, source).ewm(span=n, adjust=False).mean(), n)


@feature("wma", group="trend", unit="price", params=_L, history=_h())
def _wma(fr, source, length):
    """Lineárne vážený priemer."""
    n = int(length)
    w = np.arange(1, n + 1, dtype="float64")
    return _rolling_dot(_src(fr, source), w / w.sum())


@feature("rma", group="trend", unit="price", params=_L, history=_h(3))
def _rma_f(fr, source, length):
    """Wilderov priemer (alfa 1 / n)."""
    return _rma(_src(fr, source), int(length))


@feature("vwma", group="trend", unit="price", params=_L, history=_h())
def _vwma(fr, source, length):
    """Objemovo vážený priemer."""
    n = int(length)
    v = fr.bars["volume"].astype(float)
    num = (_src(fr, source) * v).rolling(n, min_periods=n).sum()
    return num / v.rolling(n, min_periods=n).sum().replace(0, np.nan)


@feature("ma_slope", group="trend", unit="points", params={"kind": "sma", "source": "close", "length": 20, "lag": 1},
         history=lambda p: 3 * int(p["length"]) + int(p["lag"]))
def _ma_slope(fr, kind, source, length, lag):
    """Sklon priemeru: priemer − priemer pred `lag` barmi."""
    m = _ma(fr, kind, source, length)
    return m - m.shift(int(lag))


@feature("linreg", group="trend", unit="price", params=_L, history=_h())
def _linreg(fr, source, length):
    """Hodnota lineárnej regresie na poslednom bare okna."""
    n = int(length)
    x = np.arange(n, dtype="float64")
    xc = x - x.mean()
    sxx = float((xc ** 2).sum()) or 1.0
    mean = _src(fr, source).rolling(n, min_periods=n).mean()
    slope = _rolling_dot(_src(fr, source), xc / sxx)
    return mean + slope * xc[-1]


@feature("linreg_slope", group="trend", unit="points", params=_L, history=_h())
def _linreg_slope(fr, source, length):
    """Sklon lineárnej regresie za bar."""
    n = int(length)
    xc = np.arange(n, dtype="float64") - (n - 1) / 2
    return _rolling_dot(_src(fr, source), xc / float((xc ** 2).sum() or 1.0))


@feature("tr", group="volatility", unit="points", history=lambda p: 1)
def _tr(fr):
    """True Range."""
    b = fr.bars
    pc = b["close"].shift(1)
    return pd.concat([b["high"] - b["low"], (b["high"] - pc).abs(), (b["low"] - pc).abs()], axis=1).max(axis=1, skipna=False) \
        .fillna(b["high"] - b["low"])


def _dm(fr, length):
    b = fr.bars
    up = b["high"].diff()
    dn = -b["low"].diff()
    plus = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=b.index)
    minus = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=b.index)
    atr = fr.series("atr", length=length)
    n = int(length)
    return 100 * _rma(plus, n) / atr, 100 * _rma(minus, n) / atr


@feature("plus_di", group="trend", unit="index", params={"length": 14}, history=_h(3))
def _plus_di(fr, length):
    """+DI (Wilder)."""
    return _dm(fr, length)[0]


@feature("minus_di", group="trend", unit="index", params={"length": 14}, history=_h(3))
def _minus_di(fr, length):
    """−DI (Wilder)."""
    return _dm(fr, length)[1]


@feature("adx", group="trend", unit="index", params={"length": 14}, history=_h(6))
def _adx(fr, length):
    """ADX (Wilder)."""
    p, m = _dm(fr, length)
    dx = 100 * (p - m).abs() / (p + m).replace(0, np.nan)
    return _rma(dx, int(length))


@feature("donchian_high", group="trend", unit="price", params={"length": 20}, history=_h())
def _dch(fr, length):
    """Maximum high za `length` barov vrátane aktuálneho."""
    n = int(length)
    return fr.bars["high"].rolling(n, min_periods=n).max()


@feature("donchian_low", group="trend", unit="price", params={"length": 20}, history=_h())
def _dcl(fr, length):
    """Minimum low za `length` barov vrátane aktuálneho."""
    n = int(length)
    return fr.bars["low"].rolling(n, min_periods=n).min()


@feature("donchian_mid", group="trend", unit="price", params={"length": 20}, history=_h())
def _dcm(fr, length):
    """Stred Donchianovho kanála."""
    return (fr.series("donchian_high", length=length) + fr.series("donchian_low", length=length)) / 2


def _supertrend(fr, length, mult):
    b = fr.bars
    atr = fr.series("atr", length=length).to_numpy()
    hl2 = ((b["high"] + b["low"]) / 2).to_numpy()
    close = b["close"].to_numpy()
    n = len(b)
    up = hl2 - mult * atr
    dn = hl2 + mult * atr
    line = np.full(n, np.nan)
    trend = np.full(n, np.nan)
    fu, fd, t = np.nan, np.nan, 1.0
    for i in range(n):
        if np.isnan(atr[i]):
            continue
        if np.isnan(fu):
            fu, fd = up[i], dn[i]
        else:
            fu = max(up[i], fu) if close[i - 1] > fu else up[i]
            fd = min(dn[i], fd) if close[i - 1] < fd else dn[i]
        if t == 1.0 and close[i] < fu:
            t = -1.0
        elif t == -1.0 and close[i] > fd:
            t = 1.0
        trend[i] = t
        line[i] = fu if t == 1.0 else fd
    return line, trend


@feature("supertrend", group="trend", unit="price", params={"length": 10, "mult": 3.0}, history=_h(3))
def _st_line(fr, length, mult):
    """Čiara Supertrendu."""
    return _supertrend(fr, int(length), float(mult))[0]


@feature("supertrend_dir", group="trend", unit="sign", params={"length": 10, "mult": 3.0}, history=_h(3))
def _st_dir(fr, length, mult):
    """Smer Supertrendu (+1 rast, −1 pokles)."""
    return _supertrend(fr, int(length), float(mult))[1]


@feature("dist_ma", group="trend", unit="points", params={"kind": "sma", "source": "close", "length": 20},
         history=_h(3))
def _dist_ma(fr, kind, source, length):
    """Vzdialenosť close od priemeru."""
    return fr.bars["close"] - _ma(fr, kind, source, length)


@feature("dist_ma_atr", group="trend", unit="atr", params={"kind": "sma", "source": "close", "length": 20, "atr": 14},
         history=_h(3))
def _dist_ma_atr(fr, kind, source, length, atr):
    """Vzdialenosť close od priemeru v ATR."""
    return fr.series("dist_ma", kind=kind, source=source, length=length) / fr.series("atr", length=atr)


@feature("ma_spread", group="trend", unit="points", params={"kind": "ema", "source": "close", "fast": 20, "slow": 50},
         history=lambda p: 3 * int(p["slow"]))
def _ma_spread(fr, kind, source, fast, slow):
    """Vzdialenosť rýchleho a pomalého priemeru."""
    return _ma(fr, kind, source, fast) - _ma(fr, kind, source, slow)


# -- 5.3 momentum ----------------------------------------------------------- #

@feature("rsi", group="momentum", unit="index", params={"source": "close", "length": 14}, history=_h(4))
def _rsi(fr, source, length):
    """RSI (Wilder)."""
    d = _src(fr, source).diff()
    n = int(length)
    up = _rma(d.clip(lower=0), n)
    dn = _rma((-d).clip(lower=0), n)
    rs = up / dn.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    out[(dn == 0) & up.notna()] = 100.0
    return out.where(d.notna())


@feature("roc", group="momentum", unit="pct", params={"source": "close", "length": 10}, history=_h(1, 1))
def _roc(fr, source, length):
    """Rate of change v percentách."""
    return fr.series("pct_change", source=source, length=length)


@feature("momentum", group="momentum", unit="points", params={"source": "close", "length": 10}, history=_h(1, 1))
def _momentum(fr, source, length):
    """Momentum: cena − cena pred `length` barmi."""
    return fr.series("change", source=source, length=length)


def _macd(fr, source, fast, slow, signal):
    m = fr.series("ema", source=source, length=fast) - fr.series("ema", source=source, length=slow)
    sig = _nan_head(m.ewm(span=int(signal), adjust=False).mean(), int(slow) + int(signal) - 1)
    return m, sig


_MACD = {"source": "close", "fast": 12, "slow": 26, "signal": 9}


@feature("macd", group="momentum", unit="points", params=_MACD, history=lambda p: 3 * int(p["slow"]))
def _macd_f(fr, source, fast, slow, signal):
    """MACD čiara."""
    return _macd(fr, source, fast, slow, signal)[0]


@feature("macd_signal", group="momentum", unit="points", params=_MACD, history=lambda p: 3 * int(p["slow"]) + int(p["signal"]))
def _macd_sig(fr, source, fast, slow, signal):
    """Signálna čiara MACD."""
    return _macd(fr, source, fast, slow, signal)[1]


@feature("macd_hist", group="momentum", unit="points", params=_MACD, history=lambda p: 3 * int(p["slow"]) + int(p["signal"]))
def _macd_hist(fr, source, fast, slow, signal):
    """Histogram MACD."""
    m, s = _macd(fr, source, fast, slow, signal)
    return m - s


@feature("stoch_k", group="momentum", unit="index", params={"length": 14, "smooth": 3}, history=lambda p: int(p["length"]) + int(p["smooth"]))
def _stoch_k(fr, length, smooth):
    """Stochastic %K (vyhladený)."""
    n = int(length)
    hh = fr.bars["high"].rolling(n, min_periods=n).max()
    ll = fr.bars["low"].rolling(n, min_periods=n).min()
    raw = 100 * (fr.bars["close"] - ll) / (hh - ll).replace(0, np.nan)
    k = int(smooth)
    return raw.rolling(k, min_periods=k).mean() if k > 1 else raw


@feature("stoch_d", group="momentum", unit="index", params={"length": 14, "smooth": 3, "d": 3},
         history=lambda p: int(p["length"]) + int(p["smooth"]) + int(p["d"]))
def _stoch_d(fr, length, smooth, d):
    """Stochastic %D."""
    k = fr.series("stoch_k", length=length, smooth=smooth)
    return k.rolling(int(d), min_periods=int(d)).mean()


@feature("cci", group="momentum", unit="index", params={"length": 20}, history=_h())
def _cci(fr, length):
    """Commodity Channel Index."""
    n = int(length)
    tp = _source(fr, "hlc3")
    ma = tp.rolling(n, min_periods=n).mean()
    x = tp.to_numpy()
    md = np.full(len(x), np.nan)
    if len(x) >= n:
        w = _windows(x, n)
        md[n - 1:] = np.abs(w - w.mean(axis=1, keepdims=True)).mean(axis=1)
    return (tp - ma) / (0.015 * pd.Series(md, index=tp.index)).replace(0, np.nan)


@feature("williams_r", group="momentum", unit="index", params={"length": 14}, history=_h())
def _wr(fr, length):
    """Williams %R (−100 až 0)."""
    n = int(length)
    hh = fr.bars["high"].rolling(n, min_periods=n).max()
    ll = fr.bars["low"].rolling(n, min_periods=n).min()
    return -100 * (hh - fr.bars["close"]) / (hh - ll).replace(0, np.nan)


@feature("acceleration", group="momentum", unit="points", params={"source": "close", "length": 5}, history=_h(2, 1))
def _accel(fr, source, length):
    """Zrýchlenie ceny: zmena momenta za `length` barov."""
    m = fr.series("change", source=source, length=length)
    return m - m.shift(int(length))


def _run_length(mask: pd.Series) -> pd.Series:
    m = mask.fillna(False).astype(bool).to_numpy()
    out = np.zeros(len(m))
    c = 0
    for i, v in enumerate(m):
        c = c + 1 if v else 0
        out[i] = c
    return pd.Series(out, index=mask.index)


@feature("consecutive_up", group="momentum", unit="count")
def _cons_up(fr):
    """Počet po sebe idúcich rastových sviečok (close > open) končiacich týmto barom."""
    return _run_length(fr.bars["close"] > fr.bars["open"])


@feature("consecutive_down", group="momentum", unit="count")
def _cons_dn(fr):
    """Počet po sebe idúcich klesajúcich sviečok (close < open) končiacich týmto barom."""
    return _run_length(fr.bars["close"] < fr.bars["open"])


@feature("norm_range", group="momentum", unit="atr", params={"length": 14}, history=_h(3))
def _norm_range(fr, length):
    """Rozsah sviečky v ATR predošlého baru."""
    return fr.series("range") / fr.series("atr", length=length).shift(1)


# -- 5.4 volatilita --------------------------------------------------------- #

@feature("atr", group="volatility", unit="points", params={"length": 14}, history=_h(3))
def _atr(fr, length):
    """Average True Range (Wilder)."""
    return _rma(fr.series("tr"), int(length))


@feature("natr", group="volatility", unit="pct", params={"length": 14}, history=_h(3))
def _natr(fr, length):
    """ATR v percentách close."""
    return 100 * fr.series("atr", length=length) / fr.bars["close"]


@feature("realized_vol", group="volatility", unit="ratio", params={"length": 20}, history=_h(1, 1))
def _rv(fr, length):
    """Realizovaná volatilita: smerodajná odchýlka log výnosov za `length` barov."""
    n = int(length)
    return fr.series("log_return").rolling(n, min_periods=n).std()


@feature("stdev", group="volatility", unit="points", params=_L, history=_h())
def _stdev(fr, source, length):
    """Kĺzavá smerodajná odchýlka (populačná, ako Pine)."""
    n = int(length)
    return _src(fr, source).rolling(n, min_periods=n).std(ddof=0)


_BB = {"source": "close", "length": 20, "mult": 2.0}


@feature("bb_mid", group="volatility", unit="price", params=_BB, history=_h())
def _bb_mid(fr, source, length, mult):
    """Stred Bollinger Bands (SMA)."""
    return fr.series("sma", source=source, length=length)


@feature("bb_upper", group="volatility", unit="price", params=_BB, history=_h())
def _bb_up(fr, source, length, mult):
    """Horné Bollinger pásmo."""
    return fr.series("sma", source=source, length=length) + float(mult) * fr.series("stdev", source=source, length=length)


@feature("bb_lower", group="volatility", unit="price", params=_BB, history=_h())
def _bb_lo(fr, source, length, mult):
    """Dolné Bollinger pásmo."""
    return fr.series("sma", source=source, length=length) - float(mult) * fr.series("stdev", source=source, length=length)


@feature("bb_width", group="volatility", unit="ratio", params=_BB, history=_h())
def _bb_w(fr, source, length, mult):
    """Šírka Bollinger Bands voči stredu."""
    p = dict(source=source, length=length, mult=mult)
    return (fr.series("bb_upper", **p) - fr.series("bb_lower", **p)) / fr.series("bb_mid", **p)


@feature("bb_pctb", group="volatility", unit="ratio", params=_BB, history=_h())
def _bb_pctb(fr, source, length, mult):
    """Poloha ceny v Bollinger Bands (%B)."""
    p = dict(source=source, length=length, mult=mult)
    lo, up = fr.series("bb_lower", **p), fr.series("bb_upper", **p)
    return (_src(fr, source) - lo) / (up - lo).replace(0, np.nan)


_KC = {"length": 20, "mult": 1.5, "atr": 10}


@feature("keltner_upper", group="volatility", unit="price", params=_KC, history=_h(3))
def _kc_up(fr, length, mult, atr):
    """Horné pásmo Keltnerovho kanála (EMA + mult × ATR)."""
    return fr.series("ema", length=length) + float(mult) * fr.series("atr", length=atr)


@feature("keltner_lower", group="volatility", unit="price", params=_KC, history=_h(3))
def _kc_lo(fr, length, mult, atr):
    """Dolné pásmo Keltnerovho kanála."""
    return fr.series("ema", length=length) - float(mult) * fr.series("atr", length=atr)


def _rolling_rank(s: pd.Series, n: int) -> pd.Series:
    """Percentil aktuálnej hodnoty v posledných `n` hodnotách (0 až 100)."""
    x = s.to_numpy(dtype="float64")
    out = np.full(len(x), np.nan)
    if len(x) >= n:
        w = _windows(x, n)
        cur = w[:, -1:]
        valid = ~np.isnan(w).any(axis=1)
        rank = (w <= cur).sum(axis=1) - 1
        out[n - 1:] = np.where(valid, 100.0 * rank / (n - 1), np.nan)
    return pd.Series(out, index=s.index)


@feature("atr_percentile", group="volatility", unit="pct", params={"length": 14, "lookback": 500},
         history=lambda p: 3 * int(p["length"]) + int(p["lookback"]))
def _atr_pct(fr, length, lookback):
    """Percentil ATR v posledných `lookback` baroch."""
    return _rolling_rank(fr.series("atr", length=length), int(lookback))


@feature("atr_ratio", group="volatility", unit="ratio", params={"fast": 5, "slow": 50},
         history=lambda p: 3 * int(p["slow"]))
def _atr_ratio(fr, fast, slow):
    """Kompresia (< 1) a expanzia (> 1) volatility: ATR rýchle / ATR pomalé."""
    return fr.series("atr", length=fast) / fr.series("atr", length=slow)


# -- 5.5 objemové ----------------------------------------------------------- #

@feature("vol_sma", group="volume", unit="volume", params={"length": 20}, history=_h())
def _vol_sma(fr, length):
    """Kĺzavý priemer objemu."""
    n = int(length)
    return fr.bars["volume"].astype(float).rolling(n, min_periods=n).mean()


@feature("rel_volume", group="volume", unit="ratio", params={"length": 20}, history=_h(1, 1))
def _rvol(fr, length):
    """Relatívny objem: objem baru / priemer `length` predošlých barov."""
    return fr.bars["volume"].astype(float) / fr.series("vol_sma", length=length).shift(1).replace(0, np.nan)


def _anchor(fr: Frame, anchor: str) -> pd.Series:
    if anchor == "rth":
        return pd.Series(np.where(fr.rth, fr.trading_day.astype(str), None), index=fr.bars.index)
    if anchor == "globex":
        return fr.trading_day.astype(str)
    raise ValueError(f"neznáma kotva VWAP {anchor!r} (rth, globex)")


def _vwap_parts(fr: Frame, anchor: str):
    key = _anchor(fr, anchor)
    tp = _source(fr, "hlc3")
    v = fr.bars["volume"].astype(float)
    g = key.fillna("__none__")
    cv = v.groupby(g).cumsum()
    cpv = (tp * v).groupby(g).cumsum()
    cp2v = (tp * tp * v).groupby(g).cumsum()
    vwap = (cpv / cv.replace(0, np.nan)).where(key.notna())
    var = (cp2v / cv.replace(0, np.nan) - vwap ** 2).clip(lower=0)
    return vwap, np.sqrt(var).where(key.notna())


@feature("vwap", group="volume", unit="price", params={"anchor": "rth"}, version=1)
def _vwap(fr, anchor):
    """VWAP od začiatku seansy (aproximácia z typickej ceny a objemu baru)."""
    return _vwap_parts(fr, anchor)[0]


@feature("vwap_std", group="volume", unit="points", params={"anchor": "rth"})
def _vwap_std(fr, anchor):
    """Objemovo vážená smerodajná odchýlka typickej ceny okolo VWAP (aproximácia)."""
    return _vwap_parts(fr, anchor)[1]


@feature("vwap_dev", group="volume", unit="points", params={"anchor": "rth"})
def _vwap_dev(fr, anchor):
    """Odchýlka close od VWAP."""
    return fr.bars["close"] - fr.series("vwap", anchor=anchor)


@feature("vwap_z", group="volume", unit="ratio", params={"anchor": "rth"})
def _vwap_z(fr, anchor):
    """Odchýlka close od VWAP v objemovo vážených smerodajných odchýlkach."""
    return fr.series("vwap_dev", anchor=anchor) / fr.series("vwap_std", anchor=anchor).replace(0, np.nan)


@feature("obv", group="volume", unit="volume")
def _obv(fr):
    """On-Balance Volume."""
    d = np.sign(fr.bars["close"].diff().fillna(0.0))
    return (d * fr.bars["volume"].astype(float)).cumsum()


@feature("mfi", group="volume", unit="index", params={"length": 14}, history=_h(1, 1))
def _mfi(fr, length):
    """Money Flow Index."""
    n = int(length)
    tp = _source(fr, "hlc3")
    mf = tp * fr.bars["volume"].astype(float)
    d = tp.diff()
    pos = mf.where(d > 0, 0.0).rolling(n, min_periods=n).sum()
    neg = mf.where(d < 0, 0.0).rolling(n, min_periods=n).sum()
    out = 100 - 100 / (1 + pos / neg.replace(0, np.nan))
    return out.where(~((neg == 0) & pos.notna()), 100.0).where(d.notna())


# -- 5.6 časové ------------------------------------------------------------- #

@feature("hour", group="time", unit="hour")
def _hour(fr):
    """Hodina otvorenia baru v čase New York."""
    return fr.ny.dt.hour


@feature("minute", group="time", unit="minute")
def _minute(fr):
    """Minúta otvorenia baru."""
    return fr.ny.dt.minute


@feature("dow", group="time", unit="day")
def _dow(fr):
    """Deň v týždni obchodného dňa (0 = pondelok)."""
    return pd.to_datetime(pd.Series(fr.trading_day)).dt.day_of_week.to_numpy()


@feature("month", group="time", unit="month")
def _month(fr):
    """Mesiac obchodného dňa."""
    return pd.to_datetime(pd.Series(fr.trading_day)).dt.month.to_numpy()


@feature("year", group="time", unit="year")
def _year(fr):
    """Rok obchodného dňa."""
    return pd.to_datetime(pd.Series(fr.trading_day)).dt.year.to_numpy()


@feature("rth", group="time", unit="bool")
def _rth_f(fr):
    """1 v hlavnej seanse 9:30 až 16:00 New York, inak 0."""
    return fr.rth.astype(float)


@feature("overnight", group="time", unit="bool")
def _overnight(fr):
    """1 mimo hlavnej seansy (Globex overnight), inak 0."""
    return (~fr.rth).astype(float)


@feature("minutes_from_open", group="time", unit="minutes", params={"open": 570})
def _mfo(fr, open):
    """Minúty od otvorenia seansy (`open` v minútach dňa New York, predvolene 9:30)."""
    return (fr.minute_of_day - int(open)).astype(float)


@feature("minutes_to_close", group="time", unit="minutes", params={"close": 960})
def _mtc(fr, close):
    """Minúty do zatvorenia seansy od zatvorenia baru (predvolene 16:00)."""
    return (int(close) - fr.minute_of_day - fr.tf_minutes).astype(float)


def _or(fr: Frame, minutes: int, col: str, how: str) -> pd.Series:
    m = fr.minute_of_day
    td = fr.trading_day
    inside = fr.rth & (m < 570 + int(minutes))
    vals = fr.bars[col].where(inside)
    agg = vals.groupby(td).transform(how)
    end = fr.close_time.dt.tz_convert(NY)
    end_min = end.dt.hour * 60 + end.dt.minute
    known = fr.rth & ((end_min >= 570 + int(minutes)) | (m >= 570 + int(minutes)))
    return agg.where(known)


@feature("or_high", group="time", unit="price", params={"minutes": 30})
def _or_high(fr, minutes):
    """Maximum opening range hlavnej seansy; známe až po skončení okna."""
    return _or(fr, minutes, "high", "max")


@feature("or_low", group="time", unit="price", params={"minutes": 30})
def _or_low(fr, minutes):
    """Minimum opening range hlavnej seansy; známe až po skončení okna."""
    return _or(fr, minutes, "low", "min")


#: minúty od začiatku predošlého obdobia po koniec bežného (2 dni CME po 23 h, 10 dní týždňov) pre `roll_history`
#: - `history` ostáva kratšia, aby sa zahriatie skenera a kontrolných vzoriek nezmenilo (audit A4).
#: - Rolovanie (00:00 UTC) vnútri predošlého dňa alebo týždňa vylúči udalosť cez `outcome.roll_in_warmup`.
_PREV_DAY_SPAN = 2900
_PREV_WEEK_SPAN = 14000


def _prev_period(fr: Frame, key: pd.Series, col: str, how: str) -> pd.Series:
    agg = fr.bars[col].groupby(key).agg(how)
    prev = agg.shift(1)
    return pd.Series(key.map(prev), index=fr.bars.index).astype(float)


@feature("prev_day_high", group="time", unit="price", history=lambda p: 2000, history_unit="minutes",
         roll_history=lambda p: _PREV_DAY_SPAN)
def _pdh(fr):
    """Maximum predošlého obchodného dňa CME."""
    return _prev_period(fr, fr.trading_day, "high", "max")


@feature("prev_day_low", group="time", unit="price", history=lambda p: 2000, history_unit="minutes",
         roll_history=lambda p: _PREV_DAY_SPAN)
def _pdl(fr):
    """Minimum predošlého obchodného dňa CME."""
    return _prev_period(fr, fr.trading_day, "low", "min")


@feature("prev_day_close", group="time", unit="price", history=lambda p: 2000, history_unit="minutes",
         roll_history=lambda p: _PREV_DAY_SPAN)
def _pdc(fr):
    """Close predošlého obchodného dňa CME."""
    return _prev_period(fr, fr.trading_day, "close", "last")


def _week(fr: Frame) -> pd.Series:
    td = pd.to_datetime(pd.Series(fr.trading_day, index=fr.bars.index))
    return (td - pd.to_timedelta(td.dt.day_of_week, unit="D")).dt.date


@feature("prev_week_high", group="time", unit="price", history=lambda p: 10000, history_unit="minutes",
         roll_history=lambda p: _PREV_WEEK_SPAN)
def _pwh(fr):
    """Maximum predošlého obchodného týždňa."""
    return _prev_period(fr, _week(fr), "high", "max")


@feature("prev_week_low", group="time", unit="price", history=lambda p: 10000, history_unit="minutes",
         roll_history=lambda p: _PREV_WEEK_SPAN)
def _pwl(fr):
    """Minimum predošlého obchodného týždňa."""
    return _prev_period(fr, _week(fr), "low", "min")


def _month_position(fr: Frame) -> tuple[pd.Series, pd.Series]:
    """(poradie obchodného dňa v mesiaci od 1, počet obchodných dní mesiaca po ňom) podľa kalendára NYSE.

    - Kalendár sú pravidlá sviatkov `tester.calendar.us_holidays`, teda známy vopred; dáta ho neurčujú.
    - Mimoriadne zatvorenia NYSE (5. 12. 2018, 9. 1. 2025) sa ako sviatky nerátajú, lebo neboli známe vopred.
    - Deň bez obchodovania NYSE (sviatok, víkendová seansa CME) dostane hodnoty nasledujúceho obchodného dňa.
    """
    from datetime import date, timedelta

    from tester.calendar import us_holidays

    td = pd.Series(pd.to_datetime(pd.Series(fr.trading_day, index=fr.bars.index)).dt.date, index=fr.bars.index)
    uniq = sorted(set(td))
    if not uniq:
        empty = pd.Series(np.nan, index=fr.bars.index)
        return empty, empty
    y0, y1 = uniq[0].year - 1, uniq[-1].year + 1
    hol = {d for y in range(y0, y1 + 1) for d in us_holidays(y)}
    days, d = [], date(y0, 1, 1)
    while d <= date(y1, 12, 31):
        if d.weekday() < 5 and d not in hol:
            days.append(d)
        d += timedelta(days=1)
    cal = pd.DataFrame({"d": days})
    cal["ym"] = [x.year * 12 + x.month for x in days]
    cal["pos"] = cal.groupby("ym").cumcount() + 1
    cal["left"] = cal.groupby("ym")["pos"].transform("max") - cal["pos"]
    arr = np.array(days, dtype="datetime64[D]")
    k = np.searchsorted(arr, np.array(uniq, dtype="datetime64[D]"), "left")
    pos = dict(zip(uniq, cal["pos"].to_numpy()[k].astype(float)))
    left = dict(zip(uniq, cal["left"].to_numpy()[k].astype(float)))
    return td.map(pos).astype(float), td.map(left).astype(float)


@feature("trading_day_of_month", group="time", unit="days")
def _tdom(fr):
    """Poradie obchodného dňa NYSE v mesiaci (1 = prvý); obchodný deň CME od 18:00 New York.

    - Mimoriadne zatvorenia NYSE (5. 12. 2018, 9. 1. 2025) sa ako sviatky nerátajú, lebo neboli známe vopred.
    """
    return _month_position(fr)[0]


@feature("trading_days_to_month_end", group="time", unit="days")
def _tdte(fr):
    """Počet obchodných dní NYSE do konca mesiaca po tomto dni (0 = posledný obchodný deň mesiaca).

    - Mimoriadne zatvorenia NYSE (5. 12. 2018, 9. 1. 2025) sa ako sviatky nerátajú, lebo neboli známe vopred.
    """
    return _month_position(fr)[1]


@feature("trading_days_to_holiday", group="time", unit="days")
def _tdth(fr):
    """Počet obchodných dní NYSE do sviatku po tomto dni (0 = posledný obchodný deň pred sviatkom NYSE).

    - Sviatky sú pravidlá `tester.calendar.us_holidays`, teda známe vopred; víkend sviatok nie je.
    - Mimoriadne zatvorenia NYSE (5. 12. 2018, 9. 1. 2025) sa ako sviatky nerátajú, lebo neboli známe vopred.
    - Deň bez obchodovania NYSE (sviatok, víkendová seansa CME) dostane hodnotu nasledujúceho obchodného dňa.
    """
    from datetime import date, timedelta

    from tester.calendar import us_holidays

    td = pd.Series(pd.to_datetime(pd.Series(fr.trading_day, index=fr.bars.index)).dt.date, index=fr.bars.index)
    uniq = sorted(set(td))
    if not uniq:
        return pd.Series(np.nan, index=fr.bars.index)
    y0, y1 = uniq[0].year - 1, uniq[-1].year + 1
    hol = {d for y in range(y0, y1 + 1) for d in us_holidays(y)}
    days, d = [], date(y0, 1, 1)
    while d <= date(y1, 12, 31):
        if d.weekday() < 5 and d not in hol:
            days.append(d)
        d += timedelta(days=1)
    left = np.full(len(days), np.nan)
    nxt = np.nan
    for i in range(len(days) - 2, -1, -1):
        a, b = days[i], days[i + 1]
        if any(a + timedelta(days=k) in hol for k in range(1, (b - a).days)):
            nxt = 0.0
        elif not np.isnan(nxt):
            nxt += 1.0
        left[i] = nxt
    arr = np.array(days, dtype="datetime64[D]")
    k = np.searchsorted(arr, np.array(uniq, dtype="datetime64[D]"), "left")
    return td.map(dict(zip(uniq, left[k]))).astype(float)


def _fomc_cancelled(blok: dict) -> dict[str, tuple[str, str | None]]:
    """Zrušené plánované zasadnutia: deň → (čas New York, okamih oznámenia zrušenia New York alebo None)."""
    out: dict[str, tuple[str, str | None]] = {}
    for d, v in (blok.get("cancelled") or {}).items():
        if isinstance(v, dict):
            out[d] = (str(v.get("time") or blok["time_et"]), v.get("known"))
        else:
            out[d] = (str(v or blok["time_et"]), None)
    return out


def fomc_plan() -> list[tuple[pd.Timestamp, pd.Timestamp | None]]:
    """Plán rozhodnutí FOMC v UTC, vzostupne: (čas rozhodnutia, platí len pre bar zatvorený pred týmto okamihom).

    - Riadne zasadnutie z `dates` platí vždy (druhá položka None).
    - Zrušené plánované zasadnutie `cancelled` platí len do oznámenia zrušenia `known` (18. 3. 2020: do 15. 3. 2020
      17:00 New York, audit C1). Po oznámení trh vedel, že vyhlásenie nebude.
    """
    from tester import calendar

    blok = (calendar._raw().get("events") or {}).get("FOMC") or {}
    times = blok.get("times") or {}
    out = [(pd.Timestamp(f"{d} {times.get(d) or blok['time_et']}", tz=NY).tz_convert("UTC"), None)
           for d in blok.get("dates") or ()]
    for d, (t, known) in _fomc_cancelled(blok).items():
        out.append((pd.Timestamp(f"{d} {t}", tz=NY).tz_convert("UTC"),
                    None if not known else pd.Timestamp(known, tz=NY).tz_convert("UTC")))
    return sorted(out, key=lambda x: x[0])


def fomc_decisions() -> list[pd.Timestamp]:
    """Časy plánovaných rozhodnutí FOMC v UTC, vzostupne, z bloku `FOMC` v `tester/calendar_us.json`.

    - Čas dňa je `times` daného dňa, inak `time_et` bloku (FOMC 2010 až 2013 vyhlasoval o 14:15 alebo 12:30).
    - Zoznam je plán: `dates` a zrušené plánované zasadnutia `cancelled` (18. 3. 2020, audit A2).
    - Zrušené zasadnutie platí pre bar len do oznámenia zrušenia (`fomc_plan`, audit C1).
    - Mimoriadne vyhlásenia `unscheduled` (3. 3. a 15. 3. 2020) zoznam nemá, lebo neboli známe vopred.
    - Okno správ fill v2 číta len `dates`, teda skutočné plánované vyhlásenia.
    """
    return [t for t, _ in fomc_plan()]


@feature("minutes_to_fomc", group="time", unit="minutes")
def _mtf(fr):
    """Minúty od zatvorenia baru do najbližšieho plánovaného rozhodnutia FOMC.

    - Zrušené plánované zasadnutie sa ráta len pre bar zatvorený pred oznámením zrušenia (`fomc_plan`).
    - Bar po poslednom známom rozhodnutí a bar pred začiatkom pokrytia kalendára (`coverage`) majú NaN.
    """
    from tester import calendar

    plan, cov = fomc_plan(), calendar.coverage()
    if not plan or cov is None:
        return pd.Series(np.nan, index=fr.bars.index)
    end = fr.close_time.dt.tz_convert("UTC").dt.as_unit("ns").astype("int64").to_numpy()
    arr = np.array([t.value for t, k in plan if k is None], dtype="int64")
    nxt = np.full(len(end), np.iinfo("int64").max, dtype="int64")
    if len(arr):
        k = np.searchsorted(arr, end, "left")
        nxt = np.where(k < len(arr), arr[np.minimum(k, len(arr) - 1)], nxt)
    for t, known in plan:
        if known is not None:
            c = (end <= t.value) & (end < known.value) & (t.value < nxt)
            nxt = np.where(c, t.value, nxt)
    ok = (nxt != np.iinfo("int64").max) & (end >= pd.Timestamp(cov[0].isoformat(), tz=NY).value)
    return pd.Series(np.where(ok, (nxt - end) / 60e9, np.nan), index=fr.bars.index)


@feature("minutes_to_ecb", group="time", unit="minutes")
def _mte(fr):
    """Minúty od zatvorenia baru do najbližšieho rozhodnutia ECB o sadzbách.

    - Dátumy a čas New York pre každý deň sú v kalendári SPRÁV (`tradebot/strategies/spravy/calendar.json`, typ `ECB`).
    - ECB dátumy zasadnutí zverejňuje vopred, takže premenná nehľadí do budúcnosti.
    - Kalendár ECB začína celým rokom; bar pred 1. 1. roku prvého rozhodnutia a bar po poslednom rozhodnutí majú NaN.
    """
    from tradebot.strategies.spravy.calendar import events_utc

    ms = [t for t, _ in events_utc({"ECB"})]
    if not ms:
        return pd.Series(np.nan, index=fr.bars.index)
    arr = np.array(ms, dtype="int64") * 1_000_000
    start = pd.Timestamp(f"{pd.Timestamp(ms[0], unit='ms').year}-01-01", tz="UTC").value
    end = fr.close_time.dt.tz_convert("UTC").dt.as_unit("ns").astype("int64").to_numpy()
    k = np.searchsorted(arr, end, "left")
    ok = (k < len(arr)) & (end >= start)
    nxt = arr[np.minimum(k, len(arr) - 1)]
    return pd.Series(np.where(ok, (nxt - end) / 60e9, np.nan), index=fr.bars.index)


# -- režimy (Regime Engine, kauzálne) ---------------------------------------- #

def _tercile(pct: pd.Series) -> pd.Series:
    return pd.Series(np.where(pct.isna(), np.nan, np.where(pct < 100 / 3, 0.0, np.where(pct > 200 / 3, 2.0, 1.0))),
                     index=pct.index)


@feature("regime_vol", group="regime", unit="class", params={"length": 14, "lookback": 500},
         history=lambda p: 3 * int(p["length"]) + int(p["lookback"]))
def _regime_vol(fr, length, lookback):
    """Režim volatility: 0 nízka, 1 stredná, 2 vysoká (tercil kĺzavého percentilu ATR)."""
    return _tercile(fr.series("atr_percentile", length=length, lookback=lookback))


@feature("regime_trend", group="regime", unit="class", params={"length": 50, "lag": 10, "atr": 14, "threshold": 0.5},
         history=lambda p: 3 * int(p["length"]) + int(p["lag"]))
def _regime_trend(fr, length, lag, atr, threshold):
    """Režim trendu: 1 rast, −1 pokles, 0 bez trendu (sklon EMA za `lag` barov v ATR voči prahu)."""
    e = fr.series("ema", length=length)
    s = (e - e.shift(int(lag))) / fr.series("atr", length=atr)
    t = float(threshold)
    return pd.Series(np.where(s.isna(), np.nan, np.where(s > t, 1.0, np.where(s < -t, -1.0, 0.0))), index=s.index)


@feature("regime_volume", group="regime", unit="class", params={"lookback": 500}, history=lambda p: int(p["lookback"]))
def _regime_volume(fr, lookback):
    """Objemový režim: 0 nízky, 1 stredný, 2 vysoký (tercil kĺzavého percentilu objemu)."""
    return _tercile(_rolling_rank(fr.bars["volume"].astype(float), int(lookback)))


@feature("stress", group="regime", unit="bool", params={"length": 14, "lookback": 2000, "level": 90},
         history=lambda p: 3 * int(p["length"]) + int(p["lookback"]))
def _stress(fr, length, lookback, level):
    """Trhový stres: 1, keď je percentil ATR v dlhom okne ≥ `level`, inak 0."""
    pct = fr.series("atr_percentile", length=length, lookback=lookback)
    return pd.Series(np.where(pct.isna(), np.nan, (pct >= float(level)).astype(float)), index=pct.index)


# -- medzitrhové (Cross-Market Engine) -------------------------------------- #

def _oc(fr: Frame, other: str) -> pd.Series:
    return fr.series_other(str(other), "close")


@feature("xm_close", group="intermarket", unit="price", params={"other": "ES"})
def _xm_close(fr, other):
    """Close druhého trhu známy pri zatvorení baru."""
    return _oc(fr, other)


@feature("xm_corr", group="intermarket", unit="ratio", params={"other": "ES", "length": 50}, history=_h(1, 1))
def _xm_corr(fr, other, length):
    """Kĺzavá korelácia log výnosov s druhým trhom."""
    n = int(length)
    a = np.log(fr.bars["close"]).diff()
    b = np.log(_oc(fr, other)).diff()
    return a.rolling(n, min_periods=n).corr(b)


@feature("xm_beta", group="intermarket", unit="ratio", params={"other": "ES", "length": 50}, history=_h(1, 1))
def _xm_beta(fr, other, length):
    """Kĺzavá beta log výnosov voči druhému trhu."""
    n = int(length)
    a = np.log(fr.bars["close"]).diff()
    b = np.log(_oc(fr, other)).diff()
    return a.rolling(n, min_periods=n).cov(b) / b.rolling(n, min_periods=n).var().replace(0, np.nan)


@feature("xm_rel_perf", group="intermarket", unit="pct", params={"other": "ES", "length": 20}, history=_h(1, 1))
def _xm_rel(fr, other, length):
    """Relatívna výkonnosť: zmena v % tohto trhu − zmena v % druhého trhu za `length` barov."""
    n = int(length)
    a = fr.bars["close"]
    b = _oc(fr, other)
    return (a / a.shift(n) - b / b.shift(n)) * 100


@feature("xm_spread_z", group="intermarket", unit="ratio", params={"other": "ES", "length": 100}, history=_h(1, 1))
def _xm_spread_z(fr, other, length):
    """Normalizovaný spread: z-skóre rozdielu log cien voči kĺzavému priemeru za `length` barov."""
    n = int(length)
    sp = np.log(fr.bars["close"]) - np.log(_oc(fr, other))
    return (sp - sp.rolling(n, min_periods=n).mean()) / sp.rolling(n, min_periods=n).std().replace(0, np.nan)


@feature("xm_divergence", group="intermarket", unit="bool", params={"other": "ES", "length": 10}, history=_h(1, 1))
def _xm_div(fr, other, length):
    """Divergencia: 1, keď majú zmeny za `length` barov opačné znamienko, inak 0."""
    n = int(length)
    a = fr.bars["close"].diff(n)
    b = _oc(fr, other).diff(n)
    return pd.Series(np.where(a.isna() | b.isna(), np.nan, (np.sign(a) * np.sign(b) < 0).astype(float)), index=a.index)


@feature("xm_lead_lag", group="intermarket", unit="ratio", params={"other": "ES", "length": 100, "lag": 1},
         history=lambda p: int(p["length"]) + int(p["lag"]) + 1)
def _xm_ll(fr, other, length, lag):
    """Lead-lag: kĺzavá korelácia výnosu tohto trhu s výnosom druhého trhu pred `lag` barmi."""
    n = int(length)
    a = np.log(fr.bars["close"]).diff()
    b = np.log(_oc(fr, other)).diff().shift(int(lag))
    return a.rolling(n, min_periods=n).corr(b)


#: premenné, ktoré čítajú druhý trh z parametra `other`
XM_FEATURES = tuple(k for k in REGISTRY if k.startswith("xm_"))
