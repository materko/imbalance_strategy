"""Popis stratégie pre registry — čo o nej potrebujú adaptéry, webapp a testy."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from ..core.config import StrategyConfig
from ..core.entry_sizing import SIZING_FEATURE, sizing_params
from ..core.types import InstrumentSpec

#: Koreň repozitára (deploy/, docs/).
REPO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ChartLayer:
    """Vrstva v grafe páru vo webapp: prepínač, ktorý zapína skupinu druhov kresieb."""

    id: str
    title: str
    kinds: tuple[str, ...]
    swatch: str
    #: druhy z `kinds`, ktoré sa nekreslia ako box, ale ako dutá sviečka (IBS imbalance)
    hollow_kinds: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "kinds": list(self.kinds), "sw": self.swatch,
                "hollow_kinds": list(self.hollow_kinds)}


@dataclass(frozen=True, eq=False)
class StrategySpec:
    """Jedna stratégia v registry.

    Povinné je meno, config a profily; ostatné polia dopĺňajú adaptéry (engine, názvy
    tried vo Freqtrade a MultiCharts, HTF feeder) a webapp (Pine súbor pre metadáta
    formulára, závislosti prepínačov, vrstvy grafu).
    """

    key: str
    title: str
    config_cls: type[StrategyConfig]
    profile_dir: Path
    default_profile: str
    #: Popisy parametrov pre formulár webapp: `pole -> {group, title, tooltip, …}`
    #: (`tradebot/strategies/<key>/params.py`). Je to **jediný** zdroj titulkov a tooltipov —
    #: Pine skript vzniká len na vyžiadanie a formulár na ňom nesmie závisieť. Rozsahy
    #: a defaulty sem nepatria: tie sú v configu a formulár si ich vyzdvihne odtiaľ.
    param_meta: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: Poradie skupín vo formulári (tak, ako ich vidí tester zhora nadol).
    param_groups: tuple[str, ...] = ()
    #: Pine zdroj — aby sa dala tá istá stratégia pozrieť na TradingView. **Voliteľný**:
    #: robí sa na vyžiadanie a keď je, `pine_input_count` stráži parser testu parity.
    pine_path: Path | None = None
    pine_input_count: int = 0
    #: Pine vstupy, ktoré sa vedome neportujú, a polia, kde sa default vedome líši.
    removed_inputs: frozenset[str] = frozenset()
    #: Pine vstupy, ktoré v configu ostávajú (parita panela), ale v porte nič nerobia — formulár ich neponúka.
    inert_inputs: frozenset[str] = frozenset()
    intentional_default_diffs: frozenset[str] = frozenset()
    #: závislosti prepínač -> podnastavenia (viď tradebot/strategies/ibs/meta.py)
    features: tuple[dict[str, Any], ...] = ()
    #: poznámky k poliam (napr. „Pine tento parameter nepoužíva")
    param_notes: dict[str, str] = field(default_factory=dict)
    #: polia, ktorých zmena rozbije paritu s Pine (sizing, časovanie prevzaté z TradingView).
    #: Formulár aj sweep na ne upozornia, ale nezakážu ich — je to rozhodnutie testera.
    parity_fields: frozenset[str] = frozenset()
    #: vrstvy grafu a ľudské názvy druhov kresieb
    layers: tuple[ChartLayer, ...] = ()
    #: Ktorý druh kresby nesie SL a TP úroveň obchodu. Analytika z nich počíta skutočnú
    #: vzdialenosť stopu a plánovaný RR — v `trades.json` je len to, čo Freqtrade nakoniec
    #: urobil, nie plán, ktorý engine vypočítal. Bez týchto mien sa tie dve vlastnosti
    #: jednoducho nepočítajú.
    sl_kind: str = ""
    tp_kind: str = ""
    #: Pole configu s dolárovým rizikom na obchod (IBS `maxLossDollar`, demo `riskDollar`).
    #: Monte Carlo z neho preškáluje obchody na iný účet — bez neho vie beh len premiešať.
    risk_field: str = ""
    #: Prepínač, ktorý sizing prepne na pevný počet kontraktov (IBS `legacyPineSizing`).
    #: Taký beh sa na iné riziko prepočítať nedá, aj keď `risk_field` v configu je.
    fixed_size_field: str = ""
    kind_titles: dict[str, str] = field(default_factory=dict)
    #: TF grafu, na ktorom stratégia bežala v TradingView
    default_timeframe: str = "3m"
    #: engine: (cfg, inst, chart_tf_minutes) -> Engine
    engine_factory: Callable[[StrategyConfig, InstrumentSpec, int], Any] | None = None
    #: Zdrojáky jadra stratégie v C# (`tradebot/strategies/<kľúč>/ports/csharp`), keď ho má. Také
    #: stratégie vie spustiť adaptér NinjaTrader; pod Freqtrade bežia cez most
    #: `tradebot.adapters.csharp`. `None` = stratégia je v Pythone.
    csharp_dir: Path | None = None
    #: Kľúč Python predlohy, ktorej je táto stratégia prepisom (`ibsnet` → `ibs`; kópia `…eod` ho dedí od
    #: svojho `…net`). Webapp podľa neho berie analytiku, audit a zaradenie predlohy — z mena kľúča sa to
    #: hádať nemá (audit M-WEB-10). `None` = stratégia nie je prepis.
    base_key: str | None = None
    #: Trh, pre ktorý je stratégia napísaná (kópia `<predloha><trh>`, `mtkorb` = zlato): `MNQ`, `ES`, `MYM`, `MGC`,
    #: `6E` alebo `BTC`. Testuje sa len na ňom a má len jeden základný profil `ZAKLAD_<trh>` (SMERNICA V2,
    #: krok 3a bod 8). `None` = stratégia pre všetky trhy.
    market: str | None = None
    #: Kľúč stratégie, ktorej Python kód táto stratégia používa ako svoju logiku (engine,
    #: state machine, zóny). Varianty ako IBSZones majú vlastný len ten kúsok, v ktorom sa
    #: od predlohy líšia — polia configu číta kód TAMTOHO balíka. Statická kontrola
    #: `test_param_parity.py` podľa toho vie, kde ich hľadať. `None` = balík je sebestačný.
    logic_of: str | None = None
    #: názvy tried v adaptéroch (shim vo Freqtrade user_data, šablóna v MultiCharts)
    #: Stratégia číta predošlú seansu (PDH/PDL, predošlé zatvorenie, overnight, gap, denné ATR, dni späť) — na
    #: futures bez back-adjustmentu ju skok pri rolovaní kontraktu zmýli. Kým indikátory naprieč dňami nebežia na
    #: back-adjustovanom rade (SMERNICA V2 U5.2), emulátor jej predvolene neplní vstupy v deň rolovania a 1 seansu po
    #: ňom (`skip_roll` „auto“, `tradebot.core.rolls`). Kópie trhov a C# porty ho dedia (`replace`).
    prior_session: bool = False
    freqtrade_class: str = ""
    multicharts_class: str = ""
    #: názov šablóny študie v deploy/multicharts/ (kopíruje sa do PowerLanguage editora)
    multicharts_template: str = ""
    #: informatívne TF, ktoré adaptér musí dodať (Freqtrade informative pairs, MC Data2)
    informative_tfs: Callable[[StrategyConfig], list[str]] | None = None
    #: (cfg, chart_tf_minutes) -> feeder s `load/feed/window_for`, alebo None (engine bez HTF)
    htf_feeder: Callable[[StrategyConfig, int], Any] | None = None
    #: Čo o ladení vie stratégia: odporúčané parametre, varovania, väzby medzi
    #: parametrami (`tradebot/strategies/<key>/hyperopt.py`). Generický hyperopt si ju
    #: vyzdvihne odtiaľto, menom ju nepozná; bez nej platí základ `StrategyHyperopt`.
    hyperopt_cls: type | None = None

    def __post_init__(self) -> None:
        """Polia veľkosti pozície (`SizingFields`) majú všetky stratégie — popis a závislosť
        `fixedQty → qty` dostane formulár odtiaľto, ak ich stratégia nepopísala sama. Skupina je
        tá, v ktorej má stratégia riziko na obchod."""
        meta = self.param_meta
        risk = meta.get(self.risk_field) or {}
        group = risk.get("group") or (self.param_groups[-1] if self.param_groups else "")
        missing = {n: m for n, m in sizing_params(group).items() if n not in meta}
        if missing:
            object.__setattr__(self, "param_meta", {**meta, **missing})
        if not any("qty" in f.get("params", ()) for f in self.features):
            object.__setattr__(self, "features", (*self.features, dict(SIZING_FEATURE)))

    @property
    def explainer_path(self) -> Path:
        """Vysvetlivka pre laika — `tradebot/strategies/<key>/docs/VYSVETLIVKA.md` (vedľa `configs/`)."""
        return Path(self.profile_dir).parent / "docs" / "VYSVETLIVKA.md"

    def explainer(self) -> str:
        """Text vysvetlivky (Markdown) alebo prázdny reťazec, keď stratégia vysvetlivku nemá."""
        p = self.explainer_path
        return p.read_text(encoding="utf-8") if p.is_file() else ""

    def public(self) -> dict[str, Any]:
        """Čo o stratégii dostane prehliadač."""
        return {
            "key": self.key,
            "title": self.title,
            "default_timeframe": self.default_timeframe,
            "layers": [layer.to_dict() for layer in self.layers],
            "kind_titles": dict(self.kind_titles),
            "has_explainer": self.explainer_path.is_file(),
            # live (NinjaTrader, MT5) beží len C# jadro — pythonová stratégia sa dá nasadiť až po porte
            "csharp": self.csharp_dir is not None,
            # predloha prepisu (`ibsnet` → `ibs`) — stránka podľa nej berie audit a trh, z mena ju neháda
            "base_key": self.base_key,
        }
