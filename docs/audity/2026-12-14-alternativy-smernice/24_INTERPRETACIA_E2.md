# 24 — Doplnenie výkladu E2: štyri metriky schválenia, `linear_inside`, pôvod PF 1,55 / 1,28 / 0,93 (16. 12. 2026)

**Stav:**
- **Dodatočná analýza mimo preregistrácie** (bod 2 pokynu zo 16. 12. 2026).
- Len triedenie hotových riadkov E2 (`calibration_work/e2/runs.jsonl`, `0875c5632`), nič sa nepočítalo znova.
- Tabuľky sú v [24_INTERPRETACIA_E2_report.md](24_INTERPRETACIA_E2_report.md), skript
  [24_interpretacia_e2.py](24_interpretacia_e2.py).
- Preregistrované verdikty v [18_E2.md](18_E2.md) sa nemenia. Mení sa len výklad a pomenovanie.

## 1. Štyri metriky, ktoré sa nesmú zamieňať

| | metrika | udalosť | pravda (populačná, kandidát kroku 4) |
|---|---|---|---|
| **M1** | falošné schválenie pri nulovej priemernej výhode v trezore | 🟡 ∧ PF_B ≤ 1,00 | priemer celého B |
| **M2** | schválenie, hoci výhoda na konci trezoru zanikla | 🟡 ∧ PF_last3 ≤ 1,00 | posledné 3 mesiace B |
| **M3** | schválenie so zápornou výhodou po trezore | 🟡 ∧ PF_post < 1,00 (zreteľne: ≤ 0,95) | 12 syntetických mesiacov po B |
| **M4** | stratový realizovaný výsledok po trezore napriek výhode | realizovaný PF po B < 1 ∧ PF_post > 1,00 | 12 mesiacov po B, realizácia proti pravde |

**Dva menovatele, vždy pomenované:**
- **P(🟡 | pravda)** je chybovosť: koľko stratégií s danou pravdou smernica schváli. Na túto metriku sa vzťahuje limit 1 %.
- **Podiel medzi 🟡** je podiel chybných medzi schválenými (analógia FDR). Závisí od toho, koľko výhodných
  stratégií v populácii je, a s limitom 1 % sa neporovnáva.

**Čo bolo v E2 „FP_end“:** 🟡 ∧ PF_post ≤ 1, teda **M3** (s ≤ namiesto <).
- Pri náhlom a lineárnom tvare je výhoda po B konštantná. PF_post je preto zároveň okamžitá populačná výhoda
  v poslednom okamihu B, v E2 sa to volalo „na konci trezoru“.
- M2 meria priemer posledných 3 mesiacov B. Pri lineárnom poklese je mierne nad okamžitou hodnotou (pri T 1,00
  medián 1,024 proti 0,993).
- **Spresnenie výkladu E2:** tvrdenie „limit 1 % na konci trezoru neplatí“ znamená **M3 pri okamžitej výhode po B**,
  nie M1 a nie M2.

## 2. `linear_inside` — presné počty

### Bunka T = 1,00 (primárna bunka H2a, 400 svetov)

| metrika | svetov s pravdou | produkcia | K8 · diag |
|---|---|---|---|
| M1: P(🟡 \| PF_B ≤ 1) | **0** | — | — |
| M2: P(🟡 \| PF_last3 ≤ 1) | 10 | 0/10 (0–30,9 %) | 0/10 (0–30,9 %) |
| **M3: P(🟡 \| PF_post < 1)** = preregistrovaný FP_end | **400** | **22/400 = 5,50 % (3,48–8,21)** | **68/400 = 17,00 % (13,45–21,05)** |
| M3b: P(🟡 \| PF_post ≤ 0,95) | 0 | — | — |
| M4 | 0 svetov s PF_post > 1 | — | — |

Ako to čítať:
- **Pri T = 1,00 nemá žiadny kandidát nulovú priemernú výhodu v trezore.** PF_B má medián 1,30, takže M1 tu
  nedáva zmysel a falošné schválenie v zmysle M1 nenastalo.
- Ani priemer posledných 3 mesiacov B (medián 1,024) nie je väčšinou nulový. M2 má len 10 svetov a 0 schválení.
- **Všetkých 400 kandidátov má po B výhodu tesne pod nulou** (PF_post medián 0,993, žiadny ≤ 0,95). Schválenie
  v 5,5 % (produkcia) a 17 % (K8 · diag) je teda **schválenie stratégie, ktorej výhoda práve zanikla**. Výrazne
  zápornú výhodu tieto stratégie nemajú.
- **Párový rozdiel produkcia − K8 · diag** na tých istých 400 svetoch:
  - iba produkcia 4, iba K8 50, oba 18;
  - **D = −11,50 b. b. (−15,13 až −8,18)**, K8 · diag schvaľuje zaniknutú výhodu preukázane častejšie;
  - pri T 1,50 (sila, bez poklesu) je ten istý rozdiel −23,0 b. b. (−29,3 až −16,4). K8 · diag schvaľuje všeobecne
    častejšie a pri ochrane neskorej straty to stojí 11,5 b. b.

### Všetky úrovne T spolu (3 000 svetov; súbor z 18_E2.md § 6)

| metrika | svetov s pravdou | P(🟡 \| pravda) prod | P(🟡 \| pravda) K8 | podiel medzi 🟡 prod (338) | podiel medzi 🟡 K8 (693) |
|---|---|---|---|---|---|
| M1 (PF_B ≤ 1) | 0 | — | — | 0 % | 0 % |
| M2 (PF_last3 ≤ 1) | 1 211 | 5,86 % (4,61–7,34) | 10,98 % (9,28–12,88) | 21,0 % (16,8–25,7) | 19,2 % (16,3–22,3) |
| M3 (PF_post < 1) | 1 603 | 5,80 % (4,71–7,06) | 12,54 % (10,96–14,26) | 27,5 % (22,8–32,6) | **29,0 % (25,6–32,5)** |
| M3b (PF_post ≤ 0,95) | 1 199 | 5,92 % (4,65–7,41) | 11,09 % (9,37–13,01) | 21,0 % (16,8–25,7) | 19,2 % (16,3–22,3) |
| M4 (real. po B < 1 \| PF_post > 1) | 1 397 všetkých | 17,3 % všetkých | 12,7 % (31/245) | | 13,8 % (68/492) |

- „201 z 693“ v [18_E2.md](18_E2.md) § 6 je **podiel medzi schválenými** (M3, K8 · diag, 29 %), cez všetky T.
  **Nie je to chybovosť.** Závisí od toho, že E2 má veľa buniek pod 1,00 (4 zo 11 úrovní, s dvojnásobným počtom
  svetov).
- Zreteľne zápornú výhodu po B (M3b) majú len svety T ≤ 0,95. Medzi schválenými K8 · diag ich je 19 %.
- Párovo cez všetky T (1 603 svetov s PF_post ≤ 1): iba produkcia 10, iba K8 118, oba 83; **D = −6,74 b. b.
  (−8,14 až −5,43)**.
- **M4 nie je zlyhanie smernice.** 12 realizovaných mesiacov je krátka vzorka. Aj pri populačnej výhode po B
  (T 1,05–1,40) skončí realizovane v strate 17 % všetkých svetov a 13,8 % schválených K8 · diag. Pri T 1,05 je to
  25/50 schválených, pri T 1,30 5/74. Schválenie podiel stratových rokov s výhodou mierne znižuje, ale neodstráni.

## 3. Čo sú PF 1,55 / 1,28 / 0,93

- **Sú to realizované, nie populačné hodnoty.**
  - Súbor: `linear_inside`, všetky T, 🟡 K8 · diag a PF_post ≤ 1 (201 svetov).
  - Pre každý svet sa vzal PF skutočne vygenerovaných obchodov kandidáta v období. Trezor B MNQ trvá 35 mesiacov
    (10/2022–9/2025): B1 je prvá polovica (17,5 mesiaca), B2 druhá polovica, po B je 12 syntetických mesiacov.
    PF_last3 sú posledné 3 mesiace B.
  - Cez svety sa agregovali **mediánom**.
- **Výber skresľuje realizované hodnoty v trezore nahor:**

| súbor | obdobie | realizovaný medián (q25–q75) | populačný medián | populačný zlúčený | realizovaný − populačný (medián) |
|---|---|---|---|---|---|
| **🟡 K8 · diag** (201) | B1 | **1,547** (1,468–1,642) | 1,439 | 1,430 | **+0,123** |
| | B2 | **1,280** (1,206–1,355) | 1,161 | 1,158 | **+0,118** |
| | po B | **0,929** (0,854–1,039) | 0,950 | 0,932 | +0,004 |
| ❌ K8 · diag (1 402, kontrola) | B1 | 1,372 | 1,407 | 1,391 | −0,020 |
| | B2 | 1,117 | 1,136 | 1,131 | −0,019 |
| | po B | 0,907 | 0,920 | 0,914 | −0,004 |

- Schválené stratégie prešli trezorom preto, že ich **realizovaný** výsledok v B bol dobrý. Ich realizovaný PF
  v B1 aj B2 je o ≈ 0,12 nad populačným (víťazova kliatba). Zamietnuté sú naopak mierne pod ním.
- **Obdobie po B sa na výber nepoužilo.** Realizovaný PF tam sedí s populačným (+0,004).
- **Správny výklad:** populačná výhoda schválených klesá z 1,44 (B1) na 1,16 (B2) a na 0,95 po B. Realizovane
  vyzerajú v trezore lepšie (1,55 / 1,28), lebo boli vybrané podľa výsledku v trezore.
  - Pokles medzi B1 a B2 je **skutočný** (populačne −0,28, realizovane −0,27).
  - Úroveň realizovaných čísel v trezore je **nadhodnotená**.
- Tvrdenie z prvého zhrnutia „zarobia na začiatku trezoru PF 1,55“ platí len realizovane a len pre vybrané. Opravené
  v [18_E2.md](18_E2.md) § 6.

## 4. Tvrdenie o kroku 4

- Preregistrovaná H2e: **variant bez zamietacej podmienky kroku 4 sa v E2 nelíšil od produkcie** v ochrane ani
  v sile, D = 0 vo všetkých 9 režimoch a 11 úrovniach.
- **Platnosť je obmedzená:**
  - na tu simulované svety (binárna rodina RR 1,5, MNQ, 1 000 obchodov na L, 9 režimov degradácie, 7 scenárov AC);
  - na samotnú **zamietaciu podmienku** kroku 4. Výber kandidáta krokom 4 ostáva vo všetkých variantoch.
- Krok 4 tu nič nezamietol, lebo krok 4 prejde 99,5 % svetov a kroky 5–6 zamietnu všetko, čo by zamietol on. Pri iných
  rodinách výsledkov, nižšej frekvencii alebo inom rozpočte hľadania to platiť nemusí.
- **Krok 4 sa neodstraňuje** a odporúčanie na jeho zmenu sa nedáva. Overiť by sa dal v E3 (iné N a frekvencie)
  a na nových mechanizmoch generovania.

## 5. Dôsledok pre ďalší výskum

- Problém neskorej degradácie je problém **M3**: stratégia s kladným priemerom v B a nulovou až zápornou výhodou po B.
  Rieši ho navrhovaný **E5** (detekcia degradácie), nie zmena prahov trezoru.
- E5 musí rátať so skreslením výberom: realizované hodnoty v trezore sú pri schválených nadhodnotené. Kritérium
  degradácie sa preto musí kalibrovať na úplnej populácii svetov, nie na schválených.
