# Kontrola C opráv B po kontrole C výskumu a oprava C1 (14. 12. 2026)

- Kontrolór C (subagent) overil opravy B v commite e8f194d23 proti námietkam A1–A7 (`06_A_po_C.md`, `07_B_opravy.md`).
- Testy `tester/tests -k "research or calendar or fill_v2 or spread"`: 326 passed, 1 skipped; ruff bez chyby.

## Stav námietok A

| námietka | stav | dôkaz C |
|---|---|---|
| A1 tick | opravené | `OLD_TICKS` len `btcusdt_binance` do 12. 5. 2022 vrátane; ES o pol ticku a BTC od 13. 5. 2022 dajú `error` |
| A2 FOMC | čiastočne, nový nález C1 | fill v2, spread a `tester.calendar` bajtovo rovnaké pred a po (541 / 135 / 203 / 203 / 531) |
| A3 prahy | opravené | NaN a nekonečno odmietnuté; `circular_shift` a `unconditional` povinné v hypotéze aj úlohe |
| A4 zahriatie | opravené | `rs-gapfade-es` ES k 2: 1 412 → 1 392, k 3: 931 → 915; skener a kontrolné vzorky bez zmeny |
| A5 `without_jump` | opravené | počíta cez `outcome.roll_switches` |
| A6 zatvorenia NYSE | opravené | veta v docstringoch a v docs/VYSKUM.md |
| A7 testy a bar cez prepnutie | opravené | zarovnané TF (15m, 30m, 1h, 4h) majú 0 barov cez prepnutie, výsledok bez zmeny |

## C1 (stredná): zrušené FOMC platilo aj po oznámení zrušenia

- Fed 15. 3. 2020 o 17:00 New York znížil sadzby mimoriadne a zrušil plánované zasadnutie 17.–18. 3. 2020.
- Oprava A2 pridala 18. 3. 2020 do plánu pre všetky bary, aj pre bary po oznámení zrušenia.
- Signál `rs-prefomc-long` 17. 3. 2020 17:30 UTC tak videl vyhlásenie, o ktorom trh už vedel, že nebude.
- Pôvodná množina udalostí `rs-prefomc-long` (ES 84, MNQ 26, MYM 26) je preto správna a záznam v registri platí.

## Oprava C1

- `tester/calendar_us.json`: `cancelled` má pri 18. 3. 2020 čas 14:00 a okamih oznámenia zrušenia `known` 2020-03-15 17:00.
- `tester/research/features.py` `fomc_plan`: zrušené zasadnutie platí len pre bar zatvorený pred `known`.
- `minutes_to_fomc` po oznámení ukazuje na najbližšie riadne rozhodnutie (29. 4. 2020).
- Test `test_c1_cancelled_fomc_counts_only_before_cancellation_known` overuje bar pred oznámením, po ňom a signál 17. 3. 2020.
- Opakovanie `rs-prefomc-long-r2` netreba.

## Ostatné nálezy C

- Nízka: NaN vnútri zoznamu (`entry_delays`) alebo v `baseline.iterations` validácia neodmietne; výpočet potom zlyhá, výsledok to neoslabí.
- Dotyk trezoru: B pri ručnom overení dátumu ticku prečítal riadky BTC 1. 10. až 31. 12. 2022 (trezor B BTC).
  - B počítal len mriežku ticku, bez výnosov a bez metriky.
  - Kód ani testy za L nečítajú: `OLD_TICKS` je konštanta, `quality.check` dostane dáta orezané `guard.clip`.
  - Zistený fakt (posledná cena mimo mriežky 0,1 je 12. 5. 2022 04:36 UTC) leží v L.
  - O zápise do `vaults.json` rozhoduje používateľ.

## Návrh zmeny smernice §19.4 (rozhodnutie používateľa)

- Riadok „kontrolné vzorky“: doplniť, že `unconditional` je povinný, lebo kód ho od opravy A3 žiada.
- Riadok „plató“: doplniť, že hypotéza s jedným variantom plató nemá.

## Overenie opravy C1 (kontrola C, 14. 12. 2026)

- Okraje `minutes_to_fomc` sedia: bar presne v čase oznámenia zrušenia už ukazuje na 29. 4. 2020, bar pred ním na 18. 3. 2020.
- `fill.news_events_ms`, `fill.news_coverage_ms`, `spread.news_events` a `tester.calendar` dávajú bajtovo to isté ako pred opravami B.
- `rs-prefomc-long` má znova ES 84, MNQ 26 a MYM 26 udalostí.
- Nízka, opravená: plán len so zrušenými zasadnutiami zhodil `minutes_to_fomc` na `IndexError`; teraz vráti NaN (test `test_c1_plan_with_only_cancelled_fomc_does_not_crash`).
- Nízka, otvorená: `fomc_decisions()` vracia aj zrušené 18. 3. 2020; mimo testov ju nikto nevolá, výskum používa `fomc_plan()`.
- Na overenie: čas oznámenia zrušenia (15. 3. 2020 17:00 New York) treba potvrdiť na stránke Fedu.
