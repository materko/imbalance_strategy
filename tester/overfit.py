"""Štatistické brány SMERNICE V2 (krok 7, zadanie U9): PBO, haircut, Sortino, hranice a stav ✅ 🟡 ⏳ ⚠ ❌.

* **PBO** — *Probability of Backtest Overfitting* (Bailey, Borwein, López de Prado, Zhu 2015), metóda CSCV. Matica
  *konfigurácie × bloky*: mesačný PnL **všetkých** konfigurácií hypotézy z registra (`tester.register`) spojený do
  `S = 16` súvislých blokov. Všetky delenia blokov na polovicu „ladenie“ / „test“ (C(16,8) = 12 870); v každom sa
  vyberie víťaz ladiacej polovice a zmeria sa jeho poradie v teste. PBO = podiel delení, v ktorých skončil pod
  mediánom. Hranica **≤ 0,20**.
* **Haircut** — Harvey & Liu (2015), BHY: Sharpe najlepšej z `M` skúšok (M = N_eff, s ekonomickým dôvodom ½ N_eff)
  sa prepočíta cez p-hodnotu upravenú Benjamini–Hochberg–Yekutieli na „ohaircutovaný“ Sharpe. Ten musí byť > 0;
  PF po haircute = 1 + (PF − 1) × SR_h / SR, pod **1,10** je výsledok najviac ⏳.
* **PF_MC** — veľkosť pozície (krok 8b): 1 + (PF − 1) / 2, kým je obchodov < 300 (`pf_mc`, nie haircut).
* **Sortino** — ročné z denného PnL (každý pracovný deň, bez obchodu = 0), len z walk-forward OOS a trezorov, ≥ 1,0.
* **DSR** (`tester.robust.deflated_sharpe`) — ≥ 0,95 pri N_eff **a** ≥ 0,50 pri surovom N.
* **Stav** (`status_of_register`) — **len z registra** (pokusy + udalosti robust, wf_result, vault_result, year_a,
  other_market, signed). Platí §13 smernice (5. 12. 2026):
  - ❌ hypotéza uzavretá: walk-forward (negatívny filter), odolnosť, trezory, T2 legacy, pri legacy kroku 10.1 aj
    krok 3 PF < 0,95 pri ≥ 200 obch;
  - ⏳ chýba meranie alebo slabý výsledok: nie kandidát, nie plató (legacy krok 10.1 aj krok 3 PF < 1,15);
  - krok 3 je pri bežnej hypotéze len meranie východiska (§14, 5. 12. 2026): `step3`, `step3_fail` sú v `INFO`;
  - 🟡 brány prešli (bez trezoru, legacy, štúdia, bez roka A);
  - ✅ len s trezorom ✅, rokom A a podpisom používateľa v registri (`register sign`);
  - ⚠ legacy so zápornou správou;
  - DSR, PBO, haircut, break-even, test proti náhode a Sortino sú len informácia (`INFO`, `info_failed`).
* **§17** (`untestable_s17`) — behy hypotézy so značkou `risk_untestable` = §17 dajú poznámku `S17_NOTE` s počtom.
  - Poznámku vypíše `status` z indexu lokálnej histórie; do udalosti `status` ani do `_robust` nejde (SMERNICA §20 bod 5).
  - Stav ✅ 🟡 ⏳ ⚠ ❌ poznámka nemení (rozhodnutie používateľa 18. 12. 2026, „Len zobraziť“).

    PY -m tester.overfit status <hypotéza> [--profile cesta.json]   # stav z registra (+ kópia do profilu)
    PY -m tester.overfit pbo <hypotéza>                 # PBO z mesačného PnL registra
    PY -m tester.overfit haircut --sr 1.4 --days 900 --tests 40 --pf 1.45
    PY -m tester.overfit blocks 20211001-20250904 16    # bloky obdobia pre native_hyperopt --pbo
"""

from __future__ import annotations

import argparse
import itertools
import math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import NormalDist
from typing import Any, Iterable, Sequence

from .smernica import rules as _rules

__all__ = ["blocks", "cscv", "pbo_of_epochs", "pbo_of_register", "month_blocks", "haircut_hl", "bhy_adjust",
           "register_pvalues", "trials_sr_variance", "dsr", "pf_after_haircut", "pf_mc", "sortino", "gates", "status",
           "candidate_ok", "record_robust", "status_of_register", "profile_view", "GATES", "HARD", "INFO", "PBO_BLOCKS",
           "STATUS_TEXT", "main"]

#: Bloky CSCV (V2 U9: S = 16 blokov mesačného PnL).
PBO_BLOCKS = 16
#: Hranice brán SMERNICE V2 (krok 7 a 6, zadanie U9 / U8).
GATES = {"dsr_neff_min": 0.95, "dsr_n_min": 0.50, "pbo_max": 0.20, "pf_haircut_min": 1.10, "sortino_min": 1.0,
         "wf_pf_min": 1.15, "wfe_min": 0.5, "wf_positive_min": 0.75}
STATUS_TEXT = {"✅": "schválené (podpis používateľa)", "🟡": "brány prešli – demo, malá veľkosť",
               "⏳": "chýba meranie alebo slabý výsledok", "⚠": "legacy so zápornou správou", "❌": "hypotéza uzavretá"}


def blocks(timerange: str, n: int = PBO_BLOCKS) -> list[str]:
    """`YYYYMMDD-YYYYMMDD` rozdelené na `n` súvislých blokov po celých dňoch (posledný dostane zvyšok)."""
    a, b = (datetime.strptime(x, "%Y%m%d").replace(tzinfo=timezone.utc) for x in timerange.split("-"))
    days = (b - a).days
    if n < 2 or days < n:
        raise ValueError(f"obdobie {timerange} sa nedá rozdeliť na {n} blokov")
    out, start = [], a
    for i in range(n):
        end = b if i == n - 1 else a + timedelta(days=round(days * (i + 1) / n))
        out.append(f"{start:%Y%m%d}-{end:%Y%m%d}")
        start = end
    return out


def cscv(matrix: Sequence[Sequence[float]]) -> dict[str, Any]:
    """PBO z matice skúšky × bloky (vyššie = lepšie). Počet blokov párny, aspoň 4; skúšok aspoň 2.

    Vráti `pbo`, `logits` (λ každého delenia), `splits`, `trials`, `blocks`, `oos_median_rank` (medián relatívneho
    poradia víťaza v teste) a `degradation` (sklon OOS proti IS: záporný = čím lepšie v ladení, tým horšie v teste)."""
    import numpy as np

    m = np.asarray([list(map(float, r)) for r in matrix], dtype="float64")
    if m.ndim != 2 or m.shape[0] < 2 or m.shape[1] < 4 or m.shape[1] % 2:
        raise ValueError(f"CSCV chce aspoň 2 skúšky a párny počet blokov >= 4 (dostal {m.shape})")
    n, s = m.shape
    combos = np.array(list(itertools.combinations(range(s), s // 2)), dtype="int64")
    mask = np.zeros((s, len(combos)))
    mask[combos.T, np.arange(len(combos))] = 1.0
    is_perf = (m @ mask) / (s // 2)                       # skúšky × delenia
    oos_perf = (m @ (1.0 - mask)) / (s // 2)
    # víťaz ladenia: najvyššie IS, pri zhode nižší index
    best = np.argmax(is_perf, axis=0)
    cols = np.arange(len(combos))
    v = oos_perf[best, cols]
    below = (oos_perf < v).sum(axis=0)
    equal = (oos_perf == v).sum(axis=0)
    w = (below + (equal + 1) / 2) / (n + 1)
    lam = np.log(w / (1 - w))
    x, y = is_perf[best, cols], v
    var = float(((x - x.mean()) ** 2).sum())
    slope = float(((x - x.mean()) * (y - y.mean())).sum() / var) if var > 0 else 0.0
    return {"pbo": float((lam <= 0).mean()), "logits": lam.tolist(), "splits": int(len(combos)), "trials": int(n),
            "blocks": int(s), "oos_median_rank": float(np.sort(w)[len(w) // 2]), "degradation": slope}


def pbo_of_epochs(epochs: Iterable[Any], windows: Sequence[str], metric: str = "pnl_pct") -> dict[str, Any] | None:
    """PBO z epoch hyperoptu, ktorý mal za okná kritéria bloky obdobia (`blocks`). Metrika bloku je `metric`
    z `Epoch.windows[blok]`. Blok bez obchodov má 0, epocha bez výsledku v niektorom bloku sa vynechá."""
    matrix = []
    for e in epochs:
        per = getattr(e, "windows", None) if not isinstance(e, dict) else e.get("windows")
        if not per:
            continue
        row = []
        for w in windows:
            cell = per.get(w)
            if cell is None:
                break
            v = cell.get(metric)
            row.append(float(v) if v is not None else 0.0)
        else:
            matrix.append(row)
    if len(matrix) < 2:
        return None
    out = cscv(matrix)
    out.pop("logits")
    out["metric"] = metric
    return out


def month_blocks(months: Sequence[str], n: int = PBO_BLOCKS) -> list[list[str]]:
    """Zoradené mesiace `YYYY-MM` rozdelené na `n` súvislých blokov (prvé bloky dostanú zvyšok)."""
    ms = sorted(dict.fromkeys(months))
    if len(ms) < n:
        raise ValueError(f"{len(ms)} mesiacov sa nedá rozdeliť na {n} blokov")
    out, start = [], 0
    for i in range(n):
        size = len(ms) // n + (1 if i < len(ms) % n else 0)
        out.append(ms[start:start + size])
        start += size
    return out


def pbo_of_register(rows: Sequence[dict[str, Any]], n_blocks: int = PBO_BLOCKS) -> dict[str, Any] | None:
    """PBO hypotézy z registra (V2 U9): mesačný PnL všetkých konfigurácií (bez WF) v `n_blocks` blokoch.
    Mesiac, v ktorom konfigurácia nemá obchod, je 0. None, keď sú menej ako 2 konfigurácie s mesačným PnL."""
    from .register import full_months, monthly_by_config

    # rad konfigurácie zo všetkých jej riadkov (napr. L po rokoch), všetky kalendárne mesiace (32_A A5)
    per = {k: v for k, v in monthly_by_config(rows).items() if v}
    if len(per) < 2:
        return None
    months = full_months(per.values())
    try:
        bl = month_blocks(months, n_blocks)
    except ValueError:
        return None
    matrix = [[sum(v.get(m, 0.0) for m in b) for b in bl] for v in per.values()]
    out = cscv(matrix)
    out.pop("logits")
    out.update(months=len(months), source="register")
    return out


def bhy_adjust(pvals: Sequence[float]) -> list[float]:
    """Benjamini–Hochberg–Yekutieli: upravené p-hodnoty v pôvodnom poradí (step-up, c(M) = Σ 1/i)."""
    m = len(pvals)
    if m == 0:
        return []
    c = sum(1.0 / i for i in range(1, m + 1))
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    best = 1.0
    for rank in range(m, 0, -1):            # od najväčšej p dole: kumulatívne minimum
        i = order[rank - 1]
        best = min(best, m * c * float(pvals[i]) / rank)
        adj[i] = min(1.0, best)
    return adj


_LOG_SQRT_2PI = 0.5 * math.log(2 * math.pi)


def log_norm_sf(t: float) -> float:
    """log P(Z > t) pre štandardné normálne Z, presne aj tam, kde `1 − cdf(t)` dá 0 (t > ~8) alebo podtečie (t > ~37).

    Do t = 30 cez `erfc` (relatívna chyba ~1e-16), ďalej asymptotický rad Mills ratio (chyba < 1e-14 pri t ≥ 30)."""
    if t < 30.0:
        return math.log(0.5 * math.erfc(t / math.sqrt(2.0)))
    u = 1.0 / (t * t)
    return -0.5 * t * t - math.log(t) - _LOG_SQRT_2PI + math.log1p(u * (-1 + u * (3 + u * (-15 + u * (105 - 945 * u)))))


def norm_isf_log(log_q: float) -> float:
    """t, pre ktoré log P(Z > t) = `log_q` (inverzia `log_norm_sf`); `log_q` < log 0,5, teda t > 0 nie je podmienka.

    Štart z `NormalDist.inv_cdf` (Wichura AS241, presný aj pri q ~ 1e-300), potom Newton v log-priestore, takže
    funguje aj pri q, ktoré sa do float nezmestí."""
    if log_q > -700.0:
        t = -NormalDist().inv_cdf(math.exp(log_q))
    else:
        t = math.sqrt(-2.0 * log_q)
    for _ in range(50):
        ls = log_norm_sf(t)
        step = (ls - log_q) / math.exp(-0.5 * t * t - _LOG_SQRT_2PI - ls)   # d/dt log sf = −φ / sf
        t += step
        if abs(step) <= 1e-13 * max(1.0, abs(t)):
            break
    return t


def _bhy_log_first(log_p: float, rest: Sequence[float]) -> float:
    """log upravenej p-hodnoty BHY prvej skúšky (`log_p`) medzi `rest`; to isté ako `bhy_adjust([p] + rest)[0]`,
    ale v log-priestore, aby extrémne malé p nepodtieklo na 0."""
    logs = [log_p] + [math.log(x) if x > 0 else -math.inf for x in rest]
    m = len(logs)
    log_mc = math.log(m * sum(1.0 / i for i in range(1, m + 1)))
    order = sorted(range(m), key=lambda i: logs[i])
    best = 0.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        best = min(best, log_mc + logs[i] - math.log(rank))
        if i == 0:
            return best
    return best


def _others_for(others: Sequence[float] | None, m: int) -> list[float] | None:
    """p-hodnoty ostatných skúšok zhustené/doplnené na M − 1 (kvantily rozdelenia registra)."""
    if not others or m < 2:
        return None
    xs = sorted(float(x) for x in others)
    k = m - 1
    if len(xs) == k:
        return xs
    return [xs[min(len(xs) - 1, int(round(i * (len(xs) - 1) / max(1, k - 1))))] for i in range(k)]


def haircut_hl(sr_annual: float, n_days: int, tests: float, *, periods: int = 252,
               others: Sequence[float] | None = None) -> dict[str, Any]:
    """Harvey & Liu (2015), BHY: ohaircutovaný ročný Sharpe najlepšej z `tests` skúšok pri `n_days` denných
    pozorovaniach. `ratio` = SR_h / SR (0 = edge zmizol), `haircut` = 1 − ratio.

    Postup HL: p-hodnota stratégie sa zaradí medzi p-hodnoty **ostatných M − 1 skúšok** a upraví sa BHY podľa
    svojho poradia (`others` = p ostatných konfigurácií z registra, `register_pvalues`). Bez nich sa berie
    stratégia ako najvýznamnejšia (poradie 1: p · M · c(M)) — najprísnejší BHY krok, horná hranica haircutu;
    výsledok to nesie v `method`.

    p a BHY sa počítajú v log-priestore (BUG 02, 13. 12. 2026). Pri t > ~6 sa hodnota mierne líši od behov pred
    opravou (rádovo 1e-9 až 1e-3 v `ratio`): starý vzorec `1 − cdf(t)` tam strácal číslice, nový sedí so scipy.
    Haircut je v smernici V2 len informácia, stav hypotézy sa tým nemení."""
    out: dict[str, Any] = {"sr": sr_annual, "n_days": int(n_days), "tests": float(tests)}
    if not (sr_annual > 0) or n_days < 2:
        out.update(sr_haircut=0.0 if sr_annual is not None and sr_annual <= 0 else None, ratio=0.0, haircut=1.0)
        return out
    years = n_days / periods
    t = sr_annual * math.sqrt(years)
    # p a BHY v log-priestore (BUG 02, 13. 12. 2026): `1 − cdf(t)` je pri t > ~8,3 presne 0 a `inv_cdf(1)` padne
    log_p = math.log(2.0) + log_norm_sf(t)
    mi = max(1, int(round(max(1.0, float(tests)))))
    rest = _others_for(others, mi)
    if rest is not None:
        log_adj = _bhy_log_first(log_p, rest)
        method = f"BHY s p-hodnotami {len(rest)} ostatných skúšok registra"
    else:
        c = sum(1.0 / i for i in range(1, mi + 1))
        log_adj = min(0.0, log_p + math.log(mi * c))
        method = "BHY poradie 1 (bez p ostatných skúšok: horná hranica)"
    t_adj = norm_isf_log(log_adj - math.log(2.0)) if log_adj < 0.0 else 0.0
    sr_h = max(0.0, t_adj / math.sqrt(years))
    ratio = sr_h / sr_annual
    out.update(t=t, p=math.exp(log_p), p_bhy=math.exp(log_adj), log10_p=log_p / math.log(10),
               log10_p_bhy=log_adj / math.log(10), sr_haircut=sr_h, ratio=ratio, haircut=1 - ratio, method=method)
    return out


def _series_stats(series: dict[str, float], months: Sequence[str]) -> tuple[float, float, int]:
    xs = [series.get(m, 0.0) for m in months]
    n = len(xs)
    if n < 2:
        return 0.0, 0.0, n
    mean = sum(xs) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1))
    return mean, sd, n


def register_pvalues(rows: Sequence[dict[str, Any]]) -> list[float]:
    """Dvojstranné p-hodnoty Sharpe každej konfigurácie registra z mesačného PnL (všetky mesiace, prázdny = 0)."""
    from .register import full_months, monthly_by_config

    per = [v for v in monthly_by_config(rows).values() if v]
    months = full_months(per)
    out = []
    for v in per:
        mean, sd, n = _series_stats(v, months)
        t = mean / sd * math.sqrt(n) if sd > 0 else 0.0
        # stabilne ako p kandidáta v `haircut_hl` (BUG 02, A2): `1 − cdf` je pri |t| ~6–8 nepresné a od ~8,3 presne 0;
        # pod ~1e-308 (|t| > ~37,5) p podtečie na 0.0 a `_bhy_log_first` ho berie ako −inf (najvýznamnejšia skúška)
        out.append(math.exp(math.log(2.0) + log_norm_sf(abs(t))))
    return out


def trials_sr_variance(rows: Sequence[dict[str, Any]], days_per_month: float = 21.0) -> float | None:
    """V[SR] skúšok pre DSR (Bailey & López de Prado 2014): rozptyl denného Sharpe konfigurácií registra
    (mesačný Sharpe / √21). None pri menej ako 2 konfiguráciách s mesačným PnL."""
    from .register import full_months, monthly_by_config

    per = [v for v in monthly_by_config(rows).values() if v]
    if len(per) < 2:
        return None
    months = full_months(per)
    srs = []
    for v in per:
        mean, sd, _n = _series_stats(v, months)
        srs.append(mean / sd / math.sqrt(days_per_month) if sd > 0 else 0.0)
    m = sum(srs) / len(srs)
    return sum((x - m) ** 2 for x in srs) / (len(srs) - 1)


_EULER = 0.5772156649015329


def dsr(sr: float, t: int, skew: float, kurt: float, trials: int, var_trials: float | None = None) -> dict[str, float]:
    """Deflated Sharpe Ratio (Bailey & López de Prado 2014), všetko v jednotkách periódy (deň).
    SR0 = √V[SR_n] · ((1 − γ) Φ⁻¹(1 − 1/N) + γ Φ⁻¹(1 − 1/(N e))); bez `var_trials` je V = 1 / T (nulový edge)."""
    nd = NormalDist()
    n = max(1, int(trials))
    v = var_trials if var_trials is not None and var_trials > 0 else 1.0 / t
    sr0 = math.sqrt(v) * ((1 - _EULER) * nd.inv_cdf(1 - 1 / n) + _EULER * nd.inv_cdf(1 - 1 / (n * math.e))) if n > 1 else 0.0
    den = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    z = (sr - sr0) * math.sqrt(t - 1) / math.sqrt(den) if den > 0 else 0.0
    return {"sr": sr, "sr0": sr0, "dsr": nd.cdf(z), "var_trials": v, "trials": n, "days": t}


def pf_after_haircut(pf: float | None, ratio: float | None) -> float | None:
    """PF po haircute: edge nad 1 skrátený pomerom SR_h / SR. Pod 1 sa neuberá."""
    if pf is None or ratio is None or not math.isfinite(pf):
        return None
    return 1 + (pf - 1) * ratio if pf > 1 else pf


def pf_mc(pf: float | None, trades: int | None = None) -> float | None:
    """PF pre Monte Carlo a veľkosť pozície (krok 8b): 1 + (PF − 1) / 2, kým je obchodov < 300."""
    if pf is None or not math.isfinite(pf):
        return None
    if trades is not None and trades >= 300:
        return pf
    return 1 + (pf - 1) / 2 if pf > 1 else pf


def sortino(daily: Sequence[float], periods: int = 252) -> float | None:
    """Ročné Sortino z denného PnL (bez obchodu = 0, deň má byť v zozname): priemer / downside odchýlka × √252."""
    xs = [float(x) for x in daily]
    if len(xs) < 2:
        return None
    downside = math.sqrt(sum(min(0.0, x) ** 2 for x in xs) / len(xs))
    mean = sum(xs) / len(xs)
    if downside == 0:
        return math.inf if mean > 0 else None
    return mean / downside * math.sqrt(periods)


#: brány, ktorých neprejdenie hypotézu uzavrie (❌); ostatné neprejdené = ⏳ (slabý výsledok, „ďalej nejde“).
#: §13 bod 3: rozhodujú trezor a odolnosť; DSR, PBO, haircut, break-even, test proti náhode a Sortino sú informácia.
HARD = _rules.HARD
INFO = _rules.INFO


def _step3(pf: float | None, trades: int | None) -> tuple[bool | None, bool | None]:
    """(krok 3 prešiel?, krok 3 = ❌?). Legacy krok 10.1: PF < 0,95 pri ≥ 200 obchodoch -> ❌, PF < 1,15 -> ďalej
    nejde (⏳). Pri bežnej hypotéze od §14 (5. 12. 2026) len informácia (`INFO`)."""
    if pf is None:
        return None, None
    fail = trades is not None and trades >= 200 and pf < 0.95
    return pf >= 1.15, fail


def years_ok(years: dict[str, dict[str, Any]] | None, *, few_trades: bool = False) -> bool | None:
    """§13 bod 5 v znení §16: ≥ 50 obchodov v každom roku L (neúplný rok pomerne 50 × mesiace / 12).
    `years` = {okno: {"trades", "months"}}; bez rokov None (nezmerané)."""
    return _rules.years_ok(years, few_trades=few_trades)


#: Legacy brána = krok 10.1 (rozhodnutie 4. 12. 2026, 66_A A1): povinné kroky 1, 3 (PF ≥ 1,15 na L, ≥ 50 obch v každom
#: roku L) a 9 s T2; DSR, PBO a haircut len informácia; kandidát, plató, Sortino, break-even a test proti náhode sa
#: neaplikujú a walk-forward je len negatívny filter (zmeraný a neprešiel -> ❌, inak bez vplyvu).
LEGACY_REQUIRED = ("step1", "step3", "step3_fail", "step3_years", "robust", "t2")
LEGACY_INFO = ("dsr", "pbo", "haircut", "haircut_zero")
LEGACY_NA = ("candidate", "plateau", "walk_forward", "sortino", "breakeven", "nulltest")


def candidate_ok(pf: float | None, years: dict[str, dict[str, Any]] | None, *, few_trades: bool = False) -> bool | None:
    """Kandidát krok 4 (§13 bod 5): PF ≥ 1,25, aspoň ⌈2/3⌉ rokov L s PF > 1, ≥ 50 obchodov
    v každom roku L (§16, neúplný rok pomerne; pri výnimke `few_trades` z hlavičky 20 za rok). `years` = {rok: {"pf", "trades", "months"}}."""
    if pf is None or not years:
        return None
    if pf < 1.25:
        return False
    return bool(_rules.years_positive_ok(years) and _rules.years_ok(years, few_trades=few_trades))


def gates(*, dsr_neff: float | None = None, dsr_n: float | None = None, pbo: float | None = None,
          walk_forward: dict[str, Any] | str | None = None, pf: float | None = None, haircut_ratio: float | None = None,
          sortino_oos: float | None = None, legacy: bool = False, limits: dict[str, float] | None = None,
          step3_pf: float | None = None, step3_trades: int | None = None, candidate: bool | None = None,
          breakeven: float | None = None, cost: float | None = None, nulltest: float | None = None,
          robust: dict[str, bool] | None = None, plateau: bool | None = None,
          t2: dict[str, float] | None = None, no_search: bool = False, step1: bool | None = None,
          step3_years: dict[str, dict[str, Any]] | None = None, few_trades: bool = False,
          krok10: bool = False) -> dict[str, Any]:
    """Brány z čísel: `True` / `False`, `None` = nezmerané. `passed` len keď sú zmerané a prejdú všetky povinné.

    Povinné (32_A A6): krok 3 (`step3_pf` na L s fill v2), kandidát krok 4, plató V2, walk-forward V2, DSR, PBO,
    haircut, Sortino OOS, break-even ≥ 2× náklad (`breakeven` a `cost` v tej istej jednotke), test proti náhode
    (> 95 %, doplnok: neprejdenie = ⏳), odolnosť krok 9 (`robust` = {fee2, delay, atr}). Legacy: DSR, PBO
    a haircut len informácia, povinná je T2 (`t2` = {"tp_touch_share", "pf_after"}: ≤ 30 % a ≥ 1,10).
    `no_search` = publikovaná hypotéza bez hľadania (§7 T6, jedna konfigurácia): kandidát (krok 4), plató (krok 5)
    a PBO sa neaplikujú (rozhodnutie používateľa 30. 11. 2026) — sú v `na`, nie v povinných.
    Starý walk-forward (reťazec z `native_hyperopt` / webapp) sa ako brána **neberie** (32_A A15).

    `legacy` + `krok10` (hlavička s „## Krok 10“, 68_C C3) = krok 10.1 (`LEGACY_REQUIRED`, `LEGACY_INFO`,
    `LEGACY_NA`): `step1` (krok 1 z udalosti `step1`), `step3_years` (≥ 50 obch v každom roku L; s výnimkou z hlavičky
    `few_trades` len informácia). `legacy` bez `krok10` (legacy N v bežnej hypotéze) = pôvodná brána."""
    lim = {**GATES, **(limits or {})}
    pf_h = pf_after_haircut(pf, haircut_ratio)
    wf_ok: bool | None = None
    if isinstance(walk_forward, dict) and walk_forward.get("mode", "walkforward_v2") == "walkforward_v2":
        wf_ok = walk_forward.get("passed")
    s3_ok, s3_fail = _step3(step3_pf, step3_trades)
    dsr_ok = None
    if dsr_neff is not None and dsr_n is not None:
        dsr_ok = dsr_neff >= lim["dsr_neff_min"] and dsr_n >= lim["dsr_n_min"]
    elif (dsr_neff is not None and dsr_neff < lim["dsr_neff_min"]) or (dsr_n is not None and dsr_n < lim["dsr_n_min"]):
        dsr_ok = False
    out: dict[str, Any] = {
        "step3": s3_ok, "step3_fail": None if s3_fail is None else not s3_fail,
        "candidate": candidate, "plateau": plateau,
        "dsr": dsr_ok,
        "pbo": None if pbo is None else pbo <= lim["pbo_max"],
        "walk_forward": wf_ok,
        "haircut_zero": None if haircut_ratio is None else haircut_ratio > 0,
        "haircut": None if pf_h is None else pf_h >= lim["pf_haircut_min"],
        "sortino": None if sortino_oos is None else sortino_oos >= lim["sortino_min"],
        "breakeven": None if breakeven is None or not cost else breakeven >= 2 * cost,
        "nulltest": None if nulltest is None else nulltest > 0.95,
        "robust": None if not robust else all(bool(v) for v in robust.values()),
        "t2": None if not legacy else (None if not t2 else (t2.get("tp_touch_share", 1) <= 0.30
                                                            and t2.get("pf_after", 0) >= 1.10)),
        "step1": step1, "step3_years": years_ok(step3_years, few_trades=few_trades),
        "pf_live": pf_h, "legacy": legacy,
        "info": ((list(LEGACY_INFO) + (["step3_years"] if few_trades and krok10 else [])) if legacy
                 else [k for k in INFO]),
        "krok10": bool(legacy and krok10),
    }
    if not legacy and not no_search and candidate is not True and out["robust"] is not None:
        # §14 (99_A A1): odolnosť sa meria na kandidátovi (krok 9); odolnosť východiska (udalosť robust kroku 3)
        # alebo inej konfigurácie, ktorá nie je kandidát, je len informácia — ❌ z nej hypotézu neuzavrie
        out["info"].append("robust")
    keys = ["step3", "step3_fail", "candidate", "plateau", "dsr", "pbo", "walk_forward", "haircut_zero", "haircut",
            "sortino", "breakeven", "nulltest", "robust"]
    k10 = legacy and krok10
    if k10:
        keys = list(LEGACY_REQUIRED) + list(LEGACY_INFO) + list(LEGACY_NA)
        out["na"] = list(LEGACY_NA)
    else:
        if legacy:
            keys.append("t2")
        out["na"] = ["candidate", "plateau", "pbo"] if no_search else []
    povinne = [k for k in keys if k not in out["info"] and k not in out["na"]]
    out["required"] = povinne
    out["missing"] = [k for k in povinne if out[k] is None]
    out["failed"] = [k for k in povinne if out[k] is False]
    if k10 and wf_ok is False:             # WF = negatívny filter (krok 6, §13 bod 4): neprešiel -> ❌
        out["failed"].append("walk_forward")
    out["info_failed"] = [k for k in out["info"] if out.get(k) is False]
    out["passed"] = not out["missing"] and not out["failed"]
    return out


def _vault_status(vault: Any) -> str | None:
    if isinstance(vault, dict):
        return vault.get("status")
    return vault


def status(g: dict[str, Any], *, vault: Any = None, year_a_pf: float | None = None, signed: Any = None,
           negative: bool = False, from_study: bool = False, year_a_measured: bool | None = None,
           other_markets: Sequence[dict[str, Any]] = (), published: bool = False,
           published_result: dict[str, Any] | None = None, verdict: dict[str, Any] | None = None) -> tuple[str, str]:
    """Stav s verdiktom zo smernice (§7, udalosť `verdict`, 66_A A3): ❌ má prednosť pred všetkým, ⚠ pred všetkým
    okrem vypočítaného ❌, ⏳ je strop. Krok 10 tak ručný ❌ / ⚠ zo smernice nezdvihne."""
    vs_ = (verdict or {}).get("status")
    why_v = f"{(verdict or {}).get('reason')} ({(verdict or {}).get('source')})"
    if vs_ == "❌":
        return "❌", "smernica: " + why_v
    st, why = _status(g, vault=vault, year_a_pf=year_a_pf, signed=signed, negative=negative, from_study=from_study,
                      year_a_measured=year_a_measured, other_markets=other_markets, published=published,
                      published_result=published_result)
    if st == "❌":
        return st, why
    if vs_ == "⚠":
        return "⚠", "smernica: " + why_v + f"; brány: {st} {why}"
    if vs_ == "⏳" and st in ("🟡", "✅"):
        return "⏳", "smernica: " + why_v + f"; brány: {st} {why}"
    return st, why


def _status(g: dict[str, Any], *, vault: Any = None, year_a_pf: float | None = None, signed: Any = None,
            negative: bool = False, from_study: bool = False, year_a_measured: bool | None = None,
            other_markets: Sequence[dict[str, Any]] = (), published: bool = False,
            published_result: dict[str, Any] | None = None) -> tuple[str, str]:
    """Stav (✅ 🟡 ⏳ ⚠ ❌) a dôvod. `vault` = výsledok trezoru 8b (dict zo `vault_result` registra alebo text),
    `year_a_pf` = PF roka A (< 1,0 -> ❌; bez merania najviac 🟡), `signed` = záznam podpisu z registra (dict
    s dátumom; `True` z prepínača sa neráta — 32_A A8), `other_markets` = 8c z registra.
    `published` = publikovaná hypotéza (§7 T6): `published_result` z registra namiesto trezoru B a roka A;
    neprešiel -> ❌, nebežal -> ⏳, prešiel -> najviac 🟡 (✅ len trezor C ✅ a podpis; rozhodnutie 30. 11. 2026)."""
    measured_a = year_a_measured if year_a_measured is not None else year_a_pf is not None
    if year_a_pf is not None and year_a_pf < 1.0:
        return "❌", f"rok A PF {year_a_pf:.2f} < 1,0"
    vs = _vault_status(vault)
    if vs == "❌":
        return "❌", "trezor neprešiel"
    pr = published_result if published else None
    if pr is not None and not pr.get("passed"):
        return "❌", (f"publikovaný test (T6) neprešiel: PF {pr.get('pf')}, t {pr.get('t')}, "
                     f"{pr.get('trades')} obchodov")
    for o in other_markets:
        if o.get("related") and o.get("pf") is not None and o["pf"] < 0.95:
            return "❌", f"8c príbuzný trh {o.get('market')} PF {o['pf']:.2f} < 0,95"
    hard = [k for k in g.get("failed") or [] if k in HARD]
    if hard:
        return "❌", "neprešlo: " + ", ".join(hard)
    if g.get("legacy"):
        if negative:
            return "⚠", "legacy so zápornou správou"
        if g.get("missing") or g.get("failed"):
            return "⏳", "legacy: chýba/neprešlo " + ", ".join((g.get("missing") or []) + (g.get("failed") or []))
        if g.get("krok10"):
            return "🟡", "legacy (krok 10.1): kroky 1, 3, 9 a T2 prešli; DSR, PBO a haircut len informácia, najviac 🟡"
        return "🟡", "legacy: DSR, PBO a haircut len informácia, najviac 🟡"
    if g.get("missing"):
        return "⏳", "chýba: " + ", ".join(g["missing"])
    if g.get("failed"):
        why = {"haircut": "PF po haircute < 1,10", "step3": "krok 3: PF < 1,15, ďalej nejde (legacy)",
               "candidate": "nie je kandidát (krok 4)", "nulltest": "test proti náhode ≤ 95 %",
               "plateau": "nie je plató (krok 5)"}
        return "⏳", "; ".join(why.get(k, k) for k in g["failed"])
    if any(o.get("points") for o in other_markets):
        return "⏳", "8c s bodovými prahmi (len ATR alebo %)"
    if published:
        if pr is None:
            return "⏳", "brány prešli; publikovaný test (T6) ešte nebežal"
        slabe = [o for o in other_markets if not o.get("related") and o.get("pf") is not None and o["pf"] < 1.05]
        if slabe:                         # to isté pravidlo 8c ako bežná cesta (44_C C5)
            return "🟡", f"8c iný typ trhu {slabe[0].get('market')} PF {slabe[0]['pf']:.2f} < 1,05"
        if vs == "✅" and isinstance(signed, dict) and signed.get("date"):
            return "✅", f"T6 prešiel, trezor C ✅ a podpis {signed.get('by', '')} {signed['date']}".strip()
        return "🟡", ("T6 prešiel; publikovaná hypotéza najviac 🟡 — ✅ len cez trezor C"
                     + (" a podpis" if vs == "✅" else ""))
    if vs in (None, "⏳") or from_study:
        return "🟡", "brány prešli; trezor " + ("neotvorený" if vs is None else "⏳") + (" (hypotéza zo štúdie)" if from_study else "")
    if vs == "🟡":
        return "🟡", "trezor 🟡"
    if not measured_a:
        return "🟡", "trezor ✅, rok A nezmeraný (povinný pred ✅)"
    weak = [o for o in other_markets if not o.get("related") and o.get("pf") is not None and o["pf"] < 1.05]
    if weak:
        return "🟡", f"8c iný typ trhu {weak[0].get('market')} PF {weak[0]['pf']:.2f} < 1,05"
    if vs == "✅" and isinstance(signed, dict) and signed.get("date"):
        return "✅", f"trezor ✅ a podpis {signed.get('by', '')} {signed['date']}".strip()
    return "🟡", "trezor ✅, čaká na podpis používateľa"


def record_robust(hypothesis: str, rep: Any, *, fill: str | None = None, cost: float | None = None,
                  extra: dict[str, Any] | None = None, root: Any = None, config: dict[str, Any] | None = None,
                  fee_mult: float | None = None, windows: Sequence[str] | None = None,
                  market: str | None = None) -> dict[str, Any]:
    """Výsledok `tester.robust` (Report) do registra ako udalosť `robust` — stav sa potom počíta len z registra
    (`status_of_register`). Ukladajú sa čísla, nie stav: N/N_eff sa pri výpočte stavu berú z registra znova.

    `config` = {key, pair, tf, params} profilu: udalosť nesie odtlačok konfigurácie (`config_id`, `params_id`), aby sa
    stav nezlieval naprieč profilmi (41_C3 C3-5). `fee_mult`, `windows` (mená okien) a trh idú do udalosti, aby
    stav vedel odmietnuť miernejší náklad, podmnožinu L alebo skip-roll off (C3-7)."""
    from .register import append_event, config_of, params_of

    total = getattr(rep, "total", {}) or {}
    d = getattr(rep, "dsr", {}) or {}
    dn = getattr(rep, "dsr_neff", {}) or {}
    h = getattr(rep, "haircut", {}) or {}
    data = {"profile": getattr(rep, "profile", None), "fill": fill or getattr(rep, "fill", None), "cost": cost,
            "skip_roll": getattr(rep, "skip_roll", None),
            **({"roll_adjust": "on"} if getattr(rep, "roll_adjust", None) == "on" else {}),
            "pf": total.get("pf"), "trades": total.get("trades"), "trades_per_year": total.get("trades_per_year"),
            "pf_fee2": total.get("pf_fee2"), "pf_delay": total.get("pf_delay"), "wr": total.get("wr"),
            "dsr": d.get("dsr"), "dsr_neff": dn.get("dsr"), "dsr_trials": d.get("trials"),
            "sr_annual": d.get("sr_annual"), "days": d.get("days"),
            "haircut_ratio": h.get("ratio"), "pf_live": h.get("pf_live"),
            "verdict": getattr(rep, "verdict", None), "windows": getattr(rep, "windows", None),
            "terciles": getattr(rep, "terciles", None), **(extra or {})}
    if config:
        data.update(key=config.get("key"), pair=config.get("pair"), tf=config.get("tf"),
                    config_id=config_of(config.get("key"), config.get("pair"), config.get("tf"), config.get("params")),
                    params_id=params_of(config.get("key"), config.get("tf"), config.get("params")))
    data.update(fee_mult=fee_mult, window_names=list(windows) if windows is not None else None, market=market)
    return append_event(hypothesis, "robust", data, root)


def robust_problems(rb: dict[str, Any]) -> list[str]:
    """Prečo sa výsledok odolnosti nedá vziať za bránu (prázdne = dá): fill ≠ v2, náklad miernejší ako 2× **alebo
    nezapísaný**, okná ≠ celé L trhu **alebo nezapísané**, skip-roll off (32_A A7, 41_C3 C3-7 a kolo 3: chýbajúci
    údaj nie je „prešlo“)."""
    from .register import MARKETS, l_windows

    out = []
    if rb.get("fill") != "v2":
        out.append("odolnosť nie je na fill v2")
    if rb.get("fee_mult") is None:
        out.append("násobok nákladu nie je zapísaný")
    elif float(rb["fee_mult"]) < 2.0:
        out.append(f"náklad × {rb['fee_mult']:g} je miernejší ako 2× (smernica krok 9)")
    if rb.get("skip_roll") == "off":
        out.append("skip-roll off (predvolené auto)")
    mk = rb.get("market")
    if rb.get("window_names") is None:
        out.append("okná nie sú zapísané")
    elif mk in MARKETS and list(rb["window_names"]) != l_windows(mk):
        out.append(f"okná nie sú celé L {mk} ({len(rb['window_names'])} z {len(l_windows(mk))})")
    return out


#: SMERNICA §20 bod 5 (rozhodnutie používateľa 18. 12. 2026, „Len zobraziť“): poznámka pri hypotéze a behu so značkou
#: `risk_untestable` = §17; stav ✅ 🟡 ⏳ ⚠ ❌ nemení
S17_NOTE = "netestovateľná podľa §17"

_RUN_ID = re.compile(r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{6}$")


def untestable_s17(hypothesis: str, root: Any = None, runs_dir: Any = None, *, ids: Iterable[str] | None = None,
                   index: Any = None) -> dict[str, Any] | None:
    """Behy hypotézy so značkou `risk_untestable` = §17 (SMERNICA §20 bod 5), alebo None, keď ju nemá žiadny.

    - Behy sú `run` pokusov a udalostí registra (`ids` ich dá hotové); značku nesie `result` behu v indexe histórie.
    - Číta sa index (`tester.webapp.index.RunIndex` nad `runs_dir`, alebo `index` volajúceho), `run.json` nie.
    - Počet závisí od lokálnej histórie, preto sa počíta pri čítaní a do registra ani do profilu nejde.
    - Vráti {"runs": značkované behy, "of": behy hypotézy v lokálnej histórii, "note": text poznámky}."""
    if ids is None:
        from .register import _lines

        ids = (str(r["run"]) for r in _lines(hypothesis, root) if r.get("run"))
    ids = [i for i in dict.fromkeys(ids) if _RUN_ID.match(i)]
    if not ids:
        return None
    own = index is None
    if own:
        from tradebot.core import paths as _paths

        from .webapp.index import RunIndex

        index = RunIndex(Path(runs_dir or _paths.RUNS_DIR))
    try:
        vals = index.result_field(ids, "risk_untestable") if index.sync() else None
    finally:
        if own:
            index.close()
    runs = sorted(i for i, v in (vals or {}).items() if v == "§17")
    if not runs:
        return None
    return {"runs": runs, "of": len(vals), "note": f"{S17_NOTE}: {len(runs)} z {len(vals)} behov v lokálnej histórii "
                                                   "(SMERNICA §20, stav nemení)"}


def status_of_register(hypothesis: str, root: Any = None, *, record: bool = True,
                       config: str | None = None, key: str | None = None) -> dict[str, Any]:
    """Stav hypotézy **len z registra** (U9, 32_A A8): N, N_eff, PBO, legacy/štúdia z pokusov a hlavičky; DSR,
    haircut, odolnosť, krok 3/4, plató, break-even a test proti náhode z udalosti `robust` **jednej konfigurácie**
    (`config`, bez neho poslednej); WF z `wf_result` (len V2); trezor, rok A, 8c a podpis z ich udalostí s tou istou
    konfiguráciou. Výsledok sa zapíše ako udalosť `status`."""
    from .register import append_event, context

    ctx = context(hypothesis, root, config=config, key=key)
    rb = ctx["robust"] or {}
    wf = ctx["wf"] or {}
    limits = ctx["header"].get("limits") or {}
    notes = []
    if rb and rb.get("dsr_trials") is not None and int(rb["dsr_trials"]) < int(ctx["N"]):
        notes.append(f"DSR spočítané pri N {rb['dsr_trials']}, register má N {ctx['N']} -> prepočítať")
        dsr_n = dsr_neff = None
    else:
        dsr_n, dsr_neff = rb.get("dsr"), rb.get("dsr_neff")
    few = bool(ctx["header"].get("few_trades"))
    if ctx["header"].get("no_delay") and isinstance(rb.get("verdict"), dict) and "delay" in rb["verdict"]:
        # výnimka z hlavičky („## Výnimka z odolnosti“, súhlas používateľa): vstup o sviečku neskôr len informácia
        rb = {**rb, "verdict": {k: v for k, v in rb["verdict"].items() if k != "delay"}}
        notes.append("vstup o sviečku neskôr: výnimka z hlavičky (len informácia)")
    if rb.get("step3_years") and rb.get("step3_pf", rb.get("pf")) is not None and rb.get("candidate") is not None:
        # §16: kandidát sa prepočíta z čísel udalosti podľa dnešných pravidiel (50/rok, pri výnimke 20/rok);
        # uložená hodnota je z pravidiel v čase merania
        rb = {**rb, "candidate": candidate_ok(rb.get("step3_pf", rb.get("pf")), rb["step3_years"], few_trades=few)}
    zle = robust_problems(rb) if rb.get("verdict") is not None or rb.get("pf") is not None else []
    if zle:
        notes.append("; ".join(zle) + " -> brány nezmerané")
        rb = {k: v for k, v in rb.items() if k == "plateau"}
        dsr_n = dsr_neff = None
    g = gates(dsr_neff=dsr_neff, dsr_n=dsr_n, pbo=ctx["pbo"], walk_forward=wf.get("gates"), pf=rb.get("pf"),
              haircut_ratio=rb.get("haircut_ratio"), sortino_oos=(wf.get("gates") or {}).get("sortino_oos"),
              legacy=ctx["legacy"], limits=limits, step3_pf=rb.get("step3_pf", rb.get("pf")),
              step3_trades=rb.get("step3_trades", rb.get("trades")), candidate=rb.get("candidate"),
              breakeven=rb.get("breakeven"), cost=rb.get("cost"), nulltest=rb.get("nulltest"),
              robust=rb.get("verdict"), plateau=rb.get("plateau"), t2=rb.get("t2"),
              no_search=bool(ctx.get("published")), step1=(ctx.get("step1") or {}).get("passed"),
              step3_years=rb.get("step3_years"), few_trades=few,
              krok10=bool(ctx.get("krok10")))
    vaults = ctx["vault"]
    order = {"❌": 0, "⏳": 1, "🟡": 2, "✅": 3}
    vault = min(vaults, key=lambda v: order.get(v.get("status"), 1)) if vaults else None
    ya = ctx["year_a"]
    st, why = status(g, vault=vault, year_a_pf=(ya or {}).get("pf") if not (ya or {}).get("pf_inf") else math.inf,
                     year_a_measured=ya is not None, signed=ctx["signed"], from_study=ctx["from_study"],
                     other_markets=ctx["other_market"], published=bool(ctx.get("published")),
                     published_result=ctx.get("published_result"), verdict=ctx.get("verdict"))
    pending = ctx.get("pending_runs") or []
    if pending and st not in ("❌", "⚠"):
        # beh trezoru / roka A / T6 prebehol a výsledok nie je zapísaný (aj po vrátení registra): stav čaká naň,
        # nesmie vyzerať ako „ešte nebežal“ ani prejsť na 🟡 / ✅ (49_A F2)
        p = pending[0]
        st, why = "⏳", (f"beh {p.get('run')} ({p.get('event')}) prebehol, výsledok nie je zapísaný"
                        + (" — v .jsonl tohto stromu chýba, je len v lokálnom denníku (vrátený register alebo beh "
                           "z inej vetvy / worktree; obnov register z gitu alebo zlúč vetvu)" if p.get("from_ledger")
                           else ""))
    out = {"status": st, "reason": why, "notes": notes, "N": ctx["N"], "N_eff": ctx["N_eff"], "pbo": ctx["pbo"],
           "N_family": ctx.get("N_family"), "N_total": ctx.get("N_total"),
           "config_id": ctx["config_id"],
           "gates": {k: g[k] for k in g["required"]}, "missing": g["missing"], "failed": g["failed"],
           "info": g["info"], "na": g["na"], "legacy": g["legacy"], "pf_live": g["pf_live"],
           "published_result": ctx.get("published_result"),
           "vault_green": bool(vault and vault.get("status") == "✅"), "signed": ctx["signed"],
           "verdict": ctx.get("verdict"), "step1": ctx.get("step1")}
    if st == "🟡" and not g["legacy"] and not ctx.get("published") and _vault_status(vault) is None:
        # §14 (99_A A4): 🟡 pred trezorom nie je dôkaz — slabé východisko (krok 3, prvá úplná udalosť robust) ukáž
        from .register import _lines
        base = next((r for r in _lines(hypothesis, root) if r.get("event") == "robust" and not r.get("partial")), {})
        pf3 = base.get("step3_pf", base.get("pf"))
        if pf3 is not None and pf3 < 0.95:
            out["reason"] = f"{why}; slabé východisko (krok 3 PF {pf3:.2f})"
    if record:
        out = {**append_event(hypothesis, "status", out, root)}
    return out


def profile_view(hypothesis: str, st: dict[str, Any], root: Any = None) -> dict[str, Any]:
    """`_robust` do profilu (webapp) ako **kópia** stavu z registra so všetkými stĺpcami U10.1 a detailom U10.4
    (32_A A12): PF v2, PF po haircute, WR, DSR, PBO, N/N_eff, t/t_req/k trezoru, Sortino, obchody za rok,
    MC 95 % DD, iné trhy, rok A; detail WFE, k, podiel TP dotykov, dátumy spálenia."""
    from datetime import date

    from .register import context, load_vaults

    ctx = context(hypothesis, root, config=st.get("config_id"))
    rb = ctx["robust"] or {}
    wf = (ctx["wf"] or {}).get("gates") or {}
    vault = (ctx["vault"] or [None])[-1] or {}
    mc = vault.get("mc") or {}
    burned = []
    for mk, m in (load_vaults(root).get("markets") or {}).items():
        for o in m.get("opened") or []:
            if o.get("hypothesis") == hypothesis:
                burned.append(f"{mk} {o.get('vault')} {o.get('date')}")
    ya = ctx["year_a"] or {}
    return {
        "date": date.today().isoformat(), "smernica": "V2", "hypothesis": hypothesis, "source": "register",
        "status": st["status"], "status_reason": st["reason"], "legacy": st["legacy"], "info": st["info"],
        "trials": ctx["N"], "trials_family": ctx.get("N_family"),
        "n_eff": ctx["N_eff"], "pbo": ctx["pbo"], "dsr": rb.get("dsr"), "dsr_neff": rb.get("dsr_neff"),
        "pf": rb.get("pf"), "pf_v2": rb.get("pf") if rb.get("fill") == "v2" else None, "pf_live": st.get("pf_live"),
        "haircut": None if rb.get("haircut_ratio") is None else 1 - rb["haircut_ratio"], "wr": rb.get("wr"),
        "pf_fee2": rb.get("pf_fee2"), "pf_delay": rb.get("pf_delay"), "robust": rb.get("verdict"),
        "trades_per_year": rb.get("trades_per_year"), "years": _rules.years_summary(rb.get("step3_years"),
                                                                          few_trades=bool(ctx["header"].get("few_trades"))),
        "walk_forward": wf.get("passed"), "wfe": wf.get("wfe"), "sortino": wf.get("sortino_oos"),
        "t": vault.get("t"), "t_req": vault.get("t_req"), "k": vault.get("k"), "vault_status": vault.get("status"),
        "mc_dd95": mc.get("dd95_r"), "risk_pct": mc.get("risk_pct"),
        "other_market": [{"market": o.get("market"), "pf": o.get("pf"), "related": o.get("related"),
                          "points": bool(o.get("points"))} for o in ctx["other_market"]] or None,
        "year_a_pf": ya.get("pf"), "tp_touch_share": (rb.get("t2") or {}).get("tp_touch_share"),
        "burned": burned or None, "passed": not st["missing"] and not st["failed"], "missing": st["missing"],
        "failed": st["failed"], "config_id": st.get("config_id"),
    }


def main(argv: Iterable[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tester.overfit", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    bp = sub.add_parser("blocks", help="rozdeliť obdobie na bloky pre native_hyperopt --pbo")
    bp.add_argument("timerange")
    bp.add_argument("n", type=int, nargs="?", default=PBO_BLOCKS)
    pp = sub.add_parser("pbo", help="PBO hypotézy z mesačného PnL registra (16 blokov)")
    pp.add_argument("hypothesis")
    pp.add_argument("--blocks", type=int, default=PBO_BLOCKS)
    sp = sub.add_parser("status", help="stav hypotézy len z registra (zapíše udalosť status)")
    sp.add_argument("hypothesis")
    sp.add_argument("--profile", help="profil (cesta k súboru), do ktorého sa zapíše kópia `_robust` pre webapp")
    sp.add_argument("--dry-run", action="store_true", help="nezapisovať do registra ani profilu")
    sc = sp.add_mutually_exclusive_group()
    sc.add_argument("--config", help="odtlačok konfigurácie (config_id); bez neho konfigurácia poslednej udalosti robust")
    sc.add_argument("--all-configs", action="store_true",
                    help="stav každej konfigurácie hypotézy (z udalostí robust a step1), napr. rodina s viacerými profilmi")
    hp = sub.add_parser("haircut", help="Harvey–Liu haircut Sharpe a PF")
    hp.add_argument("--sr", type=float, required=True, help="ročný Sharpe")
    hp.add_argument("--days", type=int, required=True, help="počet denných pozorovaní")
    hp.add_argument("--tests", type=float, required=True, help="N_eff (s ekonomickým dôvodom ½ N_eff)")
    hp.add_argument("--pf", type=float)
    a = ap.parse_args(list(argv) if argv is not None else None)
    if a.cmd == "blocks":
        print(",".join(blocks(a.timerange, a.n)))
        return 0
    if a.cmd == "pbo":
        from .register import attempts

        r = pbo_of_register(attempts(a.hypothesis), a.blocks)
        if r is None:
            print(f"{a.hypothesis}: PBO sa nedá spočítať (menej ako 2 konfigurácie s mesačným PnL alebo málo mesiacov)")
            return 1
        print(f"{a.hypothesis}: PBO {r['pbo']:.3f} ({r['trials']} konfigurácií × {r['blocks']} blokov z {r['months']} mesiacov, "
              f"{r['splits']} delení) — hranica ≤ {GATES['pbo_max']:.2f}: {'prešlo' if r['pbo'] <= GATES['pbo_max'] else 'NEPREŠLO'}")
        return 0
    if a.cmd == "status":
        if a.all_configs:
            from .register import events

            ids = list(dict.fromkeys(r.get("config_id") for r in events(a.hypothesis)
                                     if r.get("event") in ("robust", "step1") and r.get("config_id")))
            if a.profile:
                print("--profile sa s --all-configs nepíše (profil patrí jednej konfigurácii)")
                return 2
        else:
            ids = [a.config]
        st: dict[str, Any] = {}
        s17 = untestable_s17(a.hypothesis)   # SMERNICA §20 bod 5: z lokálnej histórie, do registra nejde
        for cid in ids or [None]:
            st = status_of_register(a.hypothesis, record=not a.dry_run, config=cid)
            print(f"{a.hypothesis}" + (f" [{st['config_id']}]" if a.all_configs or a.config else "")
                  + f": {st['status']} {st['reason']} (N {st['N']}, N_eff {st['N_eff']}, PBO "
                  + ("—" if st["pbo"] is None else f"{st['pbo']:.3f}") + ")")
            for n in st["notes"] + ([s17["note"]] if s17 else []):
                print(f"  {n}")
            if st["missing"]:
                print("  nezmerané: " + ", ".join(st["missing"]))
            if st.get("na"):
                print("  neaplikuje sa: " + ", ".join(st["na"]))
        if a.profile and not a.dry_run:
            from tradebot.core.atomic import read_json, write_json_atomic

            p = Path(a.profile)
            if not p.is_file():
                print(f"  profil {p} nie je súbor - nezapísané")
                return 1
            data = read_json(p, {}) or {}          # čítané tesne pred zápisom
            data["_robust"] = profile_view(a.hypothesis, st)
            write_json_atomic(p, data, indent=1)
            print(f"  zapísané do {p} (_robust = kópia stavu z registra)")
        return 0
    h = haircut_hl(a.sr, a.days, a.tests)
    print(f"SR {a.sr:.3f} pri {a.days} dňoch a {a.tests:g} skúškach -> po haircute {h['sr_haircut']:.3f} "
          f"(haircut {h['haircut'] * 100:.0f} %, p {h.get('p', float('nan')):.2e} -> BHY {h.get('p_bhy', float('nan')):.2e})"
          + (f"; PF {a.pf:.3f} -> {pf_after_haircut(a.pf, h['ratio']):.3f}" if a.pf is not None else ""))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
