# 07 — Druhý pilot kalibrácie (13. 12. 2026)

Druhý pilot podľa schválenia z 13. 12. 2026, ktoré má 12 bodov. Produkčné kritériá smernice sa nemenili. Trezory ostali zatvorené a register sa nezmenil. Plný beh sa nespustil. Úplný report je v [07_PILOT2_report.md](07_PILOT2_report.md) a vyrába ho príkaz `python -m tester.calibration report --stage pilot2`. Prvý pilot je v [06_PILOT.md](06_PILOT.md).

**Stále ide o pilot.** Pri ceste smernice je n = 12 svetov na scenár, pri experimentoch n = 20 až 40. Intervaly preto majú šírku ±15 až 25 percentuálnych bodov. Pevné závery dá až plný beh. Smery uvedené nižšie sú však jasné.

## 1. Beh a izolácia (body 10 a 12)

| | |
|---|---|
| commit | `96cbfe10e`, už s opravami BUG 01 a BUG 02 |
| stroj, čas | Mac mini, 22:02–23:47 (105 min, 2 procesy) |
| úloh | 4 626: cesta 2 688, hľadanie 378, WF 200, plató 400, stabilita 920, T2 40 |
| technické zlyhania | **0** (pilot 1: 177). Zlyhanie by sa zapísalo s tracebackom do vlastnej tabuľky a nerátalo by sa ako zamietnutie. |
| register | hash pred aj po je rovnaký (`1920…1757`); nič sa nezapísalo ani neotvorilo |
| verzie | Python 3.12.14, numpy 2.5.3, optuna 5.0.0, meta v `calibration_work/pilot2/` |

Pilot 2 zopakoval aj všetkých 177 behov, ktoré v pilote 1 spadli. Boli to scenáre so silnou výhodou, napríklad stable PF 1,75–2,00 a PF 1,50 pri 2 000 obchodoch. Všetky dobehli a ich výsledky sú v tabuľkách sily nižšie.

## 2. Opravy technických chýb (body 1 až 3)

- **BUG 02** je opravený v produkčnom kóde. Pozri [BUG_02_haircut_extremne_p.md](BUG_02_haircut_extremne_p.md).
  - P-hodnota, BHY aj spätný prevod sa počítajú v log-priestore. Nič sa neorezáva.
  - Zhoda so scipy je ≤ 1e-12 pre t od 0 po 1 000. Výpočet je spojitý a monotónny.
  - Kritérium smernice sa nezmenilo, haircut je len informácia.
- **BUG 01** je opravený v Python aj C# emulátore. Pozri [BUG_01_cas_vystupu_session_end.md](BUG_01_cas_vystupu_session_end.md).
  - Testy parity a golden testy prešli.
  - Legacy NOA na L: Python = C# = 505 obchodov, 0 výstupov pred vstupom.
  - Dopad na ORB15 a VoltBreak je len odvodený, nie zmeraný. Ide o pripomienku C8 kontroly C.
- Kontrola A → B → C dala verdikt C „PREŠLO“. Commit `96cbfe10e`.

## 3. Generátor a overenie sily (body 4, 5, 11)

**Nové tvary výhody:**
- úzke plató `narrow` (σ 0,08);
- izolované maximá `spike` (3 body mriežky, σ 0,03);
- prekryv obchodov susedných konfigurácií nastaviteľný na 0,84 (pôvodný), 0,7, 0,5 a 0,3.

Namerané Jaccardove indexy susedov sedia s cieľom: 0,84 / 0,70 / 0,49–0,50 / 0,30. Generátor nepoužíva žiadne chránené dáta. Kalendár je len z hraníc L a B trhov, ceny sú syntetické.

**Nezávislá overovacia vzorka:** 100 svetov a ~1 000 000 obchodov na scenár (pilot 1: 60 svetov). Overuje sa na inom seede ako ladenie.
- Medzi 166 scenármi so zadaným PF je medián odchýlky skutočného PF od cieľa 0,003. Maximum je 0,016 (narrow-garch 1,25 → 1,266).
- V 29 scenároch leží cieľ tesne mimo 95 % CI. Pri vzorke s miliónom obchodov je CI úzke (±0,005), takže ide o zvyšok bisekcie, nie o chybu.
- **Pri každom scenári je hrubý aj čistý PF s CI**, pre L aj B. Príklad pre stable PF 1,50: čistý 1,505 (1,499–1,511), hrubý 1,635 (1,628–1,641).

**Nulová výhoda (bod 11), 0 = 🟡:**

| svet | hrubý / čistý PF | 🟡 | krok 4 prešiel |
|---|---|---|---|
| bez hrubej výhody | 1,00 / 0,92 | **0,0 %** (0,0–0,6) n = 600 | 5,0 % |
| bez čistej výhody | ~1,09 / 1,00 | **0,0 %** (0,0–2,1) n = 180 | 7,8 % |

Smernica nepustila do 🟡 ani svet, ktorý je hrubo ziskový a po nákladoch nulový.

## 4. Sila smernice (cesta T1, n = 36 na skupinu)

| stabilná výhoda (čistý PF) | 150 obch. | 300 | 600 | 1 000 | 2 000 |
|---|---|---|---|---|---|
| 1,25 | 0 % | 0 % | 0 % | 3 % | 14 % |
| 1,50 | 0 % | 3 % | 17 % | 31 % | 72 % |
| 1,75 | 0 % | 14 % | 42 % | 72 % | 94 % |
| 2,00 | 0 % | 11 % | 58 % | 83 % | 97 % |

Pri PF 1,50 a 600 obchodoch je ďalší tvar výhody v rovnakom poradí: plató 3 %, dva vrcholy 11 %, úzke 0 %, izolované maximá 0 %, slabnúca výhoda 0 %, režimy 0 %. Pri PF 2,00 je to plató 22 %, dva vrcholy 69 % a režimy 0 %.

**Smernica je veľmi prísna.** Falošný prechod je 0 % s hornou hranicou CI 0,6 %. Skutočnú výhodu PF 1,25 však nepustí ani pri 2 000 obchodoch na L. Výhodu PF 1,50 so 600 obchodmi zamietne v 83 % prípadov.

Kde výhodu stráca, ukazuje podmienená tabuľka v reporte:
- najviac na **WF (krok 6)**, kde prechod pri PF 1,50 / 600 je 58 %;
- potom na **trezore (krok 8)**, kde je to 57 %.

**Režimy:** výhoda PF ~2 je v L aj B, ale len v časti období. WF ju zamietne v 100 % (0/10). Je to zámer smernice (výhoda nemá byť len v niektorých obdobiach), alebo nechcená strata? Pozri rozhodnutie R5.

## 5. Brána plató (bod 4)

PF 1,50, 600 obchodov, 20 svetov na bunku:

| tvar | brána na skutočnom optime | brána na kandidátovi kroku 4 | krok 4 prešiel |
|---|---|---|---|
| široké / stabilné | 95–100 % | 95–100 % | 100 % |
| plató | 100 % | 85–100 % | 100 % |
| úzke | 60–75 % | 95–100 % | 15–30 % |
| izolované maximá | **0 %** | 90–100 % | 0–5 % |
| bez výhody | 100 % | 95–100 % | 0–5 % |

**Zistenie:** brána je postavená na pomere susedov k stredu. Správne rozlišuje izolované maximum, ale len keď stojí na ňom.
- Kandidát kroku 4 (výber `plateau`) už leží v plochej oblasti, takže brána ho pustí pri každom tvare, aj pri svete bez výhody.
- Izolované maximá a svet bez výhody preto zastaví až krok 4 (PF a roky), nie krok 5.
- Prekryv obchodov susedov (0,3–0,84) mení medián pomeru len medzi 0,90 a 0,97 a rozhodnutie nemení.
- V praxi je krok 5 pri súčasnom výbere `plateau` takmer bez účinku. Nikde to však nespôsobilo falošný prechod, lebo nulový svet zastaví krok 4.

**Optimalizátor** (časť 1 reportu) nájde oblasť skutočného optima (g ≥ 0,9) len v 0–40 % prípadov. Medián g kandidáta je ~0,7 a s väčším rozpočtom (do 1 000 epoch) neklesá ani nerastie. Kandidát je teda obvykle na svahu výhody, nie na vrchu.

## 6. Kritérium stability (body 6 a 8)

MNQ, PF 1,50, 600 obchodov, 4 kúsky WF, 20 svetov × 2 seedy optimalizátora. **Šírka vrchu je pri stabilnej aj posúvajúcej sa výhode rovnaká.**

| šírka vrchu σ | stabilita: stabilná | stabilita: posun | WF celkom: stabilná | WF celkom: posun |
|---|---|---|---|---|
| 0,10 | 17,5 % | 15,0 % | 10,0 % | 10,0 % |
| 0,18 | 70,0 % | 70,0 % | 62,5 % | 47,5 % |
| 0,30 | 37,5 % | 35,0 % | 25,0 % | 32,5 % |
| bez výhody | 7,5 % | | 0,0 % | |

**Odpoveď na bod 6:** výsledok z pilotu 1 (stabilná 40 %, posun 70 %) **nebol vlastnosťou kritéria**. Spôsobila ho neporovnateľnosť scenárov, lebo vrch mal rôznu šírku a výhoda rôznu silu.

Pri rovnakej šírke kritérium stabilnú a posúvajúcu sa výhodu **vôbec nerozlišuje**. Rozhoduje šírka vrchu, a to nemonotónne:
- **úzky vrch:** víťazi kúskov skáču za šumom;
- **široký vrch:** víťazi sa túlajú po celej plochej oblasti, takže medián je 1 skok a RMS posun 0,26–0,27;
- **stredný vrch:** vychádza najlepšie.

Ďalšie merania:
- Seed optimalizátora zmení rozhodnutie stability v 5–35 % svetov.
- Skoky sú najčastejšie v `atrMult`, `slopeLen` a `len`.

**Alternatívy (bod 8, len experiment, prahy sa nemenili):**
- **A1, výkonnostná stabilita** (medián ≥ 0,85, minimum ≥ 0,70): svet bez výhody prejde v 97,5 %. **Nepoužiteľná.** Pri šume je víťaz suseda na učení rovnako „dobrý“.
- **A2, prekryv robustných oblastí** (Jaccard horných 20 % ≥ 0,30): bez výhody prejde 75 %, stabilná 90–100 %, posun 85–100 %. **Slabé rozlíšenie, samostatne nepoužiteľná.**
- Žiadne z troch meraní neoddelí stabilnú výhodu od posúvajúcej sa. Generátor `drift` posúva optimum lineárne o 0,3–0,45 v každej osi (normovaný priestor 0–1) za celé L ∪ B. Na OOS kúskoch L je to menej, rádovo 0,2 a menej. To je porovnateľné so šumom výberu víťaza pri ~85 OOS obchodoch na kúsok, ktorý má RMS posun 0,2–0,37 aj pri stabilnej výhode.

## 7. Počet kúskov WF (bod 7)

Tie isté svety a ten istý celkový OOS, mení sa len dĺžka kúsku. Stabilná výhoda PF 1,50, σ 0,18:

| obchodov L | kúsky | WF prešiel (prod) | kladné kúsky ok | stabilita ok | PF OOS ok |
|---|---|---|---|---|---|
| 600 | 4 × 6 mes. | 65 % | 90 % | 75 % | 75 % |
| 600 | 8 × 3 mes. | 15 % | 35 % | 15 % | 50 % |
| 600 | 11 × 2 mes. | 0 % | 20 % | 0 % | 45 % |
| 600 | 23 × 1 mes. | 0 % | 0 % | 0 % | 10 % |
| 2 000 | 4 × 6 mes. | 100 % | 100 % | 100 % | 100 % |
| 2 000 | 8 × 3 mes. | 65 % | 90 % | 65 % | 85 % |
| 2 000 | 11 × 2 mes. | 20 % | 60 % | 35 % | 80 % |
| 2 000 | 23 × 1 mes. | 0 % | 15 % | 0 % | 40 % |

**Odpoveď na bod 7:** áno. Pri rovnakej výhode a rovnakom celkovom OOS zamietnutie prudko rastie s počtom kúskov.
- Pri malom počte obchodov rozhodujú **kladné kúsky**: pri 14–30 OOS obchodoch na kúsok je strata v niektorom kúsku skoro istá.
- Pri veľkom počte obchodov rozhoduje **stabilita**: viac kúskov znamená viac príležitostí na skok.
- Produkčné delenie epoch (`300 / kúsky`) to ešte zhoršuje oproti pevným 75 epochám na kúsok, napríklad 2 000 obchodov a 11 kúskov: 20 % oproti 60 %.

Rovnaký vzorec platí naprieč trhmi (časť 1 reportu, PF 1,50, 175 obchodov za rok L):

| trh | MGC | BTC | MNQ | 6E | ES |
|---|---|---|---|---|---|
| kúskov | 2 | 3 | 4 | 8 | 17 |
| WF prešiel | 45 % | 35 % | 20 % | 15 % | 0 % |

**Kritérium WF teda nie je porovnateľné medzi trhmi.** Na ES (17 kúskov) neprejde stabilná výhoda PF 1,50 ani raz. Na MGC prejde takmer polovica.

## 8. T2 — rýchly model proti plnému emulátoru (bod 9)

MNQ, fill v2, rovnaké svety a seedy, 10 svetov na scenár, rodina `binary`.

| scenár | obchody optima emu / rýchly | PF emu / rýchly | náklad emu | zhoda 🟡 (celá cesta) | najmenšia zhoda po krokoch |
|---|---|---|---|---|---|
| bez výhody | 521 / 608 | 0,94 / 0,90 | 0,034 R | 100 % | 9 odolnosť 90 % |
| stable 1,25 / 1 000 | 776 / 995 | 1,27 / 1,24 | 0,033 R | 90 % | 4 ladenie 40 % (s nákladom v2: 70 %) |
| stable 1,50 / 600 | 517 / 603 | 1,49 / 1,48 | 0,032 R | 70 % | 6 WF 50 % |
| stable 2,00 / 600 | 524 / 614 | 2,09 / 2,03 | 0,032 R | 80 % | 6 WF 90 % |

**Zistenia:**
- Emulátor vyplní o ~14 % menej obchodov, lebo drží jednu pozíciu naraz. Rýchly model to nemodeluje.
- Skutočný náklad fill v2 na MNQ pri 1 R = 50 bodov je ~0,033 R. Kalibrácia počíta s 0,05 R, takže **rýchly model je mierne prísnejší** (PF nižší o 0,01–0,07).
- Rozdiely sú hlavne v kroku 6 (WF). Tam je rozhodnutie aj medzi dvoma seedmi toho istého modelu blízko hodu mincou (pozri § 6), takže ide o šum kritéria, nie o chybu modelu.
- Pri ladení (krok 4) pri PF 1,25 rozdiel vysvetľuje náklad. S nákladom zmeraným v emulátore stúpne zhoda zo 40 % na 70 %.
- Pri n = 10 sú intervaly široké (70–100 % ↔ 40–98 %). Rýchly model sa dá na kalibráciu použiť, ale závery o sile treba brať ako **dolný odhad**.

## 9. Odporúčania na schválenie (prahy smernice sa dnes nemenia)

Technické, pred plným behom kalibrácie (nemenia smernicu):
- **T-a.** V kalibrácii nastaviť náklad MNQ na zmeraných 0,033 R a pridať jednu pozíciu naraz. Ak nie, výsledok uvádzať ako dolný odhad sily.
- **T-b.** Plný beh pustiť až po rozhodnutí R1–R5, aby meral platnú verziu. Odhad pri 9 procesoch je ~4 h.
- **T-c.** Zmerať dopad BUG 01 na ORB15 a VoltBreak (pripomienka C8). Je to len čítanie histórie, nie hľadanie.

Rozhodnutia o smernici (návrhy, nič nie je zavedené):
- **R1, WF.** Počet kúskov je hlavný faktor zamietnutia a robí kritérium neporovnateľným medzi trhmi. Návrh: pevný počet kúskov (napríklad 4) alebo minimálny počet OOS obchodov na kúsok (napríklad ≥ 80) a pevný rozpočet epoch na kúsok namiesto `300 / kúsky`.
- **R2, stabilita.** Kritérium skokov parametrov nerozlišuje stabilnú výhodu od posúvajúcej sa a závisí od šírky vrchu a seedu. Testované alternatívy nie sú lepšie. Návrh: stabilitu nechať ako informáciu a nezamietať ňou. Druhá možnosť je ponechať ju až po zavedení R1 a zmerať znova.
- **R3, plató.** Brána na kandidátovi výberu `plateau` skoro nikdy nezamietne. Návrh: buď ju ponechať ako poistku a uviesť, že ju zastupuje krok 4, alebo ju merať na najlepšej nájdenej konfigurácii (BEST) a tak zachytiť izolované maximá.
- **R4, sila.** Pri súčasných prahoch prejde do 🟡 len výhoda PF ≥ 1,5 s ≥ 1 000 obchodmi na L, prípadne PF ≥ 1,75 so 600 obchodmi. Ak má smernica pustiť aj PF 1,25–1,30, treba to riešiť cez R1 a R2, nie zmiernením trezoru. Falošný prechod je dnes 0 % a má rezervu.
- **R5, režimy.** Výhoda, ktorá platí len v časti období, je dnes zamietnutá vždy. Treba rozhodnúť, či je to zámer.

Ďalší krok po schválení: zapracovať zvolené body cez kontrolu A → B → C, zopakovať pilot na dotknutých častiach a potom plný beh s potvrdzovacími seedmi.
