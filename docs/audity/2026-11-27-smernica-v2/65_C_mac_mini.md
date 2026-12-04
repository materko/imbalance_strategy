# 65_C — finálna kontrola 63_B (kolá 1–2) proti 64_A (Mac mini, 4. 12. 2026, Kontrolór C)

Overené sám:
- family_root (base_key, inak logic_of len so spec.market, rekurzívne, aliasy) sedí so SMERNICOU 3a.8 (kópia `<predloha><trh>[net|eod]`, mtkorb→orb15) a REGISTER.md:71 (rodina ibsentry = ibsentry, ibsentrynet, ibsentryneteod). ibsentry/vwaporb/ibszones/ibsfvg samostatné, sdeur/spravy vlastné. A4 vybavené.
- k0 bez --write: ES 11, 6E 154, MNQ 164, MYM 155, BTC 157, MGC 158. Kód HEAD (pred zmenou) dáva bajtovo to isté → zmena _family k neovplyvnila (_family sa používa len v prekryve publikovaných testov/peekov, initial_k ho nevolá). vaults.json (30. 11.) má MGC 159, MYM 156: posun o −1 je starší (menej behov v trezore: 1712→1708, 454→448), nie B; uložené k je vyššie = prísnejšie, ok. k0 --write teraz nespúšťať (k by kleslo bez vysvetlenia).
- DELETED_FAMILIES: 6c8109696 (NYVA_SPEC z registra), 39bdf1379 (ibret*), b334c0905 (va80, va80net), 910335f5a (intraday) — commity sedia. Nekompletné: chýbajú ibretmgcnet, ibretmymnet (39bdf1379) a nyvashape (6c8109696); história 0 behov, automat ich nemá → dnes bez vplyvu, doplniť pri commite (nie blokujúce).
- legacy-all bez --write, --state-dir .nightsearch/archiv_pred_V2: výstup bajtovo = legacy_all_k2.txt; N 1 926 738 = história 29 647 + automat 1 897 091 = celé legacy_counts → rozdiel 0, mimo rodín žiadne. 76 501 = súčet A2, opravené.
- pytest test_register*.py 35 passed; ruff OK.

Nové nálezy:
- C1 (skutočné riziko pri --write): s `--state-dir .nightsearch` (bez archiv_pred_V2) beží bez chyby, legacy_counts = 0 a zapísalo by len históriu (legacy-noa N 113 namiesto 110 599) — nevratne. Stráž „mimo rodín“ prázdny automat nezachytí. Príkaz musí mať presne `--state-dir .nightsearch/archiv_pred_V2`; lepšie stráž `write and not auto → chyba`.
- C2: tester/audit.json je zmenený mimo práce B (date 11-08→11-26, nocpon…) — do tohto commitu nedávať.

Verdikt:
(1) Commit: ÁNO — register.py, test_register.py, POKRACOVANIE.md, MAC_MINI_POTREBUJEM.md, merania/2026-12-04-noa-base-vs-zaklad.md, nightsearch_kod (glsearch, gldash, profily/) s vetou „snímka = stav 4. 12.“ (A7); bez tester/audit.json. Odporúčané v tom istom commite doplniť 3 kľúče do DELETED_FAMILIES a stráž C1.
(2) legacy-all --write: ÁNO, až po commite (1), so súhlasom používateľa, automat stojí (gl_paused), presne `.venv/bin/python -m tester.register legacy-all --state-dir .nightsearch/archiv_pred_V2 --write`; pred tým znova suchý beh s tým istým --state-dir a diff proti legacy_all_k2.txt = žiadny; po ňom commit zápisov registra.

## Kolo 3
- DELETED_FAMILIES doplnené (ibretmgcnet, ibretmymnet → ibret; nyvashape → nyva, commit 4929f9510). Ochrana C1: `--write` odmietne chýbajúce stavové súbory aj 0 pokusov automatu, test `test_legacy_all_write_odmietne_prazdny_stav` (2× raises).
- pytest test_register*.py 36 passed, ruff OK; legacy_all_k3.txt vs k2: všetky N rovnaké, líši sa len zoznam kľúčov legacy-ibret a legacy-nyva.
- Verdikt: commit ÁNO (bez tester/audit.json); `--write` platí podľa bodu (2) vyššie, suchý beh porovnať teraz s legacy_all_k3.txt.
- Drobnosť (nie blokuje): komentár „nyvashape odstránená v 4929f9510“ je nepresný — ten commit zmazal len profil; z registra vypadla v 6c8109696 (`-NYVASHAPE_SPEC`), balík nebol zmazaný. Opraviť komentár pri commite.
