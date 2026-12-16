"""Dodatočná analýza E1R mimo preregistrácie (pokyn zo 16. 12. 2026, bod 1): globálne FWER cez 5 trhov po scenároch —
jednorazovo, postupne (register teraz), rast na 1 000 a kontrolné body 100 / 300 / 1 000 — z hotových riadkov
`calibration_work/e1r/runs.jsonl` → 36_E1R_GLOBALNE_SCENARE_report.md a 36_e1r_globalne_scenare.json.

Pre každý scenár: FWER trhov (CP 95 %), globálne pri nezávislosti 1 − Π(1 − p_m) a union bound Σ p_m s neistotou
(súčet horných CP hraníc na 0,05/5 = simultánna 95 % horná hranica), porovnanie s 2,5 %.

    .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/36_e1r_globalne_scenare.py
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

from tester.calibration import e1r  # noqa: E402
from tradebot.core.paths import CALIBRATION_WORK  # noqa: E402

_spec = importlib.util.spec_from_file_location("e2rep", HERE / "17_e2_report.py")
rep = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rep)

WORK = Path(CALIBRATION_WORK) / "e1r"
OUT = HERE / "36_E1R_GLOBALNE_SCENARE_report.md"
JS = HERE / "36_e1r_globalne_scenare.json"
LEVEL = 0.025


def fmt(x: float) -> str:
    return f"{100 * x:.2f}".replace(".", ",")


def main() -> None:
    rep.WORK = WORK
    rows, _meta = rep.load()
    cells: dict[tuple, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in rows:
        if "error" in r or r.get("pi1") != 0.0:
            continue
        if r["kind"] == "e1rbatch" and r["dep"] == "real":
            sc = ("jednorazovo (všetky kľúče k0)", r["marg"], "—")
            c = cells[(sc, r["market"])]
            c["n"] += r["size"]
            for s in ("prod", "keff_only", "by_k"):
                c[s] += r["proc"][s]["fw"]
        elif r["kind"] == "e1rseq" and not any(k in r for k in ("rho_tf", "q", "order")):
            for cp, pr in r["checkpoints"].items():
                last = int(cp) == r["k"]
                name = (f"postupne, rast {r['growth']}" + (" — koniec" if last else f" — po {cp} hypotézach"))
                sc = (name, r["marg"], "koniec (MNQ 360, 6E 265, BTC 262, MGC 268, MYM 260)"
                      if last and r["growth"] == "now" else ("1000" if last else cp))
                c = cells[(sc, r["market"])]
                c["n"] += r["size"]
                for s in ("prod_seq", "prod_seq_once", "keff_prefix", "lord", "saffron"):
                    c[s] += pr[s]["fw"]
    scen = sorted({k[0] for k in cells}, key=lambda s: (s[1], s[0]))
    out: dict[str, Any] = {}
    L: list[str] = []
    w = L.append
    w("# 36 — E1R: globálne FWER po scenároch (výstup 36_e1r_globalne_scenare.py)")
    w("")
    w("*Dodatočná analýza mimo preregistrácie (pokyn zo 16. 12. 2026, bod 1), len z hotových riadkov E1R. π₁ = 0, "
      "závislosť `real` (jednorazovo) / primárny postupný režim (ρ_TF 0,8, q 0,3, poradie registra). FWER trhu CP 95 %; "
      "union bound = Σ horných CP hraníc trhov na 0,05/5 (simultánna 95 % horná hranica, bez predpokladu o závislosti "
      "trhov). ✓ = union bound ≤ 2,5 % (dodržanie preukázané globálne), ? = nepreukázané, ✗ = dolná hranica (0,05/5) "
      "niektorého trhu > 2,5 % (globálne FWER ≥ FWER každého trhu, teda prekročené pri akejkoľvek závislosti).*")
    w("")
    for sc in scen:
        name, marg, hyp = sc
        procs = ("prod", "keff_only", "by_k") if name.startswith("jednorazovo") else \
            ("prod_seq", "prod_seq_once", "keff_prefix", "lord", "saffron")
        w(f"## {name} — marginál {marg}" + (f", hypotéz na trh {hyp}" if hyp != "—" else ""))
        w("")
        w("| postup | " + " | ".join(e1r.MARKETS) + " | max trh | nezávislosť | union bound (horná) | 2,5 % |")
        w("|---|" + "---|" * len(e1r.MARKETS) + "---|---|---|---|")
        for s in procs:
            ps, his, his5, los, row = [], [], [], [], []
            for mk in e1r.MARKETS:
                c = cells.get((sc, mk))
                if not c:
                    row.append("—")
                    continue
                k, n = int(c[s]), int(c["n"])
                lo, hi = rep.cp(k, n)
                lo5, hi5 = rep.cp(k, n, 0.05 / len(e1r.MARKETS))
                ps.append(k / n)
                his.append(hi)
                his5.append(hi5)
                los.append(lo5)
                row.append(f"{fmt(k / n)} ({fmt(lo)}–{fmt(hi)})")
            if len(ps) != len(e1r.MARKETS):
                continue
            ind = 1 - math.prod(1 - p for p in ps)
            ub, ub_hi = sum(ps), min(1.0, sum(his5))
            lo_max = max(los)
            st = "✓" if ub_hi <= LEVEL else ("✗" if lo_max > LEVEL else "?")
            out.setdefault(f"{name}|{marg}|{hyp}", {})[s] = {"markets": dict(zip(e1r.MARKETS, ps)), "indep": ind,
                                                             "union": ub, "union_hi": ub_hi, "max_lo": lo_max,
                                                             "state": st}
            w(f"| {s} | " + " | ".join(row) + f" | {fmt(max(ps))} | {fmt(ind)} | {fmt(ub)} / **{fmt(ub_hi)}** | {st} |")
        w("")
    JS.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
