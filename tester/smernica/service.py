"""Služba automatu smernice na hube (`python -m tester.smernica serve`).

- Beží vo vlastnom klone repozitára s `tester/agent.json` (agent bez výpočtov, `accept` vypnuté).
- Každé kolo: `git pull`, úloha z hubu (`/api/smernica/claim`), automat (`Pipeline`) s výpočtami na hube (`--remote`).
- Nový kód z GitHubu (aj nová verzia smernice) = služba sa spustí znova a pokračuje na tej istej úlohe.
- Hlavičku zo zadania zapíše do registra a commitne pred prvým behom; hlavička, ktorá v registri už je a líši sa,
  znamená novú hypotézu a úloha skončí ⏳ bez behu.
- Chyba príkazu (hub alebo sieť dole) nechá úlohu bežať; ďalšie kolo pokračuje od toho istého kroku.
- Zrušená úloha (hub na postup odpovie 409) zastaví automat pred ďalším krokom; zápisy v registri ostávajú.
"""

from __future__ import annotations

import hashlib
import logging
import os
import subprocess
import sys
import time
from typing import Any, Callable
from urllib.parse import quote

from tradebot.core.paths import REGISTER_DIR, REPO

from .pipeline import Pipeline, git_committer

__all__ = ["serve", "handle", "sync_code", "Cancelled"]

log = logging.getLogger(__name__)


def _git(*a: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True, encoding="utf-8", check=check)


def sync_code() -> bool:
    """Stiahne `origin/main`. True = zmenil sa kód mimo registra a dokumentov (služba sa má spustiť znova)."""
    _git("fetch", "-q", "origin", "main")
    if _git("rev-list", "--count", "HEAD..origin/main").stdout.strip() in ("", "0"):
        return False
    files = [f for f in _git("diff", "--name-only", "HEAD", "origin/main").stdout.splitlines() if f]
    _git("pull", "-q", "--rebase", "origin", "main")
    reg = str(REGISTER_DIR.resolve().relative_to(REPO.resolve())).replace("\\", "/") + "/"
    return any(not f.startswith(reg) and not f.startswith("docs/") and not f.endswith(".md") for f in files)


class Cancelled(Exception):
    """Úloha už u tohto automatu nebeží (zrušená alebo prevzatá inde)."""


def _post(client: Any, path: str, body: dict[str, Any] | None = None) -> Any:
    return client.http.post(path, body or {})


def _gone(exc: Exception) -> bool:
    return getattr(exc, "status", None) in (404, 409)


def _header(task: dict[str, Any], committer: Callable[[str], None] | None, root=None) -> str | None:
    """Hlavička zo zadania v registri; vráti dôvod, prečo sa úloha nespustí, inak None."""
    from .. import register as rg

    path = rg.header_path(task["hypothesis"], root)
    text = task.get("header") or ""
    if path.exists():
        mine = hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
        theirs = hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()
        if mine != theirs:
            return "hlavička v registri sa líši od zadania — zmena hlavičky po prvom behu = nová hypotéza"
        return None
    problems = rg.header_problems(text)
    if problems:
        return "hlavička neprešla: " + "; ".join(problems)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    if committer is not None:
        committer(f"Pridaj hlavičku hypotézy {task['hypothesis']} zo zadania agenta {task.get('submitter')} cez hub, "
                  "lebo automat smernice ladí len hypotézu s hlavičkou commitnutou pred prvým behom")
    return None


def handle(client: Any, task: dict[str, Any], *, pipeline_factory: Callable[..., Pipeline] = Pipeline,
           committer: Callable[[str], None] | None = git_committer, root=None) -> dict[str, Any]:
    """Jedna úloha: hlavička, automat, postup a koniec na hube. Vráti výsledok (`Outcome.to_dict()`)."""
    tid, worker = task["id"], client.name
    hyp = task["hypothesis"]

    def finish(status: str, step: str, reason: str, verdict: str | None = None) -> None:
        try:
            _post(client, f"/api/smernica/{tid}/finish", {"worker": worker, "status": status, "step": step,
                                                           "reason": reason, "verdict": verdict})
        except Exception as exc:  # noqa: BLE001 - zrušená úloha alebo hub dole: výsledok je v registri
            log.warning("smernica %s: koniec sa neodoslal: %s", hyp, exc)

    why = _header(task, committer, root)
    if why:
        finish("stop", "hlavička", why)
        return {"hypothesis": hyp, "status": "stop", "step": "hlavička", "reason": why}

    def progress(step: str, done: int, total: int) -> None:
        try:
            _post(client, f"/api/smernica/{tid}/progress", {"worker": worker, "step": step, "done": done,
                                                             "total": total})
        except Exception as exc:  # noqa: BLE001 - hub dole: postup sa ukáže pri ďalšom kroku
            if _gone(exc):
                raise Cancelled(str(exc)) from exc
            log.warning("smernica %s: postup sa neodoslal: %s", hyp, exc)

    try:
        p = pipeline_factory(hyp, remote=True, committer=committer, progress=progress, root=root)
    except ValueError as exc:
        finish("stop", "hlavička", str(exc))
        return {"hypothesis": hyp, "status": "stop", "step": "hlavička", "reason": str(exc)}
    try:
        out = p.run()
    except Cancelled as exc:
        log.info("smernica %s: úloha %s je zrušená (%s)", hyp, tid, exc)
        return {"hypothesis": hyp, "status": "cancelled", "step": None, "reason": str(exc)}
    if out.status == "error":
        try:
            _post(client, f"/api/smernica/{tid}/progress", {"worker": worker, "step": out.step, "done": out.done,
                                                             "total": out.total, "error": out.reason})
        except Exception as exc:  # noqa: BLE001
            log.warning("smernica %s: chyba sa neodoslala: %s", hyp, exc)
    else:
        finish(out.status, out.step, out.reason, out.verdict)
    return out.to_dict()


def serve(*, once: bool = False, interval: float = 60.0, client: Any = None) -> int:
    """Slučka služby. `once` = jedno kolo (test, cron)."""
    from ..hub.robustjob import hub_client

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    client = client or hub_client()
    while True:
        try:
            if sync_code() and not once:
                log.info("smernica: nový kód z GitHubu, služba sa spúšťa znova")
                os.execv(sys.executable, [sys.executable, "-m", "tester.smernica", "serve", "--interval",
                                          str(interval)])
        except subprocess.CalledProcessError as exc:
            log.warning("smernica: git pull zlyhal (%s) — pokračujem na súčasnom kóde", (exc.stderr or "").strip())
        try:
            task = (_post(client, f"/api/smernica/claim?worker={quote(client.name)}") or {}).get("task")
        except Exception as exc:  # noqa: BLE001 - hub dole: ďalšie kolo
            log.warning("smernica: hub nedostupný: %s", exc)
            task = None
        out: dict[str, Any] = {}
        if task:
            out = handle(client, task)
            log.info("smernica %s: %s pri %s — %s", out.get("hypothesis"), out.get("status"), out.get("step"),
                     out.get("reason"))
        if once:
            return 0
        if not task or (out.get("status") == "error"):
            time.sleep(interval)
