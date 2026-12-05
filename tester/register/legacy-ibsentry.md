# Hypotéza `legacy-ibsentry` (legacy, krok 10)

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
ES, MNQ, MYM

## Obdobie L
ES: 20150101-20250904; MNQ: 20190505-20221001; MYM: 20190602-20221001 (bez trezoru, roka A a C; krok 1 na posledných 8 týždňoch L)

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
- `ibsentrynet` MNQ/USD 3m, profil `SMERNICE_CS_IBS_Entry_Zone_1` (sha256 `be3051ba562960ab`): config_id: `58cfb700067240f7`
- `ibsentrynet` MNQ/USD 3m, profil `SMERNICE_CS_IBS_Entry_Zone_2` (sha256 `7c06de725b142397`): config_id: `a776849f8132aaea`
- `ibsentrynet` MNQ/USD 3m, profil `SMERNICE_CS_IBS_Entry_Zone_3` (sha256 `abb80f47582741d5`): config_id: `b77dc6fddc92486e`
- `ibsentryneteod` MNQ/USD 3m, profil `SMERNICE_CS_EOD_IBS_Entry_Zone_1` (sha256 `3abc5949928fb9f5`): config_id: `936bf7e87bcdc3cb`
- `ibsentryneteod` MNQ/USD 3m, profil `SMERNICE_CS_EOD_IBS_Entry_Zone_2` (sha256 `c9b5668043859345`): config_id: `28bd8daa297935fe`
- `ibsentryneteod` MNQ/USD 3m, profil `SMERNICE_CS_EOD_IBS_Entry_Zone_3` (sha256 `f332619c9a4250ca`): config_id: `4191e1691a159149`
- `ibsentryesnet` ES/USD 3m, profil `PRESIEL_SMERNICAMI_IBS_EZ_ES_1` (sha256 `9fa010a5a1741222`): config_id: `8c67556fcffcfc25`
- `ibsentry` MNQ/USD 3m, profil `PRESIEL_SMERNICAMI_IBS_Entry_Zone_1` (sha256 `55a6b70a982061dc`): config_id: `4d635f34392cfa7c`
- `ibsentry` MNQ/USD 3m, profil `PRESIEL_SMERNICAMI_IBS_Entry_Zone_2` (sha256 `c3ed742effb1f882`): config_id: `d5133f3c4af33858`
- `ibsentry` MNQ/USD 3m, profil `PRESIEL_SMERNICAMI_IBS_Entry_Zone_3` (sha256 `badd9938cd6d1ab7`): config_id: `7f51e9fa03c63667`
- `ibsentrymymnet` MYM/USD 3m, profil `PRESIEL_SMERNICAMI_IBS_EZ_MYM_1` (sha256 `baff87be1c078156`): config_id: `1dc2fa0f92cf715a`
- `ibsentrymymnet` MYM/USD 3m, profil `PRESIEL_SMERNICAMI_IBS_EZ_MYM_2` (sha256 `2bb163d462150833`): config_id: `f9bfd5ced28a1c31`
- `ibsentrymymnet` MYM/USD 3m, profil `PRESIEL_SMERNICAMI_IBS_EZ_MYM_3` (sha256 `b83a2f62b0b08a52`): config_id: `135d40cb1032cb9a`
