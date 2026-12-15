"""Tabuľky E2 a E2-AC (metodika 16_METODIKA_E2.md) z `calibration_work/e2/runs.jsonl` → 17_E2_report.md
a 17_E2_cells.json.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py
"""

from __future__ import annotations

import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tester.calibration import e2  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

WORK = Path(CALIBRATION_WORK) / "e2"            # rešpektuje TRADEBOT_CALIBRATION_WORK (beh z worktree)
OUT = Path(__file__).with_name("17_E2_report.md")
CELLS = Path(__file__).with_name("17_E2_cells.json")
LIMIT = 0.01                     # bezpečnostný limit FP
DELTA = 0.005                    # prakticky významná hranica prínosu WF (0,5 b. b.)
N_IND, N_SIM = 368, 586          # nulových svetov na „< 1 %“ pri 0 FP: individuálne, simultánne cez 9
CONFIRM_K, CONFIRM_N = 307, 625  # 🟡 K8 · diag r150 v potvrdení
TOL_CONFIRM = 0.05
Z = 1.959964
#: režimy, kde FP_end krokmi (L, B) principiálne nezistiteľné (pokles až v B alebo lineárny) — citlivosť bez nich
Z7 = float(stats.norm.ppf(1 - 0.05 / 14))     # E2-AC: 7 scenárov × 2 prahy, obojstranne
LATE = ("sudden_inside", "linear_wf", "linear_trans", "linear_inside")
VARIANTS = ("prod", "k8diag", "nowf", "novault", "nok4")
VNAME = {"prod": "produkcia", "k8diag": "K8 · diag", "nowf": "bez WF", "novault": "bez trezoru",
         "nok4": "bez zamietnutia kroku 4"}
T_THR = (1.645, 1.96, 2.326, 2.576, 3.09)
#: primárna pravda ochrany režimu (16_METODIKA_E2.md § 5, H2a): priemer v B, alebo stav na konci B tam, kde sa
#: priemer v B od konca líši (pokles vnútri B alebo lineárny)
PRIMARY = {"sudden_wf": "pfB", "sudden_trans": "pfB", "regime_trans": "pfB", "gap_trans": "pfB", "cost_trans": "pfB",
           "sudden_inside": "pfEnd", "linear_wf": "pfEnd", "linear_trans": "pfEnd", "linear_inside": "pfEnd"}
TNAME = {"pfB": "PF_B", "pfEnd": "PF_end"}
EDGE = 1.10                      # skutočná výhoda: PF_B aj PF_end ≥ 1,10


# ------------------------------------------------------------------------------------------------ štatistika
def cp(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    if n == 0:
        return math.nan, math.nan
    lo = 0.0 if k == 0 else float(stats.beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(stats.beta.ppf(1 - alpha / 2, k + 1, n - k))
    return lo, hi


def wilson(p: float, n: int, z: float = Z) -> tuple[float, float]:
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def paired(a: np.ndarray, b: np.ndarray, z: float = Z) -> tuple[float, float, float]:
    """P(a) − P(b) na tých istých svetoch, Newcombe metóda 10."""
    n = len(a)
    if n == 0:
        return math.nan, math.nan, math.nan
    p1, p2 = float(a.mean()), float(b.mean())
    l1, u1 = wilson(p1, n, z)
    l2, u2 = wilson(p2, n, z)
    n11, n00 = float(np.sum(a & b)), float(np.sum(~a & ~b))
    n10, n01 = float(np.sum(a & ~b)), float(np.sum(~a & b))
    den = math.sqrt(max((n11 + n10) * (n01 + n00) * (n11 + n01) * (n10 + n00), 0.0))
    phi = (n11 * n00 - n10 * n01) / den if den > 0 else 0.0
    d = p1 - p2
    lo = d - math.sqrt(max((p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2, 0))
    hi = d + math.sqrt(max((u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2, 0))
    return d, lo, hi


def nested(a: np.ndarray, b: np.ndarray, alpha: float = 0.05) -> tuple[float, float, float]:
    """P(a) − P(b), keď b ⊆ a (súhlasné páry nesú nulovú informáciu): D = počet (a ∧ ¬b) / n s presným CP
    intervalom. Pri b ⊄ a (nemá nastať) sa vráti Newcombov párový interval."""
    n = len(a)
    if n == 0:
        return math.nan, math.nan, math.nan
    if np.any(b & ~a):
        return paired(a, b, float(stats.norm.ppf(1 - alpha / 2)))
    k = int(np.sum(a & ~b))
    lo, hi = cp(k, n, alpha)
    return k / n, lo, hi


def indep(k1: int, n1: int, k2: int, n2: int, z: float = Z) -> tuple[float, float, float]:
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(p1, n1, z)
    l2, u2 = wilson(p2, n2, z)
    d = p1 - p2
    return d, d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)


def pct(x: float | None, d: int = 1) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{d}f}".replace(".", ",")


def ci_s(k: int, n: int, alpha: float = 0.05, d: int = 1) -> str:
    if not n:
        return "—"
    lo, hi = cp(k, n, alpha)
    return f"{k}/{n} = {pct(k / n, d)} ({pct(lo, d)}–{pct(hi, d)})"


def mcse(k: int, n: int) -> str:
    if not n:
        return "—"
    p = k / n
    return pct(math.sqrt(p * (1 - p) / n), 2) if k else "—"


def verdict(k: int, n: int, *, alpha: float = 0.05, need: int = N_IND) -> str:
    """Tri stavy H2a / H2b-A (podiel FP proti limitu 1 %) s pravidlom nedostatočnej vzorky."""
    if n == 0:
        return "bez nulových svetov"
    lo, hi = cp(k, n, alpha)
    if lo > LIMIT:
        return "**preukázane prekročené**"
    if hi < LIMIT:
        return "splnené"
    if n < need and k == 0:
        return "orientačné (málo nulových svetov)"
    return "nerozhodnuté"


def wf_gain(d: float, lo: float, hi: float) -> str:
    if math.isnan(d):
        return "—"
    if lo > DELTA:
        return "WF pridáva ochranu, prakticky významne"
    if lo > 0 and hi < DELTA:
        return "WF pridáva ochranu, ale pod δ (prakticky zanedbateľne)"
    if lo > 0:
        return "WF pridáva ochranu (praktická významnosť nerozhodnutá)"
    if hi < DELTA:
        return "prínos zanedbateľný (rovnocennosť pri δ 0,5 b. b.)"
    return "nerozhodnuté"


# ------------------------------------------------------------------------------------------------ dáta
def load() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Riadky (posledný riadok na kľúč úlohy) a súhrn všetkých koncových meta záznamov (pri pokračovaní behu)."""
    by_key: dict[str, dict[str, Any]] = {}
    n_lines = 0
    for line in (WORK / "runs.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        n_lines += 1
        by_key[r.get("key")] = r
    ends = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(WORK.glob("meta-*-end.json"))]
    starts = [p for p in WORK.glob("meta-*.json") if not p.name.endswith("-end.json")]
    codes = {m.get("code_before") for m in ends} | {m.get("code_after") for m in ends}
    meta = {"segments": len(ends), "isolation_ok": bool(ends) and len(starts) == len(ends)
            and all(m.get("isolation_ok") for m in ends),
            "interrupted_last": ends[-1].get("interrupted") if ends else None,
            "seconds": sum(m.get("seconds") or 0 for m in ends), "codes": sorted(c for c in codes if c),
            "lines": n_lines}
    rows = list(by_key.values())
    meta["rows_code_ok"] = len(meta["codes"]) == 1 and all(r.get("code") == meta["codes"][0] for r in rows)
    return rows, meta


def decisions(r: dict[str, Any]) -> dict[str, Any]:
    st = r.get("steps") or {}
    k4 = bool((st.get("k4") or {}).get("passed"))
    has = bool((st.get("k4") or {}).get("params"))
    k5 = bool(((st.get("k5") or {}).get("prod") or {}).get("passed"))
    k6 = st.get("k6") or {}
    k6p = bool((k6.get("prod") or {}).get("hard"))
    k6k = bool((k6.get("K8") or {}).get("diag"))
    k9 = bool((st.get("k9") or {}).get("passed"))
    k8 = bool((st.get("k8") or {}).get("passed"))
    tr = r.get("truth_e2") or {}
    return {
        "has": has, "k4": k4, "k5": k5, "k6p": k6p, "k6k": k6k, "k9": k9, "k8": k8,
        "prod": k4 and k5 and k6p and k9 and k8, "k8diag": k4 and k5 and k6k and k9 and k8,
        "nowf": k4 and k5 and k9 and k8, "novault": k4 and k5 and k6p and k9, "nok4": has and k5 and k6p and k9 and k8,
        "pfB": (tr.get("B") or {}).get("pf"), "pfEnd": (tr.get("post") or {}).get("pf"),
        "pfL": (tr.get("L") or {}).get("pf"), "pfWF": (tr.get("WF") or {}).get("pf"),
        "pfPre": (tr.get("L_pre") or {}).get("pf"), "pfB1": (tr.get("B1") or {}).get("pf"),
        "pfB2": (tr.get("B2") or {}).get("pf"), "pfLast3": (tr.get("B_last3") or {}).get("pf"),
        "optB": (tr.get("opt_B") or {}).get("pf"), "optPost": (tr.get("opt_post") or {}).get("pf"),
        "real": {k: (v or {}).get("pf") for k, v in (r.get("realized") or {}).items()},
        "vault": r.get("vault") or {},
        "edge": all(x is not None and x >= EDGE for x in ((tr.get("B") or {}).get("pf"), (tr.get("post") or {}).get("pf"))),
    }


def arr(ds: list[dict[str, Any]], key: str) -> np.ndarray:
    return np.array([bool(d[key]) for d in ds], dtype=bool)


def med(vals: list[float | None]) -> str:
    v = [x for x in vals if x is not None]
    return f"{float(np.median(v)):.3f}".replace(".", ",") if v else "—"


# ------------------------------------------------------------------------------------------------ report
def main() -> None:
    rows, meta = load()
    plan = e2.plan()
    plan_keys = {j["key"] for j in plan}
    extra = [r for r in rows if r.get("key") not in plan_keys]
    rows = [r for r in rows if r.get("key") in plan_keys]
    inputs_ok = len({json.dumps(r.get("inputs"), sort_keys=True) for r in rows}) <= 1
    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    L: list[str] = []
    w = L.append
    w("# 17 — E2 a E2-AC: tabuľky (výstup skriptu 17_e2_report.py)")
    w("")
    w("*Generované zo `calibration_work/e2/runs.jsonl`; výklad v [18_E2.md](18_E2.md). Podiely sú v %, intervaly "
      "Clopper–Pearson 95 %; párové rozdiely vnorených variantov (WF, krok 4) presný CP z nesúhlasných párov, nezávislé "
      "rozdiely Newcombe 95 % (simultánne s 0,05/9 alebo 0,05/7, kde je uvedené).*")
    w("")
    w("## Beh")
    w("")
    missing = [j for j in plan if j["key"] not in {r.get("key") for r in rows}]
    max_err = len(plan) // 1000                 # trvalé chyby ≤ 0,1 % plánu (16_METODIKA_E2.md § 8)
    run_ok = bool(meta.get("isolation_ok")) and not meta.get("interrupted_last") and \
        len(missing) + len(errs) <= max_err and bool(meta.get("rows_code_ok")) and inputs_ok and not extra
    w(f"- plán {len(plan)} úloh; riadkov v súbore {meta.get('lines')}, unikátnych {len(rows)}, trvalých chýb {len(errs)}, "
      f"chýbajúcich {len(missing)} (spolu povolené ≤ {max_err}), mimo plánu {len(extra)}, jedny vstupy {inputs_ok}; úsekov behu {meta.get('segments')}, izolácia {meta.get('isolation_ok')}, posledný úsek "
      f"prerušený {meta.get('interrupted_last')}, jeden odtlačok kódu vo všetkých riadkoch {meta.get('rows_code_ok')}, "
      f"čas {meta.get('seconds', 0) / 3600:.1f} h → {'úplný a izolovaný' if run_ok else '**NEÚPLNÝ alebo NEIZOLOVANÝ**'}")
    for j in missing[:40]:
        w(f"  - chýba: {j['regime']} T {j['level']:.2f} seed {j['seed']}")
    for r in errs[:40]:
        w(f"  - trvalá chyba: {r.get('key', '')[:120]} — {str(r.get('error'))[:160]}")
    if len(missing) + len(errs) > 80:
        w(f"  - … spolu {len(missing)} chýbajúcich a {len(errs)} chybových (zoznam skrátený)")
    w("")
    D: dict[str, list[dict[str, Any]]] = defaultdict(list)       # (režim) -> rozhodnutia
    C: dict[tuple[str, float], list[dict[str, Any]]] = defaultdict(list)
    for r in ok:
        d = decisions(r)
        d.update(regime=r["regime"], level=r["level"], part=r["part"], seed=r["seed"])
        D[r["regime"]].append(d)
        C[(r["regime"], r["level"])].append(d)
    E2R = [n for n, _, _ in e2.REGIMES]
    ACR = [n for n, *_ in e2.AC_SCENARIOS]
    cells_out: dict[str, Any] = {}

    # ---- platnosť
    w("## 1. Platnosť")
    w("")
    ref = [d for n in E2R if n != "gap_trans" for d in C[(n, 1.50)]]
    k = int(arr(ref, "k8diag").sum())
    dd, lo, hi = indep(k, len(ref), CONFIRM_K, CONFIRM_N) if ref else (math.nan,) * 3
    valid1 = bool(ref) and abs(dd) <= TOL_CONFIRM
    w(f"- **Zhoda s potvrdením:** 🟡 K8 · diag v bunkách T 1,50 bez degradácie {ci_s(k, len(ref))}; potvrdenie "
      f"{ci_s(CONFIRM_K, CONFIRM_N)}; d = {pct(dd)} b. b. ({pct(lo)} až {pct(hi)}) → "
      f"{'**platné**' if valid1 else '**NEPLATNÉ**'} (|d| ≤ 5 b. b.)")
    w(f"  - produkcia v tých istých bunkách: {ci_s(int(arr(ref, 'prod').sum()), len(ref))}")
    ver_p = WORK / "verify.json"
    valid2 = None
    if ver_p.exists():
        ver = json.loads(ver_p.read_text(encoding="utf-8"))
        bad = e2.verify_problems(ver)
        valid2 = not bad
        w(f"- **Overenie cieľových úrovní** (40 nezávislých svetov): {'v tolerancii 0,02' if valid2 else 'MIMO: ' + '; '.join(bad[:12])}")
    else:
        w("- **Overenie cieľových úrovní:** chýba `verify.json` → NEPLATNÉ")
        valid2 = False
    w(f"- **E2 je {'platný' if valid1 and valid2 and run_ok else 'NEPLATNÝ'}.**")
    w("")

    # ---- H2a (primárne: hraničná nula T = 1,00, primárna pravda režimu; zlúčené cez T len ako sumár)
    def nulls(name: str, truth: str, lvl: float | None = 1.00) -> list[dict[str, Any]]:
        src = C[(name, lvl)] if lvl is not None else D[name]
        return [d for d in src if d[truth] is not None and d[truth] <= 1.0]

    w("## 2. H2a — ochrana (primárne: bunka T = 1,00, primárna pravda režimu)")
    w("")
    w("Primárna pravda: PF_B pri sudden_wf, sudden_trans, regime, gap, cost; PF_end pri sudden_inside a lineárnych. "
      "Individuálne tvrdenie na 95 %, simultánne cez 9 režimov na 0,05/9 (pri 0 FP potrebuje ≥ 586 nulových svetov, "
      "bunka má najviac 400 → simultánne tvrdenie je vopred len orientačné).")
    w("")
    w("| režim | pravda | nulových (T 1,00) | produkcia | MCSE | individuálne / simultánne | K8 · diag | MCSE | "
      "individuálne / simultánne | sumár: všetky T (prod / K8) |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for name in E2R:
        tr = PRIMARY[name]
        nul = nulls(name, tr)
        n = len(nul)
        kp, kk = int(arr(nul, "prod").sum()) if nul else 0, int(arr(nul, "k8diag").sum()) if nul else 0
        alln = nulls(name, tr, None)
        w(f"| {name} | {TNAME[tr]} | {n} | {ci_s(kp, n, d=2)} | {mcse(kp, n)} | {verdict(kp, n)} / "
          f"{verdict(kp, n, alpha=0.05 / 9, need=N_SIM)} | {ci_s(kk, n, d=2)} | {mcse(kk, n)} | {verdict(kk, n)} / "
          f"{verdict(kk, n, alpha=0.05 / 9, need=N_SIM)} | {int(arr(alln, 'prod').sum()) if alln else 0} / "
          f"{int(arr(alln, 'k8diag').sum()) if alln else 0} z {len(alln)} |")
        cells_out.setdefault("h2a", {})[name] = {"truth": tr, "n": n, "prod": kp, "k8diag": kk, "all_n": len(alln)}
    rb = nulls("regime_trans", "pfB") + nulls("regime_trans", "pfB", 0.95)
    w(f"| regime_trans, citlivosť: T 1,00 + 0,95 | PF_B | {len(rb)} | {ci_s(int(arr(rb, 'prod').sum()), len(rb), d=2)} | | "
      f"{verdict(int(arr(rb, 'prod').sum()), len(rb))} (orientačne) | {ci_s(int(arr(rb, 'k8diag').sum()), len(rb), d=2)} | | "
      f"{verdict(int(arr(rb, 'k8diag').sum()), len(rb))} (orientačne) | |")
    w("")
    w("Pri T ≤ 1,00 je gap_trans replikáciou sudden_trans na nezávislých seedoch. Pri sudden_inside a lineárnych "
      "režimoch je FP_end krokmi, ktoré čítajú len L a B, principiálne nezistiteľné (výhoda sa stratí až v B alebo "
      "postupne) — ich FP_end meria, čo smernica pri neskorej strate výhody prepustí, nie chybu kroku.")
    w("")
    w("### Sekundárna pravda a ochranné bunky jednotlivo (orientačne)")
    w("")
    w("| režim | T | nulových PF_B | FP_B prod / K8 | nulových PF_end | FP_end prod / K8 | FP bez trezoru (primárna pravda) |")
    w("|---|---|---|---|---|---|---|")
    for name in E2R:
        for lvl in e2.PROTECT_LEVELS:
            nb, ne = nulls(name, "pfB", lvl), nulls(name, "pfEnd", lvl)
            npr = nulls(name, PRIMARY[name], lvl)
            w(f"| {name} | {lvl:.2f} | {len(nb)} | {int(arr(nb, 'prod').sum()) if nb else 0} / "
              f"{int(arr(nb, 'k8diag').sum()) if nb else 0} | {len(ne)} | {int(arr(ne, 'prod').sum()) if ne else 0} / "
              f"{int(arr(ne, 'k8diag').sum()) if ne else 0} | {ci_s(int(arr(npr, 'novault').sum()), len(npr), d=2)} |")
    w("")

    # ---- H2b (ten istý primárny nulový súbor)
    w("## 3. H2b — ochranný prínos WF (primárne: bunka T = 1,00, primárna pravda režimu)")
    w("")
    w("**Otázka A** (bez WF spĺňa limit 1 %?) a **otázka B** (D = P(FP | bez WF) − P(FP | s WF), párovo; δ = 0,5 b. b.). "
      "Variant s WF je podmnožinou variantu bez WF, preto D = (WF zabránil) / n s presným CP intervalom. Rozhoduje "
      "individuálny 95 % interval; simultánny (0,05/9) sa uvádza. Pri ≤ 400 svetoch je rovnocennosť jednotlivého režimu "
      "vopred nedosiahnuteľná (pri 0 zabránených treba ≥ 736 svetov); o rovnocennosti rozhoduje agregát hraničných buniek.")
    w("")
    w("| režim | nulových | FP bez WF | A: individuálne / simultánne | WF zabránil (prod / K8) | D prod (95 %) | "
      "D prod simult. | B (prod) | D K8 · diag (95 %) | D K8 simult. | B (K8) |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    for name in E2R:
        nul = nulls(name, PRIMARY[name])
        n = len(nul)
        if not n:
            w(f"| {name} | 0 | — | — | — | — | — | — | — | — | — |")
            continue
        a_nowf = arr(nul, "nowf")
        kk = int(a_nowf.sum())
        prev_p = int(np.sum(a_nowf & ~arr(nul, "prod")))
        prev_k = int(np.sum(a_nowf & ~arr(nul, "k8diag")))
        dp, dps = nested(a_nowf, arr(nul, "prod")), nested(a_nowf, arr(nul, "prod"), 0.05 / 9)
        dk, dks = nested(a_nowf, arr(nul, "k8diag")), nested(a_nowf, arr(nul, "k8diag"), 0.05 / 9)
        w(f"| {name} | {n} | {ci_s(kk, n, d=2)} | {verdict(kk, n)} / {verdict(kk, n, alpha=0.05 / 9, need=N_SIM)} | "
          f"{prev_p} / {prev_k} | {pct(dp[0], 2)} ({pct(dp[1], 2)} až {pct(dp[2], 2)}) | {pct(dps[1], 2)} až "
          f"{pct(dps[2], 2)} | {wf_gain(*dp)} | {pct(dk[0], 2)} ({pct(dk[1], 2)} až {pct(dk[2], 2)}) | "
          f"{pct(dks[1], 2)} až {pct(dks[2], 2)} | {wf_gain(*dk)} |")
    w("")
    w("### Agregát hraničných buniek (rozhoduje len o rovnocennosti WF; otázka A len sumár)")
    w("")
    w("Bez gap_trans (pri T 1,00 replika sudden_trans). Celková rovnocennosť alebo „pod δ“ len ak horná hranica "
      "agregátu < δ **a zároveň** žiadny režim nemá D̂ ≥ δ ani dolnú hranicu > δ; inak „heterogénne“. Ak je FP bez WF "
      "samo pod δ, rovnocennosť je daná stropom (trezor FP už blokuje), nie meraním prínosu WF.")
    w("")
    w("| agregát | nulových | FP bez WF (sumár) | WF zabránil (prod / K8) | D prod (95 %) | rozhodnutie (prod) | "
      "D K8 · diag (95 %) | rozhodnutie (K8) |")
    w("|---|---|---|---|---|---|---|---|")

    def agg_verdict(names: list[str], var: str) -> tuple[tuple[float, float, float], str]:
        ds = [d for n_ in names for d in nulls(n_, PRIMARY[n_])]
        a_ = arr(ds, "nowf")
        res = nested(a_, arr(ds, var))
        bad = False
        for n_ in names:
            nn = nulls(n_, PRIMARY[n_])
            if nn:
                r_ = nested(arr(nn, "nowf"), arr(nn, var))
                bad |= r_[0] >= DELTA or r_[1] > DELTA
        if math.isnan(res[0]):
            return res, "—"
        if bad:
            return res, "heterogénne (niektorý režim má D̂ ≥ δ alebo dolnú hranicu > δ)"
        txt = wf_gain(*res)
        if res[2] < DELTA and a_.mean() < DELTA:
            txt += "; daná stropom (FP bez WF < δ)"
        return res, txt

    for label, names in (("všetky režimy okrem gap", [n_ for n_ in E2R if n_ != "gap_trans"]),
                         ("citlivosť: bez sudden_inside a lineárnych",
                          [n_ for n_ in E2R if n_ != "gap_trans" and n_ not in LATE])):
        ds = [d for n_ in names for d in nulls(n_, PRIMARY[n_])]
        if not ds:
            continue
        a_ = arr(ds, "nowf")
        (dp, vp), (dk, vk) = agg_verdict(names, "prod"), agg_verdict(names, "k8diag")
        w(f"| {label} | {len(ds)} | {ci_s(int(a_.sum()), len(ds), d=2)} | {int(np.sum(a_ & ~arr(ds, 'prod')))} / "
          f"{int(np.sum(a_ & ~arr(ds, 'k8diag')))} | {pct(dp[0], 2)} ({pct(dp[1], 2)} až {pct(dp[2], 2)}) | **{vp}** | "
          f"{pct(dk[0], 2)} ({pct(dk[1], 2)} až {pct(dk[2], 2)}) | **{vk}** |")
    w("")
    w("### Sumár cez všetky úrovne T (len opis; zriedenie hraničnej nuly, nerozhoduje)")
    w("")
    w("| režim | nulových (všetky T) | FP bez WF | FP prod | FP K8 · diag | WF zabránil (prod / K8) |")
    w("|---|---|---|---|---|---|")
    for name in E2R:
        nul = nulls(name, PRIMARY[name], None)
        if not nul:
            continue
        a = arr(nul, "nowf")
        w(f"| {name} | {len(nul)} | {int(a.sum())} | {int(arr(nul, 'prod').sum())} | {int(arr(nul, 'k8diag').sum())} | "
          f"{int(np.sum(a & ~arr(nul, 'prod')))} / {int(np.sum(a & ~arr(nul, 'k8diag')))} |")
    w("")
    w("### Skutočné výhody (PF_B aj PF_end ≥ 1,10), ktoré WF zamietol")
    w("")
    w("| režim | svetov so skutočnou výhodou | 🟡 bez WF | z nich WF prod zamietol | z nich K8 · diag zamietol | "
      "rozdiel sily bez WF − prod (95 %) | bez WF − K8 · diag (95 %) |")
    w("|---|---|---|---|---|---|---|")
    for name in E2R:
        pw = [d for d in D[name] if d["edge"]]
        if not pw:
            continue
        a = arr(pw, "nowf")
        dp, dk = nested(a, arr(pw, "prod")), nested(a, arr(pw, "k8diag"))
        w(f"| {name} | {len(pw)} | {int(a.sum())} | {int(np.sum(a & ~arr(pw, 'prod')))} | "
          f"{int(np.sum(a & ~arr(pw, 'k8diag')))} | {pct(dp[0])} ({pct(dp[1])} až {pct(dp[2])}) | "
          f"{pct(dk[0])} ({pct(dk[1])} až {pct(dk[2])}) |")
    w("")

    # ---- H2c mapa sily (pravda, rozhodnutia variantov, lieviky, sila a falošné zamietnutia)
    w("## 4. H2c — bunky: pravda kandidáta (mediány populačného PF) a realizovaný PF")
    w("")
    w("| režim | T | n | pred degr. | L | WF | B | B1 | B2 | posl. 3 m B | po B (PF_end) | optimum B / po B | "
      "realiz. L / WF OOS / B / po B |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for name in E2R:
        for lvl in e2.LEVELS:
            ds = [d for d in C[(name, lvl)] if d["has"]]
            if not ds:
                continue
            w(f"| {name} | {lvl:.2f} | {len(ds)} | {med([d['pfPre'] for d in ds])} | {med([d['pfL'] for d in ds])} | "
              f"{med([d['pfWF'] for d in ds])} | {med([d['pfB'] for d in ds])} | {med([d['pfB1'] for d in ds])} | "
              f"{med([d['pfB2'] for d in ds])} | {med([d['pfLast3'] for d in ds])} | {med([d['pfEnd'] for d in ds])} | "
              f"{med([d['optB'] for d in ds])} / {med([d['optPost'] for d in ds])} | {med([d['real'].get('L') for d in ds])} / "
              f"{med([d['real'].get('WF') for d in ds])} / {med([d['real'].get('B') for d in ds])} / "
              f"{med([d['real'].get('post') for d in ds])} |")
    w("")
    w("## 5. H2c — bunky: 🟡 variantov (všetky svety bunky), MCSE v b. b.")
    w("")
    w("| režim | T | n | " + " | ".join(f"{VNAME[v]} | MCSE" for v in VARIANTS) + " |")
    w("|---|---|---|" + "---|---|" * len(VARIANTS))
    for name in E2R:
        for lvl in e2.LEVELS:
            ds = C[(name, lvl)]
            if not ds:
                continue
            n = len(ds)
            w(f"| {name} | {lvl:.2f} | {n} | " + " | ".join(
                f"{ci_s(int(arr(ds, v).sum()), n)} | {mcse(int(arr(ds, v).sum()), n)}" for v in VARIANTS) + " |")
            cells_out.setdefault("cells", {})[f"{name}|{lvl:.2f}"] = {
                "n": n, **{v: int(arr(ds, v).sum()) for v in VARIANTS}}
    w("")
    w("## 6. H2c — lieviky (kumulatívne = podiel všetkých svetov; podmienené = z prešlých predošlým krokom)")
    w("")
    w("| režim | T | produkcia kumul. 4 / 5 / 6 / 9 / 8 | podm. 5 / 6 / 9 / 8 | K8 · diag kumul. 4 / 5 / 6 / 9 / 8 | "
      "podm. 5 / 6 / 9 / 8 |")
    w("|---|---|---|---|---|---|")
    for name in E2R:
        for lvl in e2.LEVELS:
            ds = C[(name, lvl)]
            if not ds:
                continue
            parts = []
            for k6 in ("k6p", "k6k"):
                steps = [arr(ds, "k4")]
                for kk in ("k5", k6, "k9", "k8"):
                    steps.append(steps[-1] & arr(ds, kk))
                parts.append(" / ".join(pct(float(x.mean())) for x in steps))
                parts.append(" / ".join(pct(float(steps[i].sum() / steps[i - 1].sum())) if steps[i - 1].sum() else "—"
                                        for i in range(1, 5)))
            w(f"| {name} | {lvl:.2f} | " + " | ".join(parts) + " |")
    w("")
    w("## 7. H2c — sila a falošné zamietnutia (skutočná výhoda: PF_B aj PF_end ≥ prah)")
    w("")
    w("| režim | T | výhoda ≥ 1,10: n | " + " | ".join(f"🟡 {VNAME[v]}" for v in VARIANTS)
      + " | falošné zamietnutia prod / K8 | sila prod ≥ 1,15 | ≥ 1,20 |")
    w("|---|---|---|" + "---|" * len(VARIANTS) + "---|---|---|")
    for name in E2R:
        for lvl in e2.LEVELS:
            ds = C[(name, lvl)]
            pw = [d for d in ds if d["edge"]]
            if not pw:
                continue

            def thr(t: float) -> list[dict[str, Any]]:
                return [d for d in ds if d["pfB"] is not None and d["pfEnd"] is not None and d["pfB"] >= t
                        and d["pfEnd"] >= t]

            n = len(pw)
            w(f"| {name} | {lvl:.2f} | {n} | " + " | ".join(ci_s(int(arr(pw, v).sum()), n) for v in VARIANTS)
              + f" | {n - int(arr(pw, 'prod').sum())} / {n - int(arr(pw, 'k8diag').sum())} | "
              + " | ".join(ci_s(int(arr(thr(t), 'prod').sum()), len(thr(t))) for t in (1.15, 1.20)) + " |")
            cells_out["cells"][f"{name}|{lvl:.2f}"].update(edge_n=n, edge_prod=int(arr(pw, "prod").sum()),
                                                           edge_k8diag=int(arr(pw, "k8diag").sum()))
    w("")

    # ---- H2d, H2e, H2f, H2g
    w("## 8. H2d — schválenia ekonomicky nedostatočnej výhody (1,00 < PF < 1,10)")
    w("")
    w("| režim | svetov PF_B ∈ (1,00; 1,10) | 🟡 prod | 🟡 K8 · diag | svetov PF_end ∈ (1,00; 1,10) | 🟡 prod | 🟡 K8 · diag |")
    w("|---|---|---|---|---|---|---|")
    for name in E2R:
        a = [d for d in D[name] if d["pfB"] is not None and 1.0 < d["pfB"] < 1.10]
        b = [d for d in D[name] if d["pfEnd"] is not None and 1.0 < d["pfEnd"] < 1.10]
        w(f"| {name} | {len(a)} | {ci_s(int(arr(a, 'prod').sum()), len(a))} | {ci_s(int(arr(a, 'k8diag').sum()), len(a))} "
          f"| {len(b)} | {ci_s(int(arr(b, 'prod').sum()), len(b))} | {ci_s(int(arr(b, 'k8diag').sum()), len(b))} |")
    w("")
    w("## 9. H2e — krok 4 (párovo: bez zamietnutia kroku 4 − produkcia)")
    w("")
    w("Ochrana na hraničnej nule (bunka T 1,00, primárna pravda režimu); produkcia je podmnožinou variantu bez "
      "zamietnutia kroku 4, D = nesúhlasné / n s presným CP.")
    w("")
    w("| režim | ochrana: nulových (T 1,00) | D (95 %) | sila: PF_B aj PF_end ≥ 1,10 | D (95 %) |")
    w("|---|---|---|---|---|")
    for name in E2R:
        nul = nulls(name, PRIMARY[name])
        pw = [d for d in D[name] if d["edge"]]
        a = nested(arr(nul, "nok4"), arr(nul, "prod")) if nul else (math.nan,) * 3
        b = nested(arr(pw, "nok4"), arr(pw, "prod")) if pw else (math.nan,) * 3
        w(f"| {name} | {len(nul)} | {pct(a[0], 2)} ({pct(a[1], 2)} až {pct(a[2], 2)}) | {len(pw)} | "
          f"{pct(b[0])} ({pct(b[1])} až {pct(b[2])}) |")
    w("")
    w("## 10. H2f — WF ako skorá výstraha (P(WF prod neprejde) a P(K8 · diag neprejde), nástup počas WF − na prechode)")
    w("")
    w("| tvar | T | WF prod neprejde: počas WF | na prechode | d (95 %) | K8 · diag neprejde: počas WF | na prechode | d (95 %) |")
    w("|---|---|---|---|---|---|---|---|")
    for shape in ("sudden", "linear"):
        for lvl in e2.LEVELS:
            a, b = C[(f"{shape}_wf", lvl)], C[(f"{shape}_trans", lvl)]
            a = [d for d in a if d["has"]]
            b = [d for d in b if d["has"]]
            if not a or not b:
                continue
            ka, kb = int((~arr(a, "k6p")).sum()), int((~arr(b, "k6p")).sum())
            ja, jb = int((~arr(a, "k6k")).sum()), int((~arr(b, "k6k")).sum())
            d1 = indep(ka, len(a), kb, len(b))
            d2 = indep(ja, len(a), jb, len(b))
            w(f"| {shape} | {lvl:.2f} | {ci_s(ka, len(a))} | {ci_s(kb, len(b))} | {pct(d1[0])} ({pct(d1[1])} až "
              f"{pct(d1[2])}) | {ci_s(ja, len(a))} | {ci_s(jb, len(b))} | {pct(d2[0])} ({pct(d2[1])} až {pct(d2[2])}) |")
    w("")
    w("## 11. H2g — neskorá strata výhody (🟡 pri PF_B > 1,00 a PF_end ≤ 1,00)")
    w("")
    w("| režim | svetov s PF_B > 1 a PF_end ≤ 1 | 🟡 prod | 🟡 K8 · diag | realizovaný PF B1 / B2 / po B (medián, 🟡 K8 · diag) |")
    w("|---|---|---|---|---|")
    for name in E2R:
        late = [d for d in D[name] if d["pfB"] is not None and d["pfEnd"] is not None and d["pfB"] > 1.0
                and d["pfEnd"] <= 1.0]
        if not late:
            continue
        ap = [d for d in late if d["k8diag"]]
        w(f"| {name} | {len(late)} | {ci_s(int(arr(late, 'prod').sum()), len(late), d=2)} | "
          f"{ci_s(len(ap), len(late), d=2)} | {med([d['real'].get('B1') for d in ap])} / "
          f"{med([d['real'].get('B2') for d in ap])} / {med([d['real'].get('post') for d in ap])} |")
    w("")
    w("### Schválené stratégie: výhoda počas trezoru a pri nasadení")
    w("")
    w("| režim | 🟡 K8 · diag | z nich PF_end ≤ 1,00 | PF_end < 1,10 | medián PF_B / PF_end | realizovaný PF po B (medián) |")
    w("|---|---|---|---|---|---|")
    for name in E2R:
        ap = [d for d in D[name] if d["k8diag"] and d["pfEnd"] is not None]
        if not ap:
            continue
        w(f"| {name} | {len(ap)} | {sum(d['pfEnd'] <= 1.0 for d in ap)} | {sum(d['pfEnd'] < 1.10 for d in ap)} | "
          f"{med([d['pfB'] for d in ap])} / {med([d['pfEnd'] for d in ap])} | {med([d['real'].get('post') for d in ap])} |")
    w("")

    # ---- E2-AC
    w("## 12. E2-AC — sériová závislosť (T = 1,00)")
    w("")
    w("| scenár | n | ρ₁ trezoru (medián) | n_eff/n | nulových (PF_B ≤ 1) | krok 8 pri nule | 🟡 prod | 🟡 K8 · diag | "
      "🟡 bez WF | nulových PF_end | FP_end prod / K8 · diag / bez WF |")
    w("|---|---|---|---|---|---|---|---|---|---|---|")
    allac = []
    for name in ACR:
        ds = D[name]
        if not ds:
            continue
        nul = [d for d in ds if d["pfB"] is not None and d["pfB"] <= 1.0]
        allac += nul
        ne = [(d["vault"].get("n_eff") or 0) / d["vault"]["trades"] for d in ds if d["vault"].get("trades")]
        end = [d for d in ds if d["pfEnd"] is not None and d["pfEnd"] <= 1.0]
        w(f"| {name} | {len(ds)} | {med([d['vault'].get('rho1') for d in ds])} | "
          f"{med(ne)} | {len(nul)} | {ci_s(int(arr(nul, 'k8').sum()), len(nul))} | "
          f"{ci_s(int(arr(nul, 'prod').sum()), len(nul))} | {ci_s(int(arr(nul, 'k8diag').sum()), len(nul))} | "
          f"{ci_s(int(arr(nul, 'nowf').sum()), len(nul))} | {len(end)} | {int(arr(end, 'prod').sum()) if end else 0} / "
          f"{int(arr(end, 'k8diag').sum()) if end else 0} / {int(arr(end, 'nowf').sum()) if end else 0} |")
    w(f"| **spolu** | | | | {len(allac)} | {ci_s(int(arr(allac, 'k8').sum()), len(allac), d=2)} | "
      f"{ci_s(int(arr(allac, 'prod').sum()), len(allac), d=2)} | {ci_s(int(arr(allac, 'k8diag').sum()), len(allac), d=2)} | "
      f"{ci_s(int(arr(allac, 'nowf').sum()), len(allac), d=2)} | | |")
    w("")
    w("### Veľkosť t-kritéria pri nulovej pravde (všetky svety s kandidátom a PF_B ≤ 1,00, bez ohľadu na kroky 4–9)")
    w("")
    w("**Primárna rodina:** výsledné t pri prahoch 1,645 a 1,96, 7 scenárov − základ bez závislosti (sudden_trans "
      "T 1,00), Newcombe nezávislé s Bonferronim 0,05/14, **↑** = dolná hranica > 0. Ostatné Δ sú opisné. ac_lin sa "
      "pri veľkosti t počíta na nulových svetoch podľa PF_end. Stredná hodnota kandidáta je ≤ 0, preto je porovnanie s nominálom "
      "1 − Φ(c) konzervatívne (len sekundárne, ▲ = dolná hranica CP nad nominálom). Pri t_req (≈ 3,77) je E2-AC len "
      "orientačný.")
    w("")
    hdr = " | ".join(f"t ≥ {c:g} (nom. {pct(1 - stats.norm.cdf(c), 2)})" for c in T_THR)
    w(f"| scenár | t | n | {hdr} | t ≥ t_req |")
    w("|---|---|---|" + "---|" * (len(T_THR) + 1))
    base_nul = [d for d in C[("sudden_trans", 1.00)] if d["pfB"] is not None and d["pfB"] <= 1.0]

    def tvals(ds: list[dict[str, Any]], tk: str) -> list[float]:
        return [d["vault"][tk] for d in ds if d["vault"].get(tk) is not None]

    for name in ["základ (sudden_trans 1,00)"] + ACR + ["spolu E2-AC"]:
        if name.startswith("základ"):
            ds = base_nul
        elif name == "spolu E2-AC":
            ds = [d for n_ in ACR for d in D[n_] if d["pfB"] is not None and d["pfB"] <= 1.0]
        else:
            tr_ = "pfEnd" if name == "ac_lin" else "pfB"
            ds = [d for d in D[name] if d[tr_] is not None and d[tr_] <= 1.0]
        ds = [d for d in ds if d["vault"].get("t") is not None]
        if not ds:
            continue
        for tk, tn in (("t", "výsledné"), ("t_trades", "obchodné"), ("t_monthly", "mesačné")):
            vals, bv = tvals(ds, tk), tvals(base_nul, tk)
            n, nb = len(vals), len(bv)
            parts = []
            for c in T_THR:
                kk, kb = sum(v >= c for v in vals), sum(v >= c for v in bv)
                lo, hi = cp(kk, n)
                txt = f"{pct(kk / n if n else math.nan)} ({pct(lo)}–{pct(hi)})"
                if lo > 1 - stats.norm.cdf(c):
                    txt += " ▲"
                if not name.startswith("základ") and n and nb:
                    dd = indep(kk, n, kb, nb)
                    txt += f"; Δ {pct(dd[0])} ({pct(dd[1])} až {pct(dd[2])})"
                    if tk == "t" and c in (1.645, 1.96) and name in ACR:      # primárna rodina: 7 scenárov × 2 prahy
                        db = indep(kk, n, kb, nb, z=Z7)
                        txt += f" [Bonf. {pct(db[1])} až {pct(db[2])}{' **↑**' if db[1] > 0 else ''}]"
                parts.append(txt)
            treq = sum(1 for d in ds if d["vault"].get(tk) is not None and d["vault"][tk] >= d["vault"]["t_req"])
            w(f"| {name} | {tn} | {n} | " + " | ".join(parts) + f" | {treq}/{n} |")
    w("")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    CELLS.write_text(json.dumps(cells_out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"zapísané {OUT.name}, {CELLS.name}; platnosť {valid1} / {valid2}")


if __name__ == "__main__":
    main()
