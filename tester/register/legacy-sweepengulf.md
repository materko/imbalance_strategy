# Hypotéza `legacy-sweepengulf` (legacy, krok 10)

*Generované `python -m tester.legacy_gate headers`. Krok 10 SMERNICE V2 **bez hľadania**: legacy profil sa púšťa tak,
ako je, register pripustí len konfigurácie z „## Krok 10“. Commitni pred prvým behom; zmena po ňom = nová
hypotéza.*

## Dôvod edge
Legacy stratégia z webapp (stav k 27. 11. 2026). Dôvod edge nebol zapísaný pred ladením, preto len krok 10 (najviac 🟡).

## Zdroj
Profily z webapp pred „čistým základom“ (SMERNICA V2 krok 10 – 10 legacy rodín (crt, flashorb, ibsentry, ivb, m2, nqprec, nyva, sweepengulf, tks, vwaporb), všetky profily vo webapp k 26. 11. 2026 (39bdf1379:tester/webapp_vyber.json, hore aj dole; pôvod 4929f9510^:tester/profiles); profil pri Python aj …net kľúči len raz s kľúčom …net, IBS EZ MYM s ibsentrymymnet ako T1; MTK ORB (mtkorbnet ×3) patrí pod legacy-orb15 a je vylúčené (1m graf, ⏳ C), v zozname len na výpis; RR pod 0,5 aj z tp/sl × ATR sa nespúšťa; rozhodnutie používateľa 5. 12. 2026 (legacy sa neladia, len krok 10); verdikt ❌ zo §7 ostáva, krok 10 len informácia (--include-closed)); parametre sa nemenia.

## Štúdie a výskumy
Žiadne nové. Legacy ladenie videlo referenčné okná 10/2021–9/2026; N rodiny je v pokuse `source: legacy`.

## Mriežka
Žiadna — krok 10 bez hľadania (žiadna mriežka, hyperopt, plató ani WF ladenie). Jedna konfigurácia na profil.

## Trhy
BTC, MNQ

## Obdobie L
BTC: 20190908-20221001; MNQ: 20190505-20221001 (bez trezoru, roka A a C; krok 1 na posledných 8 týždňoch L)

## Hranice brán
Krok 10.1: krok 1 (utnutie dát a C# parita), krok 3 (fill v2, PF ≥ 1,15 na L, ≥ 75 obchodov v každom roku L), krok 9
(2× náklad, o sviečku neskôr, tercily ATR) a T2; DSR, PBO a haircut len informácia. Najviac 🟡.

## Typ vstupu a filter IBS + pin bar
Z profilu (legacy, neladí sa).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny.

## Krok 10
- `sweepengulf` MNQ/USD 30m, profil `PRESIEL_SMERNICAMI_SWEEPING_ENGULF_1` (sha256 `b6cebb1a0545a597`): config_id: `cdf0ad6c18cc28a1`
- `sweepengulf` MNQ/USD 30m, profil `PRESIEL_SMERNICAMI_SWEEPING_ENGULF_2` (sha256 `e0e1a0a5639029b7`): config_id: `702916a1d6b0dc52`
- `sweepengulfbtc` BTC/USDT:USDT 1h, profil `PRESIEL_SMERNICAMI_SWEEPING_ENGULF_BTC_1` (sha256 `0c3eb4339e17e334`): config_id: `41e4ac0ec6f77c72`
- `sweepengulfbtc` BTC/USDT:USDT 1h, profil `PRESIEL_SMERNICAMI_SWEEPING_ENGULF_BTC_2` (sha256 `2e26920a6bf54cc7`): config_id: `8d40eb6e1aa4ec97`
- `sweepengulfbtc` BTC/USDT:USDT 15m, profil `PRESIEL_SMERNICAMI_SWEEPING_ENGULF_BTC_3` (sha256 `eb1dc18aeb6fe8b6`): config_id: `dc205e9fcc5ecae2`
