# Nové exporty z TradingView pre golden testy v L BTC (17. 12. 2026)

- Golden testy proti TradingView čítajú BTC 24. 8. – 4. 9. 2026, teda rok A (SMERNICA V2).
- Používateľ 17. 12. 2026 zvolil tlačidlo „Nové exporty z TV“: golden okno ide do L BTC (20190908-20221001).
- Tento návod opisuje, čo treba z TradingView vyexportovať. Prevod do JSON a zmenu testov robí developer.

## Okno

- Návrh: **24. 8. 2022 – 4. 9. 2022** (UTC), BINANCE:BTCUSDT.P, 3m. Je to tá istá dĺžka a sezóna ako dnes.
- Okno aj predhistória končia pred 1. 10. 2022, teda v L BTC.
- Over, že TradingView ukáže 3m sviečky BTCUSDT.P z augusta 2022 a že Strategy Tester ich počíta. Ak nie, povedz
  to developerovi a vyberte iné okno v L (napríklad skôr v roku 2022).

## Nastavenia stratégie

- Vlož čerstvo `tradebot/strategies/ibs/docs/sources/imbalance_strategy_FULL.pine`.
- Zmeň 5 vstupov oproti Pine defaultom: `enablePinBarEntry`, `enableTrailing`, `tradeDirection = Long only`,
  `sess2ZoneStartH = 8`, `showElliott = false`. Pre export 4 (Elliott) nechaj `showElliott` zapnuté.
- Zapíš zónu grafu (dnes UTC+2). Developer prepočíta časy na UTC.
- Skopíruj reťazec vstupov z Object tree. Developer ním overí nastavenia.

## Štyri exporty

1. **List of Trades** zo Strategy Testera pre celé okno: vstup, výstup, cena, smer, veľkosť, PnL
   (dnes `tester/tests/golden/tv_btcusdt_binance_3m.json`). Stačí CSV export alebo snímka tabuľky.
2. **SD zóny** z panela Pine logs (filter `ZONE uid=`). Do kópie skriptu dočasne pridaj za vznik zóny (`if newZone`):
   `log.info("ZONE uid={0} typ={1} top={2} bot={3} t0={4} tc={5}", zNextUid - 1, zTyp5, zTop5, zBot5, zT05, zTConf5)`.
3. **Kreslenie** z panela Pine logs (filter `DRAW|`): dočasné `log.info` hneď za `array.push(...)` štítkov
   HH/HL/LH/LL, čiar BOS/CHoCH a čiar sweepu likvidity. Súradnice: čas a cena začiatku, čas konca a text alebo smer.
   Presný tvar je v `_comment` súboru `tester/tests/golden/tv_draw_btcusdt_binance_3m.json`.
4. **Elliott** z panela Pine logs (filter `EW|`): v `ewAddPoint` dočasne pridaj
   `if pushed` → `log.info("EW|{0}|{1}|{2}", time[bar_index - atBar], price, typ)`. Pine defaulty `ewSwingLen = 8`,
   `ewMinWavePoints = 20`.

- Logy skopíruj celé, bez filtra okna. Developer ich oreže.
- Po odčítaní dočasné `log.info` zo skriptu odstráň. Uložený skript ostane nedotknutý.
- Súbory ulož do `C:\Users\<meno>\Downloads` a povedz developerovi ich mená.

## Čo potom urobí developer

- Prevedie exporty do štyroch súborov `tester/tests/golden/tv_*_btcusdt_binance_3m.json`.
- Zmení okno v `test_golden_tv_binance.py`, `test_golden_tv_draw.py`, `test_golden_tv_elliott.py`,
  `tradebot/tests/test_multicharts.py:380` a `test_mt5_static_host.py`.
- Zmeria zhodu a zapíše ju ako nový dokument v `docs/audity/` (vzor: `GOLDEN_binance_2026-08-24.md`).
