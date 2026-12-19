# 59 — Doplnok E3-C z uložených výsledkov (19. 12. 2026)

**DOPLNKOVÉ ANALÝZY MIMO PREREGISTRÁCIE.** Pokyn z 19. 12. 2026, bod 1.
- Bez novej simulácie, z 35 200 riadkov C1–C4 behu E3-C.
- Čísla: [58_E3C_DOPLNOK_report.md](58_E3C_DOPLNOK_report.md), skript [58_e3c_doplnok.py](58_e3c_doplnok.py).
- Verdikty zamrazeného reportu [53](53_E3C_report.md) sa nemenia.
- Opravy výkladu v [54](54_E3C.md) sú v § 9.

## 1. Rozklad zamietnutí WF podľa dĺžky histórie (C4, 2,5–10 rokov)

| produkčné WF, 225 obchodov za rok | 2,5 r. | 3,4 r. | 5 r. | 7 r. | 10 r. |
|---|---|---|---|---|---|
| počet okien K | 2 | 4 | 7 | 11 | 17 |
| priemerný počet skokov parametrov | 0,2 | 0,7 | 1,5 | 3,3 | 7,8 |
| zlyhá PF OOS | 6 % | 2 % | 1 % | 0 % | 0 % |
| zlyhá WFE | 22 % | 12 % | 6 % | 1 % | 1 % |
| zlyhajú kladné okná | 7 % | 0 % | 3 % | 2 % | 2 % |
| zlyhá stabilita | 18 % | 41 % | 65 % | 93 % | 100 % |
| **zamietnutí len stabilitou** | 11 % | 32 % | 60 % | 90 % | 98 % |

- Pri 100 obchodoch za rok je obraz rovnaký: stabilita 40 % → 100 %, len stabilitou 15 % → 85 %.
- Pri 50 za rok zlyháva všetko.
- PF OOS a WFE sa s dlhšou históriou zlepšujú pri 50, 100 aj 225 za rok. Kladné okná sa zlepšujú len pri 225
  za rok. Pri 100 za rok nie monotónne (21 → 9 → 17 → 18 → 10 %), pri 50 za rok sa zhoršujú (44 → 63 % pri
  L 2,5 → 10 r.). **Pri 100 a 225 za rok robí pokles sily pri dlhšej histórii takmer celý stabilita.**
- Pravdepodobnosť skoku na jeden prechod medzi oknami q = 1 − (1 − podiel zlyhaní)^(1/(K − 1)):
  - pri 225 za rok zhruba rovnaká pri každom L, 0,16–0,23;
  - pri 100 za rok 0,30–0,40;
  - pri L 10 r. (K = 17) a stabilite zlyhanej v 100 % svetov sa nedá odhadnúť.
  - Pravidlo „žiadny skok“ preto zlyhá tým istejšie, čím viac je okien.
  - Je to vlastnosť pravidla, nie zhoršenie stratégie.
- K8 má pevne 8 okien. Stabilita pri ňom zlyhá pri 225 za rok v 71–84 % svetov, pri 100 za rok v 88–97 % (pri
  každom L). Preto ju C (K8 · diag) berie len diagnosticky.

## 2. Produkcia bez povinnej stability (A'), ostatné podmienky bez zmeny

A' = produkčné okná WF s povinným PF OOS, WFE a kladnými oknami. Stabilita sa len zapíše. Kroky 4, 5, 9 a trezor
sú bez zmeny.

**Ochrana na PF 1,00:**
- 0 schválení zo 16 000 nulových svetov (horná CP 0,023 %).
- V každej bunke C1–C3 so 400 svetmi je splnené < 1 %.
- Bunky C4 majú 200 svetov a samostatne sú „nerozhodnuté (malá vzorka)“ (horná 1,83 %), ako pri A.

**Sila (vybrané bunky, celé tabuľky v 58 § 2.2):**

| bunka | A produkcia | A' | C K8 · diag | A' − A |
|---|---|---|---|---|
| 3m (C1), PF 1,50 | 61 % | 91 % | 90 % | +29 b. b. |
| 15m (C1), PF 1,50 | 27 % | 51 % | 50 % | +24 b. b. |
| 1h (C1), PF 1,75 | 42 % | 75 % | 77 % | +33 b. b. |
| 150 za rok (C3), PF 1,75 | 39 % | 68 % | 71 % | +29 b. b. |
| 250 za rok (C3), PF 1,50 | 25 % | 52 % | 50 % | +27 b. b. |
| 225 za rok, L 3,4 r. (C4), PF 1,50 | 17 % | 48 % | 49 % | +31 b. b. |
| 225 za rok, L 5 r., PF 1,50 | 15 % | 73 % | 75 % | +59 b. b. |
| 225 za rok, L 10 r., PF 1,50 | 0 % | 95 % | 95 % | +95 b. b. |
| 100 za rok, L 10 r., PF 1,75 | 0 % | 93 % | 86 % | +93 b. b. |

**Závery:**
- **Bez povinnej stability sila s dlhšou históriou rastie, nie klesá.** Pri 225 za rok a PF 1,50 je to 20 → 48 → 73
  → 88 → 95 % pre L 2,5 → 10 rokov. Paradox E3-C (54 § 5.1) zmizne.
- A' má silu blízko K8 · diag, smer je však konzistentne mierne nižší.
  - Zo 104 buniek je rozdiel A' − C nominálne významný (McNemar p < 0,05 bez korekcie) v troch:
    - záporný v dvoch bunkách C4 s 100 obchodmi za rok: L 7 r. pri PF 1,50 (−8,0 b. b.) a L 2,5 r. pri PF 2,00
      (−6,0 b. b.);
    - kladný v jednej: L 10 r. pri PF 1,75 (+6,7 b. b.).
  - Newcombe 95 % interval vylučuje 0 v siedmich bunkách, šesť z nich je záporných:
    - C2 režimy 293/r PF 1,75 a 587/r PF 1,50 (−4,0 obe);
    - C4 100/r L 5 r. PF 1,50 (−5,3);
    - C4 225/r L 2,5 r. PF 1,75 (−6,0);
    - a dve vyššie uvedené (−8,0 a −6,0).
  - Kde sa A' od C líši, je teda nižšie rádovo o 4–8 b. b. Najčastejšie je to pri krátkom L a v režimoch, kde má
    produkčné WF len 2 až 4 okná.
  - Ani jeden z týchto rozdielov nie je opravený na počet porovnaní.
- **Obmedzenie — dočasná výhoda:** E3-C má len stabilnú výhodu. Proti dočasnej výhode a neskorej degradácii
  (E2, E5) treba A' porovnať zvlášť vo finálnom porovnaní WF ([60](60_METODIKA_POROVNANIE_WF.md)). Predpoklad, že
  stabilita chráni pri neskorej strate výhody, je tam otvorený.
- **Obmedzenie — ťažké nuly:** ochrana A' (0 FP) je overená len na čistých nulách PF 1,00. Na ťažkých nulách ALT2
  (`lonly`, `lpart`, `nwide`, `nacorr`, `rfake`) overená nie je, a práve tam môže chrániť stabilita. Patrí to do 60
  aj do odporúčaní V3 ako podmienka, nie predpoklad.

## 3. Sila celého procesu a podmienená priechodnosť trezoru

*„k trezoru“ = kroky 4, 5, WF a 9 prešli; „trezor | pred“ = podiel z nich, ktorý trezor schválil.*

| bunka (C3, L 3,4 r.) | trezor B | A k trezoru | A trezor \| pred | A' k trezoru | A' trezor \| pred | A' sila |
|---|---|---|---|---|---|---|
| 75 za rok, PF 1,50 / 1,75 / 2,00 | 220 | 10 / 25 / 32 % | 13 / 26 / 60 % | 29 / 62 / 71 % | 5 / 29 / 58 % | 1 / 18 / 41 % |
| 100 za rok | 292 | 17 / 26 / 46 % | 8 / 41 / 74 % | 52 / 68 / 83 % | 4 / 40 / 72 % | 2 / 27 / 59 % |
| 150 za rok | 441 | 22 / 46 / 60 % | 33 / 84 / 98 % | 61 / 82 / 93 % | 29 / 83 / 99 % | 18 / 68 / 91 % |
| 250 za rok | 725 | 35 / 63 / 74 % | 73 / 99 / 100 % | 75 / 99 / 99 % | 70 / 99 / 100 % | 52 / 98 / 99 % |

- **Pri produkcii je pod 250 obchodmi za rok úzkym hrdlom WF, nie trezor.** K trezoru sa dostane len 10–60 %
  kandidátov.
- Bez povinnej stability je to 29–93 %. Rozhodujúcim krokom sa potom stáva trezor.
- Podmienená priechodnosť trezoru je pri A a A' takmer rovnaká. Trezor sa nemení, mení sa len to, kto k nemu
  dôjde.
- **Pri 200–500 obchodoch v trezore rozhoduje trezor podľa PF:**
  - PF 1,50 prejde len 4–33 %;
  - PF 1,75 prejde 26–84 %;
  - PF 2,00 prejde 57–99 %.

  To je vstup pre návrh validácie 200–500 ([55](55_NAVRH_VALIDACIA_200_500.md)).

## 4. Skutočné počty obchodov kandidáta (medián)

| bunka | L | WF OOS spolu / najmenšie okno (prod) | WF OOS / najmenšie okno (K8) | B |
|---|---|---|---|---|
| 3m (C1) | 1 268 | 707 / 152 | 706 / 76 | 1 088 |
| 15m (C1) | 868 | 484 / 104 | 484 / 57 | 744 |
| 1h (C1) | 548 | 308 / 65 | 307 / 31 | 473 |
| 4h (C1) | 181 | 89 / 17 | 81 / 0 | 138 |
| 75 za rok (C3) | 256 | 143 / 30 | 144 / 13 | 220 |
| 100 za rok (C3) | 341 | 189 / 39 | 190 / 17 | 292 |
| 150 za rok (C3) | 511 | 285 / 60 | 286 / 28 | 440 |
| 225 za rok, L 2,5 r. (C4) | 554 | 226 / 107 | 225 / 22 | 478 |
| 225 za rok, L 10 r. | 2 222 | 1 886 / 94 | 1 882 / 217 | 1 914 |

- Schválení majú v B ten istý medián ako všetci kandidáti. Výber podľa počtu obchodov v trezore nevzniká, výberové
  skreslenie N (54 § 6) je teda v PF, nie v N.
- Pri 4h a 50 za rok má najmenšie okno K8 v mediáne 0 obchodov. WF tam nemá z čoho rozhodovať.

## 5. TF 15m a skupina 5m–1h (oprava výkladu 54 § 1 bod 5)

- **Tvrdenia sa prekrývajú.** 15m patrí do 5m–1h, takže veta „5m až 1h len pri PF 2,00“ bola nepresná.
- **Správne znenie:**
  - 15m stačí na 50 % sily pri PF 1,75 **len tesne**: typická frekvencia 255 za rok proti potrebe ≈ 250 za rok;
  - 5m, 10m, 20m, 30m, 45m a 1h stačia len pri PF 2,00.
- **Prečo 15m vychádza lepšie ako susedné TF:** verdikt stojí na typickej (p50) frekvencii stratégií daného TF z L,
  nie na TF samotnom.
  - Stratégie 15m na L obchodujú častejšie (255) ako stratégie 5m (218), 10m (241) a 20m (233).
  - 15m je simulované priamo, ostatné sú odvodené z radu C3.
  - Rozdiel 255 proti 241 je v rámci neistoty potrebného počtu obchodov.
- **Prakticky:** pre 5m–1h platí jedno pravidlo. Rozhoduje počet obchodov za rok a PF stratégie, nie TF.

## 6. Robustný t-test: E1H −16,5 b. b. proti E3-C −0,8 až −2,5 b. b.

Menovatele ani scenáre neboli porovnateľné:

| | E1H | E3-C (53 § 8) |
|---|---|---|
| čo sa testuje | len test trezoru na každom rade | celý proces A, t-test trezoru až na konci |
| menovateľ | všetky rady (každý ide do trezoru) | všetky svety, aj tie, ktoré zamietol krok 4, 5, WF alebo 9 |
| scenár | trezor N 690, PF 1,42, t blízko prahu | N a PF podľa bunky, často ďaleko od prahu |

Po zjednotení menovateľa (58 § 4):

| T − A (min(EWC, mesačné) proti produkcii) | C1 PF 1,50 | C3 PF 1,50 | C4 PF 1,50 | C4 PF 2,00 |
|---|---|---|---|---|
| (a) všetky svety | −2,5 | −1,6 | −0,8 | −2,0 |
| (b) svety, ktoré došli k trezoru | −7,9 | −8,8 | −12,3 | −10,8 |
| (c) ako (b) a B 500–900, populačný PF 1,30–1,55 (≈ E1H) | **−16,1** | **−16,3** | **−26,7** | — |

- Pri porovnateľnom menovateli a scenári E3-C **potvrdzuje E1H**: −16 b. b., pri C4 až −27 b. b. (intervaly
  nižšie).
- Relatívne robustný test zníži počet schválení o 4–29 % pri menovateľoch (a) a (b). Pri (c) je to 21–41 %
  (C1 PF 1,75 s 12 svetmi bez rozdielu vynechaný). Najviac to je pri PF 1,50 a pri dlhšom L.
- (c) má len 45–56 svetov na bunku a 95 % intervaly −6 až −38 b. b. Smer E1H potvrdzuje, veľkosť je neistá.
- Tvrdenie „stojí len 0,8–2,5 b. b.“ bolo výsledkom riedenia svetmi, ktoré k trezoru nedošli (oprava v § 9).

## 7. Autokorelácia: nepreukázaný rozdiel nie je rovnocennosť

- Porovnaní je 48 (profil × PF × závislosť × proces, párovo na tých istých svetoch).
- **Rozdiel:** po Bonferronim nie je významný ani jeden.
- **Rovnocennosť** (90 % interval celý v ±m):
  - pri ±5 b. b. je preukázaná v 17 zo 48;
  - pri ±10 b. b. v 25 zo 48.
  - Väčšinou ide o bunky bez sily (4h) alebo pri strope (3m PF 1,75).
- **Smer:** pri ρ₁ +0,10 je bodový rozdiel záporný vo všetkých 9 bunkách so silou `nez` medzi 10 a 90 %. Veľkosť je
  −6 až −15 b. b. pri 3m, 15m aj 1h.
  - Pri ρ₁ −0,10 je naopak kladný (+3 až +13 b. b.).
  - Je to v súlade s teóriou: kladná závislosť zväčšuje rozptyl priemeru.
- **Správne znenie:** pri |ρ₁| ≤ 0,10 sa rozdiel nepreukázal, ale ani rovnocennosť. Pri ρ₁ ≈ +0,10 treba počítať
  so stratou sily rádovo 6–15 b. b. Ochrana ostáva 0 FP.

## 8. Vplyv širokého optima generátora na stabilitu

1. **Analyticky:** v E3-C (σ 0,30, 5 parametrov) si konfigurácia vzdialená o ½ rozsahu v jednom parametri drží
   76 % výhody, pri ¾ rozsahu 54 %.
   - Medzi konfiguráciami s g ≥ 0,5 je 26 % takých, ktoré by sa voči optimu počítali ako skok.
   - Tento podiel meria vzdialenosť od optima, nie medzi vybranými parametrami dvoch okien. Je len orientačný,
     nie horný ani dolný odhad pravdepodobnosti skoku.
   - Pri σ 0,18 si skok o ½ drží 46 % výhody a medzi g ≥ 0,5 takú konfiguráciu nenájdeme.
   - Široké optimum teda dovoľuje šumu preskočiť ďaleko bez veľkej straty.
2. **Skutočná výhoda vybraných parametrov v oknách WF:**
   - pri zlyhanej stabilite má vybraná konfigurácia medián g 0,71–0,77 (10. percentil 0,44–0,52);
   - pri splnenej 0,84–0,86 (0,65–0,72).
   - Skoky teda nie sú úplne neškodné: okno so skokom stráca v mediáne ≈ 10–15 % výhody.
   - Napriek tomu má A' rovnakú silu ako K8 · diag a 0 FP.
3. **Staršie piloty s inými tvarmi** (iný kód a N, orientačne). Stabilita v produkčnom WF zlyhá pri:
   - plató (širšie) 75–81 %;
   - stabilnom (σ 0,30) 51–62 %;
   - dvojvrchole (σ 0,18) 32–49 %;
   - drifte (σ 0,18) 17 %;
   - nulovom svete 94–97 %.

   Úzke a ihlové optimum k WF vôbec nedošlo.
4. **Odhad vplyvu:**
   - V tých istých pilotoch je pravdepodobnosť skoku na prechod pri užšom optime 0,06–0,20 proti 0,21–0,28 pri
     σ 0,30, teda zhruba ¼ až ⅔.
   - Aj pri q 0,06 a 17 oknách (10 r.) by stabilita zlyhala v ≈ 63 % svetov s výhodou: 1 − 0,94¹⁶.
   - **Pokles sily s L je teda čiastočne artefakt širokého optima, ale nie celý.** Pravidlo „žiadny skok v žiadnom
     prechode“ zlyháva s rastúcim K pri každom tvare.
   - E4 meria tvar optima priamo (56, Q5).

## 9. Opravy výkladu v 54_E3C.md

| miesto v 54 | pôvodne | opravené |
|---|---|---|
| § 1 bod 5, § 7 | 15m pri PF ≥ 1,75, 5m–1h len pri PF 2,00 | 15m pri PF 1,75 len tesne (255 proti ≈ 250/rok); 5m, 10m, 20m–1h len pri PF 2,00; rozhoduje frekvencia, nie TF (§ 5) |
| § 1 bod 6 | závislosť ±0,10 nemení výsledok preukázateľne | rozdiel nepreukázaný, rovnocennosť tiež nie; pri ρ₁ +0,10 bodovo −6 až −15 b. b. (§ 7) |
| § 1 bod 9, § 10 bod 7 | min(EWC, mesačné) stojí len 0,8–2,5 b. b. | to je riedenie celým procesom; pri svetoch, ktoré došli k trezoru, −4 až −12 b. b. (väčšinou −7 až −12, C1 PF 1,75 −3,9, C3 PF 2,00 −6,3), pri scenári E1H −16 až −27 b. b. s intervalmi −6 až −38 (§ 6) |
| § 1 bod 4, § 5.1 | dlhšia história produkciu nezachráni | platí len s povinnou stabilitou; bez nej (A') sila s L rastie na 88–95 % pri 7–10 r. (§ 2) |
