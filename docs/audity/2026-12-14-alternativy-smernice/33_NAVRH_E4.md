# 33 — Návrh E4: strata výhody výberom parametrov (NÁVRH, 16. 12. 2026)

**Stav:**
- Len metodický návrh podľa bodu 7 pokynu zo 16. 12. 2026. **Nespúšťa sa.**
- Pred spustením treba schválenie, commitnutú metodiku, oddelené seedy a kontrolu A → B → C.
- Produkčná smernica, WF, trezor ani stratégie sa nemenia.

## 1. Prečo

- E2 ([18](18_E2.md) § 5): optimum sveta má PF 1,50, kandidát vybraný hľadaním na L má populačne 1,41–1,42
  a realizovane na L 1,52–1,54. **Výber parametrov nadhodnocuje PF o ≈ 0,1** a vyberá konfiguráciu horšiu ako
  optimum.
- Výklad E2 ([24](24_INTERPRETACIA_E2.md) § 3): aj **výber trezorom** nadhodnocuje realizovaný PF schválených v B
  o ≈ 0,12.
- Prakticky ide o tri veci:
  - prvé očakávanie výkonnosti stratégie po schválení je príliš optimistické;
  - riziko na obchod (Monte Carlo z trezoru) je podhodnotené;
  - nastavenia blízko hrany výhody prejdú len vďaka šťastiu výberu.

## 2. Otázky

1. **Veľkosť optimizmu** realizovaného PF na L, vo WF a v B podľa:
   - N a PF optima;
   - veľkosti priestoru hľadania (počet parametrov, rozpočet Optuna);
   - tvaru výhody (ostré optimum, plató, dva vrcholy — existujúce scenáre `stable`, `plateau`, `twopeak` sveta).
2. **Strata výhody výberom:** populačný PF kandidáta proti optimu, a pri plató výbere (krok 5) proti bodovému
   optimu.
3. **Korekcie a ich presnosť** (odhad populačného PF kandidáta z informácií dostupných pri rozhodnutí):
   - deflácia podľa počtu pokusov (Deflated Sharpe / haircut, už ako INFO v smernici);
   - zmrštenie k priemeru susedov v mriežke (empirický Bayes, James–Stein na plató);
   - odhad z WF OOS (priemer OOS kúskov) a z trezoru so zohľadnením výberu trezorom (podmienený odhad, napríklad
     orezané normálne rozdelenie);
   - bootstrap celého hľadania (re-optimalizácia na bootstrapových vzorkách L).
4. **Dopad na rozhodnutia:**
   - koľko schválených má populačný PF pod 1,10;
   - ako by sa zmenilo riziko na obchod z Monte Carla, keby sa namiesto realizovaného PF použil korigovaný.

## 3. Svety a rozsah (existujúce mechanizmy)

- Svet E2 bez degradácie (binárna RR 1,5 a citlivostne t3, GARCH), scenáre `stable`, `plateau`, `twopeak` sveta.
- Optimum PF: 1,20 / 1,30 / 1,50; N na L: 300 / 1 000 / 3 000 (z E3).
- Rozpočet hľadania: produkčný a 4×; počet parametrov mriežky 2 a 4.
- ≈ 54 buniek × 200 svetov ≈ 11 000 svetov, ≈ 20 h CPU, ≈ 4 h pri 6 procesoch.
  - Bootstrap hľadania je drahý: len 20 svetov na bunku × 50 replikácií.
- **Seedy:** nový podrozsah 4 700 000 – 4 899 999 (oprava 16. 12. 2026; E3 4 300 000 – 4 499 999, E5 4 500 000 –
  4 699 999, dymové 4 900 000+).

## 4. Metriky a pravidlá (návrh)

- **Optimizmus** = realizovaný − populačný PF kandidáta (L, WF, B), medián a priemer s intervalmi; po bunkách.
- **Strata výberom** = populačný PF optima − populačný PF kandidáta.
- **Presnosť korekcie:** skreslenie a RMSE odhadu populačného PF kandidáta, pokrytie 90 % intervalov.
  - Korekcia je vhodná, ak má skreslenie |≤ 0,02| PF a pokrytie 85–95 % vo všetkých bunkách.
- **Dopad:**
  - podiel schválených s populačným PF < 1,10;
  - rozdiel rizika na obchod z Monte Carla pri realizovanom a korigovanom PF.
- Výber korekcie z ≈ 4 kandidátov sa robí na overovacej sade a potvrdí na samostatnej (ako E5 § 7).

## 5. Väzby

- **Po E3:** N a frekvencie.
- **Súvisí s E5:** obe riešia, čo schválená stratégia naozaj má.
  - E5 rieši zmenu v čase.
  - E4 rieši šťastie výberu pri stálej výhode.
- Výsledok E4 môže zmeniť odhad výkonnosti a rizika. Prahy schválenia nemení.
