"""Data Quality Engine (P1): kontrola 1m sviečok pred výskumom.

- Kontrola beží len na dátach, ktoré pustil Data Guard (obdobie L).
- Každá kontrola vráti stav `ok`, `info`, `warning` alebo `error`.
- Stav `error` znamená INVALID_DATA a experiment na tom trhu skončí.
- Obchodné hodiny sú CME Globex: nedeľa 18:00 až piatok 17:00 New York, denná prestávka 17:00 až 18:00.
- Sviatky a skrátené seansy berie `tradebot.core.rolls` (pravidlá CME, bez tabuľky).
- Letný a zimný čas overí denná prestávka v oboch režimoch: sviečky v prestávke znamenajú zlé časové pásmo.
- Rad je front-month bez spätnej úpravy; skok pri rolovaní je skutočná cena nového kontraktu.
- Kontrola kontraktov hlási náhradné dáta, keď koreň kontraktu nesedí s trhom (napríklad GC namiesto MGC).
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Sequence

__all__ = ["check", "has_errors", "NY"]

NY = "America/New_York"

#: podiel chybných riadkov, nad ktorým je kontrola `error` (pod ním `warning`)
ERROR_SHARE = 1e-4
#: podiel chýbajúcich minút hlavnej seansy 9:30 až 16:00 New York, nad ktorým je `warning`
RTH_MISSING_WARN = 0.02
#: starší jemnejší tick burzy: kľúč nástroja → [(posledný deň UTC vrátane, tick)] (audit A1 po C)
#: - `btcusdt_binance` je Binance USDⓈ-M BTCUSDT perpetual: tick 0,01, od 13. 5. 2022 tick 0,1.
#: - Zdroj je oznámenie Binance Futures o zmene ticku BTCUSDT (máj 2022).
#: - Archív `BTC_USDT_USDT-1m-futures.2022.feather` má poslednú cenu mimo mriežky 0,1 12. 5. 2022 04:36 UTC.
#: - Mimo okna je cena mimo mriežky ticku chyba dát.
OLD_TICKS: dict[str, tuple[tuple[str, float], ...]] = {
    "btcusdt_binance": (("2022-05-12", 0.01),),
}


def _row(name: str, status: str, value: Any = None, detail: str = "") -> dict[str, Any]:
    return {"check": name, "status": status, "value": value, "detail": detail}


def _share_status(bad: int, n: int) -> str:
    if bad == 0:
        return "ok"
    return "error" if n == 0 or bad / n > ERROR_SHARE else "warning"


def _trading_date(ny):
    """Obchodný deň CME: seansa od 18:00 New York patrí nasledujúcemu dňu."""
    import pandas as pd

    return (ny + pd.Timedelta(hours=6)).dt.date


def _closed(ny) -> Any:
    """Maska minút, keď Globex neobchoduje (víkend a denná prestávka)."""
    wd = ny.dt.day_of_week
    mins = ny.dt.hour * 60 + ny.dt.minute
    brk = (mins >= 17 * 60) & (mins < 18 * 60)
    weekend = ((wd == 4) & (mins >= 17 * 60)) | (wd == 5) | ((wd == 6) & (mins < 18 * 60))
    return brk | weekend


def check(df, *, market: str, inst: Any, rolls: Sequence[dict[str, Any]] = (), timerange: str | None = None,
          roll_mode: str = "exclude") -> list[dict[str, Any]]:
    """Zoznam kontrol pre 1m sviečky jedného trhu; `roll_mode` je pole hypotézy `roll` (text kontroly rolovania)."""
    import numpy as np
    import pandas as pd

    from tradebot.core import rolls as rl

    out: list[dict[str, Any]] = []
    n = len(df)
    if n == 0:
        return [_row("rows", "error", 0, "žiadne sviečky v povolenom období")]
    out.append(_row("rows", "ok", n))

    d = df["date"]
    tz = getattr(d.dt, "tz", None)
    out.append(_row("timezone", "ok" if tz is not None and str(tz) == "UTC" else "error", str(tz),
                    "časy sviečok musia byť v UTC"))
    if tz is None:
        return out

    unsorted = int((d.diff().dt.total_seconds() < 0).sum())
    out.append(_row("chronology", "ok" if unsorted == 0 else "error", unsorted, "sviečky mimo časového poradia"))
    dup = int(d.duplicated().sum())
    out.append(_row("duplicates", "ok" if dup == 0 else "error", dup, "dva riadky s tým istým časom"))
    step = d.diff().dt.total_seconds().dropna()
    off_grid = int(((d.dt.second != 0) | (d.dt.microsecond != 0)).sum())
    out.append(_row("resolution", "ok" if off_grid == 0 and (step.min() if len(step) else 60) >= 60 else "error",
                    {"min_step_s": float(step.min()) if len(step) else None, "off_grid": off_grid},
                    "zdroj musí byť 1m; jemnejšie dáta sa nevytvárajú"))

    o, h, lo, c = (df[k].astype(float) for k in ("open", "high", "low", "close"))
    bad_ohlc = (o.isna() | h.isna() | lo.isna() | c.isna() | (lo <= 0) | (h < lo)
                | (h < np.maximum(o, c) - 1e-9) | (lo > np.minimum(o, c) + 1e-9))
    nb = int(bad_ohlc.sum())
    out.append(_row("ohlc", _share_status(nb, n), nb, "high pod open/close, low nad open/close, NaN alebo cena ≤ 0"))
    v = df["volume"].astype(float) if "volume" in df.columns else pd.Series(np.nan, index=df.index)
    nv = int((v.isna() | (v < 0)).sum())
    out.append(_row("volume", _share_status(nv, n), {"invalid": nv, "zero": int((v == 0).sum())},
                    "objem NaN alebo záporný; nulový objem je len informácia"))

    ny = d.dt.tz_convert(NY)
    closed = _closed(ny)
    nc = int(closed.sum())
    cme = inst.series == "front_month_unadjusted"      # kontroly Globex len pre CME futures (audit A1.10)
    out.append(_row("trading_hours", "info" if not cme else ("ok" if nc <= n * 1e-3 else "warning"), nc,
                    "sviečky mimo Globex (víkend, prestávka 17:00–18:00 New York)"))
    mins = ny.dt.hour * 60 + ny.dt.minute
    in_break = (mins >= 17 * 60) & (mins < 18 * 60) & (ny.dt.day_of_week < 5)
    offset_h = (ny.dt.tz_localize(None) - d.dt.tz_localize(None)).dt.total_seconds() / 3600
    dst = offset_h > offset_h.min()          # letný čas = väčší posun voči UTC
    b_dst, b_std = int((in_break & dst).sum()), int((in_break & ~dst).sum())
    n_dst, n_std = max(int(dst.sum()), 1), max(int((~dst).sum()), 1)
    skew = max(b_dst / n_dst, b_std / n_std)
    out.append(_row("dst", "info" if not cme else ("ok" if skew < 0.01 else "error"), {"break_bars_dst": b_dst, "break_bars_std": b_std},
                    "denná prestávka musí byť prázdna v letnom aj zimnom čase"))

    tdate = _trading_date(ny)
    years = sorted({t.year for t in tdate.iloc[[0, -1]]} | set(range(tdate.iloc[0].year, tdate.iloc[-1].year + 1)))
    hol = set().union(*(rl._holidays(y) for y in years))
    on_hol = tdate.isin(hol)
    full_closed = {x for x in hol if (x.month, x.day) in ((1, 1), (12, 25)) or (x.weekday() == 4 and x.month in (3, 4))}
    out.append(_row("holidays", "info", {"bars_on_holidays": int(on_hol.sum()),
                                         "bars_on_closed_days": int(tdate.isin(full_closed).sum())},
                    "sviatky CME: zatvorené (Nový rok, Veľký piatok, Vianoce) a skrátené seansy"))
    short = df.loc[on_hol].groupby(tdate[on_hol])["date"].max()
    out.append(_row("short_sessions", "info", {"days": int(len(short)),
                                               "last_bar_ny": sorted({t.tz_convert(NY).strftime("%H:%M") for t in short})[:6]},
                    "skrátené seansy (koniec 12:00 CT pri akciách a kovoch)"))

    rth = (mins >= 9 * 60 + 30) & (mins < 16 * 60) & (ny.dt.day_of_week < 5) & ~on_hol
    days = pd.Series(tdate[rth].unique())
    expected = len(days) * 390
    have = int(rth.sum())
    miss = max(expected - have, 0) / expected if expected else 0.0
    out.append(_row("missing_rth", "info" if not cme else ("ok" if miss <= RTH_MISSING_WARN else "warning"),
                    {"expected": expected, "present": have, "missing_share": round(miss, 5)},
                    "chýbajúce minúty hlavnej seansy (1m zdroj nemá sviečku bez obchodu)"))
    gaps = d.diff().dt.total_seconds().div(60)
    long_gaps = gaps[(gaps > 90) & ~closed.shift(1, fill_value=False)]
    big = long_gaps[~ny.shift(1).dt.day_of_week.isin([4]).reindex(long_gaps.index, fill_value=False)]
    out.append(_row("gaps", "info", {"gaps_over_90m": int(len(big)), "max_gap_h": round(float(gaps.max()) / 60, 1)},
                    "medzery nad 90 minút mimo víkendu (sviatky, výpadky zdroja)"))

    tick = float(inst.tick_size)
    if tick > 0:
        px = pd.concat([o, h, lo, c])
        frac = (px / tick - (px / tick).round()).abs()
        off = (frac > 1e-4).to_numpy()
        bad_t = int(off.sum())
        # starší tick burzy (OLD_TICKS) platí len v jeho období; cena na jeho mriežke je upozornenie, nie chyba dát
        when = np.tile(d.dt.tz_convert("UTC").dt.tz_localize(None).to_numpy(dtype="datetime64[ns]"), 4)   # poradie px
        explained = np.zeros(len(px), dtype=bool)
        windows = OLD_TICKS.get(str(getattr(inst, "key", "")), ())
        for until, old_tick in windows:
            inside = off & (when < np.datetime64(until, "ns") + np.timedelta64(1, "D"))
            q = px.to_numpy()[inside] / old_tick
            explained[np.flatnonzero(inside)[np.abs(q - np.round(q)) <= 1e-4]] = True
        rest = bad_t - int(explained.sum())
        status = "ok" if bad_t == 0 else ("warning" if rest / len(px) < 0.01 else "error")
        out.append(_row("tick", status, {"tick_size": tick, "off_tick": bad_t, "on_finer_tick": int(explained.sum()),
                                         "finer_tick_until": [w[0] for w in windows]},
                        "ceny mimo mriežky ticku (na mriežke staršieho ticku burzy v jeho období = len upozornenie)"))
    out.append(_row("point_value", "ok" if inst.point_value > 0 else "error", inst.point_value, "USD za 1,0 ceny"))
    out.append(_row("costs", "ok" if (inst.cost_side > 0 or inst.cost_side_pct > 0) else "error",
                    {"cost_side": inst.cost_side, "cost_side_pct": inst.cost_side_pct},
                    "náklad na stranu z fill_v2.json (poplatok, polovica spreadu, sklz)"))

    first, last = d.iloc[0], d.iloc[-1]
    rr = [r for r in rolls if first.date() - timedelta(days=1) <= date.fromisoformat(r["date"]) <= last.date()]
    jumps = []
    for r in rr:
        t = pd.Timestamp(r["date"], tz="UTC")
        i = int(d.searchsorted(t))
        if 0 < i < n:
            jumps.append(abs(float(o.iloc[i]) / float(c.iloc[i - 1]) - 1) * 100)
    futures = inst.series == "front_month_unadjusted"
    long_span = (last - first) > pd.Timedelta(days=100)
    roll_val: dict[str, Any] = {"rolls_in_span": len(rr), "max_jump_pct": round(max(jumps), 3) if jumps else None,
                                "series": inst.series}
    roll_text = "rolovanie front-month; výsledok cez deň rolovania sa vylúči (outcome `roll_cross`)"
    if roll_mode == "adjust":
        from .outcome import roll_switches         # to isté pravidlo platného `jump` ako engine (audit A5)

        roll_val["without_jump"] = sum(1 for _, j in roll_switches(rr) if j is None)
        roll_text = ("rolovanie front-month; cena nového kontraktu v horizonte sa vydelí skokom `jump` (`roll: adjust`); "
                     "rolovanie bez `jump` sa vylúči (outcome `roll_cross`)")
    out.append(_row("rolls", "error" if futures and long_span and not rr else "ok", roll_val, roll_text))
    roots = sorted({re.sub(r"[FGHJKMNQUVXZ]\d{1,2}$", "", str(r.get("contract", ""))) for r in rr} - {""})
    subst = [x for x in roots if x != market]
    out.append(_row("contracts", "ok" if not subst else "warning", {"roots": roots},
                    "náhradné dáta: koreň kontraktu nesedí s trhom" if subst else "kontrakty zodpovedajú trhu"))

    ret = (o / c.shift(1) - 1).abs()
    med = float(ret.median()) or 1e-9
    roll_idx = set()
    for r in rr:
        roll_idx.add(int(d.searchsorted(pd.Timestamp(r["date"], tz="UTC"))))
    spikes = ret[(ret > 50 * med) & (ret > 0.01)]
    spikes = spikes[[i not in roll_idx for i in spikes.index]]
    out.append(_row("price_jumps", "ok" if len(spikes) == 0 else "warning", int(len(spikes)),
                    "skok open voči predošlému close nad 1 % a 50× medián mimo rolovania"))
    return out


def has_errors(rows: Sequence[dict[str, Any]]) -> bool:
    return any(r["status"] == "error" for r in rows)
