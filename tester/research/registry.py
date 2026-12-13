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

__all__ = ["code_version", "config_hash", "new_experiment_id", "start", "finish", "reject", "experiments",
           "family_pvalues"]

KIND = "research"
STATUSES = ("started", "done", "failed", "aborted", "rejected")


def code_version() -> str:
    """Git hash HEAD; prípona `+dirty`, keď má balík výskumu necommitnuté zmeny."""
    try:
        head = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=REPO, capture_output=True,
                              text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "tester/research"], cwd=REPO,
                               capture_output=True, text=True).stdout.strip()
    except OSError:
        return "unknown"
    return (head or "unknown") + ("+dirty" if dirty else "")


def config_hash(cfg: dict[str, Any]) -> str:
    return hashlib.sha1(json.dumps(cfg, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def new_experiment_id() -> str:
    return "rx-" + uuid.uuid4().hex[:12]


def _base(cfg: dict[str, Any]) -> dict[str, Any]:
    out = {"hypothesis": cfg.get("hypothesis_id"), "family": cfg.get("family_id"), "config_sha": config_hash(cfg)}
    if cfg.get("task"):
        out["task"] = cfg["task"]
    return out


def start(cfg: dict[str, Any], *, experiment: str, data: dict[str, Any], variants_planned: int, seed: int,
          root: Path | None = None, code: str | None = None, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """Zapíše začiatok experimentu. `data` = trh -> {timerange, data_version, files}; `extra` doplní polia úlohy."""
    return rg.append_event(cfg["hypothesis_id"], KIND, {**(extra or {}),
        **_base(cfg), "experiment": experiment, "status": "started", "data": data,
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


def family_pvalues(family: str, root: Path | None = None, *, skip: str | None = None) -> list[float]:
    """Primárne p-hodnoty skorších dokončených experimentov tej istej rodiny (všetky hypotézy v registri)."""
    out: list[float] = []
    for name in rg._hypotheses(root):
        for e in rg.events(name, KIND, root):
            if e.get("family") != family or e.get("status") != "done" or e.get("experiment") == skip:
                continue
            out += [float(p) for p in (e.get("summary") or {}).get("primary_pvalues") or []]
    return out
