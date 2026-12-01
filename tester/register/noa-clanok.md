# Hypotéza `noa-clanok`

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Test T6 zo SMERNICE V2 §7 (P8): NOA podľa článku, bez hľadania, N = 3. Návrh 30. 11. 2026 (Claude), kontrola A
`docs/audity/2026-11-27-smernica-v2/42_A_noa_clanok.md`, opravy B `43_B_noa_clanok.md`, kontrola C `44_C_noa_clanok.md`, opravy B2 `45_B_noa_clanok.md`, kontrola C2 `46_C_noa_clanok.md`, oprava D1 `47_B_noa_clanok.md`;
schvaľuje používateľ.*

## Dôvod edge
Pohyb od otvorenia, ktorý na polhodinovej kontrole prekoná obvyklý šum danej minúty seansy (priemer |close / open − 1|
za 14 dní), signalizuje dopyt alebo ponuku, ktorú trh nestihne vstrebať, a cena zvykne v smere úniku pokračovať do konca
dňa. Výstup pod max(hranica pásma, VWAP) drží trendové dni a rýchlo uzavrie falošné úniky, preto nízky win rate a veľké
výhry v trendových dňoch. Ide o vonkajšiu publikovanú hypotézu (intradenné momentum na americkom indexe), nie o vzor
nájdený v našich dátach.

## Zdroj
Zarattini C., Aziz A., Barbon A. (2024): „Beat the Market — An Effective Intraday Momentum Strategy for S&P500 ETF (SPY)“,
Concretum Research / SSRN. SPY 2007–2024, +1 985 %, Sharpe 1,33 po nákladoch. Implementácia `tradebot/strategies/noa/`
(Python predloha) a `noanet` (C#, tie isté obchody, parita `tester/tests/test_csharp_parity_noa.py`), v TradeBote od
16. 10. 2026.

**Parametre = článok, nie naše dáta:** `noa/config.py` má jediný commit `ba5b5c371` (16. 10. 2026) a `noa/engine.py` sa
odvtedy nezmenil. Profil z toho dňa `noa/configs/mnq_databento_5m.json` nemal žiadne parametre (= predvolené hodnoty
kódu), rovnako `ZAKLAD_MNQ`. `base_noa.json` z Mac mini (`.nightsearch`, mimo repa) T6 v smernici menuje ako „presne
podľa článku“. Jeho porovnanie so `ZAKLAD_MNQ` sa zapíše **pred krokom 3** do `docs/merania/` (nie do tejto hlavičky);
ak sa v niektorom parametri líši, `noa-clanok` sa pred prvým behom zruší a ide nová hypotéza s parametrami článku.
Krok 3a.6 („k a N prísne z celej histórie rodiny“) tu neplatí: §7 T6 a koniec kroku 10 sú osobitné pravidlo pre
publikovanú hypotézu s parametrami zo zdroja (N = 3 za preklad na náš trh), lebo predvolené hodnoty vznikli pred
ladením rodiny a podľa jej výsledkov sa nemenili.

## Štúdie a výskumy
- Článok videl SPY 2007–2024 — preto `noaes` nesmie použiť trezor ES 2010–14 (§1) a T6 ide na MNQ po publikácii.
- Rodina NOA bola ladená 10/2021 – 9/2025 (legacy, 37 700+ pokusov, DSR 0,33; `05_B_odpoved2.md`) a zoraďovala aj
  podľa roka A (referenčné okná 10/2021 – 9/2026). Ladené profily sú ⚠ legacy (krok 10) a do tejto hypotézy nevstupujú.
- **Čo sa s touto konfiguráciou už videlo (zverejnené pred behom):**
  - 16. 10. 2026, profil `noa/configs/mnq_databento_5m.json` (= predvolené hodnoty) na 20250925-20260925, teda ~42 %
    okna T6 (rok A): beh `20261016-093509-22c669` (5m) PF 1,135 pri 206 obchodoch, beh `20261016-093301-6494ad` (1m)
    PF 1,132 (`tester/archive`, fill v1);
  - 30. 11. 2026 `docs/merania/2026-11-30-fill-v2.md` (`python -m tester.compare.fill_report`): noanet `ZAKLAD_MNQ` na L
    MNQ — PF v1 1,31 / v1 + náklad 1,26 / v2 1,20, 762 obchodov;
  - 30. 11. 2026 pri výbere hypotéz: `20261130-192103-bec4c1` (noanet `ZAKLAD_MNQ`, L MNQ, fill v2) PF 1,204,
    762 obchodov, a `20261130-192202-1a84b9` (noanet `ZAKLAD_ES`, L ES, fill v2) PF 1,006, 2 414 obchodov — to je
    výsledok, ktorý dá aj 8c na ES (nižšie);
  - 16. a 17. 10. 2026 aj susedné varianty na roku A: `20261016-093556-ef62ed` (`volMult` 1,25) PF 1,265,
    `20261016-093545-5759e7` (bez `trailVwap`) PF 1,096 a `20261017-104128-da16dc` (`volMult` 1,25, 20250904-20260904)
    PF 1,135 — predvolená hodnota ostala, hoci sused mal vyšší PF;
  - okno T6 6/2024 – 5/2025 (časť trezoru B) touto konfiguráciou nikto nepustil; rodina ho videla pri ladení.
  Podľa žiadneho z týchto výsledkov sa nastavenie nemenilo. Výnimka §7 T6 s tým počíta; dôkaz je preto slabší a úspech
  T6 dáva najviac 🟡 (nižšie).

## Mriežka
Žiadna. 0 voľných parametrov — jedna konfigurácia (`ZAKLAD_MNQ`, TF 5m), žiadne hľadanie, mriežka, hyperopt ani plató.
Register pripustí len ručný beh tejto jednej konfigurácie (iné parametre, TF alebo trh = nová hypotéza).

## Trhy
MNQ (Databento `mnq_databento`, front-month podľa objemu, bez back-adjustmentu). CFD US100.cash nie je súčasťou testu.

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`) — krok 3, walk-forward a odolnosť. Okno T6 je
v časti „## Publikovaná hypotéza“.

## Publikovaná hypotéza
Test T6 (§7 P8), výslovná výnimka z 8a/8b: rozhoduje jeden beh na okne po publikácii namiesto trezoru B a roka A.
- `published_timerange` = 20240601-20260904 (2024-06-01 – 2026-09-03; koniec trezoru B a celý rok A, nie trezor C),
- `published_n` = 3 (preklad publikovanej hypotézy na náš trh človekom, krok 10),
- `published_pf_min` = 1,10 — PF z `profit_abs` všetkých obchodov okna (fill v2, `--skip-roll auto`),
- `published_t_min` = 2,0 — t ako 8b (`tester.vault.t_stats`): R obchodu = zisk / (|vstup − počiatočný SL| × qty ×
  hodnota bodu), SL = poistka `hardStopPct`; okno má 28 mesiacov (≥ 24), preto t = min(t z R obchodov, t z mesačných
  súčtov R, prázdny mesiac = 0); obe musia byť ≥ 2,0,
- `published_trades_min` = 200 (sprísnenie; smernica minimum neuvádza).
Beh je raz: zámok s tokenom na jedinú konfiguráciu z registra (krok 3) vo `vaults.json`, ktorý musí byť commitnutý
**pred** behom; otvorenie zapíše spálenie trezoru MNQ B (k + 1 za kľúč `noanet`). Výsledok je nemenná udalosť
`published_result` (len dobehnutý beh s fill v2 a skip-roll auto). Rok A ani trezor B sa pre túto hypotézu nepúšťajú
a okno nesmie mať skoršie `--peek` s kľúčom `noanet` ani inú publikovanú hypotézu s tým istým kľúčom.

## Hranice brán
Stav sa počíta z registra (`python -m tester.overfit status noa-clanok`). Rozhodnutie používateľa 30. 11. 2026:
- **T6 neprešiel** (ktorákoľvek hranica vyššie) → **❌** hypotézy `noa-clanok`; ladená NOA ostáva ⚠ legacy (krok 10).
- **T6 prešiel** → **najviac 🟡** (demo, malá veľkosť). ✅ len cez trezor C (≥ 2 roky, ≥ 200 obchodov, t ≥ t_req
  trezoru C, PF ≥ 1,15) a podpis používateľa.
- **Neaplikujú sa** (jedna konfigurácia, nič sa nevyberalo): kandidát krok 4 (PF na L ≥ 1,25 — NOA má 1,204), plató
  krok 5 a PBO. Register ich pri publikovanej hypotéze vedie ako `na`, nie ako nesplnené.
- **Platia bez zmiernenia:**
  - krok 1: parita C# proti Python predlohe `tester/tests/test_csharp_parity_noa.py`, 0 rozdielov;
  - krok 3 na L MNQ, fill v2: PF < 0,95 pri ≥ 200 obchodoch → ❌, PF < 1,15 → ⏳;
  - krok 6 walk-forward V2 na L MNQ (18/6, raz) **s pevnou konfiguráciou, bez reoptimalizácie** (`tester.walkforward`
    bez `--param`): 7 kúskov po 6 mesiacov, učenie 3, 4 testovacie foldy; spojená OOS PF ≥ 1,15, WFE ≥ 0,5, ≥ 75 %
    foldov v pluse (3 zo 4); parameter sa nemení, stabilita prejde sama;
  - krok 7: DSR ≥ 0,95 pri N_eff a ≥ 0,50 pri N (N = 3 z registra), haircut (PF po haircute ≥ 1,10, SR > 0),
    break-even ≥ 2× náklad §3, test proti náhode > 95 % (doplnok), **Sortino ≥ 1,0 len z WF OOS** (krok 6);
  - 8c negatívny test na L príbuzného trhu ES alebo MYM bez zmeny parametrov: PF ≥ 0,95, inak ❌
    (`--other-market MNQ`; NOA nemá bodové prahy, len % a VWAP);
  - krok 9 na L MNQ: 2× náklad §3 PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily ATR(20) žiadny pod
    PF 0,90 a žiadny nenesie > 60 % zisku (T2 je len pre legacy, tu nie);
  - krok 11 (portfólio a prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na kontrole (`entryOrderType` = market), **bez** potvrdenia IBS / pin bar
(`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter`, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
Všetko z `tradebot/strategies/noanet/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu), TF grafu 5m:
`lookbackDays` = 14, `volMult` = 1,0, `gapAdjust` = true, `checkEvery` = 30, `lastEntryMin` = 360 (posledná kontrola
15:30 New York), `trailVwap` = true, `hardStopPct` = 1,0, `tradeDirection` = both, `maxTradesPerDay` = 10,
`weekdaysOnly` = true, `fixedQty` = true, `qty` = 1, `leverage` = 1, `entryOrderType`, `entryConfirm`, `trendFilter`,
`volFilter`, `spikeFilter`.
**Trailing (`trailVwap`) a zatvorenie o 16:00 New York sú logika článku a hlavička ich výslovne povoľuje (§0).**

Odchýlky od článku (preklad na náš trh, preto N = 3; kód sa nemení — rozhodnutie používateľa 30. 11. 2026):
1. trh MNQ (front-month bez back-adjustmentu) namiesto SPY; pri rolovaní je „včerajšie zavretie“ (`gapAdjust`) zo
   starého kontraktu;
2. `--skip-roll auto`: v deň rolovania a 1 seansu po ňom sa nevstupuje (NOA číta predošlú seansu); článok to nemá;
3. TF 5m: VWAP z 5m barov (HLC3 × objem), nie z 1m; vstup aj výstup market na zavretí baru kontroly s plnením na
   otvorení ďalšieho 5m baru a sklzom fill v2 (2 ticky); σ na kontrolách je tá istá ako pri 1m;
4. veľkosť pevne 1 kontrakt MNQ namiesto cielenia volatility (článok: cieľ 2 % dennej volatility, páka najviac 4) —
   PF v $ závisí od váh obchodov, t v R od veľkosti nie;
5. poistný stop u brokera 1 % z ceny (`hardStopPct`), ktorý článok nemá; naživo je tiež;
6. `maxTradesPerDay` = 10 zdroj nemá; pri 12 kontrolách a výstupe len na kontrole je najviac 6 vstupov za deň, strop
   neviaže;
7. futures majú seansu aj vo sviatky NYSE (MLK, Presidents, Memorial, Juneteenth, 4. 7., Labor, Thanksgiving)
   a skrátené dni; NOA v nich obchoduje (na L 5 obchodov, 3 pozície cez noc alebo víkend: 2019-07-03, 2021-11-26,
   2022-02-21; v okne T6 22 skrátených dní). Článok je vo sviatok flat. Ponechané a zapísané (rozhodnutie 30. 11.);
8. náklady a plnenie podľa fill v2 MNQ (§3), nie náklady SPY z článku;
9. `lastEntryMin` = 360 = posledná kontrola 15:30, ako v článku (kontroly 10:00 … 15:30).

Pripnutie kódu (git blob, celé): `noa/config.py` 4039aa7e732b4adca407cf524e2621a7d6cceb0c, `noa/engine.py`
abdea94b09c5b1666a4e2e9a6056ceed59841b6c, `noanet/config.py` ad231572d6c963410c25acb171dd614bb32b90dc,
`noanet/configs/ZAKLAD_MNQ.json` c1ae653f50b47230a1574eab090ec719643c186b, `tradebot/core/fill_v2.json`
41707307f637926aadd701bd1170a19e8a9c2875. C# runtime a emulátor pripína commit hlavičky (`repo_version` v `run.json`
každého behu); behy idú na commite, v ktorom je táto hlavička.

## Výnimka
Žiadna (NOA má ~220 obchodov za rok, výnimka pod 75 obchodov sa nevyužíva). Výnimka z 8a/8b je v „## Publikovaná
hypotéza“.

## Bonus za ekonomický dôvod
Žiadny. Zdroj je publikovaný pred naším prvým pohľadom (NOA od 16. 10. 2026), ale podmienka 1 (§2) neplatí: rodina NOA
mala behy dávno pred touto hlavičkou.

## Iný režim
Netýka sa: T6 neotvára trezor B. Okno 6/2024 – 9/2026 sa zapíše ako spálenie, nie ako otvorenie.

## Postup
1. Hlavička cez A → B → C, schválenie používateľom, commit a push spolu s behmi `20261130-192103-bec4c1`
   a `20261130-192202-1a84b9` (`python -m tester.register check noa-clanok`).
2. Krok 1: `python -m pytest tester/tests/test_csharp_parity_noa.py`.
3. Krok 3: `python -m tester.webapp.cli run --hypothesis noa-clanok --strategy noanet --profile ZAKLAD_MNQ
   --timerange 20190505-20221001 --fill v2 --skip-roll auto --note "noa-clanok krok 3: ZAKLAD na L MNQ"`.
4. Krok 6: `python -m tester.walkforward --hypothesis noa-clanok --strategy noanet --instrument mnq_databento
   --profile ZAKLAD_MNQ --timeframe 5m --fill v2 --skip-roll auto --out tester/sweeps/wf_noa_clanok.json` (bez `--param`).
   Krok 7 a 9 na L: `python -m tester.robust --hypothesis noa-clanok --profile noanet/ZAKLAD_MNQ --pair MNQ/USD --timeframe 5m …` (N = 3
   z registra; stav sa počíta pre jedinú konfiguráciu, iný TF alebo profil sa neráta). 8c: `cli run --hypothesis noa-clanok --other-market MNQ --strategy noanet
   --profile ZAKLAD_MNQ --pair ES/USD --timerange 20150101-20250904 --fill v2 --skip-roll auto --note "noa-clanok 8c ES"`.
5. T6 raz, dva kroky: `python -m tester.webapp.cli run --hypothesis noa-clanok --published --strategy noanet
   --profile ZAKLAD_MNQ --keys noanet --fill v2 --skip-roll auto --note "noa-clanok T6: NOA podľa článku po publikácii
   (§7)"` najprv len otvorí zámok a spálenie → **commit a push `tester/register/vaults.json`** → ten istý príkaz znova
   pustí beh (okno z hlavičky) a zapíše `published_result` (ručne `python -m tester.register published noa-clanok
   <beh>`); potom commit `noa-clanok.jsonl`.
6. Stav a podpis: `python -m tester.overfit status noa-clanok`; pri 🟡 rozhoduje o deme používateľ.
