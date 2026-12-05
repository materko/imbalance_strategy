# 81_C — kontrola 5 hlavičiek krok 3a (agent C, 5. 12. 2026)

Overené zo súborov (nie zo správ B): `git show 39bdf1379:tester/webapp_vyber.json` — žiadny z kľúčov structure,
vwapop, breakout, fvgpolarity, vwapdrift nie je v `strategies`, `dole` prázdne → nie legacy (rozhodnutie 5. 12. (1)).
`tester.register check` pri všetkých 5: len „hlavička nie je commitnutá“ (očakávané).
Spoločné: rozpočet ≤ 291 ≤ 300 vrátane plató; východisko = ZAKLAD_<M> s hashmi, bez archívu/histórie (3a.1–3a.3);
hranice brán vopred podľa smernice; bonus nie (správne); iný režim meraný vopred; trailing vypnutý.

| hypotéza | voľné polia | RR / §0 | domov (3a.6) | verdikt |
|---|---|---|---|---|
| es-structure | 5 (TF, swingL, swingR, minSwingSize, rrRatio) | rr 1–2, stred 2,0 na hrane; stratégia nemá EOD/trailing | BTC, git 57f8424a3 | **ÁNO** |
| es-vwapop | 5 (TF, driftAtr, tolAtr, slAtr, rr) | rr 0,5–2; useBE/closeEOD vypnuté v defaulte | NQ, Pine r. 8 | **ÁNO** |
| es-breakout | 5 (TF, rrRatio, entryWindow, slBufferAtr, minClosePos) | rr 0,5–2; closeAtSessionEnd=false zapísaná odchýlka | NQ/NAS100, git 2db3f4980 | **NIE** |
| mnq-fvgpolarity | 5 (TF, slPoints, fvgMinSize, fvgMaxSize, tpLevel), body abs | RR nie je pole; podmienka priem. RR 0,5–2 na L inak ❌ zapísaná; poznámka „chýbajú dáta … najviac 🟡“ áno | MNQ, zadanie + git | **ÁNO** |
| mnq-vwapdrift | 5 (TF, slL, slS=slL, tpL, tpS), body abs | väzba tp/sl 0,5–2, stred 40/80 = 0,5 v hranici; closeAtSessionEnd=false odchýlka; poznámka „najviac 🟡“ áno | NQ, git 4636a1312 + video | **ÁNO** |

## es-breakout — prečo NIE
§0: hypotéza = jedna obchodná myšlienka, jeden register a rozpočet, trezor sa otvára raz na hypotézu. Prieraz
otváracieho rozsahu NY je tá istá myšlienka ako rodina ORB (`legacy-orb*.jsonl`, `legacy-flashorb.jsonl`,
`legacy-orb15.jsonl`, `legacy-vwaporb.jsonl`, `legacy-onbiasorb.jsonl`, `legacy-orbgap.jsonl`) a `tester/register/vaults.json`
už má spálenia trezoru ES pre `orb15es` a `flashorbes`. Iný kľúč a kód myšlienku nemení (zmena kódu po pozretí = pokus).
**Oprava:** buď (a) vyradiť es-breakout (trezor ES pre ORB je spotrebovaný), alebo (b) prepísať sekciu „Štúdie“ tak, že
N = breakout + celá rodina ORB (≥ 16 049), krok 8 trezor ES sa neotvára (už otvorený pre ORB) → cesta najviac 🟡 / krok 10
s poznámkou v „Označenie výsledkov“. Rozhoduje používateľ; bez toho necommitovať.

## Drobnosti (necommit neblokujú)
- mnq-fvgpolarity: podmienku „priemerné RR obchodov na L 0,5–2,0, inak ❌“ odporúčam zopakovať aj v „Hranice brán“ (krok 3/4), aby ju status bral ako bránu.
- mnq-fvgpolarity: výhrada A16 (zadanie z obchodovania 2026 = rok A/C) — pri MNQ bez vplyvu na B, rok A je len kontrola; používateľ vedome.
- Strop §2: ES 3 nové hypotézy v štvrťroku (≤ 10) — v poriadku.
