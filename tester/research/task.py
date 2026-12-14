"""Výskumná úloha s rozpočtom (P16, Etapa 3): automatizované experimenty, reporty a návrhy hlavičiek.

- Úloha je súbor `tester/research/tasks/<task_id>.json`; commitne sa pred prvým experimentom a potom sa nemení.
- Úloha určuje rozpočet: počet hypotéz, variantov a iterácií, obdobie, trhy, TF, premenné a pravidlo ukončenia.
- Úloha pripne kritériá (test, `min_effect`, `criteria`, kontrolné vzorky); hypotéza ich nesmie zmeniť.
- Hypotézy navrhuje AI výskumník (relácia Claude Code) ako súbory `tester/research/hypotheses/rs-*.json` s `task`.
- Kód hypotézu skontroluje proti úlohe, spustí ju cez `engine.run` a zapíše do registra s poľom `task`.
- Spotreba rozpočtu sa počíta len z registra; nový experiment, ktorý by rozpočet prekročil, sa zapíše ako `rejected`.
- Po vyčerpaní rozpočtu alebo splnení pravidla ukončenia úloha stojí a vznikne jej report.
- Z kandidáta vznikne návrh hlavičky; do `tester/register/` ho prenesie až `handoff` na pokyn používateľa.
- `handoff` hlavičku necommitne a do automatu smernice ju nezadá; to robí používateľ.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from tradebot.core.paths import RESEARCH_HYPOTHESES, RESEARCH_RUNS, RESEARCH_TASKS

from .. import register as rg
from . import construct as cs
from . import features as ft
from . import guard, registry
from . import hypothesis as hy

__all__ = ["TaskError", "load", "validate", "apply", "check_hypothesis", "usage", "status", "pending", "run", "write_report",
           "handoff"]

_ID = re.compile(r"^rt-[a-z0-9][a-z0-9_-]{0,60}$")
REQUIRED = ("task_id", "goal", "budget", "markets", "features", "criteria", "baseline", "stop")
BUDGET = ("max_hypotheses", "max_variants", "max_iterations")
#: stavy bez pokroku pre `stop.max_without_progress`
NO_PROGRESS = ("INVALID_DATA", "INSUFFICIENT_SAMPLE", "NO_EDGE_DETECTED", "COST_SENSITIVE", "UNSTABLE_EDGE")
PINNED = ("test", "min_effect")
#: polia rozhodnutia, ktoré úloha pripína ako celok (audit A1.4)
PINNED_BLOCKS = ("stability",)
#: polia, ktoré úloha pripína, keď ich má (audit A1.4)
PINNED_OPTIONAL = ("family_id", "primary_metric")


class TaskError(ValueError):
    pass


def task_path(task_id: str, directory: Path | None = None) -> Path:
    return Path(directory or RESEARCH_TASKS) / f"{task_id}.json"


def load(task_id_or_path: str | Path, directory: Path | None = None) -> tuple[dict[str, Any], Path]:
    p = Path(task_id_or_path)
    if not p.suffix:
        p = task_path(str(task_id_or_path), directory)
    try:
        t = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise TaskError(f"úloha {p}: {e}") from None
    if t.get("task_id") != p.stem:
        raise TaskError(f"`task_id` {t.get('task_id')!r} sa nezhoduje s menom súboru {p.name}")
    return t, p


def task_sha(task: dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps(task, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def validate(task: dict[str, Any]) -> list[str]:
    """Chyby úlohy (prázdny zoznam = platná)."""
    e = [f"chýba `{k}`" for k in REQUIRED if k not in task]
    if e:
        return e
    e = [f"`{k}` je slovník" for k in ("budget", "criteria", "baseline", "stability", "data")
         if (task.get(k) is not None or k in ("criteria", "baseline")) and not isinstance(task.get(k), dict)]
    if e:
        return e
    bs = task["criteria"].get("bootstrap", 1000)
    if not hy._int_ok(bs, 100):
        e.append(f"`criteria.bootstrap` {bs!r} je celé číslo ≥ 100")
    if "seed" in (task["baseline"] or {}) and not hy._int_ok(task["baseline"]["seed"], 0):
        e.append(f"`baseline.seed` {task['baseline']['seed']!r} je celé číslo ≥ 0")
    if not _ID.match(str(task["task_id"])):
        e.append("`task_id` má tvar rt-<meno>")
    b = task["budget"] or {}
    for k in BUDGET:
        if not isinstance(b.get(k), int) or b[k] < 1:
            e.append(f"`budget.{k}` je celé číslo ≥ 1")
    for m in task["markets"] or []:
        if str(m).upper() not in rg.MARKETS:
            e.append(f"trh {m!r} nie je trh §1")
    if not task["markets"]:
        e.append("`markets` je prázdne")
    tr = (task.get("data") or {}).get("timerange")
    for m in task["markets"] or []:
        try:
            guard.check(str(m).upper(), tr)
        except guard.GuardError as x:
            e.append(str(x))
    for f in task["features"] or []:
        if f != "*" and not str(f).startswith("group:") and f not in ft.REGISTRY and f not in ft.PRICE_SOURCES:
            e.append(f"neznáma premenná {f!r} v `features`")
    if not task["features"]:
        e.append("`features` je prázdne (`[\"*\"]` = všetky)")
    for k in PINNED:
        if k not in task["criteria"]:
            e.append(f"`criteria.{k}` chýba (úloha pripína test a min_effect)")
    e += hy.threshold_errors(task["criteria"], task.get("stability"), task["criteria"].get("min_effect"))
    if not (task["baseline"] or {}).get("methods"):
        e.append("`baseline.methods` je prázdne")
    else:
        e += hy.required_baselines(task["baseline"]["methods"])
    it = (task["baseline"] or {}).get("iterations", 1000)
    if isinstance(it, bool) or not isinstance(it, int) or it < 100:
        e.append(f"`baseline.iterations` {it!r} musí byť celé číslo ≥ 100")
    if "primary_metric" in task:
        try:
            if hy.parse_metric(str(task["primary_metric"]))[0] not in hy.METRICS:
                e.append(f"`primary_metric` {task['primary_metric']!r}: neznáma metrika")
        except Exception as x:
            e.append(f"`primary_metric`: {x}")
    st = task["stop"] or {}
    if "until" in st:
        try:
            date.fromisoformat(str(st["until"]))
        except ValueError:
            e.append("`stop.until` je dátum RRRR-MM-DD")
    return e


def apply(cfg: dict[str, Any], task: dict[str, Any]) -> dict[str, Any]:
    """Pripne do konfigurácie hypotézy pole `task`, obdobie, test, kritériá a kontrolné vzorky úlohy."""
    out = dict(cfg)
    out["task"] = task["task_id"]
    out["data"] = {"timerange": (task.get("data") or {}).get("timerange")}
    for k in PINNED:
        out[k] = task["criteria"][k]
    out["criteria"] = {**(cfg.get("criteria") or {}), **{k: v for k, v in task["criteria"].items() if k not in PINNED}}
    out["baseline"] = {**(cfg.get("baseline") or {}), **task["baseline"]}
    for k in PINNED_BLOCKS:
        if k in task:
            out[k] = task[k]
        else:
            out.pop(k, None)
    for k in PINNED_OPTIONAL:
        if k in task:
            out[k] = task[k]
    if task.get("timeframes") and not set(map(str, out.get("timeframes") or [])) <= set(map(str, task["timeframes"])):
        out["timeframes"] = [str(task["timeframes"][0])]
    return out


def _allowed_feature(task: dict[str, Any], name: str) -> bool:
    allow = task["features"]
    if "*" in allow or name in allow or name in ft.PRICE_SOURCES:
        return True
    f = ft.REGISTRY.get(name)
    return bool(f and f"group:{f.group}" in allow)


def _walk(node: Any, out: dict[str, set[str]]) -> None:
    if isinstance(node, dict):
        if "f" in node:
            out["features"].add(str(node["f"]))
            if node.get("market"):
                out["markets"].add(str(node["market"]).upper())
            if node.get("other"):
                out["markets"].add(str(node["other"]).upper())
        if node.get("op"):
            out["ops"].add(str(node["op"]))
        for v in node.values():
            _walk(v, out)
    elif isinstance(node, list):
        for v in node:
            _walk(v, out)
    elif isinstance(node, str) and not node.startswith("$") and (node in ft.PRICE_SOURCES or node in ft.REGISTRY):
        out["features"].add(node)                     # aj premenná zapísaná ako reťazec (audit A1.11)


def check_hypothesis(task: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    """Porušenia rozsahu úlohy hypotézou (prázdny zoznam = hypotéza patrí do úlohy)."""
    e: list[str] = []
    if cfg.get("task") != task["task_id"]:
        e.append(f"hypotéza nemá `task: {task['task_id']}`")
    allowed = {str(m).upper() for m in task["markets"]}
    used: dict[str, set[str]] = {"features": set(), "markets": set(), "ops": set()}
    for k in ("event", "event_short", "filters", "repeat", "outcome_params"):
        _walk(cfg.get(k), used)
    mk = {str(m).upper() for m in cfg.get("markets") or []} | used["markets"] | set(hy.ref_markets(cfg))
    bad = sorted(mk - allowed)
    if bad:
        e.append(f"trhy mimo úlohy: {', '.join(bad)}")
    if task.get("timeframes"):
        tfs = sorted(set(map(str, cfg.get("timeframes") or [])) - set(map(str, task["timeframes"])))
        if tfs:
            e.append(f"TF mimo úlohy: {', '.join(tfs)}")
    bad_f = sorted(f for f in used["features"] if not _allowed_feature(task, f))
    if bad_f:
        e.append(f"premenné mimo úlohy: {', '.join(bad_f)}")
    if "custom" in used["ops"] and not task.get("allow_custom"):
        e.append("vlastný operátor (`custom`) úloha nepovoľuje")
    if "signal" in used["ops"] and not task.get("allow_signal"):
        e.append("signál AOS (`signal`) úloha nepovoľuje")
    if (cfg.get("data") or {}).get("timerange") != (task.get("data") or {}).get("timerange"):
        e.append("`data.timerange` hypotézy sa nezhoduje s obdobím úlohy")
    crit = task["criteria"]
    for k in PINNED:
        if cfg.get(k) != crit[k]:
            e.append(f"`{k}` hypotézy {cfg.get(k)!r} ≠ úloha {crit[k]!r} (prahy pripína úloha)")
    for k, v in crit.items():
        if k in PINNED:
            continue
        if (cfg.get("criteria") or {}).get(k) != v:
            e.append(f"`criteria.{k}` hypotézy {(cfg.get('criteria') or {}).get(k)!r} ≠ úloha {v!r}")
    tb = task["baseline"]
    cb = cfg.get("baseline") or {}
    if sorted(cb.get("methods") or []) != sorted(tb["methods"]):
        e.append("`baseline.methods` hypotézy sa nezhodujú s úlohou")
    ci, ti = cb.get("iterations", 1000), tb.get("iterations", 1000)
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in (ci, ti)) or ci < ti:
        e.append("`baseline.iterations` hypotézy je menej ako v úlohe alebo nie je celé číslo")
    if "seed" in tb and cb.get("seed") != tb["seed"]:
        e.append("`baseline.seed` hypotézy sa nezhoduje s úlohou (nový seed nie je nová hypotéza)")
    for k in PINNED_BLOCKS:
        if (cfg.get(k) or {}) != (task.get(k) or {}):
            e.append(f"`{k}` hypotézy sa nezhoduje s úlohou (pravidlá rozhodnutia pripína úloha)")
    for k in PINNED_OPTIONAL:
        if k in task and cfg.get(k) != task[k]:
            e.append(f"`{k}` hypotézy {cfg.get(k)!r} ≠ úloha {task[k]!r} (pripína úloha)")
    pm = str(cfg.get("primary_metric", ""))
    if "primary_metric" not in task and cfg.get("direction") != "nondirectional" and \
            not pm.startswith(("net_", "cont_net_", "rev_net_")):
        e.append(f"smerová hypotéza úlohy má primárnu metriku po nákladoch (`net_*`), nie {pm!r}; "
                 "kontrola nákladov by vždy prešla (audit C.7)")
    if (cfg.get("entry") or {}).get("mode") == "signal_close":
        e.append("vstup `signal_close` je teoretický; úloha berie `next_open`, `latency` alebo `order`")
    return e


def _events(task_id: str, root: Path | None) -> list[dict[str, Any]]:
    out = []
    for name in rg._hypotheses(root):
        out += [e for e in rg.events(name, registry.KIND, root) if e.get("task") == task_id]
    out.sort(key=lambda e: str(e.get("ts") or e.get("time") or ""))
    return out


def usage(task_id: str, root: Path | None = None) -> dict[str, Any]:
    """Spotreba rozpočtu z registra: hypotézy, varianty (plánované pri štarte) a iterácie (spustené experimenty)."""
    ev = _events(task_id, root)
    started = [e for e in ev if e.get("status") == "started"]
    ends = {e["experiment"]: e for e in ev if e.get("status") in ("done", "failed", "aborted")}
    runs = []
    for s in started:
        end = ends.get(s["experiment"]) or {}
        runs.append({"hypothesis": s["hypothesis"], "experiment": s["experiment"], "config_sha": s.get("config_sha"),
                     "variants": int(s.get("variants_planned") or 0), "status": end.get("status", "started"),
                     "decision": end.get("decision"), "reason": end.get("reason"),
                     "summary": end.get("summary") or {}, "task_sha": s.get("task_sha")})
    rejected = [{"hypothesis": e["hypothesis"], "experiment": e.get("experiment"), "config_sha": e.get("config_sha"),
                 "reason": e.get("reason"), "task_gate": bool(e.get("task_gate"))}
                for e in ev if e.get("status") == "rejected"]
    return {"hypotheses": len({r["hypothesis"] for r in runs}), "variants": sum(r["variants"] for r in runs),
            "iterations": len(runs), "runs": runs, "rejected": rejected,
            "task_shas": sorted({r["task_sha"] for r in runs if r.get("task_sha")})}


def stop_reason(task: dict[str, Any], u: dict[str, Any], *, today: date | None = None) -> str | None:
    """Dôvod, prečo úloha stojí, alebo None."""
    b = task["budget"]
    st = task.get("stop") or {}
    if u["iterations"] >= b["max_iterations"]:
        return f"vyčerpané iterácie ({u['iterations']}/{b['max_iterations']})"
    if u["variants"] >= b["max_variants"]:
        return f"vyčerpané varianty ({u['variants']}/{b['max_variants']})"
    if any("rozpočet úlohy" in str(r.get("reason")) for r in u["rejected"]):
        return "ďalší experiment by prekročil rozpočet"
    if st.get("on_candidate", True) and any(r["decision"] == "RESEARCH_CANDIDATE" for r in u["runs"]):
        return "našiel sa RESEARCH_CANDIDATE"
    k = st.get("max_without_progress")
    if k:
        tail = 0
        for r in reversed(u["runs"]):
            if r["status"] == "done" and r["decision"] not in NO_PROGRESS:
                break
            tail += 1
        if tail >= int(k):
            return f"{tail} experimentov bez pokroku (stop.max_without_progress = {k})"
    if st.get("until") and (today or date.today()) > date.fromisoformat(str(st["until"])):
        return f"po termíne úlohy {st['until']}"
    return None


def pending(task: dict[str, Any], root: Path | None = None, hyp_dir: Path | None = None) -> list[Path]:
    """Hypotézy úlohy bez experimentu a bez zamietnutia úlohou (rozsah, rozpočet) s tou istou konfiguráciou.

    - Zamietnutie mimo `task run` (priamy `engine.run`, chyba načítania dát) hypotézu neuzavrie (audit C.2).
    """
    u = usage(task["task_id"], root)
    seen = {(r["hypothesis"], r["config_sha"]) for r in u["runs"]}
    seen |= {(r["hypothesis"], r["config_sha"]) for r in u["rejected"] if r["task_gate"]}
    out = []
    for p in sorted(Path(hyp_dir or RESEARCH_HYPOTHESES).glob("rs-*.json")):
        try:
            cfg = hy.load(p)
        except hy.HypothesisError:
            continue
        if cfg.get("task") == task["task_id"] and (cfg["hypothesis_id"], registry.config_hash(cfg)) not in seen:
            out.append(p)
    return out


def _planned(cfg: dict[str, Any]) -> int:
    return len(hy.variants(cfg)) * len(cfg.get("markets") or []) * len(cfg.get("timeframes") or [])


def status(task_id: str, *, root: Path | None = None, task_dir: Path | None = None,
           hyp_dir: Path | None = None) -> dict[str, Any]:
    task, _ = load(task_id, task_dir)
    u = usage(task_id, root)
    return {"task": task, "usage": u, "stop": stop_reason(task, u),
            "pending": [p.name for p in pending(task, root, hyp_dir)]}


def run(task_id: str, *, root: Path | None = None, task_dir: Path | None = None, hyp_dir: Path | None = None,
        out_dir: Path | None = None, committed=None, max_runs: int | None = None, **engine_kw: Any) -> dict[str, Any]:
    """Spustí čakajúce hypotézy úlohy v poradí mien, kým nestojí rozpočet alebo pravidlo ukončenia."""
    from . import engine

    task, tpath = load(task_id, task_dir)
    probs = validate(task)
    if probs:
        raise TaskError("úloha: " + "; ".join(probs))
    is_committed = committed or rg._committed
    if not is_committed(tpath):
        raise TaskError(f"{tpath.name} nie je commitnutý (commit pred prvým experimentom úlohy)")
    sha = task_sha(task)
    prev = usage(task_id, root)["task_shas"]
    if prev and prev != [sha]:
        raise TaskError("úloha sa zmenila po prvom experimente; zmena rozpočtu alebo prahov = nová úloha (nové ID)")
    extra = {"task": task_id, "task_sha": sha}
    done: list[dict[str, Any]] = []
    for p in pending(task, root, hyp_dir):
        u = usage(task_id, root)
        why = stop_reason(task, u)
        if why or (max_runs is not None and len(done) >= max_runs):
            break
        cfg = hy.load(p)
        if not is_committed(p):          # bez zápisu: po commite sa hypotéza spustí
            done.append({"hypothesis": cfg["hypothesis_id"], "status": "skipped", "reason": [f"{p.name} nie je commitnutý"]})
            continue
        exp = registry.new_experiment_id()
        bad = check_hypothesis(task, cfg)
        changed = registry.pinned_change(cfg, root)
        if changed:              # zápis s `task_gate`, aby sa hypotéza neopakovala (audit C.6)
            bad.append(f"hypotéza po prvom experimente zmenila {', '.join(changed)}; zmena = nová hypotéza")
        b = task["budget"]
        need = _planned(cfg)
        new_h = cfg["hypothesis_id"] not in {r["hypothesis"] for r in u["runs"]}
        if not bad:
            if u["variants"] + need > b["max_variants"]:
                bad = [f"rozpočet úlohy: {u['variants']} + {need} variantov > {b['max_variants']}"]
            elif new_h and u["hypotheses"] + 1 > b["max_hypotheses"]:
                bad = [f"rozpočet úlohy: hypotéz by bolo {u['hypotheses'] + 1} > {b['max_hypotheses']}"]
        if bad:
            registry.reject(cfg, experiment=exp, reason="; ".join(bad), root=root, extra={**extra, "task_gate": True})
            done.append({"hypothesis": cfg["hypothesis_id"], "experiment": exp, "status": "rejected", "reason": bad})
            continue
        try:
            res = engine.run(p, root=root, out_dir=out_dir, committed=committed, experiment=exp, register_extra=extra,
                             **engine_kw)
        except (engine.ResearchError, guard.GuardError) as x:
            done.append({"hypothesis": cfg["hypothesis_id"], "experiment": exp, "status": "rejected", "reason": [str(x)]})
            continue
        draft = None
        if res["decision"] == "RESEARCH_CANDIDATE":
            draft = str(cs.write_draft(Path(res["files"]["html"]).parent, root=root))
        done.append({"hypothesis": cfg["hypothesis_id"], "experiment": exp, "status": "done",
                     "decision": res["decision"], "draft": draft, "advice": hy.advice(cfg)})
    st = status(task_id, root=root, task_dir=task_dir, hyp_dir=hyp_dir)
    rep = write_report(st, out_dir=out_dir)
    return {"runs": done, "status": st, "report": str(rep)}


def _drafts(out_dir: Path, exp: str) -> str | None:
    p = out_dir / exp / "header_draft.md"
    return str(p) if p.exists() else None


def write_report(st: dict[str, Any], *, out_dir: Path | None = None) -> Path:
    """Report úlohy `research_runs/tasks/<task_id>/report.md` a `status.json` (odvodené z registra)."""
    base = Path(out_dir or RESEARCH_RUNS)
    task, u = st["task"], st["usage"]
    d = base / "tasks" / task["task_id"]
    d.mkdir(parents=True, exist_ok=True)
    b = task["budget"]
    lines = [
        f"# Výskumná úloha `{task['task_id']}`", "",
        f"Cieľ: {task['goal']}", "",
        f"Stav: **{'stojí — ' + st['stop'] if st['stop'] else 'beží'}**", "",
        "## Rozpočet", "",
        "| položka | spotreba | limit |", "|---|---|---|",
        f"| hypotézy | {u['hypotheses']} | {b['max_hypotheses']} |",
        f"| varianty | {u['variants']} | {b['max_variants']} |",
        f"| iterácie (experimenty) | {u['iterations']} | {b['max_iterations']} |", "",
        f"Trhy {', '.join(task['markets'])}; TF {', '.join(task.get('timeframes') or ['všetky'])}; obdobie "
        f"{(task.get('data') or {}).get('timerange') or 'celé L'}; premenné {', '.join(map(str, task['features']))}.", "",
        "## Experimenty", "",
        "| hypotéza | experiment | stav | rozhodnutie | varianty | report | návrh hlavičky |", "|---|---|---|---|---|---|---|",
    ]
    for r in u["runs"]:
        rep = r["summary"].get("report") or "—"
        lines.append(f"| {r['hypothesis']} | {r['experiment']} | {r['status']} | {r['decision'] or '—'} | "
                     f"{r['variants']} | {rep} | {_drafts(base, r['experiment']) or '—'} |")
    if u["rejected"]:
        lines += ["", "## Odmietnuté", "", "| hypotéza | experiment | dôvod |", "|---|---|---|"]
        lines += [f"| {r['hypothesis']} | {r['experiment']} | {r['reason']} |" for r in u["rejected"]]
    lines += ["", "## Čakajúce hypotézy", ""] + ([f"- {x}" for x in st["pending"]] or ["- žiadne"])
    cands = [r for r in u["runs"] if r["decision"] == "RESEARCH_CANDIDATE"]
    lines += ["", "## Kandidáti", ""]
    lines += [f"- {r['hypothesis']} `{r['experiment']}`: návrh {_drafts(base, r['experiment']) or 'chýba'}; "
              f"prenos `python -m tester.research task handoff {r['experiment']} <hypotéza-smernice>`" for r in cands] \
        or ["- žiadny"]
    lines += ["", "Výskum stratégiu neschvaľuje. Kandidát ide do automatu smernice až po hlavičke, ktorú schváli "
              "používateľ.", ""]
    (d / "report.md").write_text("\n".join(lines), encoding="utf-8")
    (d / "status.json").write_text(json.dumps(st, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return d / "report.md"


def _register_decision(experiment: str, root: Path | None) -> tuple[str | None, str | None]:
    """Úloha a rozhodnutie z udalosti `done` experimentu v registri."""
    for name in rg._hypotheses(root):
        for e in rg.events(name, registry.KIND, root):
            if e.get("experiment") == experiment and e.get("status") == "done":
                return e.get("task"), e.get("decision")
    return None, None


def handoff(experiment: str, hypothesis: str, *, out_dir: Path | None = None, root: Path | None = None,
            check_spec: bool = True) -> Path:
    """Prenesie upravený návrh hlavičky kandidáta do `tester/register/<hypotéza>.md` (necommitnutý, nezadaný)."""
    d = Path(out_dir or RESEARCH_RUNS) / experiment
    draft = d / "header_draft.md"
    if not draft.exists():
        raise TaskError(f"experiment {experiment} nemá návrh hlavičky {draft}")
    task_id, decision = _register_decision(experiment, root)    # stav z registra, nie zo súboru (audit A1.14)
    if decision != "RESEARCH_CANDIDATE":
        raise TaskError(f"experiment {experiment} nie je v registri RESEARCH_CANDIDATE ({decision or 'bez udalosti done'});"
                        " vynútený návrh sa neprenáša")
    if not task_id:
        raise TaskError(f"experiment {experiment} nepatrí úlohe; prenáša sa len kandidát s prahmi úlohy (audit C.3)")
    if hypothesis.startswith("rs-") or rg._jsonl(hypothesis, root).exists():
        raise TaskError(f"meno {hypothesis}: hlavička smernice nesmie mať meno výskumu ani existujúceho registra "
                        "(varianty výskumu by vypadli z N rodiny, audit A1.12)")
    text = draft.read_text(encoding="utf-8")
    if "DOPLŇ" in text:
        raise TaskError("návrh ešte obsahuje `DOPLŇ`; autor ho doplní podľa SMERNICE V2 §2")
    if not re.search(r"Príbuzné hypotézy \(§15\)\s*:\s*rs-", text):
        raise TaskError("návrh stratil riadok „Príbuzné hypotézy (§15): rs-…“ (varianty výskumu idú do N rodiny)")
    probs = rg.header_problems(text)
    if probs:
        raise TaskError("hlavička: " + "; ".join(probs))
    target = rg.header_path(hypothesis, root)
    if target.exists():
        raise TaskError(f"{target} už existuje; hlavička sa neprepisuje (nová hypotéza = nové meno)")
    target.write_text(text, encoding="utf-8")
    if check_spec:
        from ..smernica import pipeline
        try:
            pipeline.spec_of(hypothesis, root)
        except ValueError as x:
            target.unlink()
            raise TaskError(f"automat by hlavičku nepustil: {x}") from None
    return target
