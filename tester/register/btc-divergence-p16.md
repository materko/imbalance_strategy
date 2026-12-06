# Hypotéza `btc-divergence-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `btc-divergence`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Divergencie (port `DivergenceStrategy`, Freqtrade 2022) na BTC. Krok 3a (nová hypotéza s ladením) podľa §15. Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/103_B_hlavicky_ostatne.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Divergencia ceny a viacerých oscilátorov pri pullbacku v trende Supertrendu značí vyčerpanie protipohybu.

## Zdroj
Port Freqtrade `DivergenceStrategy` (2022), commit `324a68ba0` (11. 9. 2026); defaulty = posledný naladený config `config_div_btc_15m.json` (A13).

## Domovský trh (krok 3a.6)
**BTC — dôkaz z gitu a configu:** commit `324a68ba0` pridal jediný profil `divergence/configs/binance_btcusdt_15m.json`; defaulty z BTC 15m.

## Štúdie a výskumy
**Defaulty vznikli ladením** pôvodnej stratégie (A13, po behu) → **§15 (rozhodnutie používateľa 6. 12. 2026: všetky stratégie sa ladia):** rodina ide ako hypotéza s ladením od ZAKLAD_BTC. N rodiny = **16** (`legacy-divergence.jsonl`) + neznáme ladenie pôvodnej stratégie. Kľúč je v `k0` trezoru B BTC.
- N rodiny (§15): `legacy-divergence`
- Príbuzné hypotézy (§15): `btc-divergence`

## Východisko (krok 3a.1)
`tradebot/strategies/divergence/configs/ZAKLAD_BTC.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `divergence/configs/ZAKLAD_BTC.json` 7e388c9c78f456fa707ea3df9f86cd1949c006a3; `divergence/config.py` blob 43bf9655fafc31e4a4dc7c48325961631d68e190; `divergence/engine.py` blob c5a7c0d53b2d96853c2b98cb5e5eed20daec5149
(posledný commit config/engine 0cce8cc4a). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_BTC + odchýlky):
1. `timeframe` {5m, **15m**, 30m};
2. `prd` 3–7, krok 2 (**5**);
3. `slAtrMult` 2,0–4,0, krok 0,5 (**3,0**);
4. `stMult` 3,0–5,0, krok 0,5 (**4,0**);
5. `rsiLongMax` 50–70, krok 5 (**60**).
Cieľ nie je (`rrRatio` 0, výstup `trendExit`) → pravidlo RR 0,5–2,0 overí C z obchodov kandidáta.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
btc-divergence --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
BTC (Binance `btcusdt_binance`).

## Obdobie L
BTC L 2019-09-08 – 2022-09-30 (§1; `--timerange 20190908-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2019 (4 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; RR obchodov v 0,5–2,0 (pravidlo výberu); bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B BTC 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k0 = 157 (k_eff BTC necommitnuté → platí k); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ETH (`RELATED`), prahy v ATR sa neprepočítavajú; PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
Výber indikátorov `div*Long/Short`, `minDivsLong` 1, `minDivsShort` 2, `zoneFilter`, `pullbackFilter` = true, `trendExit` = true, `rrRatio` = 0, `htfMinutes` 60/240, `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 200
- `enableTrailing` = false — predvoľby testov „bez trailingu“ (§0); vypne aj zámok zisku `beActivationPct`

Sizing: BTC sa obchoduje v zlomkoch → 500 $ nič nezahodí. **Kontrolný beh dal 1 obchod za 3 mesiace** (~4/rok) → kandidát (≥ 50/rok, §16) pri ZAKLADe nevznikne; očakávaný výsledok ⏳.
Kontrolný beh sizingu (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, riziko bez stropu, fill v2, bez `--hypothesis`, bez `--peek`): `20261206-143132-9c387c` (BTC 1–3/2021, Freqtrade). Nie je pokus tejto hypotézy; ostáva v histórii.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým pohľadom na dáta (A15).

## Označenie výsledkov
Najviac 🟡: kľúč `divergence` je v `k0` trezoru B BTC a defaulty vznikli ladením (§15); ✅ len cez trezor C.

**Očakávané ⏳ (104_A bod 7):** pri ZAKLADe ~4 obchody/rok (1 za 3 mesiace) < 50 (krok 4, §16); používateľ chce výsledok vidieť, preto sa zadá.

## Iný režim
- režim BTC: iný (štvrťroky mimo IQR L 4.6842–5.6018 %: 2022Q4, 2023Q1, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q3, 2024Q4, 2025Q1, 2025Q2, 2025Q3; pokles B 28.1 % / L 72.7 %; tester.register regime 2026-12-06)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
