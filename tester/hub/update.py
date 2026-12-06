"""Samoaktualizácia hubu: pullni kód, a keď sa zmenil, skonči — reštart ťa zdvihne nový.

    updater = Updater(state, interval=300, max_wait=0)
    updater.start()          # vlákno vedľa uvicornu

Hub v kontajneri nemá kto aktualizovať: image má kód zapečený, takže `git pull` na
hostiteľovi mu je na nič a rebuild musí niekto spustiť. Preto si kód berie z vlastného
klonu (`docker/hub-entrypoint.sh` ho vyrobí vo volume) a tento watcher ho drží aktuálny:

1. každých `interval` sekúnd **fetch + reset** na `origin/<branch>` (klon je jednorazový,
   nikto doň ručne nesiaha — preto reset, nie rebase),
2. keď sa `HEAD` zmenil, **prestane prideľovať** výpočty z fronty (`HubState.draining`) a
   čaká, **kým nič nepočíta** (žiadny výpočet v stave `assigned`, `running` ani
   `cancelling`); fronta reštart prežije v `state.json` a rozdelí ju hub na novom kóde —
   pri stále plnej fronte by sa inak hub nereštartoval nikdy,
3. potom proces **skončí** — `restart: unless-stopped` ho zdvihne na novom kóde.

**Len pluginy.** Keď nový commit mení len adresáre pluginov hubu (`tester/hub/plugins/<meno>/`) a k tomu
nanajvýš neutrálne súbory (dokumenty, testy, história behov — `tester.hub.pluginreload`), rozhranie hubu
s pluginom je rovnaké: zmenené pluginy sa načítajú znova za behu (`PluginHost.reload`), bez drainu
a reštartu, a commit sa berie ako načítaný. Keď to nejde (starý plugin nedobehne tick), ide sa po starom.

Výpadok je pár sekúnd: agenti heartbeat zopakujú a keď ich hub medzitým zabudne, sami sa
prihlásia znova (`HubAgent._heartbeat`). Čo bolo rozpočítané, nikto nestratí — stav je po
každej zmene na disku.

`max_wait` je poistka pre hub, na ktorom sa stále niečo počíta: po toľkých sekundách
čakania sa reštartuje aj tak. 0 = čakaj, koľko treba.

**Ručný drain** (`python -m tester.hub drain`, `HubState.start_drain`) je to isté bez
nového kódu — pred ručným upgradom hubu: nové výpočty idú len do fronty, bežiace dobehnú.
So `--stop` hub po dobehnutí skončí sám (`DrainWatch`); v Dockeri ho `restart:
unless-stopped` zdvihne a `hub-entrypoint.sh` si pred štartom stiahne najnovší kód.
"""

from __future__ import annotations

import logging
import os
import subprocess
import threading
import time
from typing import Any, Callable

from tradebot.core.paths import REPO

from . import gitcode
from . import protocol as P
from . import sparse
from .pluginreload import HUB_PLUGINS, changed_files, plugin_only

__all__ = ["Updater", "DrainWatch", "DEFAULT_INTERVAL"]

log = logging.getLogger(__name__)

#: Ako často sa pozrieť, či je nový kód.
DEFAULT_INTERVAL = 300.0
#: Ako často sa pozrieť, či už dobehlo, keď nový kód čaká na reštart.
PENDING_CHECK = 10.0
#: Koľko sekúnd sa čaká na slušné ukončenie, než proces skončí natvrdo.
SHUTDOWN_GRACE = 30.0
#: Stavy, pri ktorých by reštart niečo prerušil — `queued` ho prežije v `state.json`.
BUSY_STATES = P.BUSY_STATES


def fast_forward(branch: str = "main") -> dict[str, Any]:
    """`git fetch --depth 1` + `reset --hard` na `origin/<branch>`.

    Klon hubu je jednorazový (vzniká pri prvom štarte kontajnera a nikto doň nepíše),
    takže sa neriešia lokálne zmeny — a keďže je plytký, `pull --ff-only` by na ňom
    neprešiel: nový commit nemá v tomto klone spoločného predka.

    Na klone so zmenenými sledovanými súbormi (`hub serve --update` na vývojárskom klone) sa odmietne —
    `reset --hard` by necommitnuté zmeny zmazal (audit N-HUB-6). Nesledované súbory reset nechá.
    """
    try:
        st = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=str(REPO),
                            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        zmenene = [line[3:].strip() for line in st.stdout.splitlines() if line.strip()]
        if st.returncode != 0 or zmenene:
            return {"ok": False, "output": "necommitnuté zmeny, aktualizácia by ich zmazala: "
                    + (", ".join(zmenene[:5]) + (" …" if len(zmenene) > 5 else "") if zmenene
                       else (st.stderr or "").strip()[-200:])}
        # `--filter=blob:none`: keď je klon chudý (sparse-checkout, viď `hub-entrypoint.sh`),
        # nech aj aktualizácia ťahá len to, čo je vo výbere — nie 2 GB sviečok.
        f = subprocess.run(["git", "fetch", "--depth", "1", "--filter=blob:none", "origin", branch],
                           cwd=str(REPO),
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=180)
        if f.returncode != 0:
            return {"ok": False, "output": (f.stderr or f.stdout).strip()[-300:]}
        # Klon s pravidlami hubu dostane pravidlá nového commitu pred resetom — reset so starými by stiahol,
        # čo nový commit pridal mimo starého výberu (presun adresárov). Iný výber (vývojársky klon) sa nemení.
        teraz = sparse.show(repo=str(REPO))["rules"]
        nove = sparse.hub_rules_at("FETCH_HEAD", repo=str(REPO))
        if teraz and nove and teraz != nove and teraz == sparse.hub_rules_at("HEAD", repo=str(REPO)):
            a = sparse.apply(nove, filter_blobs=False, repo=str(REPO))
            if not a["ok"]:
                return {"ok": False, "output": "sparse-checkout: " + a["output"][-300:]}
        r = subprocess.run(["git", "reset", "--hard", "FETCH_HEAD"], cwd=str(REPO),
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=60)
        return {"ok": r.returncode == 0, "output": (r.stdout + r.stderr).strip()[-300:]}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "output": f"{type(exc).__name__}: {exc}"}


def _quit() -> None:
    """Slušne ukonči uvicorn (SIGINT), a keby sa nechcel, natvrdo — kontajner musí spadnúť,
    inak ho `restart: unless-stopped` nezdvihne na novom kóde."""
    import signal

    def natvrdo() -> None:
        time.sleep(SHUTDOWN_GRACE)
        log.warning("hub: server sa neukoncil do %.0f s, koncim natvrdo", SHUTDOWN_GRACE)
        os._exit(0)

    threading.Thread(target=natvrdo, name="hub-update-kill", daemon=True).start()
    try:
        signal.raise_signal(signal.SIGINT)
    except (AttributeError, OSError):  # noqa: BLE001 - keď sa signál nedá poslať, ide sa natvrdo
        os._exit(0)


class Updater:
    def __init__(self, state: Any, *, interval: float = DEFAULT_INTERVAL, branch: str = "main",
                 max_wait: float = 0.0, clock: Callable[[], float] = time.time,
                 pull: Callable[[], dict[str, Any]] | None = None,
                 version: Callable[[], str] | None = None,
                 quit: Callable[[], None] = _quit,
                 changed: Callable[[str, str], list[str] | None] = changed_files) -> None:
        self.state = state
        self.interval = max(30.0, float(interval))
        self.branch = branch
        self.max_wait = max(0.0, float(max_wait))
        self.clock = clock
        self.pull = pull or (lambda: fast_forward(self.branch))
        self.version = version or gitcode.version
        self.quit = quit
        self.changed = changed
        self.start_version = self.version()
        #: Posledné načítanie pluginov bez reštartu: {"version", "plugins", "at"}.
        self.reloaded: dict[str, Any] | None = None
        #: Nový commit, na ktorý sa čaká, a odkedy sa naň čaká.
        self.pending: str | None = None
        self.pending_since: float | None = None
        self.last_error: str | None = None
        self._cakam_hlasene = False
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, name="hub-update", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.wait(PENDING_CHECK if self.pending else self.interval):
            try:
                if self.tick():
                    return
            except Exception as exc:  # noqa: BLE001 - aktualizácia nesmie zhodiť hub
                self.last_error = f"{type(exc).__name__}: {exc}"
                log.warning("hub: aktualizacia zlyhala: %s", self.last_error)

    # -- jeden krok --------------------------------------------------------- #

    def busy(self) -> list[str]:
        """Výpočty, ktoré by reštart prerušil (fronta ho prežije v `state.json`). Príkaz automatu smernice reštart
        nepreruší (agent ho dopočíta a odovzdá po reštarte) — čakať naň by hodiny brzdilo celú frontu."""
        if hasattr(self.state, "busy"):
            return self.state.busy()
        return [j["id"] for j in self.state.jobs.values()
                if j["status"] in BUSY_STATES]

    def tick(self) -> bool:
        """Jedno kolo; `True`, keď sa hub ide reštartovať."""
        if self.pending is None:
            r = self.pull()
            self.last_error = None if r.get("ok") else str(r.get("output") or "")
            if self.last_error:
                log.warning("hub: git fetch zlyhal: %s", self.last_error)
            nova = self.version()
            if not nova or nova == self.start_version:
                return False
            if self._reload_plugins(self.start_version, nova):
                self.start_version = nova
                return False
            self.pending, self.pending_since = nova, self.clock()
            log.info("hub: novy kod %s -> %s", self.start_version or "?", nova)
        cakaju = self.busy()
        if cakaju and not self._cakalo_sa_dost():
            if not self._cakam_hlasene:
                log.info("hub: novy kod %s caka, kym dobehne %d vypoctov", self.pending, len(cakaju))
                self._cakam_hlasene = True
            return False
        log.info("hub: restartujem sa na kod %s%s", self.pending,
                 f" (necakalo sa na {len(cakaju)} vypoctov)" if cakaju else "")
        self.quit()
        return True

    def _reload_plugins(self, old: str, new: str) -> bool:
        """Commit mení len pluginy (+ neutrálne súbory)? Načítaj ich znova a vráť True — reštart netreba."""
        host = getattr(self.state, "plugins", None)
        if host is None or not old:
            return False
        mena = plugin_only(self.changed(old, new), HUB_PLUGINS)
        if mena is None:
            return False
        if mena and not host.reload(mena):
            return False
        self.reloaded = {"version": new, "plugins": sorted(mena), "at": self.clock()}
        log.info("hub: novy kod %s -> %s meni len pluginy %s — nacitane bez restartu", old, new,
                 ", ".join(sorted(mena)) or "(nic na nacitanie)")
        return True

    def _cakalo_sa_dost(self) -> bool:
        if not self.max_wait or self.pending_since is None:
            return False
        return self.clock() - self.pending_since >= self.max_wait

    def public(self) -> dict[str, Any]:
        return {"version": self.start_version, "pending": self.pending,
                "waiting_for": len(self.busy()) if self.pending else 0,
                "interval_seconds": self.interval, "branch": self.branch,
                "last_error": self.last_error, "plugins_reloaded": self.reloaded}


def from_env(state: Any) -> "Updater | None":
    """Watcher podľa prostredia: `TRADEBOT_HUB_UPDATE` = minúty (0 alebo prázdne = vypnuté),
    `TRADEBOT_HUB_UPDATE_MAX_WAIT` = minúty čakania na dobehnutie (0 = koľko treba),
    `TRADEBOT_HUB_BRANCH` = vetva (default main)."""
    from tradebot.core.env import getenv

    try:
        minuty = float(getenv("HUB_UPDATE") or 0)
    except ValueError:
        return None
    if minuty <= 0:
        return None
    try:
        cakanie = float(getenv("HUB_UPDATE_MAX_WAIT") or 0)
    except ValueError:
        cakanie = 0.0
    return Updater(state, interval=minuty * 60, max_wait=cakanie * 60,
                   branch=(getenv("HUB_BRANCH") or "main").strip())


class DrainWatch:
    """Ručný drain so `stop`: keď nič nepočíta, hub skončí (`quit`). Beží vždy vedľa
    uvicornu a bez drainu nerobí nič."""

    def __init__(self, state: Any, *, poll: float = PENDING_CHECK,
                 quit: Callable[[], None] = _quit) -> None:
        self.state = state
        self.poll = float(poll)
        self.quit = quit
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is None or not self._thread.is_alive():
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, name="hub-drain", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _loop(self) -> None:
        while not self._stop.wait(self.poll):
            try:
                if self.tick():
                    return
            except Exception as exc:  # noqa: BLE001 - strážca nesmie zhodiť hub
                log.warning("hub: drain zlyhal: %s: %s", type(exc).__name__, exc)

    def tick(self) -> bool:
        """`True`, keď hub ide skončiť."""
        drain = getattr(self.state, "drain", None)
        if not drain or not drain.get("stop") or self.state.busy():
            return False
        log.info("hub: drain hotovy, nic nepocita — koncim (fronta %d vypoctov ostava v state.json)",
                 sum(1 for j in self.state.jobs.values() if j["status"] == "queued"))
        self.quit()
        return True
