"""Register automatu smernice v hube: na disku pre kroky, do gitu jedným vláknom (`hub_data/smernica/`).

- Register hubu je pracovný strom klonu `repo/tester/register/`. Kroky ho čítajú a zapisujú len na disku.
- „Commitnuté“ pre pravidlá smernice (hlavička pred prvým behom, zámok trezoru a roka A) je snímka `head/`.
  Krok ju obnoví cez `publish()`; register (`tester.register.set_head_dir`) aj úlohy agentov ju čítajú bez gitu.
- Git robí len vlákno `RegisterRepo.start()`, jedna operácia po druhej:
  - commit zápisov automatu, `fetch` a rebase na `origin/<vetva>` (ručné zápisy ostatných: k0, k_eff, legacy, T6);
  - push von, aby register videli webapp a ostatné klony;
  - potom je snímka `head/` = pracovný strom (všetko je commitnuté).
- Zápisy do registra a git idú cez jeden zámok (`RegisterRepo.lock`), takže rebase nikdy nebeží počas zápisu.
- Výpadok gitu krok nezastaví; zápis odíde pri ďalšom kole vlákna.
- Kód hubu je plytký klon, ktorý `tester.hub.update` tvrdo prepisuje, preto má register vlastný klon (partial
  `blob:none`, sparse len na `tester/register/`). Lokálny denník registra (`.ledger.jsonl`) sa necommitne.
- Push ide deploy kľúčom (`ssh_key`) alebo HTTPS s tokenom v `remote`; text chyby je bez tokenu.
- Nastavenie je `hub_data/smernica/git.json`; bez neho platí nastavenie pluginu livedata (ten istý repozitár a kľúč):
  `{"remote": "git@github.com:<vlastník>/<repo>.git", "ssh_key": "deploy_key", "branch": "main",
  "author": "TradeBot hub <hub@tradebot.local>"}`.
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import threading
from pathlib import Path
from typing import Any, Callable

__all__ = ["RegisterRepo", "RegisterGitError", "load_config", "SUB"]

log = logging.getLogger(__name__)

#: Register v klone.
SUB = "tester/register"
ATTEMPTS = 3
#: Ako často vlákno gitu stiahne ručné zápisy ostatných, aj keď automat nič nezapísal.
SYNC_SECONDS = 300.0
#: Lokálny denník registra: ostáva na disku hubu, do gitu nejde a snímka `head/` ho nemá.
LEDGER = ".ledger.jsonl"


class RegisterGitError(RuntimeError):
    """Git zlyhal (sieť, práva, konflikt); text je bez tokenu."""


def _mask(text: str) -> str:
    return re.sub(r"(https?://)[^/@\s]+@", r"\1***@", str(text))


def load_config(home: Path, plugins: Path | None = None) -> dict[str, Any] | None:
    """Nastavenie gitu registra: `home/git.json`, inak config pluginu livedata. Bez `remote` None."""
    from tradebot.core.paths import HUB_PLUGINS_DIR

    for path in (Path(home) / "git.json", Path(plugins or HUB_PLUGINS_DIR) / "livedata" / "config.json"):
        try:
            c = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        remote = str(c.get("remote") or "")
        if not remote:
            continue
        key = str(c.get("ssh_key") or "")
        return {"remote": remote, "branch": str(c.get("branch") or "main"),
                "ssh_key": (Path(key) if Path(key).is_absolute() else path.parent / key) if key else None,
                "author": str(c.get("author") or "TradeBot hub <hub@tradebot.local>")}
    return None


class RegisterRepo:
    def __init__(self, path: Path, remote: str, *, branch: str = "main", ssh_key: Path | None = None,
                 author: str = "TradeBot hub <hub@tradebot.local>", head: Path | None = None,
                 log: Callable[[str], None] | None = None, sync_seconds: float = SYNC_SECONDS) -> None:
        self.path = Path(path)
        self.remote = remote
        self.branch = branch
        self.ssh_key = Path(ssh_key) if ssh_key else None
        self.head_dir = Path(head) if head else self.path.parent / "head"
        m = re.match(r"^\s*(.*?)\s*<([^>]+)>\s*$", author or "")
        self.name, self.email = (m.group(1) or "TradeBot hub", m.group(2)) if m else ("TradeBot hub",
                                                                                      "hub@tradebot.local")
        self._say = log or (lambda _s: None)
        self.sync_seconds = sync_seconds
        #: Zámok registra hubu: zápisy krokov (zlúčenie, hlavička, stav) aj git jedno po druhom.
        self.lock = threading.RLock()
        self._pending: list[str] = []
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.last_error: str | None = None
        self.last_sync: str | None = None

    @property
    def register_dir(self) -> Path:
        return self.path / SUB

    # -- disk (kroky) --------------------------------------------------------- #

    def ready(self) -> None:
        """Register na disku pred prvým krokom: klon (raz, git pod zámkom) a snímka `head/`. Register hubu potom
        číta „commitnuté“ zo snímky (`tester.register.set_head_dir`)."""
        from tester import register as rg

        with self.lock:
            if not (self.path / ".git").exists():
                self._clone()
            if not self.head_dir.is_dir():
                self._freeze()
            rg.set_head_dir(self.register_dir, self.head_dir)

    def _freeze(self) -> None:
        """Snímka `head/` = register na disku (bez denníka). Volá sa pod zámkom."""
        from tradebot.core.atomic import write_bytes_atomic

        from .job import _files

        # na mieste, súbor po súbore: čítanie snímky je tiež pod zámkom a premenovanie adresára Windows odmietne
        want = {rel: blob for rel, blob in _files(self.register_dir).items() if rel != LEDGER}
        self.head_dir.mkdir(parents=True, exist_ok=True)
        have = _files(self.head_dir)
        for rel, blob in want.items():
            if have.get(rel) != blob:
                write_bytes_atomic(self.head_dir / rel, blob)
        for rel in set(have) - set(want):
            (self.head_dir / rel).unlink(missing_ok=True)

    def publish(self, message: str) -> str:
        """„Commit“ kroku: snímka `head/` hneď (zámok platí pre ďalší výpočet), do gitu ho pošle vlákno gitu."""
        with self.lock:
            self._freeze()
            self._pending.append(message)
        self._wake.set()
        return ""

    def head_files(self) -> dict[str, bytes]:
        """Commitnutá podoba registra pre úlohu agenta (`rel` → obsah)."""
        from .job import _files

        with self.lock:
            return _files(self.head_dir)

    # -- git (len vlákno gitu) ----------------------------------------------- #

    def _env(self) -> dict[str, str] | None:
        if self.ssh_key is None:
            return None
        if not self.ssh_key.is_file():
            raise RegisterGitError(f"deploy kľúč {self.ssh_key.name} nie je")
        from tester.hub.plugins.livedata.gitpush import ssh_command

        return {**os.environ, "GIT_SSH_COMMAND": ssh_command(self.ssh_key, self.ssh_key.with_name("known_hosts"))}

    def _git(self, *args: str, check: bool = True, timeout: int = 300) -> subprocess.CompletedProcess:
        r = subprocess.run(["git", "-C", str(self.path), "-c", f"user.name={self.name}", "-c",
                            f"user.email={self.email}", *args], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, env=self._env())
        if check and r.returncode != 0:
            raise RegisterGitError(_mask(f"git {args[0]}: {(r.stderr or r.stdout).strip()[:400]}"))
        return r

    def _clone(self) -> None:
        self.path.mkdir(parents=True, exist_ok=True)
        self._git("init", "-q")
        self._git("remote", "add", "origin", self.remote)
        self._git("config", "remote.origin.promisor", "true")
        self._git("config", "remote.origin.partialclonefilter", "blob:none")
        self._git("config", "core.sparseCheckout", "true")
        info = self.path / ".git" / "info"
        info.mkdir(parents=True, exist_ok=True)
        (info / "sparse-checkout").write_text(f"/{SUB}/\n", encoding="utf-8")
        (info / "exclude").write_text(f"{LEDGER}\n*.tmp\n", encoding="utf-8")
        self._git("fetch", "-q", "--filter=blob:none", "origin", self.branch)
        self._git("checkout", "-q", "-B", self.branch, f"origin/{self.branch}")
        self._git("branch", "-q", f"--set-upstream-to=origin/{self.branch}")

    def _heal(self) -> None:
        """Zvyšky po prerušenom gite (pád hubu): zámky `*.lock`, rozbehnutý rebase alebo merge. Iný git v klone
        nebeží (git robí len toto vlákno pod zámkom), takže každý zámok je starý."""
        g = self.path / ".git"
        for p in [*g.glob("*.lock"), *(g / "refs").rglob("*.lock")]:
            try:
                p.unlink()
                self._say(f"register: zmazaný starý zámok gitu {p.relative_to(g).as_posix()}")
            except OSError:
                pass
        if (g / "rebase-merge").exists() or (g / "rebase-apply").exists():
            self._git("rebase", "--abort", check=False)
            self._say("register: zrušený nedokončený rebase")
        if (g / "MERGE_HEAD").exists():
            self._git("merge", "--abort", check=False)
        url = self._git("remote", "get-url", "origin", check=False).stdout.strip()
        if url != self.remote:
            self._git("remote", "set-url", "origin", self.remote)

    def _ahead(self) -> bool:
        r = self._git("rev-list", "--count", f"origin/{self.branch}..HEAD", check=False)
        return r.returncode == 0 and r.stdout.strip() not in ("", "0")

    def _rebase(self) -> None:
        self._git("fetch", "-q", "--filter=blob:none", "origin", self.branch)
        r = self._git("rebase", "-q", f"origin/{self.branch}", check=False)
        if r.returncode != 0:
            self._git("rebase", "--abort", check=False)
            raise RegisterGitError(_mask(f"git rebase na origin/{self.branch}: {(r.stderr or r.stdout).strip()[:400]}"))

    def _message(self, pending: list[str]) -> str:
        if len(pending) == 1:
            return pending[0]
        head = (f"Zapíš register automatu smernice ({len(pending)} zápisov krokov), lebo zápisy krokov idú do gitu "
                "jedným commitom z vlákna gitu hubu" if pending else
                "Zapíš zvyšok zápisov automatu smernice, lebo zápisy registra sa nestrácajú")
        return "\n\n".join([head, *(f"- {m}" for m in pending)])

    def sync(self) -> str:
        """Jedno kolo gitu: commit zápisov automatu, rebase na `origin`, push, snímka `head/`. Vráti commit alebo "".
        Chyba = `RegisterGitError`; zápisy ostávajú na disku a skúsia sa v ďalšom kole."""
        with self.lock:
            if not (self.path / ".git").exists():
                self._clone()
            self._heal()
            pending = list(self._pending)
            self._git("add", "-A", "--", SUB)
            commit = ""
            if self._git("diff", "--cached", "--quiet", check=False).returncode != 0:
                self._git("commit", "-q", "-m", self._message(pending))
                commit = self._git("rev-parse", "HEAD").stdout.strip()
            self._rebase()
            for attempt in range(1, ATTEMPTS + 1):
                if not self._ahead():
                    break
                r = self._git("push", "-q", "origin", f"HEAD:{self.branch}", check=False)
                if r.returncode == 0:
                    self._git("fetch", "-q", "--filter=blob:none", "origin", self.branch, check=False)
                    break
                out = r.stderr or r.stdout
                if attempt < ATTEMPTS and re.search(r"non-fast-forward|fetch first|rejected", out):
                    self._say(f"register: push predbehol iný commit, skúšam znova ({attempt}/{ATTEMPTS})")
                    self._rebase()
                    continue
                raise RegisterGitError(_mask(f"git push: {out.strip()[:400]}"))
            self._freeze()
            del self._pending[:len(pending)]
            return commit

    def start(self) -> None:
        """Vlákno gitu: kolo hneď, potom po každom `publish()` alebo raz za `sync_seconds`."""
        if self._thread is not None:
            return
        self._thread = threading.Thread(target=self._loop, name="smernica-register-git", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def _loop(self) -> None:
        from datetime import datetime, timezone

        while not self._stop.is_set():
            self._wake.clear()
            try:
                self.sync()
                self.last_error = None
                self.last_sync = datetime.now(timezone.utc).isoformat(timespec="seconds")
            except Exception as exc:  # noqa: BLE001 - git dole: zápisy ostávajú na disku, ďalšie kolo
                self.last_error = _mask(f"{type(exc).__name__}: {exc}")[:500]
                log.warning("register: git zlyhal: %s", self.last_error)
            self._wake.wait(self.sync_seconds)
