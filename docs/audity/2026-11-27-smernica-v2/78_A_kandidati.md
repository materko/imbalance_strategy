# 78 · Prokurátor A · Kandidáti na nové hypotézy s ladením (krok 3a), 5. 12. 2026

Podklad: SMERNICA V2 §1, §2, krok 3a, krok 7, krok 10, §7, §12; `tester/register/legacy-*.jsonl` (N z `legacy-all`
zo 4. 12.), `tester/register/vaults.json` (k0), `.nightsearch/kritika/25_B_domovsky_trh.json` (ručný zoznam domovov),
`config.py` stratégií (polia, CONSTRAINTS, SIZE_FIELDS). Žiadny beh som nespustil.

## 0. Čo rozhoduje viac než výber kandidáta

| trh | L (ladenie) | trezor B | k0 trezoru B | strop stavu | DSR na L: potrebný ročný SR (N ≈ 300–460 / N ≈ 10⁴) |
|---|---|---|---|---|---|
| **ES** | 2015-01 – 2025-09 (10,7 r) | 2010-06 – 2014-12 | **11** (t_req ≈ 2,8; pri ~460 obch PF ≳ 1,3) | ✅ možné | **0,9–1,0** / 1,2–1,4 |
| MNQ | 2019-05 – 2022-09 (3,4 r) | 2022-10 – 2025-09 | **164** (+2 peeks, t_req ≈ 3,6; PF ≳ 1,65 pri ~210 obch) | ✅ len teoreticky | 1,6–1,7 / 2,1–2,4 |
| MYM | 2019-06 – 2022-09 (3,3 r) | 2022-10 – 2025-09 | ~160 (všetky kľúče, prekryv s ref. oknami) | ✅ teoreticky, noc 🟡 | 1,6–1,75 / 2,1–2,4 |
| BTC | 2019-09 – 2022-09 (3,1 r) | 2022-10 – 2025-09 | ~160 | ✅ teoreticky, 8c na ETH | 1,65–1,8 / 2,2–2,5 |
| MGC | 2023-01 – 2025-09 (2,7 r, jeden býk) | 2020-01 – 2022-12 | **159** | **najviac 🟡** (chýba SI na 8c) | 1,8–1,9 / 2,4–2,7 |
| 6E | 2016-01 – 2021-09 (5,75 r) | 2021-10 – 2025-09 | ~160 | **najviac 🟡** (chýba 6B na 8c) | 1,2–1,3 / 1,6–1,85 |

DSR odhad: `tester.robust.deflated_sharpe` bez šikmosti a špičatosti, T = obchodné dni L, N = N rodiny + 300 (krok 3a.6:
„N prísne z celej histórie rodiny“), N_eff = N/50 (podlaha). Brána: DSR ≥ 0,95 pri N_eff a ≥ 0,50 pri surovom N.
Záver: **reálnu šancu na ✅ dáva len ES** (dlhé L, malé k). Na MNQ/MYM/BTC treba PF ≳ 1,65 na trezore a SR ≈ 1,7 na L
po nákladoch fill v2 — intradenná stratégia s ≥ 75 obch/rok to v praxi nedá. MGC a 6E ✅ nedajú vôbec.

## 1. ES (odporúčané; strop 10/štvrťrok, Q4 2026 končí 31. 12.)

Zoradené podľa šance. Typ vstupu (market) a filter IBS + pin bar (vypnutý) idú do hlavičky vopred a do 5 sa nerátajú.
Rozsahy sú v jednotke poľa (`atr` = násobok ATR, prepočet netreba; žiadne `abs` pole nie je voľné).

| # | kľúč | N rodiny | krok 10 / §7 | ZAKLAD_ES | domov a dôkaz | 5 voľných parametrov (stred = ZAKLAD_ES) | ekonomický dôvod |
|---|---|---|---|---|---|---|---|
| 1 | `vwapop` | 13 | bez verdiktu | ✅ (5m) | bez_bodov (25_B); Pine „Drift VWAP Pullback“ IQCapital, git `caff4c878` — trh autora nezistený (A2) | TF {3m, 5m, 10m}; `driftAtr` 0,0–0,3 atr; `tolAtr` 0,05–0,3 atr; `slAtr` 0,3–1,0 atr; `rr` 0,5–2,0 | VWAP je referenčná cena inštitúcií; prvý pullback k nemu v smere denného driftu zachytáva pokračovanie toku objednávok. |
| 2 | `breakout` | 16 | bez verdiktu | ✅ (3m) | bez_bodov; zadanie NY open (git `2db3f4980`), trh neuvedený (A2) | TF {2m, 3m, 5m}; `rrRatio` 0,5–2,0; `entryWindowMinutes` 30–180; `slBufferAtr` 0,0–0,3 atr; `minClosePosPct` 0–70 | Prvé minúty seansy sústreďujú informáciu z noci; prieraz rozpätia otvorenia nesie intradenné momentum (publikované ORB práce, napr. Zarattini–Aziz 2023 na QQQ). |
| 3 | `structure` | 12 | bez verdiktu | ✅ (5m) | bez_bodov; Pine `docs/sources/structure.pine` (git `57f8424a3`), trh neuvedený (A2) | TF {3m, 5m, 15m}; `swingLeft` = `swingRight` 3–8 (jeden parameter); `minSwingSize` 0,0–1,0 atr; `slBuffer` 0,0–0,3 atr; `rrRatio` 1,0–2,0 | Zlom štruktúry (CHoCH) značí vyčerpanie jednej strany a presun stopiek; slabý, ale lacný dôvod. |
| 4 | `nb` | 16 | bez verdiktu | ✅ (15m) | 25_B: mnq_databento, istota **stredná**; video TradeCZ (git `61d88a5dd`, vytvorené naraz pre ES, MNQ, MGC) | TF {5m, 15m, 30m}; `consBars` 5–15; `consMaxWidth` 1,0–3,0 atr; `rrRatio` 1,0–2,0 (A6); `roomMinR` 1,0–3,0 | Konsolidácia v smere trendu H4 je kompresia volatility; prieraz v smere vyššieho TF má vyššiu pokračovaciu pravdepodobnosť (trend + volatility breakout). |
| 5 | `demo_breakout` | **neznáme** (A12) | — | ✅ (5m) | bez_bodov; ukážková Donchian | TF {15m, 30m, 60m}; `channelLen` 10–60; `slAtrMult` 1,0–3,0 atr; `rrRatio` 0,5–2,0; `exitMode` {opposite, rr} | Časový trend (time-series momentum, Moskowitz–Ooi–Pedersen 2012) — publikované, ale na denných dátach; intradenná verzia je slabšia. |
| 6 | `trendlines` | 48 | bez verdiktu | ✅ (5m) | bez_bodov; „klasický postup“, bez Pine (A2) | TF {5m, 15m}; `pivotLen` 3–8; `touchTolAtr` 0,1–0,4 atr; `breakBufferAtr` 0,0–0,3 atr; `rrRatio` 0,75–2,0 | Prieraz viditeľnej trendovky spúšťa stopky a vstupy technických obchodníkov naraz (samonaplňujúca sa úroveň). |
| 7 | `liquidity` | 80 | bez verdiktu | ✅ (5m) | bez_bodov (A2) | TF {3m, 5m, 15m}; `liqPivotLen` 3–10; `breakBufferAtr` 0,0–0,3 atr; `slBufferAtr` 0,1–0,5 atr; `rrRatio` 0,75–2,0 | Zhluky stopiek nad swingmi sú likvidita, ktorú veľkí hráči berú; prieraz cez ňu zrýchľuje pohyb. |
| 8 | `sdzone` | 160 | bez verdiktu | ✅ (15m) | bez_bodov; verejná metodika Skorupinski (A2) | TF {15m, 30m}; `baseMaxWidthAtr` 0,6–2,0 atr; `impulseMinBodyAtr` 0,5–1,5 atr; `slBufferAtr` 0,0–0,3 atr; `rrRatio` 1,0–2,0 (A6) | Nevyplnené príkazy v báze pred impulzom bránia cenu pri prvom návrate. |

Na ES vyradené: `gap` (A3), `percoco` (A5), `ibsfvg`, `ibszones` (A4), všetky rodiny s N > 10⁴ alebo ❌ (`orb` N 16 033 a
`orbnet` už videl trezor ES; `ibsentry*`, `nyva*`, `ivb*`, `wpr*`, `orb15*`, `tks*`, `sigma*`, `nqprec*` — ❌ alebo veľké N).

## 2. MNQ (neodporúčam míňať sloty; ✅ prakticky nedosiahnuteľné, A10)

| # | kľúč | N rodiny | krok 10 / §7 | ZAKLAD_MNQ | domov a dôkaz | 5 voľných parametrov | ekonomický dôvod |
|---|---|---|---|---|---|---|---|
| 1 | `fvgpolarity` | 98 | bez verdiktu | ✅ (15m) | **mnq_databento, vysoká**: config.py:7-8 „zadal používateľ a obchoduje MNQ“ (A16) | TF {5m, 15m, 30m}; `slPoints` 10–40 abs; `fvgMinSize` 0–10 abs; `fvgMaxSize` {0, 30, 60, 100} abs; `tpLevel` {near, far} | Medzera vo FVG je nevyplnený tok objednávok; cena sa k nej vracia (polarita = podpora/odpor). |
| 2 | `vwapdrift` | 139 | bez verdiktu | ✅ (5m) | **mnq_databento, vysoká**: config.py:243 video na NQ (git `4636a1312` „presne podľa videa“) | TF {3m, 5m}; `slPointsLong` = `slPointsShort` 40–120 abs; `tpPointsLong` = `tpPointsShort` 25–80 abs; `trendMovePct` 0,05–0,3; `maxLossesPerDay` 1–3 | Drift VWAP v prvej hodine určuje smer dňa; pullback k nemu je lacný vstup do pokračovania. |
| 3 | `breakout` | 16 | — | ✅ (3m) | bez_bodov (A2) | ako ES | ako ES |
| 4 | `vwapop` | 13 | — | ✅ (5m) | bez_bodov (A2) | ako ES | ako ES |
| 5 | `nb` | 16 | — | ✅ (15m) | mnq, stredná | ako ES | ako ES |

Vyradené: `gap` (štúdia NQ 2015–2025 zasahuje trezor B aj rok A MNQ — A3), `ibsfvg`/`ibszones` (A4), `fpc` (N 13 988),
`tks`, `noa`, `ibsentry`, `m2mnq`, `sweepengulf`, `flashorb`, `crt` (❌ zo §7).

## 3. MYM — žiadny rozumný kandidát

Žiadna rodina nemá v 25_B domov MYM s dôkazom; kópie `…mym` sú MNQ predlohy (3a.8 — na MYM len predloha). Prichádza do úvahy len
predloha bez bodov (`breakout`, `vwapop`, `structure`), s rovnakým k ≈ 160 ako MNQ a nočné obchody najviac 🟡. Vyššia šanca
je rovnakú hypotézu viesť na ES a MYM/MNQ použiť ako 8c.

## 4. BTC — najviac 1–2, s výhradou

| # | kľúč | N | stav | ZAKLAD_BTC | domov | 5 parametrov | dôvod |
|---|---|---|---|---|---|---|---|
| 1 | `structure` | 12 | — | ✅ (5m) | bez_bodov; prvý archetyp Freqtrade vetvy (sessionTZ UTC, useSession False) — dôkaz domova BTC nie je v 25_B (A2) | TF {5m, 15m, 30m}; swing 3–8; `minSwingSize` 0–1 atr; `slBuffer` 0–0,3 atr; `rrRatio` 1,0–2,0 | 24h trh bez otvorenia; štruktúra je jediný „čas“, ktorý trh má. |
| 2 | `divergence` | 16 | — | ✅ (15m) | **BTC z gitu** (`324a68ba0`: defaulty = naladený `config_div_btc_15m.json`) → defaulty z optimalizácie (A13) | TF {15m, 30m, 60m}; `prd` 3–8; `stMult` 2,5–5,0; `minDivsLong` 1–3; `slAtrMult` 1,0–3,0 atr | Divergencia momenta proti cene v smere supertrendu = vyčerpaný pullback. |

`demo_breakout` (A12) až po zápise N. 8c ide na ETH perp; k ≈ 160 → PF ≳ 1,65.

## 5. MGC — žiadny rozumný kandidát

Najviac 🟡 (chýba SI na 8c), L je jeden býčí trh 2023–25 (2,7 r), k0 = 159, DSR chce SR ≈ 1,8+. Žiadna rodina nemá domov MGC
s dôkazom (`spravy*` je legacy s negatívnym signálom, `mtkorb*` ⏳ zo štúdie, `noamgc`, `sigmamgc`, `nqprecmgc`, `ivbmgc` ❌).
Slot na trezor MGC by sa minul bez možnosti ✅.

## 6. 6E — žiadny kandidát, ktorý by stál za slot

Jediný s domovom 6E a dôkazom je `scalp3ma` (N 92, 25_B: video EURUSD v pipoch, vysoká; ZAKLAD_6E 5m; parametre TF {5m, 15m},
`ma2Len` 40–100, `rsiLevel` 45–60, `slAtr` 0,7–1,5 atr, `rrRatio` 0,75–2,0). Strop je však **🟡** (chýba 6B) a skalpovanie na
6E po nákladoch fill v2 má break-even tesne nad nulou. `asiasweep` (N 3 887, domov 6E stredná) je horší. Odporúčam 6E vynechať.

## 7. Námietky

- **A1 Rozpor legacy × 3a (rozhoduje používateľ, inak smernica zakáže všetkých).** §2: legacy „ďalšie hľadanie na nich sa
  nepúšťa, cesta je krok 10“; POKRACOVANIE bod 3 (30. 11.) to čítal tak, že na legacy rodine „bežná hypotéza s ladením nejde“.
  Krok 3a pritom dáva ZAKLAD každej rodine a N z celej histórie. Ak legacy = **každá rodina s `legacy-*.jsonl`**, nie je
  kandidát žiadny. Ak legacy = **profily vo webapp k 26. 11.** (pamäť: webapp mal len C# stratégie), všetci vyššie sú v poriadku.
  Bez výslovného výkladu v smernici C kandidátov zamietne.
- **A2 „bez_bodov“ nie je domovský trh s dôkazom.** 25_B ho zapísal ako nepotrebný prepočet, nie ako miesto vzniku defaultov.
  Krok 3a.6 chce domov z Pine/zadania/gitu, inak „zo štúdie“ → krok 10. Týka sa `vwapop`, `breakout`, `structure`,
  `trendlines`, `liquidity`, `sdzone`, `demo_breakout`. Náprava: v hlavičke domov = trh trezoru + git dôkaz, že defaulty
  vznikli pred akýmkoľvek behom (napr. `breakout` 3 commity configu, len pridané vypnuté vrstvy `0cce8cc4a`, `eb6ddc491`).
- **A3 `gap` je zo štúdie:** config.py:107 „Defaulty vychádzajú z merania na 2 791 dňoch NQ (2015–2025)“ → 22_B.6 → krok 10 na
  každom trhu (na MNQ meranie prekrýva trezor B aj rok A).
- **A4 `ibsfvg`, `ibszones`: N rodiny je podhodnotené.** `family_root` ich vedie ako samostatné rodiny (N 18, 21), 25_B ich
  vedie ako „kópia/prepis `ibsentry`/`ibs`“ s rovnakými defaultmi → N prísne = 110 548 / 10 514 a `ibsentry` má ❌ (T1, ES).
- **A5 `percoco` ZAKLAD má `_timeframe` 1m** — rozpor s pravidlom „nespúšťať na 1m grafe“; stred mriežky (3a.2) by bol zakázaný TF.
  Oprava ZAKLADu pred prvým behom je prípustná, po ňom = nová hypotéza.
- **A6 RR mimo základných parametrov testov:** ZAKLAD `nb` a `sdzone` má `rrRatio` 3,0, `structure` 2,0 s dolnou hranicou 1;
  predvoľby používateľa (RR 0,5–2,0) by dali stred mimo rozsahu (3a.2). Treba buď rozsah s 3,0, alebo zapísanú odchýlku.
- **A7 Koniec seansy a trailing z defaultu:** `breakout` (a `gap`) má `closeAtSessionEnd=True`. 3a.6 ho povolí len výslovne
  v hlavičke, inak sa vypne ako odchýlka (a predvoľby používateľa ho vypínajú). Pri ORB je to súčasť logiky — rozhodnúť vopred.
- **A8 k ES rastie s každou hypotézou:** k0 = 11; desať nových ES hypotéz, ktoré otvoria trezor, ho posunie k ~21 a t_req
  z ~2,8 nahor. Viac než 4–5 ES kandidátov za štvrťrok zhorší šancu všetkým.
- **A9 Trezor ES:** „iný režim (ATR 2011) treba pred otvorením zmerať, bez merania ⏳“ (§1 tabuľka). Bez merania je strop ⏳.
- **A10 MNQ/MYM/BTC:** k ≈ 160 → t_req ≈ 3,6 a PF ≳ 1,65 pri ~210 obchodoch v trezore; na L DSR pri N ≈ 400 chce SR ≈ 1,7.
  Hypotéza tam spotrebuje slot s minimálnou šancou.
- **A11 MGC, 6E:** strop 🟡 (8c bez SI/6B) — hľadanie s rozpočtom 300 tam nemôže skončiť ✅.
- **A12 `demo_breakout` nemá `legacy-demo_breakout.jsonl`** → N nie je 0, ale neznáme (ukážková stratégia, behy v histórii
  a golden/matica). Pred hlavičkou `python -m tester.register legacy demo_breakout --n …` z histórie.
- **A13 `divergence`:** defaulty sú výsledok optimalizácie pôvodnej Freqtrade stratégie na BTC 15m (neznáme obdobie, 2022) →
  22_B.6 „default vznikol po behu“ → krok 10 na BTC; na iných trhoch domov BTC s prepočtom netreba (bez bodov), ale pôvod ostáva.
- **A14 N rodiny je dolný odhad:** pri malých rodinách (`breakout` 16, `structure` 12 …) `legacy-all` nemá `outside_history`
  (gl/hyper state); poznámka k0 v `vaults.json` sama píše, že gl/hyper state z Mac mini nie sú v repe. Pred hlavičkou overiť
  na Mac mini, inak hrozí neskoršie navýšenie N a pád DSR.
- **A15 Bonus za ekonomický dôvod** nedostane prakticky nikto: zdroj musí byť publikovaný **pred naším prvým pohľadom na dáta**
  (ES videla štúdia SP500-ES, MNQ NASDAQ-STUDIUM); ORB a TSMOM práce sú staršie, ale na iných aktívach/TF — B musí doložiť,
  alebo predpovedať vedľajší jav s N = 1.
- **A16 `fvgpolarity`:** zadanie používateľa vzniklo pri obchodovaní MNQ v 2026 — teda pri pohľade na rok A/C. Formálne nie je
  štúdia, ale C môže namietnuť „inšpirácia z rok A“ (3a.3 obdobne).
- **A17 Rozpočet:** ≤ 300 konfigurácií vrátane ~30 susedov plató na kandidáta; mriežky vyššie majú 3–5 hodnôt na parameter,
  teda sa musia prechádzať Optunou (~250) + plató, nie plnou mriežkou (napr. `breakout` 3×7×6×4×4 = 2 016).

## Zhrnutie

1. Reálnu šancu na ✅ má len **ES** (L 10,7 r, k0 = 11, DSR pri N ≈ 400 chce ročný SR ≈ 0,9–1,0).
2. ES poradie: `vwapop` (N 13), `breakout` (16), `structure` (12), `nb` (16), `demo_breakout` (N neznáme), `trendlines` (48),
   `liquidity` (80), `sdzone` (160). Odporúčam najviac 4–5 (A8).
3. MNQ: `fvgpolarity` (98) a `vwapdrift` (139) majú domov MNQ s dôkazom, ale k ≈ 164 → PF ≳ 1,65 v trezore; neodporúčam.
4. BTC: `structure`, `divergence` (A13) s výhradou; MYM, MGC a 6E: **žiadny rozumný kandidát** (MGC/6E strop 🟡).
5. Vyradené: `gap` (štúdia NQ), `percoco` (ZAKLAD 1m), `ibsfvg`/`ibszones` (N ibs/ibsentry, ❌), všetky ❌ zo §7 a rodiny s N > 10⁴.
6. Blokér pred čímkoľvek: **A1** — či rodina s `legacy-*.jsonl` smie dostať novú hypotézu s ladením (POKRACOVANIE bod 3 hovorí nie).
7. Ďalšie podmienky: A2 (domov „bez_bodov“ doložiť gitom), A6/A7 (RR a koniec seansy v hlavičke), A9 (meranie režimu ES 2010–14),
   A12/A14 (N `demo_breakout` a gl/hyper state z Mac mini).
