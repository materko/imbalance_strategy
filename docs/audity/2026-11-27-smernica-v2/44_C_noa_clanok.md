# 44_C — finálna kontrola hlavičky `noa-clanok` a kódu publikovanej hypotézy (T6)

*Kontrolór C, 30. 11. 2026. Predmet: necommitnutá hlavička `tester/register/noa-clanok.md` a necommitnutý diff
v `tester/register.py`, `tester/overfit.py`, `tester/robust.py`, `tester/webapp/cli/run.py`, `parser.py`, v testoch
a v dokumentácii (HEAD `d0afe8c83`). Podklady: námietky `42_A_noa_clanok.md`, opravy `43_B_noa_clanok.md`. Štyri
rozhodnutia používateľa z 30. 11. beriem ako dané a overoval som len, či sú zapracované presne. Nič som neopravoval
ani necommitoval. Sondy som púšťal len v dočasnom registri (`tempfile`), nie v `tester/register/`.*

## Námietky A

| A | stav | poznámka |
|---|---|---|
| A1 | **čiastočne** | Je hotové: `--published` (okno z hlavičky, len lokálne, fill v2, skip-roll nie off), zámok raz (`vaults.json` `published[H]`, overená aj HEAD verzia), token sa spotrebuje v `check_run_request(consume=True)` a zapíše sa `published_run`, spálenie s menom hypotézy dá k MNQ B 164 → 165, `published_result` je nemenná, rok A aj trezor B tej hypotézy sa odmietnu, hub tiež (`local_peeks=False`), C sa odmietne. Webapp API (`api/runs.py`) aj `runner.period_guard` idú cez tú istú `check_run_request`, takže obísť sa to nedá. **Ostáva diera v (d):** ❌ z T6 sa dá skryť inou konfiguráciou (C1) a T6 sa dá pustiť s inou konfiguráciou než tou z hlavičky (C2). |
| A2 | vyriešená | `n_trials(rows, published_n)` dá N = 3 pri jednej konfigurácii, overil som `status`, `context` aj `robust`. `legacy` ani `from_study` sa nezapínajú. Malá diera: zdroj `legacy` sa pre publikovanú hypotézu pripustí (C4). |
| A3 | vyriešená | `## Výnimka` = „Žiadna…“, `header_flags` dá `few_trades = False` (overené). |
| A4 | čiastočne | V hlavičke sú vymenované všetky brány so zdrojom aj hranicou. `gates(no_search=True)` dá kandidáta, plató a PBO do `na` presne podľa rozhodnutia 2 (HARD `pbo`/`plateau` sa tak nevyhodnotia). **Krok 6 (WF) a Sortino z WF OOS sa však dnešným `tester.walkforward` spustiť nedajú** (C6), takže stav ostane ⏳ navždy. |
| A5 | vyriešená | Dôsledok úspechu je zapísaný vopred a kód ho dodrží: prešiel → 🟡, ✅ len pri trezore C ✅ a podpise, nebežal → ⏳, neprešiel → ❌ (aj pri chýbajúcich bránach). Výhrady C1, C4 a C5. |
| A6 | vyriešená | `record_published` počíta t cez `vault.t_stats(r_multiples, months_of(okno))`. `months_of(20240601-20260904)` = 28 mesiacov, takže t = min(t obchodov, t mesačné). Na behu `bec4c1` som overil, že R ide spočítať zo všetkých 762 obchodov (`initial_stop_loss_abs` = poistka 1 %). |
| A7 | vyriešená | Fakty sedia: `22c669` PF 1,135 / 206 obchodov, `6494ad` PF 1,132 (archív), `bec4c1` PF 1,204 / 762, `1a84b9` PF 1,006 / 2 414 (rovnaké parametre ako `ZAKLAD_MNQ`), `fill_report` 1,31 / 1,26 / 1,20. Prešiel som celú históriu aj archív: inú konfiguráciu s predvolenými parametrami na okne T6 nenašlo. Drobnosť je v C8. |
| A8 | čiastočne | Doklad o `ba5b5c371` sedí. Veta o `base_noa.json` je však nevykonateľná bez porušenia pravidla hlavičky (C7). |
| A9 | vyriešená | Odchýlky 1–9 sú zapísané, sviatky NYSE presne podľa rozhodnutia 3. |
| A10 | čiastočne | `--fill v2 --skip-roll auto` sú v príkazoch. Zámok je však len lokálny súbor a PF sa vypíše hneď po behu. Postup commituje `vaults.json` až potom (C9). |
| A11 | vyriešená | Všetkých 5 blob id sa zhoduje s `git rev-parse HEAD:<cesta>`. `config.py` aj `engine.py` majú jediný commit `ba5b5c371` (16. 10. 2026). |
| A12 | bez zmeny | Len poznámka, v poriadku. |

## Nové nálezy C

| č. | BLOKUJE | kde | popis | návrh |
|---|---|---|---|---|
| C1 | **áno** | `tester/register.py:1516` (`context`, filter `published_result` podľa `config`); `tester/overfit.py:402, 426`; `tester/robust.py:434` (`--timeframe` predvolené 3m) | **Neúspech T6 sa dá zmeniť na ⏳.** `published_result` sa berie len pri konfigurácii, pre ktorú sa stav počíta, a to je bez `config` posledná udalosť `robust`. `record_robust` konfiguráciu nekontroluje. Sonda: T6 na `ZAKLAD` 5m neprešiel → stav ❌. Potom stačí `robust` toho istého profilu s predvoleným `--timeframe 3m` (alebo s iným profilom) a stav je **⏳ „chýba: …“**. Hlavička (r. 71) pritom hovorí „T6 neprešiel → ❌ hypotézy“. Stačí na to obyčajný omyl (vynechané `--timeframe 5m`), nie úmysel. Príbuzné: príznak `published` sa berie len z hlavičky. Keby sa časť `## Publikovaná hypotéza` neskôr zmazala, stav sa vráti na bežnú cestu a dá „🟡 trezor neotvorený“. | Pri publikovanej hypotéze brať neprešlý `published_result` ako ❌ **bez ohľadu na konfiguráciu**, lebo ide o stav hypotézy. Príznak `published` brať z hlavičky **alebo** zo zámku `vaults.json` (ako `_is_published`). `record_robust` a `status_of_register(config=…)` by pri publikovanej hypotéze mali odmietnuť konfiguráciu, ktorá nie je jej jediná konfigurácia z registra. Treba test. |
| C2 | **áno** | `tester/register.py:1272-1312` (`open_published`); hlavička r. 66 | **T6 nie je viazaný na konfiguráciu hypotézy.** Zámok si zapamätá konfiguráciu, s ktorou sa otvoril, ale `open_published` neoverí, že je to jediná konfigurácia z registra (krok 3, `ZAKLAD_MNQ` 5m). Sonda: krok 3 bežal na `{}`, T6 sa otvoril s `volMult = 0,8` a prešiel (k 166). V spojení s C1 je výsledok T6 inej konfigurácie pre stav neviditeľný: ani ❌, ani 🟡. Hlavička píše „zámok s tokenom na túto konfiguráciu“, čo kód nezaručuje. | `open_published` má vyžadovať, aby `config_id` bola jediná konfigurácia z `attempts` (BUDGET_SOURCES), čím sa zároveň vynúti poradie krok 3 → T6. Alternatíva je porovnať ju s `config_of` profilu z „## Pevné parametre“. Treba test. |
| C3 | nie | `tester/register.py:1287` (`open_published`); `guard_run` peek | **„Raz“ platí len v rámci jednej hypotézy.** (a) `--peek` bez hypotézy na okne T6 s `noanet` prejde (+1 k) a `open_published` ho potom nezistí. Dá sa teda pozrieť a až potom spustiť „prvý“ T6. (b) Kópia hlavičky pod iným menom (`noa-clanok2`) môže pustiť T6 na tom istom okne a s tou istou konfiguráciou znova, s tou istou miernou hranicou t ≥ 2,0. Proti tomu dnes stojí len postup A → B → C. | `open_published` má odmietnuť, ak `vaults.json` (aj HEAD) obsahuje pozretie toho trhu, ktoré prekrýva okno a má spoločný kľúč, alebo `published` inej hypotézy na tom istom trhu a okne s tou istou `config_id` či kľúčom. |
| C4 | nie | `tester/register.py:1024` (`append`, podmienka `src in BUDGET_SOURCES`); `tester/overfit.py:412` | Pre publikovanú hypotézu prejdú zdroje `legacy` a `study`. Sonda: riadok `legacy` s n 10 dá N = 13 a zapne vetvu legacy, ktorá dá **🟡 ešte pred behom T6**. Rozhodnutie hovorí „nebežal → ⏳“. Treba na to úmyselný zápis. Dokumentácia („len ručný beh jednej konfigurácie“) nesedí. | V `append` pri publikovanej hypotéze odmietnuť každý zdroj okrem `manual` a `wf`. |
| C5 | nie | `tester/overfit.py:426-432` | Vetva `published` dá ✅ bez pravidla „8c iný typ trhu PF < 1,05 → 🟡“ (r. 439), ktoré bežná cesta má. Týka sa to až trezoru C. | Vetvu presunúť za kontrolu `weak`, alebo ju v nej zopakovať. |
| C6 | nie (pred krokom 6 áno) | `tester/walkforward.py:221-228`; hlavička r. 79, 141 | **Krok 6 sa nedá spustiť.** `tester.walkforward` chce aspoň jeden `--param` a jeho meno musí byť v „## Mriežka“. Tá je „Žiadna“, takže WF neprebehne a `walk_forward` aj `sortino` (povinné, HARD) ostanú `None`. Úspech T6 tak dá navždy ⏳, nie 🟡. Bezpečnosť to nenarúša (zlyhá to bezpečne), ale postup sa nedá dokončiť. | Doplniť režim WF bez reoptimalizácie (pevný profil, len OOS kúsky 18/6, rovnaké brány) a v hlavičke napísať úplný príkaz. Kód sa smie doplniť aj po commite hlavičky. Hlavička už „bez reoptimalizácie“ uvádza, takže netreba novú hypotézu. |
| C7 | nie (text pred commitom) | hlavička r. 23-24 | „Rozdiel [`base_noa.json`] proti `ZAKLAD_MNQ` sa **doplní pred behom T6**.“ Krok 3 je prvý beh a T6 ide až po ňom, takže dopísanie do hlavičky po kroku 3 je podľa r. 3 nová hypotéza. Veta je nejednoznačná. | Porovnať ešte pred commitom, alebo napísať: „porovnanie sa zapíše do `docs/merania/…` (nie do hlavičky) pred krokom 3. Ak sa líši, `noa-clanok` sa uzavrie a ide nová hypotéza.“ |
| C8 | nie | hlavička r. 33-42 | 16. 10. bežali na roku A aj susedné varianty: `ef62ed` `volMult` 1,25 (PF 1,265), `5759e7` bez `trailVwap` (PF 1,096) a 17. 10. `da16dc` `volMult` 1,25 na 20250904-20260904 (PF 1,135). Predvolená hodnota sa ponechala, hoci sused mal vyšší PF, čo podporuje tvrdenie „nevyberalo sa“. Patrí to však do zoznamu toho, čo sa videlo. | Dopísať jeden riadok. |
| C9 | nie | hlavička r. 144-147 (Postup 5); `cli/run.py` (`record_published` hneď po behu) | Zámok a spálenie sú pri vyhodnotení len v pracovnom strome a PF sa vypíše hneď. Vrátenie `vaults.json` a `noa-clanok.jsonl` pred commitom by umožnilo druhý pokus. Trezor má rovnakú slabinu a rieši ju postupom. | V postupe zapísať commit a push zámku pred behom, alebo pridať `--published --open-only` (otvoriť → commit → beh). Inak aspoň vypísať upozornenie ako pri trezore. |
| C10 | nie | `tester/register.py:1315-1345` (`record_published`) | Na rozdiel od `vault.check_run` sa neoverí `fill == v2`, `skip_roll != off`, stav behu `done` ani značka v poznámke. Výsledok sa len zapíše. CLI to vynúti pred behom, ale beh cez webapp API s tokenom z `vaults.json` alebo spadnutý beh by sa zapísal (spadnutý ako ❌ s 0 obchodmi). | Rovnaké kontroly ako v `vault.check_run`. Pri spadnutom behu odmietnuť a nezapísať ❌. |

Overené bez námietky: `guard_run(published=True)` pustí len presné okno a trh zo zámku. Beh s `--hypothesis` bez
`--published` na okne T6 padne v `check_search` (len L). `--published --remote` aj hub odmietnu. `BacktestRunner`
spotrebuje token raz, druhý beh dá „už bežal“. Dávky a prehratia (`batches.ORIGIN_TAGS`) `register_info` nededia.
Cesty vault, rok A, 8c, peek, legacy a štúdie sú bez publikovanej časti nezmenené: `n_trials` / `n_eff` bez
`published_n` počítajú po starom, `append` sa mení len pri `published_n`, `gates` bez `no_search` má `na = []`
a `status` bez `published` ide pôvodnou cestou, čo potvrdzujú existujúce testy. Spálenie sa do `k_of` zapisuje
správne (peek so `zones` [B, A] a kľúčom). `published_result` je nemenná, druhý zápis s iným PF sa odmietne. Hlavička
sa parsuje bez problémov.

## Testy a lint

- `pytest -q tester/tests/test_register.py tester/tests/test_overfit.py tester/tests/test_webapp_period_guard.py
  tester/tests/test_hub.py tester/tests/test_walkforward.py tester/tests/test_webapp.py`: **273 passed**, 2 varovania
  (deprecation starlette/httpx).
- `ruff check .`: **All checks passed**.
- Hlavička: `header_problems` = `[]`. `header_published` = {timerange 20240601-20260904, n 3, pf_min 1,1, t_min 2,0,
  trades_min 200}. `header_flags`: economic False, few_trades False, limits {}, published ako vyššie.
- Fakty: blob id `noa/config.py` 4039aa7e…, `noa/engine.py` abdea94b…, `noanet/config.py` ad231572…,
  `ZAKLAD_MNQ.json` c1ae653f…, `fill_v2.json` 41707307… sa zhodujú s `git rev-parse HEAD:<cesta>`. `ba5b5c371` je
  16. 10. 2026. k MNQ B je dnes 164, po T6 bude 165. `c_from` MNQ ešte nie je zapísané (P7), okno T6 = zóny B a A.
- Sondy C1–C4 som spúšťal v dočasnom registri skriptom v scratchpade, nie v repozitári.

## Dokumentácia

`docs/REGISTER.md` („Publikovaná hypotéza“, tabuľka pravidiel, príkazy), `SMERNICA_TESTOVANIA.md` §11 a
`POKRACOVANIE.md` bod 3 s kódom súhlasia, až na tri vety, ktoré kód dnes nezaručuje:

- „token na konfiguráciu“ a „zámok … na túto konfiguráciu“: konfigurácia hypotézy sa neoverí (C2),
- „Register pripustí len ručný beh jednej konfigurácie“: `legacy` a `study` prejdú (C4),
- „ostatné brány platia (… WF …, Sortino z WF OOS)“: WF sa nedá spustiť (C6).

`CLAUDE.md` („predvolené ostáva v1“) B správne len nahlásil.

## Verdikt

**Nie, treba ďalšie kolo B.** Blokujú C1 a C2. Neúspech T6 sa dá bežným omylom (predvolený `--timeframe 3m`
v `tester.robust`) alebo inou konfiguráciou zmeniť z ❌ na ⏳ a T6 sa dá pustiť s inou konfiguráciou ako krok 3. To
je presne rozhodnutie 1 a námietka A1(d). Obe opravy sú malé (filter v `context` a `status`, kontrola konfigurácie
v `open_published`, každá s testom). V tom istom kole odporúčam opraviť text C7 (hlavička sa po commite meniť nesmie),
doplniť C8 a C9 a lacné poistky C3, C4 a C10. C6 (WF bez reoptimalizácie) nemusí byť pred commitom hlavičky, ale musí
byť hotové pred krokom 6. Po oprave stačí C overiť len C1–C4, C7 a C10.
