# 55 — Návrh: samostatná validácia stratégií s 200–500 obchodmi (NÁVRH, 19. 12. 2026)

**Stav:**
- Návrh podľa požiadavky 6 schválenia z 18. 12. 2026. **Nespúšťa sa** a nič sa neregistruje.
- Produkčné prahy sa neznižujú, produkcia, trezory ani stratégie sa nemenia.
- Pred spustením treba:
  - schválenie;
  - podrobnú metodiku, kód a analytický skript commitnuté pred behom;
  - kontrolu A → B → C;
  - oddelené seedy a dymový beh.

## 1. Prečo (E3-C, [54](54_E3C.md))

- Pri skutočných 200–500 obchodoch v trezore schváli produkcia:
  - PF 1,50: 0,5–8,6 %;
  - PF 1,75: 6,5–35 %;
  - PF 2,00: 17–49 %.
- Pri ≤ 75 obchodoch za rok a L 3,4 r. je sila ≤ 19 %. Pri ≤ 50 za rok je 0 % aj s výnimkou § 16.
- Ochrana je pritom so zásobou: 0 FP vo všetkých bunkách.
- Dlhšia história pri produkčnom WF nepomáha. Stabilita parametrov pri viacerých oknách silu znižuje (54 § 5.1).
- Súčasné požiadavky sú teda pre stratégie 2h–4h a pre 200–500 obchodov **prakticky nedosiahnuteľné**. Výsledok býva
  „nedostatok dát“ alebo „nerozhodnuté“, nie preukázaná absencia.

## 2. Otázka

Existuje validačná cesta, ktorá pri 200–500 obchodoch v trezore:
- drží falošné schválenia **< 1 % v každej vopred určenej bunke** (nie len v priemere);
- má vyššiu silu ako produkcia na tých istých svetoch (párovo);
- nepoužíva nižšie prahy produkcie, ale **viac nezávislých dôkazov**?

## 3. Kandidátske cesty (každá ako samostatný proces, párovo proti produkcii)

| kód | cesta | myšlienka | čo treba v kóde |
|---|---|---|---|
| V1 | **predĺžený trezor dopredu** (paper / forward) | po trezore B ďalšie obdobie bez zmeny parametrov, sekvenčný test (SPRT alebo kombinácia t trezoru a forward t s pevnou váhou), kým sa nerozhodne | generátor už má horizonty za L do 10 r. (E3-C) |
| V2 | **príbuzné trhy (8c rozšírené)** | ten istý kód a parametre na 1–2 príbuzných trhoch (NAS100 ↔ MNQ, US500 ↔ ES), dôkaz spojený s korekciou na koreláciu PnL | svet s koreláciou trhov (kopula E1R) |
| V3 | **história pred L** | ak má trh dlhšiu históriu (ES, MGC od 2010), dodatočný „trezor pred L“ s produkčným t a t_req, ako druhá nezávislá vzorka | syntetický trh s obdobím pred L |
| V4 | **pevné parametre bez optimalizácie** | stratégia s vopred určenými parametrami (bez kroku 4 a WF, k_eff = 1 pre túto hypotézu) a len trezor | proces bez hľadania; t_req pri k_eff z registra |
| V5 | **WF bez stability, s pevným K a dnom obchodov na okno** | K8 · diag s dnom 20 obchodov v OOS okne a s E5 diagnostikou | existuje (K8 · diag) |

Kombinácie (napríklad V4 + V1) len vopred vymenované, najviac 3.

## 4. Svety a rozsah (návrh)

- **Svet:** E3-C (ProfileWorld). Profily 1h a 4h, binárna aj GARCH, závislosť `nez` a `ac_stredna`.
- **N v trezore:** 200 / 300 / 500, cez frekvenciu 50 / 75 / 100 / 150 za rok a L 3,4 r.
- **PF optima:** 1,00 / 1,50 / 1,75 / 2,00.
- **Nulové bunky:** **≥ 400 svetov na bunku**, aby horná CP pri 0 FP bola < 1 %. Výkonové bunky 150 svetov.
- **Odhad:** ≈ 24 buniek × (400 + 3 × 150) ≈ 20 000 svetov. Pri cene E3-C (0,75 s na úlohu pri 7 procesoch) ≈ 4–6 h.
- **Seedy:** nový výskumný rozsah, napríklad 5 300 000 – 5 499 999. Zaregistruje sa až po schválení metodiky.
  Dymové 4 980 000 – 4 989 999. 10 000 000+ ostáva zapečatené.

## 5. Rozhodovacie pravidlá (návrh)

- **Ochrana:** cesta je prípustná, len ak má v každej nulovej bunke hornú CP < 1 %.
  - Bunka s menšou vzorkou je „nerozhodnutá“ a cestu nepustí.
  - Skupina nesmie skryť bunku nad 2 %.
- **Sila:** párovo proti produkcii (McNemar, Bonferroni cez cesty a bunky). Prínos sa hlási po bunkách N × PF × profil.
- **Štyri stavy výsledku** ako E3-C. Cesta nesmie zvýšiť podiel „preukázanej absencie“ vo svetoch s výhodou.
- **PF pred aj po nákladoch.** Rozhoduje čistý PF.
- **Výber víťaza** na výberovej sade a potvrdenie na samostatnej potvrdzovacej sade (ako E5).
- Kandidát by aj tak smel ísť do V3 až po nezávislom overení na nových mechanizmoch (10 000 000+).

## 6. Riziká a obmedzenia

- **V1** potrebuje čas naživo (paper). Výsledok je skôr „kedy rozhodnúť“ ako „rozhodni hneď“.
- **V2** je citlivá na koreláciu medzi trhmi. Pri vysokej korelácii (NAS100 ↔ MNQ) prináša málo nezávislej informácie.
- **V3** platí len pre trhy s históriou pred L. Režimy reálnej histórie syntetický svet nenesie.
- **V4** je čestná len vtedy, keď sa parametre naozaj neladili. Treba procesnú kontrolu registra (hash kódu pred
  prvým behom).
