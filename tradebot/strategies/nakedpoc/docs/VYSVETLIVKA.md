# Naked POC & MSS Pro v2.0 SK — ako funguje

> V jednej vete: stratégia si pamätá POC (cenu s najväčším objemom) uzavretých 15-minútových sviečok, ktorých sa cena 2 obchodné dni nedotkla, a pri prvom dotyku čaká na potvrdenie v smere odrazu.

## Ako vznikne obchod
1. **Naked POC** — z každej uzavretej sviečky vyššieho TF (predvolene 15 min) sa vezme riadok footprintu s najväčším objemom (20 tickov). Zóna je zrelá po 2 obchodných dňoch bez dotyku; prvý dotyk ju zmaže.
2. **Setup** — dotyk zrelej zóny zhora = long, zdola = short (najnovšia zóna vyhráva).
3. **Vstup** na zavretí neskoršej sviečky: A = prerazenie interného swingu (3), B = hlavného swingu (10), C = silná sviečka v smere (telo ≥ 1,5 × ATR).
4. Len v obchodných hodinách 08:00–23:45 (slovenský čas).

## Stop a cieľ
Stop za extrém reakcie od dotyku POC + 2 ticky, cieľ RR × riziko. Pevný počet kontraktov.

## Port
Pine skript používateľa (11. 12. 2026), nastavenia presne z TradingView. Footprint sa skladá z barov grafu (TV ho berie z tickov). Voliteľné modely D–G, limitné vstupy a filtre 07 port nemá (v nastaveniach sú vypnuté).
