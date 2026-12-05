"""Vlastné profily testera — JSON v `tester/profiles/`, vedľa histórie behov.

Profily v `tradebot/strategies/<stratégia>/configs/` sú kód repozitára: držia paritu s Pine, ukazujú
na ne testy a dokumenty s meraniami, takže ich tester nesmie premenovať ani zmazať. Čo si
uloží z vlastného behu, patrí k jeho dátam — ide do gitu spolu s `runs/` cez Push, dá sa
premenovať aj zmazať a nikdy neprepíše profil z repozitára.

Na rozdiel od profilov repozitára (tie držia len odchýlky od Pine defaultov) sa sem
zapisuje **každé pole configu**. Profil tak stojí sám na sebe: nezáleží, či sa medzitým
zmenil profil, z ktorého tester vychádzal, ani či sa posunul niektorý Pine default —
beh spustený o rok neskôr má presne tie hodnoty, s ktorými sa profil ukladal.

Každý vlastný profil nesie `_strategy` (bez kľúča = `ibs`, profily spred registry stratégií);
ponuka vo formulári ukazuje len profily aktívnej stratégie. K tomu nastavenia behu, bez
ktorých by profil povedal „ako", ale nie „na čom": `_timeframe` (limity `*MaxBars` sú
v baroch, takže TF patrí k nastaveniu), `_timerange`, `_fee`, `_wallet` a `_detail`.
`_base` hovorí, z ktorého profilu tester vychádzal — je to len záznam pôvodu.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from tester.atomic import write_json_atomic
from tradebot.core.config import ConfigError
from tradebot.core.paths import PROFILES_DIR
from tradebot.core.types import INSTRUMENTS
from tradebot.strategies import get_spec

#: Stratégia vlastných profilov bez `_strategy` (spred registry stratégií).
LEGACY_STRATEGY = "ibs"

#: Meno profilu je zároveň meno súboru — bez ciest, medzier a diakritiky.
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{1,47}$")


class ProfileError(ValueError):
    """Neplatné meno, kolízia s profilom repozitára alebo pokus zmeniť cudzí profil."""


def _dir() -> Path:
    # PROFILES_DIR sa číta až tu, aby sa dal v testoch prepnúť
    return Path(PROFILES_DIR)


def _strategy_of_file(path: Path) -> str:
    try:
        return str(json.loads(path.read_text(encoding="utf-8")).get("_strategy") or LEGACY_STRATEGY)
    except (OSError, json.JSONDecodeError):
        return LEGACY_STRATEGY


#: Stratégia vlastného profilu podľa (mtime_ns, veľkosť) súboru. `/api/meta` sa pýta na profily
#: každej stratégie niekoľkokrát a bez cache čítal každý JSON v `tester/profiles/` zakaždým
#: (stovky profilov × desiatky stratégií = desaťtisíce čítaní, ~20 s na načítanie stránky).
_STRATEGY_CACHE: dict[str, tuple[int, int, str]] = {}


def _user_files() -> list[tuple[Path, str]]:
    """Vlastné profily ako (súbor, stratégia), zoradené podľa mena; súbor sa číta len keď sa zmenil."""
    d = _dir()
    try:
        entries = [e for e in os.scandir(d) if e.name.endswith(".json") and e.is_file()]
    except OSError:
        return []
    out: list[tuple[Path, str]] = []
    for e in sorted(entries, key=lambda e: e.name):
        try:
            st = e.stat()
        except OSError:
            continue
        hit = _STRATEGY_CACHE.get(e.path)
        if hit is None or hit[:2] != (st.st_mtime_ns, st.st_size):
            hit = (st.st_mtime_ns, st.st_size, _strategy_of_file(Path(e.path)))
            _STRATEGY_CACHE[e.path] = hit
        out.append((Path(e.path), hit[2]))
    return out


def files_version(strategy: str = LEGACY_STRATEGY) -> str:
    """Odtlačok súborov, z ktorých sa skladajú profily stratégie (repozitár + všetky vlastné:
    meno, mtime, veľkosť) — zmení sa pri každom pridaní, úprave, premenovaní aj zmazaní profilu.
    Len `stat`, nič sa nečíta; stránka podľa neho vie, či má profily stiahnuť nanovo."""
    import hashlib

    h = hashlib.sha1()
    for d in (get_spec(strategy).profile_dir, _dir()):
        try:
            entries = sorted((e for e in os.scandir(d) if e.name.endswith(".json")), key=lambda e: e.name)
        except OSError:
            continue
        h.update(str(d).encode())
        for e in entries:
            try:
                st = e.stat()
            except OSError:
                continue
            h.update(f"{e.name}|{st.st_mtime_ns}|{st.st_size};".encode())
    return h.hexdigest()[:16]


def builtin_names(strategy: str = LEGACY_STRATEGY) -> list[str]:
    return sorted(p.stem for p in get_spec(strategy).profile_dir.glob("*.json"))


def user_names(strategy: str = LEGACY_STRATEGY) -> list[str]:
    return sorted(p.stem for p, key in _user_files() if key == strategy)


#: Stav registra, ktorý webapp ukazuje ako „prešiel smernicou“ (§13: ✅ schválená, 🟡 demo).
PASSED_STATUSES = ("✅", "🟡")
_PASSED_CACHE: dict[str, tuple[int, int, str | None]] = {}


def _register_status(path: Path) -> str | None:
    """Stav z kópie stavu registra v profile (`_robust` so `source: register` a hypotézou), inak None."""
    try:
        st = path.stat()
    except OSError:
        return None
    hit = _PASSED_CACHE.get(str(path))
    if hit is None or hit[:2] != (st.st_mtime_ns, st.st_size):
        try:
            r = json.loads(path.read_text(encoding="utf-8")).get("_robust") or {}
        except (OSError, ValueError, AttributeError):
            r = {}
        ok = r.get("smernica") == "V2" and r.get("source") == "register" and r.get("hypothesis")
        hit = (st.st_mtime_ns, st.st_size, r.get("status") if ok else None)
        _PASSED_CACHE[str(path)] = hit
    return hit[2]


def register_passed(strategies: list[str]) -> dict[str, list[str]]:
    """Profily so stavom ✅ alebo 🟡 z registra po stratégiách. Nahrádza skupinu podľa prefixu mena (smernica V1)."""
    out: dict[str, list[str]] = {}
    for key in strategies:
        try:
            paths = all_paths(key)
        except (KeyError, ConfigError, OSError):
            continue
        names = [name for name, p in paths.items() if _register_status(p) in PASSED_STATUSES]
        if names:
            out[key] = sorted(names)
    return out


def all_names(strategy: str = LEGACY_STRATEGY) -> list[str]:
    return builtin_names(strategy) + user_names(strategy)


def all_paths(strategy: str = LEGACY_STRATEGY) -> dict[str, Path]:
    """Meno profilu → súbor; profil repozitára má prednosť pred rovnako nazvaným vlastným."""
    out = {p.stem: p for p in sorted(get_spec(strategy).profile_dir.glob("*.json"))}
    for p, key in _user_files():
        if key == strategy:
            out.setdefault(p.stem, p)
    return out


def is_user(name: str, strategy: str = LEGACY_STRATEGY) -> bool:
    return name in user_names(strategy)


def path_for(name: str) -> Path:
    """Cesta k vlastnému profilu (nemusí existovať)."""
    check_name(name)
    return _dir() / f"{name}.json"


def resolve(name: "str | Path", strategy: str = LEGACY_STRATEGY) -> "str | Path":
    """Čo dať `load_profile`: profil repozitára menom, vlastný profil cestou, hotová cesta nedotknutá."""
    if isinstance(name, Path) or "/" in str(name) or str(name).endswith(".json"):
        return name
    builtin = get_spec(strategy).profile_dir / f"{name}.json"
    if builtin.exists():
        return name
    if NAME_RE.match(name or ""):
        own = _dir() / f"{name}.json"
        if own.exists():
            return own
    raise ConfigError(f"profil {name!r} neexistuje; dostupné pre {strategy}: {all_names(strategy)}")


def check_name(name: str, strategy: str | None = None) -> str:
    name = (name or "").strip()
    if not NAME_RE.match(name):
        raise ProfileError(
            f"neplatné meno profilu {name!r}: 2–48 znakov, len písmená bez diakritiky, "
            "číslice, '.', '-' a '_'"
        )
    from tradebot.strategies import STRATEGIES

    for key in ([strategy] if strategy else STRATEGIES):
        if name in builtin_names(key):
            raise ProfileError(f"{name} je profil repozitára — vyber si iné meno")
    return name


def config_values(params: dict[str, Any], strategy: str = LEGACY_STRATEGY) -> dict[str, Any]:
    """Všetky polia configu — profil má byť úplný, nie diff.

    Odchýlkový zápis (ako v `tradebot/strategies/<stratégia>/configs/`) by znamenal, že profil závisí na tom, čo je
    práve default: keby sa Pine default posunul, posunul by sa aj rok starý profil
    a beh by sa už nedal zopakovať. Preto sa zapíše celý config, aj keď je súbor dlhší.

    Čo formulár neposiela (polia skryté ako neúčinné) sa doplní z defaultov — aj tak by
    ich config doplnil, ale v súbore majú byť vidno. Hodnoty idú cez config (`from_dict`
    → `to_dict`), takže sú v tom istom tvare ako v behu a zrušené polia starého behu
    (`RETIRED_FIELDS`) do nového profilu neprejdú.
    """
    cfg = get_spec(strategy).config_cls.from_dict({k: v for k, v in params.items() if not k.startswith("_")})
    return cfg.to_dict()


def missing_fields(name: "str | Path", strategy: str = LEGACY_STRATEGY) -> list[str]:
    """Polia configu, ktoré **vlastný** profil v súbore nemá — typicky profil uložený
    predtým, než pole v stratégii pribudlo. Formulár aj beh ich doplnia dnešným defaultom;
    webapp to povie, aby sa nezdalo, že profil tú hodnotu určuje.

    Profily repozitára a archívu sú zámerne len odchýlky od defaultov, pri nich je
    zoznam vždy prázdny.
    """
    if not isinstance(name, str):
        return []
    path = all_paths(strategy).get(name)
    if path is None or path.parent != _dir():
        return []
    data = _data_of(name, strategy)
    return sorted(set(get_spec(strategy).config_cls().to_dict()) - set(data))


#: Nastavenia behu, ktoré k profilu patria — bez nich by profil povedal „ako", ale
#: nie „na čom". Ukladajú sa s podtržníkom, aby ich config prešiel ako metadáta.
SETTING_KEYS = ("timeframe", "timerange", "fee", "wallet", "detail")


def _data_of(name: str, strategy: str) -> dict[str, Any]:
    path = all_paths(strategy).get(name)
    if path is None:
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def settings_of(name: str, strategy: str = LEGACY_STRATEGY) -> dict[str, Any]:
    """Nastavenia behu uložené v profile (`_timeframe`, `_timerange`, `_fee`…).

    Čo profil nemá, v slovníku nie je — formulár tú položku nechá, ako ju má tester.
    """
    data = _data_of(name, strategy)
    return {k: data[f"_{k}"] for k in SETTING_KEYS if data.get(f"_{k}") is not None}


def base_of(name: str, strategy: str = LEGACY_STRATEGY) -> str | None:
    """Profil, z ktorého tento vznikol (`_base`) — len záznam, hodnoty sú vlastné."""
    return _data_of(name, strategy).get("_base") or None


def save(name: str, params: dict[str, Any], instrument: str, *,
         comment: str | None = None, title: str | None = None, base: str | None = None,
         settings: dict[str, Any] | None = None, overwrite: bool = False,
         strategy: str = LEGACY_STRATEGY) -> Path:
    """Uloží profil; `params` sú hodnoty v tvare `config.to_dict()`,
    `settings` nastavenia behu (`timeframe`, `timerange`, `fee`, `wallet`, `detail`),
    `base` meno profilu, z ktorého sa vychádzalo, `strategy` kľúč stratégie."""
    name = check_name(name)
    if instrument not in INSTRUMENTS:
        raise ProfileError(f"neznámy nástroj {instrument!r}; známe: {sorted(INSTRUMENTS)}")
    values = config_values(params, strategy)  # ConfigError skôr, než sa niečo zapíše
    path = path_for(name)
    if path.exists() and not overwrite:
        raise FileExistsError(f"profil {name} už existuje")
    data: dict[str, Any] = {"_strategy": strategy, "_instrument": instrument, **values}
    for key in reversed(SETTING_KEYS):
        value = (settings or {}).get(key)
        if value is not None:
            data = {f"_{key}": value, **data}
    # Kedy profil vznikol - ponuka profilov sa volá „dátum · pár TF · popis", a čas
    # súboru na to nestačí (klon z gitu má všetko z času checkoutu).
    data = {"_created": datetime.now().astimezone().isoformat(timespec="seconds"), **data}
    if base:
        data = {"_base": base, **data}
    if comment:
        data = {"_comment": comment, **data}
    if title:
        data = {"_title": title, **data}
    write_json_atomic(path, data, indent=2)
    return path


def rename(old: str, new: str) -> Path:
    src = _dir() / f"{old}.json"
    if not src.exists():
        from tradebot.strategies import STRATEGIES

        if any(old in builtin_names(k) for k in STRATEGIES):
            raise ProfileError(f"{old} je profil repozitára — premenovať sa dá len vlastný profil")
        raise FileNotFoundError(f"profil {old} neexistuje")
    dst = path_for(new)
    if dst.exists() and dst != src:
        raise FileExistsError(f"profil {new} už existuje")
    src.rename(dst)
    return dst


def delete(name: str) -> bool:
    path = _dir() / f"{name}.json"
    if not path.exists():
        from tradebot.strategies import STRATEGIES

        if any(name in builtin_names(k) for k in STRATEGIES):
            raise ProfileError(f"{name} je profil repozitára — zmazať sa dá len vlastný profil")
        return False
    path.unlink()
    return True
