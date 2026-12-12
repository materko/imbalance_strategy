# AOS Average Price Trend Pro 1.0

> V jednej vete: keď close prekríži priemernú cenu (SMA 20 z OHLC/4) na 4h grafe, vstúpi sa v smere prekríženia so stopom za sviečku a trailingom za každú ďalšiu sviečku.

Stratégia od používateľa (12. 12. 2026, Pine `Average_Price_Trend_Pro_SK_v1_0.pine`, len lokálne), vstupný TF 4h;
spoločný rámec stopu a trailingu `aosdonchian/frame.py`.

## Ako obchoduje

- **Priemer:** `kind` (SMA, EMA, WMA, RMA) dĺžky `len` = 20 zo zdroja `src` = OHLC/4.
- **Vstup (zavretie sviečky):**
  - A (predvolený) — close prekríži priemer;
  - B — pullback: predošlé zavretie nad priemerom, low sa ho dotkne, zavretie nad ním rastovou sviečkou (short zrkadlovo);
  - C — cross so silnou sviečkou v smere: telo ≥ 70 % rozsahu, rozsah ≥ 1,5 × ATR(14) predošlej sviečky;
  - `slopeFilter` — long len pri priemere vyššie ako pred `slopeLen` sviečkami.
- **Stop:** 1 tick za low (high) signálnej sviečky.
- **Výstup:** trailing za low / high každej ďalšej sviečky (alebo len sviečky v smere, `dirOnly`); cieľ `rr` R len pri `useTP`.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky); long aj short naraz = nič.
