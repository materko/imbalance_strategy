# 74_C — Nahratie stavov kroku 10 do webapp a na stránku (kontrola práce 73_B)

*4. 12. 2026, agent C. Kontroloval som čítaním kódu a vlastným porovnaním (skript, bez zápisu); `git status` mal pred
kontrolou aj po nej rovnaký odtlačok.*

## Verdikt
- **Commit kódu: ÁNO.** Ide o `legacy_gate report`, `context` / `status_of_register(key=)` a test.
- **Commit profilov: ÁNO len pre tie, ktoré majú ísť do webapp** (pozri odporúčanie nižšie). Nie všetkých 39 + 2.
- **Zverejniť stránku (push `dash/public`): ÁNO**, ale až po súhlase používateľa. Čísla sedia s registrom a stránka je
  za heslom.
- Bez `tester/audit.json` (zmenil ho ranný automat, nie B).

## Overené
- **Stavy a čísla = register.** `legacy_gate report` som spustil znova (bez zápisu) a porovnal všetkých 41 riadkov:
  - stav aj PF na L sedia s riadkom tabuľky na stránke (`tradebot_vysledky.html`, 0 rozdielov),
  - stav sedí aj s `_title` a `_robust.status` profilu,
  - rozpis: 2 🟡 (voltbreaknet, orb15), 3 ⏳ (mtkorbnet, mag7, onbiasorb), 2 ⚠ (spravynet, spravyeurnet), 34 ❌.
  - Na stránke nie je ✅ a nie sú tam čísla roka A ani trezoru.
- **Parametre profilov sú zhodné bit po bite s `4929f9510^`.** Rozdiel je u všetkých 41 len v `_title`, `_robust` a
  `_krok10`. `_instrument` a `_timeframe` sú tiež zhodné.
  - Nič sa nezmazalo (v `git status` nie je žiadne D).
  - Z `webapp_vyber.json` nič neubudlo, len pribudli mená profilov.
- **Zmena `key` v `context` nepokazí stav iných hypotéz.**
  - Je to len záloha: `robust.get("key") or key` sa použije, keď udalosť `robust` kľúč nemá. Bez parametra `key` je
    správanie rovnaké ako na HEAD.
  - `test_overfit`, `test_register` a ostatné testy prešli.
- **`ruff check .`**: čistý.
- **pytest: 392 passed**, súbory legacy_gate, overfit, register, robust, walkforward, run_index, sweep, webapp ×4 a hub.
- **Webapp:** `/api/meta` má 154 stratégií. Tituly 33 z 41 profilov sú v `/api/strategies/<kľúč>/meta` presne ako na
  stránke.

## Nálezy (neblokujúce)
- **N1 — 8 profilov sa vo webapp ukazuje pod Python predlohou, nie pod C# kľúčom, ktorý meral register.**
  - Ide o voltbreaknet, fibomgcnet, sigmanet, sigmamgcnet, noamgcnet, mtkorbnet, ibsentryesnet a nyvaesnet.
  - Ich `_strategy` je predloha (napr. `voltbreak`), takže `/api/strategies/voltbreaknet/meta` ich nemá, má ich
    `voltbreak`.
  - Tak to bolo aj pred 27. 11. (`_strategy` je pôvodné). Napriek tomu to odporuje [[webapp-len-csharp]] a stav
    🟡 Volt Break platí pre konfiguráciu **voltbreaknet**.
  - Beh z webapp pod `voltbreak` dá iný `config_id`. Obchody sú tie isté, ale register ho nespojí.
- **N2 — `noanet` (SMERNICE_CS_NOA_1) je teraz ❌** („neprešlo: robust“, PF L 1,39). V smernici §7 bola NOA_1 naživo
  ⚠. **TKS_1 je ❌ tiež.** Používateľ to má vidieť hneď, nie len v tabuľke. Rozhoduje o Server3.

## ❌ vo webapp — odporúčanie
Platí zvyk používateľa: „do webapp len to, čo prešlo, ostatné profily z webapp preč (presunúť, nemazať)“.
Pamäť `short-commands` ho drží od 12. 10.

Odporúčam:
1. **Stránka: všetkých 41** so stavom a dôvodom. To je správa a ❌ tam patrí.
2. **Webapp: len 🟡 a ⏳**, teda 5 profilov:
   - 🟡: Volt Break, ORB 15/5 MNQ,
   - ⏳: MAG7, ON bias ORB, MTK ORB.
   - ⚠ SPRÁVY (spravynet `profil_1`) nechať len vtedy, ak beží naživo alebo to povie používateľ.
3. **❌ (34) do webapp nedávať:**
   - nepridávať ich do `webapp_vyber.json`,
   - súbory necommitovať do `tester/profiles/`, ale presunúť do `.nightsearch/dash/vyradene/profily/` (nie zmazať),
   - parametre ostávajú v gite (`4929f9510^`) a v `krok10_profily.json` + fixtures, takže sa nič nestratí.
4. Ak používateľ chce mať ❌ vo webapp ako informáciu, tak len so skrytím alebo v priečinku „Vyradené“.
   Nie medzi stratégiami na výber, lebo z webapp sa ide naživo.

Rozhoduje používateľ. Kým nerozhodne, commitnúť len kód a pri profiloch počkať.

## Poradie
```
# 1. kód
git add tester/legacy_gate.py tester/overfit.py tester/register.py tester/tests/test_legacy_gate.py && git commit
# 2. po rozhodnutí používateľa: profily 🟡/⏳ (+⚠ podľa neho) a webapp_vyber.json; ❌ presunúť do dash/vyradene/profily
.venv/bin/python -m tester.legacy_gate report --profiles docs/audity/2026-11-27-smernica-v2/krok10_profily.json   # znova overiť
# reštart webapp (port 8765 nezabíjať natvrdo) a overiť /api/meta proti registry a stránke
# 3. so súhlasom používateľa: cd .nightsearch/dash/public && git add -A && git commit -m "Obnov vysledky (krok 10)" && git push
```
