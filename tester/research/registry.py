"""Evidencia experimentov výskumu v existujúcom registri (P0, §3.2).

- Experiment je udalosť `research` v `tester/register/<hypotéza>.jsonl`; paralelný register nie je.
- Pred výpočtom sa zapíše `status: started` s rozsahom dát, verziou dát a kódu, parametrami a seedom.
- Po výpočte sa zapíše `done`, `failed` alebo `aborted` s počtom vykonaných variantov a dôvodom.
- Experiment, ktorý Data Guard alebo kontrola konfigurácie odmietne, sa zapíše ako `rejected`.
- Register je len na pridávanie, takže sa nič nemaže ani neprepisuje.
- Varianty výskumu idú do N rodiny (`tester.register.research_variants`), do rozpočtu 300 nie.
- Hypotéza výskumnej úlohy nesie pole `task`; každá udalosť ho zapíše, aby sa dal spočítať rozpočet úlohy.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import uuid
from pathlib import Path
from typing import Any

from tradebot.core.paths import REPO

from .. import register as rg

__all__ = ["CODE_PATHS", "code_version", "config_hash", "new_experiment_id", "start", "finish", "reject", "experiments",
           "family_pvalues", "pinned", "pinned_change"]

KIND = "research"
STATUSES = ("started", "done", "failed", "aborted", "rejected")


#: kód, z ktorého výskum počíta výsledok a rozhodnutie (§17.1); hypotézy a úlohy sú vstup, nie kód
CODE_PATHS = ("tester/research", ":(exclude)tester/research/hypotheses", ":(exclude)tester/research/tasks",
              "tradebot/core", "tester/register.py", "tester/overfit.py", "tester/engines.py", "tester/calendar.py",
              "tester/calendar_us.json", "tradebot/strategies/spravy/calendar.py",
              "tradebot/strategies/spravy/calendar.json")

#: prvá verzia kódu v tomto procese podľa repozitára: (HEAD, dirty); proces počíta s kódom, ktorý načítal na začiatku
_FIRST: dict[str, tuple[str, bool]] = {}


def _git(*args: str) -> str | None:
    p = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else None


def code_version() -> str:
    """Git hash HEAD; prípona `+dirty`, keď kód výskumu nemusí byť ten commit (audit A1.15, §17.1).

    - Kód sú cesty `CODE_PATHS`: výskum bez hypotéz a úloh, jadro, register, BHY, motory a kalendáre FOMC a ECB.
    - Necommitnutá hypotéza alebo úloha `+dirty` nedá; engine ju sám odmietne (`committed`).
    - Untracked súbor v kóde (napríklad nový plugin) `+dirty` dá.
    - Proces si pamätá prvú verziu: keď bola `+dirty`, ostane `+dirty` do konca procesu.
    - Keď sa HEAD počas procesu zmení a commity menia `CODE_PATHS`, verzia je `+dirty` (moduly sa znova nenačítajú).
    - Chyba gitu pri čítaní HEAD alebo stavu dá `unknown`; chyba pri porovnaní commitov dá `+dirty`.
    """
    try:
        head = _git("rev-parse", "--short=12", "HEAD")
        status = _git("status", "--porcelain", "--", *CODE_PATHS)
        if not head or status is None:
            return "unknown"
        key = str(REPO)
        first = _FIRST.setdefault(key, (head, bool(status)))
        dirty = bool(status) or first[1]
        if head != first[0] and not dirty:
            dirty = _git("diff", "--quiet", first[0], head, "--", *CODE_PATHS) is None
    except OSError:
        return "unknown"
    return head + ("+dirty" if dirty else "")


def config_hash(cfg: dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps(cfg, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def new_experiment_id() -> str:
    return "rx-" + uuid.uuid4().hex[:12]


def _base(cfg: dict[str, Any]) -> dict[str, Any]:
    out = {"hypothesis": cfg.get("hypothesis_id"), "family": cfg.get("family_id"), "config_sha": config_hash(cfg)}
    if cfg.get("task"):
        out["task"] = cfg["task"]
    return out


#: hodnota poľa pridaného do `pinned` neskôr pre zápis bez neho (`entry` od 14. 12. 2026; všetky skoršie
#: commitnuté hypotézy mali `next_open`)
_PINNED_DEFAULTS: dict[str, Any] = {"entry": {"mode": "next_open"}}
#: predvolené hodnoty vstupu podľa režimu (ten istý vstup zapísaný inak nie je zmena)
_ENTRY_DEFAULTS: dict[str, dict[str, Any]] = {"order": {"offset_atr": 0}, "latency": {"latency_minutes": 1}}


def _entry(en: Any) -> Any:
    en = en or {"mode": "next_open"}
    if not isinstance(en, dict):
        return en
    mode = en.get("mode", "next_open")
    return {**_ENTRY_DEFAULTS.get(mode, {}), **en, "mode": mode}


def pinned(cfg: dict[str, Any]) -> dict[str, Any]:
    """Polia, ktoré po prvom experimente hypotézy nesmú zmeniť: rodina, test, prahy, stabilita, metrika, vzorky, vstup."""
    bl = cfg.get("baseline") or {}
    return {"family_id": cfg.get("family_id"), "test": cfg.get("test"), "min_effect": cfg.get("min_effect"),
            "entry": _entry(cfg.get("entry")),
            "criteria": cfg.get("criteria") or {}, "stability": cfg.get("stability") or {},
            "primary_metric": cfg.get("primary_metric"), "task": cfg.get("task"),
            "baseline": {"methods": sorted(bl.get("methods") or []), "iterations": bl.get("iterations"),
                         "seed": bl.get("seed")}}


def pinned_change(cfg: dict[str, Any], root: Path | None = None) -> list[str]:
    """Polia, ktoré sa od prvého experimentu tej istej hypotézy zmenili (prázdny zoznam = bez zmeny)."""
    try:
        rg._name(str(cfg.get("hypothesis_id") or ""))
    except Exception:
        return []
    first = next((e for e in rg.events(cfg["hypothesis_id"], KIND, root) if e.get("status") == "started"), None)
    if first is None:
        return []
    old = first.get("pinned")
    if old is None:                         # skorší zápis bez `pinned`: aspoň rodina
        return ["family_id"] if first.get("family") != cfg.get("family_id") else []
    new = json.loads(json.dumps(pinned(cfg), default=str))
    old = {**_PINNED_DEFAULTS, **old}
    old["entry"] = _entry(old["entry"])
    return [k for k in new if old.get(k) != new[k]]


def start(cfg: dict[str, Any], *, experiment: str, data: dict[str, Any], variants_planned: int, seed: int,
          root: Path | None = None, code: str | None = None, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """Zapíše začiatok experimentu. `data` = trh -> {timerange, data_version, files}; `extra` doplní polia úlohy."""
    return rg.append_event(cfg["hypothesis_id"], KIND, {**(extra or {}),
        **_base(cfg), "experiment": experiment, "status": "started", "data": data, "pinned": pinned(cfg),
        "code_version": code or code_version(), "params": cfg.get("params") or {}, "markets": cfg.get("markets"),
        "timeframes": cfg.get("timeframes"), "variants_planned": int(variants_planned), "seed": int(seed),
    }, root)


def finish(cfg: dict[str, Any], *, experiment: str, status: str, variants_done: int, reason: str = "",
           decision: str | None = None, summary: dict[str, Any] | None = None,
           root: Path | None = None) -> dict[str, Any]:
    """Zapíše koniec experimentu (aj neúspešného alebo prerušeného)."""
    if status not in ("done", "failed", "aborted"):
        raise rg.RegisterError(f"koniec experimentu má stav done, failed alebo aborted, nie {status!r}")
    return rg.append_event(cfg["hypothesis_id"], KIND, {
        **_base(cfg), "experiment": experiment, "status": status, "variants_done": int(variants_done),
        "reason": reason, "decision": decision, "summary": summary or {},
    }, root)


def reject(cfg: dict[str, Any], *, experiment: str, reason: str, root: Path | None = None,
           extra: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Zapíše zamietnutý experiment. Bez platného ID hypotézy sa zapísať nedá (vráti None)."""
    hyp = cfg.get("hypothesis_id")
    try:
        rg._name(str(hyp or ""))
    except Exception:
        return None
    return rg.append_event(hyp, KIND, {**(extra or {}), **_base(cfg), "experiment": experiment, "status": "rejected",
                                       "variants_done": 0, "reason": reason}, root)


def experiments(hypothesis: str, root: Path | None = None) -> list[dict[str, Any]]:
    return rg.events(hypothesis, KIND, root)


def family_pvalues(family: str, root: Path | None = None, *, skip: str | None = None,
                   skip_config: str | None = None) -> list[float]:
    """Primárne p-hodnoty skorších experimentov tej istej rodiny (všetky hypotézy v registri).

    Berie `done` aj `failed` s p-hodnotami; opakovanie tej istej konfigurácie sa zaráta raz (audit A2.11).
    """
    out: list[float] = []
    seen: set[tuple[str, str]] = set()
    for name in rg._hypotheses(root):
        for e in rg.events(name, KIND, root):
            if e.get("family") != family or e.get("status") not in ("done", "failed") or e.get("experiment") == skip:
                continue
            pv = (e.get("summary") or {}).get("primary_pvalues")
            key = (name, str(e.get("config_sha")))
            if not pv or key in seen or (skip_config and e.get("config_sha") == skip_config):
                continue
            seen.add(key)
            out += [float(p) for p in pv]
    return out
