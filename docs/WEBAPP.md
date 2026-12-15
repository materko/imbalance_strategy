# Webová aplikácia pre testerov

Lokálna stránka nad backtestom: tester si nastaví parametre stratégie,
vyberie pár a obdobie, spustí beh a po dobehnutí vidí to isté, čo Strategy Tester
v TradingView — štyri karty (Total PnL, Max drawdown, Profitable trades, Profit
factor), graf výnosnosti (kumulatívny PnL, buy and hold, stĺpce za obchod) a zoznam
obchodov. Každý beh sa uloží do gitu (výsledok, obchody a celý config — kresby grafu nie,
tie sa prepočítajú, keď graf otvoríš), takže história sa dá pushovať a pullovať medzi
testermi a hľadať v nej podľa parametrov.

**Najdlhšie série** sú v detaile behu pod dôvodmi výstupu: koľko ziskov a koľko strát
prišlo za sebou, kedy to bolo, koľko na tom účet celkovo zarobil či stratil — a pod tým
obchody, z ktorých je séria zložená (klik na riadok ich ukáže na grafe). Priemerný winrate
zamlčí, že sedem strát za sebou naozaj prišlo; toto nie. Série počíta tá istá definícia
peňazí ako zvyšok súhrnu (`tradebot.core.money`), takže sedia v oboch enginoch; starší beh
ich v `run.json` nemá a detail si ich dopočíta z obchodov (natrvalo ich dopíše
`python -m tester.webapp.cli recompute --write`). Z príkazového riadka to isté vypíše
`python -m tester.webapp.cli show <beh>`. V prehľadovej tabuľke histórie je z toho stĺpec
`Séria +/−` a na karte **Analytika** (aj v `ANALYTIKA.md`) je tá istá dvojica nad obchodmi
zo všetkých vybraných behov.

**Engine si vyberáš** — `Freqtrade` (backtest Freqtradu) alebo `MultiCharts (emulátor)`
(ten istý runner, ktorý beží v štúdii, s brokerom podľa MultiCharts). Ponuka ukazuje len tie,
pre ktoré sú na disku dáta: Freqtrade potrebuje súbor pre zvolený timeframe, emulátor jediný
1m súbor. Krypto sa teda dá prehrať aj emulátorom a Dukascopy CFD aj cez Freqtrade — z toho
je porovnanie oboch ciest. Výsledok má v oboch prípadoch rovnaký tvar a história ich nerozlišuje
(engine je v detaile behu a dá sa podľa neho hľadať).

Pozor: signály sú v oboch enginoch rovnaké, **fill model nie**. Pre Dukascopy symboly je
referenciou emulátor — sedí s tým, čo v MultiCharts naozaj pobeží
([MULTICHARTS.md §E](MULTICHARTS.md), [FREQTRADE.md §G](FREQTRADE.md)).

## Spustenie bez Dockeru

Treba len **Python 3.11+ (64-bit)** a **git**; na macOS ešte `brew install ta-lib`
(Freqtrade ho potrebuje). Skript pri prvom spustení sám postaví `.venv`
(freqtrade + balík `tradebot`, zhruba 10 minút), pri štarte zloží dáta z archívov v gite,
ak chýbajú, a otvorí prehliadač na http://127.0.0.1:8765.

**Windows**: klonuj repozitár a dvojklikni na `webapp.cmd` v jeho koreni (obíde
ExecutionPolicy len pre tento skript), alebo v PowerShelli:
```powershell
git clone https://github.com/materko/imbalance_strategy.git
cd imbalance_strategy
.\webapp.ps1
```
Ak PowerShell odmietne spustiť `.ps1`, použi `webapp.cmd` alebo raz povoľ
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

**macOS jedným príkazom** — skript `install-macos.sh` overí a doinštaluje Xcode Command
Line Tools, Homebrew, `python@3.12` a `ta-lib`, spýta sa, kam repozitár klonovať a ako sa
má priečinok volať, aké meno testera a e-mail použiť pre git, naklonuje (alebo aktualizuje)
repozitár, postaví `.venv`, zloží dáta z archívu, dá na Plochu „IBS Backtester.command"
a ponúkne spustenie:
```bash
curl -fsSL https://raw.githubusercontent.com/materko/imbalance_strategy/main/install-macos.sh | bash
```
Otázky číta z terminálu, takže funguje aj cez `curl | bash`. Opakované spustenie len
aktualizuje, čo treba. Meno testera ide do `git config` repozitára a do `TRADEBOT_USER`
v spúšťači na Ploche, takže webapp ho má predvyplnené.

**macOS / Linux ručne**:
```bash
brew install ta-lib            # len macOS, raz
git clone https://github.com/materko/imbalance_strategy.git
cd imbalance_strategy
./webapp.sh
```

Koreňové `webapp.*` sú len obaly nad `tester/scripts/webapp.*`.
Voliteľné: `-Port 9000` / `TRADEBOT_WEB_PORT=9000`, `-NoBrowser` / `NO_BROWSER=1`.
Server sa ukončí Ctrl+C. Aktualizácia kódu je `git pull` v koreni repozitára.

Pri vypnutí (Ctrl+C, reštart po aktualizácii kódu) sa bežiace aj čakajúce behy zapíšu do histórie ako `failed`
s dôvodom a ich Freqtrade podprocesy sa ukončia. Otvorená karta Live vypnutie nezdrží: jej stream sa ukončí sám
a zvyšné spojenia server po 5 s zruší. Tesne pred auto-reštartom fronta nové behy odmieta („webapp sa práve
reštartuje…", zadaj o chvíľu znova). To isté platí pre beh spustený priamo z CLI bez webapp — Ctrl+C ho zapíše
ako `failed` a Freqtrade ukončí.

Na macOS beží webapp pod `caffeinate -i`: inak ju systém v okne Terminálu na pozadí utlmí
(App Nap) a pri nečinnosti uspí. Agent hubu vtedy pošle heartbeat len raz za 10–20 minút,
hub ho vyhlási za offline a karta Live sa nesťahuje. Zatvorené veko Mac uspí aj tak.

**Docker** (alternatíva, bez Git tlačidiel v UI):
```bash
docker compose -f docker/docker-compose.yml run --rm --service-ports webapp
```

## Čo si aplikácia doplní pri štarte

Než začne počúvať, dorobí, čo chýba, a povie to na konzole:

1. **sviečky z archívu** — `data_archive merge`, keď v `data/tester/` chýba čokoľvek, čo
   je v `data/archive/` (nestačí, že tam je „aspoň niečo": s jediným rozbaleným zdrojom by
   bola ponuka párov poloprázdna);
2. **vyššie timeframy z 1m** — podľa [`tester/timeframes.json`](../tester/timeframes.json),
   dnes 2m, 3m, 4m, 5m, 15m, 30m, 1h, 4h, 1d, 1w. Freqtrade si ich z 1m nedopočíta, chce
   súbor na disku. Doplní sa len to, čo chýba; stiahnuté z burzy sa neprepisuje a
   dopočítané sa necommituje ([docs/DATA.md](DATA.md));
3. **ASCII pre QuoteManager** — pre symboly, ktoré bežia v MultiCharts (`TRADEBOT_QUOTEMANAGER=all`
   aj krypto, `=off` nič).

Prvý štart po pridaní timeframu preto chvíľu trvá (u nás 43 súborov ≈ 10 s), ďalšie už nie.
Ručne: `python -m tester.timeframes` a `python -m tester.data_archive merge`.

Ani to však nie je podmienka: **keď súbor pre beh chýba, poskladá si ho stratégia sama**
pri štarte behu (`ensure_timeframe` vo Freqtrade adaptéri, [docs/DATA.md](DATA.md)). Stačí
mať 1m sviečky — ponuka enginov to už tak aj počíta.

**Burza** je vlastný výber vedľa enginu. Predvolená je **Tester** — fiktívna burza
(`tester/ftexchange.py`), ktorá pozná naše páry aj všetky timeframy z `timeframes.json`,
takže 2m aj 4m sa dajú backtestovať a hyperoptovať, hoci ich Binance nemá. V ponuke je aj
skutočná burza, odkiaľ sviečky sú (Binance, prípadne nosná burza pre CFD) — na kontrolu, či
sa niečo nerozišlo s realitou; overené je, že na tom istom páre a profile dá **obchod po
obchode to isté** ([meranie](merania/BURZA_tester_vs_binance_2026-09-09.md)). Pri emulátore
MultiCharts je pole zamknuté: ten burzu nepotrebuje, číta priamo 1m sviečky.

Jediná podmienka behu sú 1m sviečky ([docs/FREQTRADE.md](FREQTRADE.md)).

## Vzhľad

Karty sú v úzkej ľavej lište ako ikony s popiskou, v skupinách Výskum (Stratégie, Nový beh, História, Analytika,
Diverzifikácia, IB) a Prevádzka (Hub, Live, Live diverzifikácia); dole je prepínač témy (tmavá → svetlá → podľa systému). Na obrazovke do 1000 px je lišta pás hore. Predvolená je tmavá téma (takmer čierna, akcent `#19c8a2`), svetlá a „podľa systému"
ostávajú na prepnutie a voľba sa drží v prehliadači. Písmo je Inter, čísla v tabuľkách a kartách
JetBrains Mono (Google Fonts; bez siete systémové písmo). Vzhľad je posledná vrstva `static/app.css`.

Nad obsahom každej karty je **horná lišta**: kde som (TradeBot Lab / karta), čipy **Hub** (agenti online, výpočty
v rade a bežiace) a **Live** (koľko inštancií stratégií naživo beží z koľkých; klik prepne na tú kartu), vetva a stav gitu, Pull / Push a meno testera.
Obnovujú sa s bodkami pri záložkách (každých 30 s), čip Hub chýba, keď hub nie je nastavený. Karty
Hub, Live a Analytika začínajú riadkom dlaždíc s hlavnými číslami: Hub — agenti online, voľné sloty
na počítajúcich agentoch, koľkí prijímajú výpočty, fronta; Live — bežiace inštancie, účty, aktívne
nasadenia a stroje s platformou; Analytika — obchody, break-even, winrate, okná nad poplatkom, test
proti náhode a edge v čase, pod súhrnom ešte **päť okien** ako stĺpce (break-even mínus poplatok
v každom referenčnom okne, keď je analytika z jedného trhu).

## Meno testera

V hornej lište je pole s menom. Ukladá sa ku každému behu (stĺpec v histórii,
hľadanie `user~jana`) a použije sa ako autor commitu pri Push. Drží sa v tomto
prehliadači; predvolené je `TRADEBOT_USER` z prostredia, inak `git config user.name`.

**Za proxy s prihlásením (Authelia).** Keď požiadavka príde s hlavičkou `Remote-User` (Authelia ju
nastavuje cez nginx `auth_request` aj Traefik `forwardAuth`), meno je prihlásený používateľ: pole
v lište je len na čítanie a server ho použije namiesto čohokoľvek, čo príde zo stránky — pri behoch,
pri Push aj pri akciách v Live (reštart, pauza, nasadenie, účty), kde ide ako `by` do auditu hubu.
Bez hlavičky sa nič nemení. Inú hlavičku nastaví `TRADEBOT_WEB_AUTH_HEADER` (napr. `X-Forwarded-User`),
prázdna hodnota čítanie vypne. Proxy musí hlavičku od klienta prepísať (šablóny Authelie to robia) a
webapp nemá byť dostupná mimo proxy — inak si meno môže ktokoľvek poslať sám.

## Stratégie

**Výber, čo webapp ukazuje** (8. 11. 2026): keď existuje `tester/webapp_vyber.json` (`paths.WEBAPP_SELECTION`),
katalóg, výber stratégie aj profily vo formulári ukážu len stratégie a profily v ňom — dnes C# jadro zo stránky
výsledkov, pri každej nastavenia 1–3 zo stránky (SPRÁVY všetky 4) a profily aktívnych živých nasadení. Súbor a C#
profily (presne parametre Python predlohy zo stránky) píše ranná úloha `.nightsearch/glwebvyber.py --apply`;
ostatné stratégie sú celkom dole, každá len s najviac 3 profilmi s analytikou (stratégia zo stránky s nastaveniami
1–3 zo stránky, `"dole"` v súbore); ostatné profily ostávajú na disku. Bez súboru webapp ukáže všetko.

Úvodná karta (adresa bez `#`; ostatné karty majú `#new`, `#history`…) je katalóg: každá stratégia
registry ako karta s trhom a typom (`web_market` a `style` zo `SPEC` stratégie, to isté, čo triedi výber stratégie vo formulári),
krivkou a číslami **najlepšieho behu** z histórie (zisk, PF, RR, winrate, drawdown, break-even poplatok)
a jedným profilom **naj** — nasadený naživo, inak podľa stavu z registra a PF v2 na L. Vedľa najlepšieho behu
je riadok **register** naj profilu: PF v2 na L, roky L s PF > 1 (treba ⌈2/3⌉), obchody za rok (priemer a najmenší
rok) a trezor t / t_req (§13). Štítok **⚙** ukazuje úlohu automatu smernice na hube (krok, postup, odhad).
Pod číslami je počet profilov po skupinách: z repozitára a vlastné. „Prešiel smernicou“ vo výbere stratégie
(„✓ smernica“), vo výbere profilu a v Diverzifikácii znamená stav ✅ alebo 🟡 z kópie stavu registra v profile
(`/api/meta` → `smernice_profiles`), nie prefix mena. Skupina „prešli smernicou“ v katalógu (smernica V1,
čísla z roka A v názve profilu), značky auditu V1 a štítok „nová“ sú zrušené (§13, 5. 12. 2026). C# porty (`tksnet`, `tksneteod`) nemajú vlastnú kartu, sú pri
predlohe so štítkom **C#** a ich profily sú v jej zozname. Nasadenia na účtoch (karta Live, z hubu —
bez hubu sa neukážu) dávajú štítky **● BEŽÍ** (nasadenie je aktívne a inštancia v spoole žije, aj keď trh
stojí) a **■ ZASTAVENÁ** (pozastavené, vypnuté, alebo aktívne, ale inštancia mlčí); pri viacerých nasadeniach
s počtom, v tooltipe účet, profil a stav každého. To isté ukazuje profil „naj“ (beží / zastavený) a okno
Hodnotenie. Nad mriežkou je hľadanie (`/`, hľadá aj v menách profilov), filtre trh / typ,
stav (všetky / ● bežiace / ■ zastavené, s počtom) a poradie. Typ **LIVE** v katalógu = stratégie nasadené na účtoch, najprv bežiace, potom
zastavené (vo formulári Nový beh je LIVE ďalej skupina C# portov). Poradie:
stav (z registra, potom PF v2 na L), typ, naživo nasadené najprv, posledný beh, abecedne. Stratégie bez dobrého
behu, bez stavu v registri a bez úlohy automatu sú v zbalenom bloku pod mriežkou.

**Stav a stĺpce SMERNICE V2** (U10, 28. 11. 2026; [SMERNICA_TESTOVANIA.md](SMERNICA_TESTOVANIA.md) §5):

- **Štítok na karte:** stav rodiny = najlepší stav jej profilov — **✅** schválená (brány, trezor a podpis
  používateľa), **🟡** demo (brány prešli, bez trezoru, legacy alebo zo štúdie), **⏳** chýba krok smernice alebo
  meranie, **⚠** legacy so zápornou správou, **❌** uzavretá; **— nezmerané**, kým stav nikto nespočítal.
  ● BEŽÍ / ■ ZASTAVENÁ sú zvlášť (nasadenia).
- **Filter Stav** má tie isté stavy s počtom. **Zoradiť → stav (V2)** (predvolené): najprv stav, potom PF v2 na L
  — nikdy podľa roka A ani trezoru.
- **Panel Profily** má stĺpce:
  - Stav;
  - PF v2 (náklady fill v2);
  - PF po haircute (Harvey–Liu) — info;
  - DSR pri N_eff / N — info;
  - PBO — info;
  - N / N_eff;
  - t / t_req (FDR BHY nad k_eff) a k trezoru;
  - Sortino (WF OOS a trezory) — info;
  - obchody za rok (priemer a najmenší rok);
  - roky L s PF > 1 (treba ⌈2/3⌉);
  - MC 95 % DD;
  - iné trhy (príbuzný / iný typ);
  - rok A — sivou, len kontrola.

  Rozhodujúca brána, ktorá neprešla, je **červená**, nespočítaná **„—“** (nikdy 0). DSR, PBO, haircut a Sortino sú
  podľa §13 len informácia: sivou so značkou „info“, nikdy červené.
- **Odkiaľ sú čísla:** stav aj stĺpce počíta skript (`python -m tester.robust … --hypothesis <h> --hyperopt wf.json
  --save` → `_robust` v profile so značkou `smernica: V2`). Webapp nič neodhaduje; staré `_robust` spred V2 sa neukazuje.
- **Hyperopt len na L trhu:** ladenie aj walk-forward, ktoré siahajú na trezor B, rok A alebo C trhu zo SMERNICE V2 §1
  (MNQ, MYM, ES, MGC, 6E, BTC), webapp odmietne s chybou ([REGISTER.md](REGISTER.md)). Overenie víťaza beží na L po rokoch.

**Hodnotenie stratégie** — klik kamkoľvek na kartu (alebo tlačidlo „Hodnotenie") otvorí okno so všetkým,
čo o stratégii s daným profilom vieme; profil (aj profily C# portov) sa prepína hore v okne, predvolený je
profil **naj** z karty. Dáta dáva `/api/catalog/<kľúč>/report?profile=…` (`tester/webapp/api/catalog_report.py`),
nič sa nepočíta nanovo z trhu:

- **Výkon** — behy profilu na piatich referenčných oknách z histórie (prednostne jeden `cli checkup`,
  inak najnovší beh každého okna), ich obchody spojené do jednej krivky (prekryv okien sa nezapočíta dvakrát):
  zisk, zisk/rok, PF, RR, winrate, max DD krivky, zisk/DD, obchody/rok, ziskové okná, séria strát; krivka
  s drawdownom, stĺpce po oknách, tabuľky po rokoch a oknách a mesačná mapa výnosov. Bez behov okien sú
  čísla z posledného behu profilu a okno napíše príkaz `cli checkup`, ktorý ich doplní.
- **Analytika** a **Posudok** — `docs/ANALYTIKA.md` stratégie po sekciách (charakter, skupiny obchodov,
  test proti náhode, slabnúci edge, série, bootstrap) a posudok AI; keď je analytika z iného profilu, okno to povie.
- **Nastavenie** — trh a typ, rodina (predloha + C# porty), nasadenia naživo a parametre profilu odlišné od defaultov.
- **Behy a dokumenty** — posledné behy profilu (klik = detail v Histórii), ďalšie dokumenty stratégie
  a merania z `docs/merania/`, ktoré ju menujú; **Ako funguje** = vysvetlivka.

Najlepší beh je beh s aspoň 40 obchodmi, PF nad 1 (a nie nezmyselne vysoký, do 50) a drawdownom pod
35 %, s najväčším ziskom na jednotku drawdownu. **RR** je dosiahnutý pomer priemerného zisku a priemernej
straty obchodu (PF × straty / zisky), nie nastavenie stratégie. Čísla profilu sú z najlepšieho behu s týmto
profilom (beh nesie meno profilu alebo cestu k súboru, páruje sa podľa mena súboru); bez behu ostane
„bez behu". **Profily (n)** otvorí panel so všetkými profilmi rodiny, **Najlepší beh** jeho detail
v Histórii a **Otestovať** (aj pri každom profile) Nový beh so stratégiou a profilom. Dáta sú
z `/api/catalog`; karta sa načíta pri prvom otvorení, **Obnoviť** ju zloží znova.

## Nový beh

Formulár je dvojstĺpcová mriežka: čo spolu súvisí, je vedľa seba — **pár a jeho timeframe**,
engine a burza, od a do, **poplatok a peňaženka** —, sekcie oddeľuje vlások a dlhé
vysvetlenia sú v tooltipoch, nie pod každým poľom. Ľavý stĺpec skroluje sám a **Spustiť backtest** ostáva pripnuté na jeho
spodku, takže je na dosah aj pri rozpísanom formulári. Nad dátumami sú rýchle rozsahy
**1 rok / 2 roky / celé dáta** — počítajú sa od konca dát zvoleného páru.


**Stratégia** je prvý select: prepne formulár na parametre zvolenej stratégie, jej profily
a predvolený timeframe. Stratégie sú v registry `tradebot.strategies.STRATEGIES` (IBS
Imbalance Breakout, Market Structure, ukážková Demo Donchian Breakout, Divergence a ďalšie;
zoznam a ako pridať ďalšiu: `docs/STRATEGIE.md`).

**Východiskový profil** je len balík odchýlok od Pine defaultov zvolenej stratégie. „(Pine defaulty)" dá
presne to, čo má TradingView bez zásahu do nastavení; okrem toho sú na výber iba tri
referenčné profily z `tradebot/strategies/ibs/configs/` (golden test proti TradingView na Binance a Coinbase,
MultiCharts MNQ) — profil prepne aj pár na ten, pre ktorý je určený. Skúšané konfigurácie
z vývoja (NY seansa, SL filter, risk sizing…) sú v `docs/profily_archiv/` s tabuľkou
odchýlok a dajú sa načítať cestou cez CLI; vo formulári si tie isté hodnoty nastavíš
ručne alebo cez „Načítať do formulára" z histórie.

Vlastný profil patrí stratégii, s ktorou vznikol (kľúč `_strategy`), a ponuka ukazuje
len profily aktívnej stratégie. Ponuka má dve skupiny: **profily repozitára** (`tradebot/strategies/<stratégia>/configs/`, sú kód — testy a
merania sa na ne odvolávajú, preto sa z webapp nedajú meniť) a **vlastné profily**
testera (`tester/profiles/`). Vlastný profil vznikne dvoma spôsobmi: tlačidlom
**Uložiť ako profil** pod ponukou (uloží celý formulár — parametre, pár, TF, obdobie,
poplatok, peňaženku aj 1m detail) alebo rovnakým tlačidlom v detaile behu (uloží
nastavenie toho behu). **Premenovať**
a **Zmazať** fungujú len na vlastné profily. Zmeny profilov idú do gitu tým istým
**Push** ako história behov.

Meno je zároveň meno súboru, takže medzera sa mení na podtržník a diakritika padá
preč („Môj profil 5m" → `Moj_profil_5m`); keď sa profil uložiť nedá, vyskočí popup
s dôvodom. K profilu patrí aj **TF grafu**: limity `*MaxBars` sú v baroch, takže
profil ladený na 5m nesedí na 3m. Výber profilu preto TF prepne — profil repozitára
(nemá uložený TF) na 3m.

**Burza MultiCharts**: páry s Dukascopy dátami (`NAS100`) idú cez emulátor MultiCharts
(bez Freqtrade) — ten istý runner ako študia v MultiCharts, jedna pozícia, SL/TP po 1m;
`timeframe_detail` sa ignoruje, 1m je vždy. Beh je podproces `tester.webapp.mc_worker`,
ako Freqtrade: emulátor je čistý Python a v procese webapp by držal GIL — agent hubu
s 24 workermi by počítal na jednom jadre a webapp by neodpovedala ani hubu na heartbeat.
Ako pridať symbol: README, sekcia „Dukascopy dáta".

**Pár** je v ponuke ako **zdroj · trh · symbol** — `binance · futures · BTCUSDT.P`,
`binance · spot · BTCUSDT`, `dukascopy · cfd · NAS100` —, zoskupený podľa zdroja dát.
Z jedného riadku je tak vidno, odkiaľ sviečky sú a čo sa obchoduje, aj keď je select
zavretý; symbol je ten, ako ho volá burza (`BTCUSDT.P` je perpetuál, vo Freqtrade
`BTC/USDT:USDT`). Pod ponukou je celý popis trhu a rozsah dát.

Na spote sa nedá shortovať ani páčiť — burza nemá čo požičať. Pri spotovom páre sa
preto `tradeDirection` prepne na „Long only", `leverage` na 1 a obe polia sa zamknú;
beh s inou hodnotou API odmietne (aj z CLI), nech sa nestane, že výsledok vyzerá
platne, hoci sa taký obchod v skutočnosti spraviť nedá. Spot beží s vlastným
Freqtrade configom (`config.binance.spot.json`, `trading_mode: spot`).

**Parametre** sú všetky polia configu zvolenej stratégie — Pine vstupy v rovnakých
skupinách, s rovnakými titulkami a tooltipmi ako v TradingView (parsujú sa priamo z Pine
súboru stratégie, takže sa nemôžu rozísť), plus skupina „Rozšírenia portu" (polia, ktoré
Pine nemá). Pri IBS je to `tradebot/strategies/ibs/docs/sources/imbalance_strategy_FULL.pine` a rozšírenia `atrLen`,
`legacyPineSizing`, `leverage`, `minSlDistance` a smer podľa indikátora (nižšie); pri demo stratégii 9 polí.

**Smer obchodov podľa indikátorov (IBS).** „Smer obchodov" má okrem Both / Long only /
Short only voľbu **Indicator**: vtedy sa ukážu checkboxy **Indikátor: Supertrend**
a **Indikátor: ADX/DMI** — dá sa zvoliť jeden alebo oba a každý ukáže svoje nastavenia
a vlastný TF výpočtu (skladá sa z barov grafu, takže musí byť násobkom TF grafu; používa
sa vždy posledný uzavretý bar, nerepaintuje).
- **Supertrend** (TradingView, KivancOzbilgic): ATR Period, Source, ATR Multiplier, Change
  ATR, Buy/Sell signály, Highlighter. Stav hore / dole.
- **ADX/DMI** (TradingView „Directional Movement Index"): DI Length, ADX Smoothing a prah
  trendu — ADX pod prahom = do strany, inak smer podľa väčšieho z +DI / −DI.

Pod nimi sú **pravidlá** pre kombinácie stavov — len tie, ktoré pre zaškrtnuté indikátory
platia (len Supertrend 2, len ADX 3, oba 6). Každé je Both / Long only / Short only /
No trade. Zóna proti pravidlu order nepoloží a SKIP štítok povie prečo, napr.
„ST60 HORE + ADX60 STRANA: NEOBCHODOVAT"; kým sa indikátor nerozbehne, „… SA ROZBIEHA: CAKA".
Na grafe behu sú vrstvy „Supertrend (smer)" a „ADX/DMI (smer)" (podfarbenie podľa stavu).
Kód: `tradebot/strategies/ibs/ta/trend.py`, pravidlá `INDICATOR_RULES` v `config.py`,
závislosti formulára `FEATURES` v `meta.py`. Na spote ostáva len „Long only".
Pri IBS nie sú Pine vstupy, ktoré v porte nerobia nič: `alertOnState*` (v Pine notifikácie
TradingView) a tabuľky kreslené na graf v TradingView — `showDashboard`, `showTradeLog`,
`showDebugTable` s ich pozíciami a počtami riadkov; to isté ukazuje webapp vo vlastných
tabuľkách. Od 2026-09-17 nie sú ani v `IBSConfig` (`PINE_DISPLAY_INPUTS`), starý profil
či beh s nimi sa načíta s varovaním (`RETIRED_FIELDS`). Skrytý ostal len `state4MaxBars`
(Pine „Rezerva"). Kresliaci prepínač `showImbalance` ponuka má — ten rozhoduje, či sa do
kresieb behu dostanú imbalance boxy.
Panel vyzerá ako nastavenia v TradingView: vľavo zoznam skupín, vpravo všetky skupiny
pod sebou v jednom dlhom zozname, ktorý skroluje vo vlastnom okne (stránka stojí) —
klik na skupinu vľavo naň naskroluje a zvýraznenie sleduje, kde práve si. Jeden parameter na riadok; polia, ktoré Pine kreslí vedľa seba (hodina a minúta seansy,
zapnutie a časové pásmo), sú vedľa seba aj tu. Tooltip z Pine, identifikátor a rozsah
sa ukážu po podržaní myši na názve. Zmenené hodnoty oproti profilu sú žlté, skupina
ukazuje ich počet, ↺ vráti hodnotu profilu. Hľadanie prechádza všetky skupiny naraz
(názov, popis, identifikátor); „len zmenené" ukáže iba odchýlky.

Podnastavenia vypnutej feature sa neukazujú (`when` vo `FEATURES` určí hodnoty, pri ktorých
je prepínač „zapnutý", `all` vyžaduje všetky prepínače — tak sa ukážu len pravidlá pre zaškrtnuté indikátory): keď je seansa vypnutá, nevidíš jej časy,
keď je vypnutý trailing, nevidíš jeho R-násobky, S/R a likviditné parametre sa ukážu,
až keď z nich obchoduješ alebo ich kreslíš. Prepínač so skrytými podnastaveniami má
vedľa seba „▸ N nastavení skrytých". Hľadanie a „len zmenené" ukážu aj skryté polia.
Hlavný prepínač feature má vedľa seba zrkadlový checkbox „kresliť" (IMB entry ↔
`showImbalance`, S/R ↔ `showSR`, likvidita ↔ `showLiqSweep`) — je to to isté pole ako
v jeho Pine skupine, len po ruke. Pine defaulty kreslia všetko. Závislosti sú ručná
tabuľka `FEATURES` v `tradebot/strategies/<stratégia>/meta.py`, lebo Pine ich nedeklaruje.

Polia s veľkosťou (`*Points`, `*Ticks`, `minSlDistance`) majú jednotku:
`abs` cenové body, `ticks` násobky ticku, `atr` násobky ATR grafového TF,
`pct` percento ceny. Holá hodnota v profile znamená pôvodnú Pine jednotku.

**Nastavenia behu**: pár (len tie, ktoré majú stiahnuté dáta — BTC a ETH), **timeframe
grafu** (TF, na ktorom stratégia počíta — ako keď v TradingView prepneš TF grafu; default 3m,
ponuka podľa stiahnutých dát; limity v baroch ako `*MaxBars` sa neprepočítavajú, takže 1m
alebo 15m je iná stratégia, nie len iné rozlíšenie; detekčný TF zón by mal byť aspoň taký
hrubý ako TF grafu), obdobie
(obmedzené na dostupné dáta), poplatok na stranu v % (Binance taker 0,05), peňaženka,
1m detail fillov (odporúčané, viď ARCHITECTURE_port.md §7) a poznámka — tú potom
vidíš v histórii, tak napíš, čo beh testuje.

Config sa validuje pri odoslaní (rozsahy z Pine `minval`/`maxval`, konzistencia
seáns, sizing), chyba sa ukáže vo formulári a nič sa nespustí.

### Hľadať parameter (sweep)

Rozbaľovacia sekcia pod formulárom. Vyberieš parameter a hodnoty — rozsah `od:do:krok`
alebo zoznam `a,b,c` — a appka pustí mriežku behov: **každý bod je obyčajný backtest**
v tej istej fronte, ale **do histórie behov nejde** — uloží sa len jeho riadok výsledku
(hodnoty, obchodov, PnL, WR, drawdown, break-even) s celým configom do
`tester/sweeps/sweep-<id>.json`. Mriežky kedysi vyrobili tisíce behov s megabajtovými
kresbami a repozitár narástol na 11 GB. Klik na riadok ponúkne **prehrať bod ako obyčajný
beh** — ten už do histórie pribudne aj s obchodmi a grafom (z CLI `cli replay <id>`).
Parametrov môže byť viac — vznikne kartézsky súčin.

Cena mriežky je **čas, nie počet riadkov**: behy idú za sebou a rok s 1m detailom je asi
30 sekúnd, takže tlačidlo hovorí aj odhad („20 behov ≈ 10 min"). **Strop na veľkosť nie
je** — sweep sa dá nechať bežať cez noc alebo na serveri. Namiesto obmedzenia je tam
**✕ Zrušiť mriežku**, ktoré zahodí všetky nedobehnuté body naraz, takže preklep v kroku
stojí jeden klik. (Kto strop chce, zapne ho `TRADEBOT_MAX_SWEEP_RUNS`, v CLI `--max-runs`.)

Body sú v tabuľke **od zaradenia**, nie až od prvého výsledku: čakajúce riadky sú kurzívou
a stav píše, ktorý bod práve beží a koľko cudzích behov je pred mriežkou vo fronte. Tú istú
mriežku appka druhý raz nezaradí; keby sa nič nedialo, je to fronta, nie stratené kliknutie.

**Mriežky sú v histórii, každá stratégia má svoju.** Rozbaľovacia ponuka **Predošlá
mriežka** hore v sekcii vypíše mriežky **zvolenej stratégie** od najnovšej (dátum,
parametre, pár, koľko z nich dobehlo) a výber otvorí presne tú tabuľku aj s poradím.
Prepnutie stratégie prehodí celú sekciu: iné parametre v ponuke, iná história, iná
naposledy otvorená mriežka — `rrRatio` nemá pri Donchian breakoute čo robiť. Mriežka je
jeden súbor v `tester/sweeps/` a Push ho zdieľa ako históriu behov, takže prežije reštart
appky aj `git pull` cudzích mriežok. Staré mriežky, ktorých body ešte ležia v `runs/`
(pred `cli prune`), sa v ponuke ukážu rovnako. Rozbehnutá mriežka je v ponuke tiež, takže sweep pustený cez noc sa
ráno otvorí tam, kde je (naposledy otvorenú si stránka pamätá aj sama).

**Vybrať podľa** hovorí, čo je lepšie — bez toho sa „optimálne" nedá určiť: najvyšší
break-even poplatok (predvolené, nezávisí od sizingu ani peňaženky), najvyšší zisk,
najvyšší podiel ziskových alebo najnižší drawdown. K tomu mantinely **max drawdown**
a **min. obchodov**; body, ktoré ich porušia, ostanú v tabuľke pod čiarou aj s dôvodom,
nech je vidno, že optimum tam je, len je mimo dohodnutých hraníc.

Výsledok sa dopĺňa priebežne, ako behy dobiehajú — tabuľka je zoradená podľa kritéria,
najlepší riadok je zvýraznený a klik na riadok ponúkne prehrať bod ako beh (starý bod,
ktorý v histórii ešte je, sa otvorí rovno). Parametre, ktoré
rozbijú paritu s TradingView (sizing, STATE timeouty), sú v ponuke označené ⚠ a sekcia na
ne upozorní; zakázané nie sú.

Než z víťaza spravíš profil, prežeň ho ostatnými referenčnými oknami — mriežka vie len to
okno, na ktorom bežala. To isté z CLI: `python -m tester.webapp.cli sweep`
([tester/AI_TESTING.md §7](../tester/AI_TESTING.md)).

## Fronta

Beží vždy jeden backtest; ostatné čakajú. Pri bežiacom sa ukazuje živý koniec logu.
Rok s 1m detailom trvá zhruba 20–30 sekúnd. ✕ beh zruší (aj bežiaci).

## História

Tabuľka všetkých behov: stratégia, pár, obdobie, počet obchodov, PnL %, profit factor, winrate,
max drawdown, **break-even poplatok** (% na stranu — koľko smie burza brať, aby beh
vyšiel na nulu; porovnaj s 0,05 % Binance taker) a odchýlky parametrov od Pine
defaultov ako štítky.

Klik na riadok ukáže súhrn behu v bočnom paneli vpravo (zisk, PF, RR, winrate, drawdown, break-even,
obchody, série, poplatok, poznámka, profil a odchýlky) — bez ďalšieho dopytu, z riadku zoznamu.
Odtiaľ **Graf, obchody, Monte Carlo →** otvorí celý detail a **Načítať do formulára** ho rovno
prenesie do Nového behu. Dvojklik na riadok alebo Enter otvorí detail hneď.

### Vyhľadávanie

Podmienky oddelené medzerou, všetky musia platiť:

```
rrRatio>=5 useStructureFilter=true pair~ETH pnl>0 note~seansa
```

`názov op hodnota`, kde op je `= != > < >= <= ~` (`~` = obsahuje text). Názov je
ktorýkoľvek parameter configu (SizeSpec sa porovnáva cez hodnotu) alebo skratka
výsledku: `pnl` (%), `pnl_abs`, `trades`, `pf`, `wr`, `dd`, `be` (break-even),
`pair`, `strategy` (alebo `strat`), `timerange`, `fee`, `wallet`, `profile`, `note`, `user`,
`status`. Slovo bez
operátora sa hľadá v poznámke, páre, profile a id. Stránkuje sa po 50 riadkoch a číta sa
naozaj len tá stránka (viď **Index histórie** nižšie).

### Detail behu

Karty ako v Strategy Testeri plus break-even poplatok a buy & hold; graf:

* **stĺpce** — PnL každého obchodu v % z počiatočného kapitálu (vlastná skrytá os
  v rovnakom pomere, aby nula sedela s krivkou),
* **zelená krivka** — kumulatívny PnL,
* **modrá** — buy and hold (zmena ceny páru od začiatku okna, denné vzorky).

**Graf páru** pod tým je to, čo by si videl v TradingView na grafe: sviečky páru
a všetko, čo engine v tomto behu nakreslil — pásy seáns, SD zóny (formácia bodkovane,
potvrdená s výplňou; tehlová = Demand/LONG, modrá = Supply/SHORT, zelená = volume
potvrdená, sivá = expirovaná), imbalance sviečky, TP/SL boxy, štítky stavového
automatu (SKIP, počítadlá, EXPIRED…), štruktúru (BOS/CHoCH, swingy), S/R úrovne,
liquidity sweepy a Elliott. Navrch sú skutočné obchody Freqtradu: trojuholník je
vstup (zelený long, červený short), krížik výstup, bodkovaná spojnica zelená pri zisku
a červená pri strate; hover ukáže ceny, čas, dôvod výstupu a PnL.

Ovládanie: šípky posúvajú okno, „prvý obchod" a klik na riadok v zozname obchodov
naň graf skočí, `okno` mení dĺžku (4 h – týždeň), `TF` je auto (3m, pri širšom okne
hrubší, aby to bolo max. 6 000 sviečok) alebo ručne, `skoč na` je dátum a čas
začiatku okna. Graf je TradingView Lightweight Charts a ovláda sa ako TradingView: ťahanie myšou
posúva, koliesko zoomuje, ťahanie cenovej alebo časovej osi mení mierku. Keď vyjdeš z načítaných
dát, dotiahnu sa ďalšie. Tlačidlo ⛶ v rohu grafu dá graf aj s nástrojmi na celú obrazovku, Esc
ho vráti. Legenda vľavo hore ukáže OHLC a objem sviečky pod krížom. Zaškrtávacie polia vypínajú vrstvy (počet v zátvorke je za celý
beh) a voľba sa pamätá v prehliadači. Časy sú UTC.

Pod tým odchýlky od Pine defaultov (s Pine hodnotou vedľa), dôvody výstupu, Monte Carlo
(nižšie), zoznam obchodov, všetky parametre a skrátený log Freqtradu.

#### Monte Carlo — interval okolo výsledku a veľkosť účtu

Rozbaľovacia sekcia. Z obchodov behu sa losujú tisíce nových sérií — **po blokoch**
desiatich po sebe idúcich obchodov, aby sa série strát nerozsypali (jeden režim trhu
vyrobí päť SL za sebou a práve tie zabíjajú účet; `bloky po 1` je klasický bootstrap
s nezávislými obchodmi).

Karty ukazujú **edge**: break-even poplatok, jeho 90 % interval a pravdepodobnosť, že
prevýši zvolenú sadzbu — a **účet**: max drawdown v % z vrcholu, najdlhšiu sériu strát,
najdlhšie čakanie na nové maximum a konečný zostatok. Pod nimi sú dva histogramy
(rozdelenie break-even poplatku a max drawdownu) a tabuľka, ako často účet klesne pod
−10/−20/−30/−50 % počiatočného zostatku a ako často skončí na nule.

V paneli sa dá zmeniť poplatok (predvyplnený ten, s akým beh bežal — aj nulový),
**veľkosť účtu** a **riziko na obchod**: obchody sa preškálujú z `maxLossDollar` profilu,
takže sa dá pýtať „čo s tou istou stratégiou na účte 25 000 a rizikom 250". Pod tabuľkou
je odpoveď na opačnú otázku: koľko sa smie riskovať, aby 95 % ciest zostalo nad −20 %.
Profil s `legacyPineSizing` (pevný počet kontraktov) sa preškálovať nedá — pole je vtedy
zamknuté a odporúčanie sa nevypíše.

Ráta sa až po rozbalení, lebo beh s tisíckami obchodov trvá jednotky sekúnd; výsledok si
server pamätá, takže opätovné otvorenie je okamžité.

Pod 30 obchodov to samo napíše, že vzorka je primalá. A platí, že **bootstrap nemeria
pretrénovanie** (proti tomu chránia len dáta, ktoré optimalizátor nevidel) a že účet sa
počíta z uzavretých obchodov — priebeh otvorenej pozície, a teda margin, v tom nie je,
rovnako ako denné limity strát. To isté z CLI: `python -m tester.montecarlo <run_id>`
([tester/AI_TESTING.md §5](../tester/AI_TESTING.md)).

## Kde história žije a ako sa zdieľa

```
tester/runs/<YYYYMMDD-HHMMSS-odtlačok>/      v gite
    run.json        celý config behu, nastavenia (vrátane settings.strategy a settings.instrument), výsledok (súhrn), séria pre graf,
                    repo_version (commit kódu, ktorý beh prehral)
    trades.json     obchody
    plan.json       plánovaný SL/TP obchodov (výťah z kresieb pre analytiku)
    log.txt         skrátený log
tester/runs/.charts/<id>.json.gz               kresby enginu pre graf páru — lokálna cache, nie v gite
tester/runs/.index/runs.sqlite3                index histórie — odvodený, nie v gite
tester/runs/.index/files.sqlite3               cache súborov katalógu (karta Stratégie) — odvodená, nie v gite
tester/sweeps/<druh>-<id>.json                 v gite: body mriežky (sweep), matice (matrix),
                                               overenia víťaza hyperoptu (hyperopt_run), okolia (plateau)
tester/archive/runs-NNNN.jsonl.gz              v gite: behy odložené z histórie (`cli archive`)
tester/archive/index.json                      ktorý odložený beh je v ktorom súbore
```

### Index histórie

Zoznam behov a hľadanie idú cez **odvodený sqlite index** (`tester/runs/.index/`,
gitignored). Bez neho sa pri každom dopyte parsovali všetky `run.json`: pri 37 852 behoch
30 s procesora na prvé načítanie, 24 GB v pamäti a sekundové zamrznutia na zbere odpadkov —
kvôli päťdesiatim riadkom na stránke. S ním je stránka histórie otázka **desatín sekundy**
a po reštarte webapp sa index nestavia znova.

Pravda je stále na disku. Index drží `(čas, veľkosť)` každého `run.json`, pri každom dopyte
porovná zoznam adresárov a raz za pol minúty aj časy súborov, takže čo pribudlo, zmizlo
alebo sa prepísalo (aj cez `git pull`), sa načíta nanovo. Zmazať sa dá kedykoľvek —
postaví sa sám. Ručne: `cli reindex` (dorovnať), `cli reindex --rebuild` (odznova).

Hľadanie nad parametrami stratégie (`rrRatio>=5`) index nevie preložiť do SQL, tak dofiltruje
Python — nad tým, čo prešlo indexom. Odpoveď je v oboch prípadoch tá istá; drží to test
`tester/tests/test_run_index.py`, ktorý dopyt po dopyte porovnáva index s prehľadaním súborov.

### Cache súborov katalógu

Karta Stratégie skladá katalóg z ~2 300 súborov: profily, vysvetlivky, analytiky, denníky registra a krivky
najlepších behov. Pri studenom disku stojí jedno otvorenie súboru ~19 ms, takže prvé otvorenie karty trvalo ~70 s.

- `tester/runs/.index/files.sqlite3` (`tester/webapp/filecache.py`) drží pre každý súbor `(mtime, veľkosť)`
  a z neho odvodenú hodnotu.
- Skladanie spraví pre každý súbor len `stat`. Súbor otvorí, len keď sa zmenil, aj po reštarte webapp.
- Stav hypotézy sa z denníka registra číta od konca, kým sa nenájde posledná udalosť `status`.
- Cache je odvodená a nie je v gite. Zmazať sa dá kedykoľvek a postaví sa pri ďalšom otvorení karty.
- Test `test_katalog_z_cache_je_ten_isty_ako_zo_suborov` (`tester/tests/test_webapp_catalog.py`) overuje,
  že katalóg z cache je ten istý ako katalóg zo súborov.

### Archív starých behov

Beh je adresár so štyrmi súbormi a `trades.json` v ňom má ~250 kB. Pri desaťtisícoch behov
je pracovný strom 11 GB a 132 000 súborov — `git status` sa vlečie a klon testera trvá večnosť.
`cli archive` ich zabalí do gzipovaného JSONL (~9× menej) a adresáre zmaže:

```
cli archive --empty-note                       # plán: čo by sa odložilo (nič nemaže)
cli archive --before 20260919 --apply          # vykonať
cli archive "strategy=orb pnl<0" --apply       # výber tým istým dopytom ako hľadanie
cli archive --restore 20260917-134920-1909fd   # vrátiť beh späť do histórie
```

Archivovanie je **vratné**: v archíve leží celý beh (config, výsledok, equity krivka, obchody,
log) a `--restore` z neho vyrobí presne ten istý adresár. Maže sa až po tom, ako sa zapísané
podarí prečítať späť. Archív ide do gitu ako história a **Push ho commituje**. Čo archív
nespraví: nezmenší `.git` — staré objekty v histórii gitu ostávajú, zmenší sa pracovný strom.

**Kresby grafu v gite nie sú.** Ročný beh má ~90 000 objektov (1–1,5 MB zbalené) a história
ich mala tisíce. Beh nesie celý config, takže sa kresby dajú kedykoľvek vyrobiť znova:
keď v detaile behu graf lokálne nie je, stránka ho dá **prepočítať na pozadí** (pod grafom
„Počíta sa graf…", sviečky a obchody sú vidieť hneď) a výsledok ostane v `runs/.charts/`.
Prepočet ide mimo fronty backtestov a nič nezapisuje do `backtest_results/`:

- beh emulátora MultiCharts sa prehrá celý a obchody sa porovnajú s `trades.json`;
- pri Freqtrade stačí načítať dáta a spočítať indikátory presne ako backtest (kresby kreslí
  engine nad sviečkami TF grafu, simulácia obchodov a 1m detail do nich nezasahujú); za
  každým obchodom musí byť v prepočte signál z jeho `enter_tag`.

Keď kontrola nesedí (starší beh bez úplného configu, zmenený kód stratégie alebo dáta),
graf sa ukáže aj tak, **s varovaním pod ním**. Čerstvý beh si svoje kresby odloží do cache
hneď; beh so starým `chart.json.gz` v adresári ho používa ďalej. Z CLI:
`cli chart <id>` (prepočet do cache), `cli prune` (plán odpratania, `--apply` vykoná).

`params` v `run.json` je **celý efektívny config** — profil + zmeny z formulára alebo
`--set` + defaulty stratégie, overené configom, každé pole (aj Pine vstupy, ktoré
formulár neukazuje). Nezáleží, čo poslal prehliadač alebo CLI: beh sa dá zopakovať aj
po tom, čo sa posunie default alebo pribudne pole. Behy spred 2026-09-17 majú zapísané
len to, čo poslal formulár; detail behu vtedy vypíše, ktoré polia chýbajú, a profil
uložený z takého behu (aj „Stiahnuť profil") ich doplní dnešnými defaultmi.

Všetko v gite je čitateľný JSON, jeden adresár na beh a jeden súbor na mriežku, takže sa to
mergeuje bez konfliktov. Sviečky sa k behu neukladajú — čítajú sa z pracovných `data/`
platformy (v gite ako `data/archive/tester/`), takže graf funguje aj pre beh stiahnutý od
iného testera.

`log.txt` ostáva v gite: je skrátený na ~400 riadkov (priemer ~12 kB, v gite zbalený na
zlomok), nesie príkaz behu a varovania a čítajú ho diagnostiky (nula obchodov v hyperopte,
syntetické dvojča). Body mriežok log nemajú — pri chybe nesú posledných 15 riadkov.

Ako kresby vznikajú: stratégia dostane cez `TRADEBOT_DRAW_OUT` cestu, kam má po backteste
vysypať finálny stav `DrawRegistry` (rovnaký mechanizmus ako `tester.plot`); webapp z nich
vyberie `plan.json` a súbor presunie do cache grafov. Bod mriežky kresby nežiada vôbec.

Vlastné profily žijú vedľa histórie:

```
tester/profiles/<meno>.json
```

Na rozdiel od profilov repozitára (tie držia len odchýlky od Pine defaultov) je
vlastný profil **úplný — zapíše sa každé pole configu**. Nezávisí tak na tom, čo je
práve default ani na profile, z ktorého vznikol: keď sa hocičo z toho neskôr zmení,
starý profil ostane presne taký, aký bol, a beh sa dá zopakovať.

Pole, ktoré do stratégie pribudlo **po** uložení profilu (napr. Supertrend a ADX v IBS
od 2026-09-16), v starom profile nie je — formulár aj beh ho doplnia defaultom a pod
ponukou profilu je vidieť „profil nemá N polí … beh použije default". Uložením profilu
znova sa doplnia. Pole, ktoré sa zo stratégie zrušilo (`RETIRED_FIELDS` v configu,
napr. SD Zones `impulseMinMoveAtr`), sa zo starého profilu s varovaním preskočí.

K tomu metadáta s podtržníkom: `_instrument` (z neho sa nastaví pár), `_title` a
`_comment` (popis a z ktorého behu profil vznikol), `_created` (kedy profil vznikol)
a celé nastavenie behu — `_timeframe`, `_timerange`, `_fee`, `_wallet`, `_detail`.
V ponuke **Profil** sa vlastný profil volá **„dátum · pár TF · popis"** (popis je
`_title`, bez neho meno súboru) a vlastné profily sú od najnovšieho; meno súboru je
v tooltipe a používa ho Premenovať/Zmazať. Profily repozitára dátum nemajú (sú z gitu). Výber profilu ich všetky
prenesie do formulára (obdobie orezané na dáta, ktoré pre pár sú); čo profil nemá —
napríklad profily repozitára — nechá formulár tak, ako si ho nastavil.

`_base` hovorí, z ktorého profilu si vychádzal (pri uložení z formulára to, čo bolo
vybrané ako *Východiskový profil*, pri uložení z behu profil toho behu). Pod ponukou
je vtedy vidieť „vychádza z profilu …". Hodnoty sú vlastné a nemenné — je to záznam
pôvodu, nie odkaz: keď sa východiskový profil neskôr zmení, tvoj sa nepohne.

Meno súboru má 2–48 znakov: písmená bez diakritiky, číslice, `.`, `-`, `_`;
meno profilu repozitára sa použiť nedá, aby sa nedal prekryť.

Tlačidlá **Pull** a **Push** sú v hornej lište; výstup gitu sa zobrazí celý. Push commitne
**len** `runs/`, `sweeps/`, `profiles/`, `analytics/` a `archive/` a pushne ich do **`main`** — nie na vetvu, na ktorej klon
práve stojí (inak história skončí na vývojárskej vetve a nikto ju neuvidí). Iný cieľ sa
dá nastaviť cez `TRADEBOT_GIT_BRANCH`. Keď sa vetva klonu a cieľ líšia, horná lišta to ukáže
ako `vetva → main`.

Ak by mala vetva klonu oproti `main` commity mimo týchto adresárov, Push sa
zastaví a povie to: kód z testerského klonu do `main` nepatrí, ten ide pull requestom.
Rovnako sa zastaví, keď git v týchto adresároch **ignoruje** niečo iné než kresby grafu
(`chart.json.gz`, `runs/.charts/`) a dočasné súbory — kedysi `tester/runs/` v `.gitignore`
spôsobil, že Push behy ticho vynechával.
Autor commitu je meno testera z hornej lišty.

Upravený profil Push pred commitom porovná s verziou v gite. Profil sa upravuje na mieste:
keď ho niečo načíta, klon sa medzitým aktualizuje (Pull, agent hubu) a potom ho to zapíše späť,
nesie starý obsah a Push by ním vrátil novší commit. Pred týmto doplnkom takto vypadlo
`legacyPineSizing` z 11 profilov smernice (da77cb74c). Push preto doplní z gitu hodnotu configu,
ktorá v súbore **chýba** (zrušené polia stratégie smú chýbať), a hodnotu, ktorá sa **vrátila**
na stav spred commitu iného autora. Výstup Push vypíše každú takú opravu. Metadáta (`_title`,
`_comment`…) a vlastné zmeny testera nechá tak.

**Prihlásenie do GitHubu.** Webapp beží bez terminálu, takže sa git nemá koho spýtať na
heslo — bez uložených údajov Push spadne na `could not read Username … Device not
configured` (macOS) a aplikácia rovno vypíše návod. Stačí sa prihlásiť raz:

```bash
gh auth login && gh auth setup-git          # macOS/Linux, najjednoduchšie
git config --global credential.helper osxkeychain   # macOS bez gh: potom raz `git push`
git config --global credential.helper manager       # Windows
```

Commit sa spraví aj tak, takže po prihlásení stačí kliknúť Push znova — nič sa nestratí.

Behy z čias pred registry stratégií nemajú `settings.strategy` — čítajú sa ako `ibs`,
na disku sa nemenia.

Výsledkové zipy Freqtradu ostávajú v `backtest_results/` (gitignored) — beh ich
nepotrebuje, všetko podstatné je v `run.json`.

## Karta Diverzifikácia

Viac nastavení naraz (aj z rôznych stratégií, najviac 8) ako jeden účet — to isté, čo
obrazovka Diverzifikácia na stránke výsledkov (`tester/dashboard`), len z histórie behov.
Vľavo sú stratégie; po rozbalení ich nastavenia a trhy z hotových behov (tá istá ponuka
ako `/api/analytics/configs`). **Pridať** vloží nastavenie na trhu do výberu, pri ňom sa
dá prepísať krátke meno a násobok veľkosti (0,5 = polovica). **Prepočítať** stiahne
obchody všetkých behov nastavenia (`/api/diversify/trades`): obchod, ktorý je v dvoch
prekrývajúcich sa oknách, ide do súčtu raz, a behy s iným poplatkom než väčšina sa
vynechajú. Zvyšok sa počíta v prehliadači na obdobie 10/2021 – 9/2026: súhrn (odložený
rok od 4. 9. 2025 a celé obdobie), zistenia, krivky kapitálu a prepad spolu, roky
(október – september), mesiace, dni, dni v týždni, obchody, hodina vstupu (New York),
korelácie dvojíc, kontrola dát (z ktorých behov, čo sa zahodilo, prekryté pozície)
a denník obchodov a dní s filtrom. Deň je dátum zatvorenia v UTC, ako na stránke
výsledkov. Výber si stránka pamätá v prehliadači.

**Živé behy.** Keď má nastavenie v živých dátach ([DATA.md §D](DATA.md): `data/live/` z gitu + čo hub ešte
nepushol) živý beh s tým istým profilom
(rovnaké párovanie mena ako Live diverzifikácia, aj stratégie, ktoré už nebežia; každý profil inštancie
je samostatný beh), Prepočítať ho pripojí: `GET /api/diversify/livedata` vymenuje behy,
`GET /api/diversify/livedata/view?instance=&profile=&pair=` (`tester.livesim`) dá hranicu, sviečky,
skutočné obchody, simuláciu a párovanie. Na krivke kapitálu pokračuje za backtestom plná čiara (naživo,
doláre u brokera bez násobku) a prerušovaná (simulácia), oranžová čiara značí, odkiaľ je živý beh;
os sa dá prepnúť na 3 mesiace. Pre každý živý beh je karta: obdobie, odkiaľ sú sviečky za hranicou
(1m zo živého behu / len bar grafu / doplnené zo stiahnutých) a varovania, naživo vs. simulácia (obchody,
WR, PF, zisk, prepad, R), spárované / len naživo / len v simulácii s rozdielom vstupu a zisku, **graf
sviečok** — pred hranicou sivé stiahnuté a modré živé dáta spred štartu behu, za ňou podfarbený živý beh;
plné značky sú skutočné vstupy (▲▼) a výstupy (×), prázdne oranžové simulácia — a tabuľka obchodov
vedľa seba. Simulácia: ten istý engine, config a inštrument zo živého behu (`hello`) cez emulátor
MultiCharts, rozbeh 10 dní pred hranicou, obchody otvorené od hranice. Do súhrnov a rozborov nad tým
živé behy nevstupujú.

## Karta Initial Balance

Štatistika prvej hodiny seansy na CME futures z archívu (`data/archive/tester/databento/futures/`) — tie isté
definície a výpočet ako IB Lab, popis v [INITIAL_BALANCE.md](INITIAL_BALANCE.md). Hore symbol, seansa
(New York / Londýn), *Pred prierazom* / *Po prieraze* (býčí / medvedí) a filtre: deň v týždni, bias, prieraz
s biasom, jeden / oba okraje, správy (FOMC / CPI / NFP z `tester/calendar.py`, len roky, ktoré pokrýva),
obdobie, pásma IB % a IB close, čas prierazu. Pod tým karty (podiel dní, medián a 70. percentil), histogramy
so zlatým stĺpcom mediánu a posledných 60 vybraných dní. Server spočíta dni symbolu a seansy raz
(ES 2010–2026 ~8 s) a drží ich v pamäti, kým sa nezmenia súbory v archíve; filtre sú potom okamžité
(`/api/ib/meta`, `/api/ib/summary`, `api/ib.py`). Výber filtrov si pamätá prehliadač.

## Karta Live diverzifikácia

Stratégie nasadené naživo (NinjaTrader, MetaTrader 5) ako jedno portfólio — tie isté rozbory
ako Diverzifikácia (spoločný výpočet `dvComputeParts` a sekcie z `diversify.js`), len zo
skutočných vyplnení u brokera. Dáta: `GET /api/diversify/live` = sekcia `live` stránky výsledkov
(`tester/dashboard/live.py`) zo zrkadla karty Live, 30 s cache (`?fresh=1` = hneď, tlačidlo
**Obnoviť**). Hore výber inštancií a jednotka **$ / R** (R = zisk vo veľkostiach stopu, porovnateľné
medzi MNQ a US100.cash), pamätá si ich prehliadač.

- **Súhrn** po inštanciách a spolu (obchody, WR, PF, zisk, R, max. prepad, obchody za týždeň,
  vyplnené signály) a **Čo z toho vyplýva** (signál bez vyplnenia, zastavená/tichá inštancia,
  výsledok pod pásmom testu, prepad väčší ako v teste, sklz, pomalé plnenie, rovnaké signály
  na dvoch platformách, korelácia, prepad spolu).
- **Naživo vs. test**: k inštancii sa nájde beh v histórii s tým istým profilom (C# port aj
  Python predloha a súbory rannej kontroly; meno sa porovnáva bez `PRESIEL_SMERNICAMI_`,
  `SMERNICE_`, `CS_`, `_SL…` a dátumu; presne ten istý súbor má prednosť pri ≥ 150 obchodoch,
  trh radšej MNQ a ten istý TF). WR, PF a obchody za týždeň naživo / v teste a **pásmo**: z
  obchodov testu (posledný rok, ak ich je ≥ 40, inak celý) sa 2000-krát (pevné semienko)
  vytiahne toľko obchodov, koľko je naživo — pásmo 5 – 95 %, percentil, prepad naživo proti
  najhoršiemu v teste a graf cesty naživo v pásme. Všetko v **bodoch indexu**, aby sa MNQ aj
  US100.cash dali porovnať bez ohľadu na veľkosť kontraktu.
- Krivka zisku (stĺpce = deň spolu, krivky = súčet inštancií a spolu), kapitál a prepad spolu,
  podiel na zisku.
- **Kvalita plnenia**: sklz vstupu proti plánovanej cene enginu, sklz na stope a TP, čo plnenia
  stáli v $ a R a oneskorenie Market príkazu od odoslania po vyplnenie.
- Dni, dni v týždni, obchody, hodina vstupu (New York), korelácia (od 11 spoločných dní) a
  denník obchodov, signálov, otvorených pozícií a varovaní; staré inštancie (7 dní bez obchodu
  a správy) zbalené dole. Časy sú miestne, deň = miestny deň zatvorenia, zisk hrubý bez poplatkov.

## Karta Live

Telemetria zo **spustených** stratégií s C# jadrom (NinjaTrader 8, MetaTrader 5) — čítanie
podľa [LIVE.md](LIVE.md) fáza 1; účty a nasadenia (fáza 2b) sú nižšie. Stratégia píše bary, zámery enginu (ordery),
kresby a vyplnenia u brokera do lokálneho spoolu; agent hubu ich posiela na hub a webapp si
ich z hubu zrkadlí do `tester/live/mirror.sqlite` (vlákno `LiveMirror`, každé 2 s; kurzor
hubu v `tester/live/mirror_cursor.json`). Keď webapp beží priamo na obchodnom PC, číta aj
lokálny spool (vlastný kurzor `tester/live/cursor_webapp.json`) — funguje aj bez hubu. Hub
dole = karta ukazuje, čo má; nič sa nestráca (spool je append-only, kurzory sa posúvajú až
po zápise).

Tabuľka inštancií (`<platforma>_<účet>_<symbol>_<tf>m_<stratégia>`): stav (**živá** = ping `hb` alebo
udalosť do 3 min, bez pingov do 3 barov TF; **trh zatvorený** = pinguje, ale bary nechodia;
**ticho** = platforma spadla alebo zamrzla — docs/LIVE.md, „Ping“), platforma, účet, symbol, TF, stratégia, profil, stroj, agent, vek
posledného baru, odhad pozície (vstupy − výstupy z fillov podľa id, smer z orderu; vstup bez zatvorenia, ktorý už
nebeží — neskôr ďalší vstup, alebo cena prešla jeho SL / TP, `/api/live/<inštancia>/lost` —, sa nepočíta a ukáže
sa ako „?“ s dôvodom), pozícia **u brokera** z pingu platformy (`hb.pos`, docs/LIVE.md „Ping“; ≠ pri nezhode s odhadom,
— pri staršom kóde AddOnu / EA) a počet
fillov za dnešný deň UTC. Riadky sú zoskupené po účtoch (platforma + účet, názov z Účtov hubu); predvolene
sú zbalené, klik na hlavičku účtu ho rozbalí / zbalí („rozbaliť všetky“ pri nadpise), rozbalené účty si pamätá prehliadač. Hlavička
nesie súhrn účtu, takže zbalený účet ukáže to podstatné aj bez riadkov: počty podľa stavu (+ tester, chýbajúce
dáta), počet inštancií, rôzne symboly / TF / stratégie / profily / stroje / agentov (nad limit „+N“, celé v tooltipe),
najčerstvejší bar, pozíciu z fillov a u brokera po symboloch („MNQ +2 · MES −1“ / flat; „?“ a ≠ ako v riadkoch)
a súčet fillov dnes. Klik na riadok inštancie otvorí detail: sviečky z posledných 500 barov (graf TradingView, `tvchart.js`), kresby
enginu zlúčené podľa `id` (tie isté vrstvy a štýly ako graf behu — `objectShapes` z
`chart.js`), vyplnenia ako značky (▲ long, ▼ short, × výstup), tabuľky posledných orderov a
fillov (posun SL/TP otvorenej pozície je riadok „posun SL/TP“ a oranžový stupienok na grafe),
poznámky adaptéra a posledná štatistika enginu. Detail aj zoznam sa obnovujú každých
5 s, kým je karta otvorená; pan/zoom grafu obnovu prežije. Riadok pod nadpisom hlási stav
zrkadla (hub, kurzor, lokálny spool, posledná chyba).

Výber **Beh** v hlavičke detailu: každý štart stratégie je nový beh (session). „aktuálny / živý“
je predvolený pohľad naprieč behmi; pod ním sú behy od najnovšieho (`štart UTC → koniec UTC
(bary, fills, profil)`, živý označený ●). Vybraný beh sa ukáže celý — graf, ordery aj fills len
z neho, pod hlavičkou agent, profil, stroj, štart, koniec a dôvod ukončenia (`bye`). Ukončený
beh sa už neobnovuje, živý áno.

API: `GET /api/live` (inštancie + stav zrkadla + `deploy` = či je hub nastavený a či webapp má
admin token), `GET /api/live/{id}/sessions`, `GET /api/live/{id}/snapshot?bars=&session=`,
`GET /api/live/{id}/events?after=&kinds=&limit=&session=`, `GET /api/live/{id}/lost` — `tester/webapp/api/live.py`, stránka
`static/js/live.js`.

### Účty a nasadenia (fáza 2b)

Pod zoznamom inštancií sú sekcie **Nasadenia** a **Účty** — požadovaný stav z hubu
([LIVE.md](LIVE.md), [HUB.md](HUB.md) „Live nasadenia“). Webapp ich nezrkadlí, každé
načítanie (aj obnova každých 5 s) ide na hub; hub dole = chyba v sekcii, tabuľky ostanú.

- **Účty** (prihlásenia, bez stroja): názov a id, platforma, login, server/pripojenie, heslo
  (MT5: uložené / čaká na stroje …), **kde beží** (každé nasadenie účtu: stav, stratégia, symbol,
  TF, stroj, režim), „upraviť“ a „zmazať“ (vypnuté, kým na účte niečo beží). **Pridať účet**:
  platforma a len jej polia — MT5 číslo účtu, server, heslo; NinjaTrader meno účtu a pripojenie —,
  názov, nepovinné id účtu (placeholder = slug názvu, ktorý by hub spravil sám; obsadené dostane
  `-2`). **Upraviť** naplní ten istý formulár (id sa nemení, platforma len kým účet nemá
  nasadenia, prázdne heslo = nemeniť); keď sa mení prihlásenie (login, server, heslo) a na účte
  niečo beží, stránka vymenuje bežiace inštancie a pýta sa — stroje ich zastavia, prihlásia sa
  nanovo a spustia. Heslo odíde na hub v tele požiadavky, do zrkadla ani na disk webapp sa
  nedostane a políčko sa po odoslaní vyprázdni.
- **Nasadenia**: stav, účet, stratégia, symbol, TF, profil (výber = zmena profilu; aplikuje
  sa, až keď je stratégia bez pozície), režim, čo agent naposledy potvrdil (profil ✓/≠,
  režim, vek), inštancia zo spoolu (odkaz do detailu, keď ju zrkadlo má) a posledný bar;
  tlačidlá **pauza** / **zapnúť**, **flatten** (potvrdenie), **odstrániť** (najprv vypne,
  po potvrdení agentom „zmazať“). Stav: žltý **čaká** = agent ešte neaplikoval (drift
  `config_hash` alebo režimu, alebo čaká na flat), červený **chyba** s textom z agenta,
  zelený **živá** = aplikované a inštancia v spoole žije, sivý **ok** = aplikované, spool
  ticho. Riadky sú zoskupené po účtoch hubu ako inštancie vyššie: predvolene zbalené, „rozbaliť
  všetky“ pri nadpise, rozbalené si pamätá prehliadač; hlavička nesie počty podľa stavu, počet
  nasadení, stroje, rôzne stratégie / symboly / TF / profily / režimy, počet nasadení so
  zastaraným kódom a najčerstvejší bar. Hlavička má aj **pauza / zapnúť / flatten / odstrániť všetky**
  pre aktívne nasadenia účtu („zapnúť všetky“ sa ukáže, keď je na účte niečo v pauze či po flatten;
  „pauza všetky“, keď niečo obchoduje) — každé sa najprv opýta oknom so zoznamom nasadení, ktorých sa
  týka, a potom ide nasadenie po nasadení ako tlačidlá v riadku. Odstránené nasadenia (agent ich z platformy už zmazal)
  sa skrývajú, odkaz pod tabuľkou ich ukáže. **Nasadiť**: účet, stratégia (z `/api/meta`), symbol tak, ako ho pozná platforma,
  TF v minútach, profil (`/api/live/profiles?strategy=` — repozitár aj vlastné profily;
  snímka configu sa poskladá vo webapp a na hub ide hotová), režim — predvolene **pauza**:
  nová stratégia štartuje pauznutá (control súbor je na disku skôr, než platforma inštanciu
  spustí) a zapína sa tlačidlom v tabuľke; „obchoduje hneď“ pošle `enabled`. **Audit** =
  posledných 50 zmien.
- Mutácie idú na hub s **admin tokenom** (`admin_token` v `tester/agent.json` alebo
  `TRADEBOT_HUB_ADMIN_TOKEN`, reštart webapp); bez neho je chip „len na čítanie“, tlačidlá
  a formuláre sú vypnuté a API vráti 403 s radou. Čítanie ide tokenom agenta.

API webapp: `GET/POST /api/live/accounts`, `PATCH/DELETE /api/live/accounts/{id}`,
`GET/POST /api/live/deployments`, `PATCH/DELETE /api/live/deployments/{id}`,
`GET /api/live/audit`, `GET /api/live/agents`, `GET /api/live/profiles?strategy=` — všetko
proxy na hub (`by` = meno testera do auditu). Úprava parametrov formulárom (namiesto výberu
profilu) zatiaľ nie je — vlastný profil si ulož v karte Nový beh a vyber ho tu.

## Príkazový riadok a Claude Code

`python -m tester.webapp.cli` robí to isté, čo stránka, z terminálu — pre Claude Code
testera a pre skripty. `run` ide cez API bežiacej webapp (beh vidno vo fronte), a keď
webapp nebeží, spustí backtest priamo do toho istého `runs/`. `list`/`show` čítajú
históriu, `pull`/`push` synchronizujú `runs/`, `sweeps/`, `profiles/` a `analytics/`,
`replay <id>` prehrá bod mriežky/matice ako beh, `chart <id>` prepočíta graf do cache,
`prune` odprace históriu (bez `--apply` len plán), `status` povie, či webapp beží,
`params` vypíše parametre s rozsahmi. `run` aj `params` majú `--strategy <kľúč>` (default `ibs`).

```bash
python -m tester.webapp.cli run --profile docs/profily_archiv/ibs/btcusdt_3m_binance_ny_sl_risk1.json [--timeframe 5m] \
    --set rrRatio=4 --set minSlDistance=0.25@pct --timerange 20250904-20260904 --note "RR 4"
python -m tester.webapp.cli list "rrRatio>=4 pnl>0"
```

`run --remote` a `hyperopt --remote` pošlú výpočet na hub a spočíta ho voľný agent na inom
stroji; beh sa vráti do tejto histórie, ako keby bežal tu. Webapp je zároveň agentom hubu,
keď má klon `tester/agent.json` — [HUB.md](HUB.md).

Kompletné pokyny pre Claude Code (spúšťanie, reštart, aktualizácia, Git) sú
v [`CLAUDE.md`](../CLAUDE.md) v koreni repozitára — Claude Code ho načíta sám.
Pokyny majú dva režimy podľa súboru `.ibs-role` v koreni klonu (gitignored):
`tester` = obmedzenia a presné príkazy z CLAUDE.md, `developer` = bez obmedzení.
Ak súbor chýba, Claude Code sa na začiatku raz spýta a odpoveď si zapíše;
inštalátor pre macOS zapisuje `tester` automaticky. Rola sa dá kedykoľvek prepnúť
(„prepni na developer").

## Čo aplikácia nerobí

* Nesťahuje dáta — páry a obdobia sú len tie, čo sú v archíve
  (`python -m tester.data_archive`, docs/DATA.md).
* Nemá prihlásenie — je na lokálne spustenie (alebo za reverse proxy). Verejnú adresu má
  len hub distribuovaného počítania, a ten je za tokenom ([HUB.md](HUB.md)).

## Kód

`tester/webapp/`: `param_meta.py` (popisy parametrov z `tradebot/strategies/<key>/params.py`, `param_metadata(spec)`),
`store.py` (behy a vyhľadávanie),
HTTP API (všetko, čo robí stránka, s príkladmi): [API.md](API.md). `runner.py` (fronta a pracovné vlákna; hyperopt ako druh behu v `hyperopt_job.py` — s engine Emulátor MultiCharts natívne v C#, `tester.native_hyperopt`), `market.py`
(inštrument páru, pravidlá trhu, ponuka párov), `command.py` (príkaz Freqtradu, dočasný profil),
`results.py` (spracovanie zipu, emulátor MultiCharts), `repo_profiles.py` (profily z repozitára), `chart.py` (sviečky
z feather súborov po oknách, orezanie kresieb na okno), `gitsync.py`,
`app.py` (FastAPI: `create_app` poskladá routery), `api/` (REST API po oblastiach — `runs`, `sweeps`,
`hyperopt`, `analytics*`, `matrix`, `hub`, `chart`, `profiles`, `meta`, `catalog`, `git`, `prop_paper`, `ib`; každý modul má
`build(ctx)` a zdieľaný stav dostane cez `api/context.py::AppContext`; modely požiadaviek sú v `api/models.py`,
overenie zadania behu v `api/settings.py`), `static/` (stránka bez frameworku, Plotly z CDN, grafy so sviečkami na TradingView Lightweight Charts zo `static/vendor/`; skripty v `static/js/` sú klasické, nie
moduly — zdieľajú globálny priestor a poradie načítania v `index.html` je poradie závislostí:
`core.js` prvý, `main.js` s `init()` posledný; `test_webapp_js.py` stráži, že je každý načítaný
a žiadne globálne meno nie je v dvoch súboroch).
Export kresieb: `tradebot/adapters/freqtrade/runner.py::export_chart`, serializácia
`tradebot/core/drawing.py::objects_to_dicts`.
Monte Carlo v detaile počíta `tester/montecarlo.py` (čistý výpočet nad obchodmi, bez znalosti
webapp); `api/chart.py` ho len obalí endpointom `/api/runs/<id>/montecarlo` s pamäťou na posledné
výsledky.
Testy: `tester/tests/test_webapp.py`, `tester/tests/test_webapp_catalog.py`, `tester/tests/test_chart_export.py`,
`tester/tests/test_webapp_multicharts.py`, `tester/tests/test_montecarlo.py`.
Cesty (`tester/runs`, `tester/profiles`, dáta platforiem): `tradebot/core/paths.py`.


## Značky auditu pri názve stratégie (7. 11. 2026)

Pred názvom stratégie (karta Stratégie, výber stratégie v Novom behu) sú dve značky z `tester/audit.json`
(`paths.STRATEGY_AUDIT`, píše ho ranné generovanie stránky výsledkov, `.nightsearch/glaudit.py`):

- **A / B / C** — trieda auditu: A funguje (smernica, iný trh, 2× poplatok, oneskorený vstup, odložený rok PF ≥ 1,4,
  žiadny rok ladenia pod 1,2), B s výhradou, C nefunguje zatiaľ;
- **S** — Sortino najlepšieho nastavenia (ročný, z denných výsledkov 10/2021–9/2026): zelené ≥ 2,0 pri stratégii, ktorá
  prešla smernicou, inak červené.

Karta stratégie bez C# jadra (bez portu `<kľúč>net`) má vpravo dole „⚙ treba prepísať do jadra (C#)“ — na NinjaTrader 8
a MetaTrader 5 ide len stratégia s C# jadrom.
