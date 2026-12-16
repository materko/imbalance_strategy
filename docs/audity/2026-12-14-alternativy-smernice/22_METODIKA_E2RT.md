# 22 — Metodika E2-RT: nezávislé doplnenie `regime_trans` (16. 12. 2026)

**Stav:** registrovaná pred behom, schválená v bode 1 pokynu z 16. 12. 2026. Spustí sa až po kontrole A → B → C
a commite tohto dokumentu, kódu (`tester/calibration/e2rt.py`, stage `e2rt` v `cli.py`) a reportu
(`23_e2rt_report.py`).

## 1. Prečo

- V E2 má bunka `regime_trans` T = 1,00 len 242 nulových svetov s 0 FP. Horná hranica 1,51 % je nad limitom 1 %,
  preto je výsledok **orientačný** ([18_E2.md](18_E2.md) § 3).
- Polovicu tej bunky videli dymové behy pred uzamknutím metodiky. Bez nich je to 0/124 a horná hranica 2,93 %
  ([20_DODATOCNE.md](20_DODATOCNE.md) § 1).
- Úloha: rozhodnúť H2a pre `regime_trans` na **nezávislej vzorke** s dostatočným počtom nulových svetov.

## 2. Čo sa nemení (rovnaký generátor a kritériá)

- **Svet, úloha, schémy aj varianty sú z E2** (`0875c5632`): `e2.DegradedWorld` a `e2.run_job` (krok 4, 5,
  WF prod a K8, 9, 8, zložky trezoru, pravda kandidáta), varianty produkcia a K8 · diag. Kód v
  `tester/calibration` je od `0875c5632` bez zmeny, okrem nového súboru `e2rt.py` a stage v `cli.py`.
- **Závislosti mimo `tester/calibration`, ktoré sa od `0875c5632` zmenili** (U5.2, roll-adjust; kontrola A, V1):
  - `tester/register.py`, `robust.py`, `vault.py`, `walkforward.py`, `overfit.py`, `native.py`, `native_hyperopt.py`;
  - `multicharts/emulator.py`, `tradebot/core/ma.py`.
  - `run_job` ich za behu importuje. Syntetický svet MNQ však nemá rolly, takže zmeny nemajú mať účinok. To sa
    overuje testom ekvivalencie, nie predpokladom:
  - **(a) Dymové seedy:** `e2.run_job` na seedoch 4 900 001 – 4 900 003 na kóde `0875c5632` (`git archive`) a na
    registračnom commite. Výstupy musia byť bajtovo zhodné (bez polí času). Kontrola A to na HEAD pred registráciou
    overila.
  - **(b) Už použité seedy E2:** prepočet 3 svetov bunky 73 z plánu E2 (3 473 000, 3 473 001, 3 473 002; už spočítané
    a videné, nič nové neodhalia) na registračnom commite. Výsledok musí sedieť s `e2/runs.jsonl` (kroky, pravda,
    trezor).
  - Pri nezhode sa beh nespustí a vec sa predloží používateľovi.
- **Vstupy:**
  - amplitúda (`calibration.json`), overenie úrovní (`verify.json`) a snapshot `vaults.json` sú kópie z behu E2;
  - pred štartom sa overí ich sha256 proti koncovej meta E2, pri nezhode beh odmietne štart.
- **Klasifikácia a rozhodnutie** sú tie isté funkcie ako v E2. Report ich importuje zo zamrznutého
  [17_e2_report.py](17_e2_report.py) (`decisions`, `cp`, `verdict`, `nested`).
- **Primárna pravda:** PF_B (populačný čistý PF kandidáta kroku 4 v priemere za trezor), ako v H2a pre `regime_trans`.

## 3. Rozsah (pevný)

- **Bunka:** `regime_trans`, T = 1,00. Číslo bunky 73 ako v E2, časť `e2rt`.
- **Svetov: 700**, nie viac a nie menej. Žiadne predĺženie ani skorý koniec podľa priebežného výsledku.
- **Seedy:** 3 580 000 – 3 580 699.
  - Ide o vývojový podrozsah E2, ktorý žiadny beh nepoužil. Pred registráciou som prehľadal `runs.jsonl` všetkých
    stage v `calibration_work` aj dymové súbory v scratchpade: žiadny seed 3 58x xxx.
  - Neprekrýva sa s plánom E2 (3 400 000 – 3 506 169) ani s overením úrovní (3 590 000 – 3 590 039).
  - V bloku 3 0xx xxx – 3 6xx xxx majú svoje podrozsahy aj confirm_alt, e0 a e1. V 3 58x xxx nič nie je.
  - `e2rt.plan()` disjunktnosť s plánom E2, overením úrovní aj dymovým rozsahom kontroluje kódom a pri prekrytí
    odmietne.
- **T 0,95 sa nepočíta.** Citlivosť T 1,00 + 0,95 by miešala pôvodné a nové svety.

**Očakávaný počet relevantných nulových svetov** (PF_B kandidáta ≤ 1,00):
- podiel nulových v E2 je 242/400 = 60,5 % (CP 55,5–65,3 %), bez dymových svetov 124/199 = 62 %;
- pri 700 svetoch je očakávaný počet **≈ 424**;
- P(menej ako 368):
  - pri 60,5 % ≈ 10⁻⁵;
  - pri dolnej hranici 55,5 % ≈ 5,5 %;
  - pri pesimistickom odhade 52 % ≈ 60 %. Odhad 52 % je z dymového behu kontroly B
    ([16_METODIKA_E2.md](16_METODIKA_E2.md) § 5, V-B1). Videl len optimum, nie kandidáta, a išiel na seedoch plánu E2;
- preto 700 namiesto 650. Pri 650 a 60,5 % je riziko nedostatku 2 %, pri 55,5 % až 70 %.

## 4. Rozhodovacie pravidlo (vopred)

n₀ = počet svetov s kandidátom a PF_B ≤ 1,00; k = počet falošných schválení (🟡) medzi nimi; CP 95 % obojstranne.

| podmienka | rozhodnutie pre limit 1 % |
|---|---|
| beh neúplný alebo neizolovaný (trvalá chyba, chýbajúci svet, iný odtlačok kódu alebo vstupov) | **nerozhodnuté** |
| horná hranica CP < 1 % (pri k = 0 to znamená n₀ ≥ 368) | **splnené** |
| dolná hranica CP > 1 % | **preukázane prekročené** |
| inak, aj pri n₀ < 368 s k = 0 | **nerozhodnuté** |

- **Primárne:** produkcia aj K8 · diag, každý variant samostatne (rovnako ako H2a).
- Simultánne tvrdenie 0,05/9 sa uvedie len ako popis (rodina 9 režimov tu nie je).
- Pri n₀ = 0 je výsledok nerozhodnutý.
- **Sila rozhodnutia** (vopred, kontrola A, V3):
  - pri ≈ 424 nulových svetoch dá už k = 1 hornú hranicu ≈ 1,31 % (pod 1 % až od n₀ ≈ 555), teda „nerozhodnuté“;
  - „splnené“ je dosiahnuteľné len pri k = 0;
  - pri skutočnom FP 0,1 % je P(k = 0) ≈ 65 %, pri 0,25 % ≈ 35 %, pri 0,5 % ≈ 12 %;
  - „nerozhodnuté“ teda neznamená prekročenie;
  - „preukázane prekročené“ potrebuje dolnú hranicu nad 1 %, pri n₀ ≈ 424 to je k ≥ 10 (dolná hranica CP pri 9/424 je 0,975 %, pri 10/424 1,14 %).
- **Nezlučuje sa s E2.** Pôvodný výsledok (0/242, orientačné) aj citlivosť (0/124) ostávajú, ako boli. E2-RT sa
  hlási ako samostatný nezávislý výsledok.
- Spojenie s E2 sa **nerobí ani ako sumár**, lebo polovica bunky E2 bola videná pred uzamknutím.
- Ak by E2-RT a E2 viedli k rozporu (napríklad k ≥ 1 v E2-RT), rozhoduje E2-RT a rozpor sa opíše.

**Sekundárne (vopred, nerozhodujú):**
- FP_end (pravda PF_end) pre všetky varianty;
- H2b: otázka A (bez WF proti limitu, to isté pravidlo) a otázka B (D = P(FP | bez WF) − P(FP | s WF), presný CP,
  δ 0,5 b. b.) pre produkciu aj K8 · diag;
- 🟡 na všetkých svetoch bunky;
- medián PF_B kandidáta;
- seedy falošných schválení.

**Kontrola zhody s E2 (nie rozhodnutie):**
- podiel nulových svetov **zo všetkých svetov** (n₀ / 700) proti E2 (242/400) s Newcombovým intervalom rozdielu;
- odchýlka sa hlási, výsledok nemení, lebo generátor je ten istý a odchýlka by znamenala chybu vstupov.

## 5. Izolácia a reprodukovateľnosť

- Izolovaná stage s rovnakými strážami ako E2:
  - pred štartom musí byť `tester/calibration`, táto metodika a oba report skripty commitnuté a čisté;
  - `--limit` je zakázaný;
  - odtlačok kódu a vstupov sa kontroluje pred každým kolom a na konci;
  - pokračovanie je možné len s tým istým odtlačkom.
- Report overí, že sha vstupov v riadkoch sa zhoduje s koncovou meta E2. Pri nezhode je beh neplatný.
- **Beh pobeží v samostatnom worktree** na commite registrácie, 6 procesov, ≈ 15 min. Hub, register ani produkčná
  infraštruktúra sa nepoužijú.
  - `tester/calibration_work/` je v `.gitignore` a v čistom worktree chýba. Premenná `TRADEBOT_CALIBRATION_WORK`
    (`tradebot/core/env.getenv`; holé `CALIBRATION_WORK` kód nečíta) preto ukazuje na hlavný adresár, kde sú vstupy
    E2 a kam sa zapíše `e2rt/`.
  - Príkaz (z worktree):
    `TRADEBOT_CALIBRATION_WORK=/Users/martin/IBS/tester/calibration_work OMP_NUM_THREADS=1 nice /Users/martin/IBS/.venv/bin/python -m tester.calibration run --stage e2rt --jobs 6`
    (`.venv` hlavného repa; worktree vlastné nemá).
- Výsledok bude v `tester/calibration_work/e2rt/` (`runs.jsonl`, meta so začiatkom a koncom), report v
  `23_E2RT_report.md` a `23_E2RT_cells.json`, riadok v [EXPERIMENTY.md](EXPERIMENTY.md).

## 6. Dymové a technické testy

- Od 16. 12. 2026 platí **vyhradený rozsah seedov len pre dymové a technické testy: 4 900 000 – 4 999 999**.
- Rozsah sa nikdy nepoužije vo výskumnom ani potvrdzovacom behu. Nový dymový test nesmie použiť seed z plánu
  ani z iného rozsahu.
- Kontroly A, B a C môžu volať `e2.run_job` alebo `world_of` len na seedoch z tohto rozsahu. Seedy plánu
  3 580 000 – 3 580 699 sa pred behom nesmú spustiť ani čítať.

## 7. Čo E2-RT nerieši

- Iné režimy ani úrovne. Výsledky E2 sa nemenia.
- Produkčné kritériá, trezor, WF, stratégie, chránené dáta ani hub.
- Ani splnený výsledok neznamená schválenie smernice. Pred nasadením platí požiadavka nezávislého overenia na nových
  mechanizmoch generovania (zapečatené seedy 10 000 000+ a nové generátory sa nepoužívajú).
