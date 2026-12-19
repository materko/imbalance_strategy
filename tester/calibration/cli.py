"""Kalibrácia smernice: plán, behy s checkpointom a report.

    PY -m tester.calibration plan --stage pilot              # koľko behov a čoho
    PY -m tester.calibration run --stage pilot --jobs 2      # pokračuje tam, kde skončil (runs.jsonl)
    PY -m tester.calibration report --stage pilot            # report.md v adresári experimentu

Seedy: kalibračné 0 … 999 999 (pilot a ladenie metodiky), potvrdzovacie od 1 000 000 (stage `confirm`, len na
konečné čísla — výsledky z nich sa na ladenie metodiky nepoužívajú). Experiment beží v `CALIBRATION_WORK/<stage>/`;
pred a po behu sa porovná hash produkčného registra (`tester/register/`) a pri zmene sa beh označí ako neplatný.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .world import Scenario

CAL_SEED_BASE = 0
CONFIRM_SEED_BASE = 1_000_000
PF_LEVELS = (1.00, 1.10, 1.20, 1.25, 1.30, 1.50, 1.75, 2.00)
TRADE_COUNTS = (150, 300, 600, 1000, 2000)
FAMILIES = ("binary", "garch", "regime")
OTHER_KINDS = ("plateau", "twopeak", "degrade", "regime", "narrow", "spike")
#: pilot 2 (13. 12. 2026): experimenty k plató, stabilite, kúskom WF a T2
PLATEAU_KINDS = ("null", "stable", "plateau", "narrow", "spike")
OVERLAPS = (None, 0.7, 0.5, 0.3)
WIDTHS = (0.10, 0.18, 0.30)
CHUNKS = (6, 3, 2, 1)
T2_SCN = (("stable", 1.50, 600), ("stable", 2.00, 600), ("stable", 1.25, 1000), ("null", None, 600))
OTHER_PF = (1.25, 1.50, 2.00)
BUDGETS = (17, 37, 75, 150, 300, 500, 1000)
#: trh -> kúskov WF: MGC 2, BTC 3, MNQ 4, 6E 8, ES 17
FOLD_MARKETS = ("MGC", "BTC", "MNQ", "6E", "ES")

#: počty behov na bunku: plná dávka (presnosť z metodiky) a pilot (~6 % rozpočtu)
SIZES = {
    "full": {"null": 600, "power": 250, "search_world": 5, "search_opt": 20, "wf": 200, "stab": 200},
    "confirm": {"null": 600, "power": 250, "search_world": 5, "search_opt": 20, "wf": 200, "stab": 200},
    "pilot": {"null": 40, "power": 12, "search_world": 3, "search_opt": 6, "wf": 20, "stab": 20},
    "pilot2": {"null": 40, "power": 12, "search_world": 3, "search_opt": 6, "wf": 20, "stab": 20,
               "plateau": 20, "stab2": 20, "folds": 20, "t2": 10},
    #: alternatívy smernice (14. 12. 2026): obmedzený pilot, `alt` = celá cesta so všetkými variantmi na svete
    "alt1": {"alt_null": 40, "alt_power": 20, "alt_t2": 8},
    #: ALT2 (schválenie 14. 12. 2026): náročnejšie nuly, 100 svetov na referenčnú výhodu, varianty prod/K4/K8 ×
    #: tvrdá/diagnostická stabilita, plató pri režimoch; všetko zjednoteným modelom (= emulátor v T2 alt1)
    "alt2": {"alt_null": 40, "alt_hard": 100, "alt_ref": 100, "alt_power": 40, "alt_market": 20},
    #: nezávislé potvrdenie `prod · K8 · diag` (05_PLAN_POTVRDENIA.md); skupiny a pravidlá v `confirm_alt.GROUPS`
    "confirm_alt": {"groups": 23},
    #: výskumná fáza E0 (08_METODIKA_E0.md): prepočet trezoru na svetoch confirm_alt + 400 nových bez skorého konca
    "e0": {"new": 400},
    #: výskumná fáza E1 (10_METODIKA_E1.md): vzorky trezoru so známou populačnou výhodou, presná nulová časť, zhoda s E0
    "e1": {"power": 1000, "null": 2000, "null_precise": 2_000_000, "mix_reps": 5},
    #: výskumná fáza E2 a E2-AC (16_METODIKA_E2.md): degradácia výhody (9 režimov × 11 úrovní), sériová závislosť
    "e2": {"power": 200, "protect": 400, "ac": 170},     # len popis; plán je v e2.plan() (POWER_N, PROTECT_N, AC_N)
    #: nezávislé doplnenie regime_trans T 1,00 na nových seedoch (22_METODIKA_E2RT.md); plán v e2rt.plan()
    "e2rt": {"worlds": 700},
    #: výskumná fáza E1H (26_METODIKA_E1H.md): odolné t-štatistiky na vzorkách trezoru; plán v e1h.plan()
    "e1h": {"null": 2_000_000, "power": 20_000, "boot": 5_000},
    #: výskumná fáza E1R (29_METODIKA_E1R.md): FWER a FDR rodiny hypotéz trezoru; plán v e1r.plan()
    "e1r": {"fwer": 40_000, "alt": 10_000, "validate": 200_000},
    #: výskumná fáza E3-A a E3-B (37_METODIKA_E3AB.md): sila a ochrana podľa N, PF a trhu s rozdielnou históriou
    "e3": {"power": 100, "null": 400},
    #: výskumná fáza E5 (41_METODIKA_E5.md): filtre degradácie; e5 = sady vývoj a výber, e5c = potvrdenie
    "e5": {"worlds": 10_800},
    "e5c": {"worlds": 5_400},
    #: výskumná fáza E3-C (52_METODIKA_E3C.md): profily TF, závislosť, rodiny, nízka frekvencia, dĺžka histórie, náklady
    "e3c": {"jobs": 38_000},
    #: dymový beh E3-C (vrstvená vzorka plánu, seedy 4 970 000+; `e3c.smoke_plan`)
    "e3c_smoke": {"jobs": 311},
    #: výskumná fáza E4 (56_METODIKA_E4.md v2): optimizmus výberu parametrov; e4 = výberová sada, e4c = potvrdenie
    "e4": {"jobs": 16_920},
    "e4c": {"jobs": "podľa 57_E4_VYBER.json (5 400 bez víťazného výberu, 12 600 s ním)"},
    #: dymový beh E4 (vrstvená vzorka plánu aj potvrdenia, seedy 4 995 000+; `e4.smoke_plan`)
    "e4_smoke": {"jobs": 153},
}
#: stage s plnou izoláciou (commitnutá metodika, odtlačok v každom riadku, bez --limit, worktree)
ISOLATED_STAGES = ("confirm_alt", "e0", "e1", "e2", "e2rt", "e1h", "e1r", "e3", "e5", "e5c", "e3c", "e4", "e4c")
ALT2_SCHEMES = ("prod", "K4", "K8")
#: náklad fill v2 MNQ v R zmeraný emulátorom (1 R = 50 bodov × 10 kontraktov); zjednotený rýchly model T2
EMU_COST_R = 0.0329
ALT_PER_YEAR = 300


def _trades_per_year(market: str, per_year: float) -> int:
    from ..register import MARKETS
    from datetime import date

    m = MARKETS[market]
    years = (date.fromisoformat(m.L[1]) - date.fromisoformat(m.L[0])).days / 365.25
    return int(round(per_year * years))


def build_jobs(stage: str) -> list[dict[str, Any]]:
    n = SIZES[stage]
    base = CONFIRM_SEED_BASE if stage == "confirm" else CAL_SEED_BASE
    jobs: list[dict[str, Any]] = []
    if stage == "confirm_alt":
        from .confirm_alt import plan

        return plan(_load_runs(stage))
    if stage == "e0":
        from tradebot.core.paths import CALIBRATION_WORK

        from .e0 import plan as e0_plan

        return e0_plan(Path(CALIBRATION_WORK) / "e0" / "inputs" / "confirm_alt_runs.jsonl")
    if stage == "e1":
        from tradebot.core.paths import CALIBRATION_WORK

        from .e1 import plan as e1_plan

        return e1_plan(Path(CALIBRATION_WORK) / "e1" / "inputs" / "e0_runs.jsonl")
    if stage == "e2":
        from .e2 import plan as e2_plan

        return e2_plan()
    if stage == "e2rt":
        from .e2rt import plan as e2rt_plan

        return e2rt_plan()
    if stage == "e3":
        from .e3 import plan as e3_plan

        return e3_plan()
    if stage == "e3c":
        from .e3c import plan as e3c_plan

        return e3c_plan()
    if stage == "e3c_smoke":
        from .e3c import smoke_plan

        return smoke_plan()
    if stage in ("e4", "e4c", "e4_smoke"):
        from . import e4

        return {"e4": e4.plan, "e4c": e4.conf_plan, "e4_smoke": e4.smoke_plan}[stage]()
    if stage in ("e5", "e5c"):
        from .e5 import plan as e5_plan

        return e5_plan(("potvrdenie",) if stage == "e5c" else ("vyvoj", "vyber"))
    if stage == "e1h":
        from .e1h import plan as e1h_plan

        return e1h_plan()
    if stage == "e1r":
        from .e1r import plan as e1r_plan

        return e1r_plan()
    if stage.startswith("alt"):
        jobs = _alt2_jobs(n, base) if stage == "alt2" else _alt_jobs(n, base)
        for j in jobs:
            j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
        return jobs
    for fam in FAMILIES:
        for tr in TRADE_COUNTS:
            s = Scenario("null", fam, None, tr)
            jobs += [{"kind": "pipeline", "scn": asdict(s), "seed": base + i} for i in range(n["null"])]
            for pf in PF_LEVELS:
                s = Scenario("stable", fam, pf, tr)
                jobs += [{"kind": "pipeline", "scn": asdict(s), "seed": base + i} for i in range(n["power"])]
        for kind in OTHER_KINDS:
            for pf in OTHER_PF:
                s = Scenario(kind, fam, pf, 600)
                jobs += [{"kind": "pipeline", "scn": asdict(s), "seed": base + i} for i in range(n["power"])]
    # časť 1: optimalizátor (MNQ, binárny, PF 1,50, 600 obchodov)
    for kind in ("stable", "plateau", "twopeak"):
        s = Scenario(kind, "binary", 1.50, 600)
        for ws in range(n["search_world"]):
            for b in BUDGETS:
                jobs += [{"kind": "search", "scn": asdict(s), "world_seed": base + ws, "budget": b,
                          "opt_seed": base + 10_000 + o} for o in range(n["search_opt"])]
    # časť 1: počet kúskov WF pri rovnakej výhode (175 obchodov za rok L), produkčný rozpočet vs. pevný 75 na kúsok
    for mk in FOLD_MARKETS:
        s = Scenario("stable", "binary", 1.50, _trades_per_year(mk, 175), mk)
        for mode in ("prod", "fixed75"):
            jobs += [{"kind": "wf", "scn": asdict(s), "seed": base + i, "epochs": None if mode == "prod" else 75,
                      "mode": mode} for i in range(n["wf"])]
    if stage == "pilot2":
        jobs += _pilot2_jobs(n, base)
    # časť 2: stabilita — stabilná výhoda vs. posun optima, so zopakovaním (iný seed, 1 000 epoch)
    for kind in ("stable", "drift") if stage != "pilot2" else ():
        s = Scenario(kind, "binary", 1.50, 600)
        jobs += [{"kind": "wf", "scn": asdict(s), "seed": base + i, "epochs": None, "mode": "stab", "extras": True}
                 for i in range(n["stab"])]
    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return jobs


def _pilot2_jobs(n: dict[str, int], base: int) -> list[dict[str, Any]]:
    jobs: list[dict[str, Any]] = []
    # bod 4: plató — tvary × prekryv obchodov susedov
    for kind in PLATEAU_KINDS:
        for ov in OVERLAPS:
            s = Scenario(kind, "binary", None if kind == "null" else 1.50, 600, overlap=ov)
            jobs += [{"kind": "plateau", "scn": asdict(s), "seed": base + i} for i in range(n["plateau"])]
    # body 6 a 8: stabilita — stabilná výhoda vs. posun optima pri rovnakej šírke, vplyv seedu optimalizátora
    for kind in ("stable", "drift", "null"):
        for w in (WIDTHS if kind != "null" else (None,)):
            s = Scenario(kind, "binary", None if kind == "null" else 1.50, 600, width=w)
            jobs += [{"kind": "stab2", "scn": asdict(s), "seed": base + i, "chunk": 6, "opt_seed": base + 50_000 + o}
                     for i in range(n["stab2"]) for o in range(2)]
    # body 7 a 8: počet kúskov WF na tých istých dátach (učenie 18 mesiacov, iné delenie OOS)
    for w in (0.18, 0.30):
        for tr in (600, 2000):
            s = Scenario("stable", "binary", 1.50, tr, width=w)
            for ch in CHUNKS:
                for mode in ("prod", "fixed75"):
                    jobs += [{"kind": "stab2", "scn": asdict(s), "seed": base + i, "chunk": ch,
                              "epochs": None if mode == "prod" else 75, "mode": mode} for i in range(n["folds"])]
    # bod 9: T2 rýchly model vs. plný emulátor
    for kind, pf, tr in T2_SCN:
        s = Scenario(kind, "binary", pf, tr)
        jobs += [{"kind": "t2", "scn": asdict(s), "seed": base + i} for i in range(n["t2"])]
    return jobs


def _alt_jobs(n: dict[str, int], base: int) -> list[dict[str, Any]]:
    """Plán pilotu alternatív (metodika `docs/audity/2026-12-14-alternativy-smernice/00_METODIKA.md`)."""
    from dataclasses import replace

    jobs: list[dict[str, Any]] = []

    def add(s: Scenario, count: int, **extra: Any) -> None:
        jobs.extend({"kind": "alt", "scn": asdict(s), "seed": base + i, **extra} for i in range(count))

    # falošné schválenie: bez hrubej výhody (dĺžka histórie, počet obchodov), bez čistej výhody, náhodné obdobia
    for tr in (600, 1000, 2000):
        add(Scenario("null", "binary", None, tr), n["alt_null"])
    for mk in ("ES", "MGC"):
        add(Scenario("null", "binary", None, _trades_per_year(mk, ALT_PER_YEAR), mk), n["alt_null"])
    add(Scenario("stable", "binary", 1.00, 1000), n["alt_null"])
    add(Scenario("rnull", "binary", None, 1000), n["alt_null"])
    # sila: PF × počet obchodov, tvary, čas, rodina, dĺžka histórie (trhy), režimy
    for pf in (1.25, 1.30, 1.50):
        for tr in (600, 1000, 2000):
            add(Scenario("stable", "binary", pf, tr), n["alt_power"])
    for kind in ("plateau", "twopeak", "narrow", "spike", "degrade", "drift", "runi", "rtrue"):
        add(Scenario(kind, "binary", 1.50, 1000), n["alt_power"])
    add(Scenario("stable", "garch", 1.50, 1000), n["alt_power"])
    for mk in ("MGC", "BTC", "6E", "ES"):
        add(Scenario("stable", "binary", 1.50, _trades_per_year(mk, ALT_PER_YEAR), mk), n["alt_power"])
    # T2: rýchly model (pôvodný), zjednotený rýchly model a plný emulátor na tých istých svetoch
    for kind, pf, tr in (("null", None, 600), ("stable", 1.50, 600), ("stable", 1.30, 1000)):
        s = Scenario(kind, "binary", pf, tr)
        add(s, n["alt_t2"], t2="fast")
        add(replace(s, cost_r=EMU_COST_R), n["alt_t2"], t2="unified")
        add(s, n["alt_t2"], t2="emu")
    return jobs


def _alt2_jobs(n: dict[str, int], base: int) -> list[dict[str, Any]]:
    """Plán ALT2 (`docs/audity/2026-12-14-alternativy-smernice/03_METODIKA_ALT2.md`). Všetky svety zjednoteným
    modelom (jedna pozícia naraz, náklad fill v2 `EMU_COST_R`); A sa kalibruje pri tom istom náklade."""
    jobs: list[dict[str, Any]] = []
    common = {"model": "unified", "schemes": list(ALT2_SCHEMES)}

    def add(s: Scenario, count: int, **extra: Any) -> None:
        jobs.extend({"kind": "alt", "scn": asdict(s), "seed": base + i, **common, **extra} for i in range(count))

    def sc(kind: str, pf: float | None, tr: int, market: str = "MNQ", family: str = "binary", **kw: Any) -> Scenario:
        return Scenario(kind, family, pf, tr, market, cost_r=EMU_COST_R, **kw)

    # pôvodné nepodmienené nuly (ako alt1)
    for tr in (600, 1000, 2000):
        add(sc("null", None, tr), n["alt_null"])
    for mk in ("ES", "MGC"):
        add(sc("null", None, _trades_per_year(mk, ALT_PER_YEAR), mk), n["alt_null"])
    add(sc("rnull", None, 1000), n["alt_null"])
    # náročnejšie nuly (bez výhody v B; reportujú sa podmienene po kroku 4)
    add(sc("null", None, 300, overlap=0.3), n["alt_hard"], epochs4=1000, label="nmax")       # náhodné maximá
    add(sc("null", None, 300), n["alt_hard"], epochs4=1000, label="ncorr")                   # korelované varianty
    add(sc("nwide", 1.40, 1000), n["alt_hard"])                                              # náhodné široké plató
    add(sc("lonly", 1.40, 1000), n["alt_hard"])                                              # výhoda len vo vývoji
    add(sc("lpart", 1.40, 1000), n["alt_hard"])                                              # len v časti vývoja
    add(sc("nacorr", None, 1000), n["alt_hard"])                                             # autokorelácia
    add(sc("null", None, 1000, family="garch"), n["alt_hard"])                               # zhluky volatility
    add(sc("rfake", 1.40, 1000), n["alt_hard"])                                              # náhodná režimová výhoda
    add(sc("stable", 1.00, 300), n["alt_hard"])                                              # nulová čistá výhoda
    # referenčné výhody
    add(sc("stable", 1.30, 1000), n["alt_ref"])
    add(sc("stable", 1.50, 1000), n["alt_ref"])
    # režimy a dĺžka histórie (trhy)
    for kind in ("runi", "rtrue"):
        add(sc(kind, 1.50, 1000), n["alt_power"])
    for mk in ("ES", "6E", "MGC", "BTC"):
        add(sc("stable", 1.50, _trades_per_year(mk, ALT_PER_YEAR), mk), n["alt_market"])
    return jobs


def _load_runs(stage: str) -> list[dict[str, Any]]:
    from tradebot.core.paths import CALIBRATION_WORK

    p = Path(CALIBRATION_WORK) / stage / "runs.jsonl"
    rows = []
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def _calib_scn(d: dict[str, Any], *, t2_unified: bool = False) -> Scenario:
    from dataclasses import replace

    s = Scenario(**d)
    if s.kind == "drift":          # posun optima: amplitúda ako pri stabilnej výhode s tým istým PF a šírkou
        s = replace(s, kind="stable")
    if t2_unified:                 # T2 zjednotený: A z pôvodného nákladu (svet je ten istý ako rýchly)
        s = replace(s, cost_r=0.05)
    return replace(s, overlap=None) if s.overlap is not None else s


def _calibrate_one(arg: tuple[dict[str, Any], bool]) -> tuple[str, dict[str, Any]]:
    from .world import calibrate

    s = _calib_scn(arg[0], t2_unified=arg[1])
    t = time.perf_counter()
    c = calibrate(s)
    c["seconds"] = time.perf_counter() - t
    return s.id, c


def _run_job(job: dict[str, Any], amps: dict[str, float]) -> dict[str, Any]:
    """Jedna úloha; pri technickej chybe sa raz zopakuje s tým istým seedom."""
    out = _run_job_once(job, amps)
    if "error" in out:
        first = out["error"]
        out = _run_job_once(job, amps)
        out["retried"] = first
    return out


def _run_job_once(job: dict[str, Any], amps: dict[str, float]) -> dict[str, Any]:
    from .experiments import plateau_job, stab_job, t2_job
    from .optaudit import search_job, wf_job
    from .pipeline import run_one

    t = time.perf_counter()
    if job["kind"].startswith("e1"):          # vzorky trezoru bez sveta (amplitúda sa nepoužíva)
        if job["kind"].startswith("e1h"):     # import len potrebnej fázy (chyba v inej fáze nerozbije túto)
            from .e1h import run_job as e1_run
        elif job["kind"].startswith("e1r"):
            from .e1r import run_job as e1_run
        else:
            from .e1 import run_job as e1_run

        try:
            out = e1_run(job)
        except Exception as e:  # noqa: BLE001
            out = {"error": f"{type(e).__name__}: {e}"}
        out.update(key=job["key"], job_kind=job["kind"], scenario=None, seconds=round(time.perf_counter() - t, 3))
        return out
    if job["kind"] in ("e3c", "e4", "e4boot"):   # E3-C a E4: amplitúdy podľa (rodina, PF, náklad) z e3c_params.json
        if job["kind"] == "e3c":
            from .e3c import run_job as e3c_run
        else:
            from .e4 import run_job as e3c_run

        try:
            out = e3c_run(job, amps)
        except Exception as e:  # noqa: BLE001
            import traceback

            out = {"error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-3000:]}
        out.update(key=job["key"], job_kind=job["kind"], scenario=None, wall=time.perf_counter() - t,
                   seed=job.get("seed"), group=job.get("group"))
        return out
    scn = Scenario(**job["scn"])
    amp = amps[_calib_scn(job["scn"], t2_unified=job.get("t2") == "unified").id]
    try:
        if job["kind"] == "e2":
            from .e2 import run_job as e2_run

            out = e2_run(job, amp)
        elif job["kind"] == "e3":
            from .e3 import run_job as e3_run

            out = e3_run(job, amp)
        elif job["kind"] == "e5":
            from .e5 import run_job as e5_run

            out = e5_run(job, amp)
        elif job["kind"] in ("vault_re", "e0new"):
            from .e0 import run_job as e0_run

            out = e0_run(job, amp)
        elif job["kind"] == "alt":
            from .alternatives import alt_job
            from .emulated import EmulatedRunner

            t2 = job.get("t2")
            out = alt_job(scn, job["seed"], amp, unified=t2 == "unified" or job.get("model") == "unified",
                          epochs4=job.get("epochs4", 200),
                          schemes=tuple(job["schemes"]) if job.get("schemes") else None,
                          early_exit=bool(job.get("early_exit")),
                          **({"runner_cls": EmulatedRunner} if t2 == "emu" else {}))
            out["t2"] = t2
            out["label"] = job.get("label")
            out["group"] = job.get("group")
        elif job["kind"] == "pipeline":
            out = run_one(scn, job["seed"], amp, stop_early=False)
        elif job["kind"] == "plateau":
            out = plateau_job(scn, job["seed"], amp)
        elif job["kind"] == "stab2":
            out = stab_job(scn, job["seed"], amp, chunk=job["chunk"], epochs=job.get("epochs"),
                           opt_seed=job.get("opt_seed"))
            out["mode"] = job.get("mode")
        elif job["kind"] == "t2":
            out = t2_job(scn, job["seed"], amp)
        elif job["kind"] == "search":
            out = search_job(scn, job["world_seed"], amp, job["budget"], job["opt_seed"])
        else:
            out = wf_job(scn, job["seed"], amp, epochs=job.get("epochs"), extras=bool(job.get("extras")))
            out["mode"] = job.get("mode")
    except Exception as e:  # noqa: BLE001 — technické zlyhanie sa zapíše zvlášť (nie je to štatistické zamietnutie)
        import traceback

        out = {"error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc()[-3000:]}
    out.update(key=job["key"], job_kind=job["kind"], scenario=scn.id, wall=time.perf_counter() - t,
               seed=job.get("seed"), group=job.get("group"))
    return out


def _worker(args: tuple[dict[str, Any], dict[str, float]]) -> dict[str, Any]:
    return _run_job(*args)


def _commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:  # noqa: BLE001
        return "?"


def _register_hash() -> str:
    from ..synth_pipeline import _register_snapshot

    return _register_snapshot()


#: stage s pevným snapshotom vstupov (vaults.json) — výpočty nečítajú meniaci sa produkčný register
SNAPSHOT_STAGES = ("alt2", "confirm_alt", "e0", "e1", "e2", "e2rt", "e1h", "e1r", "e3", "e5", "e5c", "e3c", "e3c_smoke",
                   "e4", "e4c", "e4_smoke")


def _input_snapshot(out: Path) -> dict[str, str] | None:
    """Snapshot `vaults.json` do `<experiment>/inputs/` pri prvom behu stage (pri pokračovaní ten istý);
    procesy ho čítajú cez `CALIBRATION_VAULTS` (`pipeline.market_constants`). Vráti {cesta: sha256}."""
    import hashlib
    import shutil

    if out.name not in SNAPSHOT_STAGES:
        return None
    from ..register import _vaults_path

    dst = out / "inputs" / "vaults.json"
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        if out.name in ("e0", "e1", "e2", "e2rt", "e1h", "e1r", "e3", "e5", "e5c", "e3c", "e3c_smoke", "e4", "e4c",
                        "e4_smoke"):   # ako potvrdenie
            src = out.parent / "confirm_alt" / "inputs" / "vaults.json"
            ends = sorted((out.parent / "confirm_alt").glob("meta-*-end.json"))
            want = {Path(k).name: v for k, v in (json.loads(ends[-1].read_text(encoding="utf-8")).get("inputs") or {}
                                                 ).items()} if ends else {}
            if not src.exists() or hashlib.sha256(src.read_bytes()).hexdigest() != want.get("vaults.json"):
                raise SystemExit(f"{out.name}: snapshot vaults.json potvrdenia chýba alebo nesedí s jeho meta")
            shutil.copyfile(src, dst)
        else:
            shutil.copyfile(_vaults_path(None), dst)
    os.environ["CALIBRATION_VAULTS"] = str(dst)
    snap = {str(dst): hashlib.sha256(dst.read_bytes()).hexdigest()}
    if out.name == "e0":            # vstup prepočtu trezoru = výsledky confirm_alt (kópia, sha vo vstupoch)
        src_runs = out.parent / "confirm_alt" / "runs.jsonl"
        dst_runs = out / "inputs" / "confirm_alt_runs.jsonl"
        if not dst_runs.exists():
            if not src_runs.exists():
                raise SystemExit("e0: chýba confirm_alt/runs.jsonl")
            ends = sorted((out.parent / "confirm_alt").glob("meta-*-end.json"))
            meta = json.loads(ends[-1].read_text(encoding="utf-8")) if ends else {}
            lines = [json.loads(x) for x in src_runs.read_text(encoding="utf-8").splitlines() if x.strip()]
            if len(lines) != meta.get("ok", -1) + meta.get("errors", 0) or \
                    any(r.get("code") != meta.get("code_before") for r in lines):
                raise SystemExit("e0: confirm_alt/runs.jsonl nesedí s meta potvrdenia (počet riadkov alebo odtlačok)")
            shutil.copyfile(src_runs, dst_runs)
        snap[str(dst_runs)] = hashlib.sha256(dst_runs.read_bytes()).hexdigest()
    if out.name == "e1":            # vstup kontroly zhody = výsledky E0 (kópia, sha) a kalibrácia rodín (raz, sha)
        src_runs = out.parent / "e0" / "runs.jsonl"
        dst_runs = out / "inputs" / "e0_runs.jsonl"
        if not dst_runs.exists():
            ends = sorted((out.parent / "e0").glob("meta-*-end.json"))
            meta = json.loads(ends[-1].read_text(encoding="utf-8")) if ends else {}
            lines = [json.loads(x) for x in src_runs.read_text(encoding="utf-8").splitlines() if x.strip()] \
                if src_runs.exists() else []
            if not lines or len(lines) != meta.get("ok", -1) + meta.get("errors", 0) or not meta.get("isolation_ok") \
                    or any(r.get("code") != meta.get("code_before") for r in lines):
                raise SystemExit("e1: e0/runs.jsonl chýba alebo nesedí s meta E0 (počet riadkov, izolácia, odtlačok)")
            vsha = snap[str(dst)]                  # E0 počítal s tým istým snapshotom vaults.json ako E1
            if any({Path(k).name: v for k, v in (r.get("inputs") or {}).items()}.get("vaults.json") != vsha
                   for r in lines):
                raise SystemExit("e1: riadky E0 vznikli s iným snapshotom vaults.json")
            shutil.copyfile(src_runs, dst_runs)
        snap[str(dst_runs)] = hashlib.sha256(dst_runs.read_bytes()).hexdigest()
        fam = out / "inputs" / "families.json"
        code = _code_fingerprint()
        if fam.exists() and json.loads(fam.read_text(encoding="utf-8")).get("code") != code \
                and not (out / "runs.jsonl").exists():
            fam.unlink()                # zvyšok prerušeného pokusu s iným kódom (bez riadkov) sa prepočíta
        if not fam.exists():
            from .e1 import calibrate_families

            tmp = fam.with_suffix(".tmp")
            tmp.write_text(json.dumps({**calibrate_families(), "code": code}, indent=1), encoding="utf-8")
            tmp.replace(fam)
        os.environ["CALIBRATION_E1_FAMILIES"] = str(fam)
        snap[str(fam)] = hashlib.sha256(fam.read_bytes()).hexdigest()
    if out.name == "e1h":           # kalibrácia rodín t3 a garch = presne tá z E1 (sha z koncovej meta E1)
        fam = out / "inputs" / "families.json"
        ends = sorted((out.parent / "e1").glob("meta-*-end.json"))
        want = {Path(k).name: v for k, v in (json.loads(ends[-1].read_text(encoding="utf-8")).get("inputs") or {}
                                             ).items()} if ends else {}
        if not fam.exists():
            shutil.copyfile(out.parent / "e1" / "inputs" / "families.json", fam)
        if hashlib.sha256(fam.read_bytes()).hexdigest() != want.get("families.json"):
            raise SystemExit("e1h: families.json nesedí s E1 (sha z meta E1)")
        os.environ["CALIBRATION_E1_FAMILIES"] = str(fam)
        snap[str(fam)] = hashlib.sha256(fam.read_bytes()).hexdigest()
    if out.name == "e1r":           # rodiny trhov a marginály E1 — pripravené raz z commitnutých vstupov (sha)
        inp = out / "inputs" / "e1r_inputs.json"
        if not inp.exists():
            from .e1r import prepare

            ends = sorted((out.parent / "e1").glob("meta-*-end.json"))
            meta_e1 = json.loads(ends[-1].read_text(encoding="utf-8")) if ends else {}
            src_runs = out.parent / "e1" / "runs.jsonl"
            lines = sum(1 for _ in src_runs.open(encoding="utf-8")) if src_runs.exists() else -1
            if not meta_e1.get("isolation_ok") or lines != meta_e1.get("ok", -2) + meta_e1.get("errors", 0):
                raise SystemExit("e1r: e1/runs.jsonl chýba alebo nesedí s meta E1")
            tmpd = out / "inputs" / "k_eff"
            tmpd.mkdir(parents=True, exist_ok=True)
            head = _commit()
            from tradebot.core.paths import REPO as _root

            dirty = subprocess.run(["git", "status", "--porcelain", "--", "tester/register"], cwd=_root,
                                   capture_output=True, text=True, check=True).stdout.strip()
            if dirty:                     # hypotézy registra sa čítajú zo stromu — musí byť ten istý ako commit
                raise SystemExit("e1r: tester/register sa líši od commitu — pripravte vstupy vo worktree")
            for mk in ("MNQ", "6E", "BTC", "MGC", "MYM"):     # rady a vaults.json z commitu, nie z pracovného stromu
                (tmpd / f"{mk}.json").write_bytes(subprocess.run(
                    ["git", "show", f"{head}:tester/register/k_eff/{mk}.json"], cwd=_root, capture_output=True,
                    check=True).stdout)
            vaults = json.loads(subprocess.run(["git", "show", f"{head}:tester/register/vaults.json"], cwd=_root,
                                               capture_output=True, check=True).stdout)
            ldiag = Path(_root) / "docs/audity/2026-12-14-alternativy-smernice/15_l_diag.json"
            data = prepare(tmpd, ldiag, src_runs, Path(_root) / "tester" / "register", vaults)
            data["sources"] = {"commit": head, "e1_runs_lines": lines,
                               "e1_runs_sha": hashlib.sha256(src_runs.read_bytes()).hexdigest(),
                               "l_diag_sha": hashlib.sha256(ldiag.read_bytes()).hexdigest()}
            tmp = inp.with_suffix(".tmp")
            tmp.write_text(json.dumps(data), encoding="utf-8")
            tmp.replace(inp)
        os.environ["CALIBRATION_E1R_INPUTS"] = str(inp)
        snap[str(inp)] = hashlib.sha256(inp.read_bytes()).hexdigest()
    if out.name in ("e5", "e5c", "e3c", "e3c_smoke"):   # amplitúdy = overená kalibrácia E3 (37 § 2), kópia so sha z koncovej meta E3
        cal = out / "calibration.json"
        if not cal.exists():
            src = out.parent / "e3" / "calibration.json"
            ends = sorted((out.parent / "e3").glob("meta-*-end.json"))
            want = {Path(k).name: v for k, v in (json.loads(ends[-1].read_text(encoding="utf-8")).get("inputs") or {}
                                                 ).items()} if ends else {}
            if not src.exists() or hashlib.sha256(src.read_bytes()).hexdigest() != want.get("calibration.json"):
                raise SystemExit(f"{out.name}: kalibrácia E3 chýba alebo nesedí s jej meta — nesmie sa prepočítať")
            shutil.copyfile(src, cal)
        snap[str(cal)] = hashlib.sha256(cal.read_bytes()).hexdigest()
    if out.name in ("e3c", "e3c_smoke", "e4", "e4c", "e4_smoke"):   # generátor, amplitúdy a profily TF (kópia so sha)
        from .e3c import PARAMS_PATH, PROFILES_PATH

        for src in (PARAMS_PATH, PROFILES_PATH):
            dst = out / "inputs" / src.name
            if not dst.exists():
                shutil.copyfile(src, dst)
            if dst.read_bytes() != src.read_bytes():
                raise SystemExit(f"e3c: {src.name} sa líši od snapshotu behu — pokračovanie odmietnuté")
            snap[str(dst)] = hashlib.sha256(dst.read_bytes()).hexdigest()
        probs = (json.loads(PARAMS_PATH.read_text(encoding="utf-8")).get("verify") or {}).get("problems")
        if probs is None or probs:
            raise SystemExit("e3c: overenie generátora chýba alebo má odchýlky: " + "; ".join((probs or ["—"])[:8]))
    if out.name == "e3" and (out / "calibration.json").exists():   # kalibrácia E3 (počíta ju beh, potom sa stráži)
        snap[str(out / "calibration.json")] = hashlib.sha256((out / "calibration.json").read_bytes()).hexdigest()
    if out.name in ("confirm_alt", "e0", "e2", "e2rt"):   # amplitúdy výhody = definícia scenárov z ALT2
        cal = out / "calibration.json"
        if not cal.exists():
            src = out.parent / ("confirm_alt" if out.name in ("e2", "e2rt") else "alt2") / "calibration.json"
            if not src.exists():
                raise SystemExit(f"{out.name}: chýba alt2/calibration.json — kalibrácia sa nesmie prepočítať")
            shutil.copyfile(src, cal)
        snap[str(cal)] = hashlib.sha256(cal.read_bytes()).hexdigest()
    if out.name == "e2":            # overenie cieľových úrovní degradácie na nezávislých svetoch (raz, sha)
        ver = out / "verify.json"
        if not ver.exists():
            from dataclasses import asdict

            from .e2 import base_scenario, verify

            amp = json.loads((out / "calibration.json").read_text(encoding="utf-8"))[
                _calib_scn(asdict(base_scenario())).id]["amp"]
            tmp = ver.with_suffix(".tmp")
            tmp.write_text(json.dumps({**verify(amp), "amp": amp}, indent=1), encoding="utf-8")
            tmp.replace(ver)
        from .e2 import verify_problems

        bad = verify_problems(json.loads(ver.read_text(encoding="utf-8")))
        if bad:                     # cieľové úrovne mimo tolerancie: beh sa nespustí (§ 8)
            raise SystemExit("e2: overenie cieľových úrovní mimo tolerancie: " + "; ".join(bad[:10]))
        snap[str(ver)] = hashlib.sha256(ver.read_bytes()).hexdigest()
    if out.name == "e2rt":          # E2-RT: amplitúda a overenie úrovní presne tie, s ktorými počítal E2 (sha z jeho meta)
        ends = sorted((out.parent / "e2").glob("meta-*-end.json"))
        want = {Path(k).name: v for k, v in (json.loads(ends[-1].read_text(encoding="utf-8")).get("inputs") or {}
                                             ).items()} if ends else {}
        ver = out / "verify.json"
        if not ver.exists():
            shutil.copyfile(out.parent / "e2" / "verify.json", ver)
        for name in ("calibration.json", "verify.json", "vaults.json"):
            f = out / ("inputs" if name == "vaults.json" else "") / name
            if hashlib.sha256(f.read_bytes()).hexdigest() != want.get(name):
                raise SystemExit(f"e2rt: {name} nesedí s E2 (sha z meta E2)")
        snap[str(ver)] = hashlib.sha256(ver.read_bytes()).hexdigest()
    return snap


def _code_fingerprint() -> str:
    """Hash **obsahu** kódu (tester/, tradebot/: *.py a *.cs, sledované aj nesledované mimo .gitignore; bez registra,
    behov a dát). Nezávisí od HEAD, takže commity automatu do registra ho nezmenia; zmena kódu áno."""
    import hashlib

    try:
        files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "--", "tester", "tradebot"],
                               capture_output=True, text=True, check=True).stdout.split("\n")
    except Exception:  # noqa: BLE001
        return "?"
    h = hashlib.sha256()
    for f in sorted(x for x in files if x.endswith((".py", ".cs")) and not x.startswith(("tester/register/",
                                                                                          "tester/runs/"))):
        p = Path(f)
        if p.is_file():
            h.update(f.encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()[:16]


#: súbory, ktoré musia byť pred štartom izolovanej stage commitnuté a bez zmien (metodika vopred)
FROZEN = {"confirm_alt": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/05_PLAN_POTVRDENIA.md"),
          "e0": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/08_METODIKA_E0.md"),
          "e1": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/10_METODIKA_E1.md",
                 "docs/audity/2026-12-14-alternativy-smernice/11_AUDIT_T_REQ.md",
                 "docs/audity/2026-12-14-alternativy-smernice/12_e1_report.py"),
          "e2": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/16_METODIKA_E2.md",
                 "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py"),
          "e2rt": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/22_METODIKA_E2RT.md",
                   "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py",
                   "docs/audity/2026-12-14-alternativy-smernice/23_e2rt_report.py"),
          "e1h": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/26_METODIKA_E1H.md",
                  "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py",
                  "docs/audity/2026-12-14-alternativy-smernice/27_e1h_report.py"),
          "e1r": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/29_METODIKA_E1R.md",
                  "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py",
                  "docs/audity/2026-12-14-alternativy-smernice/30_e1r_report.py"),
          "e3": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/37_METODIKA_E3AB.md",
                 "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py",
                 "docs/audity/2026-12-14-alternativy-smernice/38_e3_report.py"),
          "e5": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/41_METODIKA_E5.md",
                 "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py",
                 "docs/audity/2026-12-14-alternativy-smernice/43_e5_report.py"),
          "e5c": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/41_METODIKA_E5.md",
                  "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py",
                  "docs/audity/2026-12-14-alternativy-smernice/43_e5_report.py",
                  "docs/audity/2026-12-14-alternativy-smernice/44_E5_VYBER.json"),
          "e3c": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/52_METODIKA_E3C.md",
                  "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py",
                  "docs/audity/2026-12-14-alternativy-smernice/51_profily.py",
                  "docs/audity/2026-12-14-alternativy-smernice/44_E5_VYBER.json",
                  "docs/audity/2026-12-14-alternativy-smernice/53_e3c_report.py"),
          "e4": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/56_METODIKA_E4.md",
                 "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py",
                 "docs/audity/2026-12-14-alternativy-smernice/57_e4_report.py"),
          "e4c": ("tester/calibration", "docs/audity/2026-12-14-alternativy-smernice/56_METODIKA_E4.md",
                  "docs/audity/2026-12-14-alternativy-smernice/17_e2_report.py",
                  "docs/audity/2026-12-14-alternativy-smernice/57_e4_report.py",
                  "docs/audity/2026-12-14-alternativy-smernice/57_E4_VYBER.json")}


def _e5c_guard(code: str, snap: dict[str, str] | None) -> None:
    """Potvrdenie E5 (41 § 7, § 8): len s víťazom výberu, tým istým kódom a vstupmi ako stage e5."""
    sel = json.loads(Path(FROZEN["e5c"][-1]).read_text(encoding="utf-8"))
    if not sel.get("winner"):
        raise SystemExit("e5c: výber nemá prípustný filter — potvrdenie sa nespúšťa (41 § 7)")
    if sel.get("code") != code:
        raise SystemExit(f"e5c: odtlačok kódu {code} sa líši od výberu {sel.get('code')}")
    names = {Path(k).name: v for k, v in (snap or {}).items()}
    if names != sel.get("inputs"):
        raise SystemExit("e5c: vstupy (vaults.json, kalibrácia E3) sa líšia od výberu")


def _e4c_guard(code: str, snap: dict[str, str] | None) -> None:
    """Potvrdenie E4 (56 § 4.4): výber z commitnutého `57_E4_VYBER.json`, ten istý kód a vstupy ako stage e4."""
    sel = json.loads(Path(FROZEN["e4c"][-1]).read_text(encoding="utf-8"))
    if sel.get("code") != code:
        raise SystemExit(f"e4c: odtlačok kódu {code} sa líši od výberu {sel.get('code')}")
    names = {Path(k).name: v for k, v in (snap or {}).items()}
    if names != sel.get("inputs"):
        raise SystemExit("e4c: vstupy (vaults.json, generátor E3-C) sa líšia od výberu")


def _frozen_ok(stage: str = "confirm_alt") -> bool:
    r = subprocess.run(["git", "status", "--porcelain", "--", *FROZEN[stage]], capture_output=True, text=True)
    return r.returncode == 0 and not r.stdout.strip()


def cmd_run(stage: str, jobs_n: int, limit: int | None) -> int:
    import multiprocessing as mp

    import numpy
    import optuna

    from tradebot.core.paths import CALIBRATION_WORK

    out = Path(CALIBRATION_WORK) / stage
    out.mkdir(parents=True, exist_ok=True)
    runs = out / "runs.jsonl"
    if stage in ISOLATED_STAGES:
        if limit:
            raise SystemExit(f"{stage}: --limit nie je povolený (skúšobné riadky by vstúpili do plánu)")
        if not _frozen_ok(stage):
            raise SystemExit(f"{stage}: metodika alebo tester/calibration nie sú commitnuté a čisté")
        if stage == "e5c" and subprocess.run(["git", "ls-files", "--error-unmatch", FROZEN["e5c"][-1]],
                                             capture_output=True).returncode:
            raise SystemExit("e5c: zafixovaný výber 44_E5_VYBER.json nie je commitnutý (41 § 7)")
        if stage == "e4c" and subprocess.run(["git", "ls-files", "--error-unmatch", FROZEN["e4c"][-1]],
                                             capture_output=True).returncode:
            raise SystemExit("e4c: zafixovaný výber 57_E4_VYBER.json nie je commitnutý (56 § 4.4)")
        if stage not in ("confirm_alt", "e0", "e1", "e2"):     # predštartová kontrola kolízií seedov (40_AUDIT_SEEDOV)
            from .seedcheck import preflight

            probs = preflight(stage, build_jobs(stage))
            if probs:
                raise SystemExit(f"{stage}: kolízia seedov — " + "; ".join(probs))
    snap = _input_snapshot(out)
    code0 = _code_fingerprint()
    if stage in ISOLATED_STAGES and code0 == "?":
        raise SystemExit(f"{stage}: odtlačok kódu sa nedá spočítať (git)")
    if stage == "e5c":
        _e5c_guard(code0, snap)
    if stage == "e4c":
        _e4c_guard(code0, snap)
    if stage in ISOLATED_STAGES:   # pokračovanie len s tým istým kódom a vstupmi
        prev = {(r.get("code"), json.dumps(r.get("inputs"), sort_keys=True)) for r in _load_runs(stage)}
        if prev - {(code0, json.dumps(snap, sort_keys=True))}:
            raise SystemExit(f"{stage}: existujúce riadky vznikli iným kódom alebo vstupmi — pokračovanie odmietnuté")
    reg0 = _register_hash()
    meta = {"stage": stage, "commit": _commit(), "python": sys.version.split()[0], "numpy": numpy.__version__,
            "optuna": optuna.__version__, "machine": platform.node(), "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "register_hash_before": reg0, "sizes": SIZES[stage], "inputs": snap, "code_before": code0}
    meta_start = out / f"meta-{int(time.time())}.json"
    if stage != "e3":              # e3: štartová meta až po kalibrácii (zlyhanie kalibrácie nenechá meta bez konca)
        meta_start.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    adaptive = stage == "confirm_alt"     # plán je funkcia hotových výsledkov (náročné nuly do 80 po kroku 4)
    isolated_stage = stage in ISOLATED_STAGES

    def pending() -> tuple[list[dict[str, Any]], list[dict[str, Any]], int]:
        jobs = build_jobs(stage)
        done = set()
        for r in _load_runs(stage):
            if isolated_stage or "error" not in r:   # izolovaná stage: chyba po opakovaní je konečná
                done.add(r["key"])
        todo = [j for j in jobs if j["key"] not in done]
        return jobs, (todo[:limit] if limit else todo), len(done)

    jobs, todo, n_done = pending()
    print(f"{stage}: {len(jobs)} behov v pláne, hotových {n_done}, teraz {len(todo)} (procesy {jobs_n})", flush=True)
    # kalibrácia sily (raz na scenár, s cache)
    cal_path = out / "calibration.json"
    cal = json.loads(cal_path.read_text(encoding="utf-8")) if cal_path.exists() else {}
    need = {}
    for j in (x for x in jobs if "scn" in x):
        sid = _calib_scn(j["scn"], t2_unified=j.get("t2") == "unified").id
        if sid not in cal:
            need[sid] = (j["scn"], j.get("t2") == "unified")
    t0 = time.perf_counter()
    if need:
        print(f"kalibrácia sily: {len(need)} scenárov", flush=True)
        with mp.get_context("spawn").Pool(jobs_n) as pool:
            for sid, c in pool.imap_unordered(_calibrate_one, list(need.values())):
                cal[sid] = c
                cal_path.write_text(json.dumps(cal, indent=1, ensure_ascii=False), encoding="utf-8")
    amps = {k: v["amp"] for k, v in cal.items()}
    if stage in ("e3c", "e3c_smoke", "e4", "e4c", "e4_smoke"):   # amplitúdy E3-C zo snapshotu parametrov generátora
        amps.update({k: v["amp"] for k, v in json.loads((out / "inputs" / "e3c_params.json").read_text(
            encoding="utf-8"))["amps"].items()})
    if stage == "e3":              # kalibrácia PF optima musí sedieť na L aj v B (37 § 2) — inak sa beh nespustí
        bad = [f"{v['scenario']['id']} L {v['verify_L']['pf']:.3f} B {v['verify_B']['pf']:.3f}" for v in cal.values()
               if (v.get("scenario") or {}).get("pf") and any(abs(v[x]["pf"] - v["scenario"]["pf"]) > 0.02
                                                             for x in ("verify_L", "verify_B"))]
        if bad:
            raise SystemExit("e3: kalibrácia PF optima mimo tolerancie 0,02: " + "; ".join(bad[:8]))
        snap = _input_snapshot(out)          # od teraz aj sha calibration.json
        meta["inputs"] = snap                # štartová aj koncová meta (jedna dvojica na spustenie)
        meta_start.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    n_ok = n_err = 0
    rnd = 0
    interrupted = True
    changed = False
    try:
        while todo:
            rnd += 1
            if isolated_stage:
                if _code_fingerprint() != code0 or _input_snapshot(out) != snap:   # kód/vstupy pred každým kolom
                    changed = True
                    print("POZOR: kód alebo vstupy sa zmenili — ďalšie kolo sa nespustí", flush=True)
                    break
                print(f"kolo {rnd}: {len(todo)} behov", flush=True)
            with mp.get_context("spawn").Pool(jobs_n) as pool, runs.open("a", encoding="utf-8") as f:
                for i, r in enumerate(pool.imap_unordered(_worker, [(j, amps) for j in todo], chunksize=4), 1):
                    if isolated_stage or stage in ("e3c_smoke", "e4_smoke"):    # dymový beh testuje aj bránu reportu
                        r.update(code=code0, inputs=snap)
                    f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
                    f.flush()
                    n_err += "error" in r
                    n_ok += "error" not in r
                    if i % 100 == 0 or i == len(todo):
                        el = time.perf_counter() - t0
                        print(f"  {i}/{len(todo)} ({n_err} chýb), {el / 60:.1f} min, kolo zostáva "
                              f"~{el / max(1, n_ok + n_err) * (len(todo) - i) / 60:.0f} min", flush=True)
            if not adaptive or limit:
                break
            _jobs, todo, _n = pending()
        interrupted = changed
    finally:   # koncový záznam aj pri prerušení (pokračovanie potom overí ten istý odtlačok)
        reg1 = _register_hash()
        code1 = _code_fingerprint()
        snap1 = _input_snapshot(out)
        isolated = code0 == code1 and snap1 == snap and code1 != "?"
        meta.update(finished=time.strftime("%Y-%m-%dT%H:%M:%S"), register_hash_after=reg1, ok=n_ok, errors=n_err,
                    isolation_ok=reg0 == reg1 if not snap else isolated, code_after=code1,
                    interrupted=interrupted, seconds=time.perf_counter() - t0)
        (out / f"meta-{int(time.time())}-end.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    if snap:      # vstupy zo snapshotu: zmena živého registra (commity automatu) výpočty neovplyvní
        if not isolated:
            print("POZOR: kód alebo snapshot vstupov sa počas behu zmenil — beh je neplatný", flush=True)
            return 2
        print(f"hotovo: {n_ok} behov, {n_err} chýb, kód a snapshot vstupov bez zmeny"
              + ("" if reg0 == reg1 else " (živý register sa menil — nepoužíva sa)"), flush=True)
        return 0
    if reg0 != reg1:
        print("POZOR: produkčný register sa počas behu zmenil — beh je neplatný (izolácia porušená alebo commit "
              "automatu z hubu; pozri git log tester/register)", flush=True)
        return 2
    print(f"hotovo: {n_ok} behov, {n_err} chýb, izolácia registra OK", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tester.calibration", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--stage", choices=tuple(SIZES), default="pilot")
    p = sub.add_parser("run")
    p.add_argument("--stage", choices=tuple(SIZES), default="pilot")
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--limit", type=int, help="najviac toľko behov (test integrácie)")
    p = sub.add_parser("report")
    p.add_argument("--stage", choices=tuple(SIZES), default="pilot")
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        import collections

        jobs = build_jobs(a.stage)
        c = collections.Counter(j["kind"] for j in jobs)
        print(f"{a.stage}: {len(jobs)} behov — " + ", ".join(f"{k} {v}" for k, v in c.items()))
        return 0
    if a.cmd == "run":
        os.environ.setdefault("OMP_NUM_THREADS", "1")
        return cmd_run(a.stage, a.jobs, a.limit)
    from .report import write_report

    print(write_report(a.stage))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
