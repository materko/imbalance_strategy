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


def entries(fr: ft.Frame, entry: dict[str, Any]) -> dict[str, np.ndarray]:
    """Vstup pre každý bar ako signálny: cena, čas, bar vstupu, príznak teoretického predpokladu."""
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
    raise hy.HypothesisError(f"neznámy vstup {mode!r}")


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
    en = entry or entries(fr, cfg.get("entry") or {"mode": "next_open"})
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
