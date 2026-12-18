# 56 — Metodika E4: optimizmus výberu parametrov a korekcia odhadu PF (NÁVRH na schválenie, 19. 12. 2026)

**Stav:**
- Metodika podľa výstupu 4 schválenia z 18. 12. 2026. Nadväzuje na návrh [33_NAVRH_E4.md](33_NAVRH_E4.md),
  aktualizovaný o E3, E5 a E3-C.
- **Nespúšťa sa.** Pred behom treba:
  - schválenie;
  - kód a analytický skript;
  - kontrolu A → B → C;
  - registráciu commitom;
  - dymový beh.
- Produkčné prahy, WF, trezor, stratégie, register ani hub sa nemenia. **E4 nemení prahy schválenia.** Dáva len odhad
  výkonnosti a rizika schválených.

## 1. Otázky a hypotézy (vopred)

- **Q1 — optimizmus:** o koľko je realizovaný PF kandidáta vyšší ako populačný.
  - Meria sa na L, vo WF OOS a v trezore B, osobitne pre všetkých kandidátov a pre schválených.
  - Hypotéza H1: na L ≥ 0,05 PF pri N ≤ 1 000. E2 a E3 dali ≈ 0,1.
- **Q2 — strata výberom:** populačný PF optima mínus populačný PF kandidáta, po bunkách.
  Porovnáva sa aj s plató výberom kroku 5.
- **Q3 — korekcie:** ktorá z K1–K5 (§ 3) odhadne populačný PF schváleného kandidáta s:
  - |skreslením| ≤ 0,02 PF;
  - pokrytím 90 % intervalu 85–95 % v **každej** bunke.
- **Q4 — dopad:**
  - podiel schválených s populačným čistým PF < 1,10;
  - zmena rizika na obchod z Monte Carla trezoru pri realizovanom proti korigovanému PF;
  - čo by to znamenalo pre `riskDollar`. Len popis, nič sa nemení.

## 2. Svety a rozsah

- **Svety:** ProfileWorld E3-C (`tester/calibration/e3c.py`) bez zmeny generátora.
  - Profily rýchly (3m) a hodinový (1h), závislosť `nez`.
  - Rodiny binárna a GARCH, MNQ.
- **Tvar výhody:** `stable` (široké optimum), `plateau` a `twopeak` zo sveta E2.
- **PF optima:** 1,00 (len kontrola), 1,30 / 1,50 / 1,75.
- **N na L:** 500 / 1 000 / 2 000, cez frekvenciu profilu.
- **Hľadanie:** produkčný rozpočet a 4× rozpočet, priestor 2 a 4 parametre.

  Plná mriežka sa nespúšťa. Na kontrolu sa vyberie 6 buniek a tie sa vyhodnotia samostatne.
- **Počet svetov na bunku:**
  - 200 pre Q1 a Q2;
  - pre Q3 a Q4 sa počítajú len schválení, takže pri PF ≥ 1,50 je to ≥ 60 schválených na bunku.
- **Bootstrap hľadania (K5):** 20 svetov na bunku × 50 replikácií, len v bunkách N 1 000.
- **Odhad:** ≈ 3 × 2 × 4 × 3 = 72 buniek × 200 ≈ 14 400 svetov + 6 kontrolných buniek + bootstrap ≈ 5 h pri 7 procesoch.
  Ak by to bolo nad 8 h, ozvem sa pred behom.
- **Seedy:** rezervovaný blok **4 700 000 – 4 899 999** (register `e4`).
  - Výberová sada 4 700 000 – 4 799 999, potvrdzovacia 4 800 000 – 4 899 999 (otvorí sa až po commite výberu korekcie).
  - Dymové 4 990 000 – 4 999 999.
  - Párovanie: tie isté svety pre rozpočty a korekcie (common random numbers).

## 3. Korekcie (kandidáti, vopred vymenovaní)

| kód | korekcia | vstup dostupný pri rozhodnutí |
|---|---|---|
| K1 | deflácia podľa počtu pokusov (haircut Sharpe / DSR, ako INFO v smernici) | počet epoch a k_eff |
| K2 | zmrštenie k susedom v mriežke (empirický Bayes / James–Stein na plató kroku 5) | PF susedných konfigurácií na L |
| K3 | odhad z WF OOS (vážený priemer OOS kúskov) | WF OOS |
| K4 | podmienený odhad z trezoru so zohľadnením výberu trezorom (orezané normálne rozdelenie pri t ≥ t_req) | t, N, t_req trezoru |
| K5 | bootstrap celého hľadania na L (re-optimalizácia na bootstrapových vzorkách po dňoch) | L |

Kombinácie K3 + K4 a K2 + K4 sú vopred povolené. Spolu je to 7 kandidátov.

## 4. Metriky a rozhodovacie pravidlá

- **Optimizmus a strata výberom:** medián a priemer s bootstrap 95 % intervalmi po bunkách. Hlásia sa pred aj po
  nákladoch.
- **Presnosť korekcie:**
  - skreslenie, RMSE a pokrytie 90 % intervalu v každej bunke;
  - Clopper–Pearson interval pokrytia;
  - bunka s < 60 schválenými je „nerozhodnutá“.
- **Výber korekcie (výberová sada):**
  - prípustná je korekcia, ktorá v každej bunke splní skreslenie a pokrytie;
  - spomedzi prípustných vyhrá najnižšie priemerné RMSE.
- **Potvrdenie (potvrdzovacia sada):**
  - víťaz bez zmeny musí podmienky splniť znova v každej bunke;
  - inak „nepotvrdené“ a žiadna korekcia sa neodporúča.
- **Ochrana:** E4 nič neschvaľuje. FP na PF 1,00 sa len reportuje ako kontrola zhody s E3-C (0 FP očakávané).
- **Závery** idú len do návrhu V3: odhad výkonnosti a rizika. Prahy schválenia sa nemenia.

## 5. Izolácia a reprodukovateľnosť

- **Izolácia behu:** stage `e4` a `e4c` v izolovanom worktree, snapshot vstupov so sha, odtlačok kódu v každom riadku.
- **Zamrazený report:** analytický skript `57_e4_report.py` sa commitne pred behom. Report odmietne riadky iného kódu
  alebo zmenený skript.
- **Seedy:** predštartová kontrola registra seedov. Prekrytie s inými fázami, okrem vopred určeného párovania, beh
  zastaví.

## 6. Väzby a čo sa nemeria

- **Väzby:**
  - po E3-C (profily, N);
  - nezávislé od validácie 200–500 ([55](55_NAVRH_VALIDACIA_200_500.md)), ale jej výsledok zlepší odhad pri malom N.
- **Nemeria sa:**
  - výber naprieč hypotézami registra (viac hypotéz toho istého autora): to je rodina E1R;
  - reálny tvar optima stratégií (54 § 8): E4 použije tri tvary sveta ako citlivosť.
