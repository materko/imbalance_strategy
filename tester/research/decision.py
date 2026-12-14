"""Research Decision Engine (P14).

- Stav sa počíta z prahov §19.4 smernice (súhlas používateľa 13. 12. 2026).
- Stav nikdy nenahradí schvaľovacie prahy smernice a stratégiu neschváli.
- RESEARCH_CANDIDATE vyžaduje aj stabilitu: roky, plató parametrov, 1,5× náklad, vstup o bar neskôr a koncentráciu.
- Neprejdená kontrola nákladov dá COST_SENSITIVE, iná neprejdená kontrola UNSTABLE_EDGE.
- Kontrola, ktorá sa nedá posúdiť (napríklad menej ako 2 roky), dá INCONCLUSIVE s príznakom `pending_stability`.
- p-hodnota rozhodnutia je väčšia z BHY v experimente a BHY v rodine (`family_id`); pred nákladmi rovnako.
- Bez kontrolnej vzorky s rozdelením (napríklad `circular_shift`) je stav najviac INCONCLUSIVE (audit A2.3).
- Pri rovnakom stave rozhodne plató, potom menšia p-hodnota rozhodnutia, potom väčší priemer (audit A2.8).
- RESEARCH_CANDIDATE vyžaduje reprodukovateľný kód: verzia `+dirty` alebo `unknown` dá INCONCLUSIVE (§17.1).
"""

from __future__ import annotations

import math
from typing import Any

__all__ = ["STATES", "decide", "best", "reproducible", "require_reproducible"]

STATES = ("INVALID_DATA", "INSUFFICIENT_SAMPLE", "NO_EDGE_DETECTED", "UNSTABLE_EDGE", "COST_SENSITIVE",
          "INCONCLUSIVE", "RESEARCH_CANDIDATE")
#: poradie pri výbere stavu experimentu z variantov (vyššie = bližšie ku kandidátovi)
_RANK = {"INVALID_DATA": 0, "INSUFFICIENT_SAMPLE": 1, "NO_EDGE_DETECTED": 2, "INCONCLUSIVE": 3, "COST_SENSITIVE": 4,
         "UNSTABLE_EDGE": 5, "INCONCLUSIVE_PENDING": 6, "RESEARCH_CANDIDATE": 7}
#: kandidát znížený pre nereprodukovateľný kód ostane nad ostatnými stavmi (audit A k §17.1)
_RANK_NOT_REPRODUCIBLE = 6.5
_DIST = ("random", "hour_matched", "vol_matched", "regime_matched", "circular_shift")


def decide(*, quality_error: bool, st: dict[str, Any], p_adj: float | None, gross_p_adj: float | None,
           baselines: dict[str, Any], cfg: dict[str, Any], net_metric: bool,
           stability: dict[str, Any] | None = None) -> dict[str, Any]:
    """Stav jedného variantu (trh × TF × parametre) pri primárnom horizonte."""
    cr = cfg.get("criteria") or {}
    alpha = float(cr.get("alpha", 0.05))
    min_n = float(cr.get("min_n_eff", 30))
    min_effect = float(cfg.get("min_effect") or 0)
    reasons: list[str] = []
    if quality_error:
        return {"state": "INVALID_DATA", "reasons": ["kontrola kvality dát má chybu"]}
    n_eff = float(st.get("n_eff") or 0)
    if st.get("n", 0) < 3 or n_eff < min_n:
        return {"state": "INSUFFICIENT_SAMPLE", "reasons": [f"n_eff {n_eff:.0f} < min_n_eff {min_n:.0f}"]}
    mean = float(st["mean"])
    ci_hi = float(st["ci"][1])
    p = 1.0 if p_adj is None else float(p_adj)
    circ = baselines.get("circular_shift") if isinstance(baselines.get("circular_shift"), dict) else {}
    circ_ok = bool(circ.get("iterations")) and circ.get("p_value", 1.0) < alpha     # brána so zhlukmi (audit C, A2.5)
    if net_metric and gross_p_adj is not None and gross_p_adj < alpha and (mean <= 0 or p >= alpha) and circ_ok:
        return {"state": "COST_SENSITIVE", "reasons": [f"pred nákladmi p_adj {gross_p_adj:.4f}, po nákladoch "
                                                       f"priemer {mean:.4f} a p_adj {p:.4f}"]}
    if p >= alpha:
        if ci_hi < min_effect:
            return {"state": "NO_EDGE_DETECTED", "reasons": [f"p_adj {p:.4f} ≥ {alpha} a horná hranica CI {ci_hi:.4f} "
                                                             f"< min_effect {min_effect}"]}
        req = st.get("required_n")
        if req and n_eff < float(req):
            return {"state": "INSUFFICIENT_SAMPLE", "reasons": [
                f"CI nevylúči min_effect {min_effect} a n_eff {n_eff:.0f} < {float(req):.0f} (sila testu)"]}
        return {"state": "INCONCLUSIVE", "reasons": [f"p_adj {p:.4f} ≥ {alpha}, CI {st['ci'][0]:.4f} až {ci_hi:.4f} "
                                                     f"nevylúči min_effect {min_effect}"]}
    if mean < min_effect:
        return {"state": "NO_EDGE_DETECTED", "reasons": [f"významné, ale priemer {mean:.4f} < min_effect {min_effect}"]}
    if not any(isinstance(baselines.get(m), dict) and baselines[m].get("iterations") for m in _DIST):
        return {"state": "INCONCLUSIVE", "reasons": ["žiadna kontrolná vzorka s rozdelením nie je zmeraná"]}
    weak = [m for m in _DIST if isinstance(baselines.get(m), dict) and baselines[m].get("iterations")
            and baselines[m].get("p_value", 1.0) >= alpha]
    if weak:
        return {"state": "INCONCLUSIVE", "reasons": ["bez výhody oproti kontrolnej vzorke: " + ", ".join(weak)]}
    unc = baselines.get("unconditional") or {}
    if unc.get("excess") is not None and unc["excess"] <= 0:
        return {"state": "INCONCLUSIVE", "reasons": ["bez výhody oproti nepodmienenému správaniu trhu"]}
    trimmed = st.get("mean_without_top1pct")
    if trimmed is not None and trimmed <= 0:
        return {"state": "UNSTABLE_EDGE", "reasons": ["bez 1 % najlepších udalostí je priemer ≤ 0"]}
    if stability is None:
        return {"state": "INCONCLUSIVE", "pending_stability": True,
                "reasons": ["štatistika a kontrolné vzorky prešli; stabilita nie je zmeraná"]}
    names = {"years_ok": "roky", "cost_ok": "náklad × 1,5", "delay_ok": "vstup o bar neskôr", "plateau_ok": "plató",
             "concentration_ok": "bez 5 % najlepších udalostí"}
    failed = [k for k, v in stability.items() if v is False]
    if stability.get("cost_ok") is False:
        return {"state": "COST_SENSITIVE", "reasons": ["výhoda neodolá 1,5× nákladu"], "stability": stability}
    if failed:
        return {"state": "UNSTABLE_EDGE", "reasons": ["neprešla stabilita: " + ", ".join(names[k] for k in failed)],
                "stability": stability}
    unknown = [k for k, v in stability.items() if v is None and k != "plateau_ok"]
    if unknown:
        return {"state": "INCONCLUSIVE", "pending_stability": True, "stability": stability,
                "reasons": ["stabilita sa nedá posúdiť: " + ", ".join(names[k] for k in unknown)]}
    reasons.append("štatistika, kontrolné vzorky a stabilita prešli (prahy §19.4 smernice)")
    return {"state": "RESEARCH_CANDIDATE", "reasons": reasons, "stability": stability}


def reproducible(code: str | None) -> bool:
    """Verzia kódu je commit bez necommitnutých zmien v `registry.CODE_PATHS` (`registry.code_version`)."""
    c = str(code or "")
    return bool(c) and c != "unknown" and not c.endswith("+dirty")


def require_reproducible(rows: list[dict[str, Any]], code: str | None) -> int:
    """Kandidát z nereprodukovateľného kódu klesne na INCONCLUSIVE (§17.1); vráti počet zmenených variantov.

    - Variant dostane `not_reproducible`; `best` ho radí nad UNSTABLE_EDGE aj INCONCLUSIVE so `pending_stability`.
    """
    if reproducible(code):
        return 0
    n = 0
    for r in rows:
        d = r.get("decision") or {}
        if d.get("state") == "RESEARCH_CANDIDATE":
            d["state"] = "INCONCLUSIVE"
            d["not_reproducible"] = True
            d["reasons"] = list(d.get("reasons") or []) + [f"verzia kódu {code or 'neznáma'} nie je reprodukovateľná "
                                                            "(necommitnuté zmeny); kandidát potrebuje čistý commit"]
            n += 1
    return n


def best(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Stav experimentu = najlepší stav variantu (p-hodnoty sú už korigované)."""
    if not rows:
        return {"state": "INSUFFICIENT_SAMPLE", "reasons": ["žiadny variant"]}

    def rank(r):
        d = r["decision"]
        if d["state"] == "INCONCLUSIVE" and d.get("not_reproducible"):
            return _RANK_NOT_REPRODUCIBLE
        return _RANK["INCONCLUSIVE_PENDING"] if d["state"] == "INCONCLUSIVE" and d.get("pending_stability") else _RANK[d["state"]]
    def key(r):
        p = r["decision"].get("p_decision")
        mean = r["decision"].get("mean_primary")
        return (rank(r), bool((r.get("plateau") or {}).get("ok")), -(1.0 if p is None else float(p)),
                -math.inf if mean is None else float(mean))
    top = max(rows, key=key)
    return {**top["decision"], "variant": top.get("variant_key")}
