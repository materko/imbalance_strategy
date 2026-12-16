"""Konfigurácia agenta v tomto klone (`tester/agent.json`) a jeho perzistentný stav.

```json
{
  "name": "srv-01",                 // statické meno = identita agenta na hube
  "hub_url": "https://hub.example.com:8790",
  "token": "…",                     // ten istý ako TRADEBOT_HUB_TOKEN na hube
  "role": "compute",                // compute = počíta pre hub; live = len NT8/MT5, nikdy nepočíta
  "accept": true,                   // prijíma výpočty od hubu (pri role live vždy false)
  "send": true,                     // smie posielať výpočty (cli --remote)
  "max_parallel": 4,                // koľko behov naraz (strop; jadrá si agent zistí sám)
  "heartbeat_seconds": 3,           // hub v odpovedi pošle svoj interval a agent sa mu prispôsobí
  "admin_token": ""                 // hlavný token hubu — len na webapp, ktorá spravuje live nasadenia
}
```

**Rola stroja** (`role`, docs/HUB.md „Druhy agentov"): `compute` je stroj, ktorý smie počítať
pre hub (webapp aj headless `srvnas`) — či práve prijíma, hovorí `accept`. `live` je obchodný
stroj s NinjaTraderom a MT5 (headless agent z `deploy/agent`): posiela telemetriu, zosúlaďuje
nasadenia a výpočty **nikdy** neberie, aby backtesty nezahltili stroj, na ktorom bežia
stratégie — `accept` je pri ňom vždy `false` a zapnúť sa nedá (ani z hubu, ani z webapp).

`admin_token` je hlavný (správcovský) token hubu: webapp ním posiela mutácie účtov a nasadení
(karta Live, docs/LIVE.md fáza 2b). Bez neho je karta len na čítanie. Agent, ktorý má len
počítať, ho nepotrebuje — a nemá ho mať.

Meno je **statické a jednoznačné** — hub podľa neho pozná agenta cez reštarty aj výpadky
siete a podľa neho vie, komu poslať hotový výsledok. Dvaja agenti s jedným menom sa
na hub nedostanú (druhého odmietne, kým prvý žije).

Premenné prostredia prebijú súbor (`TRADEBOT_HUB_URL`, `TRADEBOT_HUB_TOKEN`,
`TRADEBOT_HUB_NAME`, `TRADEBOT_HUB_ROLE`, `TRADEBOT_HUB_ACCEPT`, `TRADEBOT_HUB_SEND`, `TRADEBOT_HUB_MAX_PARALLEL`,
`TRADEBOT_HUB_ADMIN_TOKEN`)
— pre Docker a servery, kde sa súbor nechce písať.

Stav agenta (`tester/agent_state.json`) je oddelený od konfigurácie: čo agent **poslal**
a ešte sa mu nevrátilo, čo práve **počíta** pre hub (hub job → lokálny beh) a čo spočítal,
ale **nemal komu odovzdať**. Po reštarte agent v oboch pokračuje: čakajúce výsledky si
vyzdvihne, bežiace behy ďalej hlási. Zápis ide pod zámkom medzi procesmi: CLI pridá a doplní len svoj záznam
`sent` (`record_sent`, `update_sent`) a agent pri zápise záznamy CLI zlúči do svojho stavu (`save_state`).
"""

from __future__ import annotations

import json
import logging
import os
import socket
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from tradebot.core.atomic import file_lock, read_json, write_json_atomic
from tradebot.core.env import getenv
from tradebot.core.paths import AGENT_CONFIG, AGENT_STATE

__all__ = ["AgentConfig", "AgentState", "ROLES", "ROLE_COMPUTE", "ROLE_LIVE", "load", "save",
           "load_state", "save_state", "record_sent", "update_sent", "normalize_role"]

log = logging.getLogger(__name__)

#: Interval heartbeatu agenta. 3 s: heartbeat je lacný (malý JSON) a je to zároveň strop
#: na oneskorenie live telemetrie a pokynov z hubu (`agent_timeout` hubu ostáva 45 s).
DEFAULT_HEARTBEAT = 3

#: Rola stroja: `compute` smie počítať pre hub, `live` len ovláda platformy a nikdy nepočíta.
ROLE_COMPUTE = "compute"
ROLE_LIVE = "live"
ROLES = (ROLE_COMPUTE, ROLE_LIVE)


def normalize_role(value: Any) -> str:
    """Neznáma alebo chýbajúca rola = `compute` (starý `agent.json` ju nemá)."""
    role = str(value or "").strip().lower()
    return role if role in ROLES else ROLE_COMPUTE


@dataclass
class AgentConfig:
    name: str
    hub_url: str
    token: str = ""
    accept: bool = True
    role: str = ROLE_COMPUTE
    send: bool = True
    max_parallel: int = 0          # 0 = podľa jadier
    heartbeat_seconds: int = DEFAULT_HEARTBEAT
    #: Hlavný token hubu pre mutácie live nasadení z webapp; prázdny = karta Live len na čítanie.
    admin_token: str = ""

    def __post_init__(self) -> None:
        self.role = normalize_role(self.role)
        if self.role == ROLE_LIVE:
            self.accept = False

    @property
    def live(self) -> bool:
        return self.role == ROLE_LIVE

    def slots(self, cores: int | None = None) -> int:
        """Koľko behov naraz: strop z configu, inak jadrá stroja."""
        cores = cores or os.cpu_count() or 1
        return max(1, min(cores, self.max_parallel) if self.max_parallel else cores)

    def public(self) -> dict[str, Any]:
        """Bez tokenu — do API a na obrazovku."""
        d = asdict(self)
        d["token"] = bool(self.token)
        d["admin_token"] = bool(self.admin_token)
        return d


def _env_bool(value: str | None) -> bool | None:
    if value is None:
        return None
    return value.strip().lower() in ("1", "true", "yes", "on", "ano")


def load(path: Path | None = None) -> AgentConfig | None:
    """Config zo súboru + prostredia; `None`, keď agent nie je nastavený vôbec."""
    path = Path(path or AGENT_CONFIG)
    data: dict[str, Any] = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
    url = getenv("HUB_URL") or data.get("hub_url")
    if not url:
        return None
    name = getenv("HUB_NAME") or data.get("name") or socket.gethostname()
    accept = _env_bool(getenv("HUB_ACCEPT"))
    send = _env_bool(getenv("HUB_SEND"))
    return AgentConfig(
        name=str(name).strip(),
        hub_url=str(url).rstrip("/"),
        token=getenv("HUB_TOKEN") or str(data.get("token") or ""),
        role=normalize_role(getenv("HUB_ROLE") or data.get("role")),
        accept=bool(data.get("accept", True)) if accept is None else accept,
        send=bool(data.get("send", True)) if send is None else send,
        max_parallel=int(getenv("HUB_MAX_PARALLEL") or data.get("max_parallel") or 0),
        heartbeat_seconds=int(data.get("heartbeat_seconds") or DEFAULT_HEARTBEAT),
        admin_token=getenv("HUB_ADMIN_TOKEN") or str(data.get("admin_token") or ""),
    )


def save(cfg: AgentConfig, path: Path | None = None) -> Path:
    path = Path(path or AGENT_CONFIG)
    write_json_atomic(path, asdict(cfg))   # prerušený zápis by nechal agenta bez mena a tokenu
    return path


# --------------------------------------------------------------------------- #
# stav agenta
# --------------------------------------------------------------------------- #


@dataclass
class AgentState:
    """Čo agent poslal, čo počíta a čo nemal komu odovzdať — prežije reštart procesu.

    `sent[job_id]`  = {"kind", "note", "created", "status", "run_ids", "error"} — výpočty,
                      ktoré tento agent zadal; `status` sa dopĺňa, keď sa vrátia.
    `computing[job_id]` = {"run_id", "kind", "epochs"} — výpočty od hubu, ktoré bežia
                      v lokálnom runneri pod `run_id`. Kým sa výsledok neodovzdá, záznam
                      tu ostáva — aj cez výpadok hubu a reštart agenta.
    `undelivered[job_id]` = {"run_ids", "status", "reason", "at"} — spočítané, ale hub ich
                      už neprijal (nepozná ich, alebo ich medzitým dal inému). Behy sú
                      v histórii tohto klonu, len sa nevrátili zadávateľovi.
    """

    sent: dict[str, dict[str, Any]] = field(default_factory=dict)
    computing: dict[str, dict[str, Any]] = field(default_factory=dict)
    undelivered: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Neprázdne = súbor so stavom bol pri načítaní pokazený a stav je prázdny (text, čo sa stalo). Na disk nejde.
    recovered: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"sent": self.sent, "computing": self.computing, "undelivered": self.undelivered}


def load_state(path: Path | None = None) -> AgentState:
    path = Path(path or AGENT_STATE)
    # pokazený stav sa odloží a zaloguje: agent zabudne, čo počítal a čo má doručiť — nech je aspoň vidno prečo
    bol = path.is_file()
    data = read_json(path, None, what="stav agenta")
    if not isinstance(data, dict):
        # prázdny stav po pokazenom súbore nie je to isté ako prvý štart — agent to ohlási (audit M-HUB-10)
        return AgentState(recovered=f"stav agenta {path.name} bol pokazený a je odložený ako "
                                    f"{path.name}.corrupt-<čas>" if bol else "")
    return AgentState(sent=dict(data.get("sent") or {}), computing=dict(data.get("computing") or {}),
                      undelivered=dict(data.get("undelivered") or {}))


#: zámok stavu agenta: zápis trvá milisekundy; krátky limit a krátka doba „zámok spadnutého procesu“, aby zámok
#: zabitého CLI nebrzdil heartbeat agenta (ten zapisuje pod `_state_lock`)
_LOCK = {"timeout": 3.0, "stale": 20.0}
_UNREADABLE = object()


def _disk_state(path: Path) -> dict[str, Any] | None:
    """Stav z disku pod zámkom: `{}` bez súboru, None = súbor je, ale nedá sa prečítať (pokazený sa odloží)."""
    if not path.is_file():
        return {}
    data = read_json(path, _UNREADABLE, what="stav agenta")
    return data if isinstance(data, dict) else None


def save_state(state: AgentState, path: Path | None = None) -> Path:
    """Stav agenta na disk pod zámkom medzi procesmi (`file_lock`), atomicky (jedinečný dočasný súbor).

    Záznamy `sent` z disku sa pred zápisom zlúčia do `state` (15. 12. 2026: paralelné `cli run --remote` a agent
    webapp si stav prepisovali):
    - záznam, ktorý stav v pamäti nepozná, zapísalo CLI (`record_sent`) a doplní sa;
    - záznam, ktorý na disku vyzdvihlo CLI (`collected`, `update_sent`) a v pamäti nie, prevezme polia z disku;
    - inak má prednosť záznam v pamäti. Agent záznamy `sent` nemaže, preto zlúčenie nič zmazané nevráti."""
    path = Path(path or AGENT_STATE)
    with file_lock(path, **_LOCK):
        disk = _disk_state(path)
        if disk is None:
            log.warning("stav agenta %s sa nedá prečítať - záznamy CLI sa nezlúčia", path)
        for job_id, entry in ((disk or {}).get("sent") or {}).items():
            mine = state.sent.get(job_id)
            if mine is None:
                state.sent[job_id] = entry
            elif isinstance(entry, dict) and entry.get("collected") and not mine.get("collected"):
                mine.update(entry)
        write_json_atomic(path, state.to_dict(), indent=2, default=str)
    return path


def _update_disk(path: Path, change) -> None:
    """Zmena `sent` na disku pod zámkom; `computing` a `undelivered` ostanú, ako ich nechal agent. Súbor, ktorý sa
    nedá prečítať, sa neprepíše (záznam `sent` je len pre prehľad, stav agenta je dôležitejší)."""
    with file_lock(path, **_LOCK):
        disk = _disk_state(path)
        if disk is None:
            log.warning("stav agenta %s sa nedá prečítať - záznam výpočtu sa nezapíše", path)
            return
        sent = dict(disk.get("sent") or {})
        if not change(sent):
            return
        write_json_atomic(path, {"sent": sent, "computing": dict(disk.get("computing") or {}),
                                 "undelivered": dict(disk.get("undelivered") or {})}, indent=2, default=str)


def record_sent(job_id: str, entry: dict[str, Any], path: Path | None = None) -> Path:
    """Zápis jedného zadaného výpočtu (`sent`) z CLI pod zámkom (`_update_disk`)."""
    path = Path(path or AGENT_STATE)

    def change(sent: dict[str, Any]) -> bool:
        sent[job_id] = entry
        return True

    _update_disk(path, change)
    return path


def update_sent(job_id: str, path: Path | None = None, **fields: Any) -> Path:
    """Doplnenie polí záznamu `sent` z CLI (po vyzdvihnutí výsledku: `status`, `run_ids`, `collected`). Záznam,
    ktorý na disku nie je, sa nezakladá."""
    path = Path(path or AGENT_STATE)

    def change(sent: dict[str, Any]) -> bool:
        if not isinstance(sent.get(job_id), dict):
            return False
        sent[job_id] = {**sent[job_id], **fields}
        return True

    _update_disk(path, change)
    return path
