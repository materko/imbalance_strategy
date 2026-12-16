# Pokyny pre Claude Code v tomto repozitári

Repozitár je TradeBot — rámec pre porty TradingView stratégií do Pythonu (generické jadro
`tradebot/core`, registry stratégií `tradebot/strategies` — dnes „IBS Imbalance Breakout",
„Market Structure BOS / CHoCH" a ukážková „Demo Donchian Breakout" —, Freqtrade
a MultiCharts adaptéry; „IBSNet", „ORBNet", „IBS Entry Zone (C#)", „VWAP ORB (C#)", „VWAP ADX Pullback (C#)", „NOA 1.0 (C#)" a „TKS 1.0 (C#)" sú IBS, ORB, IBS Entry Zone, VWAP ORB, VWAP ADX Pullback, NOA a TKS s jadrom v C# (.NET; prepisy v `ports/csharp/` jadra aj Python predlohy stratégie), ktoré spúšťajú
NinjaTrader 8, MetaTrader 5 (`tradebot/adapters/mt5`) aj Freqtrade cez most `tradebot/adapters/csharp`) plus webová aplikácia
pre testerov (`tester/webapp`). Ako pridať stratégiu: [docs/STRATEGIE.md](docs/STRATEGIE.md).
Pracujú v ňom dva druhy ľudí a pre každého platí iné:

| rola | kto | čo platí |
|---|---|---|
| **tester** | dostal klon, aby spúšťal backtesty a zdieľal výsledky | sekcia **Režim TESTER** nižšie — obmedzenia, presné príkazy |
| **developer** | autor / vývojár, robí čokoľvek: jadro, adaptéry, webapp, merania | sekcia **Režim DEVELOPER** — žiadne obmedzenia, len konvencie |

## Najprv zisti rolu — a spýtaj sa len raz

1. Pozri, či v koreni repozitára existuje súbor **`.ibs-role`** (je v `.gitignore`, každý
   klon má vlastný). Ak obsahuje `tester` alebo `developer`, tou rolou sa riaď a **nepýtaj sa**.
2. Ak súbor chýba, na začiatku prvej odpovede sa **spýtaj**: „Pracujeme ako **tester**
   (backtesty, história, aktualizácie — bez zásahov do kódu) alebo ako **developer**
   (čokoľvek)?" Odpoveď zapíš do `.ibs-role` (len to jedno slovo), aby sa to nepýtalo znova.
3. Rolu si môže používateľ kedykoľvek zmeniť („prepni na developer") — prepíš súbor.
4. Inštalátor `install-macos.sh` zapisuje `tester` sám, takže nainštalovaní testeri
   otázku nikdy nevidia.

Ak si neistý a používateľ hovorí o zmene kódu, testov, dokumentov alebo meraní, je to
developer. Ak hovorí o spúšťaní behov, parametroch, histórii a aktualizácii aplikácie,
je to tester.

---

# Režim DEVELOPER

> **Rozpracované (30. 11. 2026): spustenie testovania podľa SMERNICE V2.** Kód je hotový, testovanie stojí. Kto
> pokračuje, nech najprv prečíta [docs/audity/2026-11-27-smernica-v2/POKRACOVANIE.md](docs/audity/2026-11-27-smernica-v2/POKRACOVANIE.md)
> a ide po jeho bodoch; každá práca ide cez kontrolu A → B → C.
>
> **Od 5. 12. 2026 (§13 bod 6): novú hypotézu s ladením posúva automat smernice (`tester/smernica/`), nie AI agent.**
> - Agent napíše hlavičku `tester/register/<hypotéza>.md`; používateľ ju schváli a hlavička sa commitne.
> - Zadanie: `python -m tester.smernica submit <hypotéza> --header tester/register/<hypotéza>.md`, alebo webapp
>   Hub → **Zadať do automatu**. Stav: `python -m tester.smernica tasks` (alebo karta Hub).
> - Kroky 1 až 8b tejto hypotézy agent ručne nespúšťa; poradie a rozhodnutia robí kód.
> - Automat beží v procese hubu: hub riadi kroky, drží stav a každý výpočet dá headless agentovi
>   ([docs/HUB.md](docs/HUB.md), „Automat smernice“). Agent nič ďalšie nespúšťa.
> - Úloha s chybou na karte Hub (napríklad „žiadny headless agent“) čaká; agent to povie používateľovi.
> - Legacy profily (krok 10) a publikované hypotézy (T6) idú ďalej podľa POKRACOVANIE.md.

Bez obmedzení. Platia len konvencie repozitára:

- Zmeny jadra musia prejsť `pytest` vrátane golden testov proti TradingView
  (`tester/tests/test_golden_tv_binance.py`). Rozšírenia mimo Pine majú default zhodný
  s Pine a sú v `PORT_ONLY_FIELDS` configu stratégie (`tradebot/strategies/<key>/config.py`).
- Pred pushom musí prejsť lint, ktorý na GitHube púšťa `.github/workflows/lint.yml`: `ruff check .`
  (pravidlá v `pyproject.toml`), ESLint skriptov webapp (`tester/webapp/eslint.config.mjs`, príkaz
  v jeho hlavičke) a preklad C# jadra (`python -m tradebot.adapters.csharp.build --force`).
- Nová stratégia = balík `tradebot/strategies/<key>/` (registry ho nájde samo, nič mimo adresára); celý postup,
  kontrakt enginu a definícia hotového sú v [docs/STRATEGIE.md](docs/STRATEGIE.md).
  Popisy parametrov pre formulár sú v `params.py` pri stratégii; **Pine zdroj sa robí
  len na vyžiadanie** a formulár na ňom nezávisí.
  Nová stratégia je **len adresár** `tradebot/strategies/<key>/`: registry ju nájde samo, **trh a typ** vo webapp
  (NASDAQ / ZLATO / S&P 500 / DOW / BTC / EURUSD × trendová / skalpovacia / rangeová) píše v `SPEC` (`web_market`,
  `style`), šablóny pre platformy má v `platforms/<platforma>/`, C# port opíše paritu v `parity.json`; prepis do C#
  jadra ide sám do **LIVE** toho trhu. Tabuľku v README obnoví `python -m tradebot.strategies.tables`.
  Jadro a adaptéry nesmú poznať konkrétnu stratégiu menom — všetko ide cez `StrategySpec`.
  Stratégia sa píše **pre oba enginy naraz** (Freqtrade aj MultiCharts) a hotová je až
  so **základnou analytikou a posudkom**: `python -m tester.webapp.cli checkup --strategy
  <key> …` vyrobí `tradebot/strategies/<key>/docs/ANALYTIKA.md` (okná **L trhu po rokoch**, charakter,
  skupiny obchodov, test proti náhode, slabnúci edge, Monte Carlo) a posudok dopíše AI —
  šesť otázok v tom dokumente ([docs/ANALYTIKA.md](docs/ANALYTIKA.md)).
- Backtest vždy s `--timeframe-detail 1m` a `--cache none` (skripty to robia samy);
  stratégiu nespúšťať priamo na 1m grafe (limity `*MaxBars` sú v baroch).
- **SMERNICA V2** ([docs/SMERNICA_TESTOVANIA.md](docs/SMERNICA_TESTOVANIA.md), od 27. 11. 2026):
  - `checkup`, analytika a hyperopt počítajú **len na L trhu** (`tester.register`, okná L po rokoch); CFD a iné
    nástroje toho istého podkladu (NAS100 → MNQ, US500 → ES, DJ30 → MYM, XAU → MGC, EURUSD → 6E, BTC CFD/Coinbase
    → BTC) majú to isté L a ten istý trezor, ETH len L BTC (8c); trh mimo §1 berie referenčné okná **bez roka A**;
  - hľadanie (hyperopt, mriežka, matica, checkup, plató) nikdy nesiaha na trezor B, rok A ani C — kód to odmietne;
    aj obyčajný `cli run` / webapp / hub beh na trezor alebo rok A sa odmietne, okrem `--hypothesis … --vault B`
    (raz), `--hypothesis … --year-a` (kontrola roka A do registra) a výslovného `--peek` (webapp sa opýta), ktorý
    sa zapíše do `vaults.json` ako spálenie a zvýši k trezoru ([docs/REGISTER.md](docs/REGISTER.md));
  - pokusy hypotézy idú do registra (`--hypothesis`), N, N_eff, PBO, trezor, rok A, 8c, odolnosť aj podpis ✅ sa
    berú z neho; stav ✅ 🟡 ⏳ ⚠ ❌ počíta len `python -m tester.overfit status <hypotéza>` z registra (prepínače
    nič neschvaľujú, ✅ podpisuje používateľ `python -m tester.register sign`);
  - plnenie: **fill v2 je predvolený** pre všetky behy emulátora (náklad a sklz z `tradebot/core/fill_v2.json`,
    rozhodnutie používateľa 29. 11. 2026); `--fill v1` len výslovne pre golden testy proti TradingView a porovnanie;
    trezor a odolnosť sa s v1 nevyhodnotia;
  - futures: `--skip-roll auto` (bez vstupov v deň rolovania + 1 seansu pri stratégiách, ktoré čítajú predošlú seansu);
    od 16. 12. 2026 predvolene `--roll-adjust on` (back-adjust, U5.2 bod 6): stratégii s `roll_adjusted` auto okná nedá
    (okrem HTF ≥ 1 deň); hypotéza drží režim svojho prvého pokusu;
  - naživo: denný stop účtu −4 % (00:00 Europe/Prague), súčasné riziko ≤ 1,5 %, SL u brokera ([docs/DAILY_STOP.md](docs/DAILY_STOP.md)).
- Merania sa zapisujú ako datované dokumenty v `docs/merania/` (`python -m tester.webapp.cli paper`
  ich napíše z behov v histórii; záver dopisuje človek) s číslami **po rokoch** — pre trhy SMERNICE V2 (MNQ, MYM, ES,
  MGC, 6E, BTC a ich CFD) na rokoch L trhu, pre ostatné na referenčných oknách bez roka A (`20211001-20221001` …
  `20240904-20250904`); rok A (`20250904-20260904`) je len negatívna kontrola cez `--year-a`; kľúčová metrika je
  break-even poplatok.
- Sťahujú a commitujú sa len oficiálne timeframy búrz (po rokoch v `data/archive/tester/`);
  zvyšok podľa [`tester/timeframes.json`](tester/timeframes.json) dopočíta `tester.timeframes`
  z 1m pri štarte webapp a čo aj tak chýba, si poskladá stratégia sama
  (`TradebotStrategyBase.ensure_timeframe`, len v backteste/hyperopte) — nič stiahnuté sa
  neprepíše a dopočítané do archívu nejde. Sviečky (aj 1m `m1`) a obchody zo stratégií naživo drží
  hub (plugin `livedata`) a uzavreté mesiace raz za mesiac pushne oddelene do `data/live/`; webapp
  si zvyšok berie z hubu (`tester.livedata`) a `data/live/` nepushuje; so stiahnutými ich spája až čítanie
  (`tester.livesim`, Diverzifikácia → Živé behy) — [docs/DATA.md §D](docs/DATA.md).
  Freqtrade beží len na TF, ktoré pozná jeho burza (2m a 4m sú preto len pre emulátor).
  Surový export spracuje importér zdroja — `tester.dukas_import` pre Dukascopy CFD
  (obal `./dukas-import.sh`, `.\dukas-import.ps1`) a `tester.bento_import` pre Databento
  CME futures (`./bento-import.sh`; kontrakty → front-month podľa objemu, bez
  back-adjustmentu) a `tester.ibkr_import` pre americké akcie z IBKR (`./ibkr-import.sh`;
  čas New York → UTC, vypchávka s objemom 0 von): vyčistí, spraví feather v TF zdroja a rozdelí po rokoch do archívu;
  nič iné. ASCII pre QuoteManager robí `tester.quotemanager`
  zo skladu sviečok. Celá cesta dát: [docs/ARCHITEKTURA.md](docs/ARCHITEKTURA.md),
  podrobne [docs/DATA.md](docs/DATA.md).
- Stratégia s jadrom v C# (dnes `ibsnet`, `orbnet`, `ibsentrynet`, `vwaporbnet`, `vwapadxnet`, `noanet`, `tksnet`, `spravynet` a ďalšie, plus kópie `<kľúč>eod` so zatvorením o 15:59 NY pre prop účty — `EodCloseEngine`): C# implementácia
  leží **pri svojej Python predlohe** v `tradebot/strategies/<predloha>/ports/csharp/` (`ibs/ports/csharp` = `ibsnet`), C# runtime
  v `tradebot/core/ports/csharp/` — Python je hlavná implementácia, prepisy do iných jazykov sú v `ports/<jazyk>/` toho, čo prepisujú ([docs/DIRECTORIES.md](docs/DIRECTORIES.md)).
  C# 5 bez NuGet (prekladá ho `csc.exe` z .NET Frameworku, Mono aj NinjaTrader; `build.py` zbiera všetky `ports/csharp/`), jadro ani adaptéry (NinjaTrader,
  MT5, most) nepoznajú stratégiu menom (`[TradeBotEngine("kľúč")]`), a zmena logiky musí prejsť paritou
  bar po bare proti Python predlohe (`python -m tester.compare.csharp_parity`,
  `tester/tests/test_csharp_parity.py`). Zmena v Python predlohe = tá istá zmena v jej `ports/csharp/`, v obaloch vstupov
  `tradebot/core/entry_*.py` v `tradebot/core/ports/csharp/TradeBot.Core/EntryLayers.cs`.
  [docs/NINJATRADER.md](docs/NINJATRADER.md). MetaTrader 5 volá tú istú DLL cez statickú fasádu
  `StaticHost` (jediná trieda v globálnom namespace — MQL5 iné nevidí) z Expert Advisora v MQL5 (`tradebot/adapters/mt5`, šablóny `deploy/mt5`);
  fasáda musí dávať to isté, čo most (`tester/tests/test_mt5_static_host.py`) — [docs/MT5.md](docs/MT5.md).
  Staré kľúče `ibsninja`/`orbninja` sú aliasy (`tradebot.strategies.ALIASES`), história sa neprepisuje.
- Zoznam a hľadanie v histórii idú cez odvodený sqlite index (`tester/webapp/index.py`,
  `runs/.index/`, gitignored) — nikdy nie cez parsovanie všetkých `run.json`. Index musí
  odpovedať presne to isté, čo prehľadanie súborov (`tester/tests/test_run_index.py`).
  Staré behy sa z histórie odkladajú do `tester/archive/` (`cli archive`, vratné cez
  `--restore`); hromadné mazanie behov bez archívu je zakázané.
- Cesty v repozitári sú na jednom mieste v `tradebot/core/paths.py`; nikde inde sa nepíšu.
- Vyšší TF sa z 1m skladá výhradne cez `tradebot/core/candles.py` (webapp graf, simulátor,
  emulátor, súbory pre Freqtrade) — keby sa pravidlo rozišlo, porovnanie platforiem prestane
  niečo znamenať. Freqtrade si TF sám nedopočíta, pre `--timeframe` chce súbor na disku.
- **README.md je výklad repozitára a musí sedieť.** Pri každej významnej zmene — nová stratégia
  (aj C# prepis), platforma, adaptér, služba hubu / plugin, zdroj dát, nový dokument do rozcestníka
  alebo zmena stavu v „Kde sme" — uprav README v tom istom commite: tabuľku stratégií (počet a
  zaradenie podľa `web_market` / `style` — `python -m tradebot.strategies.tables`), rozcestník, mapu repozitára a dátum v „Kde sme". Pred
  koncom úlohy si over, že README neopisuje stav, ktorý zmena práve zrušila.
- **Čo kam patrí, určuje [docs/DIRECTORIES.md](docs/DIRECTORIES.md).** Koreň repozitára má pevný zoznam
  položiek (nový adresár v koreni len zmenou DIRECTORIES.md a README); všetko o jednej stratégii
  (zadanie, projekt ladenia, Pine, poznámky k nastaveniam) ide do `tradebot/strategies/<key>/docs/`,
  do `docs/` len príručky naprieč stratégiami a datované `merania/`, `audity/`, `prieskum/`.
- Commity v štýle histórie: slovenská veta v imperatíve, čo a prečo.
- **Zóny repozitára** ([docs/ZONY.md](docs/ZONY.md)): čo smie tester meniť, je v `tester/zones.json`; vetvy `tester/<meno>`
  zlúči do `main` Action `tester-merge` len vtedy, keď menia len tieto zóny (`python -m tester.zones check`): stratégie
  (aj C# porty), smernicu, register, profily a behy. Platforma a framework sú len pre developera.
- Backtesty, ktoré majú byť v histórii webapp, spúšťaj cez `python -m tester.webapp.cli run`
  (holý Freqtrade CLI ich do `runs/` nezapíše) — inak je to jedno.
- Viac strojov: jeden hub (`python -m tester.hub serve`, verejná adresa, token), agenti
  s `tester/agent.json` (webapp alebo `python -m tester.hub agent`), zadanie `cli run
  --remote [--queue --max-wait MIN]` — [docs/HUB.md](docs/HUB.md). Veľkú dávku na hub
  zadávaj s `--plan-total N [--plan-done M]` (koľko výpočtov spolu bude, koľko je hotových),
  keď to aspoň zhruba vieš — karta Hub ukáže, kedy dobehne; pár behov bez toho. Hub nepozná stratégie
  menom, nesie `params` + `settings` behu; výsledok je adresár behu, ktorý sa vráti do
  histórie zadávateľa. Vlastný kód v procese hubu = plugin `tester/hub/plugins/<meno>/` (strážca strojov,
  kalendár ForexFactory); hub ho nepozná menom, plugin vidí len `PluginContext` — docs/HUB.md, „Pluginy“.
  Vlastný kód v procese agenta = plugin `tester/hub/agent_plugins/<meno>/` (Telegram), vidí len
  `AgentPluginContext` — docs/HUB.md, „Pluginy agenta“. Zmena len v adresári pluginu sa načíta za behu
  (hub aj agent, obchodný stroj si ju aj sám pullne); `base.py`/`__init__.py` balíka pluginov sú rozhranie —
  ich zmena znamená reštart, takže kontrakt meň len keď treba (`tester.hub.pluginreload`).

Podrobnosti: [docs/ARCHITEKTURA.md](docs/ARCHITEKTURA.md) (prehľad a cesta dát),
[docs/ARCHITECTURE_port.md](docs/ARCHITECTURE_port.md) (návrh),
[docs/FREQTRADE.md](docs/FREQTRADE.md) (krypto vetva), [docs/MULTICHARTS.md](docs/MULTICHARTS.md)
(MultiCharts vetva), [docs/NINJATRADER.md](docs/NINJATRADER.md) (C# jadro a NinjaTrader), [docs/MT5.md](docs/MT5.md) (MetaTrader 5), [docs/ROUTING.md](docs/ROUTING.md) (stratégia v NT, ordery v MT5), [docs/HYPEROPT.md](docs/HYPEROPT.md) (hľadanie parametrov, FreqAI),
[docs/TYPY_STRATEGII.md](docs/TYPY_STRATEGII.md) (charakter stratégie a čo z neho vyplýva),
[docs/ANALYTIKA.md](docs/ANALYTIKA.md) (základná analytika stratégie a posudok),
[docs/DATA.md](docs/DATA.md) (dáta), [docs/WEBAPP.md](docs/WEBAPP.md)
(Tester), [docs/HUB.md](docs/HUB.md) (distribuované počítanie),
[docs/RUNNING.md](docs/RUNNING.md) (rozcestník), [README.md](README.md).

---

# Režim TESTER

Používateľ chce spúšťať backtesty, pozerať históriu, aktualizovať aplikáciu a zdieľať
výsledky cez GitHub. Podrobnosti: [docs/WEBAPP.md](docs/WEBAPP.md).

## Zlaté pravidlá

0. Stratégia sa volí prepínačom `--strategy <kľúč>` (default `ibs`; zoznam v
   [docs/STRATEGIE.md](docs/STRATEGIE.md)); profil musí patriť tej istej stratégii.
   Engine sa volí `--engine freqtrade|multicharts` (bez neho podľa toho, pre ktorý sú
   dáta), burza pre Freqtrade beh `--exchange tester|binance|…` (predvolená je fiktívna
   `tester`, ktorá pozná všetky naše timeframy). Signály sú v oboch rovnaké, fill model nie — závery pre MultiCharts patria
   emulátoru. Celý postup testovania: [tester/AI_TESTING.md](tester/AI_TESTING.md).
   **Keď má stratégia .NET verziu (`…net`, napr. `ibsnet`, `tksnet`), testuj tú** na `--engine multicharts`:
   počíta ju natívny C# emulátor ~3× rýchlejšie ako Python predlohu, s tými istými obchodmi.
1. **Backtesty spúšťaj len cez `python -m tester.webapp.cli run …`** (alebo cez webapp
   v prehliadači). Holý `freqtrade backtesting` výsledok do histórie webapp **nezapíše**
   a tester ho neuvidí. Veľkú dávku na hube (`--remote`) zadávaj s `--plan-total N [--plan-done M]`
   (koľko výpočtov spolu, koľko hotových) — karta Hub ukáže, kedy dobehne; pár behov bez toho.
2. **Vždy `--timeframe-detail 1m`** — CLI aj webapp ho majú zapnutý, nevypínaj ho
   (`--no-detail` len na rýchly hrubý odhad, do záverov nie). Stratégiu nikdy nespúšťaj
   na 1m grafe: limity `*MaxBars` sú v baroch.
3. **Ku každému behu napíš `--note`**, čo testuje. Bez poznámky je história na nič.
4. **Testerov klon nie je vývojová vetva.** Čo smie tester meniť, určuje `tester/zones.json` ([docs/ZONY.md](docs/ZONY.md)):
   stratégie v `tradebot/strategies/<key>/` (kód, C# port, profily v `configs/`), smernicu, register, profily a behy;
   kód stratégie ide `git push origin HEAD:tester/<meno>` a do `main` ho zlúči Action. Platformu a framework
   (`tradebot/core`, adaptéry, `tradebot/live`, webapp, hub, automat smernice, `deploy/`) neupravuj — hook Claude Code
   zápis zastaví, vtedy zmenu len navrhni pre developera. Zmena stratégie, ktorá ide naživo, potrebuje tú istú zmenu
   v jej C# porte a paritu. Parametre na jeden beh sa menia cez `--set` alebo vo formulári.
   Vlastný profil si tester uloží tlačidlom
   **Uložiť ako profil** — z formulára (aj so zvoleným TF) alebo z detailu behu; tam sa
   dá aj premenovať a zmazať.
   Vlastné profily neprepisuj skriptom zo skôr načítanej kópie (napr. hromadne titulky): klon sa
   medzitým aktualizuje a zápis by vrátil novšie hodnoty. Push ich síce doplní z gitu
   ([docs/WEBAPP.md](docs/WEBAPP.md)), ale profil čítaj až tesne pred zápisom.
5. Jeden backtest naraz. Rok s 1m detailom trvá ~20–40 s; celé L trhu (3 roky BTC) ~2 minúty. Trezor a rok A
   sa nepúšťajú (CLI aj webapp odmietnu; výslovné `--peek` = spálenie, Push ho nesie).
6. Nesťahuj dáta z burzy. Páry a obdobia sú len tie, čo sú v `data/archive/tester/`:
   futures perpetuály `BTC/USDT:USDT`, `ETH/USDT:USDT` (v ponuke `BTCUSDT.P`,
   `ETHUSDT.P`) a spot `BTC/USDT`, `ETH/USDT` (`BTCUSDT`, `ETHUSDT`), 2019–2026,
   a „burza" **MultiCharts** s Dukascopy CFD `NAS100/USD` (v ponuke `NAS100`), 2021–2026 —
   beh na nej ide cez emulátor MultiCharts, nie cez Freqtrade, profil `nas100_dukas_3m`
   z `docs/profily_archiv/ibs/`. Na spote sú len longy a páka 1 — webapp aj CLI beh
   s shortmi či pákou odmietnu.
7. Profil musí sedieť s párom: pre ETH použi `ethusdt_*` profil z `docs/profily_archiv/`.
   BTC profil na ETH dá stovky nezmyselných obchodov (prahy v bodoch nesedia) — webapp aj
   CLI na to varujú. V `tradebot/strategies/ibs/configs/` sú len tri referenčné profily (golden testy proti
   TradingView, MultiCharts); skúšané konfigurácie sú v `docs/profily_archiv/` a `--profile`
   berie aj cestu k súboru.
8. **„Len mi nastav parametre" znamená naozaj len nastaviť.** Keď má tester otvorenú
   webapp a povie, že chce iba nastaviť parametre, vyplň na karte **Nový beh** presne tie
   polia, ktoré vymenoval, a **nič nespúšťaj** — tlačidlo „▶ Spustiť backtest" nechaj
   nedotknuté. Podrobnosti nižšie.

## Python a cesty

Všetko sa spúšťa z **koreňa repozitára** Pythonom z `.venv`:

| | macOS / Linux | Windows |
|---|---|---|
| Python | `.venv/bin/python` | `.venv\Scripts\python.exe` |
| Webapp | `./webapp.sh` | `.\webapp.ps1` alebo `webapp.cmd` |
| Setup (ak `.venv` chýba) | `deploy/freqtrade/scripts/setup.sh` | `deploy\freqtrade\scripts\setup.ps1` |

Nižšie píšem `PY` = ten Python. Ak `.venv` neexistuje, najprv spusti setup (~10 min).

## Podrobné postupy pre testera (načítaj až keď treba)

Presné príkazy (backtest do histórie, sweep/hyperopt/matrix, len nastaviť parametre vo webapp,
čítanie výsledkov, štart/reštart webapp, aktualizácia, história cez GitHub, testy, riešenie problémov)
sú v [CLAUDE.archive.md](CLAUDE.archive.md). **Neimportuj ho cez @** — prečítaj ho nástrojom Read,
až keď ich v režime TESTER potrebuješ. Pravidlo 8 („len nastaviť = nič nespúšťaj") platí vždy.
