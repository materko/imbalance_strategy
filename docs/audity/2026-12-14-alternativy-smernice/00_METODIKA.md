# 00 — Metodika experimentálnej kalibrácie alternatív SMERNICE V2 (14. 12. 2026)

Podklad je schválenie z 14. 12. 2026 (R1–R5, T2, doplňujúce úlohy) po druhom pilote ([07_PILOT2.md](../2026-12-13-kalibracia-smernice/07_PILOT2.md)).

**Platí počas celého experimentu:**
- Žiadna zmena produkčných kritérií ani prahov. Alternatívy existujú len v `tester/calibration/` a skladajú sa až v reporte.
- Trezory sa neotvárajú. „Trezor“ v experimente je obdobie B syntetického sveta. Produkčný register sa len číta (k, prah trezoru) a jeho hash sa porovná pred behom a po ňom.
- Žiadne schvaľovanie zamietnutých stratégií a nič naživo.
- Každý beh je zapísaný v [EXPERIMENTY.md](EXPERIMENTY.md).

Tento dokument je commitnutý **pred** prvým behom pilotu. Delenia WF, brány a definície sa po pohľade na výsledky nemenia. Zmena by znamenala nový, samostatne evidovaný experiment.

## 1. Zariadenie

Jeden syntetický svet (`tester/calibration/world.py`, generátory z pilotu 2) prejde **jedným behom** (`alternatives.alt_job`). Ten spočíta všetky komponenty, ktoré varianty potrebujú, na tých istých dátach a s tým istým seedom. Varianty sú preto **párové** a rozdiely medzi nimi nie sú šum rôznych svetov.

| krok | spoločné všetkým variantom | alternatívy |
|---|---|---|
| 4 ladenie | `run_search(select="plateau")`, `candidate_ok`; kandidát PLATEAU, BEST z toho istého hľadania | — |
| 5 plató | — | `prod`, `none`, `best` (R3) |
| 6 WF | — | 10 delení × 3 brány (R1, R2) |
| 9 odolnosť | `robust.evaluate` na kandidátovi | — |
| 8 trezor | `vault.evaluate` na B, k a prah z registra | bez zmeny (R4) |

Kandidát, ktorý ide do krokov 9 a 8, je vo všetkých variantoch produkčný (PLATEAU). Varianty sa líšia len bránami 5 a 6.

**Variant** = (brána 5) × (delenie WF) × (brána WF). Spolu je to 3 × 10 × 3 = 90 kombinácií. Produkčná smernica je `prod | prod | hard`.

## 2. R1 — delenie walk-forward

Všetky delenia sú definované vopred a žiadne nepoužíva výkonnosť (`alternatives.scheme_tests`).

- **OOS časť L** začína po prvom učiacom bloku (18 mesiacov MNQ, MYM, BTC, MGC; 24 mesiacov ES, 6E) a končí koncom L.
- **Učenie** každého okna tvorí posledných 18/24 mesiacov pred oknom, rozdelených na 6-mesačné kúsky s `aggregate="min"`, rovnako ako v produkcii.
- Pri produkčnom delení je vlastná slučka `wf_custom` **zhodná** s `native_hyperopt.walk_forward`, čo overuje test.

| delenie | okná |
|---|---|
| `prod` | produkčné 6-mesačné kúsky (`walkforward.wf_windows`) |
| `K4`, `K6`, `K8` | OOS časť rozdelená na K rovnako dlhých okien |
| `T30`, `T50`, `T100` | K = ⌊E / m⌋, kde m = 30, 50, 100 |
| `M3T50` | K = min(⌊E / 50⌋, ⌊OOS mesiacov / 3⌋) |

Pravidlá pre delenia `T…` a `M3T50`:
- E je očakávaný počet OOS obchodov. Počíta sa z **frekvencie** obchodov kandidáta kroku 4 v prvom učiacom bloku, teda len z počtu obchodov (nie z ich výsledkov) a len z obdobia pred prvým OOS oknom.
- K < 2 znamená, že WF sa nevykoná a **neprejde**. Takéto prípady sa evidujú zvlášť.
- K má hornú hranicu 24.

**Rozpočet hľadania:** produkčné pravidlo je 300 / K epoch na okno. Pre kontrolu vplyvu rozpočtu sa počíta aj `K8b75` a `T30b75` s pevnými 75 epochami na okno.

**Kontrolované faktory:**
- celkový počet obchodov: 600 / 1 000 / 2 000 na L;
- počet obchodov na okno (zaznamenaný medián a minimum);
- počet okien K;
- dĺžka histórie: trhy MGC 32, BTC 36, MNQ 41, 6E 69 a ES 128 mesiacov L, pri rovnakých 300 obchodoch za rok;
- rozpočet optimalizácie (300 / K proti 75 na okno).

**Prínos štyroch kritérií WF:** každé kritérium (PF OOS, WFE, kladné okná, stabilita) sa zaznamená samostatne. Report pre každé delenie uvedie FP a silu so všetkými štyrmi kritériami, bez každého jedného z nich a s každým samotným.

## 3. R2 — stabilita parametrov

| brána WF | obsah |
|---|---|
| `hard` | PF OOS ≥ 1,15, WFE ≥ 0,5, kladné okná, žiadny skok parametra > ½ rozsahu (produkcia) |
| `diag` | prvé tri kritériá; stabilita sa len eviduje |
| `perf` | prvé tri kritériá a **stabilita OOS výkonnosti**: spojené OOS obchody prvej aj druhej polovice okien (podľa času) majú PF ≥ 1,0 |

Počet skokov parametrov a skutočné g víťazov okien sa zapisuje vo všetkých variantoch.

## 4. R3 — plató

Produkčná brána sa nemení. Experiment porovnáva tri varianty:
- `prod`: `v2_gate` na kandidátovi PLATEAU;
- `none`: bez brány;
- `best`: `v2_gate` na okolí BEST, teda najlepšej konfigurácie toho istého hľadania.

**Dodatočný prínos plató** je rozdiel FP a sily medzi `prod` a `none` (a medzi `best` a `none`) pri inak rovnakom variante, na tých istých svetoch. Zahŕňa aj svety, kde má plató zmysel: izolované maximá (`spike`) a úzky vrch (`narrow`).

## 5. R4 — trezor

Trezor sa nemení: `vault.evaluate`, k a prah BHY z registra, PF ≥ 1,15, t ≥ t_req a ďalšie podmienky. Sila trezoru sa reportuje pre každý variant (P(krok 8 | prešli kroky 4–9) aj kumulatívne). Nemení sa nič, len to, čo do trezoru vstúpi.

## 6. R5 — režimové stratégie

Pribudli nové scenáre so **filtrom pozorovateľného režimu** v priestore hľadania. Filter nesie pole `kind` nosiča a má štyri hodnoty: vypnutý, nízka, stredná a vysoká volatilita.

**Režim dňa d** je tercil ATR **dňa d − 1** medzi ATR 250 dní pred ním (`world._observed_regime`).
- Prvých 60 dní je režim „stredný“.
- Režim sa dá určiť pred prvým obchodom dňa. Test overuje, že zmena budúcnosti nezmení režim minulých dní.

| scenár | pravda |
|---|---|
| `runi` | univerzálna výhoda; filter nepomáha, len uberá obchody |
| `rtrue` | výhoda len pri pozorovanej vysokej volatilite; optimum = filter „vysoká“ (kalibrované tak, aby optimum malo zadaný PF aj počet obchodov) |
| `rnull` | bez výhody; filter dovolí vybrať obdobia, ktoré boli náhodou ziskové |

**Otázka:** pustí smernica `rtrue` a `runi` a zastaví `rnull`? Ak `rnull` prejde častejšie ako `null` bez filtra, smernica nerozlišuje skutočný režim od dolovania období.

## 7. T2 — parita rýchleho modelu a plného emulátora

Zjednotenie (`unified`):
- **Súbežné pozície:** rýchly model vyplní len udalosti, ktoré by vyplnil emulátor pri jednej pozícii naraz. Pravidlo je jedno pre oba modely: `emulated.one_position_mask`.
- **Náklad:** rýchly model používa náklad zmeraný emulátorom, 0,0329 R na obchod (MNQ fill v2, 1 R = 50 bodov × 10 kontraktov).
- **Vstup o sviečku neskôr:** emulátor berie výsledok udalosti zo sveta so stratou výhody `delay_keep`, rovnako ako rýchly model. Predtým cena v medzere stála a výhoda neklesla.
- **Oprava nosiča T2:** sviečky baru signálu prepisovali sviečku výstupu predošlého obchodu, keď padla do toho istého baru. Obchod potom nevystúpil a ďalšie udalosti vypadli. Časť zo 14 % chýbajúcich obchodov v pilote 2 bola touto chybou nosiča, nie skutočnou vlastnosťou emulátora.
  - Po oprave má pevná konfigurácia v oboch modeloch tých istých 519 obchodov s rovnakým znamienkom.
  - Zostatkový rozdiel je ~0,15 $ nákladu na obchod a čas vstupu: emulátor vstupuje open ďalšieho 15m baru, čo môže presunúť obchod cez hranicu okna.

**Výstup T2:** tri modely na tých istých svetoch a seedoch:
- rýchly model (pôvodný);
- zjednotený rýchly model;
- plný emulátor.

Pre každý krok a variant sa reportuje zhoda rozhodnutí a smer nezhôd (len rýchly prešiel / len emulátor prešiel).

## 8. Pravda a metriky

- **Pravda:** `World.true_mean_r` je skutočná stredná hodnota obchodu konfigurácie v R. Je to očakávanie modelu nad jej udalosťami, bez šumu výsledku, v B aj L, čistá aj hrubá.
- **Falošné schválenie:** variant dá 🟡 (prešli kroky 4, 5, 6, 9 a 8) a skutočná čistá hodnota kandidáta v B je ≤ 0.
- **FP rate:**
  - podiel 🟡 vo svetoch bez výhody, teda `null` (bez hrubej výhody), `stable` PF 1,00 (bez čistej výhody) a `rnull`;
  - naprieč všetkými svetmi aj podiel falošných medzi schválenými.
- **Sila:** podiel 🟡 vo svetoch s výhodou, a to s rozlíšením, či kandidát má skutočnú čistú výhodu v B. **FN** = 1 − sila.
- **Intervaly:** všetky sú Wilsonove 95 % CI.
- **Kroky:** pre každý variant kumulatívna aj podmienená úspešnosť krokov 4 → 5 → 6 → 9 → 8, podľa PF, počtu obchodov, tvaru výhody, rodiny a trhu.
- **Výpočtová náročnosť:** čas komponentov (s na svet); variant = súčet komponentov, ktoré používa.

**Pracovný cieľ** (návrh používateľa, overuje sa realizmus):
- FP ≤ 1 %, hodnotí sa horná hranica 95 % CI;
- sila ≥ 80 % pri **vopred definovanej ekonomicky relevantnej výhode**, ktorou je stabilná výhoda s čistým PF **1,30** pri **1 000 obchodoch na L** (MNQ, ~290 za rok). Sekundárne sa reportuje aj PF 1,50 pri 600 a PF 1,25 pri 2 000.

Hornú hranicu 1 % pri nulovom počte prechodov dá až ~370 svetov bez výhody. Pilot má 280, takže cieľ FP môže potvrdiť až plný beh.

## 9. Pilot a výber variantu

| | |
|---|---|
| stage | `alt1` (`python -m tester.calibration run --stage alt1 --jobs 2`) |
| svety | 40 na scenár bez výhody, 20 na scenár s výhodou, 8 na T2 |
| úloh | 792 |
| seedy | kalibračné 0 … 39; potvrdzovacie (od 1 000 000) sa nepoužijú |

Scenáre bez výhody:
- `null` MNQ s 600, 1 000 a 2 000 obchodmi;
- `null` ES a MGC s 300 obchodmi za rok;
- `stable` PF 1,00 s 1 000 obchodmi;
- `rnull`.

Scenáre s výhodou:
- `stable` PF 1,25 / 1,30 / 1,50 × 600 / 1 000 / 2 000 obchodov;
- tvary výhody: plató, dva vrcholy, úzky vrch, izolované maximá, slabnúca výhoda, posun, `runi` a `rtrue` (PF 1,50, 1 000 obchodov);
- rodina GARCH;
- trhy MGC, BTC, 6E a ES pri PF 1,50 a 300 obchodoch za rok.

T2 (každý svet troma modelmi):
- `null` 600;
- `stable` 1,50 / 600;
- `stable` 1,30 / 1 000.

**Výber finálneho variantu (pravidlo stanovené vopred):**
- Pilot porovnáva 90 variantov na tých istých svetoch, takže najlepší z nich je optimisticky skreslený. Výsledky pilotu preto slúžia len na zúženie výberu na 1–3 varianty.
- Kandidátom sa môže stať len variant, ktorý v pilote nemá **žiadne** falošné schválenie vo svetoch bez výhody a podiel falošných medzi schválenými má ≤ 1 %. Z nich sa uprednostní najvyššia sila pri referenčnej výhode a menší počet okien či kritérií (jednoduchší variant).
- Vybrané varianty spolu s produkčnou smernicou sa overia v plnom behu na **potvrdzovacích seedoch**, ktoré pilot nevidel. Plný beh sa spustí až po schválení.
