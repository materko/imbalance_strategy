"""Klon registra, z ktorého automat smernice v hube commitne a pushne (`hub_data/smernica/repo`).

- Kód hubu je plytký klon, ktorý `tester.hub.update` tvrdo prepisuje, preto má register vlastný klon.
- Klon je partial (`blob:none`) a sparse len na `tester/register/`; lokálny denník registra (`.ledger.jsonl`) sa
  necommitne.
- Push ide deploy kľúčom (`ssh_key`) alebo HTTPS s tokenom v `remote`; text chyby je bez tokenu.
- Nastavenie je `hub_data/smernica/git.json`; bez neho platí nastavenie pluginu livedata (ten istý repozitár a kľúč):
  `{"remote": "git@github.com:<vlastník>/<repo>.git", "ssh_key": "deploy_key", "branch": "main",
  "author": "TradeBot hub <hub@tradebot.local>"}`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Callable

__all__ = ["RegisterRepo", "RegisterGitError", "load_config", "SUB"]

#: Register v klone.
SUB = "tester/register"
ATTEMPTS = 3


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
                 author: str = "TradeBot hub <hub@tradebot.local>", log: Callable[[str], None] | None = None) -> None:
        self.path = Path(path)
        self.remote = remote
        self.branch = branch
        self.ssh_key = Path(ssh_key) if ssh_key else None
        m = re.match(r"^\s*(.*?)\s*<([^>]+)>\s*$", author or "")
        self.name, self.email = (m.group(1) or "TradeBot hub", m.group(2)) if m else ("TradeBot hub",
                                                                                      "hub@tradebot.local")
        self._say = log or (lambda _s: None)

    @property
    def register_dir(self) -> Path:
        return self.path / SUB

    # -- git ------------------------------------------------------------------ #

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

    def ensure(self) -> None:
        """Klon na `origin/<vetva>`, ak ešte nie je."""
        if (self.path / ".git").exists():
            self._git("remote", "set-url", "origin", self.remote)
            return
        self.path.mkdir(parents=True, exist_ok=True)
        self._git("init", "-q")
        self._git("remote", "add", "origin", self.remote)
        self._git("config", "remote.origin.promisor", "true")
        self._git("config", "remote.origin.partialclonefilter", "blob:none")
        self._git("config", "core.sparseCheckout", "true")
        info = self.path / ".git" / "info"
        info.mkdir(parents=True, exist_ok=True)
        (info / "sparse-checkout").write_text(f"/{SUB}/\n", encoding="utf-8")
        (info / "exclude").write_text(".ledger.jsonl\n*.tmp\n", encoding="utf-8")
        self._git("fetch", "-q", "--filter=blob:none", "origin", self.branch)
        self._git("checkout", "-q", "-B", self.branch, f"origin/{self.branch}")
        self._git("branch", "-q", f"--set-upstream-to=origin/{self.branch}")

    def _dirty(self) -> bool:
        return bool(self._git("status", "--porcelain", "--", SUB).stdout.strip())

    def _rebase(self) -> None:
        self._git("fetch", "-q", "--filter=blob:none", "origin", self.branch)
        r = self._git("rebase", "-q", f"origin/{self.branch}", check=False)
        if r.returncode != 0:
            self._git("rebase", "--abort", check=False)
            raise RegisterGitError(_mask(f"git rebase na origin/{self.branch}: {(r.stderr or r.stdout).strip()[:400]}"))

    def _push(self) -> None:
        for attempt in range(1, ATTEMPTS + 1):
            r = self._git("push", "-q", "origin", f"HEAD:{self.branch}", check=False)
            if r.returncode == 0:
                self._git("fetch", "-q", "--filter=blob:none", "origin", self.branch, check=False)
                return
            out = r.stderr or r.stdout
            if attempt < ATTEMPTS and re.search(r"non-fast-forward|fetch first|rejected", out):
                self._say(f"register: push predbehol iný commit, skúšam znova ({attempt}/{ATTEMPTS})")
                self._rebase()
                continue
            raise RegisterGitError(_mask(f"git push: {out.strip()[:400]}"))

    def _ahead(self) -> bool:
        r = self._git("rev-list", "--count", f"origin/{self.branch}..HEAD", check=False)
        return r.returncode == 0 and r.stdout.strip() not in ("", "0")

    def sync(self) -> None:
        """Register z `origin` (nové hlavičky, k0, k_eff od vývojárov) a push commitov, ktoré ešte nie sú vonku.
        Necommitnuté zmeny registra sa najprv commitnú (zápis úlohy pred pádom hubu sa nestratí)."""
        self.ensure()
        if self._dirty():
            self.commit("Zapíš zvyšok zápisov automatu smernice po reštarte hubu, lebo zápisy registra sa nestrácajú")
            return
        self._rebase()
        if self._ahead():
            self._push()

    def refresh(self) -> None:
        """Pred výpočtom: register z `origin`, len keď v klone nič necommitnuté nie je (zápis kroku počká na commit
        kroku)."""
        self.ensure()
        if not self._dirty():
            self._rebase()
            if self._ahead():
                self._push()

    def commit(self, message: str) -> str:
        """Commit `tester/register/` a push. Vráti commit, alebo "" keď sa nič nezmenilo."""
        self.ensure()
        self._git("add", "-A", "--", SUB)
        if self._git("diff", "--cached", "--quiet", check=False).returncode == 0:
            if self._ahead():
                self._push()
            return ""
        self._git("commit", "-q", "-m", message)
        self._push()
        return self._git("rev-parse", "HEAD").stdout.strip()

    def head_files(self) -> dict[str, bytes]:
        """Register v HEAD (commitnutá podoba pre úlohu agenta), `rel` → obsah."""
        import io
        import zipfile

        self.ensure()
        r = subprocess.run(["git", "-C", str(self.path), "archive", "--format=zip", "HEAD", "--", SUB],
                           capture_output=True, timeout=300, env=self._env())
        if r.returncode != 0:
            raise RegisterGitError(_mask(f"git archive: {r.stderr.decode('utf-8', 'replace').strip()[:400]}"))
        out: dict[str, bytes] = {}
        with zipfile.ZipFile(io.BytesIO(r.stdout)) as z:
            for name in z.namelist():
                if not name.endswith("/") and name.startswith(SUB + "/"):
                    out[name[len(SUB) + 1:]] = z.read(name)
        return out
