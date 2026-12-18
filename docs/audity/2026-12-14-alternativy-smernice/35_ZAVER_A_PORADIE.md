# 35 — Finálne vyhodnotenie (E2, E2-RT, E1H, E1R) a metodiky E3, E4, E5 na schválenie (16. 12. 2026)

**Stav:**
- Výsledky schválených experimentov podľa pokynu zo 16. 12. 2026 a návrh ďalšieho poradia.
- **Nič ďalšie sa nespúšťa.** Produkčné pravidlá, WF, trezor, stratégie, chránené dáta ani infraštruktúra sa
  nezmenili.
- Každý experiment mal:
  - vopred commitnutú metodiku a kontrolu A → B → C novými agentmi;
  - oddelené seedy a izolovaný worktree;
  - dymové testy len v rozsahu 4 900 000 – 4 999 999.

## 1. Čo je hotové

| experiment | výsledok | dokument |
|---|---|---|
| **E2** (ukončená fáza) | ochrana < 1 % pri ranej strate výhody; pri neskorej strate schválenie zaniknutej výhody (M3) 5,5 % produkcia / 17 % K8 · diag; WF chráni len pri neskorej strate; krok 4 bez účinku v testovaných scenároch | [18](18_E2.md), [24](24_INTERPRETACIA_E2.md) |
| **E2-RT** (`regime_trans` na nových seedoch) | 0 / 430 nulových svetov, horná 0,85 % → **limit 1 % splnený** | [23](23_E2RT.md) |
| **diagnostika L** | 12 rôznych radov s kladnou ρ₁ (11 po deduplikácii z 675); 4h nevie autokoreláciu zistiť | [25](25_L_DEDUP.md) |
| **E1H** (odolné t) | žiadna štatistika nedrží vo všetkých rodinách; produkcia v realistických rodinách v tolerancii okrem spoločného stavu dňa pri N 3 000 (0,0135 % proti nominálu 0,0082 %); liberálna pri silnej kladnej závislosti (0,025–0,82 % na hypotézu); najodolnejšie min(EWC, mesačné) s t-referenciou za −16,5 b. b. sily | [28](28_E1H.md) |
| **E1R** (rodina hypotéz) | produkcia FWER 0,24–0,90 % pri hladine 2,5 %; k_eff platné; započítanie otvorení nevyhnutné pri raste registra; pri liberálnom t nedrží žiadna korekcia; globálne cez 5 trhov union bound ≤ 1,75 % | [31](31_E1R.md) |

## 2. Celkový obraz smernice V2 (vývojové, platí pre simulované mechanizmy)

1. **Falošné schválenie stratégie bez výhody** je pri presnom alebo konzervatívnom t pod kontrolou, na úrovni jednej
   hypotézy aj celej rodiny trezoru. Rezerva je veľká. Nesie ju trezor a pripočítanie otvorení k k_eff.
2. **Dve slabé miesta:**
   - **neskorá degradácia výhody** (M3): trezor meria priemer, ktorý je ešte kladný. Rieši ju E5;
   - **silná kladná sériová závislosť** výsledkov: t jednotlivej hypotézy je liberálne a korekcia rodiny to nenapraví.
     V reálnych hypotézach na L je takýto rad zriedkavý (n_eff / n p5 0,68), ale na 4h ho L nevie vylúčiť.
3. **Sila je nízka** (E1, E2, E1R): pri strednom N a PF 1,42 schváli produkcia ≈ 24–27 % výhodných stratégií.
   Rozhoduje N, nie korekcia (E3).
4. **Kandidáti, ktorí sa zatiaľ neschvaľujú** a pred akýmkoľvek použitím potrebujú nezávislé overenie na nových
   mechanizmoch generovania (seedy 10 000 000+):
   - K8 · diag (sila +24 b. b., horšia ochrana pri neskorej strate);
   - min(EWC, mesačné) s t-referenciou (odolnejšie t, −16,5 b. b. sily pri strednom N);
   - online korekcia LORD++ alebo SAFFRON pre postupné otváranie.

## 3. Metodiky na schválenie

| experiment | dokument | stav | odhad |
|---|---|---|---|
| **E3-A + E3-B** (sila a ochrana podľa N, PF, dĺžky histórie a frekvencie) | [21_METODIKA_E3.md](21_METODIKA_E3.md) | návrh aktualizovaný po E2-RT, E1H, E1R a diagnostike L; zachované všetky TF 2m–4h a nízkofrekvenčné stratégie | ≈ 6–7 h |
| **E3-C** (držanie, overnight, n_eff, závislosť vrátane zápornej; profily TF) | to isté, § 2 | potrebuje rozšírenie generátora s vlastnými testami; meria aj min(EWC, mesačné) párovo | ≈ 7 h + vývoj |
| **E5** (detekcia degradácie výhody) | [32_NAVRH_E5.md](32_NAVRH_E5.md) | návrh; 11 kandidátskych filtrov, kalibrácia na falošný poplach, tri sady seedov proti preučeniu výberu | ≈ 11 h |
| **E4** (strata výhody výberom parametrov) | [33_NAVRH_E4.md](33_NAVRH_E4.md) | návrh; optimizmus ≈ 0,1 PF, korekcie odhadu | ≈ 4 h |
| E1R-X (konzistentná medzitrhová závislosť) | [31](31_E1R.md) § 4.3 | len návrh, nízka priorita (union bound už dáva hornú hranicu) | ≈ 15 min |

Každá metodika pred behom prejde podrobným dopracovaním (presné hypotézy, rozhodovacie pravidlá, operačná
charakteristika, kód a report), kontrolou A → B → C a commitom.

## 4. Odporúčané poradie

1. **E3-A + E3-B.** Dáva N a frekvencie, na ktorých stoja E5 a E4. Bez nových mechanizmov, beží cez noc.
2. **E5.** Neskorá degradácia je hlavný otvorený problém pred finalizáciou smernice (pokyn). N a frekvencie berie
   z E3, HAC pravidlo z E1H.
3. **E3-C.** Po rozšírení generátora. Doplní závislosť po TF (aj zápornú) a overí min(EWC, mesačné) pri realistických
   profiloch.
4. **E4.** Spresní odhad výkonnosti a rizika schválených. Prahy nemení.
5. **E1R-X**, len ak bude treba presnejšie globálne FWER ako union bound.
6. **Finálne porovnanie variantov WF** (doplnené 18. 12. 2026 podľa schválenia zo 17. 12., bod 8; nespúšťa sa):
   tvrdá proti diagnostickej stabilite, K4 proti K8, produkčné, alternatívne a diagnostické WFE, každý variant aj
   s filtrom vybraným v E5. Plán v [41](41_METODIKA_E5.md) § 11, výsledok len do návrhu finálnej kandidátskej
   smernice V3.
7. **Nezávislé overenie** akejkoľvek navrhovanej zmeny na nových mechanizmoch generovania (seedy 10 000 000+), až
   keď sa niektorý kandidát rozhodne navrhnúť.

## 5. Čo sa nemení

- Produkčné t, korekcia trezoru, k_eff, WF, krok 4, trezor, stratégie, register, hub, chránené dáta.
- Pôvodné výsledky E2 ostávajú zachované. E2-RT a dodatočné analýzy sú zapísané oddelene.
