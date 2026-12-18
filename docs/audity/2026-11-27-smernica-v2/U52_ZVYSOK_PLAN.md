# Zvyšné úlohy po U5.2 (implementačný plán, 16. 12. 2026)

- Zdroj: kontroly A a C bodu 6 a meranie bodu 5 ([U52_BOD6_PLAN.md](U52_BOD6_PLAN.md),
  [2026-12-15-roll-adjust-proti-skip-roll.md](../../merania/2026-12-15-roll-adjust-proti-skip-roll.md)).
- Poradie je podľa rizika: najprv chyby, ktoré kazia stav alebo čísla, potom zosúladenie režimov, nakoniec testy.
- Každá úloha ide cez kontrolu A → B → C a má vlastný commit.
- Body označené **Rozhodnutie** čakajú na používateľa; bez neho sa robí len meranie.

## 1. Súbeh zápisu `tester/agent_state.json` (chyba, vysoká)

Stav:
- `tester/hub/config.py:191` `save_state` píše cez pevný dočasný súbor `agent_state.tmp`. Dva procesy si ho prepíšu
  a `os.replace` na Windows padá s WinError 32.
- `tester/webapp/cli/remote.py:109-112` robí načítanie, zmenu a zápis bez zámku. Paralelné CLI stratia záznamy `sent`.
- `tester/hub/agent.py:916` `_save` zapíše celý stav z pamäte agenta a prepíše záznamy, ktoré medzitým pridalo CLI.
- Výsledok 15. 12.: `tester/agent_state.json.corrupt-20261215-220941`.

Kroky:
1. `save_state` zapíše cez `tradebot.core.atomic.write_json_atomic`. Pred tým over, že `atomic_path` dáva
   jedinečné meno dočasného súboru a pri WinError 32 opakuje `os.replace`; ak nie, doplň to tam.
2. `remote.py`: načítanie, zmena a zápis pod `atomic.file_lock(AGENT_STATE)`.
3. `agent._save`: pod tým istým `file_lock` načítaj stav z disku a doplň do pamäte záznamy `sent`, ktoré agent
   nepozná (pridalo ich CLI); potom zapíš. `computing` a `undelivered` patria len agentovi.
4. Test: 2 procesy (`multiprocessing`) pridajú po 50 záznamov `sent` → 100 záznamov, súbor `.corrupt-*` nevznikne.
5. Test: agent zapíše stav po zápise CLI a záznam CLI ostane.
6. **Rozhodnuté 16. 12. 2026:** súbor `.corrupt-20261215-220941` sa zmaže po oprave, keď testy krokov 4 a 5 prejdú.

## 2. Lookahead (krok 1) a C# parita aj v `on`

Stav:
- `tester/lookahead.py:94` `cut_test` volá `emulate` bez `roll_adjust`, teda `off`.
- `tester/compare/csharp_parity.py` a `legacy_gate.run_step1` tiež len `off`.
- Krok 1 tak neoveruje cestu, ktorou dnes beží každý beh: `RollJumps`, seed cez `scale_to`, `roll_cancelled`.

Kroky:
1. `cut_test(..., roll_adjust=…)` a `lookahead` CLI `--roll-adjust` (predvolene režim hypotézy cez
   `register.roll_adjust_for`, bez hypotézy `on`).
2. Utnutie na bare rollu pridaj medzi povinné body rezu (`signal_cuts` + bary rollov v okne): utnutý beh musí dať
   na bare rollu ten istý výstup ako plný.
3. `csharp_parity` dostane `--roll-adjust` a pošle ho Python aj C# strane (`NativeRunner(roll_adjust=…)`).
4. `legacy_gate.run_step1` odovzdá režim hypotézy (`roll_adjust_for(..., key=, pair=)`).
5. Testy: rez na bare rollu pre jednu stratégiu s C# portom (`tksnet`) a jednu len v Pythone (`gap`) na MNQ okne
   s rollom; parita `on` pre `tks`/`tksnet`.

Hotové 16. 12. 2026 (`tester/tests/test_step1_roll.py`):
- CLI `lookahead` a `csharp_parity` majú `--roll-adjust` s predvolením `on`. Knižničné funkcie majú predvolené `off`
  ako `emulate`.
- `run_step1` berie režim hypotézy z registra `root`. Automat (`smernica.pipeline.step1`) mu posiela hypotézu aj `root`.
- Parita ide cez `EngineRunner.process(roll_jump=)`. `roll_cancelled` (broker emulátora) overuje len utnutie dát.
- Utnutie na bare rollu robí len stratégia s `roll_adjusted` (`adjust_active`), ako `emulate`.

## 3. `legacy_gate.emulate_windows` (T1, T4b) v režime hypotézy

Stav: `tester/legacy_gate.py:767` počíta okná `rolls_resolve("auto", …)` bez `adjusted` a `emulate` bez
`roll_adjust`. T4b kľúč `orb15es` má `roll_adjusted`.

Kroky:
1. Parameter `roll_adjust`; volajúci (T1, T4b) dosadí `roll_adjust_for(hypotéza, None, key=, pair=)`.
2. `adjusted = robust.roll_mode_of(cfg, inst, roll_adjust) == "on"`, okná `rolls_resolve(..., adjusted=adjusted)`,
   `emulate(..., roll_adjust=…)`.
3. Výsledok T1/T4b nesie `roll_adjust`. Test: legacy rodina s pokusmi `off` dá `off`, nová dá `on`.

Hotové 16. 12. 2026 (`tester/tests/test_legacy_gate.py::test_t1_t4b_v_rezime_hypotezy`):
- `t1` a `t4b` berú režim hypotézy `legacy-<rodina>` z registra `root` (CLI `--root`).
- T1 (`ibsentrynet`, `ibsentrymymnet`) nemá `roll_adjusted`, preto ide vždy `off`. Režim mení len T4b (`orb15es`).

## 4. k_eff bez miešania režimov

Stav: `tester/smernica/keff.py` drží hotové kľúče v `SMERNICA_WORK/k_eff/<TRH>.json` a výsledok
v `tester/register/k_eff/<TRH>.json`. Staré rady sú `off`, nové kľúče dnes pobežia `on`.

Kroky:
1. Stav aj výsledok nesú `roll_adjust` pri každom kľúči (bez kľúča = `off`).
2. Pri behu: kľúč v inom režime, ako je predvolený, sa prepočíta; výsledok trhu zapíše jeden režim.
3. `k_eff` zo zmiešaného výsledku odmietne (chyba, nie priemer).
4. **Rozhodnuté 16. 12. 2026:** k_eff všetkých šiestich trhov sa prepočíta v `on` (dávka na hub, kľúče × L trhu),
   lebo t_req hypotéz v `on` má vychádzať z radov v `on`.

Kroky 1 až 3 hotové 16. 12. 2026 (`tester/tests/test_keff_roll.py`). Krok 4 hotový 16. 12. 2026:
- Dávka išla na hub na commite `7139032ca` (768 behov), chýbajúce kľúče BTC išli znova lokálne.
- **Rozhodnuté 16. 12. 2026** (tlačidlo „Leave them out of k“): kľúč bez obchodu so značkou §17 vypadne z k aj
  z k_eff (SMERNICA §20 bod 8). `k_of` trezoru B ich odpočíta po `k-eff --write`.
- Výsledok vo `vaults.json` (k → k_eff, kľúče §17 mimo k):

  | trh | predtým (`off`) | teraz | kľúče §17 | režim |
  |---|---|---|---|---|
  | MNQ | 164 → 61 | 143 → 53 | 21 | on |
  | MYM | 156 → 46 | 154 → 62 | 2 | on |
  | ES | 11 → 11 | 11 → 11 | 0 | on |
  | 6E | 154 → 68 | 113 → 52 | 41 | on |
  | BTC | nebolo | 157 → 37 (17. 12.; 16. 12. 59) | 0 | off (Freqtrade) |
  | MGC | 159 → 50 | bez zmeny (§12 bod 6) | 21 v rade | rad len v `smernica_work/k_eff/MGC.series.json` |

- MYM k_eff stúpne z 46 na 62: 19 kľúčov (`sigma*`, `tmr*`, `wpr*`) má v `on` 1 až 15 obchodov so značkou §17 a rad
  v 1 mesiaci, takže každý je vlastný zhluk. Pravidlo berie von len kľúče s 0 obchodmi. **Rozhodnuté 16. 12. 2026**
  (tlačidlo „Nechať, ako je“): tieto kľúče ostávajú v k.
- BTC 16. 12.: 24 kľúčov nemalo rad. 23 kľúčov (`sigma*`, `tks*`, `ivb*`) Freqtrade odmietol: stratégia chce 6912
  sviečok na štart a burza `tester` dala pre 5m najviac 4999. `fibomgcnet` a `structure` prekročili strop 10 min
  na hube a lokálne dobehli.
- BTC 17. 12.: po zvýšení limitu burzy `tester` (commit f57f23796) dostalo všetkých 23 kľúčov rad
  (`--retry-errors`, lokálne). Kópie pre iné trhy dávajú na BTC ten istý rad ako predloha, takže sú v jednom
  zhluku: k_eff BTC 59 → 37. Bez radu ostal len `pp_test` (nie je v registry).
- Kľúč s chybou ide znova najviac 2-krát; „neznáma stratégia“ znova nejde.
- Pri trhu s vyhodnoteným trezorom B ide rad do pracovného adresára a register sa nemení.
- `e1r.prepare` vynechá meta kľúče súboru radov a kľúče §17.
- Lokálny stav dávky je v tomto klone len pre ES. Na ostatných trhoch dávka spustí všetky kľúče (okolo 155 na trh),
  aj tie bez `roll_adjusted`, ktoré dajú ten istý rad ako predtým.
- `--roll-adjust` dostane len kľúč s `roll_adjusted` na nástroji s rollmi, takže BTC (Freqtrade) beží ako predtým.
- `k-eff --write` série `off` pri kľúčoch s rollmi odmietne; starý súbor zapíše len `--allow-off`.
- Hotové 18. 12. 2026: dávka na hube nesie `--plan-total` (od 10 zadaní), `--keys` nechá súbor sérií úplný.
- Hotové 18. 12. 2026: trezor B pri inom režime k_eff, než drží hypotéza, počíta m = k s varovaním; otvorenie B
  uloží m a t_req pre vyhodnotenie.

## 5. Prenos nastavení pri doplnení analytiky a hyperopte cez webapp

Stav:
- `tester/webapp/api/analytics.py:412` doplnenie okien prenesie `roll_adjust`, ale nie `fill` ani `skip_roll`.
  Vzor s `--fill v1` alebo `--skip-roll on` sa doplní v predvolenom režime.
- `tester/webapp/cli/hyperopt.py:166` telo pre `/api/hyperopts` nenesie `fill` ani `skip_roll`.

Kroky:
1. Obe miesta prenesú `fill` a `skip_roll` zo vzoru (nastavení `_prepare`).
2. `analytics_prepare` porovná hotové behy aj podľa `fill` a `skip_roll`, ako dnes podľa `roll_adjust`.
3. Test: vzor `fill v1` → doplnený beh `fill v1`; CLI hyperopt s `--skip-roll on` → úloha webapp `skip_roll on`.

Hotové 16. 12. 2026 (commit 4794a2454).

## 6. Riziko testu §17 dáva 0 obchodov (nocpon, tmr, sigma, noa 6E)

Stav: `TEST_RISK_DOLLAR` = 1000 (§17). `EntrySizingEngine` vstup preskočí, keď 1 kontrakt × stop > riziko. `nocpon`
a `tmr` (bez stopu, bezpečnostný stop 10 %), `sigma` a `noa` na 6E majú s fill v2 0 obchodov.

Kroky:
1. Meranie: počítadlo preskočených vstupov (`skipped_risk`) do súhrnu emulátora (Python aj C#, parita).
2. Tabuľka preskočených vstupov po stratégiách a trhoch L do `docs/merania/`.
3. **Rozhodnutie** (zmena §17): (a) najmenej 1 kontrakt aj nad rizikom a zapísať prekročenie; (b) mikro kontrakt
   pre trh, kde je; (c) stratégiu bez stopu v rozumnej vzdialenosti označiť ako netestovateľnú podľa §17.
4. Implementácia až po rozhodnutí; zmena sizingu ide do Python aj C# s paritou.

Krok 1 hotový 16. 12. 2026 (`tester/tests/test_skipped_risk.py`):
- `skipped_risk` je počet signálov: prvý bar súvislého radu barov, na ktorých `EntrySizingEngine` vstup vynechal.
  `skipped_risk_orders` je počet vynechaných orderov (sigma posiela nový order každý bar).
- Oba počty idú do súhrnu len nad 0, z Python aj C# emulátora a cez most (`EngineHost.Stats`). Predhistória grafu
  sa nepočíta.
- Freqtrade behy počty nenesú. Tabuľku kroku 2 treba robiť z behov emulátora.

Krok 2 hotový 16. 12. 2026 ([2026-12-16-riziko-testu-vynechane-vstupy.md](../../merania/2026-12-16-riziko-testu-vynechane-vstupy.md)):
- 674 behov emulátora (119 stratégií, `ZAKLAD_<trh>`, 6 trhov, L). 199 dvojíc vynechá aspoň 1 vstup, 30 dvojíc
  vynechá ≥ 50 % signálov, 19 dvojíc má 0 obchodov. BTC nevynechá nič (najmenší počet 0,001).
- `nocpon`, `tmr`, `sigmanet` a `wprnet` majú bezpečnostný stop 10 %, ktorý je nad 1000 USD skoro všade, aj na MES
  a M6E. `noanet` (stop 1 %) obchoduje na ES len v rokoch 2015–2016 a na 6E nemá obchod.
- Rozhodnutie kroku 3 mení §18 bod 1 pri (a) aj (b). Mikro kontrakty MES a M6E v repozitári nie sú.

**Rozhodnuté 16. 12. 2026: (c), značka pri 0 obchodoch alebo ≥ 50 % vynechaných signálov.** Kroky 3 a 4 hotové:
SMERNICA §20. Súhrn behu nesie `risk_untestable` = `§17` (`emulator.skipped_risk_keys`, aj `native.summary_of`
a Python hyperopt; test `test_risk_untestable_pravidlo_s20`). Sizing sa nemení.

## 7. Stav stratégie po zrušení vstupu pri rolle (svp, nyva, `EntryOrderEngine`)

Stav: emulátor na prvom bare nového kontraktu vstup zo starého kontraktu zruší (U5.2 bod 5, H1). `svp`, `nyva`
a `EntryOrderEngine._pending` ho držia ďalej a môžu vyhlásiť vstup, ktorý broker neurobil (známe obmedzenie
v [U52_NAVRH.md](U52_NAVRH.md)).

Kroky:
1. Pri `roll_jump != 1` engine zahodí čakajúci vstup sám, ako `EntryConfirmEngine` (Python predloha aj C# port).
2. Pri vstupe, ktorý čaká cez roll, ostáva `roll_cancelled > 0`. Engine svoj čakajúci vstup zahodí na tom istom bare.
   - Dôvod: emulátor zruší order zo starého kontraktu na začiatku baru rollu, pred plnením. Engine vidí `roll_jump` až
     potom. Zrušenie v emulátore je preto hlavný mechanizmus a CANCEL enginu len zosúladí jeho stav.
3. Parita bar po bare (`tester/tests/test_rolls_strategies.py`) pre `svp`, `nyva`, `mtkzone`/`mtkzonenet`.
4. Meranie dopadu na L (dvojice z bodu 5) cez hub: zmena obchodov len v okne rollu.

Hotové 16. 12. 2026, kroky 1 až 3 (`tester/tests/test_rolls_strategies.py`, „Úloha 7“):
- `svp`, `nyva` (`NyVaEngine.cs`) a `EntryOrderEngine` (`EntryLayers.cs`) pri `roll_jump != 1` a bez pozície pošlú
  CANCEL čakajúcej limitky a obchod nezapočítajú.
- Test vloží skok na bar, ktorý by limitku vyplnil dotykom. Overí zrušenie a pri `nyvaesnet` a `mtkzonenet` aj paritu
  orderov a stavu s C# bar po bare. `svp` nemá C# port.
- Emulátor: limitka čaká cez roll pri `nyva` (retest z rangu 18:00–19:00 NY) a pri `EntryOrderEngine` (rad posunutý
  o 15 h, roll každý deň). `roll_cancelled > 0` a Python a C# dajú tie isté obchody.
- Krok 4 hotový 16. 12. 2026 ([2026-12-16-roll-zrusenie-vstupu.md](../../merania/2026-12-16-roll-zrusenie-vstupu.md)):
  11 dvojíc `on` z bodu 5 dalo tie isté obchody. Nová vetva sa s profilmi `ZAKLAD` nespustí. Meranie nepokrýva
  `nyva` s `entryMode` `retest` ani profily s `entryOrderType` `limit`.
- Otvorené: market vstup z posledného baru starého kontraktu `svp` a `nyva` započítajú už pri signáli
  (`maxTradesPerDay`, `svp` aj kresbu). Emulátor ho na bare rollu zruší, počet ostane.

## 8. Pozícia držaná cez roll nesie skok surového radu

Stav: meranie bodu 5 („Obchody cez roll“): pozícia otvorená na starom kontrakte a zavretá na novom má v PnL skok
kontraktov v každom režime. Naživo ostáva na starom kontrakte (`OldContractCheck`) a skok v PnL nemá.

Kroky:
1. Meranie: počet a PnL obchodov cez roll po stratégiách (skript z bodu 5 `u52_bod5_cez_roll.py`).
2. **Rozhodnutie:** (a) emulátor zavrie pozíciu na poslednom bare starého kontraktu (ako postup operátora);
   (b) PnL obchodu sa prepočíta skokom (výstup v mierke starého kontraktu); (c) bez zmeny, len varovanie v súhrne.
3. Implementácia podľa rozhodnutia v Python aj C# emulátore s paritou; počet takých obchodov do súhrnu.

Krok 1 je hotový v meraní z 15. 12. (tabuľka „Obchody cez roll“). **Rozhodnuté 16. 12. 2026: (b).** Obchod drží čas
vstupu aj výstupu; cena výstupu sa vydelí skokmi rollov, ktoré pozícia prešla, takže PnL je v mierke starého kontraktu.

Hotové 16. 12. 2026 (`tester/tests/test_rolls_held.py`):
- Platí len pri back-adjuste (`--roll-adjust on` a `roll_adjusted`). Režim `off` a stratégie bez príznaku sa nemenia.
- Na prvom bare nového kontraktu emulátor pred plnením vynásobí SL a TP otvorenej pozície skokom. Runner vynásobí
  plán pozície a extrém trailingu. Obchod drží súčin skokov (`roll_scale`) a počet rollov (`rolls_crossed`).
- Výstup, max, min a posledný stop sa zapíšu ako cena radu / `roll_scale`. Poplatok výstupu ide z výstupu v starej
  mierke. Súhrn nesie `roll_held` len nad 0. Python aj C# s paritou.
- Doteraz stop v starej mierke stretol na bare rollu ceny nového kontraktu a skok ho vedel zasiahnuť.
- Obmedzenie: sklz v tickoch sa vydelí skokom (okolo 1 % sklzu). Potomok `TrailingPlan` sa neprenásobí; runner to
  zapíše do logu a test registra zlyhá pri stratégii s `roll_adjusted`, ktorá ho použije.

## 9. Politika zlúčenia v NinjaTrader grafe (nízka)

Stav: `TradeBotStrategy.cs` politiku zlúčenia nekontroluje. Pri „Merge non back adjusted“ by engine dostal skok
bez `RollJump`.

Kroky:
1. Over v dokumentácii NinjaScript, kde je politika zlúčenia grafu dostupná (vlastnosť série barov alebo globálne
   nastavenie).
2. Pri štarte stratégie zapíš do logu chybu, keď je politika „Merge non back adjusted“ a engine má `roll_adjusted`.
3. `docs/NINJATRADER.md` doplní kontrolu. Over v NinjaTraderi (import a Run robí človek).

Hotové 16. 12. 2026 (commit 76d4dd7b8), s dvoma odchýlkami od krokov:
- NinjaScript dáva len politiku master instrumentu. Pri `UseGlobalSettings` stratégia len pripomenie overiť
  Tools > Options > Market data.
- C# engine nemá príznak `roll_adjusted`, preto ide varovanie (nie chyba) pre každý engine.
- Import, preklad a skúška v NinjaTraderi ešte čakajú na človeka.

## 10. Testy, ktoré padajú aj bez zmien

Stav celej sady 16. 12.: 17 zlyhaní, všetky aj na čistom `HEAD`.
- 11 v `test_hub_smernica.py` a `test_smernica_pipeline.py` padá len po `test_hub_robust.py` (poradie).
- 6 (`test_dukas_import`, `test_history_slim`, `test_scan_csv`, `test_webapp_multicharts`) chce profil
  `docs/profily_archiv/ibs/nas100_dukas_3m.json`, ktorý v gite nikdy nebol.

Kroky:
1. Nájdi stav, ktorý `test_hub_robust.py` nechá (modulová cache, nevrátený monkeypatch, vlákno hubu), a vráť ho
   vo fixture; over `pytest test_hub_robust.py test_hub_smernica.py test_smernica_pipeline.py`.
2. **Rozhodnuté 16. 12. 2026:** profil sa neobnoví. Testy (`test_dukas_import`, `test_history_slim`, `test_scan_csv`,
   `test_webapp_multicharts`) a návod testera (`CLAUDE.md` pravidlo 6, `CLAUDE.archive.md`, `docs/WEBAPP.md`) sa
   prepnú na existujúci profil pre NAS100 CFD. Najprv zisti, ktorý profil pre `nas100_dukascopy` existuje a čo testy
   od profilu čakajú (TF, prahy v bodoch); bez vhodného profilu sa to vráti používateľovi.

**Hotové 16. 12. 2026.** Príčina bola iná, ako opisuje stav vyššie:
- Zlyhania prišli z behu `pytest` v pracovnom adresári `tester/tests`, nezávisle od poradia testov.
- Profil `nas100_dukas_3m.json` je v gite od commitu `93e11dab1`; testy ho nenašli, lebo cesta bola relatívna k cwd.
- `smernica/pipeline._rel` relatívnu cestu teraz spája s koreňom repozitára, test
  `test_rel_nezavisi_od_pracovneho_adresara` to overí z podadresára repozitára aj mimo neho.
- `tester/tests/conftest.py` má autouse fixture, ktorá nastaví cwd na koreň repozitára;
  `tradebot/tests/test_config.py` berie archívny profil cez `REPO`.
- Premisa rozhodnutia v kroku 2 (profil chýba) neplatila. Prepnutie testov a návodu testera netreba.
  **Potvrdené 16. 12. 2026:** profil ostáva, testy a návod testera sa nemenia.
- Ostáva: autouse chdir skryje ďalšie chyby závislé od cwd; relatívne cesty od cwd majú ešte
  `register.check_hyperopt`, prepisy cez premenné prostredia v `paths.py`; `delivered.py` len overiť (volajúci dávajú absolútne cesty).

## Rozhodnutia používateľa (zhrnutie)

| bod | otázka | stav |
|---|---|---|
| 4 | k_eff prepočítať v `on`, alebo zmraziť v `off` | rozhodnuté 16. 12.: prepočítať v `on`; hotové 16. 12. |
| 4 | kľúč s 0 obchodmi a značkou §17 v k_eff | rozhodnuté 16. 12.: vypadne z k aj z k_eff (§20 bod 8) |
| 4 | kľúč s obchodmi, značkou §17 a radom pod 6 mesiacov | rozhodnuté 16. 12.: ostáva v k (MYM k_eff 62) |
| 6 | §17 pri stope nad rizikom: (a) 1 kontrakt, (b) mikro, (c) netestovateľná | rozhodnuté 16. 12.: (c) netestovateľná, SMERNICA §20 |
| 8 | pozícia cez roll: (a) zavrieť pri rolle, (b) prepočet skokom, (c) len varovanie | rozhodnuté 16. 12.: (b) prepočet skokom |
| 10 | profil `nas100_dukas_3m`: obnoviť, alebo testy prepnúť | rozhodnuté 16. 12.: prepnúť testy; premisa neplatila (profil je v gite); potvrdené 16. 12.: profil ostáva |
| 1 | zmazať `tester/agent_state.json.corrupt-20261215-220941` | rozhodnuté 16. 12.: zmazať po oprave |
| — | spresnenie pravidla režimu z bodu 6 (výsledky registra, podmienka rollov) | potvrdené 16. 12. |
| — | beh `test_native_hyperopt.py` kontrolou A úlohy 6 (NAS100 2025-01 až 2025-04 v trezore B MNQ) | rozhodnuté 16. 12.: nie je spálenie |

## Beh testu na okne trezoru B (16. 12. 2026)

- Agent kontroly A úlohy 6 spustil raz `tester/tests/test_native_hyperopt.py`. Test vtedy čítal NAS100 20250101-20250401.
  To okno je v trezore B MNQ (NAS100 má ten istý trezor).
- Do `tester/register/vaults.json` ani do registra sa nič nezapísalo. Žiadne hľadanie ani hypotéza výsledok nepoužili.
- **Rozhodnuté 16. 12. 2026:** nie je to spálenie trezoru.
- Hotové 16. 12. 2026: okná testov `test_native_hyperopt.py` a `test_native_modes.py` sú v L MNQ (2021 a 2022, pred 1. 10. 2022).
  V trezore B ostali len dva reťazce, ktoré kód odmietne pred čítaním dát: okno trezoru v `/api/native/backtests`
  a zlý formát dátumu v `/api/hyperopts`.
- Ďalšie testy čítajú dáta MNQ alebo NAS100 v trezore B alebo v roku A (kontrola A, 16. 12. 2026):
  `test_webapp_multicharts.py:129`, `test_csharp_backtest.py` (`CASES`, `BUG01_CASES`), `test_fill_v2.py` (riadky 170,
  211, 216, 323), `test_lookahead.py:31` (rok A), `test_csharp_eod.py:194`. ES v roku A čítajú `test_robust.py` a
  `test_hub_robust.py`. Okná ES, MGC, MYM a 6E v `test_fill_v2.py:211-222` proti ich L nikto neskontroloval.
- V relácii 16. 12. bežali `test_fill_v2.py`, `test_webapp_multicharts.py`, `test_lookahead.py` a `test_hub_robust.py`.
  Testy nezapísali nič do `vaults.json` ani do `*.jsonl` registra. Zmenu `tester/register/k_eff/*.json` robí dávka
  k_eff (úloha 4), testy nie. **Rozhodnuté 16. 12. 2026:** ani tieto behy nie sú spálenie trezoru.
- Hotové 17. 12. 2026: okná týchto testov sú v L trhu inštrumentu.
  - `test_csharp_backtest.py` (aj BTC v roku 2026), `test_csharp_eod.py`, `test_fill_v2.py`, `test_webapp_multicharts.py`,
    `test_lookahead.py`, `test_robust.py` a `test_hub_robust.py`: okná MNQ, NAS100, MYM, DJ30, BTC a 6E idú do 2021
    a 2022, okná ES na reálnych dátach z roku 2026 do marca 2021. Okná ES a MGC z roku 2025 boli v L a ostali.
  - `test_csharp_backtest.py::test_okna_su_v_l_trhu` a stráž v `test_fill_v2.py` (`rg.zones(...) == ["L"]`) okno
    mimo L odmietnu. Kontrola A zmerala aj predhistóriu: žiadny prípad nečíta pred začiatkom L.
  - `test_fill_v2.py`: v2 dáva v okne 2022 3 kontrakty a v1 1 (riziko testu §17), takže súčet PnL s qty nič
    nemeria. Test porovná PnL na 1 kontrakt obchod po obchode pri tých istých `order_id`.
  - `native_hyperopt.verify()` nemá predvolené okná; volajúci dá okná L trhu.
- Ďalšie testy čítajú dáta v trezore B alebo v roku A (kontrola A, 17. 12. 2026):
  - testy parity `tester/tests/test_csharp_parity*.py`: **hotové 17. 12. 2026**, okná všetkých 21 súborov sú v L trhu
    aj s predhistóriou (kontrola A ich zmerala). `test_csharp_parity.py::test_golden_okno_binance` porovnáva len
    Python s C#, takže ide do 24. 8. – 4. 9. 2022.
  - Presun odkryl chybu `PyMath.FormatG` v C# jadre: pri G17 presne v polovici medzi 6 platnými ciframi zaokrúhlil
    na párne, Python podľa presnej binárnej hodnoty (sigma: „14550.9“ proti „14550.8“). `BreakTie` rozhodne podľa
    presnej hodnoty, presne pre |x| od 1e-12 po 1e28 (`tester/tests/test_pymath_formatg.py`).
  - Hotové 17. 12. 2026: `csharp_parity.compare` okno mimo L trhu §1 odmietne pred čítaním dát (aj pri Dukascopy CSV,
    trh z inštrumentu profilu) a riadky trezoru B, roku A a C zahodí ešte pred predhistóriou a HTF. Pri ES a MGC
    (trezor B pred L) nechá len L. CLI vypíše `chyba:` (`test_csharp_parity.py::test_parita_odmietne_okno_mimo_l`).
  - Hotové 18. 12. 2026: `csharp_backtest` (Python aj C# beh) okno mimo L trhu odmietne, aj zarážku −1 a obrátené
    okno. Pri ES a MGC dostane C# beh len riadky L (dočasný feather), takže predhistória nesiahne na trezor B
    (`test_csharp_backtest.py::test_backtest_odmietne_okno_mimo_l`, `…_zarazku_a_obratene_okno`).
  - Hotové 18. 12. 2026: `FormatG` počíta 6 platných cifier presne v celých číslach a dáva to isté ako Python
    pre každý double (aj subnormálne, ±0, inf, nan); `test_pymath_formatg.py` porovnáva rozsah 1e-320 až 1e308.
  - Na neskôr: bez stráže sú ešte
    `scan_zones` a `scan_trades` (golden testy ho volajú na roku A BTC, kým neprídu exporty) a priame volania
    `compare_frames` v testoch. `fill_report.run_case` od 18. 12. 2026 nechá len minúty L
    (`test_fill_report.py`).
    Súbor len s L pri ES a MGC je od 18. 12. 2026 jeden pre zdroj a hranice L (`csharp_backtest._l_file`), cache C#
    (`LoadM1`) ho znova použije.
- Burza `tester` mala `ohlcv_candle_limit` 1000 a Freqtrade odmietol stratégie s predhistóriou nad 4999 barov
  (`sigma*`, `tks*`, `ivb*` na 5m). Hotové 17. 12. 2026: limit 20000 a `k-eff-series --retry-errors`.
  - golden testy proti TradingView majú okno BTC 24. 8. – 4. 9. 2026, teda v roku A: `test_golden_tv_binance.py`,
    `test_golden_tv_draw.py`, `test_golden_tv_elliott.py`, `tradebot/tests/test_multicharts.py:380`,
    `test_mt5_static_host.py`. Presun potrebuje nové exporty z TradingView, alebo výnimku. **Rozhodnuté 17. 12. 2026** (tlačidlo „Nové exporty
    z TV“): golden okno ide do L BTC. Návod na export: [GOLDEN_L_EXPORT.md](GOLDEN_L_EXPORT.md). Čaká na exporty.
  - `test_webapp.py` (riadky 105, 395, 490, 1403): skontrolované 18. 12. 2026. Okná sú len v syntetických záznamoch
    behov a v zostavení príkazu (`build_command`); dáta trhu tieto testy nečítajú.
  - Testy načítajú celý 1m súbor a okno vystrihnú až potom (`csharp_backtest.run_python`, `scan_zones._load`).
