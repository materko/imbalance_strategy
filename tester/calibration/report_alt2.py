"""Report pilotu ALT2 (`docs/audity/2026-12-14-alternativy-smernice/03_METODIKA_ALT2.md`): náročnejšie nuly
s podmienenou pravdepodobnosťou falošného schválenia po kroku 4, dve referenčné výhody, WF `prod`/`K4`/`K8` ×
stabilita tvrdá/diagnostická, plató pri režimoch (`cat` = kategorický filter nie je sused), pokrytie okien WF."""

from __future__ import annotations

import collections
import math
import statistics
from typing import Any, Callable

from .report import wilson
from .report_alt import STEP_NAME, STEPS, _cost, _vn, approved, step_ok

__all__ = ["alt2_report", "VARIANTS2", "select2"]

K5 = ("prod", "none", "best", "cat")
SCHEMES = ("prod", "K4", "K8")
GATES = ("hard", "diag")
VARIANTS2 = tuple(f"{a}|{b}|{c}" for a in K5 for b in SCHEMES for c in GATES)
PROD = "prod|prod|hard"
REF130 = "stable-binary-pf1.30-n1000-MNQ"
REF150 = "stable-binary-pf1.50-n1000-MNQ"
#: nepodmienené nuly (ako alt1)
UNCOND = ("null-binary-pf0-n600-MNQ", "null-binary-pf0-n1000-MNQ", "null-binary-pf0-n2000-MNQ",
          "null-binary-pf0-n3202-ES", "null-binary-pf0-n802-MGC", "rnull-binary-pf0-n1000-MNQ")
#: náročnejšie nuly: scenár -> meno v reporte
HARD = {
    "null-binary-pf0-n300-MNQ-j0.3": "náhodné maximá (1 000 epoch, málo korelované varianty)",
    "null-binary-pf0-n300-MNQ": "korelované varianty (1 000 epoch)",
    "nwide-binary-pf1.40-n1000-MNQ": "náhodné široké plató (len L)",
    "lonly-binary-pf1.40-n1000-MNQ": "dočasná výhoda: celé L",
    "lpart-binary-pf1.40-n1000-MNQ": "dočasná výhoda: 1. polovica L",
    "nacorr-binary-pf0-n1000-MNQ": "autokorelácia výsledkov",
    "null-garch-pf0-n1000-MNQ": "zhluky volatility (GARCH)",
    "rfake-binary-pf1.40-n1000-MNQ": "náhodná režimová výhoda",
    "stable-binary-pf1.00-n300-MNQ": "nulová čistá výhoda po nákladoch",
}
REGIME = ("runi-binary-pf1.50-n1000-MNQ", "rtrue-binary-pf1.50-n1000-MNQ", "rfake-binary-pf1.40-n1000-MNQ",
          "rnull-binary-pf0-n1000-MNQ")
#: Bonferroni pre počet porovnávaných variantov (dvojstranný 95 % → z pre α / 24)
Z_ADJ = 3.0782


def _p(k: int, n: int, *, z: float = 1.959964, digits: int = 0) -> str:
    if n == 0:
        return "—"
    p, lo, hi = wilson(k, n, z)
    f = f"{{:.{digits}f}}"
    return f"{f.format(p * 100)} ({f.format(lo * 100)}–{f.format(hi * 100)})"


def _rate(rows: list[dict[str, Any]], f: Callable[[dict[str, Any]], bool], **kw: Any) -> str:
    return _p(sum(1 for r in rows if f(r)), len(rows), **kw)


def _false(r: dict[str, Any], v: str) -> bool:
    t = (r.get("truth") or {}).get("cand_net_B")
    return approved(r, v) and (t is None or t <= 0)


def _groups(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    by: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for r in rows:
        by[r["scenario"]].append(r)
    return by


def _hard_k4(by: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    return [r for sid in HARD for r in by.get(sid, []) if step_ok(r, "k4", PROD)]


def _stats(by: dict[str, list[dict[str, Any]]], v: str) -> dict[str, Any]:
    unc = [r for sid in UNCOND for r in by.get(sid, [])]
    hk = _hard_k4(by)
    per = {sid: [r for r in by.get(sid, []) if step_ok(r, "k4", PROD)] for sid in HARD}
    worst = max(((sum(_false(r, v) for r in rs) / len(rs), sid) for sid, rs in per.items() if rs), default=(0.0, ""))
    return {"unc_fp": sum(approved(r, v) for r in unc), "unc_n": len(unc),
            "cfp": sum(_false(r, v) for r in hk), "cfp_n": len(hk), "worst": worst,
            "p130": sum(approved(r, v) for r in by.get(REF130, [])), "n130": len(by.get(REF130, [])),
            "p150": sum(approved(r, v) for r in by.get(REF150, [])), "n150": len(by.get(REF150, []))}


def select2(by: dict[str, list[dict[str, Any]]]) -> list[tuple[str, dict[str, Any]]]:
    """Pravidlo výberu (03_METODIKA_ALT2 § 6): 0 falošných v nepodmienených nulách, podmienené FP po kroku 4
    ≤ 1 % spolu a ≤ 5 % v každom druhu náročnej nuly; poradie podľa sily pri PF 1,50 / 1 000, potom PF 1,30."""
    ok = []
    for v in VARIANTS2:
        s = _stats(by, v)
        if s["unc_fp"] or (s["cfp_n"] and s["cfp"] / s["cfp_n"] > 0.01) or s["worst"][0] > 0.05:
            continue
        ok.append((v, s))
    ok.sort(key=lambda x: (-x[1]["p150"], -x[1]["p130"], x[0]))
    return ok


def _summary(by: dict[str, list[dict[str, Any]]], allr: list[dict[str, Any]], eligible: set[str]) -> list[str]:
    out = ["| variant (plató · WF · brána) | spĺňa § 6 | FP nepodmienené | FP po kroku 4 (95 % CI) | horná hranica "
           "Bonferroni ×24 | najhorší druh nuly | sila PF 1,50 / 1 000 | sila PF 1,30 / 1 000 | s / svet |",
           "|---|---|---|---|---|---|---|---|---|"]
    for v in VARIANTS2:
        s = _stats(by, v)
        adj = wilson(s["cfp"], s["cfp_n"], Z_ADJ)[2] * 100 if s["cfp_n"] else float("nan")
        w, wsid = s["worst"]
        out.append(f"| `{_vn(v)}`{' (produkcia)' if v == PROD else ''} | {'✓' if v in eligible else '✗'} | "
                   f"{s['unc_fp']}/{s['unc_n']} | {s['cfp']}/{s['cfp_n']} = {_p(s['cfp'], s['cfp_n'], digits=1)} | "
                   f"{adj:.1f} % | {w * 100:.0f} % {HARD.get(wsid, '')} | {_p(s['p150'], s['n150'])} | "
                   f"{_p(s['p130'], s['n130'])} | {_cost(allr, v):.1f} |")
    return out + [""]


def _hard(by: dict[str, list[dict[str, Any]]], variants: list[str]) -> list[str]:
    out = ["## Náročnejšie nuly — podmienene po kroku 4", "",
           "P(krok 4) = podiel svetov, ktoré prejdú krokom 4 (kandidát PLATEAU); ďalej len tieto svety. Bunka = falošné "
           "schválenie po kroku 4 v %, 95 % CI (falošné = 🟡 a skutočná čistá hodnota kandidáta v B ≤ 0).", "",
           "| nula | n | P(krok 4) | " + " | ".join(f"`{_vn(v)}`" for v in variants) + " |",
           "|---|---|---|" + "---|" * len(variants)]
    for sid, name in HARD.items():
        rs = by.get(sid, [])
        k4 = [r for r in rs if step_ok(r, "k4", PROD)]
        out.append(f"| {name} | {len(rs)} | {_rate(rs, lambda r: step_ok(r, 'k4', PROD))} | "
                   + " | ".join(_rate(k4, lambda r, v=v: _false(r, v)) for v in variants) + " |")
    hk = _hard_k4(by)
    out.append(f"| **spolu** | {sum(len(by.get(s, [])) for s in HARD)} | {len(hk)} svetov | "
               + " | ".join(_rate(hk, lambda r, v=v: _false(r, v), digits=1) for v in variants) + " |")
    out += ["", "Kde sa náročné nuly zastavili (prvý neúspešný krok po kroku 4), produkcia a vybrané varianty:", "",
            "| nula | variant | " + " | ".join(STEP_NAME[s] for s in STEPS[1:]) + " | 🟡 |", "|---|---|" + "---|" * len(STEPS)]
    for sid, name in HARD.items():
        k4 = [r for r in by.get(sid, []) if step_ok(r, "k4", PROD)]
        if not k4:
            continue
        for v in variants:
            c = collections.Counter()
            for r in k4:
                stop = next((s for s in STEPS[1:] if not step_ok(r, s, v)), "🟡")
                c[stop] += 1
            out.append(f"| {name} | `{_vn(v)}` | " + " | ".join(str(c.get(s, 0)) for s in (*STEPS[1:], "🟡")) + " |")
    return out + [""]


def _steps(by: dict[str, list[dict[str, Any]]], variants: list[str], sids: list[str]) -> list[str]:
    out = []
    for v in variants:
        out += [f"### `{_vn(v)}`{' (produkcia)' if v == PROD else ''}", "",
                "| scenár | n | " + " | ".join(STEP_NAME[s] for s in STEPS) + " | 🟡 (95 % CI) |",
                "|---|---|" + "---|" * (len(STEPS) + 1)]
        for sid in sids:
            rs = by.get(sid, [])
            if not rs:
                continue
            cells, alive = [], rs
            for s in STEPS:
                nxt = [r for r in alive if step_ok(r, s, v)]
                cells.append(f"{len(nxt) / len(rs) * 100:.0f} / {len(nxt) / len(alive) * 100:.0f}" if alive else "— / —")
                alive = nxt
            out.append(f"| {sid} | {len(rs)} | " + " | ".join(cells) + f" | {_p(len(alive), len(rs))} |")
        out.append("")
    return out


def _wf(by: dict[str, list[dict[str, Any]]]) -> list[str]:
    sids = [REF130, REF150] + sorted(s for s in by if s.startswith("stable-binary-pf1.50-") and not s.endswith("MNQ"))
    out = ["## WF — produkcia, 4 a 8 okien × tvrdá / diagnostická stabilita", "",
           "Plató `prod`. Bunka = P(🟡) v %, 95 % CI, na identických svetoch.", "",
           "| scenár | " + " | ".join(f"{s} · {g}" for s in SCHEMES for g in GATES) + " |",
           "|---|" + "---|" * (len(SCHEMES) * len(GATES))]
    for sid in sids + list(HARD):
        rs = by.get(sid, [])
        if not rs:
            continue
        name = HARD.get(sid, sid)
        out.append(f"| {name} | " + " | ".join(_rate(rs, lambda r, v=f"prod|{s}|{g}": approved(r, v))
                                               for s in SCHEMES for g in GATES) + " |")
    out += ["", "Pokrytie okien (kandidát kroku 4 na svetoch s výhodou; len počty): K, OOS obchodov na okno (medián / "
            "najmenšie okno, medián cez svety), najmenší počet obchodov jedného pozorovaného režimu v okne, dĺžka L a "
            "OOS časti.", "",
            "| scenár | schéma | K | OOS obch./okno | najmenšie okno | min. obch. režimu v okne | okien < 30 obch. | "
            "L rokov | OOS mesiacov |", "|---|---|---|---|---|---|---|---|---|"]
    from ..register import MARKETS

    for sid in sids:
        rs = [r for r in by.get(sid, []) if (r.get("steps") or {}).get("k6")]
        if not rs:
            continue
        mk = sid.rsplit("-", 1)[1]
        m = MARKETS[mk]
        from datetime import date

        l0, l1 = date.fromisoformat(m.L[0]), date.fromisoformat(m.L[1])
        oos_m = ((l1 - l0).days / 30.44) - m.wf[0]
        for s in SCHEMES:
            ks = [r["steps"]["k6"].get(s) or {} for r in rs]
            ks = [k for k in ks if k.get("K")]
            if not ks:
                continue

            def med(f: Callable[[dict[str, Any]], float], ks: list[dict[str, Any]] = ks) -> str:
                xs = [f(k) for k in ks]
                return f"{statistics.median(xs):g}"
            out.append(f"| {sid} | {s} | {med(lambda k: k['K'])} | {med(lambda k: k.get('oos_trades_med') or 0)} | "
                       f"{med(lambda k: k.get('oos_trades_min') or 0)} | "
                       f"{med(lambda k: (k.get('coverage') or {}).get('min_regime_trades') or 0)} | "
                       f"{med(lambda k: sum(1 for x in k.get('fold_trades') or [] if x < 30))} | "
                       f"{(l1 - l0).days / 365.25:.1f} | {oos_m:.0f} |")
    return out + [""]


def _plateau(by: dict[str, list[dict[str, Any]]]) -> list[str]:
    hk = _hard_k4(by)
    edge = by.get(REF130, []) + by.get(REF150, [])
    out = ["## Plató — prínos na náročnejších nulách", "",
           "Ten istý WF a brána, mení sa len krok 5. „Zastavil navyše“ = svety, ktoré by bez plató (`none`) prešli do "
           "🟡 a plató ich zastavilo: náročné nuly po kroku 4 (falošné) / referenčné výhody (stratená sila).", "",
           "| WF · brána | plató | FP po kroku 4 | sila PF 1,50 | sila PF 1,30 | zastavil navyše: nuly / výhody |",
           "|---|---|---|---|---|---|"]
    for s in SCHEMES:
        for g in GATES:
            for k5 in K5:
                v, vn = f"{k5}|{s}|{g}", f"none|{s}|{g}"
                xf = sum(1 for r in hk if _false(r, vn) and not approved(r, v))
                xp = sum(1 for r in edge if approved(r, vn) and not approved(r, v))
                out.append(f"| {s} · {g} | {k5} | {_rate(hk, lambda r, v=v: _false(r, v), digits=1)} | "
                           f"{_rate(by.get(REF150, []), lambda r, v=v: approved(r, v))} | "
                           f"{_rate(by.get(REF130, []), lambda r, v=v: approved(r, v))} | "
                           f"{'—' if k5 == 'none' else f'{xf} / {xp}'} |")
    return out + [""]


def _regime(by: dict[str, list[dict[str, Any]]], variants: list[str]) -> list[str]:
    out = ["## Režimy a plató", "",
           "`prod` = produkčné plató (zmena filtra režimu je sused), `cat` = susedia menia len numerické parametre, filter "
           "ostáva. `rfake` = výhoda v L v náhodnom režime, v B v inom (falošná); `rnull` = bez výhody s filtrom.", "",
           "| scenár | krok 4 | filter kandidáta 0/1/2/3 | plató `prod` | plató `cat` | "
           + " | ".join(f"🟡 `{_vn(v)}`" for v in variants) + " |", "|---|---|---|---|---|" + "---|" * len(variants)]
    for sid in REGIME:
        rs = by.get(sid, [])
        if not rs:
            continue
        k4 = [r for r in rs if step_ok(r, "k4", PROD)]
        c = collections.Counter(int((r.get("truth") or {}).get("cand_regf") or 0) for r in rs if "truth" in r)
        cell = (lambda r, v: _false(r, v)) if sid.startswith(("rfake", "rnull")) else approved
        out.append(f"| {sid} | {_rate(rs, lambda r: step_ok(r, 'k4', PROD))} | {'/'.join(str(c.get(i, 0)) for i in range(4))} | "
                   f"{_rate(k4, lambda r: step_ok(r, 'k5', 'prod|prod|hard'))} | "
                   f"{_rate(k4, lambda r: step_ok(r, 'k5', 'cat|prod|hard'))} | "
                   + " | ".join(_rate(rs, lambda r, v=v: cell(r, v)) for v in variants) + " |")
    return out + ["", "Pri `rfake` a `rnull` sú bunky 🟡 falošné schválenia (na všetkých svetoch, nie podmienene).", ""]


def _precision(by: dict[str, list[dict[str, Any]]]) -> list[str]:
    hk_n = len(_hard_k4(by))
    hard_n = sum(len(by.get(s, [])) for s in HARD)
    p4 = hk_n / hard_n if hard_n else float("nan")
    # 0 falošných z n → Clopper–Pearson horná hranica 1 − 0,025^(1/n) (jednostranne 97,5 %) < 1 % pri n ≥ 368
    need0 = math.ceil(math.log(0.025) / math.log(0.99))
    need_adj = math.ceil(math.log(0.05 / 2 / 24) / math.log(0.99))
    power_n = {h: math.ceil(1.959964 ** 2 * 0.8 * 0.2 / h ** 2) for h in (0.05, 0.04, 0.03)}
    return ["## Presnosť pre potvrdenie", "",
            f"- Podiel náročných núl, ktoré prejdú krokom 4: {p4 * 100:.0f} % ({hk_n} z {hard_n}).",
            f"- Aby pri 0 falošných bola horná hranica 95 % CI (Clopper–Pearson) pod 1 %, treba {need0} svetov po kroku "
            f"4, teda ≈ {math.ceil(need0 / p4) if p4 else '—'} náročných núl. Pri 1 falošnom ≈ 560 po kroku 4.",
            f"- Pri korekcii na {len(VARIANTS2)} porovnaných variantov (Bonferroni) by to bolo {need_adj} po kroku 4. "
            "Na potvrdení sa testuje **jeden** vopred zvolený variant, takže korekcia tam netreba; v pilote sa uvádza "
            "pri výbere (stĺpec „horná hranica Bonferroni“).",
            "- Sila 80 % s polovičnou šírkou 95 % CI ±5 / ±4 / ±3 b. b.: "
            + ", ".join(f"{n} svetov (±{h * 100:.0f})" for h, n in power_n.items()) + " na každú referenčnú výhodu.", ""]


def alt2_report(stage: str, rows: list[dict[str, Any]], cal: dict[str, Any]) -> str:
    from .report import _failures

    errs = [r for r in rows if "error" in r]
    ok = [r for r in rows if "error" not in r]
    by = _groups(ok)
    walls = [r["wall"] for r in ok if r.get("wall")]
    sel = select2(by)
    eligible = {v for v, _ in sel}
    top = [PROD] + [v for v, _ in sel if v != PROD][:3]
    lines = [f"# Alternatívy smernice V2 — {stage}", "",
             f"Behov {len(ok)} (chýb {len(errs)}), {sum(walls) / 3600:.2f} h jadra, medián "
             f"{statistics.median(walls) if walls else 0:.1f} s. Variantov {len(VARIANTS2)}. Všetky svety zjednoteným "
             "modelom (jedna pozícia, náklad fill v2 0,0329 R), vstupy trezoru zo snapshotu experimentu.", ""]
    lines += _failures(errs)
    lines += ["## Súhrn variantov", "",
              f"Pravidlo výberu (03_METODIKA_ALT2 § 6). Spĺňa ho {len(sel)} z {len(VARIANTS2)} variantov; poradie: "
              + (", ".join(f"`{_vn(v)}`" for v, _ in sel[:5]) or "—")
              + ". Výber z 24 variantov na tých istých svetoch je optimisticky skreslený — rozhoduje potvrdenie.", ""]
    lines += _summary(by, ok, eligible)
    lines += _hard(by, top) + _plateau(by) + _wf(by) + _regime(by, top)
    lines += ["## Kroky (kumulatívne / podmienené), trezor", "",
              "Bunka: kumulatívna P(prešli všetky kroky po tento) / podmienená P(krok | predošlé prešli), v %.", ""]
    sids = [REF130, REF150] + sorted(s for s in by if s not in (REF130, REF150) and s not in HARD and s not in UNCOND) \
        + list(HARD) + list(UNCOND)
    lines += _steps(by, top, sids)
    lines += _precision(by)
    return "\n".join(lines) + "\n"
