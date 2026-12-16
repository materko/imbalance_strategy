"""Dodatočná diagnostika L (bod 6 pokynu zo 16. 12. 2026; mimo preregistrácie) z hotového 15_l_diag.json →
25_L_DEDUP_report.md a 25_l_dedup.json. Nič neprepočítava z dát, len z uložených štatistík:

* duplicitné rady obchodov (kópie `-k17`, `-p16`, `…eur`, … s rovnakými obchodmi) — odtlačok z uložených štatistík;
* BH (FDR 5 %) **po odstránení duplicít, pred korekciou** — počty podľa TF proti pôvodnému BH cez všetkých 830;
* sila testu ρ₁ podľa TF (z = ρ̂₁√n): minimálne zistiteľné ρ₁ pri 80 % a sila pri ρ₁ 0,05 / 0,10 / 0,15.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/25_l_dedup.py
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

HERE = Path(__file__).resolve().parent
TF_ORDER = ("1m", "3m", "5m", "15m", "30m", "1h", "4h")
ALPHA = 0.05


def fingerprint(r: dict[str, Any]) -> tuple:
    """Rovnaké obchody ⇒ rovnaké všetky uložené štatistiky. Trh a TF sú súčasťou (kópia na inom trhu má iné obchody);
    n, ρ₁, ρ₂, ρ₅ PnL aj |PnL|, šikmosť a špicatosť na 9 miest."""
    a, b = r["acf"], r["acf_abs"]
    return (r["market"], r["tf"], r["n"], *(round(a[k], 9) for k in ("1", "2", "5")),
            *(round(b[k], 9) for k in ("1", "2")), round(r.get("skew") or 0.0, 9), round(r.get("kurt") or 0.0, 9))


def pvals(rows: list[dict[str, Any]]) -> np.ndarray:
    z = np.array([r["acf"]["1"] * np.sqrt(r["n"]) for r in rows])
    return 2 * stats.norm.sf(np.abs(z))


def bh(p: np.ndarray, q: float = ALPHA) -> tuple[np.ndarray, float]:
    m = len(p)
    o = np.argsort(p)
    ok = p[o] <= q * np.arange(1, m + 1) / m
    k = int(np.max(np.nonzero(ok)[0]) + 1) if ok.any() else 0
    rej = np.zeros(m, dtype=bool)
    rej[o[:k]] = True
    return rej, (q * k / m if k else q / m)


def power(rho: float, n: float, alpha: float) -> float:
    """Sila obojstranného z-testu ρ̂₁ (SE ≈ 1/√n) pri skutočnom ρ₁."""
    zc = stats.norm.isf(alpha / 2)
    mu = rho * np.sqrt(n)
    return float(stats.norm.sf(zc - mu) + stats.norm.cdf(-zc - mu))


def mde(n: float, alpha: float, pw: float = 0.8) -> float:
    return float((stats.norm.isf(alpha / 2) + stats.norm.isf(1 - pw)) / np.sqrt(n))


def main() -> None:
    d = json.loads((HERE / "15_l_diag.json").read_text(encoding="utf-8"))
    rows = [r for r in d["rows"] if r.get("n") and r.get("acf") and r["acf"].get("1") is not None and r["n"] >= 30]
    groups: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[fingerprint(r)].append(r)
    uniq = [sorted(g, key=lambda r: (len(r["hyp"]), r["hyp"]))[0] for g in groups.values()]
    dup_groups = [g for g in groups.values() if len(g) > 1]
    p_all, p_u = pvals(rows), pvals(uniq)
    rej_all, thr_all = bh(p_all)
    rej_u, thr_u = bh(p_u)
    bonf_u = p_u <= ALPHA / len(uniq)
    # 11 proti 12: odtlačok bez trhu (kópie na inom nástroji s rovnakými obchodmi nevznikajú) a s ním
    pos_all = [r for r, x in zip(rows, rej_all) if x and r["acf"]["1"] > 0]
    k_mkt = len({(r["market"], r["tf"], r["n"], round(r["acf"]["1"], 9)) for r in pos_all})
    k_nomkt = len({(r["tf"], r["n"], round(r["acf"]["1"], 9)) for r in pos_all})
    k_low = len({fingerprint(r) for r in pos_all if r["tf"] in ("1m", "3m", "5m", "15m")})
    k_full = len({fingerprint(r) for r in pos_all})
    out: dict[str, Any] = {"n_rows": len(rows), "n_unique": len(uniq), "dup_groups": len(dup_groups),
                           "dup_extra": len(rows) - len(uniq), "bh_thr_all": thr_all, "bh_thr_unique": thr_u,
                           "pos_all_hyp": len(pos_all), "pos_all_series_fp": k_full, "pos_all_series_key20": k_mkt,
                           "pos_all_series_nomarket": k_nomkt, "pos_all_series_1m_15m": k_low, "tf": {}}
    L: list[str] = []
    w = L.append
    w("# 25 — Diagnostika L: duplicitné rady a sila testu podľa TF (výstup 25_l_dedup.py)")
    w("")
    w("*Dodatočná analýza mimo preregistrácie (bod 6 pokynu zo 16. 12. 2026), len z uložených štatistík "
      "[15_l_diag.json](15_l_diag.json). Test: z = ρ̂₁√n, obojstranne; BH a Bonferroni na FDR/FWER 5 %.*")
    w("")
    w("## 1. Duplicitné rady")
    w("")
    w(f"- analyzovaných hypotéz (n ≥ 30): **{len(rows)}**; rôznych radov obchodov (odtlačok: trh, TF, n, ρ₁, ρ₂, ρ₅, "
      f"ρ₁ a ρ₂ \\|PnL\\|, šikmosť, špicatosť): **{len(uniq)}**")
    w(f"- skupín s kópiami: {len(dup_groups)}, nadbytočných kópií: {len(rows) - len(uniq)}")
    sizes = defaultdict(int)
    for g in dup_groups:
        sizes[len(g)] += 1
    w("- veľkosť skupín: " + ", ".join(f"{k}× {v}" for k, v in sorted(sizes.items())))
    w("")
    w("## 2. Hypotézy s preukázanou kladnou ρ₁: počty radov")
    w("")
    w(f"- BH cez všetkých {len(rows)} (pôvodný postup): **{len(pos_all)} hypotéz**")
    w(f"  - rôznych radov podľa úplného odtlačku: **{k_full}**")
    w(f"  - podľa kľúča reportu 20 (trh, TF, n, ρ₁): {k_mkt}")
    w(f"  - bez trhu v kľúči (TF, n, ρ₁): {k_nomkt}")
    w(f"  - len TF 1m–15m (bez 1h): {k_low}")
    w("")
    w("## 3. BH po odstránení duplicít (pred korekciou) proti pôvodnému")
    w("")
    w(f"Prah p: pôvodný BH {thr_all:.2e} (m = {len(rows)}), po deduplikácii {thr_u:.2e} (m = {len(uniq)}); "
      f"Bonferroni po deduplikácii {ALPHA / len(uniq):.2e}.")
    w("")
    w("| TF | hypotéz | rôznych radov | ρ₁ > 0 BH pôvodne (hypotéz) | ρ₁ > 0 BH po dedup. (radov) | % radov | "
      "ρ₁ < 0 po dedup. | Bonferroni po dedup. (ρ₁ > 0) | medián n radov |")
    w("|---|---|---|---|---|---|---|---|---|")
    for tf in (*TF_ORDER, "spolu"):
        ga = [i for i, r in enumerate(rows) if tf == "spolu" or r["tf"] == tf]
        gu = [i for i, r in enumerate(uniq) if tf == "spolu" or r["tf"] == tf]
        if not ga:
            continue
        pa = sum(rej_all[i] and rows[i]["acf"]["1"] > 0 for i in ga)
        pu = sum(rej_u[i] and uniq[i]["acf"]["1"] > 0 for i in gu)
        nu = sum(rej_u[i] and uniq[i]["acf"]["1"] < 0 for i in gu)
        bu = sum(bonf_u[i] and uniq[i]["acf"]["1"] > 0 for i in gu)
        nmed = float(np.median([uniq[i]["n"] for i in gu]))
        out["tf"][tf] = {"hyp": len(ga), "unique": len(gu), "pos_bh_all": int(pa), "pos_bh_unique": int(pu),
                         "neg_bh_unique": int(nu), "pos_bonf_unique": int(bu), "n_med_unique": nmed}
        w(f"| {'**spolu**' if tf == 'spolu' else tf} | {len(ga)} | {len(gu)} | {pa} | {pu} | "
          f"{100 * pu / len(gu):.1f} | {nu} | {bu} | {nmed:.0f} |".replace(".", ","))
    w("")
    w("## 4. Sila testu podľa TF (rady po deduplikácii)")
    w("")
    w("MDE = najmenšie ρ₁ zistiteľné s pravdepodobnosťou 80 % pri n = medián TF. Sila pri jednotlivom teste "
      "(α 0,05) a pri prahu BH po deduplikácii (konzervatívne, prah sa pri viacerých nálezoch zvyšuje).")
    w("")
    w("| TF | medián n | MDE α 0,05 | MDE prah BH | sila ρ₁ 0,05 (α / BH) | sila ρ₁ 0,10 (α / BH) | sila ρ₁ 0,15 (α / BH) | "
      "radov so silou ≥ 80 % pri ρ₁ 0,10 (BH) |")
    w("|---|---|---|---|---|---|---|---|")
    for tf in TF_ORDER:
        gu = [r for r in uniq if r["tf"] == tf]
        if not gu:
            continue
        n = float(np.median([r["n"] for r in gu]))
        cells = [f"{power(rho, n, ALPHA):.2f} / {power(rho, n, thr_u):.2f}" for rho in (0.05, 0.10, 0.15)]
        good = sum(power(0.10, r["n"], thr_u) >= 0.8 for r in gu)
        out["tf"][tf].update(mde_a=mde(n, ALPHA), mde_bh=mde(n, thr_u),
                             power_bh={str(rho): power(rho, n, thr_u) for rho in (0.05, 0.10, 0.15)},
                             share_power80_rho10=good / len(gu))
        w((f"| {tf} | {n:.0f} | {mde(n, ALPHA):.3f} | {mde(n, thr_u):.3f} | " + " | ".join(cells) +
           f" | {good}/{len(gu)} ({100 * good / len(gu):.0f} %) |").replace(".", ","))
    w("")
    w("## 5. Rady s preukázanou kladnou ρ₁ po deduplikácii")
    w("")
    w("| rad (reprezentant) | kópie | trh | TF | n | ρ₁ | p | BH pôvodne |")
    w("|---|---|---|---|---|---|---|---|")
    fp_all = {fingerprint(r) for r in pos_all}
    for i in np.argsort(p_u):
        r = uniq[i]
        if rej_u[i] and r["acf"]["1"] > 0:
            g = groups[fingerprint(r)]
            w(f"| {r['hyp']} | {', '.join(x['hyp'] for x in g if x is not r) or '—'} | {r['market']} | {r['tf']} | "
              f"{r['n']} | {r['acf']['1']:.3f} | {p_u[i]:.1e} | {'áno' if fingerprint(r) in fp_all else '**nie**'} |")
    w("")
    (HERE / "25_L_DEDUP_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (HERE / "25_l_dedup.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
