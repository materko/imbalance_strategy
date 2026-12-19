"""58 — Doplnok E3-C z uložených riadkov (DOPLNKOVÉ ANALÝZY MIMO PREREGISTRÁCIE, pokyn z 19. 12. 2026, bod 1).

Bez novej simulácie spočíta z `e3c/runs.jsonl` (a pri tvare optima zo starších pilotov):
  1. rozklad zamietnutí podmienkami WF podľa rokov L 2,5–10 (C4);
  2. proces A' = produkcia s produkčnými oknami WF, stabilita parametrov len diagnosticky (ostatné podmienky WF,
     kroky 4, 5, 9 a trezor bez zmeny) — sila, párovo proti A a C, a falošné schválenia na PF 1,00;
     sila celého procesu, podiel kandidátov, ktorí sa dostanú k trezoru, a podmienená priechodnosť trezoru;
  3. skutočné počty obchodov kandidáta na L, vo WF OOS a v trezore B;
  4. strata sily min(EWC, mesačné) — E3-C proti E1H (menovatele a scenáre);
  5. závislosť ±0,10: nepreukázaný rozdiel proti preukázanej rovnocennosti (TOST, okraj ±5 a ±10 b. b.);
  6. vplyv širokého optima generátora na stabilitu (analyticky, skutočná výhoda vybraných parametrov po oknách,
     staršie piloty s inými tvarmi optima).
Nič z toho nemení verdikty zamrazeného reportu 53; výsledky sú popisné.

    TRADEBOT_CALIBRATION_WORK=… .venv/bin/python docs/audity/2026-12-14-alternativy-smernice/58_e3c_doplnok.py
"""
from __future__ import annotations

import importlib.util
import itertools
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))

_spec = importlib.util.spec_from_file_location("m53", HERE / "53_e3c_report.py")
m53 = importlib.util.module_from_spec(_spec)
sys.argv = sys.argv[:1]
_spec.loader.exec_module(m53)

from tester.calibration import world as wmod  # noqa: E402

WORK = m53.WORK
PFS = (1.50, 1.75, 2.00)
WF_GATES = ("pf_ok", "wfe_ok", "positive_ok", "stable_ok")
GATE_SK = {"pf_ok": "PF OOS", "wfe_ok": "WFE", "positive_ok": "kladné okná", "stable_ok": "stabilita"}
EQ_MARGINS = (0.05, 0.10)


def f(x: float | None, d: int = 1) -> str:
    return "—" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{d}f}".replace(".", ",")


def pc(k: int, n: int) -> str:
    return f"{f(100 * k / n, 1)} %" if n else "—"


def q(v: list[float]) -> str:
    if not v:
        return "—"
    a = np.asarray(v, float)
    return f"{np.median(a):.0f} ({np.percentile(a, 10):.0f}–{np.percentile(a, 90):.0f})"


def load() -> list[dict[str, Any]]:
    out = []
    with open(WORK / "runs.jsonl", encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            if "error" in r or r.get("part") in ("C0", "C5"):
                continue
            d = m53.decide(r)
            st = r.get("steps") or {}
            k6 = st.get("k6") or {}
            pr, k8 = k6.get("prod") or {}, k6.get("K8") or {}
            fl = m53._steps_flags(st)
            d["A1"] = fl["k4"] and fl["k5"] and bool(pr.get("diag")) and fl["k9"] and fl["k8"]
            d["pre_A1"] = fl["k4"] and fl["k5"] and bool(pr.get("diag")) and fl["k9"]
            d["k45"] = fl["k4"] and fl["k5"]
            d["k8"] = fl["k8"]
            d["wf"] = {"prod": pr, "K8": k8}
            d["oos"] = {w: (p.get("oos_trades"), p.get("oos_trades_min")) for w, p in d["wf"].items()}
            d["T_pass"] = bool((r.get("k8_alt") or {}).get("passed"))
            d["seed"] = r.get("seed")
            out.append(d)
    return out


def sel(ds: list[dict[str, Any]], **kw: Any) -> list[dict[str, Any]]:
    return [d for d in ds if all((d.get(k) == v) if not callable(v) else v(d.get(k)) for k, v in kw.items())]


# ------------------------------------------------------------------------------------------ 1. WF podľa L
def wf_by_l(ds: list[dict[str, Any]], w: list[str]) -> list[dict[str, Any]]:
    w += ["## 1. Rozklad zamietnutí WF podľa rokov L (C4, syntetický trh, profil 1h)", "",
          "*Kandidáti po krokoch 4 a 5 so spusteným WF; % svetov, kde podmienka zlyhala. Spolu PF 1,50–2,00 "
          "(po PF v JSON). „WF tvrdé“ = aspoň jedna zo štyroch; „WF bez stab.“ = PF OOS, WFE alebo kladné.*", "",
          "| WF | obch./rok | L r. | svety | K | skoky | PF OOS | WFE | kladné | stabilita | WF tvrdé | WF bez stab. "
          "| len stabilita |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    rows = []
    c4 = sel(ds, part="C4", pf_target=lambda p: p >= 1.5)
    for wf in ("prod", "K8"):
        for fr in sorted({d["per_year"] for d in c4}):
            for ly in sorted({d["l_years"] for d in c4}):
                for pfk in ("spolu", *PFS):
                    g = [d for d in c4 if d["per_year"] == fr and d["l_years"] == ly and d["k45"]
                         and d["wf"][wf].get("K") and (pfk == "spolu" or d["pf_target"] == pfk)]
                    if not g:
                        continue
                    n = len(g)
                    fail = {k: sum(not d["wf"][wf][k] for d in g) for k in WF_GATES}
                    hard = sum(not d["wf"][wf]["hard"] for d in g)
                    diag = sum(not d["wf"][wf]["diag"] for d in g)
                    only = sum((not d["wf"][wf]["stable_ok"]) and d["wf"][wf]["diag"] for d in g)
                    row = {"wf": wf, "per_year": fr, "l_years": ly, "pf": pfk, "n": n,
                           "K": float(np.mean([d["wf"][wf]["K"] for d in g])),
                           "jumps": float(np.mean([d["wf"][wf]["jumps"] for d in g])),
                           **{f"fail_{k}": fail[k] / n for k in WF_GATES},
                           "fail_hard": hard / n, "fail_diag": diag / n, "only_stab": only / n}
                    rows.append(row)
                    if pfk == "spolu":
                        w.append(f"| {wf} | {fr:g} | {ly:g} | {n} | {row['K']:.1f} | {row['jumps']:.1f} | "
                                 + " | ".join(pc(fail[k], n) for k in WF_GATES)
                                 + f" | {pc(hard, n)} | {pc(diag, n)} | {pc(only, n)} |")
    w += ["", "*„len stabilita“ = WF by bez povinnej stability prešlo; podiel kandidátov, ktorých zamietla výhradne "
          "stabilita.*", ""]
    return rows


# ------------------------------------------------------------------------------------------ 2. a 3. A'
PROC_SK = {"A": "A produkcia", "A1": "A' produkcia, stabilita diag.", "C": "C K8 · diag", "E": "E bez WF"}


def cell_keys(ds: list[dict[str, Any]]) -> list[tuple]:
    keys = set()
    for d in ds:
        keys.add((d["part"], d.get("profile"), d.get("family"), d["per_year"], d.get("l_years"), d["dep"]))
    return sorted(keys, key=lambda k: tuple(str(x) for x in k))


def cell_name(k: tuple) -> str:
    part, prof, fam, fr, ly, dep = k
    s = f"{part} {prof}"
    if part == "C2":
        s += f" {fam} {fr:g}/r"
    if part in ("C3", "C4"):
        s += f" {fr:g}/r"
    if part == "C4":
        s += f" L {ly:g}"
    if part == "C1":
        s += f" {dep}"
    return s


def in_cell(ds: list[dict[str, Any]], k: tuple) -> list[dict[str, Any]]:
    part, prof, fam, fr, ly, dep = k
    return [d for d in ds if d["part"] == part and d.get("profile") == prof and d.get("family") == fam
            and d["per_year"] == fr and d.get("l_years") == ly and d["dep"] == dep]


def a_prime(ds: list[dict[str, Any]], w: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {"power": [], "fp": []}
    w += ["## 2. Proces A' — produkcia s povinnou stabilitou len ako diagnostikou", "",
          "A' = kroky 4, 5, WF s **produkčnými oknami** (PF OOS, WFE, kladné okná povinné, stabilita parametrov len "
          "zapísaná), krok 9 a trezor bez zmeny. Iný proces nie je zmenený.", "",
          "### 2.1 Falošné schválenia na PF 1,00 (všetky bunky C1–C4)", "",
          "| bunka | svety | A | A' | C | E | A' verdikt (CP 95 %) |", "|---|---|---|---|---|---|---|"]
    null = sel(ds, pf_target=1.0)
    tot = defaultdict(lambda: [0, 0])
    for k in cell_keys(null):
        g = in_cell(null, k)
        ks = {p: sum(bool(d[p]) for d in g) for p in ("A", "A1", "C", "E")}
        n = len(g)
        has = sum(bool(d["has"]) for d in g) / n
        v = m53.fa_verdict(ks["A1"], n, has)
        lo, hi = m53.cp(ks["A1"], n)
        out["fp"].append({"cell": cell_name(k), "n": n, **ks, "hi_A1": hi, "verdict": v})
        for p in ks:
            tot[p][0] += ks[p]
            tot[p][1] += n
        w.append(f"| {cell_name(k)} | {n} | {ks['A']} | {ks['A1']} | {ks['C']} | {ks['E']} | {v} (horná "
                 f"{f(100 * hi, 2)} %) |")
    lo, hi = m53.cp(*tot["A1"])
    w += ["", f"- Spolu A': {tot['A1'][0]} / {tot['A1'][1]} (horná CP {f(100 * hi, 3)} %); A {tot['A'][0]}, "
          f"C {tot['C'][0]}, E {tot['E'][0]} z {tot['A'][1]}.", ""]
    out["fp_total"] = {p: v for p, v in tot.items()}
    w += ["### 2.2 Sila (PF 1,50 / 1,75 / 2,00) a celý proces", "",
          "*Pre každý proces: sila = schválenie / všetky svety; „k trezoru“ = kroky 4, 5, 6 a 9 prešli; „trezor | "
          "pred“ = podmienená priechodnosť trezoru. Párovo A' − A a A' − C (McNemar, Newcombe 95 %; tučné = p < 0,05 "
          "bez korekcie, popisné).*", "",
          "| bunka | PF | svety | A sila | A k trezoru | A trezor \\| pred | A' sila | A' k trezoru | A' trezor \\| pred "
          "| C sila | C k trezoru | C trezor \\| pred | E sila | A' − A | A' − C |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    pw = [d for d in ds if d["pf_target"] in PFS and d["part"] in ("C1", "C3", "C4", "C2")]
    for k in cell_keys(pw):
        if k[0] == "C1" and k[5] != "nez":
            continue
        g0 = in_cell(pw, k)
        for pf in PFS:
            g = [d for d in g0 if d["pf_target"] == pf]
            if not g:
                continue
            n = len(g)
            r: dict[str, Any] = {"cell": cell_name(k), "pf": pf, "n": n}
            cells = []
            for p, pre in (("A", "pre_A"), ("A1", "pre_A1"), ("C", "pre_C")):
                a = sum(bool(d[p]) for d in g)
                b = sum(bool(d[pre]) for d in g)
                r[p], r[pre] = a, b
                cells += [pc(a, n), pc(b, n), pc(a, b)]
            r["E"] = sum(bool(d["E"]) for d in g)
            x1 = m53.mcnemar(np.array([d["A1"] for d in g]), np.array([d["A"] for d in g]), 0.05)
            x2 = m53.mcnemar(np.array([d["A1"] for d in g]), np.array([d["C"] for d in g]), 0.05)
            r["A1_A"], r["A1_C"] = x1, x2
            out["power"].append(r)
            w.append(f"| {cell_name(k)} | {pf:.2f} | {n} | " + " | ".join(cells) + f" | {pc(r['E'], n)} | "
                     f"{m53.dfmt(x1)} | {m53.dfmt(x2)} |")
    w.append("")
    return out


# ------------------------------------------------------------------------------------------ 4. počty obchodov
def trade_counts(ds: list[dict[str, Any]], w: list[str]) -> list[dict[str, Any]]:
    w += ["## 3. Skutočné počty obchodov kandidáta (medián, 10.–90. percentil)", "",
          "*Kandidát = víťaz hľadania kroku 4 (všetci s kandidátom); WF OOS = súčet obchodov testovacích okien, min = "
          "najmenšie okno; B = trezor. Pri schválených (A) v zátvorke len medián, ak ich je ≥ 10.*", "",
          "| bunka | PF | s kandidátom | L | WF prod OOS spolu | WF prod min okno | WF K8 OOS spolu | WF K8 min okno "
          "| B | B schválených A |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    out = []
    for k in cell_keys(ds):
        if k[0] not in ("C1", "C3", "C4") or (k[0] == "C1" and k[5] != "nez"):
            continue
        g0 = in_cell(ds, k)
        for pf in (1.0, *PFS):
            g = [d for d in g0 if d["pf_target"] == pf and d["has"]]
            if not g:
                continue
            col = {
                "L": [d["nL"] for d in g if d["nL"] is not None],
                "wfp": [d["oos"]["prod"][0] for d in g if d["oos"]["prod"][0]],
                "wfp_min": [d["oos"]["prod"][1] for d in g if d["oos"]["prod"][0]],
                "wfk": [d["oos"]["K8"][0] for d in g if d["oos"]["K8"][0]],
                "wfk_min": [d["oos"]["K8"][1] for d in g if d["oos"]["K8"][0]],
                "B": [d["nB"] for d in g if d["nB"] is not None],
                "B_A": [d["nB"] for d in g if d["nB"] is not None and d["A"]],
            }
            out.append({"cell": cell_name(k), "pf": pf, "n": len(g),
                        **{c: (float(np.median(v)) if v else None) for c, v in col.items()}})
            ba = f"{np.median(col['B_A']):.0f} (n {len(col['B_A'])})" if len(col["B_A"]) >= 10 else \
                f"— (n {len(col['B_A'])})"
            w.append(f"| {cell_name(k)} | {pf:.2f} | {len(g)} | {q(col['L'])} | {q(col['wfp'])} | {q(col['wfp_min'])} "
                     f"| {q(col['wfk'])} | {q(col['wfk_min'])} | {q(col['B'])} | {ba} |")
    w.append("")
    return out


# ------------------------------------------------------------------------------------------ 5. EWC
def ewc(ds: list[dict[str, Any]], w: list[str]) -> list[dict[str, Any]]:
    w += ["## 4. min(EWC, mesačné): strata sily v E3-C proti E1H (menovatele a scenáre)", "",
          "*T = proces A s trezorom min(EWC, mesačné) s t-referenciou. Tri menovatele: (a) všetky svety — ako report "
          "53 § 8; (b) len svety, ktoré došli k trezoru (kroky 4, 5, 6, 9 prešli) — porovnateľné s E1H, kde sa test "
          "trezoru počítal na každom rade; (c) ako (b) a navyše trezor 500–900 obchodov a populačný PF kandidáta "
          "v B 1,30–1,55 — najbližšie k bunke E1H (N 690, PF 1,42, `b15`).*", "",
          "| časť | PF | menovateľ | svety | A | T | T − A (95 %) | relatívna strata |", "|---|---|---|---|---|---|---|---|"]
    out = []
    for part in ("C1", "C3", "C4"):
        for pf in PFS:
            g0 = [d for d in ds if d["part"] == part and d["pf_target"] == pf and (part != "C1" or d["dep"] == "nez")]
            if not g0:
                continue
            subsets = (("a všetky", g0), ("b k trezoru", [d for d in g0 if d["pre_A"]]),
                       ("c ako E1H", [d for d in g0 if d["pre_A"] and d["nB"] and 500 <= d["nB"] <= 900
                                      and d["candB"] and 1.30 <= d["candB"] <= 1.55]))
            for name, g in subsets:
                if len(g) < 10:
                    continue
                a = np.array([d["A"] for d in g])
                t = np.array([d["pre_A"] and d["T_pass"] for d in g])
                x = m53.mcnemar(t, a, 0.05)
                rel = (a.sum() - t.sum()) / a.sum() if a.sum() else math.nan
                out.append({"part": part, "pf": pf, "denom": name, **x, "rel": rel})
                w.append(f"| {part} | {pf:.2f} | {name} | {len(g)} | {pc(int(a.sum()), len(g))} | {pc(int(t.sum()), len(g))} "
                         f"| {m53.dfmt(x)} | {f(100 * rel)} % |")
    w.append("")
    return out


# ------------------------------------------------------------------------------------------ 6. závislosť
def equivalence(ds: list[dict[str, Any]], w: list[str]) -> list[dict[str, Any]]:
    w += ["## 5. Závislosť ρ₁ ±0,05 a ±0,10: rozdiel proti rovnocennosti (C1, párovo na tých istých svetoch)", "",
          "*Rozdiel = závislosť − `nez` (b. b.), 90 % Newcombe interval pre párové podiely (TOST na 5 %). Rovnocennosť "
          "pri okraji m je preukázaná, ak celý 90 % interval leží v (−m, +m). „nepreukázané“ = ani rozdiel, ani "
          "rovnocennosť.*", "",
          "| profil | PF | proces | závislosť | svety | nez | závislosť | rozdiel (90 %) | rozdiel p (McNemar) "
          "| rovnocennosť ±5 | rovnocennosť ±10 |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    out = []
    c1 = sel(ds, part="C1")
    for prof in sorted({d["profile"] for d in c1}):
        for pf in (1.50, 1.75):
            base = {d["seed"]: d for d in c1 if d["profile"] == prof and d["pf_target"] == pf and d["dep"] == "nez"}
            for dep in ("ac_zaporna", "ac_slaba", "ac_stredna"):
                oth = {d["seed"]: d for d in c1 if d["profile"] == prof and d["pf_target"] == pf and d["dep"] == dep}
                seeds = sorted(set(base) & set(oth))
                for p in ("A", "C"):
                    a = np.array([oth[s][p] for s in seeds])
                    b = np.array([base[s][p] for s in seeds])
                    x90 = m53.mcnemar(a, b, 0.10)
                    x05 = m53.mcnemar(a, b, 0.05)
                    eq = {m: bool(x90["lo"] > -m and x90["hi"] < m) for m in EQ_MARGINS}
                    out.append({"profile": prof, "pf": pf, "proc": p, "dep": dep, "n": len(seeds), "d": x90["d"],
                                "lo90": x90["lo"], "hi90": x90["hi"], "p": x05["p"], "eq5": eq[0.05], "eq10": eq[0.10]})
                    w.append(f"| {prof} | {pf:.2f} | {p} | {dep} | {len(seeds)} | {pc(int(b.sum()), len(seeds))} | "
                             f"{pc(int(a.sum()), len(seeds))} | {f(100 * x90['d'])} ({f(100 * x90['lo'])} až "
                             f"{f(100 * x90['hi'])}) | {x05['p']:.3g} | {'áno' if eq[0.05] else 'nie'} | "
                             f"{'áno' if eq[0.10] else 'nie'} |")
    n5 = sum(x["eq5"] for x in out)
    n10 = sum(x["eq10"] for x in out)
    nsig = sum(x["p"] < 0.05 / len(out) for x in out)
    w += ["", f"- Porovnaní: {len(out)}. Významný rozdiel po Bonferronim (0,05/{len(out)}): {nsig}. Rovnocennosť "
          f"preukázaná pri ±5 b. b.: {n5}, pri ±10 b. b.: {n10}.", ""]
    return out


# ------------------------------------------------------------------------------------------ 7. tvar optima
def width(ds: list[dict[str, Any]], w: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    w += ["## 6. Vplyv širokého optima generátora na stabilitu", "",
          "### 6.1 Analyticky: koľko výhody si drží konfigurácia, ktorá pravidlo stability porušuje", "",
          "*Pravidlo stability: skok = zmena aspoň jedného parametra o viac ako ½ rozsahu mriežky medzi susednými "
          "oknami. Tvar g(x) = exp(−d²/2σ²), d = RMS vzdialenosť v [0, 1]⁵. Podiel bodov mriežky, ktoré sú od optima "
          "aspoň v jednom parametri o > ½ rozsahu, medzi bodmi s g ≥ 0,7 / 0,5 (náhodné optimum, 2 000 opakovaní). "
          "Pri RMS vzdialenosti v 5 rozmeroch má skok o > ½ najviac g = exp(−0,05/2σ²), preto prah 0,9 a 0,8 dáva "
          "pri σ ≤ 0,30 vždy 0.*", "",
          "| tvar (σ) | g pri skoku 1 parametra o ½ | g pri skoku o ¾ | podiel so skokom medzi g ≥ 0,7 | medzi g ≥ 0,5 |",
          "|---|---|---|---|---|"]
    grid = [np.linspace(0, 1, int(round((hi - lo) / st)) + 1) for lo, hi, st in wmod.GRID.values()]
    pts = np.array(list(itertools.product(*grid)))
    rng = np.random.default_rng(20261219)
    dim = pts.shape[1]
    for name, s in (("stable / E3-C", 0.30), ("drift, twopeak", 0.18), ("narrow", 0.08)):
        g_half = math.exp(-(0.5 ** 2 / dim) / (2 * s * s))
        g_3q = math.exp(-(0.75 ** 2 / dim) / (2 * s * s))
        sh9, sh8 = [], []
        for _ in range(2000):
            opt = pts[rng.integers(len(pts))]
            dd = pts - opt
            jump = (np.abs(dd) > 0.5 + 1e-12).any(axis=1)
            g = np.exp(-(dd ** 2).mean(axis=1) / (2 * s * s))
            sh9.append(float((jump & (g >= 0.7)).sum() / max(1, (g >= 0.7).sum())))
            sh8.append(float((jump & (g >= 0.5)).sum() / max(1, (g >= 0.5).sum())))
        out[name] = {"sigma": s, "g_half": g_half, "g_3q": g_3q, "share07": float(np.mean(sh9)),
                     "share05": float(np.mean(sh8))}
        w.append(f"| {name} ({s:g}) | {f(g_half, 2)} | {f(g_3q, 2)} | {f(100 * np.mean(sh9), 1)} % | "
                 f"{f(100 * np.mean(sh8), 1)} % |")
    w += ["", "### 6.2 Skutočná výhoda parametrov vybraných v oknách WF (E3-C, PF ≥ 1,50, kandidáti po krokoch 4 a 5)", "",
          "*fold_g = g(x) konfigurácie vybranej v okne (1 = optimum). Ak skoky prebiehajú medzi takmer rovnocennými "
          "konfiguráciami, fold_g pri zlyhanej stabilite je blízko fold_g pri splnenej.*", "",
          "| časť | WF | stabilita | okien | medián fold_g | 10. percentil fold_g | najhoršie okno (medián) |",
          "|---|---|---|---|---|---|---|"]
    for part in ("C1", "C3", "C4"):
        for wf in ("prod", "K8"):
            for ok in (True, False):
                g = [d for d in ds if d["part"] == part and d["pf_target"] >= 1.5 and d["k45"]
                     and d["wf"][wf].get("K") and bool(d["wf"][wf]["stable_ok"]) == ok
                     and (part != "C1" or d["dep"] == "nez")]
                fg = [x for d in g for x in (d["wf"][wf].get("fold_g") or []) if x is not None]
                worst = [min(x for x in d["wf"][wf]["fold_g"] if x is not None) for d in g
                         if any(x is not None for x in (d["wf"][wf].get("fold_g") or []))]
                if not fg:
                    continue
                out[f"{part}-{wf}-{ok}"] = {"windows": len(fg), "med": float(np.median(fg)),
                                            "p10": float(np.percentile(fg, 10)), "worst": float(np.median(worst))}
                w.append(f"| {part} | {wf} | {'splnená' if ok else 'zlyhala'} | {len(fg)} | {f(np.median(fg), 3)} | "
                         f"{f(np.percentile(fg, 10), 3)} | {f(np.median(worst), 3)} |")
    w += ["", "### 6.3 Staršie piloty s inými tvarmi optima (iný kód a N, len orientačné)", "",
          "*Podiel kandidátov po krokoch 4 a 5, ktorým zlyhala stabilita v produkčnom WF; úzke a ihlové optimum "
          "(`narrow`, `spike`) k WF nedošlo.*", "", "| pilot | tvar | kandidáti | stabilita zlyhala | skoky |",
          "|---|---|---|---|---|"]
    root = WORK.parent
    for pdir in ("pilot", "pilot2", "alt1"):
        p = root / pdir / "runs.jsonl"
        if not p.exists():
            continue
        c: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
        for line in open(p, encoding="utf-8"):
            r = json.loads(line)
            st = r.get("steps") or {}
            k5 = st.get("k5") or {}
            k5 = k5.get("prod", k5) if isinstance(k5.get("prod"), dict) else k5
            if not ((st.get("k4") or {}).get("passed") and k5.get("passed")):
                continue
            k6 = st.get("k6") or {}
            g = k6.get("prod") if isinstance(k6.get("prod"), dict) else k6
            if "stable_ok" not in g:
                continue
            kind = (r.get("scenario") or "?").split("-")[0]
            c[kind][0] += 1
            c[kind][1] += not g["stable_ok"]
            c[kind][2] += g.get("jumps") or 0
        for kind, (n, sf, j) in sorted(c.items()):
            if n >= 15:
                out[f"{pdir}-{kind}"] = {"n": n, "fail": sf / n, "jumps": j / n}
                w.append(f"| {pdir} | {kind} | {n} | {pc(sf, n)} | {f(j / n, 2)} |")
    w.append("")
    return out


def main() -> None:
    ds = load()
    w = ["# 58 — Doplnok E3-C z uložených výsledkov (výstup 58_e3c_doplnok.py)", "",
         "**DOPLNKOVÉ ANALÝZY MIMO PREREGISTRÁCIE** (pokyn z 19. 12. 2026). Bez novej simulácie, z riadkov behu E3-C "
         f"({len(ds)} riadkov C1–C4). Nemenia verdikty zamrazeného reportu 53. Výklad: 59_E3C_DOPLNOK.md.", ""]
    res = {"wf_by_l": wf_by_l(ds, w), "a_prime": a_prime(ds, w)}
    res["trades"] = trade_counts(ds, w)
    res["ewc"] = ewc(ds, w)
    res["dep"] = equivalence(ds, w)
    res["width"] = width(ds, w)
    (HERE / "58_e3c_doplnok.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str),
                                              encoding="utf-8")
    (HERE / "58_E3C_DOPLNOK_report.md").write_text("\n".join(w) + "\n", encoding="utf-8")
    print(HERE / "58_E3C_DOPLNOK_report.md")


if __name__ == "__main__":
    main()
