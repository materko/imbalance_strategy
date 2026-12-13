"""Registry stratégií — jediné miesto, ktoré pozná všetky stratégie menom.

Stratégia je balík `tradebot/strategies/<key>/` so `SPEC` (kľúč = meno adresára). Registry si balíky nájde sám
pri importe: nová stratégia je len nový adresár, žiadny riadok sem (testeri píšu len do adresára stratégie).
Balík, ktorý je len logikou pre iné stratégie (`nyva`), má `REGISTERED = False`. Poradie je abecedné podľa kľúča.
"""

from __future__ import annotations

import importlib
import pkgutil

from .base import StrategySpec


def _registry(specs: tuple[StrategySpec, ...]) -> dict[str, StrategySpec]:
    """Slovník kľúč → stratégia; dva balíky s tým istým kľúčom sú chyba, nie tiché prepísanie.

    Literál slovníka by druhý výskyt kľúča potichu nechal vyhrať a prvá stratégia by z registry zmizla
    (audit M-CORE-9) — skopírovaný balík so zabudnutým `key` sa tak prejaví hneď pri importe.
    """
    out: dict[str, StrategySpec] = {}
    for spec in specs:
        if spec.key in out:
            raise ValueError(f"kľúč stratégie {spec.key!r} je v registry dvakrát: "
                             f"{out[spec.key].config_cls.__module__} a {spec.config_cls.__module__}")
        out[spec.key] = spec
    return out


def _discover() -> tuple[StrategySpec, ...]:
    """`SPEC` každého podbalíka (abecedne); kľúč musí byť meno adresára, inak by profily a história hľadali inde."""
    specs: list[StrategySpec] = []
    for mod in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        if not mod.ispkg:
            continue
        pkg = importlib.import_module(f"{__name__}.{mod.name}")
        spec = getattr(pkg, "SPEC", None)
        if not isinstance(spec, StrategySpec) or getattr(pkg, "REGISTERED", True) is False:
            continue
        if spec.key != mod.name:
            raise ValueError(f"stratégia v adresári {mod.name!r} má kľúč {spec.key!r}; kľúč musí byť meno adresára")
        specs.append(spec)
    return tuple(specs)


STRATEGIES: dict[str, StrategySpec] = _registry(_discover())

#: Staré kľúče -> dnešné. História behov, profily a odkazy z minulosti sa nemenia na disku;
#: každé čítanie kľúča ide cez `canonical_key`, takže staré záznamy patria k premenovanej stratégii.
ALIASES: dict[str, str] = {
    "ibsninja": "ibsnet",    # IBSNinja -> IBSNet (25. 9. 2026: .NET jadro nie je len pre NinjaTrader)
    "orbninja": "orbnet",    # ORBNinja -> ORBNet
    "trendline": "trendlines",  # prvé skúšobné behy 26. 9. 2026 pred premenovaním na Trendlines
}

_kolizie = sorted(set(ALIASES) & set(STRATEGIES))
if _kolizie:  # starý názov nesmie zatieniť živú stratégiu (`canonical_key` by ju presmeroval inam)
    raise ValueError(f"alias je zároveň kľúč stratégie: {_kolizie}")

__all__ = ["ALIASES", "STRATEGIES", "StrategySpec", "canonical_key", "get_spec", "spec_for_config"]


def canonical_key(key: str | None) -> str | None:
    """Dnešný kľúč stratégie aj pre starý názov; neznámy kľúč vráti nezmenený."""
    return ALIASES.get(key, key) if key else key


def spec_for_config(cfg) -> StrategySpec:
    """Stratégia podľa triedy configu — adaptéry tak nepotrebujú kľúč navyše."""
    # najprv presná trieda: config stratégie, ktorá dedí z inej (IBSNet z IBS, ORBNet z ORB), patrí jej
    for spec in STRATEGIES.values():
        if type(cfg) is spec.config_cls:
            return spec
    for spec in STRATEGIES.values():
        if isinstance(cfg, spec.config_cls):
            return spec
    raise KeyError(f"config {type(cfg).__name__} nepatrí žiadnej registrovanej stratégii")


def get_spec(key: str) -> StrategySpec:
    try:
        return STRATEGIES[canonical_key(key)]
    except KeyError:
        raise KeyError(f"neznáma stratégia {key!r}; známe: {sorted(STRATEGIES)}") from None


#: polia configu s TF v minútach, ktoré pri hodnote ≥ 1 deň čítajú predošlé dni (HTF dennej sviečky)
_DAY_TF_SUFFIXES = ("TF", "Minutes", "Tf")


def _cfg_reads_prior_session(spec: StrategySpec | None, cfg) -> bool:
    """Vrstvy podľa configu (34_A A3): filter špičky (`spikeFilter`, Ø denných rozsahov), filter trendu na dennom TF
    (`trendTF` ≥ 1440), informatívne TF ≥ 1 deň a polia `…TF` / `…Minutes` ≥ 1440 (HTF denná sviečka)."""
    if cfg is None:
        return False
    if getattr(cfg, "spikeFilter", False):
        return True
    tf = getattr(cfg, "trendTF", 0) or 0
    if str(getattr(cfg, "trendFilter", "off")).lower().split(".")[-1] not in ("off", "") and int(tf) >= 1440:
        return True
    return _cfg_reads_daily_htf(spec, cfg)


def _cfg_reads_daily_htf(spec: StrategySpec | None, cfg) -> bool:
    """Časť `_cfg_reads_prior_session` mimo filtrov jadra: polia `…TF` / `…Minutes` ≥ 1440 a informatívne TF ≥ 1 deň.
    HTF bary idú do stratégie zo surového radu, `roll_jump` ich neprenásobí (U5.2) — okná rolovania ostávajú."""
    if cfg is None:
        return False
    names = getattr(type(cfg), "__dataclass_fields__", {}) or {}
    for name in names:
        if name.endswith(_DAY_TF_SUFFIXES) and name != "trendTF":
            v = getattr(cfg, name, None)
            if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 1440:
                return True
            if isinstance(v, str) and v.upper() in ("D", "1D", "1440"):
                return True
    if spec is not None and spec.informative_tfs is not None:
        from tradebot.core.candles import timeframe_minutes

        try:
            if any(timeframe_minutes(t) >= 1440 for t in spec.informative_tfs(cfg)):
                return True
        except (TypeError, ValueError, AttributeError):
            pass
    return False


def reads_daily_htf(key: str, cfg=None) -> bool:
    """Číta config stratégie HTF ≥ 1 deň (pole `…TF` / `…Minutes` alebo informatívne TF)? Pri back-adjuste
    (`--roll-adjust on`) ostanú pre taký config okná `skip_roll` „auto“ (`tradebot.core.rolls.resolve`)."""
    try:
        return _cfg_reads_daily_htf(STRATEGIES.get(canonical_key(key)), cfg)
    except KeyError:
        return False


__all__.append("reads_daily_htf")


def reads_prior_session(key: str, cfg=None) -> bool:
    """Číta stratégia (alebo jej predloha cez `base_key` / `logic_of`) predošlú seansu? SMERNICA V2 U5: `skip_roll`.
    S `cfg` aj podľa configu (`_cfg_reads_prior_session`: filter špičky, denný trend / HTF)."""
    try:
        if _cfg_reads_prior_session(STRATEGIES.get(canonical_key(key)), cfg):
            return True
    except KeyError:
        pass
    seen: set[str] = set()
    k: str | None = canonical_key(key)
    while k and k not in seen and k in STRATEGIES:
        seen.add(k)
        s = STRATEGIES[k]
        if s.prior_session:
            return True
        k = s.base_key or s.logic_of
    return False


__all__.append("reads_prior_session")
