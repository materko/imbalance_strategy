"""Universal Outcome Engine (P5) a Excursion Engine bez bariér (P6).

- Horizont `h` je počet barov po signálnom bare; výstup je close baru `i + h`.
- Udalosť aj kontrolná vzorka používajú tie isté polia `BarOutcomes`, takže metrika je rovnaká.
- Normalizácia: body, ticky, percentá, ATR pri signáli, USD a výsledok po nákladoch.
- Náklad za obchod sú dve strany z `fill_v2.json` (poplatok, polovica spreadu a sklz market príkazu).
- Horizont za koncom povolených dát je neúplné pozorovanie (`complete` = False), do štatistiky nejde.
- Horizont cez deň rolovania front-month (±1 deň) má príznak `roll_cross` a do štatistiky nejde (`roll: exclude`).
- Pri `roll: adjust` sa ceny nového kontraktu v horizonte delia skokom `jump` rolovania (pomerová úprava na starý kontrakt).
- Pri `roll: adjust` ostáva `roll_cross` len pri rolovaní bez `jump`.
- MAE a MFE sú v ATR pri signáli, od baru vstupu po bar `i + h`, vždy ≥ 0.
- `rel_pct` je výnos voči inému trhu (close druhého trhu pri signáli a pri výstupe, teoretický predpoklad).
- Bariérová analýza je v `tester.research.barrier`.
"""

from __future__ import annotations

import warnings
from datetime import date
from typing import Any, NamedTuple, Sequence

import numpy as np
import pandas as pd

from . import features as ft
from . import hypothesis as hy

__all__ = ["BarOutcomes", "event_outcomes", "excursions", "roll_windows", "roll_switches", "RollAdjust", "path_prices",
           "roll_in_warmup", "ROLL_MODES", "TARGETS_ATR"]

#: predvolená mriežka cieľov a MAE/MFE v ATR (§9.1)
TARGETS_ATR = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0)
#: zaobchádzanie s horizontom cez rolovanie (pole hypotézy `roll`, predvolené `exclude`)
ROLL_MODES = hy.ROLL_MODES


class RollAdjust(NamedTuple):
    """Pomerová úprava cien cez rolovanie (`roll: adjust`).

    - `stamp` je čas minúty ceny vstupu pre každý bar ako signálny.
    - `switches` sú dvojice (čas prepnutia kontraktu, `jump`) s platným `jump`.
    """
    stamp: np.ndarray
    switches: tuple[tuple[np.datetime64, float], ...]


def roll_windows(rolls: Sequence[dict[str, Any]]) -> list[tuple[np.datetime64, np.datetime64]]:
    """Okná rolovania (deň pred až deň po dni nového kontraktu) v UTC; každý záznam je rolovanie.

    Prvý záznam `rolls.json` (začiatok archívu) odstráni načítač; záznam nepotrebuje kľúč `from` (audit A1.1).
    """
    out = []
    for r in rolls:
        t = pd.Timestamp(date.fromisoformat(r["date"]), tz="UTC")
        out.append(((t - pd.Timedelta(days=1)).to_datetime64(), (t + pd.Timedelta(days=1)).to_datetime64()))
    return out


def roll_switches(rolls: Sequence[dict[str, Any]]) -> list[tuple[np.datetime64, float | None]]:
    """Čas prepnutia kontraktu (00:00 UTC dňa rolovania) a `jump` pre každé rolovanie v poradí `roll_windows`.

    - `jump` je close nového kontraktu / close starého (`tradebot.core.rolls`); chýbajúci alebo neplatný je None.
    """
    out: list[tuple[np.datetime64, float | None]] = []
    for r in rolls:
        t = pd.Timestamp(date.fromisoformat(r["date"]), tz="UTC").tz_localize(None).to_datetime64()
        try:
            j = float(r.get("jump"))
        except (TypeError, ValueError):
            j = None
        out.append((np.datetime64(t, "ns"), j if j is not None and np.isfinite(j) and j > 0 else None))
    return out


def _divisor(stamp: np.ndarray, new: Any, switches: Sequence[tuple[np.datetime64, float]], *,
             strict: bool) -> np.ndarray:
    """Súčin `jump` rolovaní medzi vstupom (`stamp`) a cenou (`new` je čas ceny; `strict`: cena je close baru)."""
    new = np.asarray(new, dtype="datetime64[ns]")
    out = np.ones(np.broadcast(stamp, new).shape)
    for t, j in switches:
        after = new > t if strict else new >= t
        out = np.where((stamp < t) & after, out * j, out)
    return out


def roll_in_warmup(fr: ft.Frame, idx: np.ndarray, warmup: int,
                   rolls: Sequence[tuple[np.datetime64, np.datetime64]]) -> np.ndarray:
    """True pre udalosť, ktorej okno zahriatia (`warmup` barov pred signálom až close signálu) obsahuje deň rolovania.

    - Skok kontraktu je o 00:00 UTC dňa rolovania, teda deň po začiatku okna rolovania (audit A1.7, C).
    """
    idx = np.asarray(idx, dtype=int)
    if not len(idx) or not rolls:
        return np.zeros(len(idx), dtype=bool)
    d = fr.bars["date"].to_numpy(dtype="datetime64[ns]")
    t = np.sort(np.array([r[0] for r in rolls], dtype="datetime64[ns]") + np.timedelta64(1, "D"))
    ws = d[np.maximum(idx - int(warmup), 0)]
    se = fr.close_time.to_numpy(dtype="datetime64[ns]")[idx]
    return np.searchsorted(t, se, "right") > np.searchsorted(t, ws, "left")


class BarOutcomes:
    """Výsledok pri horizonte `h` pre každý bar ako signálny (long smer; smer sa násobí neskôr)."""

    def __init__(self, fr: ft.Frame, h: int, entry: dict[str, np.ndarray], inst: Any,
                 rolls: Sequence[tuple[np.datetime64, np.datetime64]] = (), *, prior_bars: int = 1,
                 atr_length: int = 14, relative: np.ndarray | None = None,
                 switches: Sequence[tuple[np.datetime64, float | None]] | None = None):
        b = fr.bars
        n = len(b)
        self.h = int(h)
        idx = np.arange(n)
        x = idx + self.h
        ok = (x < n) & (entry["bar"] >= 0) & (entry["bar"] <= np.minimum(x, n - 1))
        xx = np.minimum(x, n - 1)
        close = b["close"].to_numpy(dtype="float64")
        self.entry_price = entry["price"]
        self.exit_price = np.where(ok, close[xx], np.nan)
        exit_time = np.where(ok, fr.close_time.to_numpy(dtype="datetime64[ns]")[xx], np.datetime64("NaT", "ns"))
        roll = np.zeros(n, dtype=bool)
        et = entry["time"]
        #: `roll: adjust` (`switches` nie je None): delitel ceny výstupu a úprava cesty; inak None
        self.adjust: RollAdjust | None = None
        self.roll_divisor: np.ndarray | None = None
        if switches is None:
            for a, z in rolls:
                roll |= ok & (et <= z) & (exit_time >= a)
        else:
            if len(switches) != len(rolls):
                raise ValueError("`switches` a `rolls` majú rovnaký počet rolovaní")
            for (a, z), (_, j) in zip(rolls, switches):
                if j is None:
                    roll |= ok & (et <= z) & (exit_time >= a)
            good = tuple((t, j) for t, j in switches if j is not None)
            stamp = np.asarray(entry.get("stamp", et), dtype="datetime64[ns]")
            self.adjust = RollAdjust(stamp, good)
            # close baru výstupu je z nového kontraktu, keď bar zatvára po prepnutí
            self.roll_divisor = np.where(ok, _divisor(stamp, exit_time, good, strict=True), 1.0)
            self.exit_price = self.exit_price / self.roll_divisor
        self.roll = roll
        self.atr = fr.series("atr", length=atr_length).to_numpy()
        self.complete = ok & ~np.isnan(self.entry_price) & ~np.isnan(self.atr) & (self.atr > 0)
        self.eligible = self.complete & ~roll
        self.gross_pts = self.exit_price - self.entry_price
        self.cost_pts = 2 * float(inst.cost_side) + np.abs(self.entry_price) * 2 * float(inst.cost_side_pct) / 100
        prior = close - np.concatenate([np.full(prior_bars, np.nan), close[:-prior_bars]]) if n > prior_bars \
            else np.full(n, np.nan)
        self.prior_sign = np.sign(prior)
        lr = np.log(b["close"]).diff()
        if self.adjust is not None and self.adjust.switches:
            # výnos baru, ktorý prvý zatvára na novom kontrakte, je bez skoku rolovania
            ct = fr.close_time.to_numpy(dtype="datetime64[ns]")
            lr = lr.copy()
            for t, j in self.adjust.switches:
                k = int(np.searchsorted(ct, t, "right"))
                if 0 < k < n:
                    lr.iloc[k] -= np.log(j)
        self.fvol = lr.rolling(self.h, min_periods=self.h).std().shift(-self.h).to_numpy() if self.h >= 2 \
            else np.full(n, np.nan)
        self.tick = float(inst.tick_size)
        self.point_value = float(inst.point_value)
        self.hour = fr.ny.dt.hour.to_numpy()
        self.rel_ret = None
        if relative is not None:
            rel = np.asarray(relative, dtype="float64")
            with np.errstate(invalid="ignore", divide="ignore"):
                self.rel_ret = np.where(ok, rel[xx] / rel - 1, np.nan)

    def centered_on(self, metric: str) -> float:
        """Nepodmienený priemer kladnej metriky (`abs_atr`, `fvol`) cez všetky bary `eligible`; inak 0."""
        cache = self.__dict__.setdefault("_center", {})
        if metric not in cache:
            el = np.flatnonzero(self.eligible)
            with np.errstate(invalid="ignore", divide="ignore"):
                if metric == "abs_atr":
                    v = np.abs(self.gross_pts[el]) / self.atr[el]
                elif metric == "fvol":
                    v = self.fvol[el]
                else:
                    v = np.zeros(0)
            v = v[np.isfinite(v)]
            cache[metric] = float(v.mean()) if len(v) else 0.0
        return cache[metric]

    def values(self, metric: str, idx: np.ndarray, dirs: np.ndarray, *, atr_idx: np.ndarray | None = None,
               cost_mult: float = 1.0, centered: bool = True) -> np.ndarray:
        """Metrika pre signálne bary `idx` so smermi `dirs` (+1, −1, 0).

        - `atr_idx`: bary, z ktorých sa berie ATR (oneskorený vstup normalizuje ATR pôvodného signálu).
        - `cost_mult`: násobok nákladu (citlivosť na náklady).
        - `abs_atr` a `fvol` sú vždy kladné, preto metrika je prebytok nad priemerom všetkých barov `eligible`
          (`centered_on`, audit A2.4); `centered=False` dá surovú hodnotu (stĺpce udalostí, audit C.4).
        """
        g = self.gross_pts[idx]
        c = (self.cost_pts[idx] if np.ndim(self.cost_pts) else np.full(len(idx), float(self.cost_pts))) * cost_mult
        a = self.atr[idx if atr_idx is None else atr_idx]
        d = np.asarray(dirs, dtype="float64")
        with np.errstate(invalid="ignore", divide="ignore"):
            if metric == "gross_pts":
                return d * g
            if metric == "net_pts":
                return d * g - c
            if metric == "gross_atr":
                return d * g / a
            if metric == "net_atr":
                return (d * g - c) / a
            if metric == "net_usd":
                return (d * g - c) * self.point_value
            if metric == "net_ticks":
                return (d * g - c) / self.tick
            if metric == "net_pct":
                return (d * g - c) / self.entry_price[idx] * 100
            if metric == "abs_atr":
                return np.abs(g) / a - (self.centered_on(metric) if centered else 0.0)
            if metric == "cont_net_atr":
                return (self.prior_sign[idx] * g - c) / a
            if metric == "rev_net_atr":
                return (-self.prior_sign[idx] * g - c) / a
            if metric == "fvol":
                return self.fvol[idx] - (self.centered_on(metric) if centered else 0.0)
            if metric == "rel_pct":
                if self.rel_ret is None:
                    raise hy.HypothesisError("rel_pct potrebuje `outcome_params.relative_to`")
                own = self.exit_price[idx] / self.entry_price[idx] - 1
                return d * (own - self.rel_ret[idx]) * 100
        raise hy.HypothesisError(f"neznáma metrika {metric!r}")


def event_outcomes(ev: pd.DataFrame, by_h: dict[int, BarOutcomes], cfg: dict[str, Any]) -> pd.DataFrame:
    """Výsledky udalostí pri každom horizonte (stĺpce `<metrika>_h<h>`, `complete_h<h>`, `roll_h<h>`).

    - Pri `roll: adjust` pribudne stĺpec `roll_adj_h<h>` (delitel ceny výstupu, 1 = bez rolovania v horizonte).
    """
    idx = ev["signal_index"].to_numpy(dtype=int)
    d = ev["direction"].to_numpy(dtype="float64")
    directional = cfg["direction"] != "nondirectional"
    cols: dict[str, Any] = {}
    for h, bo in by_h.items():
        cols[f"complete_h{h}"] = bo.complete[idx]
        cols[f"roll_h{h}"] = bo.roll[idx]
        if bo.roll_divisor is not None:
            cols[f"roll_adj_h{h}"] = bo.roll_divisor[idx]
        cols[f"exit_price_h{h}"] = bo.exit_price[idx]
        metrics = ["abs_atr", "cont_net_atr", "rev_net_atr", "fvol"] + (["rel_pct"] if bo.rel_ret is not None else [])
        if directional:
            metrics = ["gross_pts", "net_pts", "gross_atr", "net_atr", "net_usd", "net_ticks", "net_pct"] + metrics
        for m in metrics:
            cols[f"{m}_h{h}"] = bo.values(m, idx, d, centered=False)
    return pd.concat([ev.reset_index(drop=True), pd.DataFrame(cols)], axis=1)


def path_prices(fr: ft.Frame, ev: pd.DataFrame, horizon: int, *,
                adjust: RollAdjust | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """High, low a open barov `i + 1` až `i + horizon` od baru vstupu (NaN pred vstupom a za dátami) a maska `inside`.

    - Pri vstupe uprostred baru (latencia) sa high a low baru vstupu berú z 1m sviečok od času vstupu.
    - Open baru vstupu je pri latencii cena vstupu (audit A1.9).
    - `adjust` (`roll: adjust`) delí ceny nového kontraktu skokom `jump`; high a low podľa close baru, open podľa open.
    - Bar cez prepnutie (TF nezarovnaný na 00:00 UTC) berie high a low z 1m sviečok, každú so svojím delitelom.
    - Vstup `order` (stĺpce `fill_hi`, `fill_lo`): bar vstupu berie konzervatívne extrémy minúty plnenia a 1m sviečky
      po nej; open baru vstupu je cena plnenia.
    """
    b = fr.bars
    n = len(b)
    idx = ev["signal_index"].to_numpy(dtype=int)
    jb = ev["entry_index"].to_numpy(dtype=int)
    k = np.arange(1, int(horizon) + 1)
    pos = idx[:, None] + k[None, :]
    inside = (pos < n) & (pos >= jb[:, None])
    pp = np.minimum(pos, n - 1)
    hi = np.where(inside, b["high"].to_numpy(dtype="float64")[pp], np.nan)
    lo = np.where(inside, b["low"].to_numpy(dtype="float64")[pp], np.nan)
    op = np.where(inside, b["open"].to_numpy(dtype="float64")[pp], np.nan)
    if len(idx) and "entry_time" in ev.columns:
        bar_d = b["date"].to_numpy(dtype="datetime64[ns]")
        et = pd.to_datetime(ev["entry_time"]).to_numpy(dtype="datetime64[ns]")
        jj = np.minimum(jb, n - 1)
        late = (jb < n) & (et > bar_d[jj])
        col = jb - idx - 1
        late &= (col >= 0) & (col < len(k))
        if "fill_hi" in ev.columns:
            # vstup `order`: minúta plnenia má konzervatívne extrémy `fill_hi`/`fill_lo`, potom 1m do konca baru
            fh, fl = ev["fill_hi"].to_numpy(dtype="float64"), ev["fill_lo"].to_numpy(dtype="float64")
            order = (jb < n) & (col >= 0) & (col < len(k)) & ~np.isnan(fh)
            late &= ~order
            if order.any():
                entry_o = ev["entry_price"].to_numpy(dtype="float64")
                m1o = fr.m1 if fr.m1 is not None else b
                m1do = m1o["date"].to_numpy(dtype="datetime64[ns]")
                h1o, l1o = m1o["high"].to_numpy(dtype="float64"), m1o["low"].to_numpy(dtype="float64")
                tfdo = np.timedelta64(int(fr.tf_minutes), "m")
                b0 = np.searchsorted(m1do, et, "left") + 1
                b1 = np.searchsorted(m1do, bar_d[jj] + tfdo, "left")
                for e in np.flatnonzero(order):
                    c = col[e]
                    hh, ll = fh[e], fl[e]
                    if b1[e] > b0[e]:
                        hh, ll = max(hh, h1o[b0[e]:b1[e]].max()), min(ll, l1o[b0[e]:b1[e]].min())
                    hi[e, c], lo[e, c], op[e, c] = hh, ll, entry_o[e]
        if late.any():
            entry = ev["entry_price"].to_numpy(dtype="float64")
            m1 = fr.m1 if fr.m1 is not None else b
            m1d = m1["date"].to_numpy(dtype="datetime64[ns]")
            h1, l1 = m1["high"].to_numpy(dtype="float64"), m1["low"].to_numpy(dtype="float64")
            tfd = np.timedelta64(int(fr.tf_minutes), "m")
            a0 = np.searchsorted(m1d, et, "left")
            a1 = np.searchsorted(m1d, bar_d[jj] + tfd, "left")
            for e in np.flatnonzero(late):
                c = col[e]
                if a1[e] > a0[e]:
                    hi[e, c], lo[e, c] = h1[a0[e]:a1[e]].max(), l1[a0[e]:a1[e]].min()
                else:
                    hi[e, c] = lo[e, c] = np.nan
                op[e, c] = entry[e]
    if adjust is not None and adjust.switches and len(idx):
        st = adjust.stamp[idx][:, None]
        ct = fr.close_time.to_numpy(dtype="datetime64[ns]")[pp]
        dv = _divisor(st, ct, adjust.switches, strict=True)
        hi, lo = hi / dv, lo / dv
        bd = b["date"].to_numpy(dtype="datetime64[ns]")[pp]
        op = op / _divisor(st, bd, adjust.switches, strict=False)
        # bar cez prepnutie (TF nezarovnaný na 00:00 UTC) má high a low z oboch kontraktov: prepočet z 1m (audit A7)
        sw = np.array([t for t, _ in adjust.switches], dtype="datetime64[ns]")
        mixed = inside & ((bd[..., None] < sw) & (sw < ct[..., None])).any(axis=-1)
        if mixed.any() and fr.m1 is not None and fr.tf_minutes > 1:
            m1d = fr.m1["date"].to_numpy(dtype="datetime64[ns]")
            h1, l1 = fr.m1["high"].to_numpy(dtype="float64"), fr.m1["low"].to_numpy(dtype="float64")
            et = (pd.to_datetime(ev["entry_time"]).to_numpy(dtype="datetime64[ns]") if "entry_time" in ev.columns
                  else np.full(len(idx), np.datetime64("NaT", "ns")))
            fh = ev["fill_hi"].to_numpy(dtype="float64") if "fill_hi" in ev.columns else np.full(len(idx), np.nan)
            fl = ev["fill_lo"].to_numpy(dtype="float64") if "fill_lo" in ev.columns else np.full(len(idx), np.nan)
            for e, c in zip(*np.nonzero(mixed)):
                a0 = bd[e, c] if np.isnat(et[e]) else max(bd[e, c], et[e])
                fill_bar = not np.isnan(fh[e]) and c == jb[e] - idx[e] - 1
                i0, i1 = np.searchsorted(m1d, a0, "left") + int(fill_bar), np.searchsorted(m1d, ct[e, c], "left")
                if fill_bar:                          # vstup `order`: minúta plnenia v cenách svojho kontraktu (delitel 1)
                    hh, ll = fh[e], fl[e]
                    if i1 > i0:
                        d1 = _divisor(adjust.stamp[idx[e]], m1d[i0:i1], adjust.switches, strict=False)
                        hh, ll = max(hh, (h1[i0:i1] / d1).max()), min(ll, (l1[i0:i1] / d1).min())
                    hi[e, c], lo[e, c] = hh, ll
                elif i1 > i0:
                    d1 = _divisor(adjust.stamp[idx[e]], m1d[i0:i1], adjust.switches, strict=False)
                    hi[e, c], lo[e, c] = (h1[i0:i1] / d1).max(), (l1[i0:i1] / d1).min()
    return hi, lo, op, inside


#: najviac bodov krivky `path` v súhrne (veľkosť `summary.json` pri dlhých horizontoch)
PATH_POINTS = 500


def excursions(fr: ft.Frame, ev: pd.DataFrame, horizons: Sequence[int], *, targets: Sequence[float] = TARGETS_ATR,
               reference: Any = None, params: dict[str, Any] | None = None,
               valid: dict[int, np.ndarray] | None = None,
               adjust: RollAdjust | None = None) -> tuple[pd.DataFrame, dict[str, Any]]:
    """MAE, MFE, čas do nich, zásahy cieľov a návrat k referencii.

    - Vráti stĺpce udalostí a súhrn po horizontoch (priemer, percentily, pravdepodobnosti).
    - Pri nesmerovej udalosti merá pohyb hore (`up`) a dole (`down`) namiesto MFE a MAE.
    - `valid` (horizont -> maska) vylúči zo súhrnu neúplné pozorovania a rolovanie.
    - `adjust` (`roll: adjust`) upraví cestu cez rolovanie (`path_prices`).
    - Súhrn `path` má kumulatívne MFE a MAE (pri nesmerovej udalosti `up` a `down`) po baroch `at` do najdlhšieho
      horizontu: priemer a medián cez udalosti, ktoré sú úplné a bez rolovania pri najdlhšom horizonte.
      - Pri najdlhšom horizonte nad `PATH_POINTS` barov je `at` rovnomerný výber `PATH_POINTS` barov plus horizonty.
      - Bar pred vstupom (napríklad `entry: latency`) sa do štatistiky baru nezaráta; počet je v `n_at`.
      - Pri zmesi smerových a nesmerových udalostí berie krivka len smerové.
    """
    b = fr.bars
    n = len(b)
    hmax = int(max(horizons))
    idx = ev["signal_index"].to_numpy(dtype=int)
    entry = ev["entry_price"].to_numpy(dtype="float64")
    atr = ev["atr"].to_numpy(dtype="float64")
    d = ev["direction"].to_numpy(dtype="float64")
    m = len(idx)
    if m == 0:
        return pd.DataFrame(index=ev.index), {}
    k = np.arange(1, hmax + 1)
    hi, lo, _, inside = path_prices(fr, ev, hmax, adjust=adjust)
    up = (hi - entry[:, None]) / atr[:, None]
    dn = (entry[:, None] - lo) / atr[:, None]
    nondir = d == 0
    fav = np.where(d[:, None] < 0, dn, up)
    adv = np.where(d[:, None] < 0, up, dn)
    with np.errstate(invalid="ignore"):
        cfav = np.fmax.accumulate(np.nan_to_num(fav, nan=-np.inf), axis=1)
        cadv = np.fmax.accumulate(np.nan_to_num(adv, nan=-np.inf), axis=1)
    cfav = np.where(np.isfinite(cfav), np.maximum(cfav, 0.0), np.nan)
    cadv = np.where(np.isfinite(cadv), np.maximum(cadv, 0.0), np.nan)
    last_ok = (idx[:, None] + k[None, :] < n)
    cfav = np.where(last_ok, cfav, np.nan)
    cadv = np.where(last_ok, cadv, np.nan)
    cols: dict[str, Any] = {}
    summary: dict[str, Any] = {"horizons": {}, "targets_atr": list(targets)}
    lab_f, lab_a = ("mfe", "mae")
    for h in horizons:
        f_h, a_h = cfav[:, h - 1], cadv[:, h - 1]
        cols[f"{lab_f}_atr_h{h}"] = np.where(nondir, np.nan, f_h)
        cols[f"{lab_a}_atr_h{h}"] = np.where(nondir, np.nan, a_h)
        cols[f"up_atr_h{h}"] = np.where(nondir, f_h, np.nan)
        cols[f"down_atr_h{h}"] = np.where(nondir, a_h, np.nan)
    # časy a zásahy cieľov pri najdlhšom horizonte
    with np.errstate(invalid="ignore"):
        t_mfe = np.where(np.isnan(cfav[:, -1]), np.nan, np.nanargmax(np.nan_to_num(fav, nan=-np.inf), axis=1) + 1.0)
        t_mae = np.where(np.isnan(cadv[:, -1]), np.nan, np.nanargmax(np.nan_to_num(adv, nan=-np.inf), axis=1) + 1.0)
    cols[f"t_{lab_f}_h{hmax}"] = t_mfe
    cols[f"t_{lab_a}_h{hmax}"] = t_mae
    for t in targets:
        hit = cfav >= t
        first = np.where(hit.any(axis=1), hit.argmax(axis=1) + 1.0, np.nan)
        cols[f"t_target_{t:g}atr"] = first
        hit_a = cadv >= t
        cols[f"t_adverse_{t:g}atr"] = np.where(hit_a.any(axis=1), hit_a.argmax(axis=1) + 1.0, np.nan)
    if reference is not None:
        ref = hy.evaluate(reference, fr, params or {}).to_numpy()[idx]
        above = b["close"].to_numpy()[idx] > ref
        touch = np.where(above[:, None], lo <= ref[:, None], hi >= ref[:, None])
        touch &= inside
        cols[f"t_revert_h{hmax}"] = np.where(touch.any(axis=1), touch.argmax(axis=1) + 1.0, np.nan)
        cols["revert_ref"] = ref
    out = pd.DataFrame(cols, index=ev.index)
    gross_last = None
    if f"gross_atr_h{hmax}" in ev.columns:
        gross_last = ev[f"gross_atr_h{hmax}"].to_numpy()
    sf, sa = ("up", "down") if nondir.all() else (lab_f, lab_a)
    valid = valid or {}
    vmax = valid.get(hmax, np.ones(m, dtype=bool))
    for h in horizons:
        f_h = out[f"{sf}_atr_h{h}"].to_numpy()
        a_h = out[f"{sa}_atr_h{h}"].to_numpy()
        ok = ~np.isnan(f_h) & valid.get(h, np.ones(m, dtype=bool))
        s: dict[str, Any] = {"n": int(ok.sum())}
        if ok.any():
            s.update({
                "mfe_mean": float(np.mean(f_h[ok])), "mae_mean": float(np.mean(a_h[ok])),
                "mfe_pct": {q: float(np.percentile(f_h[ok], q)) for q in (10, 25, 50, 75, 90)},
                "mae_pct": {q: float(np.percentile(a_h[ok], q)) for q in (10, 25, 50, 75, 90)},
                "p_fav": {f"{t:g}": float(np.mean(f_h[ok] >= t)) for t in targets},
                "p_adv": {f"{t:g}": float(np.mean(a_h[ok] >= t)) for t in targets},
            })
        summary["horizons"][int(h)] = s
    if gross_last is not None:
        f_last = out[f"{lab_f}_atr_h{hmax}"].to_numpy()
        ok = ~np.isnan(f_last) & ~np.isnan(gross_last) & vmax
        if ok.any():
            give = f_last[ok] - gross_last[ok]
            summary["giveback_atr"] = {"mean": float(np.mean(give)), "median": float(np.median(give))}
    # kumulatívne MFE a MAE po baroch 1 až najdlhší horizont, udalosti úplné pri najdlhšom horizonte (§9)
    pok = vmax & ~np.isnan(cfav[:, -1]) & (nondir if sf == "up" else ~nondir)
    if pok.any():
        at = np.unique(np.concatenate([np.linspace(1, hmax, min(hmax, PATH_POINTS)).round(),
                                       np.asarray(horizons, dtype=float)]).astype(int))
        pf, pa = cfav[pok][:, at - 1], cadv[pok][:, at - 1]
        cnt = np.sum(~np.isnan(pf), axis=0)
        with np.errstate(invalid="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            stat = {"fav_mean": np.nanmean(pf, axis=0), "adv_mean": np.nanmean(pa, axis=0),
                    "fav_median": np.nanmedian(pf, axis=0), "adv_median": np.nanmedian(pa, axis=0)}
        summary["path"] = {"bars": int(hmax), "at": at.tolist(), "n": int(pok.sum()), "n_at": cnt.tolist(),
                           "labels": [sf, sa], **{k: v.round(6).tolist() for k, v in stat.items()}}
    tm = np.where(vmax, out[f"t_{lab_f}_h{hmax}"].to_numpy(), np.nan)
    if np.any(~np.isnan(tm)):
        summary["time_to_mfe_median"] = float(np.nanmedian(tm))
        summary["time_to_mae_median"] = float(np.nanmedian(np.where(vmax, out[f"t_{lab_a}_h{hmax}"].to_numpy(), np.nan)))
    if reference is not None:
        tr = out[f"t_revert_h{hmax}"].to_numpy()[vmax]
        summary["reversion"] = {"p_revert": float(np.mean(~np.isnan(tr))),
                                "median_bars": float(np.nanmedian(tr)) if np.any(~np.isnan(tr)) else None}
    return out, summary
