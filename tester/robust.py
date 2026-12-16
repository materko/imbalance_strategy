"""Testy robustnosti pre smernicu — tri body, ktoré hovoria, či kandidát nie je náhoda zo skúšania.

1. **Dvojnásobný poplatok** — tie isté obchody prepočítané s `fee_mult` × poplatok (poplatok signály nemení).
2. **Vstup o sviečku neskôr** — emulátor MultiCharts s `entry_delay=1`: broker dostane zadanie aj zrušenie
   vstupného orderu o bar neskôr (latencia). Edge, ktorý závisí od presného časovania, tu zmizne.
3. **Deflated Sharpe Ratio** (Bailey & López de Prado, 2014) — pravdepodobnosť, že skutočný Sharpe je nad nulou,
   keď sa najlepšie nastavenie vybralo z `trials` skúšok. Sharpe z denných výnosov všetkých okien spolu —
   zo **všetkých obchodných dní** (pondelok–piatok) okien, deň bez obchodu má výnos 0 (inak by √252
   riedku stratégiu nadhodnotila) —,
   so šikmosťou a špicatosťou; očakávané maximum `trials` nezávislých skúšok pri nulovom edgi
   (rozptyl Sharpe pod nulou = 1 / T). Skúšky z hľadania sú korelované → N je horná hranica, test je prísny.

Hranice SMERNICE V2 (krok 7 a 9, zadanie U9), všetko na **L trhu** (§1):
- 2× náklad: PF ≥ 1,05;
- vstup o sviečku neskôr: PF ≥ 1,05 a ≥ 80 % PF;
- tercily ATR(20 dní): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- DSR ≥ 0,95 pri N_eff a ≥ 0,50 pri surovom N;
- haircut Harvey–Liu (`tester.overfit.haircut_hl`): PF po ňom ≥ 1,10;
- PBO ≤ 0,20 (16 blokov mesačného PnL registra);
- walk-forward (`tester.walkforward`) a Sortino OOS ≥ 1,0.

Výsledok je stav ✅ 🟡 ⏳ ⚠ ❌.

    PY -m tester.robust --profile tradebot/strategies/orb/configs/ZAKLAD_MNQ.json --pair MNQ/USD --timeframe 3m \\
        --fee 1.755e-05 --hypothesis orb-pondelok --hyperopt wf.json --save

S `--remote` počítajú meranie (`measure`) headless agenti hubu a register zapíše tento klon (`tester.hub.robustjob`).
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field
from statistics import NormalDist
from typing import Any

from tradebot.adapters.multicharts.emulator import BarCache, emulate, rows_from_trades
from tradebot.core.candles import timeframe_minutes
from tradebot.core.config import load_profile
from tradebot.core.money import profit_factor, summary_money
from tradebot.core.types import INSTRUMENTS

from . import engines
from .webapp.market import instrument_for_pair

__all__ = ["WINDOWS", "MEASUREMENT_VERSION", "deflated_sharpe", "robustness", "measure", "evaluate",
           "window_line", "data_stamp", "from_hyperopt", "save_to_profile", "main"]

WINDOWS = ("20211001-20221001", "20221001-20231001", "20231001-20241001",
           "20240904-20250904", "20250904-20260904")
_EULER = 0.5772156649015329
_N = NormalDist()


def _ms(day: str) -> int:
    from datetime import datetime, timezone
    return int(datetime.strptime(day, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp() * 1000)


def deflated_sharpe(daily: list[float], trials: int) -> dict[str, float]:
    """DSR z denných výnosov; `trials` = koľko nastavení sa skúšalo, kým sa toto vybralo."""
    t = len(daily)
    if t < 30:
        return {"sr": 0.0, "sr0": 0.0, "dsr": 0.0, "days": t}
    m = sum(daily) / t
    var = sum((x - m) ** 2 for x in daily) / (t - 1)
    sd = math.sqrt(var) if var > 0 else 0.0
    if sd == 0:
        return {"sr": 0.0, "sr0": 0.0, "dsr": 0.0, "days": t}
    sr = m / sd
    skew = sum((x - m) ** 3 for x in daily) / t / sd ** 3
    kurt = sum((x - m) ** 4 for x in daily) / t / sd ** 4
    n = max(1, int(trials))
    if n > 1:
        e_max = (1 - _EULER) * _N.inv_cdf(1 - 1 / n) + _EULER * _N.inv_cdf(1 - 1 / (n * math.e))
        sr0 = math.sqrt(1.0 / t) * e_max
    else:
        sr0 = 0.0
    den = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    z = (sr - sr0) * math.sqrt(t - 1) / math.sqrt(den) if den > 0 else 0.0
    return {"sr": sr, "sr_annual": sr * math.sqrt(252), "sr0": sr0, "sr0_annual": sr0 * math.sqrt(252),
            "dsr": _N.cdf(z), "psr": _N.cdf(sr * math.sqrt(t - 1) / math.sqrt(den)) if den > 0 else 0.0,
            "days": t, "skew": skew, "kurt": kurt}


def _pf(rows: list[dict[str, Any]]) -> float:
    """PF podľa jediného pravidla v jadre (`tradebot.core.money.profit_factor`)."""
    gp = sum(r["profit_abs"] for r in rows if r["profit_abs"] > 0)
    gl = -sum(r["profit_abs"] for r in rows if r["profit_abs"] < 0)
    return profit_factor(gp, gl)


def _open_ms(row: dict[str, Any]) -> int:
    from datetime import datetime

    return int(datetime.fromisoformat(str(row["open_date"])).timestamp() * 1000)


def _outside(rows: list[dict[str, Any]], earlier) -> list[dict[str, Any]]:
    """Obchody okna, ktoré sa neotvorili v čase už pokrytom skorším oknom (`earlier` = okná pred ním).

    Okná sa prekrývajú (`20231001-20241001` a `20240904-20250904` majú spoločné 4.–30. 9. 2024) a obchody
    z prekrytia sú v oboch behoch — do súčtov cez okná smú ísť raz. Reže sa podľa **času**, nie podľa
    orderu: `enter_tag` nesie číslo baru od začiatku behu, takže ten istý obchod má v každom okne iný,
    a beh s iným začiatkom nemusí v prekrytí dať presne tie isté obchody. Prekrytie patrí skoršiemu oknu.
    """
    spans = [tuple(_ms(x) for x in w.split("-")) for w in earlier]
    if not spans:
        return list(rows)
    return [r for r in rows if not any(a <= _open_ms(r) < b for a, b in spans)]


def _trading_days(windows) -> list[str]:
    """Všetky obchodné dni (pondelok–piatok, UTC) okien `YYYYMMDD-YYYYMMDD`, koniec okna nepatrí; každý raz."""
    from datetime import datetime, timedelta

    days: set[str] = set()
    for w in windows:
        a, b = (datetime.strptime(x, "%Y%m%d") for x in w.split("-"))
        while a < b:
            if a.weekday() < 5:
                days.add(a.strftime("%Y-%m-%d"))
            a += timedelta(days=1)
    return sorted(days)


def _daily_returns(rows: list[dict[str, Any]], wallet: float, windows) -> list[float]:
    """Denné výnosy cez všetky obchodné dni okien; deň bez obchodu = 0. Obchod zavretý mimo nich
    (nedeľný Globex, krypto víkend) svoj deň pridá, aby sa žiadny zisk ani strata nestratili."""
    daily = _daily(rows, wallet)
    return [daily.get(d, 0.0) for d in sorted(set(_trading_days(windows)) | set(daily))]


def _daily(rows: list[dict[str, Any]], wallet: float) -> dict[str, float]:
    out: dict[str, float] = {}
    for r in rows:
        d = str(r["close_date"])[:10]
        out[d] = out.get(d, 0.0) + r["profit_abs"] / wallet
    return out


@dataclass
class Report:
    profile: str
    windows: list[dict[str, Any]] = field(default_factory=list)
    total: dict[str, Any] = field(default_factory=dict)
    #: DSR pri surovom N (`dsr`) a pri N_eff (`dsr_neff`) - SMERNICA V2 krok 7
    dsr: dict[str, float] = field(default_factory=dict)
    dsr_neff: dict[str, float] = field(default_factory=dict)
    #: odolnosť (krok 9): 2× náklad, vstup o sviečku neskôr, tercily ATR(20 dní)
    verdict: dict[str, bool] = field(default_factory=dict)
    terciles: list[dict[str, Any]] = field(default_factory=list)
    #: Harvey–Liu haircut (`tester.overfit.haircut_hl`) a PF po ňom
    haircut: dict[str, Any] = field(default_factory=dict)
    #: brány SMERNICE V2 (`tester.overfit.gates`) a stav (✅ 🟡 ⏳ ⚠ ❌)
    gates: dict[str, Any] = field(default_factory=dict)
    status: str = ""
    status_reason: str = ""
    #: plnenie behov (v2 predvolené, SMERNICA V2 §3; 32_A A7) a skip-roll
    fill: str = "v1"
    skip_roll: str = "auto"
    #: back-adjust pomerom (U5.2), efektívny stav merania; meranie bez kľúča (starý hub) = off
    roll_adjust: str = "off"
    #: čísla pre register (`overfit.record_robust(..., extra=…)`): krok 3, kandidát, break-even, náklad, T2, WR, nulltest
    extra: dict[str, Any] = field(default_factory=dict)


def _atr_terciles(rows: list[dict[str, Any]], m1) -> list[dict[str, Any]]:
    """Obchody podľa denného ATR(20) dňa vstupu (známe pred dňom) na tercily: PF a podiel na zisku každého."""
    import pandas as pd

    if not rows:
        return []
    d = m1.set_index(pd.to_datetime(m1["date"], utc=True)) if "date" in m1.columns else m1
    day = d.resample("1D").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    prev = day["close"].shift(1)
    tr = pd.concat([day["high"] - day["low"], (day["high"] - prev).abs(), (day["low"] - prev).abs()], axis=1).max(axis=1)
    atr = tr.rolling(20).mean().shift(1)
    atr.index = atr.index.strftime("%Y-%m-%d")
    vals = [(atr.get(str(r["open_date"])[:10]), r["profit_abs"]) for r in rows]
    vals = [(a, p) for a, p in vals if a is not None and a == a]
    if len(vals) < 9:
        return []
    q1, q2 = pd.Series([a for a, _ in vals]).quantile([1 / 3, 2 / 3]).tolist()
    total = sum(p for _, p in vals)
    out = []
    for name, lo, hi in (("nízke", -math.inf, q1), ("stredné", q1, q2), ("vysoké", q2, math.inf)):
        part = [p for a, p in vals if lo < a <= hi] if name != "nízke" else [p for a, p in vals if a <= hi]
        gp = sum(p for p in part if p > 0)
        gl = -sum(p for p in part if p < 0)
        out.append({"tercile": name, "trades": len(part), "pf": profit_factor(gp, gl),
                    "share": (sum(part) / total) if total > 0 else None})
    return out


#: verzia tvaru merania (`measure`) - hub ho nesie od agenta k zadávateľovi (`tester.hub.robustjob`)
MEASUREMENT_VERSION = 1


def robustness(profile: str, pair: str, timeframe: str, fee: float, trials: int, *, fee_mult: float = 2.0,
               delay: int = 1, wallet: float = 100_000.0, windows=None, m1=None, log=print,
               pbo: float | None = None, walk_forward: Any = None, n_eff: int | None = None,
               sortino_oos: float | None = None, economic: bool = False, fill: str | None = None,
               skip_roll: str = "auto", register_rows: list[dict[str, Any]] | None = None,
               nulltest_iterations: int | None = None, strategy: str | None = None,
               measurement: dict[str, Any] | None = None, roll_adjust: str = "off") -> Report:
    """Odolnosť, DSR, haircut a brány SMERNICE V2 na **L trhu po rokoch** (`hyperopt.windows_for`); pre trh mimo
    §1 (CFD) na piatich referenčných oknách. `trials` = surové N, `n_eff` = N_eff (bez neho = N).

    `fill` = plnenie (None = predvolený v2, SMERNICA V2 §3: brány aj DSR „po nákladoch §3“; 32_A A7). „2× náklad“ je
    na v2 dvojnásobok nákladu z tabuľky: futures `cost_ticks` (resp. BTC %), CFD spread aj provízia (druhý beh);
    na v1 dvojnásobok `fee`.

    `register_rows` = pokusy hypotézy z registra: DSR berie rozptyl Sharpe skúšok (`overfit.trials_sr_variance`)
    a haircut p-hodnoty ostatných skúšok (`overfit.register_pvalues`). Stav sa tu **nepočíta** — počíta ho len
    register (`overfit.status_of_register`) z udalosti `robust`, ktorú zapíše `main`. `rep.gates` je len náhľad.
    `nulltest_iterations` = počet náhodných behov testu proti náhode (None = nespúšťa sa).
    `strategy` = kľúč stratégie profilu bez `_strategy` (fixtures, profily webapp); bez neho by sa taký profil
    načítal do predvolenej stratégie (ibs) a odolnosť by merala inú stratégiu.

    Výpočet má dve časti: `measure` (behy emulátora, tercily ATR, T2 a test proti náhode; potrebuje len profil, pár,
    TF, okná, náklad a plnenie) a `evaluate` (DSR, haircut, krok 3 a brány z čísel registra). `measurement` je
    hotové meranie z hubu (`tester.hub.robustjob`); s ním sa emulátor nespúšťa a výsledok je ten istý ako lokálne."""
    if windows is None:
        from .hyperopt import windows_for

        windows = windows_for(pair)
    if measurement is None:
        measurement = measure(profile, pair, timeframe, fee, fee_mult=fee_mult, delay=delay, wallet=wallet,
                              windows=windows, m1=m1, log=log, fill=fill, skip_roll=skip_roll,
                              nulltest_iterations=nulltest_iterations, strategy=strategy, roll_adjust=roll_adjust)
    elif list(measurement.get("windows") or []) != list(windows):
        raise ValueError(f"meranie je z okien {measurement.get('windows')}, nie z {list(windows)}")
    return evaluate(measurement, profile=profile, trials=trials, wallet=wallet, windows=windows, pbo=pbo,
                    walk_forward=walk_forward, n_eff=n_eff, sortino_oos=sortino_oos, economic=economic,
                    register_rows=register_rows)


def window_line(row: dict[str, Any]) -> str:
    """Riadok výpisu jedného okna merania (lokálne aj po návrate z hubu)."""
    return (f"  {row['window']}: {row['trades']} obch PF {row['pf']:.2f} | 2× poplatok {row['pf_fee2']:.2f} | "
            f"o sviečku neskôr {row['trades_delay']} obch PF {row['pf_delay']:.2f}")


def roll_mode_of(cfg: Any, inst: Any, roll_adjust: str | None) -> str:
    """Efektívny režim back-adjustu merania: `on` len pri žiadosti `on`, stratégii s `roll_adjusted` a nástroji
    s rollmi (U5.2 bod 6); inak `off`. Zadávateľ ním overí meranie z hubu."""
    from tradebot.core.rolls import adjust_active, rolls_path
    from tradebot.strategies import spec_for_config

    on = adjust_active(roll_adjust, spec_for_config(cfg).roll_adjusted) and rolls_path(inst) is not None
    return "on" if on else "off"


def expected_roll_mode(profile: str, pair: str, roll_adjust: str | None, strategy: str | None = None) -> str:
    """`roll_mode_of` pre profil a pár (načíta profil ako `measure`)."""
    from tradebot.core import load_profile
    from tradebot.core.types import INSTRUMENTS

    from . import engines
    from .webapp.market import instrument_for_pair

    cfg, _ = load_profile(profile, strategy=strategy, engine=engines.MULTICHARTS)
    return roll_mode_of(cfg, INSTRUMENTS[instrument_for_pair(pair)], roll_adjust)


def measure(profile: str, pair: str, timeframe: str, fee: float, *, windows, fee_mult: float = 2.0,
            delay: int = 1, wallet: float = 100_000.0, m1=None, log=print, fill: str | None = None,
            skip_roll: str = "auto", nulltest_iterations: int | None = None,
            strategy: str | None = None, roll_adjust: str = "off") -> dict[str, Any]:
    """Časť odolnosti, ktorá potrebuje sviečky: behy emulátora na každom okne (základ, 2× náklad, vstup o `delay`
    sviečok neskôr), tercily ATR, T2 a test proti náhode.

    - Register nečíta a nič nezapisuje, preto ju smie počítať agent hubu.
    - Vráti len hodnoty JSON (riadky obchodov, čísla), preto cesta cez hub nezmení ani bit."""
    import pandas as pd

    cfg, _ = load_profile(profile, strategy=strategy, engine=engines.MULTICHARTS)
    inst = INSTRUMENTS[instrument_for_pair(pair)]
    if m1 is None:
        m1 = pd.read_feather(engines.one_minute_file(inst))
    tf = timeframe_minutes(timeframe)
    from dataclasses import replace

    from tradebot.core.fill import resolve as fill_resolve
    from tradebot.core.rolls import resolve as rolls_resolve
    from tradebot.strategies import spec_for_config

    windows = list(windows)
    fm, fill_mode = fill_resolve(fill, instrument_for_pair(pair), log=log)
    fm2 = replace(fm, spread=fm.spread * fee_mult, commission=fm.commission * fee_mult) if fm is not None and fm.cfd else None
    spec = spec_for_config(cfg)
    roll_mode = roll_mode_of(cfg, inst, roll_adjust)
    adjusted = roll_mode == "on"   # back-adjust (U5.2): okná ako emulátor s `on`
    blocked = rolls_resolve(skip_roll, spec.key, inst, cfg, adjusted=adjusted)
    log(f"  plnenie fill {fill_mode}, skip-roll {skip_roll} ({len(blocked)} okien rolovania), roll-adjust {roll_mode}")
    rows: list[dict[str, Any]] = []
    all_base, all_fee2, all_delay = [], [], []
    for w in windows:
        a, b = w.split("-")
        bars = BarCache(m1)        # oba behy okna (bez posunu a s posunom) skladajú tie isté bary raz
        res, _ = emulate(cfg, inst, m1, tf, from_ms=_ms(a), to_ms=_ms(b), fee=fee, bars=bars, blocked=blocked, fill=fm, roll_adjust=roll_mode)
        base = rows_from_trades(res.trades, inst, fee)
        if fm is None:
            fee2 = rows_from_trades(res.trades, inst, fee * fee_mult)
        elif fm2 is not None:       # CFD: náklad je spread v cene plnenia -> druhý beh s S × fee_mult
            res2, _ = emulate(cfg, inst, m1, tf, from_ms=_ms(a), to_ms=_ms(b), fee=fee, bars=bars, blocked=blocked,
                              fill=fm2, roll_adjust=roll_mode)
            fee2 = rows_from_trades(res2.trades, inst, fee)
        else:                       # futures: náklad strany (cost_ticks / BTC %) × fee_mult
            fee2 = rows_from_trades([replace(t, fee_open=(t.fee_open or 0.0) * fee_mult,
                                             fee_close=(t.fee_close if t.fee_close is not None else t.fee_open or 0.0)
                                             * fee_mult) for t in res.trades], inst, fee)
        res_d, _ = emulate(cfg, inst, m1, tf, from_ms=_ms(a), to_ms=_ms(b), fee=fee, entry_delay=delay, bars=bars,
                           blocked=blocked, fill=fm, roll_adjust=roll_mode)
        dl = rows_from_trades(res_d.trades, inst, fee)
        # do súčtov cez okná len to, čo skoršie okno ešte nepokrylo (audit M-CORE-2); riadok okna je celý
        seen = windows[:len(rows)]
        all_base += _outside(base, seen)
        all_fee2 += _outside(fee2, seen)
        all_delay += _outside(dl, seen)
        row = {"window": w, "trades": len(base), "pf": _pf(base), "pf_fee2": _pf(fee2),
               "trades_delay": len(dl), "pf_delay": _pf(dl),
               "be": summary_money(base, wallet).get("break_even_pct")}
        rows.append(row)
        log(window_line(row))
    out: dict[str, Any] = {
        "version": MEASUREMENT_VERSION, "windows": windows, "fill": fill_mode, "skip_roll": skip_roll,
        "roll_adjust": roll_mode, "rows": rows, "base": all_base, "pf_fee2": _pf(all_fee2), "pf_delay": _pf(all_delay),
        "trades_delay": len(all_delay), "terciles": _atr_terciles(all_base, m1), "t2": _t2(all_base, m1, inst),
        "nulltest": None,
    }
    if nulltest_iterations and all_base:
        from .nulltest import compare

        nt = compare(all_base, pair=pair, timeframe=timeframe, timerange=list(windows), iterations=nulltest_iterations)
        out["nulltest"] = None if nt.percentile is None else nt.percentile / 100.0
        out["nulltest_sigma"] = nt.sigma
    return out


def evaluate(m: dict[str, Any], *, profile: str, trials: int, wallet: float = 100_000.0, windows=None,
             pbo: float | None = None, walk_forward: Any = None, n_eff: int | None = None,
             sortino_oos: float | None = None, economic: bool = False,
             register_rows: list[dict[str, Any]] | None = None) -> Report:
    """Druhá časť odolnosti: z merania (`measure`) a čísel registra DSR, haircut, krok 3, break-even a náhľad brán.
    Sviečky nepotrebuje, preto ju počíta zadávateľ aj vtedy, keď meranie spočítal hub."""
    from .overfit import candidate_ok, dsr as dsr_of, gates, haircut_hl, pf_after_haircut, register_pvalues, \
        trials_sr_variance

    windows = list(m["windows"] if windows is None else windows)
    all_base = m["base"]
    rep = Report(profile=str(profile), fill=m["fill"], skip_roll=m["skip_roll"], roll_adjust=m.get("roll_adjust") or "off")
    rep.windows = [dict(r) for r in m["rows"]]
    years = sum(window_days(w) for w in windows) / 365.25
    rep.total = {"pf": _pf(all_base), "pf_fee2": m["pf_fee2"], "pf_delay": m["pf_delay"],
                 "trades": len(all_base), "trades_delay": m["trades_delay"], "years": years,
                 "trades_per_year": len(all_base) / years if years else None,
                 "win_fee2": sum(1 for r in rep.windows if r["pf_fee2"] >= 1.0),
                 "win_delay": sum(1 for r in rep.windows if r["pf_delay"] >= 1.0)}
    daily = _daily_returns(all_base, wallet, windows)
    base_sr = deflated_sharpe(daily, 1)              # Sharpe, šikmosť, špicatosť a počet dní
    var_trials = trials_sr_variance(register_rows) if register_rows else None
    for name, n in (("dsr", trials), ("dsr_neff", n_eff if n_eff else trials)):
        if base_sr.get("days", 0) >= 30 and base_sr.get("sr"):
            d = dsr_of(base_sr["sr"], base_sr["days"], base_sr["skew"], base_sr["kurt"], n, var_trials)
            d["sr_annual"] = base_sr["sr_annual"]
        else:
            d = {"sr": 0.0, "dsr": 0.0, "trials": max(1, int(n)), "days": base_sr.get("days", 0), "sr_annual": 0.0}
        setattr(rep, name, d)
    rep.terciles = [dict(x) for x in m["terciles"]]
    t = rep.total
    rep.verdict = {   # krok 9 / U9: odolnosť
        "fee2": t["pf_fee2"] >= 1.05,
        "delay": t["pf_delay"] >= 1.05 and t["pf_delay"] >= 0.8 * t["pf"],
        "atr": bool(rep.terciles) and all(x["pf"] >= 0.90 for x in rep.terciles)
        and all((x["share"] or 0) <= 0.60 for x in rep.terciles),
    }
    tests = max(1.0, (n_eff or trials) / (2 if economic else 1))
    others = register_pvalues(register_rows) if register_rows else None
    rep.haircut = haircut_hl(rep.dsr.get("sr_annual", 0.0), rep.dsr.get("days", 0), tests, others=others)
    rep.haircut["pf"] = t["pf"]
    rep.haircut["pf_live"] = pf_after_haircut(t["pf"], rep.haircut.get("ratio"))
    # čísla krokov 3, 4, break-even, T2 a WR do registra (32_A A6, 37_B3 „Pre B2“)
    money = summary_money(all_base, wallet)
    wins = sum(1 for r in all_base if r["profit_abs"] > 0)
    t["wr"] = wins / len(all_base) * 100 if all_base else None
    roky = {r["window"]: {"pf": r["pf"], "trades": r["trades"], "months": window_days(r["window"]) / 30.44}
            for r in rep.windows}
    volume = float(money.get("volume_abs") or 0.0)
    from .register import REFERENCE_SPAN

    pred = [r for r in all_base if str(r["open_date"])[:10] < REFERENCE_SPAN[0]]
    rep.extra = {
        "step3_years": roky,
        # PF pred referenčnými oknami ladenia (10/2021–9/2026): jediná časť L, ktorú legacy ladenie nevidelo (66_A A7)
        "pre_reference": {"before": REFERENCE_SPAN[0], "trades": len(pred), "pf": _pf(pred) if pred else None},
        "step3_pf": t["pf"], "step3_trades": t["trades"], "candidate": candidate_ok(t["pf"], roky),
        "breakeven": _break_even(all_base),
        # náklad na stranu v tej istej jednotke (% nominálu): poplatky obchodov / objem; pri v2 je spread a sklz
        # už v cene plnenia (break-even je teda po nich), sem ide náklad strany z tabuľky (`cost_ticks`, provízia)
        "cost": (sum(float(r.get("fees_abs") or 0.0) for r in all_base) / volume * 100.0) if volume > 0 else None,
        "t2": None if m["t2"] is None else dict(m["t2"]),
        "wr": t["wr"],
        "nulltest": m.get("nulltest"),
    }
    if "nulltest_sigma" in m:
        rep.extra["nulltest_sigma"] = m["nulltest_sigma"]
    rep.gates = gates(dsr_neff=rep.dsr_neff.get("dsr"), dsr_n=rep.dsr.get("dsr"), pbo=pbo, walk_forward=walk_forward,
                      pf=t["pf"], haircut_ratio=rep.haircut.get("ratio"), sortino_oos=sortino_oos,
                      step3_pf=t["pf"], step3_trades=t["trades"], candidate=rep.extra["candidate"],
                      breakeven=rep.extra["breakeven"], cost=rep.extra["cost"], nulltest=rep.extra["nulltest"],
                      robust=rep.verdict)
    return rep


def data_stamp(m1, windows) -> dict[str, Any]:
    """Odtlačok 1m sviečok v rozpätí okien: počet riadkov, prvá a posledná minúta a sha256 bajtov času (ms) a cien.

    - Zadávateľ ho porovná s odtlačkom agenta, aby meranie z hubu nebolo z iných dát.
    - Súčet cien by na inom procesore mohol dať iný posledný bit, bajty nie."""
    import hashlib

    import numpy as np
    import pandas as pd

    od = min(_ms(w.split("-")[0]) for w in windows)
    do = max(_ms(w.split("-")[1]) for w in windows)
    d = pd.to_datetime(m1["date"], utc=True)
    ms = ((d - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)).astype("int64").to_numpy()
    sel = (ms >= od) & (ms < do)
    h = hashlib.sha256(np.ascontiguousarray(ms[sel]).tobytes())
    for col in ("open", "high", "low", "close", "volume"):
        if col in m1.columns:
            h.update(col.encode())
            h.update(np.ascontiguousarray(m1[col].to_numpy(dtype="float64")[sel]).tobytes())
    n = int(sel.sum())
    return {"rows": n, "first": int(ms[sel][0]) if n else None, "last": int(ms[sel][-1]) if n else None,
            "sha256": h.hexdigest()}


def _break_even(rows: list[dict[str, Any]]) -> float | None:
    """Break-even poplatok (% na stranu) z hrubého zisku obchodov — `tradebot.core.money.break_even_pct`."""
    from tradebot.core.money import break_even_pct, gross_and_volume

    if not rows:
        return None
    gross, volume = gross_and_volume(rows)
    return break_even_pct(gross, volume)


def _t2(rows: list[dict[str, Any]], m1, inst) -> dict[str, float] | None:
    """T2 (legacy fill citlivosť, krok 9): podiel TP výstupov, pri ktorých TP leží na high (long) / low (short) minúty
    výstupu (do pol ticku), a PF po vyradení týchto dotykov a zhoršení každého SL o 1 tick."""
    import pandas as pd

    if not rows:
        return None
    d = pd.to_datetime(m1["date"], utc=True)
    ms = ((d - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1)).astype("int64").to_numpy()
    hi, lo = m1["high"].to_numpy(dtype=float), m1["low"].to_numpy(dtype=float)
    import numpy as np

    tick = float(inst.tick_size)
    tp = touch = 0
    zostatok = []
    for r in rows:
        reason = r.get("exit_reason")
        if reason == "take_profit":
            tp += 1
            c = int((pd.Timestamp(r["close_date"]) - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(milliseconds=1))
            i = int(np.searchsorted(ms, c))
            if i < len(ms) and ms[i] == c:
                lvl = float(r.get("initial_take_profit_abs") or r["close_rate"])
                ext = lo[i] if r.get("is_short") else hi[i]
                if abs(ext - lvl) <= tick / 2:
                    touch += 1
                    continue
        p = float(r["profit_abs"])
        if reason in ("stop_loss", "trailing_stop"):
            p -= tick * float(r.get("amount") or 0.0) * float(r.get("point_value") or inst.point_value)
        zostatok.append({"profit_abs": p})
    return {"tp_touch_share": touch / tp if tp else 0.0, "tp": tp, "tp_touch": touch, "pf_after": _pf(zostatok)}


def window_days(w: str) -> int:
    a, b = w.split("-")
    return max(0, (_ms(b) - _ms(a)) // 86_400_000)


def save_to_profile(path: str, rep: Report, trials: int, extra: dict[str, Any]) -> bool:
    """`_robust` do JSON profilu (webapp: stav a stĺpce SMERNICE V2). Profil sa číta tesne pred zápisom (nie skôr
    načítaná kópia) a mení sa len `_robust`. Vráti False, keď `path` nie je súbor."""
    from datetime import date
    from pathlib import Path

    from tradebot.core.atomic import read_json, write_json_atomic

    p = Path(path)
    if not p.is_file():
        return False
    data = read_json(p, {}) or {}
    g, h = rep.gates, rep.haircut
    wf = extra.get("walk_forward")
    data["_robust"] = {
        "date": date.today().isoformat(), "smernica": "V2", "trials": int(trials), "n_eff": extra.get("n_eff"),
        "dsr": rep.dsr.get("dsr"), "dsr_neff": rep.dsr_neff.get("dsr"), "pbo": extra.get("pbo"),
        "walk_forward": g.get("walk_forward"),
        "walk_forward_text": wf if isinstance(wf, str) else (wf or {}).get("verdict"),
        "wfe": (wf or {}).get("wfe") if isinstance(wf, dict) else None,
        "sortino": extra.get("sortino"), "pf": h.get("pf"), "pf_live": h.get("pf_live"),
        "haircut": h.get("haircut"), "pf_fee2": rep.total.get("pf_fee2"), "pf_delay": rep.total.get("pf_delay"),
        "trades_per_year": rep.total.get("trades_per_year"), "robust": rep.verdict,
        "legacy": g.get("legacy"), "info": g.get("info"),
        "passed": g.get("passed"), "missing": g.get("missing"), "failed": g.get("failed"),
        "status": rep.status, "status_reason": rep.status_reason,
        "k": extra.get("k"), "t": extra.get("t"), "t_req": extra.get("t_req"), "year_a_pf": extra.get("year_a_pf"),
        "fill": rep.fill, "skip_roll": rep.skip_roll, "roll_adjust": rep.roll_adjust,
    }
    write_json_atomic(p, data, indent=1)
    return True


def from_hyperopt(paths) -> dict[str, Any]:
    """PBO, walk-forward a Sortino OOS z JSON `tester.walkforward --out` (V2) alebo `tester.native_hyperopt --out`."""
    out: dict[str, Any] = {}
    for p in paths or ():
        with open(p, encoding="utf-8") as fh:
            data = json.load(fh)
        if data.get("mode") == "walkforward_v2" and data.get("gates"):
            g = dict(data["gates"])
            g.pop("daily", None)
            g["verdict"] = data.get("verdict")
            out["walk_forward"] = g
            if g.get("sortino_oos") is not None:
                out["sortino"] = float(g["sortino_oos"])
        elif data.get("mode") == "walkforward":
            # starý WF (native_hyperopt / webapp) bránou V2 nie je (32_A A15) - odmietnuť, nie potichu prijať
            raise ValueError(f"{p}: starý walk-forward (mode walkforward) sa ako brána neberie - "
                             "spusti `python -m tester.walkforward` (SMERNICA V2 krok 6)")
        if (data.get("pbo") or {}).get("pbo") is not None:
            out["pbo"] = float(data["pbo"]["pbo"])
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tester.robust", description=__doc__.splitlines()[0])
    ap.add_argument("--profile", action="append", required=True, help="profil (dá sa zopakovať)")
    ap.add_argument("--hypothesis", required=True,
                    help="hypotéza registra (tester.register): N, N_eff, PBO a rozptyl skúšok; výsledok ide do registra")
    ap.add_argument("--strategy", help="kľúč stratégie (povinný pre profil bez `_strategy`, napr. fixtures a profily webapp)")
    ap.add_argument("--pair", default="MNQ/USD")
    ap.add_argument("--timeframe", default="3m")
    ap.add_argument("--fee", type=float, default=1.755e-05, help="poplatok behu (len v1 a denný limit výhier)")
    ap.add_argument("--fee-mult", type=float, default=2.0,
                    help="násobok nákladu (v2: cost_ticks / spread a provízia); smie byť len ≥ 2 (prísnejšie), ukladá sa")
    ap.add_argument("--fill", choices=("v1", "v2"), default=None,
                    help="plnenie: v2 (predvolené, SMERNICA V2 §3) alebo v1 (len výslovne; register ho za bránu neberie)")
    ap.add_argument("--skip-roll", choices=("auto", "on", "off"), default="auto")
    ap.add_argument("--roll-adjust", choices=("off", "on"), default=None,
                    help="futures: back-adjust pomerom (U5.2); predvolene režim hypotézy, bez pokusov on (U5.2 bod 6)")
    ap.add_argument("--delay", type=int, default=1)
    ap.add_argument("--nulltest", type=int, default=None, metavar="BEHOV",
                    help="test proti náhode s toľkými náhodnými behmi (predvolene tester.nulltest.DEFAULT_ITERATIONS; 0 = nie)")
    ap.add_argument("--hyperopt", action="append", default=[],
                    help="JSON z tester.walkforward --out (brány WF, Sortino OOS) alebo native_hyperopt --out (PBO)")
    ap.add_argument("--windows", help="okná oddelené čiarkou (predvolene L trhu po rokoch; mimo L odmietnuté)")
    ap.add_argument("--json", help="zapíš výsledky do JSON")
    ap.add_argument("--dry-run", action="store_true", help="nezapisovať do registra ani profilu")
    ap.add_argument("--save", action="store_true",
                    help="po zápise do registra kópia stavu do profilu ako `_robust` (= tester.overfit status --profile)")
    ap.add_argument("--remote", action="store_true",
                    help="meranie (behy emulátora) na headless agentoch hubu; register zapíše tento klon (docs/HUB.md)")
    ap.add_argument("--plan-total", type=int, help="s --remote: koľko výpočtov dávka spolu dá (karta Hub)")
    ap.add_argument("--plan-done", type=int, help="s --remote: koľko z plánu je už hotových")
    ap.add_argument("--max-wait", type=float, metavar="MIN", help="s --remote: najdlhšie odhadované čakanie vo fronte")
    ap.add_argument("--max-runtime", type=float, metavar="MIN",
                    help="s --remote: strop na čas merania (predvolene 3× odhad, najmenej 60 min)")
    args = ap.parse_args(argv)
    from .nulltest import DEFAULT_ITERATIONS
    from .overfit import candidate_ok, pbo_of_register, profile_view, record_robust, status_of_register
    from .register import (RegisterError, attempts, check_windows, header_flags, market_of, n_eff, n_trials,
                           published_n_of, roll_adjust_for)
    from .hyperopt import windows_for

    try:
        extra = from_hyperopt(args.hyperopt)
    except ValueError as exc:
        print(f"chyba: {exc}")
        return 2
    if args.fee_mult < 2.0:
        print(f"chyba: --fee-mult {args.fee_mult:g} by bránu „2× náklad“ zmiernil (smie byť len ≥ 2)")
        return 2
    try:   # hypotéza drží režim back-adjustu svojho prvého pokusu (U5.2 bod 6)
        args.roll_adjust = roll_adjust_for(args.hypothesis, args.roll_adjust, key=args.strategy, pair=args.pair)
    except RegisterError as exc:
        print(f"chyba: {exc}")
        return 2
    # bonus za ekonomický dôvod (haircut z ½ N_eff) len z hlavičky commitnutej pred prvým behom, nie z prepínača
    economic = bool(header_flags(args.hypothesis)["economic"])
    rows = attempts(args.hypothesis)
    pub_n = published_n_of(args.hypothesis)         # publikovaná hypotéza (§7 T6): N z hlavičky
    trials, neff = max(1, n_trials(rows, pub_n)), max(1, n_eff(rows, published_n=pub_n))
    pb = pbo_of_register(rows)
    if pb is not None and "pbo" not in extra:
        extra["pbo"] = pb["pbo"]
    print(f"register {args.hypothesis}: N {trials}, N_eff {neff}, PBO "
          + (f"{extra['pbo']:.3f}" if extra.get("pbo") is not None else "—"))
    import pandas as pd

    inst = INSTRUMENTS[instrument_for_pair(args.pair)]
    windows = [w.strip() for w in args.windows.split(",") if w.strip()] if args.windows else None
    if windows:
        try:
            check_windows(windows, market_of(args.pair), "robust")   # rok A len cez register `year_a`
        except RegisterError as exc:
            print(f"chyba: {exc}")
            return 2
    okna = windows or windows_for(args.pair)
    if windows and windows != windows_for(args.pair):
        print("POZOR: okná nie sú celé L trhu — výsledok sa zapíše, ale stav ho za bránu nevezme (41_C3 C3-7)")
    if args.skip_roll == "off":
        print("POZOR: --skip-roll off — výsledok sa zapíše, ale stav ho za bránu nevezme")
    for p in args.profile:
        if not args.strategy and str(p).endswith(".json"):
            try:
                bez = "_strategy" not in json.loads(open(p, encoding="utf-8").read())
            except (OSError, ValueError):
                bez = False
            if bez:
                print(f"chyba: profil {p} nemá `_strategy` — zadaj --strategy <kľúč> (inak by sa meral ibs)")
                return 2
        if not args.dry_run:          # 68_C C2c: krok 10 len s konfiguráciou z hlavičky, odmietnuť pred výpočtom
            try:
                cfg_k, _ = load_profile(p, strategy=args.strategy, engine=engines.MULTICHARTS)
                from tradebot.strategies import spec_for_config as _sfc

                from .register import check_krok10, config_of, header_krok10

                kk = _sfc(cfg_k).key
                check_krok10(args.hypothesis, config=config_of(kk, args.pair, args.timeframe, cfg_k.to_dict()),
                             what="robust", need_config=True)
                if args.hypothesis.startswith("legacy-") and header_krok10(args.hypothesis) is None:
                    raise RegisterError(f"{args.hypothesis}: legacy rodina len cez krok 10 (python -m tester.legacy_gate)")
            except RegisterError as exc:
                print(f"chyba: {exc}")
                return 2
    m1 = pd.read_feather(engines.one_minute_file(inst))
    nul = DEFAULT_ITERATIONS if args.nulltest is None else args.nulltest
    out = []
    batch = None
    chyby = 0
    if args.remote:
        from .hub.robustjob import Batch, build_payload, check_data

        batch = Batch(plan_total=args.plan_total, plan_done=args.plan_done, max_wait_minutes=args.max_wait,
                      max_runtime_minutes=args.max_runtime)
        for p in args.profile:
            batch.add(p, build_payload(p, args.pair, args.timeframe, args.fee, windows=okna, fee_mult=args.fee_mult,
                                       delay=args.delay, fill=args.fill, skip_roll=args.skip_roll, nulltest=nul or None,
                                       roll_adjust=args.roll_adjust,
                                       strategy=args.strategy, note=f"robust {args.hypothesis} {p}"))

    def f(v: Any, d: int = 2) -> str:
        return "—" if v is None else f"{v:.{d}f}"

    for p in args.profile:
        print(f"== {p}")
        meranie = None
        if batch is not None:
            try:
                got = batch.result(p)
            except RuntimeError as exc:
                print(f"  chyba merania na hube: {exc} — nezapísané")
                chyby += 1
                continue
            problem = check_data(got, m1, okna)
            if problem:
                print(f"  chyba: {problem}")
                chyby += 1
                continue
            meranie = got["measurement"]
            chcem = expected_roll_mode(p, args.pair, args.roll_adjust, args.strategy)
            if (meranie.get("roll_adjust") or "off") != chcem:
                print(f"  chyba: meranie z hubu je v režime --roll-adjust {meranie.get('roll_adjust') or 'off'}, "
                      f"čaká sa {chcem} (agent so starším kódom?) — nezapísané")
                chyby += 1
                continue
            print(f"  meranie z hubu: agent {got['job'].get('agent')}, {got.get('seconds')} s; plnenie fill "
                  f"{meranie['fill']}, skip-roll {meranie['skip_roll']}, roll-adjust {meranie.get('roll_adjust') or 'off'}")
            for row in meranie["rows"]:
                print(window_line(row))
        rep = robustness(p, args.pair, args.timeframe, args.fee, trials, fee_mult=args.fee_mult,
                         delay=args.delay, m1=m1, windows=windows, pbo=extra.get("pbo"),
                         walk_forward=extra.get("walk_forward"), n_eff=neff, sortino_oos=extra.get("sortino"),
                         economic=economic, fill=args.fill, skip_roll=args.skip_roll, register_rows=rows,
                         nulltest_iterations=nul or None, strategy=args.strategy, measurement=meranie,
                         roll_adjust=args.roll_adjust)
        t, d, dn, h, x = rep.total, rep.dsr, rep.dsr_neff, rep.haircut, rep.extra
        if header_flags(args.hypothesis).get("few_trades"):     # výnimka z hlavičky (§16): kandidát s dnom 20/rok
            x["candidate"] = candidate_ok(x.get("step3_pf"), x.get("step3_years"), few_trades=True)
        print(f"  spolu: PF {t['pf']:.2f}, {t['trades']} obch ({f(t['trades_per_year'], 0)}/rok), WR {f(t.get('wr'), 1)} % | "
              f"2× náklad {t['pf_fee2']:.2f} | o sviečku neskôr {t['pf_delay']:.2f} | tercily ATR "
              + ", ".join(f"{q['tercile']} PF {q['pf']:.2f} ({f((q['share'] or 0) * 100, 0)} %)" for q in rep.terciles))
        print(f"  Sharpe {f(d.get('sr_annual'))} → DSR {f(d.get('dsr'), 3)} pri N {trials}, {f(dn.get('dsr'), 3)} pri N_eff "
              f"{neff} (≥ 0,50 / ≥ 0,95)")
        print(f"  haircut Harvey–Liu ({h.get('method', '—')}): PF {f(h.get('pf'))} → {f(h.get('pf_live'))} (≥ 1,10)")
        print(f"  krok 3 PF {f(x.get('step3_pf'))} | kandidát {x.get('candidate')} | break-even {f(x.get('breakeven'), 4)} % "
              f"proti nákladu {f(x.get('cost'), 4)} % | T2 {x.get('t2')} | proti náhode {f(x.get('nulltest'), 3)}")
        print(f"  odolnosť: {rep.verdict} (fill {rep.fill}, skip-roll {rep.skip_roll}, roll-adjust {rep.roll_adjust})")
        if not args.dry_run:
            cfg_p, _ = load_profile(p, strategy=args.strategy, engine=engines.MULTICHARTS)
            from tradebot.strategies import spec_for_config

            if rep.fill not in (None, "v1"):
                # odtlačok konfigurácie s rizikom testu (§17), s ktorým beh naozaj pobežal — ten istý ako pokusy
                # hľadania a plató; bez toho by kandidát s rizikom zo ZAKLADu nenašiel svoje plató ani trezor
                from tradebot.core.entry_sizing import test_risk_config

                cfg_p = test_risk_config(cfg_p)
            konfig = {"key": spec_for_config(cfg_p).key, "pair": args.pair, "tf": args.timeframe,
                      "params": cfg_p.to_dict()}
            ev = record_robust(args.hypothesis, rep, cost=x.get("cost"), extra=x, config=konfig,
                               fee_mult=args.fee_mult, windows=okna, market=market_of(args.pair))
            st = status_of_register(args.hypothesis, config=ev.get("config_id"))
            rep.status, rep.status_reason = st["status"], st["reason"]
            print(f"  stav (z registra): {st['status']} {st['reason']}")
            for n in st["notes"]:
                print(f"    {n}")
            if args.save:
                from pathlib import Path

                from tradebot.core.atomic import read_json, write_json_atomic

                pp = Path(p)
                if pp.is_file():
                    data = read_json(pp, {}) or {}          # čítané tesne pred zápisom
                    data["_robust"] = profile_view(args.hypothesis, st)
                    write_json_atomic(pp, data, indent=1)
                    print("  zapísané do profilu (_robust = kópia stavu z registra)")
                else:
                    print("  --save: profil nie je cesta k súboru - nezapísané")
        out.append(rep.__dict__)
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    return 1 if chyby else 0


if __name__ == "__main__":
    raise SystemExit(main())
