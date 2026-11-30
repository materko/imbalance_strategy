"""Driver platformy na strane agenta (docs/LIVE.md, fáza 2b) — jediné miesto, ktoré pozná platformu.

Hub a reconciler (`tradebot.live.apply`) pracujú s **účtami** a **nasadeniami** ako s dátami;
čo z nich urobiť na disku a v procese platformy (profil, control súbor, terminál s grafmi), vie
len driver. Jedna trieda na platformu, `load_drivers()` vráti tie, ktorých platforma na stroji je.

Účet a nasadenie prichádzajú z heartbeatu ako JSON; `Account.from_dict` / `Deployment.from_dict`
ich prevedú na dataclassy s doplnenými predvolenými hodnotami (chýbajúce pole nie je chyba).
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..routes import EXECUTOR_KIND
from ..schema import (CONTROL_MODES, DAILY_STOP_PCT, DAILY_STOP_TIME, DAILY_STOP_ZONE, SLOT_RE, instance_id,
                      instance_symbol)

__all__ = ["Account", "Deployment", "Driver", "load_drivers", "DRIVER_MODULES"]

log = logging.getLogger(__name__)

#: Moduly driverov — každý má `DRIVER` (inštancia `Driver`). Pridanie platformy = riadok sem.
DRIVER_MODULES = ("tradebot.live.drivers.mt5", "tradebot.live.drivers.ninjatrader")


@dataclass
class Account:
    id: str
    platform: str
    label: str = ""
    login: str = ""
    server: str = ""
    terminal: str = ""
    portable: bool = False
    #: Heslo, ktoré hub nesie, kým tento stroj jeho aktuálnu verziu neprevezme; po `store_secret` sa acknu.
    secret: str | None = None
    #: Verzia prihlásenia (login, server, heslo) z hubu — zmena = bežiacu inštanciu zastaviť a spustiť
    #: s novými údajmi. Prázdne = hub ju nepozná (starý hub, účet spred zavedenia) — nič sa nereštartuje.
    rev: str = ""
    raw: dict[str, Any] = field(default_factory=dict, repr=False)
    #: Len v driveri: jednotka behu v rámci účtu (MT5 — nasadenie s vlastným terminálom); prázdne = spoločná.
    unit: str = ""

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Account":
        return cls(id=str(d.get("id") or ""), platform=str(d.get("platform") or ""),
                   label=str(d.get("label") or ""), login=str(d.get("login") or ""),
                   server=str(d.get("server") or ""), terminal=str(d.get("terminal") or ""),
                   portable=bool(d.get("portable")), secret=(str(d["secret"]) if d.get("secret") else None),
                   rev=str(d.get("rev") or ""), raw=dict(d))

    @property
    def daily_stop(self) -> dict[str, Any] | None:
        """Denný stop účtu (docs/DAILY_STOP.md): `{"pct": 4, "zone": "America/New_York", "time": "18:00"}` z hubu.
        Chýbajúci záznam (starý hub, účet spred SMERNICE V2) = predvolený −4 % od 00:00 Europe/Prague; vypína ho
        len výslovné `{"on": false}` (námietka 32 A1) — vtedy None. Hodnoty overí až jadro na platforme — zlé
        nastavenie EA aj inštanciu NinjaTradera nespustí, nie ticho bez poistky."""
        d = self.raw.get("daily_stop")
        if d is False or (isinstance(d, dict) and d.get("on", True) is False):
            return None
        if not isinstance(d, dict):
            d = {}
        return {"pct": float(d.get("pct", DAILY_STOP_PCT)), "zone": str(d.get("zone") or DAILY_STOP_ZONE),
                "time": str(d.get("time") or DAILY_STOP_TIME)}


@dataclass
class Deployment:
    id: str
    account: str
    strategy: str
    symbol: str
    tf: int
    profile: str
    config: dict[str, Any] = field(default_factory=dict, repr=False)
    config_hash: str = ""
    mode: str = "enabled"
    active: bool = True
    #: Id inštancie (adresár spoolu) — hub ho odvodí; keď chýba, dopočíta ho driver (`instance_of`).
    instance: str = ""
    #: Rozlišovač v id inštancie: viac nasadení tej istej stratégie na tom istom účte, symbole a TF (iné profily).
    slot: str = ""
    #: MT5: nasadenie beží vo vlastnom (portable) termináli, nie v spoločnom termináli účtu na stroji.
    own_terminal: bool = False
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Deployment":
        try:
            tf = int(d.get("tf") or 0)
        except (TypeError, ValueError):
            tf = 0
        mode = str(d.get("mode") or "enabled")
        return cls(id=str(d.get("id") or ""), account=str(d.get("account") or ""),
                   strategy=str(d.get("strategy") or ""), symbol=str(d.get("symbol") or ""), tf=tf,
                   profile=str(d.get("profile") or ""), config=dict(d.get("config") or {}),
                   config_hash=str(d.get("config_hash") or ""), mode=mode if mode in CONTROL_MODES else "enabled",
                   active=bool(d.get("active", True)), instance=str(d.get("instance") or ""),
                   slot=str(d.get("slot") or ""), own_terminal=bool(d.get("own_terminal")), raw=dict(d))

    @property
    def is_executor(self) -> bool:
        """Virtuálne nasadenie MT5 exekútora, ktoré hub pridá sám (docs/ROUTING.md) — graf bez stratégie."""
        return self.raw.get("kind") == EXECUTOR_KIND

    @property
    def route(self) -> dict[str, Any] | None:
        """Ordery do MT5 exekútora (nasadenie NinjaTradera); `to` doplní hub z prihlásenia MT5 účtu."""
        r = self.raw.get("route")
        return r if isinstance(r, dict) and r.get("to") else None

    def validate(self) -> None:
        """Bez stratégie, symbolu, TF a profilu sa nasadenie nedá zapísať — chyba k nasadeniu, nie pád."""
        chyby = []
        if not self.strategy:
            chyby.append("stratégia")
        if not self.symbol:
            chyby.append("symbol")
        if self.tf <= 0:
            chyby.append("tf")
        if not self.profile:
            chyby.append("profil")
        if any(ch in self.profile for ch in "/\\") or self.profile in (".", ".."):
            chyby.append(f"profil {self.profile!r} nesmie byť cesta")
        if self.slot and not SLOT_RE.match(self.slot):
            chyby.append(f"slot {self.slot!r} (písmená, číslice, pomlčka, najviac 16)")
        if chyby:
            raise ValueError("nasadenie nemá: " + ", ".join(chyby))
        raw_route = self.raw.get("route")
        if isinstance(raw_route, dict) and raw_route.get("error"):
            raise ValueError(str(raw_route["error"]))   # hub route neprečítal (poškodený JSON) — nikdy nie lokálne
        if isinstance(raw_route, dict) and raw_route and self.route is None:
            # route bez exekútora (MT5 účet z hubu zmizol): nasadenie sa NESMIE potichu prepnúť na obchodovanie
            # na účte NinjaTradera — radšej chyba a inštancia sa nezapíše
            raise ValueError(f"route nasadenia nemá exekútora (MT5 účet {raw_route.get('account')!r} v hube nie je) "
                             "— ordery by išli na účet NinjaTradera, nasadenie sa nezapisuje")


class Driver(ABC):
    """Jedna platforma. Každá metóda smie vyhodiť výnimku — reconciler ju premení na `status: error`
    k danému nasadeniu (alebo účtu) a ostatné nasadenia idú ďalej."""

    platform: str = ""

    @abstractmethod
    def available(self) -> bool:
        """Je platforma na tomto stroji? Len dostupné drivery sa hlásia hubu (`drivers` v heartbeate)."""

    @abstractmethod
    def store_secret(self, account: Account, password: str) -> None:
        """Heslo účtu na disk agenta (DPAPI); platforma bez hesla (NinjaTrader) = no-op."""

    @abstractmethod
    def ensure_profile(self, deployment: Deployment) -> Path:
        """Snímka configu z nasadenia → profil na disku platformy pod názvom `deployment.profile`.
        Idempotentné: rovnaký obsah sa neprepisuje."""

    @abstractmethod
    def write_control(self, deployment: Deployment) -> Path:
        """`control/<instance>.json` s režimom a profilom nasadenia; nezmenený obsah sa neprepisuje
        (adaptér číta podľa mtime, každý zápis by bol pre neho nová správa)."""

    @abstractmethod
    def ensure_instance(self, account: Account, deployments: list[Deployment]) -> None:
        """Platforma beží a má presne tieto (aktívne) inštancie účtu — nič navyše, nič nechýba.
        Volá sa každé kolo; keď sedí, nesmie nič reštartovať."""

    @abstractmethod
    def remove_instance(self, account: Account, deployment: Deployment) -> None:
        """Nasadenie sa ruší (`active: false`, zmizlo z hubu, alebo zmenilo id inštancie): control súbor
        sa **nemaže hneď** (adaptér berie chýbajúci ako `enabled`), prepne sa na `paused` a odloží;
        graf/inštanciu odoberie nasledujúci `ensure_instance` bez neho a až po jej zastavení control zmaže."""

    @abstractmethod
    def status(self, account: Account) -> dict[str, Any]:
        """Beží proces? Ktoré inštancie má? — pre `live_status` agenta a webapp."""

    def instance_issue(self, account: Account, deployment: Deployment) -> str | None:
        """Prečo inštancia aplikovaného nasadenia na platforme nenabehla (z logov platformy), alebo `None`,
        keď beží, ešte štartuje, alebo to driver nevie. Volá sa každé kolo — musí byť lacné a nesmie nič meniť."""
        return None

    # -- kód platformy (docs/LIVE.md, fáza 2c) --------------------------------- #

    def installed_version(self) -> str | None:
        """Z akého commitu je kód TradeBotu na platforme nainštalovaný (`installed.json` vedľa kódu,
        píše ho `install`); `None` = marker nie je (ručná inštalácia spred fázy 2c, alebo nikdy)."""
        return None

    def install_code(self, version: str, accounts: list[Account]) -> dict[str, Any]:
        """Nasadí kód TradeBotu z tohto klonu na platformu (jadro, adaptér, šablóny, profily), preloží,
        čo platforma prekladať potrebuje, a zapíše `installed.json` s `version`. Bežiace inštancie
        účtov `accounts` smie zavrieť (MT5 drží DLL); ich opätovný štart je vec `ensure_instance`
        v ďalšom kole reconcilera. Vráti, čo urobil (`dict`, ide do heartbeatu); chyba = výnimka."""
        raise NotImplementedError(f"driver {self.platform!r} nevie nasadiť kód")

    def instance_of(self, account: Account, deployment: Deployment) -> str:
        """Id inštancie tak, ako ho počíta platforma (`LiveSpool.InstanceId`); hub ho posiela hotové,
        toto je záloha pre starý hub alebo ručné volanie."""
        return deployment.instance or instance_id(self.platform, self.spool_account(account),
                                                  instance_symbol(self.platform, deployment.symbol),
                                                  deployment.tf, deployment.strategy, deployment.slot)

    def spool_account(self, account: Account) -> str:
        """Ako sa účet volá v spoole (MT5 `<login>-<server>`, NT meno účtu) — prebíja driver."""
        return account.login


def load_drivers(modules: tuple[str, ...] = DRIVER_MODULES) -> dict[str, Driver]:
    """Drivery, ktorých platforma je na stroji (`available()`), podľa kľúča platformy. Modul, ktorý sa
    nedá naimportovať alebo padne v `available()`, sa preskočí s varovaním — jedna platforma nesmie
    zhodiť agenta kvôli druhej."""
    import importlib

    out: dict[str, Driver] = {}
    for name in modules:
        try:
            mod = importlib.import_module(name)
            driver: Driver = getattr(mod, "DRIVER")
            if driver.available():
                out[driver.platform] = driver
        except Exception as exc:  # noqa: BLE001 - chýbajúca platforma nie je chyba agenta
            log.warning("live drivers: %s sa nedá použiť: %s: %s", name, type(exc).__name__, exc)
    return out
