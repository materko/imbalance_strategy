# Audit a kalibrácia SMERNICE V2: metodika na schválenie (13. 12. 2026)

*Zadanie používateľa 13. 12. 2026. Cieľ: overiť, že smernica spoľahlivo odlíši skutočnú výhodu od náhody a že výsledky
neskresľuje nedostatočné ladenie ani technické chyby. Cieľom **nie je** uľahčiť prechod. Návrh agenta, schvaľuje
používateľ; pred štartom prejde kontrolou A → B → C.*

## Pravidlá experimentu (platia pre všetky časti)
- **Izolácia.** Všetko beží v samostatnom adresári `tester/calibration_work/` (mimo gitu) s vlastným registrom
  (`root` = kópia prázdneho registra, ako `tester/synth_pipeline.py`). Skutočný `tester/register/` sa nezmení.
  Na konci každého behu sa overí hash `tester/register/` (rovnaký mechanizmus ako `synth_pipeline.run_seed`).
- **Dáta.** Len syntetické trhy (bez trezorov, bez roka A). Jediná výnimka je kalibrácia generátora (štatistiky
  výnosov na L trhu, tie sa smú čítať). Trezory B ani C sa neotvárajú.
- **Kód produkcie sa nemení.** Experiment volá existujúce funkcie (`native_hyperopt.run_search`, `walk_forward`,
  `plateau.v2_gate`, `robust.measure`, `vault.evaluate`, `overfit.status_of_register`). Nové sú len generátor
  a riadiaci skript v novom module `tester/calibration/`. Prahy smernice sa berú z `overfit.GATES` a `register`
  bez zmeny.
- **Register pokusov.** Každý beh zapíše jeden riadok do `tester/calibration_work/<experiment>/runs.jsonl`:
  scenár, seed, verzia kódu (commit), parametre generátora, výsledok každého kroku a čas. Commitne sa až
  súhrnný dokument; surové riadky ostávajú v archíve.
- **Diagnostická vzorka.** 20 hypotéz zamietnutých len pre stabilitu sa použije **len na opis** (aké skoky,
  v akom rozpočte). Ich stav sa nemení a nič z nich sa neschvaľuje.
- **Výkon.** Hub teraz počíta automat (≈ 300 úloh vo fronte). Experiment pobeží buď na Mac mini v nočných
  hodinách (2 procesy cez deň, „plný výkon“ v noci), alebo na hube až po vyprázdnení fronty. **Rozhodne používateľ.**

## 1. Audit optimalizátora walk-forwardu
**Otázka:** dáva rozpočet `300 / počet kúskov` (ES 17, 6E 37, MNQ a MYM 75, BTC 100, MGC 150 epoch na kúsok)
každému trhu rovnakú šancu nájsť dobrú oblasť?

**Trh:** syntetický, 15m, s vnútrodennou sezónnosťou a GARCH(1,1) zhlukmi volatility. Zasadená výhoda má
**známu optimálnu oblasť** v 5-rozmernej mriežke, ktorá je rovnako veľká ako typická hlavička (2 000 až 50 000
kombinácií). Krajina výsledkov má tri tvary:
- (a) jeden široký vrch;
- (b) úzky vrch a k nemu široké plató s 90 % výkonu;
- (c) dva vrchy.

**Faktory:** rozpočet {17, 37, 75, 150, 300, 500, 1000} epoch na kúsok × výber {BEST, PLATEAU} × krajina {a, b, c}
× **30 seedov** optimalizátora × 3 semená trhu.

**Merania:**
- konvergencia: najlepšie skóre po n epochách v pomere ku globálnemu optimu (krivka);
- P(víťaz v známej optimálnej oblasti), definovanej ako ≥ 90 % optima;
- rozptyl víťazov medzi seedmi: vzdialenosť v normovaných jednotkách mriežky a zhoda oblasti;
- čas na epochu a na kúsok (C# jadro);
- simulovaný WF s počtom kúskov 2, 3, 4, 8 a 17 pri súčasnom delení 300 / kúsky: pomer neprejdenej
  stability a PF OOS podľa počtu kúskov **pri tej istej zasadenej výhode**.

Systematické znevýhodnenie dlhšej histórie sa preukáže, ak pri rovnakej výhode klesá P(prechod WF) s počtom
kúskov a pokles zmizne pri pevnom rozpočte na kúsok.

**Rozsah:** 7 × 2 × 3 × 30 × 3 = 3 780 hľadaní, plus 5 × 200 simulovaných WF. Odhad 25–40 h jadra.

## 2. Audit ukazovateľa stability parametrov
**Otázka:** je pravidlo „žiadny skok o viac ako ½ rozsahu“ dobrým meradlom stability stratégie?

**Na tých istých syntetických trhoch** (známa pravda) sa porovná päť ukazovateľov:
1. súčasné pravidlo (vzdialenosť hodnôt parametrov);
2. **výkonnostná vzdialenosť:** PF víťaza kúsku k pri parametroch kúsku k+1 a naopak (na trénovacích dátach);
3. **prekryv stabilných oblastí:** Jaccard množín konfigurácií s ≥ 85 % najlepšieho skóre medzi susednými kúskami;
4. **citlivosť:** medián a minimum PF suseda ±1 krok (ako plató V2), v každom kúsku;
5. podiel skokov vysvetlený **seedom** (ten istý kúsok, iný seed) a **rozpočtom** (ten istý kúsok, 1 000 epoch).

**Meria sa:**
- ROC každého ukazovateľa: skutočne stabilná výhoda proti výhode, ktorá sa medzi kúskami naozaj presúva
  (scenár „posun optima“);
- miera falošného „nestabilné“ pri pravdivo stabilnej výhode podľa rozpočtu.

**Diagnostická vzorka:** pri 20 hypotézach zamietnutých len pre stabilitu sa z existujúcich záznamov registra
(`wf_result.folds`, nič sa nespúšťa) vypíše, ktorý parameter skočil, o koľko a či by skok zostal pri vyššom
rozpočte. To posledné sa nepočíta na ich dátach, len odhadne zo syntetickej krivky. Ich stav sa nemení.

## 3. Test sily celej cesty smernice
**Rozšírenie `tester/synth_pipeline.py`:** dnes overuje len register → trezor. Nová verzia pôjde cez kroky
3 → 4 (Optuna, výber podľa okolia) → 5 (plató V2) → 6 (WF V2) → 9 (2× náklad, sviečka neskôr, tercily ATR)
→ 8a/8b (trezor v izolovanom registri) → stav, s **produkčnými funkciami a prahmi**.

**Generátor:**
- 1m bary skladané do TF;
- GARCH(1,1) volatilita a AR(1) autokorelácia výnosov (koeficient z L trhu ±);
- vnútrodenná sezónnosť;
- rolovanie a medzery;
- náklady z `fill_v2.json` trhu, ktorý sa emuluje (MNQ, ES, 6E).

**Výhoda** je zasadená do podmieneného driftu po signáli. Jej veľkosť sa kalibruje tak, aby **skutočný PF**
optimálnej konfigurácie na nekonečnej vzorke bol 1,00 / 1,10 / 1,20 / 1,25 / 1,30 / 1,50 / 1,75 / 2,00.

**Scenáre:**
- S0 bez výhody (PF 1,00);
- S1 slabá, S2 stredná a S3 silná stabilná výhoda (ako na mriežke PF vyššie);
- S4 stabilná výhoda so širokým plató;
- S5 degradujúca výhoda (lineárne z PF x na 1,00 cez L + B);
- S6 výhoda len v jednom režime volatility (napr. horná tretina ATR).

**Počet obchodov na L:** 150, 300 a 600 (a primerane v B).

**Počet simulácií** (podľa presnosti, nie 10 seedov):
- falošný prechod (S0): **n = 600** na bunku. Pri 0 prechodoch dáva horná hranica 95 % CI 0,5 %, pri cieľovej
  miere ≤ 2,5 % je presnosť ±1,3 pp;
- sila (S1–S6): **n = 250** na bunku, teda ±6 pp pri p = 0,5 (95 % Wilson);
- bunky:
  - S0 × 3 počty obchodov = 3 × 600;
  - stabilná výhoda × 7 úrovní PF × 3 počty obchodov = 21 × 250;
  - S4–S6 × 3 úrovne PF (1,25; 1,50; 2,00) × 300 obchodov = 9 × 250;
  - spolu **≈ 9 300 celých ciest**.

**Dve úrovne:**
- **T1, náhradný model na úrovni obchodov:** všetky bunky. Obchody sa generujú priamo a prechádzajú tými istými
  bránami. Rádovo minúty na tisíc ciest.
- **T2, plný emulátor a C# hyperopt:** podmnožina na overenie, že T1 je verný.
  - Patrí do nej S0 (600), stabilná výhoda PF 1,25 / 1,50 / 2,00 pri 300 obchodoch (3 × 250) a S5 a S6 pri
    PF 1,50 (2 × 250).
  - Spolu ≈ 1 850 ciest. Odhad 3–6 min na cestu, teda 90–180 h jadra.
  - Ak T1 a T2 v spoločných bunkách nesedia v 95 % CI, platí T2 a T1 sa nepoužije.

**Výstupy pre každý scenár:**
- miera falošného prechodu a falošného zamietnutia;
- sila (P(🟡) a P(🟢) pri skutočnom PF);
- **pravdepodobnosť prechodu každým krokom podmienená predošlým**, aby bolo vidieť, ktorý krok nesie
  rozlíšenie a ktorý len hádže kockou;
- krivky sily podľa PF a počtu obchodov, porovnané s analytickou tabuľkou `docs/merania/2026-12-04-trezor-potrebny-pf.md`.

## 4. Audit vykonania
Hotový, len z existujúcich dát: `04_VYKONANIE.md`.

## Čo sa predkladá na schválenie
1. Rozsah a počty simulácií vyššie (alebo menšie, s dopadom na presnosť).
2. Kde a kedy to počítať (Mac mini v noci / hub po vyprázdnení fronty).
3. Nový modul `tester/calibration/` (developer, mimo zón testera) s testami; kontrola A → B → C pred prvým behom.
4. Výsledky prídu ako `01_OPTIMALIZATOR.md`, `02_STABILITA.md`, `03_SILA.md` s odporúčaniami. **Nič sa nezmení
   v smernici ani v kóde produkcie bez ďalšieho rozhodnutia používateľa.**

## Doplnenia používateľa pri schválení (13. 12. 2026) a ako sú splnené
1. **Pilot 5–10 % rozpočtu** pred plnou dávkou: `python -m tester.calibration run --stage pilot` (3 090 behov,
   ≈ 6 % z 52 500). Výsledky idú na kontrolu, plná dávka sa spustí až po nej.
2. **1 000 a 2 000 obchodov** v rýchlom modeli: `TRADE_COUNTS` = 150, 300, 600, 1 000, 2 000.
3. **Viac typov trhu:** tri rodiny generátorov (`binary`, `garch` s tučnými chvostami a zhlukmi volatility, `regime`
   so skrytým Markovovým režimom a autokoreláciou výsledkov). Skutočná sila zasadenej výhody sa overí na **nezávislej**
   vzorke (60 svetov, iný seed ako kalibrácia) a ide do reportu s 95 % CI.
4. **Rýchly model proti plnému emulátoru na identických scenároch:** T2 (emulátor a C# hyperopt na syntetickom
   1m trhu) je ďalší krok po pilote. Vyžaduje stratégiu so zasadenou výhodou v C# jadre a syntetické 1m dáta
   mimo archívu. Zhoda sa bude merať po krokoch (rovnaké rozhodnutie áno/nie) na tých istých svetoch a seedoch.
5. **BEST a PLATEAU na identických dátach:** obe z **toho istého** `run_search` (rovnaké dáta, seed aj rozpočet).
   PLATEAU je výber produkcie, BEST je najlepšia epocha toho istého hľadania.
6. **Kumulatívna aj podmienená pravdepodobnosť** každého kroku (aj marginálna: všetky kroky sa zmerajú aj po
   neprejdení, `stop_early=False`).
7. **95 % intervaly** (Wilson) pri každej miere.
8. **Seedy:** kalibračné 0 … 999 999 (pilot a ladenie metodiky), potvrdzovacie od 1 000 000 (`--stage confirm`,
   len konečné čísla). Vzorky sily majú vlastné seedy 9 000 000 001 a 9 000 000 002.
9. **Checkpoint, obnova, čas, reprodukovateľnosť:** `runs.jsonl` (riadok na beh, kľúč úlohy; obnovenie preskočí hotové),
   čas každého behu (`wall`, časy krokov), `meta-*.json` (commit, verzie Python, numpy a Optuna, stroj, veľkosti).
   Svet je deterministický zo (scenár, seed).
10. **Izolácia:** pred a po dávke sa porovná hash `tester/register/`. Pri zmene je dávka neplatná. Trezory sa len
    čítajú (k a prah BHY), nič sa neotvára a do živého obchodovania sa nesiaha.
11. **BUG 01** je samostatný (`BUG_01_cas_vystupu_session_end.md`), vplyv na portfóliové metriky je zmeraný. Oprava
    a regresné testy pred finálnou kalibráciou.
12. **Kontrola nas-win11:** `05_KONTROLA_NAS_WIN11.md`.

### Model rýchlej cesty (T1) a jeho známe obmedzenia
- Konfigurácia berie udalosti v okolí svojej polohy v mriežke (susedia zdieľajú ~84 % obchodov, vzdialené
  konfigurácie 14–21 %). Výsledok udalosti je spoločný pre všetky konfigurácie, ktoré ju berú.
- Krok 9 modeluje „sviečku neskôr“ ako 85 % výhody. Tercily ATR idú cez ATR dňa syntetického sveta.
- Krok 8c (príbuzný trh) sa nemodeluje, preto je strop 🟡 (ako v produkcii pri nezmeranom 8c). Pre „zelenú“ sa
  zapisujú surové podmienky (≥ 200 obchodov, PF ≥ 1,15, t ≥ t_req, ≥ 60 % rokov, žiadny rok pod 0,90).
- Monte Carlo trezoru sa v rýchlom modeli nepočíta (`mc_paths=0`); mení len strop ✅, nie 🟡.
