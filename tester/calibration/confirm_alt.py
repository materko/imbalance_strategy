"""Nezávislé potvrdenie kandidáta `prod · K8 · diag` (stage `confirm_alt`, schválenie 14. 12. 2026).

Metodika: `docs/audity/2026-12-14-alternativy-smernice/05_PLAN_POTVRDENIA.md`. Kandidát je zafixovaný (produkčné
plató, pevne 8 okien WF s rozpočtom 300 / 8, stabilita len diagnostika, krok 4, 9 a 8 produkčné); ostatné varianty
sú len párové porovnanie.

Plán je **deterministická funkcia hotových výsledkov** (`plan(rows)`), takže nezávisí od počtu procesov ani poradia
dokončenia:

* skupiny s pevným n — celý rozsah seedov naraz, bez priebežného vyhodnotenia;
* náročné nuly — pevná predpona `fixed` seedov (nepodmienené vyhodnotenie); kým prvé seedy v poradí nemajú
  `TARGET` prechodov krokom 4, pridá sa ďalšia dávka `batch` seedov, najviac do `cap`. Rozhoduje sa len podľa kroku 4
  a len keď je celá doterajšia sada hotová. Podmienene sa hodnotí prvých `TARGET` prechodov v poradí seedu.

Seedy: od 2 000 000 (pilot alt1/alt2 mal 0–99, stage `confirm` má rezervu od 1 000 000), každá skupina vlastný rozsah po 100 000. Svet je funkcia
(scenár, seed) cez sha256, optimalizátor dostáva seed + číslo okna (< 24), takže sa rozsahy neprekrývajú.
Technická chyba: úloha sa raz zopakuje s tým istým seedom (`cli._run_job`); trvalá chyba sa vyradí a skupina
s pevným n sa doplní ďalším seedom.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any

from .world import Scenario

#: 2 000 000+: mimo pilotov (0–99) aj mimo rezervy stage `confirm` (1 000 000+), svet nezávisí od nákladu
SEED_BASE = 2_000_000
GROUP_STRIDE = 100_000
#: prechodov krokom 4 na druh náročnej nuly (podmienené vyhodnotenie)
TARGET = 80
#: schémy WF počítané na každom svete: primárny K8, porovnania prod a K4, diagnostika rozpočtu K8b75
SCHEMES = ("prod", "K4", "K8", "K8b75")
PRIMARY = "prod|K8|diag"
SECONDARY = ("prod|prod|hard", "prod|K4|diag", "prod|K8b75|diag")
EMU_COST_R = 0.0329


@dataclass(frozen=True)
class Group:
    name: str
    role: str                      # uncond | hard | ref | market | regime
    title: str
    kind: str
    pf: float | None
    trades: int | None             # None = 300 obchodov za rok L trhu
    market: str = "MNQ"
    family: str = "binary"
    overlap: float | None = None
    epochs4: int = 200
    fixed: int = 0                 # pevné n (pri náročných nulách predpona pre nepodmienené vyhodnotenie)
    batch: int = 0                 # náročné nuly: veľkosť ďalšej dávky
    cap: int = 0                   # náročné nuly: najviac svetov


GROUPS: tuple[Group, ...] = (
    # pôvodné nepodmienené nuly
    Group("u_n600", "uncond", "bez výhody, 600 obchodov", "null", None, 600, fixed=70),
    Group("u_n1000", "uncond", "bez výhody, 1 000 obchodov", "null", None, 1000, fixed=70),
    Group("u_n2000", "uncond", "bez výhody, 2 000 obchodov", "null", None, 2000, fixed=70),
    Group("u_ES", "uncond", "bez výhody, ES", "null", None, None, "ES", fixed=70),
    Group("u_MGC", "uncond", "bez výhody, MGC", "null", None, None, "MGC", fixed=70),
    Group("u_rnull", "uncond", "filter režimu bez výhody", "rnull", None, 1000, fixed=70),
    # náročné nuly (P(krok 4) v ALT2: 54, 33, 92, 99, 75, 20, 3, 62, 42 %)
    Group("h_nmax", "hard", "náhodné maximá (1 000 epoch, málo korelované varianty)", "null", None, 300,
          overlap=0.3, epochs4=1000, fixed=190, batch=95, cap=570),
    Group("h_ncorr", "hard", "korelované varianty (1 000 epoch)", "null", None, 300, epochs4=1000,
          fixed=300, batch=150, cap=900),
    Group("h_nwide", "hard", "náhodné široké plató (len L)", "nwide", 1.40, 1000, fixed=110, batch=55, cap=330),
    Group("h_lonly", "hard", "dočasná výhoda: celé L", "lonly", 1.40, 1000, fixed=110, batch=55, cap=330),
    Group("h_lpart", "hard", "dočasná výhoda: 1. polovica L", "lpart", 1.40, 1000, fixed=140, batch=70, cap=420),
    Group("h_nacorr", "hard", "autokorelácia výsledkov", "nacorr", None, 1000, fixed=500, batch=250, cap=1500),
    Group("h_garch", "hard", "zhluky volatility (GARCH)", "null", None, 1000, family="garch",
          fixed=2700, batch=900, cap=6000),
    Group("h_rfake", "hard", "náhodná režimová výhoda", "rfake", 1.40, 1000, fixed=170, batch=85, cap=510),
    Group("h_ncost", "hard", "nulová čistá výhoda po nákladoch", "stable", 1.00, 300, fixed=240, batch=120, cap=720),
    # referenčné výhody
    Group("r130", "ref", "referencia PF 1,30 / 1 000", "stable", 1.30, 1000, fixed=625),
    Group("r150", "ref", "referencia PF 1,50 / 1 000", "stable", 1.50, 1000, fixed=625),
    # dĺžka histórie a režimy (sekundárne)
    Group("m_ES", "market", "PF 1,50, ES (L 10,7 r.)", "stable", 1.50, None, "ES", fixed=100),
    Group("m_6E", "market", "PF 1,50, 6E (L 5,7 r.)", "stable", 1.50, None, "6E", fixed=100),
    Group("m_MGC", "market", "PF 1,50, MGC (L 2,7 r.)", "stable", 1.50, None, "MGC", fixed=100),
    Group("m_BTC", "market", "PF 1,50, BTC (L 3,1 r.)", "stable", 1.50, None, "BTC", fixed=100),
    Group("g_runi", "regime", "univerzálna výhoda s filtrom režimu", "runi", 1.50, 1000, fixed=100),
    Group("g_rtrue", "regime", "výhoda len v režime vysokej volatility", "rtrue", 1.50, 1000, fixed=100),
)
BY_NAME = {g.name: g for g in GROUPS}


def scenario_of(g: Group) -> Scenario:
    from .cli import ALT_PER_YEAR, _trades_per_year

    tr = g.trades if g.trades is not None else _trades_per_year(g.market, ALT_PER_YEAR)
    kw = {"overlap": g.overlap} if g.overlap is not None else {}
    return Scenario(g.kind, g.family, g.pf, tr, g.market, cost_r=EMU_COST_R, **kw)


def seed_of(g: Group, i: int) -> int:
    return SEED_BASE + GROUPS.index(g) * GROUP_STRIDE + i


def job_of(g: Group, i: int) -> dict[str, Any]:
    j = {"kind": "alt", "scn": asdict(scenario_of(g)), "seed": seed_of(g, i), "model": "unified",
         "schemes": list(SCHEMES), "epochs4": g.epochs4, "early_exit": True, "group": g.name}
    j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    return j


def _by_seed(rows: list[dict[str, Any]], g: Group) -> dict[int, dict[str, Any]]:
    return {r["seed"]: r for r in rows if r.get("group") == g.name}


def max_errors(g: Group) -> int:
    """Najviac trvalých chýb skupiny (1 % pevnej vzorky); nad tým sa nedopĺňa a skupina je technicky neplatná."""
    return max(1, -(-g.fixed // 100))


def group_seeds(g: Group, rows: list[dict[str, Any]]) -> list[int]:
    """Indexy seedov skupiny v pláne (deterministicky z hotových výsledkov)."""
    done = _by_seed(rows, g)
    base = seed_of(g, 0)

    def errs(n: int) -> int:
        return sum(1 for i in range(n) if "error" in done.get(base + i, {}))

    n = g.fixed
    while n - errs(n) < g.fixed and errs(n) <= max_errors(g):   # trvalá chyba: doplniť ďalším seedom (so stropom)
        n += 1
    if g.role != "hard":
        return list(range(n))
    while n < g.cap:
        if any(base + i not in done for i in range(n)):  # dávka ešte nie je celá hotová
            break
        passes = sum(1 for i in range(n) if (done[base + i].get("steps") or {}).get("k4", {}).get("passed"))
        if passes >= TARGET:
            break
        n = min(g.cap, n + g.batch)
    return list(range(n))


def plan(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [job_of(g, i) for g in GROUPS for i in group_seeds(g, rows)]


def sample(rows: list[dict[str, Any]], g: Group) -> dict[str, list[dict[str, Any]]]:
    """Vzorky skupiny podľa metodiky: `fixed` = prvých `g.fixed` platných svetov v poradí seedu (nepodmienené),
    `cond` = prvých `TARGET` prechodov krokom 4 v poradí seedu (len náročné nuly), `all` = všetky platné,
    `errors` = trvalé technické chyby."""
    done = _by_seed(rows, g)
    ordered = [done[s] for s in sorted(done)]
    ok = [r for r in ordered if "error" not in r]
    out = {"fixed": ok[:g.fixed], "all": ok, "errors": [r for r in ordered if "error" in r], "cond": []}
    if g.role == "hard":
        out["cond"] = [r for r in ok if (r.get("steps") or {}).get("k4", {}).get("passed")][:TARGET]
    return out
