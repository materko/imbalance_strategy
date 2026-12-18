"""54 — Rozklad zamietnutí WF v E3-C podľa podmienky (doplnková popisná analýza, mimo preregistrácie).

Z hotových riadkov `e3c` (bez simulácie) spočíta pre kandidátov, ktorí prešli krokmi 4 a 5, podiel svetov, kde
podmienka WF zlyhala (PF OOS, WFE, kladné okná, stabilita parametrov), počet okien K a priemerný počet skokov
parametrov — pre produkčné WF (`prod`) aj K8 po častiach C1, C3 a C4. Zamrazený report 53 to nemá; výsledok je
len popisný a nemení žiadny verdikt.

Spustenie (z koreňa worktree):
    TRADEBOT_CALIBRATION_WORK=… python docs/audity/2026-12-14-alternativy-smernice/54_wf_rozklad.py
"""
from __future__ import annotations

import collections
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ.get("TRADEBOT_CALIBRATION_WORK", "tester/calibration_work"))
GATES = ("pf_ok", "wfe_ok", "positive_ok", "stable_ok")


def main() -> None:
    cnt: dict[tuple, collections.Counter] = collections.defaultdict(collections.Counter)
    with open(WORK / "e3c" / "runs.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if r.get("part") not in ("C1", "C3", "C4") or r.get("c5"):
                continue
            st = r["steps"]
            if not st.get("k4", {}).get("passed") or not st.get("k5", {}).get("prod", {}).get("passed"):
                continue
            for wf in ("prod", "K8"):
                p = st.get("k6", {}).get(wf, {})
                if not p.get("K"):
                    continue
                key = (r["part"], r["profile"], r["dep"], r["per_year"], r["l_years"], r["pf_target"], wf)
                c = cnt[key]
                c["n"] += 1
                c["K"] += p["K"]
                c["jumps"] += p["jumps"]
                c["hard"] += not p["hard"]
                for g in GATES:
                    c[g] += not p[g]
    rows = []
    for key in sorted(cnt, key=lambda k: tuple(str(x) for x in k)):
        c = cnt[key]
        n = c["n"]
        rows.append({
            "part": key[0], "profile": key[1], "dep": key[2], "per_year": key[3], "l_years": key[4],
            "pf": key[5], "wf": key[6], "n": n, "K": c["K"] / n, "jumps": c["jumps"] / n,
            "fail_hard": c["hard"] / n, **{f"fail_{g}": c[g] / n for g in GATES},
        })
    (HERE / "54_wf_rozklad.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1))
    out = ["# 54 — Rozklad zamietnutí WF v E3-C (výstup 54_wf_rozklad.py; popisné, mimo preregistrácie)", "",
           "*Kandidáti po krokoch 4 a 5; % svetov, kde podmienka zlyhala. C1 len `nez`, PF ≥ 1,50.*", "",
           "| časť | profil | obch./rok | L r. | PF | WF | svety | K | skoky | PF OOS | WFE | kladné | stabilita | WF spolu |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in rows:
        if x["pf"] < 1.5 or (x["part"] == "C1" and x["dep"] != "nez"):
            continue
        pct = " | ".join(f"{100 * x[f'fail_{g}']:.0f}" for g in GATES)
        out.append(f"| {x['part']} | {x['profile']} | {x['per_year'] or '—'} | {x['l_years'] or '3.4'} | "
                   f"{x['pf']:.2f} | {x['wf']} | {x['n']} | {x['K']:.1f} | {x['jumps']:.1f} | {pct} | "
                   f"{100 * x['fail_hard']:.0f} |")
    (HERE / "54_WF_ROZKLAD_report.md").write_text("\n".join(out) + "\n")
    print(HERE / "54_WF_ROZKLAD_report.md")


if __name__ == "__main__":
    main()
