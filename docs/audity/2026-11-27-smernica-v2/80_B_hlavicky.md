# 80 · B · Hlavičky 7 nových hypotéz (5. 12. 2026), necommitnuté; obsah `header_problems` OK, `check` čaká len na commit
| hypotéza | 5 voľných (stred ZAKLAD) | domov s dôkazom | otvorené pre používateľa |
|---|---|---|---|
| es-structure | TF 3/5/15m, swingLeft=swingRight 3–8 (2 polia), minSwingSize 0–1 atr, rrRatio 1–2 | áno, BTC (git 57f8424a3, profil binance) | ZAKLAD RR 2,0 = horná hranica |
| es-vwapop | TF 3/5/15m (nie 10m, htf 15), driftAtr, tolAtr, slAtr, rr 0,5–2 | áno, NQ (Pine vwap_op.pine r. 8) | — |
| es-breakout | TF 2/3/5m, rrRatio, entryWindowMinutes, slBufferAtr, minClosePosPct | áno, slabší (NAS100 profily v 2db3f4980) | closeAtSessionEnd 15:55 povolené (A7) — schváliť |
| es-nb | TF 5/15/30m, consBars, consMaxWidth, rrRatio 1–3, roomMinR | **nie** → krok 10 (najviac 🟡), označené | RR 3 mimo 0,5–2 (A6) — výnimka alebo 1–2 s odchýlkou |
| mnq-fvgpolarity | TF, slPoints 10–40, fvgMinSize, fvgMaxSize, tpLevel | áno, MNQ (config.py:7-8, 50ecbf615); A16 výhrada | RR obchodu nie je parameter, 0,5–2 bez kódu nevynútiteľné |
| mnq-vwapdrift | TF 3/5m, slPointsLong=Short 60–100 (2 polia), tpPointsLong, tpPointsShort; tp/sl ∈ [0,5; 2] | áno, MNQ (config.py:243, 4636a1312) | closeAtSessionEnd povolené (video) — schváliť |
| mgc-spravy-jadro | coreMode, coreLeg, coreHold, coreStop, coreRR; udalosti 8:30 mesačné (CPI NFP PPI RETAIL PCE GDP) | áno, MGC (0e9d8191a); ale zo štúdie → krok 10 | **BLOKÉR kódu**: spoločné pravidlo `core…` v spravy+spravynet (8 pravidiel = 30 polí); výnimka < 75 obch; c_list MGC |
Spoločné: rozpočet 1 + Optuna ≤ 200 + plató ≤ 3×30; režim ES/MNQ/MGC zmeraný „iný“; ES k0 11 (t_req 2,84), MNQ 165 (3,61); MNQ/MGC poznámka „chýbajú dáta … najviac 🟡“ v hlavičke. N rodín z legacy-*.jsonl sú dolné odhady (A14). Kalendár: MGC L 2023–25 pokrytý (od 2021); ES variant by potreboval CPI, NFP, PPI, RETAIL, PCE, GDP 2010-06 – 2020-12 (8:30 NY) — nesťahované.
Súbory: tester/register/{es-structure,es-vwapop,es-breakout,es-nb,mnq-fvgpolarity,mnq-vwapdrift,mgc-spravy-jadro}.md; docs/audity/2026-11-27-smernica-v2/POKRACOVANIE.md §2 (rozhodnutia 1, 2 a MGC).
