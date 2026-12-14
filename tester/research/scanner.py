"""Universal Event Scanner (P4): udalosti hypotézy na baroch jedného trhu a TF.

- Udalosť vzniká pri zatvorení signálneho baru z hodnôt známych v tom okamihu.
- Bary v zahrievaní (potrebná história výrazu) udalosť nedajú.
- Filtre sa spájajú s udalosťou operátorom AND; každý filter je súčasť variantu v registri.
- Pravidlo opakovania je v konfigurácii pred experimentom: every, first, cooldown, session_once, non_overlapping, reset.
- Pri `direction: both` sa bar so signálom long aj short naraz vynechá a spočíta ako nejednoznačný.
- Predvolená vstupná cena je open nasledujúceho baru; close signálneho baru je teoretický variant s príznakom.
- Vstup s latenciou berie open prvej 1m sviečky po zatvorení signálu a latencii.
- Stav trhu pri udalosti je kauzálny: tercil volatility (percentil ATR) a smer EMA 50.
"""

from __future__ import annotations

import json
from typing import Any

import numpy as np
import pandas as pd

from . import features as ft
from . import hypothesis as hy

__all__ = ["event_mask", "apply_repeat", "entries", "scan", "REGIME_ATR"]

#: premenná pre tercil volatility pri udalosti
REGIME_ATR = {"length": 14, "lookback": 500}


def _is_true(s: pd.Series) -> np.ndarray:
    return np.asarray(s, dtype="float64") == 1.0


def event_mask(fr: ft.Frame, cfg: dict[str, Any], params: dict[str, Any], warmup: int) -> tuple[np.ndarray, dict[str, int]]:
    """Smer kandidáta na každom bare: +1, −1, 0 (nesmerová udalosť) alebo NaN (žiadna)."""
    n = len(fr)
    filt = np.ones(n, dtype=bool)
    for f in cfg.get("filters") or []:
        filt &= _is_true(hy.evaluate(f["expr"], fr, params))
    long = _is_true(hy.evaluate(cfg["event"], fr, params)) & filt
    out = np.full(n, np.nan)
    info = {"ambiguous": 0}
    d = cfg["direction"]
    if d == "long":
        out[long] = 1
    elif d == "short":
        out[long] = -1
    elif d == "nondirectional":
        out[long] = 0
    else:
        short = _is_true(hy.evaluate(cfg["event_short"], fr, params)) & filt
        both = long & short
        info["ambiguous"] = int(both[warmup:].sum())
        out[long & ~both] = 1
        out[short & ~both] = -1
    out[: max(int(warmup), 0)] = np.nan
    return out, info


def apply_repeat(dirs: np.ndarray, fr: ft.Frame, cfg: dict[str, Any], params: dict[str, Any],
                 max_horizon: int) -> np.ndarray:
    """Indexy signálnych barov po pravidle opakovania."""
    rp = cfg.get("repeat") or {"mode": "every"}
    mode = rp.get("mode", "every")
    cand = np.flatnonzero(~np.isnan(dirs))
    if mode == "every" or len(cand) == 0:
        return cand
    if mode == "first":
        prev = np.concatenate([[np.nan], dirs[:-1]])
        keep = np.isnan(prev[cand]) | (prev[cand] != dirs[cand])
        return cand[keep]
    out: list[int] = []
    if mode in ("cooldown", "non_overlapping"):
        gap = int(rp.get("bars") or 0) if mode == "cooldown" else int(max_horizon)
        nxt = -1
        for i in cand:
            if i > nxt:
                out.append(int(i))
                nxt = i + gap
        return np.asarray(out, dtype=int)
    if mode == "session_once":
        td = fr.trading_day.to_numpy()
        seen = set()
        for i in cand:
            if td[i] not in seen:
                seen.add(td[i])
                out.append(int(i))
        return np.asarray(out, dtype=int)
    if mode == "reset":
        reset = _is_true(hy.evaluate(rp["reset"], fr, params))
        armed, last = True, -1
        rs = np.flatnonzero(reset)
        for i in cand:
            if not armed:
                k = np.searchsorted(rs, last + 1)
                if k < len(rs) and rs[k] <= i:
                    armed = True
            if armed:
                out.append(int(i))
                armed, last = False, int(i)
        return np.asarray(out, dtype=int)
    raise hy.HypothesisError(f"neznáme pravidlo opakovania {mode!r}")


def entries(fr: ft.Frame, entry: dict[str, Any], direction: str | None = None, *, pass_pts: float = 0.0,
            switches: Any = None) -> dict[str, np.ndarray]:
    """Vstup pre každý bar ako signálny: cena, čas, bar vstupu, príznak teoretického predpokladu.

    - `order` potrebuje smer hypotézy (`direction` long alebo short); ostatné vstupy smer nečítajú.
    - `pass_pts` (fill v2) a `switches` (`roll: adjust`) číta len `order`.
    """
    b = fr.bars
    n = len(b)
    mode = entry.get("mode", "next_open")
    idx = np.arange(n)
    if mode == "next_open":
        j = idx + 1
        ok = j < n
        jj = np.minimum(j, n - 1)
        price = np.where(ok, b["open"].to_numpy()[jj], np.nan)
        time = np.where(ok, b["date"].to_numpy(dtype="datetime64[ns]")[jj], np.datetime64("NaT", "ns"))
        return {"price": price, "time": time, "bar": np.where(ok, j, -1), "theoretical": np.zeros(n, dtype=bool)}
    if mode == "signal_close":
        j = idx + 1
        ok = j < n
        ct = fr.close_time.to_numpy(dtype="datetime64[ns]")
        # `stamp`: cena je close posledného 1m baru, teda pred `close_time` (rolovanie `roll: adjust`)
        return {"price": np.where(ok, b["close"].to_numpy(), np.nan), "time": ct,
                "bar": np.where(ok, j, -1), "theoretical": np.ones(n, dtype=bool), "stamp": ct - np.timedelta64(1, "ns")}
    if mode == "latency":
        if fr.m1 is None:
            raise hy.HypothesisError("vstup s latenciou potrebuje 1m sviečky")
        lat = pd.Timedelta(minutes=float(entry.get("latency_minutes", 1)))
        want = (fr.close_time + lat).to_numpy(dtype="datetime64[ns]")
        m1d = fr.m1["date"].to_numpy(dtype="datetime64[ns]")
        k = np.searchsorted(m1d, want, side="left")
        ok = k < len(m1d)
        kk = np.minimum(k, len(m1d) - 1)
        t = np.where(ok, m1d[kk], np.datetime64("NaT", "ns"))
        price = np.where(ok, fr.m1["open"].to_numpy()[kk], np.nan)
        bars_d = b["date"].to_numpy(dtype="datetime64[ns]")
        j = np.searchsorted(bars_d, t, side="right") - 1
        ok &= j > idx
        return {"price": np.where(ok, price, np.nan), "time": t, "bar": np.where(ok, j, -1),
                "theoretical": np.zeros(n, dtype=bool)}
    if mode == "order":
        return _order_entries(fr, entry, direction, pass_pts=pass_pts, switches=switches)
    raise hy.HypothesisError(f"neznámy vstup {mode!r}")


def _order_entries(fr: ft.Frame, entry: dict[str, Any], direction: str | None, *, pass_pts: float = 0.0,
                   switches: Any = None) -> dict[str, np.ndarray]:
    """Limitný alebo stop príkaz po zatvorení signálneho baru, plnený na 1m sviečkach (§8.2).

    - Úroveň príkazu je close signálneho baru ∓ `offset_atr` × ATR(14) toho baru; obe hodnoty sú známe pri zatvorení.
    - Long limit je pod close, long stop nad close; short naopak.
    - Príkaz platí `valid_minutes` minút kalendárneho času od zatvorenia baru; nenaplnený príkaz vstup nemá.
    - Limit sa naplní, keď cena prejde cez úroveň o `pass_pts` (fill v2 `pass_ticks`), za úroveň alebo lepší open.
    - Stop sa naplní pri dotyku úrovne, za úroveň alebo horší open (medzera cez úroveň).
    - Pri `roll: adjust` sa úroveň po prepnutí kontraktu v okne platnosti násobí skokom `jump`.
    - `fill_hi` a `fill_lo` sú konzervatívne extrémy minúty plnenia pre cestu: nepriaznivý celý,
      priaznivý len close minúty alebo cena plnenia.
    """
    if direction not in ("long", "short"):
        raise hy.HypothesisError("vstup `order` potrebuje smer long alebo short")
    b = fr.bars
    n = len(b)
    m1 = fr.m1 if fr.m1 is not None else (b if fr.tf_minutes == 1 else None)
    if m1 is None:
        raise hy.HypothesisError("vstup `order` potrebuje 1m sviečky")
    long = direction == "long"
    limit = entry.get("type") == "limit"
    sign = (-1.0 if long else 1.0) if limit else (1.0 if long else -1.0)
    atr = fr.series("atr", length=14).to_numpy()
    level = b["close"].to_numpy(dtype="float64") + sign * float(entry.get("offset_atr", 0)) * atr
    ct = fr.close_time.to_numpy(dtype="datetime64[ns]")
    end = ct + np.timedelta64(int(entry["valid_minutes"]), "m")
    m1d = m1["date"].to_numpy(dtype="datetime64[ns]")
    mo, mh, ml, mc = (m1[c].to_numpy(dtype="float64") for c in ("open", "high", "low", "close"))
    k0 = np.searchsorted(m1d, ct, side="left")
    k1 = np.searchsorted(m1d, end, side="left")
    price = np.full(n, np.nan)
    kfill = np.full(n, -1)
    todo = np.flatnonzero((k0 < k1) & ~np.isnan(level))
    # long limit a short stop sa plnia smerom dole (low), long stop a short limit smerom hore (high)
    below = limit == long
    need = float(pass_pts) if limit else 0.0
    sw = [(np.datetime64(t, "ns"), float(j)) for t, j in (switches or ()) if j is not None]
    off = 0
    while len(todo):
        k = k0[todo] + off
        alive = k < k1[todo]
        todo, k = todo[alive], k[alive]
        if not len(todo):
            break
        lv = level[todo]
        for tsw, j in sw:                         # úroveň starého kontraktu v cenách nového kontraktu
            lv = np.where((ct[todo] < tsw) & (m1d[k] >= tsw), lv * j, lv)
        hit = ml[k] <= lv - need if below else mh[k] >= lv + need
        fill = np.minimum(mo[k], lv) if below else np.maximum(mo[k], lv)
        price[todo[hit]] = fill[hit]
        kfill[todo[hit]] = k[hit]
        todo = todo[~hit]
        off += 1
    ok = kfill >= 0
    kk = np.maximum(kfill, 0)
    t = np.where(ok, m1d[kk], np.datetime64("NaT", "ns"))
    j = np.searchsorted(b["date"].to_numpy(dtype="datetime64[ns]"), t, side="right") - 1
    ok &= (j > np.arange(n)) & (j < n)
    if long:
        f_hi, f_lo = np.maximum(mc[kk], price), ml[kk]
    else:
        f_hi, f_lo = mh[kk], np.minimum(mc[kk], price)
    nan = np.full(n, np.nan)
    return {"price": np.where(ok, price, np.nan), "time": np.where(ok, t, np.datetime64("NaT", "ns")),
            "bar": np.where(ok, j, -1), "theoretical": np.zeros(n, dtype=bool),
            "fill_hi": np.where(ok, f_hi, nan), "fill_lo": np.where(ok, f_lo, nan)}


def _regime(fr: ft.Frame) -> tuple[np.ndarray, np.ndarray]:
    pct = fr.series("atr_percentile", **REGIME_ATR).to_numpy()
    vol = np.where(np.isnan(pct), "unknown", np.where(pct < 100 / 3, "low", np.where(pct > 200 / 3, "high", "mid")))
    ema = fr.series("ema", length=50)
    slope = (ema - ema.shift(10)).to_numpy()
    atr = fr.series("atr", length=14).to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        s = slope / atr
    trend = np.where(np.isnan(s), "unknown", np.where(s > 0.5, "up", np.where(s < -0.5, "down", "flat")))
    return vol, trend


def scan(fr: ft.Frame, cfg: dict[str, Any], params: dict[str, Any], *, market: str, tf: str, experiment: str,
         variant_id: str, warmup: int, max_horizon: int, entry: dict[str, np.ndarray] | None = None,
         ) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Tabuľka udalostí jedného variantu a informácia o skenovaní."""
    dirs, info = event_mask(fr, cfg, params, warmup)
    idx = apply_repeat(dirs, fr, cfg, params, max_horizon)
    en = entry or entries(fr, cfg.get("entry") or {"mode": "next_open"}, cfg.get("direction"))
    idx = idx[en["bar"][idx] >= 0] if len(idx) else idx
    info.update({"candidates": int(np.sum(~np.isnan(dirs))), "events": int(len(idx)), "warmup_bars": int(warmup)})
    b = fr.bars
    vol, trend = _regime(fr)
    atr = fr.series("atr", length=14).to_numpy()
    rows = {
        "event_id": [f"{experiment}-{variant_id}-{market}-{tf}-{k}" for k in range(len(idx))],
        "experiment_id": experiment, "market": market, "timeframe": tf, "parameter_set_id": variant_id,
        "signal_index": idx, "timestamp": b["date"].to_numpy(dtype="datetime64[ns]")[idx], "signal_available": fr.close_time.to_numpy(dtype="datetime64[ns]")[idx],
        "direction": dirs[idx].astype(int) if len(idx) else np.array([], dtype=int),
        "signal_price": b["close"].to_numpy()[idx], "entry_time": en["time"][idx], "entry_price": en["price"][idx],
        "entry_index": en["bar"][idx], "theoretical_entry": en["theoretical"][idx], "atr": atr[idx],
        "session": np.where(fr.rth.to_numpy()[idx], "rth", "eth"),
        "trading_day": fr.trading_day.to_numpy()[idx].astype(str), "regime_vol": vol[idx], "regime_trend": trend[idx],
    }
    if "fill_hi" in en:                                     # vstup `order`: extrémy minúty plnenia pre cestu
        rows["fill_hi"], rows["fill_lo"] = en["fill_hi"][idx], en["fill_lo"][idx]
    ev = pd.DataFrame(rows)
    seen: set[str] = set()
    nodes = hy.leaves(cfg["event"], params) + [x for f in cfg.get("filters") or [] for x in hy.leaves(f["expr"], params)]
    for leaf in nodes:
        key = "feat:" + json.dumps(leaf, sort_keys=True, default=str)
        if key in seen:
            continue
        seen.add(key)
        ev[key] = hy.evaluate(leaf, fr, params).to_numpy()[idx]
    return ev, info
