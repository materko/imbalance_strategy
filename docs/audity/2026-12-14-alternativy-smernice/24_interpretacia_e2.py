"""Doplnenie výkladu E2 (bod 2 pokynu zo 16. 12. 2026; dodatočná analýza mimo preregistrácie) z hotových
`calibration_work/e2/runs.jsonl` → 24_INTERPRETACIA_E2_report.md a 24_interpretacia_e2.json. Nič nepočíta znova,
len triedi hotové riadky; štatistiku a rozhodnutia krokov berie zo zamrznutého 17_e2_report.py.

Štyri metriky, ktoré sa nesmú zamieňať (každá s vlastným menovateľom):
  M1  falošné schválenie pri nulovej priemernej populačnej výhode v trezore: 🟡 ∧ PF_B ≤ 1
  M2  schválenie, hoci výhoda na konci trezoru zanikla: 🟡 ∧ PF_last3 ≤ 1 (populačný PF posledných 3 mesiacov B);
      pre porovnanie s E2 aj 🟡 ∧ PF_end ≤ 1 (PF_end = populačný PF 12 mesiacov po B = úroveň na konci B pri
      náhlom a lineárnom tvare)
  M3  schválenie so zápornou populačnou výhodou po trezore: 🟡 ∧ PF_post < 1
  M4  stratový realizovaný výsledok po trezore napriek populačnej výhode: realizovaný PF po B < 1 ∧ PF_post > 1

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/24_interpretacia_e2.py
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

OUT = HERE / "24_INTERPRETACIA_E2_report.md"
JS = HERE / "24_interpretacia_e2.json"
VS = ("prod", "k8diag")


def f3(x: float | None) -> str:
    return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.3f}".replace(".", ",")


def stats_of(vals: list[float | None]) -> dict[str, float | None]:
    v = np.array([x for x in vals if x is not None], dtype=float)
    if not len(v):
        return {"n": 0, "med": None, "mean": None, "q25": None, "q75": None}
    return {"n": int(len(v)), "med": float(np.median(v)), "mean": float(v.mean()),
            "q25": float(np.quantile(v, 0.25)), "q75": float(np.quantile(v, 0.75))}


def pooled(rows: list[dict[str, Any]], period: str) -> float | None:
    """Zlúčený populačný PF cez svety: Σ očakávaných výhier / Σ očakávaných strát (nie medián svetov)."""
    w = sum(((r.get("truth_e2") or {}).get(period) or {}).get("win") or 0.0 for r in rows)
    lo = sum(((r.get("truth_e2") or {}).get(period) or {}).get("loss") or 0.0 for r in rows)
    return w / lo if lo > 0 else None


def main() -> None:
    raw, meta = rep.load()
    rows = [r for r in raw if "error" not in r and r.get("part") == "e2"]
    D: dict[tuple[str, float], list[tuple[dict[str, Any], dict[str, Any]]]] = defaultdict(list)
    for r in rows:
        d = rep.decisions(r)
        if d["has"]:
            D[(r["regime"], r["level"])].append((d, r))
    regimes = [n for n, _, _ in rep.e2.REGIMES]
    out: dict[str, Any] = {}
    L: list[str] = []
    w = L.append
    w("# 24 — Doplnenie výkladu E2: štyri metriky schválenia pri degradácii (výstup 24_interpretacia_e2.py)")
    w("")
    w("*Dodatočná analýza mimo preregistrácie (bod 2 pokynu zo 16. 12. 2026), len triedenie hotových riadkov E2. "
      "Intervaly CP 95 % obojstranne; párový rozdiel Newcombe (metóda 10). Výklad v [24_INTERPRETACIA_E2.md]"
      "(24_INTERPRETACIA_E2.md).*")
    w("")
    w("Definície: PF_B = populačný čistý PF kandidáta v priemere B; PF_last3 = populačný PF posledných 3 mesiacov B; "
      "PF_post = populačný PF 12 syntetických mesiacov po B (v E2 nazývaný PF_end); realizovaný = PF skutočne "
      "vygenerovaných obchodov kandidáta v období. Pri náhlom a lineárnom tvare je výhoda po B konštantná, takže "
      "PF_post = okamžitá populačná výhoda na konci B; PF_last3 je priemer posledných 3 mesiacov B (pri lineárnom "
      "poklese mierne nad ňou).")
    w("")

    def block(title: str, items: list[tuple[dict[str, Any], dict[str, Any]]]) -> dict[str, Any]:
        ds = [d for d, _ in items]
        res: dict[str, Any] = {"n": len(ds)}
        defs = {
            "M1": ("PF_B ≤ 1", lambda d: d["pfB"] is not None and d["pfB"] <= 1.0),
            "M2": ("PF_last3 ≤ 1", lambda d: d["pfLast3"] is not None and d["pfLast3"] <= 1.0),
            "M2e": ("PF_post ≤ 1 (E2: PF_end)", lambda d: d["pfEnd"] is not None and d["pfEnd"] <= 1.0),
            "M3": ("PF_post < 1", lambda d: d["pfEnd"] is not None and d["pfEnd"] < 1.0),
            "M3b": ("PF_post ≤ 0,95 (zreteľne záporná)", lambda d: d["pfEnd"] is not None and d["pfEnd"] <= 0.95),
        }
        w(f"### {title}")
        w("")
        w(f"Svetov s kandidátom: {len(ds)}.")
        w("")
        w("| metrika | pravda | svetov s pravdou | P(🟡 \\| pravda) prod | P(🟡 \\| pravda) K8 · diag | "
          "podiel medzi 🟡 prod | podiel medzi 🟡 K8 · diag |")
        w("|---|---|---|---|---|---|---|")
        for key, (lab, fn) in defs.items():
            sub = [d for d in ds if fn(d)]
            row = {"n_truth": len(sub)}
            cells = []
            for v in VS:
                k = int(sum(d[v] for d in sub))
                row[v] = k
                cells.append(rep.ci_s(k, len(sub), d=2))
            for v in VS:
                appr = [d for d in ds if d[v]]
                k = int(sum(fn(d) for d in appr))
                row[v + "_of_appr"] = [k, len(appr)]
                cells.append(rep.ci_s(k, len(appr), d=1))
            res[key] = row
            w(f"| {key} | {lab} | {len(sub)} | " + " | ".join(cells) + " |")
        # M4: realizovaná strata po B pri populačnej výhode
        edge = [d for d in ds if d["pfEnd"] is not None and d["pfEnd"] > 1.0 and d["real"].get("post") is not None]
        k_all = int(sum(d["real"]["post"] < 1.0 for d in edge))
        row = {"n_edge": len(edge), "all": k_all}
        cells = [rep.ci_s(k_all, len(edge), d=1)]
        for v in VS:
            ap = [d for d in edge if d[v]]
            k = int(sum(d["real"]["post"] < 1.0 for d in ap))
            row[v] = [k, len(ap)]
            cells.append(rep.ci_s(k, len(ap), d=1))
        res["M4"] = row
        w("")
        w("| M4: realizovaný PF po B < 1 pri PF_post > 1 | všetky svety | 🟡 prod | 🟡 K8 · diag |")
        w("|---|---|---|---|")
        w("| podiel | " + " | ".join(cells) + " |")
        w("")
        return res

    # ---- linear_inside podrobne
    w("## 1. linear_inside")
    w("")
    li = "linear_inside"
    out[li] = {}
    out[li]["T1.00"] = block("linear_inside, bunka T = 1,00 (primárna bunka H2a)", D[(li, 1.00)])
    items = [x for lvl in rep.e2.LEVELS for x in D[(li, lvl)]]
    out[li]["all"] = block("linear_inside, všetky úrovne T spolu (ako tabuľka H2g v 18_E2.md § 6)", items)
    w("### Podľa úrovne T (K8 · diag; M2e = PF_post ≤ 1)")
    w("")
    w("| T | svetov | 🟡 prod | 🟡 K8 | 🟡 K8 s PF_B ≤ 1 | 🟡 K8 s PF_last3 ≤ 1 | 🟡 K8 s PF_post ≤ 1 | PF_B / PF_last3 / PF_post "
      "kandidáta (medián všetkých) | M4: 🟡 K8 s PF_post > 1 a real. po B < 1 |")
    w("|---|---|---|---|---|---|---|---|---|")
    for lvl in rep.e2.LEVELS:
        ds = [d for d, _ in D[(li, lvl)]]
        ak = [d for d in ds if d["k8diag"]]
        w(f"| {lvl:.2f} | {len(ds)} | {sum(d['prod'] for d in ds)} | {len(ak)} | "
          f"{sum(1 for d in ak if d['pfB'] is not None and d['pfB'] <= 1)} | "
          f"{sum(1 for d in ak if d['pfLast3'] is not None and d['pfLast3'] <= 1)} | "
          f"{sum(1 for d in ak if d['pfEnd'] is not None and d['pfEnd'] <= 1)} | "
          f"{rep.med([d['pfB'] for d in ds])} / {rep.med([d['pfLast3'] for d in ds])} / {rep.med([d['pfEnd'] for d in ds])} | "
          f"{sum(1 for d in ak if (d['pfEnd'] or 0) > 1 and (d['real'].get('post') or 9) < 1)}"
          f"/{sum(1 for d in ak if (d['pfEnd'] or 0) > 1)} |")
    w("")

    # ---- párový rozdiel produkcia − K8 · diag
    w("### Párový rozdiel produkcia − K8 · diag (tie isté svety)")
    w("")
    w("| súbor | n | iba prod | iba K8 | oba | P(prod) − P(K8) (95 % Newcombe) |")
    w("|---|---|---|---|---|---|")
    pair_out = {}
    for lab, src, fn in (
            ("T 1,00, PF_post ≤ 1 (primárny nulový súbor H2a)", D[(li, 1.00)],
             lambda d: d["pfEnd"] is not None and d["pfEnd"] <= 1.0),
            ("T 1,00, PF_last3 ≤ 1", D[(li, 1.00)], lambda d: d["pfLast3"] is not None and d["pfLast3"] <= 1.0),
            ("všetky T, PF_post ≤ 1", items, lambda d: d["pfEnd"] is not None and d["pfEnd"] <= 1.0),
            ("T 1,50 (bez straty na konci: sila)", D[(li, 1.50)], lambda d: True)):
        sub = [d for d, _ in src if fn(d)]
        a, b = rep.arr(sub, "prod"), rep.arr(sub, "k8diag")
        dd, lo, hi = rep.paired(a, b)
        pair_out[lab] = {"n": len(sub), "only_prod": int((a & ~b).sum()), "only_k8": int((~a & b).sum()),
                         "both": int((a & b).sum()), "d": dd, "lo": lo, "hi": hi}
        w(f"| {lab} | {len(sub)} | {int((a & ~b).sum())} | {int((~a & b).sum())} | {int((a & b).sum())} | "
          f"{rep.pct(dd, 2)} b. b. ({rep.pct(lo, 2)} až {rep.pct(hi, 2)}) |")
    out[li]["paired"] = pair_out
    w("")

    # ---- PF 1,55 / 1,28 / 0,93: populačné alebo realizované, agregácia, skreslenie výberom
    w("## 2. Pôvod čísel 1,55 / 1,28 / 0,93 a skreslenie výberom")
    w("")
    w("Súbor: linear_inside, všetky T spolu, 🟡 K8 · diag a PF_post ≤ 1 (201 svetov v 18_E2.md § 6). B1 = prvá polovica "
      "B, B2 = druhá polovica B, po B = 12 syntetických mesiacov. Realizovaný PF je PF obchodov jedného sveta v období; "
      "agregácia cez svety je **medián** (aj priemer a kvartily). Populačný je pravda kandidáta toho istého sveta; "
      "uvedený aj zlúčený (Σ výhier / Σ strát cez svety).")
    w("")
    sel = [(d, r) for d, r in items if d["k8diag"] and d["pfEnd"] is not None and d["pfEnd"] <= 1.0]
    ctl = [(d, r) for d, r in items if not d["k8diag"] and d["pfEnd"] is not None and d["pfEnd"] <= 1.0]
    w("| súbor | n | obdobie | realizovaný medián (q25–q75) | realizovaný priemer | populačný medián | "
      "populačný zlúčený | realizovaný − populačný (medián rozdielov) |")
    w("|---|---|---|---|---|---|---|---|")
    sb: dict[str, Any] = {}
    for lab, src in (("🟡 K8 · diag, PF_post ≤ 1", sel), ("❌ K8 · diag, PF_post ≤ 1 (kontrola)", ctl)):
        for per, pk in (("B1", "pfB1"), ("B2", "pfB2"), ("post", "pfEnd")):
            real = [d["real"].get(per) for d, _ in src]
            pop = [d[pk] for d, _ in src]
            diff = [a - b for a, b in zip(real, pop) if a is not None and b is not None]
            s, p, df = stats_of(real), stats_of(pop), stats_of(diff)
            sb[f"{lab}|{per}"] = {"real": s, "pop": p, "diff": df, "pooled_pop": pooled([r for _, r in src], per)}
            w(f"| {lab} | {len(src)} | {per} | {f3(s['med'])} ({f3(s['q25'])}–{f3(s['q75'])}) | {f3(s['mean'])} | "
              f"{f3(p['med'])} | {f3(pooled([r for _, r in src], per))} | {f3(df['med'])} |")
    out[li]["selection"] = sb
    w("")

    # ---- prehľad všetkých režimov (T 1,00)
    w("## 3. Všetky režimy, bunka T = 1,00 (K8 · diag / produkcia)")
    w("")
    w("| režim | svetov | M1: P(🟡 \\| PF_B ≤ 1) | M2: P(🟡 \\| PF_last3 ≤ 1) | M3: P(🟡 \\| PF_post < 1) | "
      "M4: P(real. po B < 1 \\| PF_post > 1, 🟡 K8) |")
    w("|---|---|---|---|---|---|")
    allreg = {}
    for name in regimes:
        ds = [d for d, _ in D[(name, 1.00)]]

        def rate(fn, v):
            sub = [d for d in ds if fn(d)]
            return int(sum(d[v] for d in sub)), len(sub)

        m1 = [rate(lambda d: d["pfB"] is not None and d["pfB"] <= 1, v) for v in ("k8diag", "prod")]
        m2 = [rate(lambda d: d["pfLast3"] is not None and d["pfLast3"] <= 1, v) for v in ("k8diag", "prod")]
        m3 = [rate(lambda d: d["pfEnd"] is not None and d["pfEnd"] < 1, v) for v in ("k8diag", "prod")]
        e = [d for d in ds if d["k8diag"] and d["pfEnd"] is not None and d["pfEnd"] > 1 and d["real"].get("post")]
        k4 = sum(d["real"]["post"] < 1 for d in e)
        allreg[name] = {"M1": m1, "M2": m2, "M3": m3, "M4_k8": [k4, len(e)]}
        f = lambda m: f"{m[0][0]}/{m[0][1]} ({rep.pct(m[0][0] / m[0][1] if m[0][1] else None, 1)}) / {m[1][0]}"  # noqa: E731
        w(f"| {name} | {len(ds)} | {f(m1)} | {f(m2)} | {f(m3)} | {k4}/{len(e)} |")
    out["T1_all_regimes"] = allreg
    w("")
    w(f"*Beh E2: izolácia {meta.get('isolation_ok')}, riadkov {len(rows)}.*")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    JS.write_text(json.dumps(out, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
