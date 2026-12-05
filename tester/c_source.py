"""Zdroj trezoru C zo sviečok NinjaTradera — kontrola proti Databentu, čistenie a diery (rozhodnutie 2A, 4. 12. 2026).

SMERNICA V2, zápis 4. 12. 2026: C futures sa smie dopĺňať 1m sviečkami NinjaTradera **len pre symbol, ktorý prešiel
kontrolou proti Databentu** na prekryve, a len pre ten istý kontrakt (MNQ za MNQ; MES za ES až po vlastnej kontrole).
Databento má prednosť všade, kde je. Sviečky MT5 (CFD) sa na trezor nepoužívajú. Tolerancie (`TOLERANCES`, verzia
`TOLERANCES_VERSION`) sú commitnuté **pred** prvou kontrolou — po pohľade na výsledok sa nemenia (nová verzia platí
len pre kontrolu na novom prekryve).

* **Seansa** = obchodný deň CME (18:00 – 17:00 New York), jadro 9:30 – 16:00 New York.
* **Symbol prejde**, keď má prekryv ≥ `min_sessions` seáns a prejde ≥ 90 % z nich.
* **Diera** (deň C bez dostatočného pokrytia alebo s hrubou chybou) = deň bez vstupov (pri `prior_session` aj
  nasledujúca seansa) cez okná `blocked` emulátora; > 10 % seáns C v dierach → trezor C najviac ⏳ (`tester.vault`).

    PY -m tester.c_source check MNQ [--write]      # kontrola na celom prekryve NT × Databento, správa do registra
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import date, datetime, timedelta
from typing import Any, Iterable, Sequence

__all__ = ["TOLERANCES", "TOLERANCES_VERSION", "NT_SYMBOL", "session_of", "validate_session", "validate", "clean_nt",
           "holes", "blocked_windows", "c_minutes", "main"]

#: Tolerancie kontroly (69_A §1.3, schválené 4. 12. 2026). Mení sa len novou verziou pred novou kontrolou.
TOLERANCES_VERSION = "v1"
TOLERANCES: dict[str, float] = {
    "time_match_min": 0.97,        # podiel close zhodných na tick pri posune 0
    "time_vs_shift": 10.0,         # … a > 10× vyšší než pri posune ±1 min
    "median_dclose_ticks": 0.5,    # |medián podpísaného Δclose| seansy (posun kontraktu / ceny)
    "oc_match_min": 0.98,          # O a C zhodné na tick
    "hl_match_min": 0.99,          # H a L zhodné na tick
    "gross_ticks": 4.0,            # hrubá chyba = max |ΔOHLC| > 4 ticky …
    "gross_share_max": 0.003,      # … najviac 0,3 % minút
    "huge_pct": 0.005,             # žiadna minúta s odchýlkou > 0,5 % ceny bez zhody objemu
    "session_hl_ticks": 2.0,       # |Δ high / low seansy| ≤ 2 ticky
    "core_cover_min": 0.99,        # NT má ≥ 99 % minút Databenta v jadre
    "session_cover_min": 0.95,     # … a ≥ 95 % v celej seanse
    "volume_median_lo": 0.95, "volume_median_hi": 1.05,   # medián pomeru objemu
    "volume_minutes_min": 0.99,    # ≥ 99 % minút s |Δ objemu| ≤ 10 %
    "volume_rel": 0.10,
    "symbol_sessions_min": 10,     # prekryv musí mať ≥ 10 seáns
    "symbol_pass_share": 0.90,     # prejsť musí ≥ 90 % seáns
    "holes_share_max": 0.10,       # > 10 % seáns C v dierach -> C najviac ⏳
    "spike_pct": 0.005,            # čistenie: skok a návrat > 0,5 %
}

#: trh §1 -> symbol NinjaTradera toho istého kontraktu. MES za ES len po vlastnej kontrole MES↔ES (objem sa
#: neporovnáva); MYM, 6E, BTC NT zdroj nemajú.
NT_SYMBOL = {"MNQ": "MNQ", "ES": "MES", "MGC": "MGC"}
#: platformy, ktorých sviečky smú do C (MT5 = CFD, nikdy)
ALLOWED_PLATFORMS = ("ninjatrader",)
SESSION_MINUTES = 23 * 60
CORE_MINUTES = 390


def _ny():
    from zoneinfo import ZoneInfo

    return ZoneInfo("America/New_York")


def session_of(ts) -> date:
    """Obchodný deň CME minúty (UTC timestamp): seansa začína 18:00 New York predošlého dňa."""
    loc = ts.tz_convert(_ny()) if hasattr(ts, "tz_convert") else ts.astimezone(_ny())
    return (loc + timedelta(hours=6)).date()


def _add_session(df):
    import pandas as pd

    out = df.copy()
    loc = pd.to_datetime(out["date"], utc=True).dt.tz_convert(_ny())
    out["session"] = (loc + pd.Timedelta(hours=6)).dt.date
    mins = loc.dt.hour * 60 + loc.dt.minute
    out["core"] = (mins >= 9 * 60 + 30) & (mins < 16 * 60)
    return out


def validate_session(nt, db, tick: float, *, volume: bool = True, tol: dict[str, float] | None = None) -> dict[str, Any]:
    """Kontrola jednej seansy (oba rámce už len tej seansy, stĺpce date, OHLCV, core)."""
    import numpy as np
    import pandas as pd

    t = {**TOLERANCES, **(tol or {})}
    out: dict[str, Any] = {"minutes_db": int(len(db)), "minutes_nt": int(len(nt)), "fails": []}
    if db.empty:
        out["fails"].append("Databento nemá seansu")
        out["passed"] = False
        return out
    core_db = db[db["core"]]
    have = db["date"].isin(nt["date"])
    out["cover_session"] = float(have.mean())
    out["cover_core"] = float(db.loc[db["core"], "date"].isin(nt["date"]).mean()) if len(core_db) else 1.0
    if out["cover_core"] < t["core_cover_min"]:
        out["fails"].append(f"jadro pokryté {out['cover_core']:.3f} < {t['core_cover_min']}")
    if out["cover_session"] < t["session_cover_min"]:
        out["fails"].append(f"seansa pokrytá {out['cover_session']:.3f} < {t['session_cover_min']}")
    m = db.merge(nt, on="date", suffixes=("_d", "_n"))
    if m.empty:
        out["fails"].append("bez spoločných minút")
        out["passed"] = False
        return out
    half = tick / 2
    eq = {c: (m[f"{c}_d"] - m[f"{c}_n"]).abs() <= half for c in ("open", "high", "low", "close")}
    out["match"] = {c: float(v.mean()) for c, v in eq.items()}
    # posun hodín: zhoda close pri posune ±1 minúta
    s = nt.set_index("date")["close"]
    shift = []
    for k in (-1, 1):
        sh = s.copy()
        sh.index = sh.index + pd.Timedelta(minutes=k)
        j = db.set_index("date")["close"].to_frame("d").join(sh.rename("n"), how="inner")
        shift.append(float(((j["d"] - j["n"]).abs() <= half).mean()) if len(j) else 0.0)
    out["match_shift"] = max(shift)
    if out["match"]["close"] < t["time_match_min"] or out["match"]["close"] <= t["time_vs_shift"] * out["match_shift"]:
        out["fails"].append(f"čas: zhoda close {out['match']['close']:.3f}, pri ±1 min {out['match_shift']:.3f}")
    dclose = float(np.median((m["close_n"] - m["close_d"]) / tick))
    out["median_dclose_ticks"] = dclose
    if abs(dclose) > t["median_dclose_ticks"]:
        out["fails"].append(f"medián Δclose {dclose:+.1f} ticku (iný kontrakt / posun ceny)")
    if min(out["match"]["open"], out["match"]["close"]) < t["oc_match_min"]:
        out["fails"].append("O/C zhoda pod hranicou")
    if min(out["match"]["high"], out["match"]["low"]) < t["hl_match_min"]:
        out["fails"].append("H/L zhoda pod hranicou")
    dmax = np.max(np.stack([(m[f"{c}_d"] - m[f"{c}_n"]).abs().to_numpy() for c in ("open", "high", "low", "close")]),
                  axis=0)
    out["gross_share"] = float((dmax > t["gross_ticks"] * tick).mean())
    if out["gross_share"] > t["gross_share_max"]:
        out["fails"].append(f"hrubé chyby {out['gross_share']:.4f} > {t['gross_share_max']}")
    vol_ok = ((m["volume_d"] - m["volume_n"]).abs() <= t["volume_rel"] * m["volume_d"].clip(lower=1)).to_numpy()
    huge = (dmax > t["huge_pct"] * m["close_d"].abs().to_numpy()) & ~vol_ok
    out["huge"] = int(huge.sum())
    if out["huge"]:
        out["fails"].append(f"{out['huge']} minút s odchýlkou > {t['huge_pct'] * 100:.1f} % ceny bez zhody objemu")
    dh = abs(float(db["high"].max()) - float(nt["high"].max())) / tick if len(nt) else math.inf
    dl = abs(float(db["low"].min()) - float(nt["low"].min())) / tick if len(nt) else math.inf
    out["session_hl_ticks"] = max(dh, dl)
    if out["session_hl_ticks"] > t["session_hl_ticks"]:
        out["fails"].append(f"high/low seansy sa líši o {out['session_hl_ticks']:.0f} tickov")
    if volume:
        ratio = (m["volume_n"] / m["volume_d"].replace(0, np.nan)).dropna()
        out["volume_median"] = float(ratio.median()) if len(ratio) else None
        out["volume_ok_share"] = float(vol_ok.mean())
        if out["volume_median"] is None or not (t["volume_median_lo"] <= out["volume_median"] <= t["volume_median_hi"]):
            out["fails"].append(f"medián pomeru objemu {out['volume_median']}")
        if out["volume_ok_share"] < t["volume_minutes_min"]:
            out["fails"].append(f"objem sedí v {out['volume_ok_share']:.3f} minút")
    out["passed"] = not out["fails"]
    return out


def validate(nt, db, tick: float, *, volume: bool = True, tol: dict[str, float] | None = None) -> dict[str, Any]:
    """Kontrola NT proti Databentu po seansách prekryvu (seansy, kde majú dáta obe strany). Vráti správu so
    `passed` symbolu (≥ `symbol_sessions_min` seáns a ≥ 90 % z nich prešlo)."""
    t = {**TOLERANCES, **(tol or {})}
    a, b = _add_session(nt), _add_session(db)
    spolocne = sorted(set(a["session"]) & set(b["session"]))
    sessions = []
    for s in spolocne:
        r = validate_session(a[a["session"] == s], b[b["session"] == s], tick, volume=volume, tol=t)
        sessions.append({"session": s.isoformat(), **r})
    n_ok = sum(1 for s in sessions if s["passed"])
    passed = len(sessions) >= t["symbol_sessions_min"] and n_ok >= t["symbol_pass_share"] * len(sessions)
    return {"tolerances": TOLERANCES_VERSION, "sessions": len(sessions), "sessions_passed": n_ok,
            "overlap": [spolocne[0].isoformat(), spolocne[-1].isoformat()] if spolocne else None,
            "passed": bool(passed), "detail": sessions}


def clean_nt(df, *, spike_pct: float | None = None):
    """Čistenie NT sviečok pre C: bez prvej a poslednej minúty každého súvislého úseku (čiastočný bar po štarte /
    pred výpadkom) a bez minút so skokom a návratom > `spike_pct`. Vráti (rámec, počet vyhodených)."""
    import pandas as pd

    sp = TOLERANCES["spike_pct"] if spike_pct is None else spike_pct
    if df is None or df.empty:
        return df, 0
    d = df.sort_values("date").reset_index(drop=True)
    gap = d["date"].diff() != pd.Timedelta(minutes=1)
    first = gap
    last = gap.shift(-1, fill_value=True)
    prev_c, next_c = d["close"].shift(1), d["close"].shift(-1)
    ref = prev_c.where(prev_c.notna(), next_c)
    spike = (((d["high"] - ref).abs() > sp * ref) | ((d["low"] - ref).abs() > sp * ref)) & \
            ((next_c - prev_c).abs() <= sp * prev_c / 5)
    keep = ~(first | last | spike.fillna(False))
    return d[keep].reset_index(drop=True), int((~keep).sum())


def holes(df, sessions: Iterable[date], *, tol: dict[str, float] | None = None) -> list[str]:
    """Seansy C, ktoré sú dierou: pokrytie jadra < 99 % (390 minút) alebo seansy < 95 % (1 380 minút)."""
    t = {**TOLERANCES, **(tol or {})}
    a = _add_session(df) if df is not None and len(df) else None
    out = []
    for s in sessions:
        part = a[a["session"] == s] if a is not None else []
        n, core = len(part), int(part["core"].sum()) if len(part) else 0
        if core < t["core_cover_min"] * CORE_MINUTES or n < t["session_cover_min"] * SESSION_MINUTES:
            out.append(s.isoformat())
    return out


def blocked_windows(hole_days: Sequence[str], *, prior_session: bool = False) -> list[tuple[int, int]]:
    """Okná bez vstupov pre emulátor (`blocked`, ako dni rolovania): celá seansa diery (18:00 – 17:00 New York),
    pri stratégii, ktorá číta predošlú seansu, aj nasledujúca seansa."""
    out = []
    ny = _ny()
    for d in hole_days:
        s = date.fromisoformat(d)
        end_day = s + timedelta(days=2 if prior_session else 1)
        start = datetime(s.year, s.month, s.day, tzinfo=ny) - timedelta(hours=6)
        end = datetime(end_day.year, end_day.month, end_day.day, tzinfo=ny) - timedelta(hours=6)
        out.append((int(start.timestamp() * 1000), int(end.timestamp() * 1000)))
    return out


def c_minutes(market: str, start_ms: int, end_ms: int, *, db=None, nt=None, sources: dict[str, Any] | None = None):
    """1m sviečky trezoru C: Databento, kde je; za ním NT po čistení — **len** keď trh má vo `vaults.json`
    zdroj `ninjatrader` s prejdenou kontrolou (`sources`). Vráti (rámec, meta {nt_share, holes, sources})."""
    import pandas as pd

    if sources is None:
        from .register import load_vaults

        sources = ((load_vaults().get("markets") or {}).get(market) or {}).get("c_sources") or {}
    frames, meta = [], {"sources": [], "nt_share": 0.0, "holes": [], "removed": 0}
    last = None
    if db is not None and len(db):
        d = db[(db["date"] >= pd.Timestamp(start_ms, unit="ms", tz="UTC")) & (db["date"] < pd.Timestamp(end_ms, unit="ms", tz="UTC"))]
        if len(d):
            frames.append(d)
            meta["sources"].append("databento")
            last = d["date"].max()
    ok = (sources.get("ninjatrader") or {}).get("validated") and market in NT_SYMBOL
    if ok:
        if nt is None:
            from .livedata import load_candles

            nt = load_candles("ninjatrader", NT_SYMBOL[market], "1m", start_ms=start_ms, end_ms=end_ms)
        nt, meta["removed"] = clean_nt(nt)
        if last is not None:
            nt = nt[nt["date"] > last]
        if len(nt):
            frames.append(nt)
            meta["sources"].append("ninjatrader")
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])
    if len(df):
        meta["nt_share"] = float((len(df) - (len(frames[0]) if "databento" in meta["sources"] else 0)) / len(df))
        s0 = session_of(pd.Timestamp(start_ms, unit="ms", tz="UTC"))
        s1 = session_of(pd.Timestamp(end_ms - 60_000, unit="ms", tz="UTC"))
        days = [s0 + timedelta(days=i) for i in range((s1 - s0).days + 1)]
        days = [x for x in days if x.weekday() < 5]
        meta["holes"] = holes(df, days)
        meta["holes_share"] = len(meta["holes"]) / len(days) if days else 0.0
    return df.sort_values("date").reset_index(drop=True), meta


def main(argv: Sequence[str] | None = None) -> int:
    import hashlib

    import pandas as pd

    from tradebot.core.paths import C_SOURCE_DIR
    from tradebot.core.types import INSTRUMENTS

    from . import engines
    from .livedata import load_candles
    from .register import MARKET_INSTRUMENT, load_vaults, save_vaults

    ap = argparse.ArgumentParser(prog="python -m tester.c_source", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="kontrola NT proti Databentu na celom prekryve")
    c.add_argument("market", choices=sorted(NT_SYMBOL))
    c.add_argument("--write", action="store_true", help="správu do registra a pri prejdení zdroj do vaults.json")
    a = ap.parse_args(argv)
    inst = INSTRUMENTS[MARKET_INSTRUMENT[a.market]]
    nt = load_candles("ninjatrader", NT_SYMBOL[a.market], "1m")
    if nt.empty:
        print(f"{a.market}: NT sviečky nie sú")
        return 1
    db = pd.read_feather(engines.one_minute_file(inst))
    db = db[(db["date"] >= nt["date"].min()) & (db["date"] <= nt["date"].max())]
    rep = validate(nt, db, float(inst.tick_size), volume=NT_SYMBOL[a.market] == a.market)
    print(f"{a.market} ({NT_SYMBOL[a.market]}): {rep['sessions_passed']}/{rep['sessions']} seáns prešlo, prekryv "
          f"{rep['overlap']} -> {'PREŠIEL' if rep['passed'] else 'NEPREŠIEL'} (tolerancie {TOLERANCES_VERSION})")
    for s in rep["detail"]:
        if not s["passed"]:
            print(f"  {s['session']}: " + "; ".join(s["fails"]))
    if a.write:
        today = date.today().isoformat()
        path = C_SOURCE_DIR / f"{a.market}-{today}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(rep, ensure_ascii=False, indent=1, default=str)
        path.write_text(text, encoding="utf-8")
        data = load_vaults()
        m = data.setdefault("markets", {}).setdefault(a.market, {})
        m.setdefault("c_sources", {})["ninjatrader"] = {
            "symbol": NT_SYMBOL[a.market], "validated": today if rep["passed"] else None, "passed": rep["passed"],
            "overlap": rep["overlap"], "report": str(path.relative_to(C_SOURCE_DIR.parent.parent.parent)),
            "sha": hashlib.sha256(text.encode()).hexdigest()[:16], "tolerances": TOLERANCES_VERSION}
        save_vaults(data)
        print(f"zapísané: {path} a vaults.json (commitni)")
    return 0 if rep["passed"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
