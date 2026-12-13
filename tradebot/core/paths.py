"""Kde v repozitári čo leží — jediné miesto, kde sú cesty napísané.

```
data/archive/tester/<zdroj>/<trh>/  sviečky po rokoch — v gite
data/live/                         uzavreté mesiace sviečok a obchodov z naživo — v gite (pushuje hub)
data/tester/<zdroj>/<trh>/         pracovná podoba archívu — gitignored
data/quotemanager/<zdroj>/         ASCII exporty na import do QuoteManagera — gitignored
deploy/freqtrade/                  čo potrebuje Freqtrade: configy búrz, skripty, user_data
deploy/multicharts/                čo potrebuje MultiCharts: setup
deploy/mt5/                        čo potrebuje MetaTrader 5: EA exekútora, štartovacie ini
tradebot/core/ports/csharp/              C# runtime (NinjaTrader natívne, MT5 cez .NET import, Freqtrade cez most)
tradebot/strategies/<kľúč>/ports/csharp/ C# implementácia stratégie vedľa jej Python predlohy
tradebot/strategies/<kľúč>/platforms/    obaly stratégie pre platformy (multicharts/, ninjatrader/, mt5/)
tester/runs/, tester/profiles/     história behov a configy testerov — v gite (bez kresieb)
tester/sweeps/                     výsledky mriežok, matíc a overení hyperoptu — v gite
tester/runs/.charts/               kresby behov pre graf, prepočítané na vyžiadanie — gitignored
```

Dáta sa delia podľa toho, **kto ich konzumuje** — nie podľa engine. `tester/` je sklad
sviečok, ktorý číta Tester **oboma enginmi** (Freqtrade aj emulátor MultiCharts čítajú ten
istý súbor, práve preto sa dajú porovnať). `quotemanager/` je z neho odvodený výstup pre
MultiCharts v inom formáte (bar razený zatvorením, objem celé číslo, CSV); späť ho nikto
nečíta, vyrobí sa znova jedným príkazom.

V sklade sa sviečka z Binance a sviečka z Dukascopy líšia zdrojom, nie tým, čím ich kto prehrá — tá istá stratégia beží cez Freqtrade aj cez
emulátor MultiCharts na ktoromkoľvek páre (`tester.engines`). Preto je adresárom **zdroj**
(`binance`, `coinbase`, `dukascopy`) a nie platforma. Freqtrade dostane svoj koreň
prepínačom `--datadir`, ktorý mu `tester.engines` poskladá tak, aby jeho vlastná
konvencia (`futures/` a prípona `-futures`) vyšla na tú istú cestu.

`deploy/` je integračná vrstva — to, čo treba na strane cudzej aplikácie, aby v nej adaptér
bežal. Kód tam nie je (ten je v `tradebot/adapters/`) a dáta tiež nie.

Sklad (`data/tester/`) sa skladá z archívu príkazom
``python -m tester.data_archive merge`` a nikdy sa necommitujú — celý súbor by sa pri
každom doťahovaní dát pridal do histórie gitu znova, kým uzavretý rok v archíve sa už
nikdy nezmení.
"""

from __future__ import annotations

from pathlib import Path

from .env import getenv

__all__ = [
    "REPO", "NIGHTSEARCH_DIR", "LEGACY_STATE_DIR",
    "DATA", "DATA_ARCHIVE", "LIVE_DATA", "LIVE_CANDLES", "LIVE_TRADES", "LIVE_INSTANCES", "TESTER_ARCHIVE", "TESTER_DATA", "DERIVED_MANIFEST", "rolls_file", "ticks_dir",
    "QUOTEMANAGER_DATA", "NINJATRADER_DATA",
    "DEPLOY_DIR", "FREQTRADE_DIR", "FREQTRADE_USER_DIR", "BACKTEST_RESULTS",
    "MULTICHARTS_DIR", "NINJATRADER_DIR", "MT5_DIR", "PLATFORMS_SUBDIR", "ZAKLAD_JSON", "platform_templates",
    "STRATEGIES_DIR", "CSHARP_DIR", "CSHARP_BIN", "CSHARP_DLL", "CSHARP_HOST", "PLATFORM_CODE",
    "TESTER_DIR", "FAULTSIM_DIR", "FAULTSIM_EXE", "RUNS_DIR", "PROFILES_DIR", "STRATEGY_AUDIT", "TMP_PROFILES", "ANALYTICS_DIR",
    "SWEEPS_DIR", "CHART_CACHE", "ARCHIVE_DIR", "ZONES_FILE", "ROLE_FILES", "TESTER_GITHOOKS",
    "HUB_DIR", "AGENT_CONFIG", "AGENT_STATE", "HUB_PULL_REQUEST", "HUB_PULL_RESULT", "HUB_PULL_CONFLICTS", "HUB_DELIVERED",
    "HUB_ROBUST", "SMERNICA_WORK", "SMERNICA_JOBS", "HUB_SMERNICA",
    "HUB_LIVE_DB", "LIVE_DIR", "LIVE_CURSOR", "LIVE_CURSOR_WEBAPP", "LIVE_MIRROR", "LIVE_MIRROR_CURSOR",
    "LIVE_SECRETS", "LIVE_APPLY_STATE", "LIVE_MT5_DIR", "LIVE_DATA_CURSOR", "LIVE_DATA_HUB",
    "TELEGRAM_CONFIG", "TELEGRAM_STATE", "TELEGRAM_CURSOR", "LIVE_JOURNAL", "LIVE_JOURNAL_STATE",
    "LIVE_JOURNAL_CURSOR", "HUB_TELEGRAM_CONFIG", "HUB_TELEGRAM_STATE",
    "HUB_PLUGINS_DIR",
    "DOCS_DIR", "MERANIA_DIR",
    "ARCHIVE_ROOTS", "REGISTER_DIR", "REGISTER_HEAD_DIR", "VAULTS_FILE", "C_SOURCE_DIR", "K_EFF_DIR", "REGISTER_LEDGER_FILE", "FILL_V2_FILE",
    "CALIBRATION_WORK", "RESEARCH_DIR", "RESEARCH_HYPOTHESES", "RESEARCH_PLUGINS", "RESEARCH_RUNS", "RESEARCH_TASKS",
]

#: Koreň repozitára — `tradebot/core/paths.py` → `tradebot/core` → `tradebot` → repo.
REPO = Path(__file__).resolve().parents[2]

# -- Dáta ------------------------------------------------------------------- #

#: Koreň všetkých dát (docs/DIRECTORIES.md). V gite sú len `archive/` a `live/`; ostatné podadresáre sú
#: odvodené a pomenované podľa konzumenta, nie platformy.
DATA = REPO / "data"
#: Sklad sviečok, `data/tester/<zdroj>/<trh>/…` — odvodený z archívu, gitignored.
TESTER_DATA = DATA / "tester"
#: Zoznam sviečok, ktoré nevznikli sťahovaním, ale prepočtom z 1m (`tester.timeframes`).
#: Vďaka nemu ich `data_archive split` nepridá do gitu — dopočítať sa dajú kedykoľvek.
DERIVED_MANIFEST = TESTER_DATA / ".derived.json"
#: ASCII exporty pre QuoteManager, `data/quotemanager/<zdroj>/…` — výstup zo skladu.
QUOTEMANAGER_DATA = DATA / "quotemanager"
#: Textové súbory na import histórie do NinjaTradera (`tester.ninjatrader export`) — výstup zo skladu.
NINJATRADER_DATA = DATA / "ninjatrader"
#: Stiahnuté sviečky po rokoch, v gite. **`archive/tester/` zrkadlí `tester/` cestu za cestou**, takže `split`/`merge`
#: je obyčajné kopírovanie koreň na koreň a nikde sa cesty neprekladajú. Uzavretý rok sa
#: už nezmení, takže jeho blob v histórii existuje raz; celý súbor by pribudol pri každom
#: sťahovaní znova.
DATA_ARCHIVE = DATA / "archive"
#: Dáta zo stratégií, ktoré bežali naživo (NinjaTrader, MT5): sviečky a skutočné obchody z live telemetrie
#: (`tester.livedata`, docs/DATA.md „Živé dáta“). Drží ich hub (plugin `livedata`) a **uzavreté mesiace**
#: raz za mesiac pushne sem do gitu — **oddelene** od stiahnutých: nič odtiaľto nejde do `data/tester/` ani do
#: `data/archive/` a stiahnuté sa nikdy neprepíše. Spája ich až čítanie (`tester.livesim`): stiahnuté po
#: začiatok živého behu, odtiaľ to, čo stratégia naozaj videla.
LIVE_DATA = Path(getenv("LIVE_DATA") or DATA / "live")
#: `<platforma>/<symbol>/<tf>-<YYYY-MM>.feather` — 1m z `m1`, TF grafu z `bar`; mesiac na súbor, nech sa
#: uzavretý mesiac v gite už nemení.
LIVE_CANDLES = LIVE_DATA / "candles"
#: `<inštancia>/<YYYY-MM>.feather` — obchody u brokera (vyplnenia spárované podľa id orderu), mesiac zatvorenia.
LIVE_TRADES = LIVE_DATA / "trades"
#: `<inštancia>.json` — kto to bol: platforma, účet, symbol, TF, stratégia, behy s profilmi a ich config.
LIVE_INSTANCES = LIVE_DATA / "instances"

# -- Integrácia s platformami ----------------------------------------------- #

DEPLOY_DIR = REPO / "deploy"

FREQTRADE_DIR = DEPLOY_DIR / "freqtrade"
#: `--userdir` Freqtradu: shimy stratégií pre resolver (`strategies/<Trieda>.py`, generuje
#: `tradebot.adapters.freqtrade.shims`, necommitujú sa), hyperopt loss,
#: výsledky, logy.
#: Sviečky tu **nie sú** — tie idú cez `--datadir`.
FREQTRADE_USER_DIR = FREQTRADE_DIR / "user_data"
BACKTEST_RESULTS = FREQTRADE_USER_DIR / "backtest_results"

MULTICHARTS_DIR = DEPLOY_DIR / "multicharts"
#: Spoločné súbory NinjaTradera 8 mimo stratégií (dnes žiadne: šablóny stratégií sú v ich balíkoch).
NINJATRADER_DIR = DEPLOY_DIR / "ninjatrader"
#: Spoločné súbory MetaTraderu 5 mimo stratégií: EA exekútora (`TradeBotExecutor.mq5`) a štartovacie `ini/`.
MT5_DIR = DEPLOY_DIR / "mt5"
#: Obaly stratégie pre platformy ležia v jej balíku: `tradebot/strategies/<kľúč>/platforms/<platforma>/` (šablóna
#: študie MultiCharts `<Meno>_Signal.py`, stratégia NinjaTradera `<Meno>.cs`, Expert Advisor MT5 `<Meno>.mq5`).
#: Nová stratégia tak nemení nič v `deploy/` — testeri píšu len do adresára stratégie (8. 12. 2026).
PLATFORMS_SUBDIR = "platforms"
#: Podklad stratégie pre základné profily ZAKLAD_<trh> (SMERNICA V2 krok 3a): domovský trh, cenové polia,
#: koniec seansy v kóde — `tradebot/strategies/<key>/zaklad.json` (docs/STRATEGIE.md).
ZAKLAD_JSON = "zaklad.json"

# -- C# jadro ---------------------------------------------------------------- #

#: Balíky stratégií; C# implementácia stratégie je v `<kľúč>/ports/csharp/` vedľa Python predlohy.
STRATEGIES_DIR = REPO / "tradebot" / "strategies"


def platform_templates(platform: str, pattern: str) -> list[Path]:
    """Šablóny pre platformu (`multicharts`, `ninjatrader`, `mt5`): spoločné z `deploy/<platforma>/` a obaly všetkých
    stratégií z `tradebot/strategies/*/platforms/<platforma>/`, zoradené podľa mena súboru. Platforma ich inštaluje
    do jedného adresára, preto dve rovnomenné šablóny sú chyba, nie tiché prepísanie."""
    found = [*(DEPLOY_DIR / platform).glob(pattern), *STRATEGIES_DIR.glob(f"*/{PLATFORMS_SUBDIR}/{platform}/{pattern}")]
    seen: dict[str, Path] = {}
    for f in found:
        if f.name in seen:
            raise ValueError(f"šablóna {f.name} pre {platform} je dvakrát: {seen[f.name]} a {f}")
        seen[f.name] = f
    return [seen[n] for n in sorted(seen)]
#: Parametre plnenia fill v2 (SMERNICA V2 §3, `tradebot.core.fill`) — tick, náklad a sklz futures, spread CFD.
FILL_V2_FILE = REPO / "tradebot" / "core" / "fill_v2.json"
#: C# runtime (`TradeBot.Core`, `TradeBot.Backtest`, `TradeBot.Host`) vedľa Python runtime v `tradebot/core` —
#: beží v NinjaTraderi a MT5 natívne a pod Freqtrade cez most `tradebot/adapters/csharp`.
CSHARP_DIR = REPO / "tradebot" / "core" / "ports" / "csharp"
#: Preložené assembly — gitignored, most si ich zostaví sám (`tradebot.adapters.csharp.build`).
#: `TRADEBOT_CSHARP_BIN` ich presmeruje tam, kam sa dá písať: v Docker image agenta je `tradebot/`
#: pripojené len na čítanie (`docker/Dockerfile.agent`), preklad (~1 s) ide do `/tmp` kontajnera.
CSHARP_BIN = Path(getenv("CSHARP_BIN") or CSHARP_DIR / "bin")
CSHARP_DLL = CSHARP_BIN / "TradeBot.dll"
CSHARP_HOST = CSHARP_BIN / "TradeBot.Host.exe"
#: Čo z repozitára je nainštalované na platformách (NinjaTrader, MT5) — git pathspecy voči koreňu: C# runtime
#: a porty stratégií, ich preklad, adaptéry a šablóny. Commit, ktorý mení len iné veci (webapp, hub, Python),
#: kód na platforme nezastará (`tester.hub.gitcode.has_platform_code`).
PLATFORM_CODE = ("tradebot/core/ports/csharp", "tradebot/strategies/*/ports/csharp/*", "tradebot/adapters/csharp",
                 "tradebot/adapters/ninjatrader", "tradebot/adapters/mt5", "deploy/ninjatrader", "deploy/mt5",
                 "tradebot/strategies/*/platforms/ninjatrader/*", "tradebot/strategies/*/platforms/mt5/*")

# -- Tester (webapp) -------------------------------------------------------- #

TESTER_DIR = REPO / "tester"
#: Simulátor porúch adaptéra NinjaTradera: náhradné typy NT s falošným brokerom a hostiteľ scenárov
#: (`tester.faultsim`); preklad ide k ostatným assembly, do NinjaTradera sa neinštaluje.
FAULTSIM_DIR = TESTER_DIR / "faultsim"
FAULTSIM_EXE = CSHARP_BIN / "TradeBot.FaultSim.exe"
#: `TRADEBOT_RUNS` ho presunie inam (úloha automatu smernice na agentovi má vlastnú históriu v adresári úlohy).
RUNS_DIR = Path(getenv("RUNS") or TESTER_DIR / "runs")
PROFILES_DIR = TESTER_DIR / "profiles"
#: staré (vyladené) profily ako pevné vstupy testov parity — od SMERNICE V2 (27. 11. 2026) nie sú vo webapp;
#: `<kľúč>/configs/*.json` z repozitára stratégií a `_tester/*.json` z tester/profiles
TEST_PROFILES_DIR = TESTER_DIR / "tests" / "fixtures" / "profiles"
#: audit stratégií zo stránky výsledkov (trieda A / B / C, Sortino, C# jadro) — webapp ho ukazuje pri názve stratégie
STRATEGY_AUDIT = TESTER_DIR / "audit.json"
#: výber stratégií a profilov, ktoré webapp ukazuje (C# jadro, top 3 zo stránky výsledkov); bez súboru ukáže všetko
WEBAPP_SELECTION = TESTER_DIR / "webapp_vyber.json"
#: Dočasné profily rozbehnutých behov — vedľa histórie, ale gitignored.
TMP_PROFILES = RUNS_DIR / ".profiles"
#: História analytiky. Vedľa behov, nie v nich: analytika nie je beh, je to pohľad na
#: viac behov naraz — a rovnako ako behy sa zdieľa cez git (Push ju commituje).
ANALYTICS_DIR = TESTER_DIR / "analytics"
#: Výsledky hromadných behov — mriežka (sweep), matica trhov, overenie víťaza hyperoptu
#: a jeho okolie. Jeden súbor na celok s tabuľkou bodov (parametre + metriky); jednotlivé
#: body do `runs/` nejdú, lebo ich sú tisíce. Bod sa dá kedykoľvek prehrať ako obyčajný
#: beh. Zdieľa sa cez git ako história behov.
#: s `TRADEBOT_RUNS` (úloha automatu smernice) ide sklad celkov k histórii úlohy, aby overenia hyperoptu putovali s ňou
SWEEPS_DIR = RUNS_DIR / ".sweeps" if getenv("RUNS") else TESTER_DIR / "sweeps"
#: Archív behov — beh, ktorý sa z histórie odložil (`cli archive`), leží celý (config,
#: výsledok, obchody, log) v gzipovanom JSONL. Tisíce adresárov v `runs/` tým padnú na
#: pár súborov, ale nič sa nestratí: `cli archive --restore` beh vráti presne späť.
#: Ide do gitu ako história behov.
ARCHIVE_DIR = TESTER_DIR / "archive"
#: Zóny repozitára — čo smie meniť tester a čo je aplikácia (`tester.zones`, docs/ZONY.md).
ZONES_FILE = TESTER_DIR / "zones.json"
#: Rola klonu pre Claude Code a hooky (`tester` / `developer`, gitignored; CLAUDE.md). `.tradebot-role` píše
#: inštalátor pre macOS, `.ibs-role` CLAUDE.md — platí prvý, ktorý existuje.
ROLE_FILES = (REPO / ".ibs-role", REPO / ".tradebot-role")
#: Git hooky klonu testera (`core.hooksPath`, `python -m tester.zones install-hook`).
TESTER_GITHOOKS = TESTER_DIR / "githooks"
#: Register pokusov podľa SMERNICE V2 (§2, U6/U7): hlavička hypotézy `<hypotéza>.md` (commit pred prvým behom),
#: pokusy `<hypotéza>.jsonl` (len pridávanie) a trezory so zámkami a počiatočným k `vaults.json`. Ide do gitu.
_REGISTER_ENV = getenv("REGISTER") or getenv("TRADEBOT_REGISTER")
REGISTER_DIR = Path(_REGISTER_ENV or TESTER_DIR / "register")
#: Commitnutá podoba registra bez gitu (`TRADEBOT_REGISTER_HEAD`): úloha automatu smernice na agentovi dostane od hubu
#: register aj jeho commitnutý stav; „je commitnuté“ a „je v HEAD / upstream“ sa potom čítajú z tohto adresára.
REGISTER_HEAD_DIR = Path(_h) if (_h := getenv("REGISTER_HEAD")) else None
#: automat nočného hľadania (mimo gitu) a jeho stav spred SMERNICE V2 — zdroj odhadu legacy N (`register legacy-all`)
NIGHTSEARCH_DIR = REPO / ".nightsearch"
LEGACY_STATE_DIR = NIGHTSEARCH_DIR / "archiv_pred_V2"
VAULTS_FILE = REGISTER_DIR / "vaults.json"
#: Správy kontroly zdroja trezoru C (sviečky NinjaTradera proti Databentu, `tester.c_source`, 2A 4. 12. 2026).
C_SOURCE_DIR = REGISTER_DIR / "c_source"
#: Mesačný PnL kľúčov trezoru na L pre k_eff (§13 bod 1, `python -m tester.register k-eff`), `<TRH>.json`.
K_EFF_DIR = REGISTER_DIR / "k_eff"


def _git_common_dir(repo: Path) -> Path | None:
    """Spoločný `.git` klonu (aj z worktree: `.git` je súbor s `gitdir:` a ten má `commondir`), bez volania gitu."""
    g = repo / ".git"
    try:
        if g.is_dir():
            return g
        if g.is_file():
            d = Path(g.read_text(encoding="utf-8").split("gitdir:", 1)[1].strip())
            d = d if d.is_absolute() else (repo / d)
            c = d / "commondir"
            if c.is_file():
                cd = Path(c.read_text(encoding="utf-8").strip())
                return (cd if cd.is_absolute() else d / cd).resolve()
            return d
    except (OSError, IndexError):
        return None
    return None


#: lokálny denník registra (otvorenia zámkov, spotrebované tokeny a behy trezoru / roka A / publikovaného testu)
#: v spoločnom `.git` klonu: `git checkout` ani `git clean` registra ho nevrátia a všetky worktree ho zdieľajú
#: (47_B D2, 49_A F3); s vlastným `TRADEBOT_REGISTER` (testy, iný register) alebo bez gitu vedľa registra
REGISTER_LEDGER_FILE = (REGISTER_DIR / ".ledger.jsonl" if _REGISTER_ENV or _git_common_dir(REPO) is None
                        else _git_common_dir(REPO) / "tradebot_register_ledger.jsonl")
#: Kresby enginu pre graf páru (`<run_id>.json.gz`) a výsledok kontroly prehrania.
#: Megabajty na beh a z uloženého configu sa dajú kedykoľvek prepočítať, takže do gitu
#: nejdú — každý klon si ich počíta sám, až keď graf niekto otvorí.
CHART_CACHE = RUNS_DIR / ".charts"

# -- Distribuované počítanie (tester.hub) ----------------------------------- #

#: Stav hubu: zoznam agentov, fronta výpočtov a odovzdané výsledky (`results/<id>.zip`).
#: Gitignored — hub je jeden proces na verejnom stroji, jeho stav nikto nezdieľa.
#: `TRADEBOT_HUB_DATA` ho presunie inam (druhý hub na tom istom stroji, skúška proti
#: dočasnému stavu) — platí pre `serve` aj pre `token add --local` a ďalšie `--local` príkazy.
HUB_DIR = Path(getenv("HUB_DATA") or TESTER_DIR / "hub_data")
#: Konfigurácia agenta v tomto klone: adresa hubu, token, či prijíma a či posiela
#: výpočty. Každý klon má vlastnú, preto gitignored.
AGENT_CONFIG = TESTER_DIR / "agent.json"
#: Stav agenta: čo poslal na hub a ešte sa nevrátilo, čo preň počíta. Prežije reštart.
AGENT_STATE = TESTER_DIR / "agent_state.json"
#: Agent v kontajneri (`TRADEBOT_HUB_PULL=host`): pokyn ⟳ z karty Hub zapíše sem, hostiteľ naň
#: spraví `git pull` (`docker/host-pull.sh`, systemd path jednotka) a výsledok dá do
#: `HUB_PULL_RESULT`. Mená súborov má aj ten skript. Gitignored — patria stroju.
HUB_PULL_REQUEST = TESTER_DIR / "hub_pull_request"
HUB_PULL_RESULT = TESTER_DIR / "hub_pull_result"
#: Netrackované súbory, ktoré by pull prepísal a líšia sa od origin/main: `docker/host-pull.sh`
#: ich odloží sem do `<dátum>/<cesta>` (zhodné zmaže). Gitignored.
HUB_PULL_CONFLICTS = TESTER_DIR / "hub_pull_conflicts"
#: Behy, ktoré agent spočítal pre iného zadávateľa a už ich odovzdal: von z `runs/`, aby
#: sa nebili s tými istými behmi, keď ich zadávateľ pushne (pull by spadol), a po pár
#: dňoch preč (`tester.hub.delivered`). Gitignored — patria zadávateľovi, nie tomuto klonu.
HUB_DELIVERED = TESTER_DIR / "hub_delivered"
#: Odolnosť cez hub (`tester.hub.robustjob`): `jobs/<id>/` = meranie, ktoré počíta tento agent (zadanie, log,
#: výsledok; po odovzdaní preč), `results/<id>.zip` = meranie, ktoré tento klon zadal a vyzdvihol z hubu.
#: Gitignored — patrí stroju, do registra ide až zápis zadávateľa.
HUB_ROBUST = TESTER_DIR / "hub_robust"
#: Automat smernice (`tester.smernica`): `<hypotéza>/state.json` (hotové kroky, víťaz hľadania), profil kandidáta,
#: výstup walk-forwardu a logy príkazov. Gitignored — pravdou je register, stav len skracuje pokračovanie po reštarte.
SMERNICA_WORK = TESTER_DIR / "smernica_work"
#: Úlohy automatu smernice, ktoré počíta tento agent (`jobs/<id>/`: zadanie, register úlohy, log, výsledok).
SMERNICA_JOBS = SMERNICA_WORK / "jobs"
#: Automat smernice v hube: `work/<hypotéza>/` (stav krokov, kandidát, behy z úloh), `repo/` (klon registra, z ktorého
#: hub commitne a pushne), `bundles/` (zadania úloh pre agentov) a `git.json` (remote a deploy kľúč).
HUB_SMERNICA = HUB_DIR / "smernica"

# -- Výskum udalostí (tester.research, docs/VYSKUM.md) ---------------------- #
#: Kód výskumného enginu (Etapa 1: Data Guard, premenné, hypotézy, skener, výsledky, baseline, štatistika, report).
RESEARCH_DIR = TESTER_DIR / "research"
#: Konfigurácie výskumných hypotéz `<id>.json` — v gite, commit pred prvým experimentom.
RESEARCH_HYPOTHESES = RESEARCH_DIR / "hypotheses"
#: Vlastné premenné a udalosti `<meno>.py` — nová hypotéza bez zmeny jadra výskumu.
RESEARCH_PLUGINS = RESEARCH_DIR / "plugins"
#: Výstupy experimentov `<experiment>/` (JSON, CSV, Parquet, HTML). Gitignored — pravdou je udalosť `research` v registri.
RESEARCH_RUNS = Path(getenv("RESEARCH_RUNS") or TESTER_DIR / "research_runs")
RESEARCH_TASKS = RESEARCH_DIR / "tasks"

# -- Kalibrácia smernice (tester.calibration, docs/audity/2026-12-13-kalibracia-smernice) -- #
#: Syntetické behy kalibrácie `<experiment>/runs.jsonl` (checkpoint, čas, seed, verzia kódu). Gitignored a izolované:
#: produkčný register, trezory ani živé dáta sa nečítajú na zápis.
CALIBRATION_WORK = Path(getenv("CALIBRATION_WORK") or TESTER_DIR / "calibration_work")

# -- Live telemetria (tradebot.live, docs/LIVE.md) -------------------------- #

#: Udalosti zo spustených stratégií na hube (`live.sqlite`) — vedľa stavu hubu, gitignored.
HUB_LIVE_DB = HUB_DIR / "live.sqlite"
#: Lokálny stav live telemetrie tohto klonu: kurzory do spoolu platforiem a zrkadlo hubu
#: pre webapp. Každý stroj má vlastný, gitignored. `TRADEBOT_LIVE_DIR` ho presunie inam
#: (druhá webapp na tom istom stroji, testy proti dočasnému zrkadlu).
LIVE_DIR = Path(getenv("LIVE_DIR") or TESTER_DIR / "live")
#: Kurzor agenta do spoolu (súbor → offset); posúva sa až po potvrdení hubom.
LIVE_CURSOR = LIVE_DIR / "cursor.json"
#: Kurzor webapp do lokálneho spoolu (keď webapp beží na obchodnom PC, číta ho priamo).
LIVE_CURSOR_WEBAPP = LIVE_DIR / "cursor_webapp.json"
#: Zrkadlo udalostí hubu pre webapp — hub dole = webapp ukazuje, čo má.
LIVE_MIRROR = LIVE_DIR / "mirror.sqlite"
#: Kurzor zrkadla do hubu (`{"hub_url", "cursor"}` = posledný prevzatý rowid hubu); pri zmene
#: adresy hubu začína od nuly, lebo rowid iného hubu nič neznamená.
LIVE_MIRROR_CURSOR = LIVE_DIR / "mirror_cursor.json"
#: Heslá účtov platforiem z hubu, zašifrované DPAPI na tento stroj a používateľa
#: (`<account>.bin`) — nikdy v gite, nikdy v čitateľnej podobe (docs/LIVE.md, fáza 2b).
LIVE_SECRETS = LIVE_DIR / "secrets"
#: Posledný požadovaný stav z hubu a čo z neho agent aplikoval (`tradebot.live.apply`);
#: po reštarte agent hlási to isté, kým hub nepošle nový.
LIVE_APPLY_STATE = LIVE_DIR / "apply_state.json"
#: Pracovné adresáre MT5 drivera po účtoch: štartovací ini, pid, log, prípadná portable
#: kópia terminálu (`<account>/…`).
LIVE_MT5_DIR = LIVE_DIR / "mt5"
#: Telegram na agentovi (docs/LIVE.md, „Telegram“): token bota, povolené chaty a čo hlásiť —
#: tajomstvo, preto v gitignored `LIVE_DIR`; env `TRADEBOT_TELEGRAM_TOKEN` / `_CHATS` ho prebijú.
TELEGRAM_CONFIG = LIVE_DIR / "telegram.json"
#: Kurzor správ do spoolu (posúva sa až po odoslaní), otvorené vstupy pre P&L, posledný `update_id`
#: príkazov a lokálne prepnutia režimu z Telegramu, kým ich hub neprevezme.
TELEGRAM_STATE = LIVE_DIR / "telegram_state.json"
#: Kurzor Telegramu do spoolu (súbor → offset), nezávislý od kurzora shippera na hub.
TELEGRAM_CURSOR = LIVE_DIR / "telegram_cursor.json"
#: Denník obchodov agenta (`tester.hub.agent_plugins.telegram.journal`): zámery vstupov, vyplnenia, zrušenia a výstupy s P&L
#: zo spoolu — pre 🧾 Obchody a 📈 Výkon v Telegrame. JSONL, len pribúda.
LIVE_JOURNAL = LIVE_DIR / "journal.jsonl"
#: Kontext inštancií a posledné zapísané `seq` denníka (aby výpadok nič nezdvojil).
LIVE_JOURNAL_STATE = LIVE_DIR / "journal_state.json"
#: Kurzor denníka do spoolu, nezávislý od shippera aj od správ Telegramu.
LIVE_JOURNAL_CURSOR = LIVE_DIR / "journal_cursor.json"
#: Kurzor exportu živých dát zo zrkadla do `LIVE_DATA` (posledné `events.id`, ktoré už je v sviečkach).
LIVE_DATA_CURSOR = LIVE_DIR / "livedata_cursor.json"
#: Živé dáta z hubu, ktoré ešte nie sú v gite (bežiaci mesiac, mesiac pred pushom) — ten istý tvar ako
#: `LIVE_DATA`; čítanie dá oba korene dokopy. Bez hubu sem webapp exportuje vlastné zrkadlo.
LIVE_DATA_HUB = LIVE_DIR / "data_live_hub"
#: Telegram na hube (pre všetky pluginy hubu) — vedľa stavu hubu, gitignored; ten istý tvar ako na agentovi.
HUB_TELEGRAM_CONFIG = HUB_DIR / "telegram.json"
#: Starý stav strážcu hubu (agent offline/online); prvý štart pluginu `watchdog` ho prevezme.
HUB_TELEGRAM_STATE = HUB_DIR / "telegram_state.json"
#: Pluginy hubu (`tester.hub.plugins`): každý má `<meno>/` s `config.json`, stavom a zásobou.
HUB_PLUGINS_DIR = HUB_DIR / "plugins"

# -- Dokumentácia ----------------------------------------------------------- #

DOCS_DIR = REPO / "docs"
#: Datované merania. Píše sem `tester.paper`, inak sa písali ručne.
MERANIA_DIR = DOCS_DIR / "merania"

# -- Archív ----------------------------------------------------------------- #

#: Dvojica (archív, pracovný strom) pre `data_archive split|merge`. Keďže `archive/tester/` zrkadlí
#: `tester/`, stačí jediná, a `data/archive/` ani `data/live/` sa nikdy nestanú pracovným stromom;
#: zoznam ostáva, aby sa testy dali púšťať nad dočasným adresárom.
#: Sklad sviečok v archíve — zrkadlo `TESTER_DATA`. Importéry píšu sem, nie o úroveň
#: vyššie: `data/archive/<zdroj>/…` by `merge` do `data/tester/` nepreniesol.
TESTER_ARCHIVE = DATA_ARCHIVE / "tester"

ARCHIVE_ROOTS: tuple[tuple[Path, Path], ...] = ((TESTER_ARCHIVE, TESTER_DATA),)


def ticks_dir(source: str, archive: Path | None = None) -> Path:
    """Tickové obchody zdroja v archíve (`tradebot.core.ticks`). Mimo `futures/`: nie sú sviečky, `merge`
    ich do `data/tester/` neprenáša (mesačná prípona nie je ročná) a čítajú sa priamo z archívu."""
    return (archive if archive is not None else TESTER_ARCHIVE) / source / "ticks"


def rolls_file(source: str, stem: str, archive: Path | None = None) -> Path:
    """`<stem>-1m.rolls.json` futures zdroja v archíve (rolovania kontraktov, `tester.bento_import`)."""
    return (archive if archive is not None else TESTER_ARCHIVE) / source / "futures" / f"{stem}-1m.rolls.json"
