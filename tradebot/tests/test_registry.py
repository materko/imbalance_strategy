"""Registry stratégií: každá stratégia musí mať všetko, čo od nej adaptéry a webapp čakajú.

Toto je checklist z docs/STRATEGIE.md ako test — kto pridá stratégiu a niečo zabudne,
dozvie sa to tu, nie z výnimky vo webapp o týždeň neskôr.
"""

from __future__ import annotations

import json
from dataclasses import fields

import pytest

from tradebot.core import DrawKind, load_profile
from tradebot.strategies import STRATEGIES, get_spec

SPECS = list(STRATEGIES.values())
IDS = [s.key for s in SPECS]


def test_registry_has_ibs_and_keys_match():
    assert "ibs" in STRATEGIES
    for key, spec in STRATEGIES.items():
        assert spec.key == key
    with pytest.raises(KeyError, match="neznáma stratégia"):
        get_spec("neexistuje")


@pytest.mark.parametrize("spec", SPECS, ids=IDS)
def test_profiles_dir_has_titled_profiles_and_default_loads(spec):
    files = sorted(spec.profile_dir.glob("*.json"))
    assert files, f"{spec.key}: {spec.profile_dir} nemá žiadny profil"
    for p in files:
        data = json.loads(p.read_text(encoding="utf-8"))
        assert data.get("_title"), f"{p.name}: chýba _title pre webapp"
        assert data.get("_strategy", spec.key) == spec.key, f"{p.name}: _strategy nesedí"
    cfg, inst = load_profile(f"{spec.key}/{spec.default_profile}")
    assert isinstance(cfg, spec.config_cls) and inst.tick_size > 0


@pytest.mark.parametrize("spec", SPECS, ids=IDS)
def test_engine_sa_da_postavit_z_default_profilu(spec):
    assert spec.engine_factory is not None
    cfg, inst = load_profile(f"{spec.key}/{spec.default_profile}")
    engine = spec.engine_factory(cfg, inst, 3)
    assert engine.required_history > 0 and callable(engine.on_bar) and callable(engine.final_drawings)


@pytest.mark.parametrize("spec", SPECS, ids=IDS)
def test_pine_je_volitelny_ale_ked_je_tak_uplny(spec):
    """Pine skript sa robí **na vyžiadanie** — aby sa dala stratégia pozrieť na TradingView.

    Stratégia bez neho je v poriadku (formulár aj analytika bežia z balíka stratégie).
    Keď ale je, musí sedieť: `pine_input_count` stráži parser testu parity, aby sa
    nestalo, že sa polovica vstupov ticho prestane parsovať.
    """
    if spec.pine_path is None:
        assert spec.pine_input_count == 0, f"{spec.key}: počet Pine vstupov bez Pine súboru"
        return
    assert spec.pine_path.exists(), f"{spec.key}: pine_path ukazuje na neexistujúci súbor"
    assert spec.pine_input_count > 0


@pytest.mark.parametrize("spec", SPECS, ids=IDS)
def test_kazde_pole_formulara_ma_popis_v_baliku_strategie(spec):
    """Titulky a tooltipy sú v `tradebot/strategies/<key>/params.py`, nie v Pine.

    Pole bez popisu by vo formulári bolo holé meno premennej — a keďže Pine je
    voliteľný, nemá ho odkiaľ doplniť.
    """
    viditelne = {f.name for f in fields(spec.config_cls)} - spec.removed_inputs - spec.inert_inputs
    chyba = sorted(n for n in viditelne if not (spec.param_meta.get(n) or {}).get("title"))
    assert chyba == [], f"{spec.key}: bez titulku v params.py: {chyba}"
    bez_skupiny = sorted(
        n for n in viditelne - set(spec.config_cls.PORT_ONLY_FIELDS)
        if (spec.param_meta.get(n) or {}).get("group") not in spec.param_groups
    )
    assert bez_skupiny == [], f"{spec.key}: skupina mimo param_groups: {bez_skupiny}"
    navyse = sorted(set(spec.param_meta) - {f.name for f in fields(spec.config_cls)})
    assert navyse == [], f"{spec.key}: params.py popisuje polia, ktoré config nemá: {navyse}"


@pytest.mark.parametrize("spec", SPECS, ids=IDS)
def test_layers_and_features_reference_real_things(spec):
    names = {f.name for f in fields(spec.config_cls)}
    for layer in spec.layers:
        for kind in layer.kinds + layer.hollow_kinds:
            assert DrawKind(kind), f"{spec.key}: vrstva {layer.id} má neregistrovaný druh {kind!r}"
        assert set(layer.hollow_kinds) <= set(layer.kinds)
    for kind in spec.kind_titles:
        assert DrawKind(kind)
    seen: set[str] = set()
    for feat in spec.features:
        for sw in feat["switches"]:
            assert sw in names, f"{spec.key}: FEATURES prepínač {sw!r} nie je pole configu"
        for name in feat["params"]:
            assert name in names, f"{spec.key}: FEATURES pole {name!r} neexistuje"
            assert name not in seen, f"{spec.key}: {name} je v dvoch featurách"
            seen.add(name)


def test_freqtrade_shimy_z_registry_nacita_resolver_freqtradu(tmp_path):
    """Resolver Freqtradu chce v `user_data/strategies/` súbor s doslovným `class <Meno>(` a triedou, ktorej
    `__module__` je meno súboru. Shimy generuje `tradebot.adapters.freqtrade.shims` z registry (necommitujú sa) —
    každú stratégiu musí skutočný resolver nájsť; generátor zmaže len svoje staré súbory, cudzie nechá."""
    pytest.importorskip("freqtrade")
    from freqtrade.resolvers.strategy_resolver import StrategyResolver

    from tradebot.adapters.freqtrade.base import TradebotStrategyBase
    from tradebot.adapters.freqtrade.shims import MARKER, ensure

    (tmp_path / "Stara.py").write_text(MARKER + "\nclass Stara:\n    pass\n", encoding="utf-8")
    (tmp_path / "Vlastna.py").write_text("class Vlastna:\n    pass\n", encoding="utf-8")
    res = ensure(tmp_path)
    assert res["removed"] == ["Stara.py"] and (tmp_path / "Vlastna.py").exists()
    assert ensure(tmp_path) == {"written": [], "removed": []}          # druhý beh nič neprepisuje
    for spec in SPECS:
        assert spec.freqtrade_class, spec.key
        cls, _ = StrategyResolver._search_object(tmp_path, object_name=spec.freqtrade_class)
        assert cls is not None, f"{spec.key}: resolver nenašiel {spec.freqtrade_class}"
        assert cls.__module__ == spec.freqtrade_class and issubclass(cls, TradebotStrategyBase)


@pytest.mark.parametrize("spec", SPECS, ids=IDS)
def test_multicharts_signal_class_and_template(spec):
    """Študia musí existovať bez PowerLanguage (import je lazy) a šablóna ju musí importovať."""
    import importlib

    assert spec.multicharts_class and spec.multicharts_template
    mod = importlib.import_module(f"tradebot.strategies.{spec.key}.multicharts")
    cls = getattr(mod, spec.multicharts_class)
    assert cls.STRATEGY_KEY == spec.key
    template = spec.multicharts_template_path
    assert template.exists(), f"{spec.key}: chýba šablóna {template}"
    assert spec.multicharts_class in template.read_text(encoding="utf-8")


def test_drawkind_registry_is_open_and_stable():
    a = DrawKind.register("test_kind_x", "TEST_KIND_X")
    b = DrawKind.register("test_kind_x", "TEST_KIND_X")
    assert a is b and a == "test_kind_x" and a.value == "test_kind_x" and a.name == "TEST_KIND_X"
    assert DrawKind("test_kind_x") is a and DrawKind.TEST_KIND_X is a
    assert DrawKind.IMB_BOX.value == "imb_box"  # IBS druh dostupný aj bez explicitného importu stratégie
    with pytest.raises(ValueError):
        DrawKind("neexistuje")


@pytest.mark.parametrize("spec", SPECS, ids=IDS)
def test_entry_tag_prefix_konci_dvojbodkou(spec):
    """Analytika páruje obchod s kresbou cez `enter_tag.rsplit(":")` — prefix bez dvojbodky
    by vzdialenosť stopu aj plánovaný RR ticho zrušil."""
    pytest.importorskip("freqtrade")
    from importlib import import_module

    modul = import_module(f"tradebot.strategies.{spec.key}.freqtrade")
    trieda = getattr(modul, spec.freqtrade_class)
    assert trieda.ENTRY_TAG_PREFIX.endswith(":"), spec.key


@pytest.mark.parametrize("spec", SPECS, ids=IDS)
def test_bazy_strategie_koncia_na_istrategy_nie_na_object(spec):
    """Freqtrade pri hyperopte registruje moduly báz stratégie do cloudpickle „po hodnote"
    a zastaví sa až na `IStrategy`. Mixin s bázou `object` by dotiahol `builtins`, celý
    `builtins` by sa pickloval po hodnote a druhá dávka epoch spadne na rekurziu."""
    pytest.importorskip("freqtrade")
    from importlib import import_module

    trieda = getattr(import_module(f"tradebot.strategies.{spec.key}.freqtrade"), spec.freqtrade_class)
    moduly: set[str] = set()

    def ako_freqtrade(bases):
        for b in bases:
            if b.__name__ != "IStrategy":
                moduly.add(b.__module__)
                ako_freqtrade(b.__bases__)

    ako_freqtrade(trieda.__bases__)
    assert "builtins" not in moduly, f"{spec.key}: bázy vedú k `object`, hyperopt by spadol"


def test_stare_kluce_su_aliasy_premenovanych_strategii():
    """IBSNinja/ORBNinja sa 25. 9. 2026 premenovali na IBSNet/ORBNet; história behov, profily
    a odkazy so starým kľúčom musia ďalej patriť tej istej stratégii."""
    from tradebot.strategies import ALIASES, canonical_key

    assert canonical_key("ibsninja") == "ibsnet" and canonical_key("orbninja") == "orbnet"
    assert canonical_key("ibs") == "ibs" and canonical_key(None) is None
    assert get_spec("ibsninja") is STRATEGIES["ibsnet"]
    assert get_spec("orbninja") is STRATEGIES["orbnet"]
    for old, new in ALIASES.items():
        assert old not in STRATEGIES and new in STRATEGIES


@pytest.mark.parametrize("spec", SPECS, ids=IDS)
def test_kazda_strategia_ma_vysvetlivku_pre_laika(spec):
    """Okno „Ako funguje táto stratégia?" vo webapp číta `docs/VYSVETLIVKA.md` stratégie."""
    text = spec.explainer()
    assert text, f"{spec.key}: chýba {spec.explainer_path} — napíš vysvetlivku pre začiatočníka"
    assert text.startswith("# "), f"{spec.key}: vysvetlivka má začínať nadpisom „# <názov> — ako funguje\""
    assert "V jednej vete" in text, f"{spec.key}: vysvetlivke chýba úvod „V jednej vete\""
    assert "## " in text and "Stop" in text, f"{spec.key}: vysvetlivke chýbajú sekcie (aspoň stop a cieľ)"


def test_dvojity_kluc_v_registry_je_chyba():
    """M-CORE-9: dva balíky s tým istým kľúčom nesmú jeden druhého potichu prepísať."""
    from dataclasses import replace

    from tradebot import strategies as reg

    specs = tuple(reg.STRATEGIES.values())
    assert reg._registry(specs) == reg.STRATEGIES
    kopia = replace(specs[1], key=specs[0].key)          # skopírovaný balík so zabudnutým `key`
    with pytest.raises(ValueError, match="dvakrát"):
        reg._registry((*specs, kopia))
    assert not set(reg.ALIASES) & set(reg.STRATEGIES)


def test_profil_so_starym_klucom_sa_nacita(tmp_path):
    """M-CORE-7: `_strategy: "ibsninja"` v starom profile patrí dnešnej stratégii `ibsnet`."""
    import json

    from tradebot.core.config import load_profile, profile_dir
    from tradebot.strategies import get_spec

    spec = get_spec("ibsnet")
    src = profile_dir("ibsninja") / f"{spec.default_profile}.json"
    data = json.loads(src.read_text(encoding="utf-8"))
    data["_strategy"] = "ibsninja"
    stary = tmp_path / "stary.json"
    stary.write_text(json.dumps(data), encoding="utf-8")
    cfg, _ = load_profile(stary)
    assert type(cfg) is spec.config_cls
    cfg2, _ = load_profile(stary, strategy="ibsnet")      # starý kľúč v súbore, dnešný v argumente — nie je nezhoda
    assert cfg2 == cfg
