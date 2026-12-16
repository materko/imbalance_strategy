# Zrušenie čakajúceho vstupu v engine na prvom bare nového kontraktu (16. 12. 2026)

*Podklad pre U5.2, plán zvyšku úloha 7 krok 4 v [U52_ZVYSOK_PLAN.md](../audity/2026-11-27-smernica-v2/U52_ZVYSOK_PLAN.md).
Commit `f7a3e0442` mení `svp`, `nyva` a `EntryOrderEngine`: pri `roll_jump != 1` a bez pozície engine pošle CANCEL
čakajúcej limitky a obchod nezapočíta. Otázka: mení zmena obchody na L? Mení ich len v okne rolovania?*

## Postup

- Základ sú behy `on` z merania 15. 12. ([2026-12-15-roll-adjust-proti-skip-roll.md](2026-12-15-roll-adjust-proti-skip-roll.md),
  zoznam [u52_bod5_behy.txt](../audity/2026-11-27-smernica-v2/u52_bod5_behy.txt)), commit `f44266f2a`.
- Dvojice: `svp` (6E, ES, MGC, MNQ, MYM), `nyvaesnet` ES a `mtkzonenet` (6E, ES, MGC, MNQ, MYM). Spolu 11 dvojíc.
- Nové behy majú tie isté nastavenia ako základ: profil `ZAKLAD_<trh>`, obdobie L, TF zo základu (`svp` 5m, ostatné
  3m), poplatok zo základu, fill v2, `--timeframe-detail 1m`, `--roll-adjust on`, `--skip-roll auto`, emulátor
  MultiCharts.
- Všetky behy idú cez hub (`cli run --remote --queue --plan-total 11`). Žiadaný aj skutočný commit agenta je
  `f7a3e0442`. Agent `v1` spočítal 9 behov, agent `srvnas` 2 behy (`mtkzonenet` 6E a MYM). Základ spočítal agent
  `srvprimary`, okrem `svp` MGC (`v1`).
- Hub uvádza pri behoch neprázdne `framework_dirty` agenta (zoznam je orezaný na 20 položiek), ako pri základe.
  Presný stav kódu agenta sa preto nedá dokázať. V 3 skontrolovaných behoch zoznam nemá súbor `svp`, `nyva`,
  `mtkzone`, `entry_order`, `EntryLayers` ani emulátora.
- Obchod sa porovná so základom podľa otvorenia, smeru, zatvorenia, počtu a PnL. „Zmenené“ je počet obchodov bez
  presného páru v druhom behu, v oboch smeroch spolu.
- Okno rolovania je `tradebot.core.rolls.blocked_ranges` (seansa dňa rollu + 1 seansa), ako v rozbore 15. 12.
  ([u52_bod5_analyza.py](../audity/2026-11-27-smernica-v2/u52_bod5_analyza.py)). Obchod patrí do okna podľa otvorenia.
- „Zrušené“ je `roll_cancelled` zo súhrnu behu: počet vstupov zo starého kontraktu, ktoré emulátor zrušil na prvom
  bare nového.
- Nie je to pokus hypotézy. Nič sa neladilo. Trezor, rok A ani C sa nedotkli.

## Výsledok (fill v2)

PnL je v USD. „Rolov“ sú rolly v období L.

| stratégia | trh | rolov | obchody základ / nové | v okne základ / nové | zmenené v okne | zmenené mimo okna | PnL základ / nové | PF základ / nové | zrušené základ / nové |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| svp | 6E | 23 | 573 / 573 | 14 / 14 | 0 | 0 | -180 891 / -180 891 | 0.573 / 0.573 | 0 / 0 |
<!-- svp 6E: základ 20261215-211442-134213, nové 20261216-104345-e181bd -->
| svp | ES | 42 | 1620 / 1620 | 46 / 46 | 0 | 0 | -341 712 / -341 712 | 0.673 / 0.673 | 0 / 0 |
<!-- svp ES: základ 20261215-211452-06f5f1, nové 20261216-104345-6fbea7 -->
| svp | MGC | 14 | 322 / 322 | 11 / 11 | 0 | 0 | -18 183 / -18 183 | 0.915 / 0.915 | 0 / 0 |
<!-- svp MGC: základ 20261215-211438-4aa37c, nové 20261216-104345-7a19b8 -->
| svp | MNQ | 14 | 568 / 568 | 10 / 10 | 0 | 0 | -24 944 / -24 944 | 0.929 / 0.929 | 0 / 0 |
<!-- svp MNQ: základ 20261215-211422-769b30, nové 20261216-104345-b2de98 -->
| svp | MYM | 14 | 518 / 518 | 20 / 20 | 0 | 0 | -115 823 / -115 823 | 0.689 / 0.689 | 0 / 0 |
<!-- svp MYM: základ 20261215-211432-5f95a4, nové 20261216-104345-f0a392 -->
| nyvaesnet | ES | 42 | 2539 / 2539 | 76 / 76 | 0 | 0 | -567 850 / -567 850 | 0.597 / 0.597 | 0 / 0 |
<!-- nyvaesnet ES: základ 20261215-211814-3d2f95, nové 20261216-104345-996617 -->
| mtkzonenet | 6E | 23 | 7802 / 7802 | 218 / 218 | 0 | 0 | -5 070 631 / -5 070 631 | 0.280 / 0.280 | 23 / 23 |
<!-- mtkzonenet 6E: základ 20261215-211221-627aae, nové 20261216-104348-547c62 -->
| mtkzonenet | ES | 42 | 17685 / 17685 | 508 / 508 | 0 | 0 | -11 208 425 / -11 208 425 | 0.295 / 0.295 | 36 / 36 |
<!-- mtkzonenet ES: základ 20261215-211221-97032e, nové 20261216-104355-637b93 -->
| mtkzonenet | MGC | 14 | 5515 / 5515 | 235 / 235 | 0 | 0 | -2 788 626 / -2 788 626 | 0.383 / 0.383 | 16 / 16 |
<!-- mtkzonenet MGC: základ 20261215-211211-11f315, nové 20261216-104355-343543 -->
| mtkzonenet | MNQ | 14 | 7797 / 7797 | 230 / 230 | 0 | 0 | -2 269 581 / -2 269 581 | 0.572 / 0.572 | 15 / 15 |
<!-- mtkzonenet MNQ: základ 20261215-211201-888516, nové 20261216-104355-03a236 -->
| mtkzonenet | MYM | 14 | 7659 / 7659 | 232 / 232 | 0 | 0 | -3 963 266 / -3 963 266 | 0.388 / 0.388 | 13 / 13 |
<!-- mtkzonenet MYM: základ 20261215-211201-1042f2, nové 20261216-104359-ff49fb -->

## Zistenia

- **Obchody sa nezmenili.** Všetkých 11 dvojíc má obchody zhodné so základom obchod po obchode. V okne rolovania
  aj mimo neho je zmenených 0 obchodov. Počet, PnL, PF a `roll_cancelled` sú tiež zhodné.
- **`svp`:** emulátor nezrušil žiadny vstup (0 na všetkých 5 trhoch). Profil má okno obchodu 9:30–15:30 NY
  (`useTradeWindow`). Limitka platí 1 bar. Prvý bar nového kontraktu je o 00:00 UTC, pri rolle v nedeľu o 18:00 NY.
  Oba časy sú mimo okna. Na tom bare preto limitka nečaká. Nová vetva enginu sa nespustí.
- **`nyvaesnet` ES:** emulátor nezrušil žiadny vstup. Profil `ZAKLAD_ES` má `entryMode` `close` (predvolené,
  `nyva/config.py`). Vstup je market a limitka retestu nevznikne. Nová vetva v `NyVaEngine` sa preto nespustí.
- **`mtkzonenet`:** všetky profily `ZAKLAD` majú `entryOrderType` `market`. Obal `EntryOrderEngine` (C# `EntryLayers`)
  sa preto nepoužije. Zrušené vstupy (13 až 36) sú limitky samotného `mtkzone`. Ich spracovanie na bare rollu
  (CANCEL a nový ENTRY v mierke nového kontraktu) commit `f7a3e0442` nemení.
- Zmena `f7a3e0442` sa na týchto 11 dvojiciach neprejaví. Spustí sa len pri limitke `svp` alebo `nyva`, ktorá čaká
  na prvom bare nového kontraktu, alebo pri profile s `entryOrderType` `limit`. Ani jedno na týchto 11 dvojiciach
  nenastane. Meranie preto ukazuje, že tieto behy sa nezmenili. Účinok novej vetvy na reálnych dátach neukazuje.
- Výhrady:
  - `framework_dirty` agenta je neprázdny a orezaný.
  - Nové behy a základ spočítali pri 10 dvojiciach iní agenti (`v1` a `srvnas` proti `srvprimary`). Výsledok je zhodný.
  - Meranie nepokrýva `nyva` s `entryMode` `retest`, ďalšie stratégie s `EntryOrderFields` pri `entryOrderType`
    `limit` ani market vstup z posledného baru starého kontraktu (plán §7, otvorené).

## Záver

Záver doplní človek.
