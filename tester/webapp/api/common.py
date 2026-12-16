"""Pomocné funkcie a konštanty zdieľané routermi webapp."""

from __future__ import annotations

import os
import threading
from collections import OrderedDict
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from tradebot.core.env import getenv

from .. import gitsync
from ... import montecarlo


STATIC = Path(__file__).resolve().parent.parent / "static"

#: Meraný čas jedného roka backtestu s 1m detailom na tomto stroji (~30 s).
#: Slúži len na odhad „ako dlho to pobeží", nie na rozhodovanie.
SECONDS_PER_YEAR = 30


#: Posledné výsledky Monte Carla. Beh sa po dokončení už nemení, takže rovnaký dopyt
#: dá vždy to isté (seed je fixný) — a pri behu s tisíckami obchodov to trvá sekundy.
_MC_CACHE: "OrderedDict[tuple, dict[str, Any]]" = OrderedDict()
_MC_CACHE_MAX = 32
#: Endpointy bežia vo vláknach: medzi `in` a `move_to_end` mohlo iné vlákno kľúč vyhodiť → KeyError → 500
#: (audit N-WEB-16). Výpočet sám beží mimo zámku, aby dva rôzne dopyty na seba nečakali.
_MC_LOCK = threading.Lock()


def montecarlo_cached(run_id: str, trades: list[dict[str, Any]], opts: dict[str, Any]) -> dict[str, Any]:
    key = (run_id, *(round(v, 6) if isinstance(v, float) else v for v in opts.values()))
    with _MC_LOCK:
        hit = _MC_CACHE.get(key)
        if hit is not None:
            _MC_CACHE.move_to_end(key)
            return hit
    result = montecarlo.analyze(trades, **opts)
    result["run_id"] = run_id
    with _MC_LOCK:
        result = _MC_CACHE.setdefault(key, result)   # dva súbežné rovnaké dopyty vrátia ten istý objekt
        _MC_CACHE.move_to_end(key)
        while len(_MC_CACHE) > _MC_CACHE_MAX:
            _MC_CACHE.popitem(last=False)
    return result


def asset_version() -> str:
    """Odtlačok skriptu a štýlov — mení sa s každou zmenou súboru, inak je stály."""
    stamp = 0.0
    for path in (STATIC / "app.css", *(STATIC / "js").glob("*.js")):
        try:
            stamp = max(stamp, path.stat().st_mtime)
        except OSError:
            continue
    return format(int(stamp), "x")


#: Používateľ, ktorého pri tejto požiadavke overila proxy pred webapp (Authelia); bez proxy prázdne.
_PROXY_USER: ContextVar[str] = ContextVar("tradebot_proxy_user", default="")


def auth_header() -> str:
    """Hlavička, v ktorej proxy s prihlásením posiela meno (`TRADEBOT_WEB_AUTH_HEADER`, prázdne = vypnuté)."""
    value = getenv("WEB_AUTH_HEADER")
    return ("Remote-User" if value is None else value).strip().lower()


def proxy_user() -> str:
    return _PROXY_USER.get()


class ProxyUserMiddleware:
    """Meno z hlavičky Authelie (`Remote-User`) platí pre celú požiadavku.

    Authelia (cez nginx `auth_request` / Traefik `forwardAuth`) hlavičku nastaví sama a tú od klienta
    prepíše, takže za proxy sa meno nedá podvrhnúť z prehliadača. Bez hlavičky sa nič nemení: meno je
    to z poľa na stránke. Čisté ASGI (nie `BaseHTTPMiddleware`), aby contextvar videl aj endpoint vo vlákne.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        name = auth_header()
        if scope["type"] != "http" or not name:
            return await self.app(scope, receive, send)
        raw = next((v for k, v in scope.get("headers") or () if k.lower() == name.encode("latin-1")), b"")
        try:
            user = raw.decode("utf-8")
        except UnicodeDecodeError:
            user = raw.decode("latin-1")
        user = "".join(ch for ch in user if ch.isprintable()).strip()[:80]
        token = _PROXY_USER.set(user)
        try:
            await self.app(scope, receive, send)
        finally:
            _PROXY_USER.reset(token)


def current_user() -> str:
    return proxy_user() or getenv("USER") or gitsync.user_name() or os.environ.get("USERNAME", "") or "tester"


def plateau_note() -> str:
    return ("Susedia víťaza: o krok a o dva kroky na každom ladenom parametri. Plató znamená, "
            "že presná hodnota nie je kritická; špička, že optimum je tvar toho okna.")


def null_note(vysledky: dict[str, Any]) -> str:
    """Rozdiel medzi dvoma náhodami je hodnota samotného výberu času.

    Keď je stratégia výrazne lepšia než náhoda kedykoľvek, ale nie než náhoda v tých
    istých hodinách, celý jej edge je v tom, KEDY obchoduje — a to sa dá mať aj bez nej.
    """
    kedykolvek = (vysledky.get("anytime") or {}).get("sigma")
    v_seanse = (vysledky.get("session") or {}).get("sigma")
    if kedykolvek is None or v_seanse is None:
        return ""
    if kedykolvek - v_seanse > 1.0:
        return ("Proti náhode kedykoľvek je stratégia výrazne lepšia, proti náhode v tých "
                "istých hodinách už nie — väčšina jej edge je v tom, KEDY obchoduje, "
                "nie na čom vstupuje.")
    return ("Obe náhody dávajú podobný výsledok, takže edge nie je len o výbere času — "
            "je v tom, na čom stratégia vstupuje.")


def goal_note(goal: str, max_dd: float | None, min_trades: int | None) -> str:
    """Zadanie ako veta — to isté pre sweep aj hyperopt, aby sa nedali rozísť."""
    from ... import sweep as sweep_mod

    return sweep_mod.describe(goal, max_dd, min_trades)


def fmt_value(value: Any) -> str:
    """Hodnota bodu mriežky do poznámky behu."""
    if isinstance(value, dict):
        return f"{value.get('value')}@{value.get('unit')}"
    return f"{value:g}" if isinstance(value, float) else str(value)


def clean_user(name: str | None) -> str:
    # prihlásený cez proxy má prednosť pred menom z poľa na stránke — to si môže každý prepísať
    name = proxy_user() or (name or "").strip()
    return name[:80] if name else current_user()


def run_fill(settings: dict[str, Any]) -> str | None:
    """Plnenie, ktorým beh naozaj bežal: beh emulátora MultiCharts bez kľúča `fill` je spred 30. 11. 2026 a bežal
    v1; Freqtrade plnenie nemá (None)."""
    return settings.get("fill") or ("v1" if settings.get("engine") == "multicharts" else None)


def market_config_key(rec: dict[str, Any]) -> str:
    """Konfigurácia = parametre + trh + TF: analytika (náhoda, charakter, dĺžka
    v baroch) je párová a limity v baroch znamenajú na inom TF inú stratégiu,
    takže ten istý profil na inom trhu alebo TF je iný výber."""
    from ... import analytics as an

    s = rec.get("settings") or {}
    # back-adjust (U5.2) je iný rad: beh s `on` je iná skupina; kľúč behov v off sa nemení
    ra = ":roll_adjust=on" if s.get("roll_adjust") == "on" else ""
    # plnenie v1 a výslovné rolovanie sú iný beh (U5.2 úloha 5); kľúč behu v predvolenom režime sa nemení
    ra += ":fill=v1" if run_fill(s) == "v1" else ""
    ra += f":skip_roll={s['skip_roll']}" if s.get("skip_roll") in ("on", "off") else ""
    return f"{an.config_key(rec)}{ra}|{s.get('pair') or '?'}|{s.get('timeframe') or '?'}"


def default_timerange(pairs: list[dict[str, Any]]) -> str:
    """Posledných 365 dní dostupných dát — rozumný štart pre tabuľku."""
    to = max((p["to"] for p in pairs), default=str(date.today()))
    end = datetime.strptime(to, "%Y-%m-%d")
    start = end - timedelta(days=365)
    return f"{start:%Y%m%d}-{end:%Y%m%d}"


def hyperopt_settings(req: Any, base: dict[str, Any]) -> dict[str, Any]:
    """`settings.hyperopt` zo zadania formulára — to isté pre lokálnu frontu aj hub.

    Na emulátore MultiCharts Freqtrade nebeží; epochy tam počíta C# jadro stratégie
    (`tester.native_hyperopt`), takže stratégia bez neho sa tam ladiť nedá.
    """
    from fastapi import HTTPException

    from tradebot.strategies import get_spec

    from ... import engines
    from ...native_hyperopt import SAMPLERS

    sampler = getattr(req, "sampler", None) or None
    if sampler is not None and sampler not in SAMPLERS:
        raise HTTPException(422, f"neznámy sampler {sampler!r}; známe: {', '.join(SAMPLERS)}")
    native = base.get("engine") == engines.MULTICHARTS
    if native and sampler is None:
        sampler = "tpe"
    if native and getattr(get_spec(req.strategy).engine_factory, "csharp_key", None) is None:
        raise HTTPException(422, (
            f"hyperopt na emulátore MultiCharts vie len stratégia s C# jadrom (napr. {req.strategy}net); "
            f"{req.strategy} sa dá ladiť cez Freqtrade"))
    from ...native_hyperopt import AGGREGATES, OBJECTIVES, SELECTS
    from .settings import TIMERANGE_RE

    windows = [w.strip() for w in (getattr(req, "windows", None) or []) if w and w.strip()]
    objectives = [o for o in (getattr(req, "objectives", None) or []) if o and o != req.goal]
    aggregate = getattr(req, "aggregate", None) or "min"
    select = getattr(req, "select", None) or "best"
    mode = getattr(req, "mode", None) or "search"
    anchored = bool(getattr(req, "anchored", False))
    continue_from = getattr(req, "continue_from", None) or None
    for w in windows:
        if not TIMERANGE_RE.match(w) or w.split("-")[0] >= w.split("-")[1]:
            raise HTTPException(422, f"okno {w!r} musí byť YYYYMMDD-YYYYMMDD so začiatkom pred koncom")
    if aggregate not in AGGREGATES:
        raise HTTPException(422, f"neznáme skladanie okien {aggregate!r}; známe: {', '.join(AGGREGATES)}")
    for o in objectives:
        if o not in OBJECTIVES:
            raise HTTPException(422, f"neznámy cieľ {o!r}; známe: {', '.join(OBJECTIVES)}")
    if select not in SELECTS:
        raise HTTPException(422, f"neznámy výber víťaza {select!r}; známe: {', '.join(SELECTS)}")
    if mode not in ("search", "walkforward"):
        raise HTTPException(422, f"neznámy režim {mode!r}; známe: search, walkforward")
    if native and objectives and sampler == "cmaes":
        raise HTTPException(422, "CMA-ES vie len jeden cieľ; pre viac cieľov zvoľ NSGA-II alebo TPE")
    if not native and "break_even" in objectives:
        raise HTTPException(422, "break-even ako ďalší cieľ Freqtrade epocha nenesie — daj ho ako „Vybrať podľa\"")
    if mode == "walkforward" and objectives:
        raise HTTPException(422, "walk-forward s viacerými cieľmi nie je — zvoľ jedno")
    return {
        "knobs": dict(req.space), "goal": req.goal, "max_dd": req.max_dd,
        "min_trades": req.min_trades, "epochs": req.epochs, "seed": req.seed,
        "verify": req.verify, "native": native, "sampler": sampler,
        "windows": windows or None, "aggregate": aggregate, "objectives": objectives or None, "select": select,
        "mode": mode, "anchored": anchored if mode == "walkforward" else False, "continue_from": continue_from,
    }
