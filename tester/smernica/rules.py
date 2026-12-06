"""Pravidlá SMERNICE V2 so zápismi §13 a §14 (5. 12. 2026) — čisté funkcie bez dát a bez registra.

- §14: krok 3 (ZAKLAD na L) je len meranie východiska — `step3` a `step3_fail` sú v `INFO`, hypotézu nezastavia;
  `step3_fail` ostáva v `HARD` len pre legacy krok 10.1 (`overfit.LEGACY_REQUIRED`), ktorý sa nemení.

- Modul drží verziu pravidiel, ktorú nesie každý zápis automatu do registra.
- `years_ok` a `years_positive_ok` počítajú roky a obchody na L (§13 bod 5).
- `bhy_t_req` počíta prah t na trezore postupom Benjamini–Hochberg–Yekutieli (§13 bod 2).
- `k_eff` zhlukuje kľúče trezoru podľa mesačného PnL na L (§13 bod 1).
- Modul nečíta súbory a nevolá iné moduly testera, aby ho mohol použiť register, brány aj automat.
"""

from __future__ import annotations

import math
from statistics import NormalDist
from typing import Any, Mapping, Sequence

__all__ = ["RULES_VERSION", "ALPHA", "RHO", "L_TRADES_MEAN_MIN", "L_TRADES_YEAR_MIN", "L_TRADES_YEAR_MIN_FEW", "L_YEARS_POSITIVE",
           "HARD", "INFO", "years_ok", "years_positive_ok", "bhy_t_req", "k_eff", "full_months", "corr"]

#: Verzia pravidiel: mení sa pri každej zmene prahu alebo postupu (nový datovaný zápis smernice).
RULES_VERSION = "V2-16"
#: Jednostranná hladina na trezore (zodpovedá obojstrannému 0,05).
ALPHA = 0.025
#: Hranica korelácie mesačného PnL pre zhluk (N_eff aj k_eff).
RHO = 0.5
#: §13 bod 5 v znení §16 (6. 12. 2026): ≥ 50 obchodov v každom roku L (priemer tým aj ≥ 50), podiel rokov L s PF > 1.
L_TRADES_MEAN_MIN = 50.0
L_TRADES_YEAR_MIN = 50.0
#: §16: dno pri výnimke pod 50 obchodov z hlavičky („## Výnimka“) — rovnaké ako dno ladenia automatu (krok 4).
L_TRADES_YEAR_MIN_FEW = 20.0
L_YEARS_POSITIVE = 2 / 3
#: §13 bod 3: brány, ktorých neprejdenie hypotézu uzavrie (❌); `step3_fail` od §14 len pri legacy kroku 10.1.
HARD = ("walk_forward", "robust", "t2", "step3_fail")
#: §13 bod 3 a §14: brány, ktoré sú len informácia (webapp ich ukazuje, stav nemenia); krok 3 od §14.
INFO = ("dsr", "pbo", "haircut", "haircut_zero", "breakeven", "nulltest", "sortino", "step3", "step3_fail")


def _weight(y: Mapping[str, Any]) -> float:
    return float(y.get("months") or 12) / 12


def years_ok(years: Mapping[str, Mapping[str, Any]] | None, *, mean_min: float = L_TRADES_MEAN_MIN,
             year_min: float = L_TRADES_YEAR_MIN, few_trades: bool = False) -> bool | None:
    """≥ 50 obchodov v každom roku L (§16; priemer tým aj ≥ 50); neúplný rok pomerne. `years` = {rok: {"trades",
    "months"}}; bez rokov None (nezmerané). `few_trades` = výnimka z hlavičky: dno 20 za rok (§16)."""
    if not years:
        return None
    if few_trades:
        mean_min = year_min = L_TRADES_YEAR_MIN_FEW
    span = sum(_weight(y) for y in years.values())
    total = sum(int(y.get("trades") or 0) for y in years.values())
    if span <= 0 or total / span < mean_min:
        return False
    return all(int(y.get("trades") or 0) >= year_min * _weight(y) for y in years.values())


def years_positive_ok(years: Mapping[str, Mapping[str, Any]] | None, share: float = L_YEARS_POSITIVE) -> bool | None:
    """Aspoň ⌈2/3⌉ rokov L s PF > 1 (3 roky → 2, 6 → 4, 11 → 8). Rok bez PF sa ráta ako rok, ktorý neprešiel."""
    if not years:
        return None
    n = len(years)
    need = math.ceil(share * n - 1e-9)
    good = sum(1 for y in years.values() if y.get("pf") is not None and float(y["pf"]) > 1.0)
    return good >= need


def years_summary(years: Mapping[str, Mapping[str, Any]] | None, *, few_trades: bool = False) -> dict[str, Any] | None:
    """Roky L pre prehľad (karta Stratégie): rokov s PF > 1 a koľko treba, priemer obchodov za rok a najmenší rok
    (neúplný rok pomerne), výsledok oboch pravidiel. Bez rokov None."""
    if not years:
        return None
    span = sum(_weight(y) for y in years.values())
    per = [int(y.get("trades") or 0) / _weight(y) for y in years.values() if _weight(y) > 0]
    return {"n": len(years), "positive": sum(1 for y in years.values() if y.get("pf") is not None and float(y["pf"]) > 1.0),
            "need": math.ceil(L_YEARS_POSITIVE * len(years) - 1e-9),
            "mean": round(sum(int(y.get("trades") or 0) for y in years.values()) / span, 1) if span > 0 else None,
            "min_year": round(min(per), 1) if per else None,
            "positive_ok": years_positive_ok(years), "trades_ok": years_ok(years, few_trades=few_trades)}


def bhy_t_req(m: int, others_t: Sequence[float] = (), *, alpha: float = ALPHA) -> dict[str, Any]:
    """Prah t pre hypotézu na trezore s `m` hypotézami (vrátane nej). `others_t` = t iných hypotéz, ktoré trezor
    otvorili a majú výsledok; ostatných m − 1 − len(others_t) má p = 1.

    Step-up BHY zamietne hypotézu s p, keď existuje poradie r, pri ktorom p ≤ α·r/(m·c(m)) a aspoň r − 1 iných
    p je pod tou istou hranicou. Prah = Φ⁻¹(1 − α·r*/(m·c(m))) pre najväčšie také r*."""
    if m < 1:
        raise ValueError("m musí byť aspoň 1")
    nd = NormalDist()
    c = sum(1.0 / i for i in range(1, m + 1))
    ps = sorted(1.0 - nd.cdf(float(t)) for t in others_t)[: m - 1]
    best = 1
    for r in range(m, 0, -1):
        hranica = alpha * r / (m * c)
        if sum(1 for p in ps if p <= hranica) >= r - 1:
            best = r
            break
    hranica = alpha * best / (m * c)
    return {"t_req": nd.inv_cdf(1.0 - hranica), "rank": best, "m": m, "c": c, "p_max": hranica}


def full_months(series: Sequence[Mapping[str, float]]) -> list[str]:
    """Všetky kalendárne mesiace od prvého po posledný mesiac radov (prázdny mesiac = 0)."""
    ms = sorted({m for s in series for m in s})
    if not ms:
        return []
    y, mo = int(ms[0][:4]), int(ms[0][5:7])
    out = []
    while f"{y:04d}-{mo:02d}" <= ms[-1]:
        out.append(f"{y:04d}-{mo:02d}")
        mo += 1
        if mo > 12:
            y, mo = y + 1, 1
    return out


def corr(a: Sequence[float], b: Sequence[float]) -> float:
    n = len(a)
    if n < 3:
        return 0.0
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va <= 0 or vb <= 0:
        return 0.0
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


def k_eff(k: int, keys: Sequence[str], series: Mapping[str, Mapping[str, float] | None], *, rho: float = RHO,
          min_months: int = 6) -> dict[str, Any]:
    """k_eff trezoru (§13 bod 1).

    - `k` = počiatočné k trezoru, `keys` = kľúče, ktoré trezor videli, `series` = mesačný PnL kľúča na L.
    - Kľúče idú podľa abecedy; kľúč sa pridá do prvého zhluku, s ktorého zástupcom má |ρ| > rho.
    - Kľúč bez radu alebo s menej ako `min_months` mesiacmi s obchodom je vlastný zhluk.
    - Jednotky k bez kľúča (štúdie, triedenie) sú vlastné zhluky; podlaha je ⌈k / 50⌉."""
    keys = sorted(set(keys))
    measured = {x: dict(series[x]) for x in keys if series.get(x) and
                sum(1 for v in series[x].values() if v) >= min_months}
    alone = [x for x in keys if x not in measured]
    months = full_months(list(measured.values()))
    clusters: list[list[str]] = []
    reps: list[list[float]] = []
    for x in keys:
        if x not in measured:
            continue
        rad = [measured[x].get(m, 0.0) for m in months]
        for i, rep in enumerate(reps):
            if abs(corr(rad, rep)) > rho:
                clusters[i].append(x)
                break
        else:
            clusters.append([x])
            reps.append(rad)
    units = max(0, int(k) - len(keys))
    raw = len(clusters) + len(alone) + units
    value = max(raw, math.ceil(int(k) / 50)) if k else raw
    return {"k_eff": value, "k": int(k), "clusters": clusters, "alone": alone, "units": units, "rho": rho,
            "months": len(months), "rules": RULES_VERSION}
