# Pokračovanie: od hotového kódu SMERNICE V2 po spustenie testov

> **Aktuálny stav a ďalší postup (7. 12. 2026): [STAV_2026-12-07.md](STAV_2026-12-07.md)** — prečítaj najprv.

*Stav 30. 11. 2026, commit `1e31d8472` a novší. Píše sa pre kolegu aj pre Claude na inom zariadení: kto to číta,
nech ide po bodoch, nič nepreskakuje a každú prácu dá cez kontrolu A → B → C.*

> **5. 12. 2026 — automat smernice (§13 bod 6).** Nová hypotéza s ladením (napríklad es-structure, es-vwapop,
> mnq-fvgpolarity, mnq-vwapdrift) už nejde po bodoch tohto súboru ručne.
> - Hlavička je v `tester/register/<hypotéza>.md`, schválená používateľom a commitnutá.
> - Zadanie: `python -m tester.smernica submit <hypotéza> --header tester/register/<hypotéza>.md` alebo webapp Hub →
>   **Zadať do automatu**. Automat spraví kroky 1, 3, 4, 5, 6, 9, 8a, 8c, 8b a stav, commitne register a pošle výsledok.
> - Automat beží v procese hubu: hub riadi kroky a drží stav, výpočty počítajú headless agenti
>   ([docs/HUB.md](../../HUB.md), „Automat smernice“). Kroky pracujú s registrom na disku hubu; do gitu ho pošle jedno vlákno hubu deploy kľúčom.
> - Tento súbor ďalej platí pre legacy (krok 10), publikované hypotézy (T6) a rozhodnutia používateľa nižšie.

## 0. Najprv si over stav (Claude to urobí sám)
1. `git pull` v `~/IBS` (rola `developer` v `.ibs-role`), potom reštart webapp a overenie 154 stratégií
   v `/api/meta` proti registru stratégií.
2. Prečítaj: `docs/SMERNICA_TESTOVANIA.md` (SMERNICA V2, podpísaná 27. 11. 2026), `docs/REGISTER.md`,
   `README.md` „Kde sme“, tento súbor a `docs/audity/2026-11-27-smernica-v2/ZADANIE_IT.md` (U1–U12 a stav).
3. Over, že testovanie stojí: na Mac mini existujú `.nightsearch/gl_paused` a `.nightsearch/dash/V2_cakam`, na hube
   nebeží nič. Kým nie je bod 6 hotový, nič z toho nezapínaj.
   *4. 12. 2026:* `gl_paused` (27. 11.) aj `dash/V2_cakam` (27. 11.) na Mac mini existujú; nič nezapnuté.
4. Ostrý stroj **nas-win11 sa nedotýka**. Žiadne nasadenie naživo bez výslovného súhlasu používateľa.

## 1. Čo je hotové
- Kód SMERNICE V2 (U1–U12) prešiel kontrolou A/B/C (`32`–`41_*.md` v tomto adresári):
  - fill v2 je predvolený všade a vstupy v deň rolovania sa zahodia;
  - register so stavom ✅🟡⏳⚠❌, trezor a rok A raz na konfiguráciu, brány DSR, PBO, haircut a Sortino;
  - walk-forward, plató V2, portfólio krok 11 a webapp so stĺpcami V2;
  - denný stop −4 % v EA, exekútore a NT.
- Webapp má pri každej stratégii len základné profily `ZAKLAD_<trh>`. Stratégia pre jeden trh (`StrategySpec.market`)
  má len svoj. Výsledková stránka je prázdna, staré výsledky sú v archíve.
- Výsledky fill v2 (`docs/merania/2026-11-30-fill-v2.md`): CFD stratégie s malým cieľom sú po nákladoch stratové
  (nyvaesnet US500 PF 0,49, ibsentrynet US100 0,77).

## 2. Rozhodnutia, ktoré čakajú na používateľa (spýtaj sa, nerozhoduj sám)
1. ✅ *30. 11. 2026:* miesto registra je `tester/register/` (v gite), nie `.nightsearch/register/` zo zadania. Schválil používateľ.
2. SMERNICA §1: zoznam stratégií, ktoré v deň rolovania obchodujú normálne (liquidity, sdzone, mtkzone, orb, ibs).
   Schváliť, alebo im doplniť príznak `prior_session`.
   *30. 11. 2026 zmerané* ([docs/merania/2026-11-30-skip-roll-hranicne.md](../../merania/2026-11-30-skip-roll-hranicne.md)):
   liquidity a sdzone bez vplyvu, mtkzone v okne horšia (spolu t −2,33). ✅ Príznak `prior_session` dostala `mtkzone` a jej kópie, schválil používateľ 30. 11.
3. Ktoré stratégie a trhy sa testujú ako prvé. Je to výber hypotéz do bodu 4.
   *30. 11. 2026:* NOA aj SPRÁVY sú legacy (§2, krok 10), bežná hypotéza s ladením na nich nejde. Prvá je
   **T6 `noa-clanok`** (NOA podľa článku, §7): hlavička `tester/register/noa-clanok.md`, kód `cli run --published`
   (`docs/REGISTER.md`, „Publikovaná hypotéza“), kontrola A `42_A`, opravy B `43_B`, kontrola C `44_C`, opravy B2 `45_B`, kontrola C2 `46_C`, oprava D1 `47_B`. Používateľ
   rozhodol: úspech T6 = najviac 🟡, kandidát / plató / PBO sa neaplikujú, sviatky NYSE sa len zapíšu.
   *1. 12. 2026:* hlavička commitnutá (`1a9a48484`), krok 1 (parita `test_csharp_parity_noa.py`, 19 prešlo) a test E1
   hotové. **Krok 3 čaká** na porovnanie `base_noa.json` (Mac mini, `.nightsearch`) so `ZAKLAD_MNQ` do `docs/merania/`;
   pri rozdiele sa `noa-clanok` zruší. Čo treba z Mac mini naraz: [MAC_MINI_POTREBUJEM.md](MAC_MINI_POTREBUJEM.md).
   *4. 12. 2026 (Mac mini, `63_B`):* porovnanie je v [docs/merania/2026-12-04-noa-base-vs-zaklad.md](../../merania/2026-12-04-noa-base-vs-zaklad.md).
   `base_noa.json` je bajtovo zhodný s `noa/configs/mnq_databento_5m.json` a od `ZAKLAD_MNQ` (noa aj noanet) sa
   **nelíši v žiadnom z 35 parametrov** (všade predvolené hodnoty kódu, rozdiel len `_title`, `_comment`, `_timerange`);
   `base_noaes.json` = `ZAKLAD_ES` tiež. `noa-clanok` sa neruší, **krok 3 môže ísť** (potvrdí C / používateľ).
   *4. 12. 2026 (`66_A`, `67_B`):* beh `cli run --hypothesis noa-clanok` zapíše len pokus (`source: manual`); krok 3 aj
   krok 9 vidí stav **až z udalosti `robust`**: `python -m tester.robust --hypothesis noa-clanok --strategy noanet
   --profile tradebot/strategies/noanet/configs/ZAKLAD_MNQ.json --pair MNQ/USD --timeframe 5m` (bez `--save`).
   `config_id` robust = `config_id` pokusu (`b6e65025559477be`, overené). Potom ostáva ⏳ pre `walk_forward` a `sortino`.
   D2 a D8 zo `47_B` sú vyriešené lokálnym denníkom registra v `.git` a kontrolou konfigurácie pred behom
   (`49_A` → `50_B` → `51_C` → `52_B` → `53_C`). H1 a H2 sú tiež vyriešené (`54_A` až `62_C`): 8c ide z trhu
   hlavičky na trh mimo „## Trhy“ (aj CFD symboly), ETH len pre BTC.
   *5. 12. 2026 (Windows notebook):* `tester.robust` (cez hub) zapísal kroky 3, 7 a 9 (PF 1,20 na L MNQ, 762 obch,
   odolnosť prešla, DSR 0,816), pevný WF krok 6 (PF OOS 1,25, WFE 1,78, 4/4, Sortino 1,95, zámok WF v `vaults.json`)
   a 8c na L ES (PF 1,006 ≥ 0,95) — commity `8965922db`, `8c2f030f8`. **T6 (5. 12., so súhlasom používateľa,
   zámok `c56d407d9`, výsledok `727763622`, beh `20261205-023215-a985ac`): PF 1,103, 476 obch, t 0,72 < 2,0 →
   `noa-clanok` ❌**, ladená NOA ostáva legacy (krok 10). Zámok je spotrebovaný, T6 s kľúčom `noanet` sa už nepúšťa. Ďalšia v poradí
   je SPRÁVY-jadro (ES 2010–14 potrebuje kalendár správ 2010–14 a `legacy-all` z Mac mini).
   *5. 12. 2026 — rozhodnutia používateľa:* **(1)** „legacy“ (§2, ladenie zakázané) = **len profily, ktoré boli vo
   webapp k 26. 11. 2026** (`39bdf1379:tester/webapp_vyber.json`); ostatné rodiny smú ísť ako nová hypotéza s ladením
   (krok 3a, N z histórie rodiny). **(2)** Nové hypotézy: ES — `structure`, `vwapop`, `breakout`, `nb`; MNQ —
   `fvgpolarity`, `vwapdrift` (na MNQ realistický strop 🟡 pri k ≈ 165, dáta NQ 2010+ nemáme; výsledky sa vo webapp
   a na stránke zobrazia s poznámkou „chýbajú dáta: trezor MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac
   🟡“). **SPRÁVY-jadro ide na MGC** (`mgc-spravy-jadro`, nie ES): L MGC je pokrytá kalendárom od 2021, trezor B MGC
   je otvorený SPRÁVAMI → najviac 🟡, dôkaz len z C, 8c chýba SI; poznámka „chýbajú dáta: trezor MGC otvorený
   SPRÁVAMI, najviac 🟡“. Hlavičky `tester/register/{es-structure,es-vwapop,es-breakout,es-nb,mnq-fvgpolarity,
   mnq-vwapdrift,mgc-spravy-jadro}.md` (B `80_B`), čakajú na kontrolu C a schválenie; necommitnuté.
   *6. 12. 2026 — rozhodnutie používateľa (SMERNICA §15, `V2-15`, B `101_B`):* ladiť sa smú **všetky** rodiny vrátane
   legacy (NOA, IBS…) ako nová hypotéza od `ZAKLAD_<TRH>` (bez „## Krok 10“, N rodiny z `legacy-*.jsonl`) aj rodiny
   vyradené 5. 12. (bez bonusu); `legacy-*` ostávajú krokom 10. Strop 10 hypotéz/štvrťrok/trezor zrušený (kód ho nevymáha).

## 3. Register: pripraviť pred prvou hypotézou (príkazy z koreňa repa, `.venv/bin/python`)
1. ✅ *30. 11. 2026:* `python -m tester.register k0 --write` je prepočítané a commitnuté. k sa nezmenilo na žiadnom trhu
   (ES 11, 6E 154, MNQ 164, MYM 156, BTC 157, MGC 159), pribudli len počty behov v trezore. Po ďalších behoch to zopakuj.
2. `python -m tester.register legacy-all --write` zapíše N starých stratégií z histórie a stavov gl/hyper/wr/rr
   (`gl_state.json` má ~1 GB, beží dlhšie). Potom zmraz GROUPS a profily commitom.
   *4. 12. 2026 (Mac mini, `63_B` → `64_A` → `63_B` kolo 2):* rodina je jedno pravidlo `tester.register.family_root`
   (koreň = `base_key`, inak `logic_of` len pri trhovej kópii so `spec.market`, inak kľúč sám; rekurzívne) pre
   `legacy_all` aj prekryv kľúčov `_family`. Stratégie vypadnuté z registra (`nyva`, `ibret*`, `va80*`, `intraday`
   a kľúče len z archívu) sú v `DELETED_FAMILIES` s commitom odstránenia a rátajú sa aj v histórii. Predtým (kolo 1)
   sa kópie trhov ako `noaes` rátali zvlášť a 76 501 pokusov (`ibret` 7 808, `ibretmgc` 6 936, `ibretmym` 7 561,
   `nyva` 14 232, `va80` 39 964) nemalo rodinu. Suchý beh teraz: 60 rodín, N 1 926 738 = história 29 647 + automat
   1 897 091 (= celé `legacy_counts` zo `.nightsearch/archiv_pred_V2`, rozdiel 0), kľúče mimo rodín žiadne,
   žiadna `legacy-*` hypotéza ešte nemá riadok `source: legacy` (`legacy-noa` N 110 599). História sa číta raz
   (26 s). ✅ *4. 12. 2026:* `--write` zapísané so súhlasom používateľa (suchý beh pred zápisom zhodný s overeným), 60 súborov `tester/register/legacy-*.jsonl`; pri kľúči automatu mimo rodín ho kód odmietne.
   Zmrazenie: `glsearch.py` (GROUPS bez zmeny), `gldash.py` a 66 profilov `base_*.json` automatu skopírované do
   `nightsearch_kod/` (`profily/`). Snímka je stav 4. 12. 2026 (predošlá z 27. 11. je v gite, rozdiel len rok A
   z registra podľa 41_C3); zmrazí ich commit spolu so zápisom, ktorý to povie.
3. Obe zmeny commitni a pushni **pred** prvou hlavičkou. Hub overuje trezor proti svojmu klonu, takže hub potom pull.

## 4. Hypotézy: hlavička pred prvým behom (pre každú vybranú stratégiu a trh)
1. `python -m tester.register new <hypotéza>` vytvorí šablónu `tester/register/<hypotéza>.md`. Vyplň:
   - dôvod edge, zdroj, štúdie, trh a L;
   - mriežku: najviac 5 voľných parametrov vrátane TF, rozsahy v jednotke poľa;
   - pevné parametre, typ vstupu (market/limit + IBS + pin bar vopred), hranice brán, výnimku a iný režim.
2. Východisko je `tradebot/strategies/<kľúč>/configs/ZAKLAD_<trh>.json` (krok 3a). Nič zo starých profilov, archívu
   ani histórie nesmie byť východiskom (porušenie = krok 10).
3. `python -m tester.register check <hypotéza>`, potom `regime <TRH>` (iný režim do hlavičky), potom commit a push.
   Zmena hlavičky po prvom behu = nová hypotéza.
4. Hlavičku dá Claude cez A → B → C a schváli ju používateľ.
5. Do `.nightsearch/gl_hypotheses.json` (mimo gitu) zapíš `{"<kľúč>": "<hypotéza>"}`. Bez riadku automat kľúč neladí.

## 5. Priebeh jednej hypotézy (smernica, skrátene)
1. Ladenie len na L trhu (`cli hyperopt` / `cli sweep` / automat). Fill v2 a skip-roll sú predvolené, nemeniť.
2. Kandidát: krok 3 a 4 smernice, plató V2 (`cli plateau <id> --v2 --hypothesis …`),
   `python -m tester.walkforward --hypothesis …` a `python -m tester.robust --hypothesis … --strategy <kľúč>`.
   Krok 3 (PF na L pri fill v2) do stavu zapíše **len `tester.robust`** (udalosť `robust`); `cli run --hypothesis`
   zapíše iba pokus a stav z neho krok 3 neberie.
   Legacy (krok 10): `python -m tester.legacy_gate verdicts --apply` (§7), `plan` / `headers --write` / `run
   --profiles <zoznam> --jobs N` — kroky 1, 3, 9 a T2 na L, najviac 🟡; trezor ani C sa nepúšťajú.
3. Trezor raz: `cli run --hypothesis … --vault B` (jednorazový token, len z vlastného stroja, nie cez hub),
   potom `python -m tester.vault <beh> --hypothesis …`.
4. Rok A len ako kontrola: `cli run --hypothesis … --year-a`. Nikdy sa podľa neho nezoraďuje.
5. Stav: `python -m tester.overfit status <hypotéza> --profile …`. ✅ len s trezorom ✅, rokom A a podpisom
   `python -m tester.register sign <hypotéza> --by <meno>` (interaktívne, robí človek).

## 6. Zapnutie automatu (len so súhlasom používateľa, po bodoch 3 a 4)
1. Over, že `gl_hypotheses.json` obsahuje len schválené hypotézy s commitnutou hlavičkou.
2. Zmaž `.nightsearch/gl_paused`. Automat ladí len na L, nič na trezore ani v roku A, nič neschvaľuje.
3. Ranné nahrávanie: `.nightsearch/dash/V2_cakam` nechaj, kým používateľ nepovie. Zápis do webapp (`--apply`) pôjde
   len so súborom `.nightsearch/dash/V2_apply_povolene`, ktorý vytvorí používateľ.
4. Hub: MacBooky nikdy neprijímajú výpočty. Veľkú dávku zadávaj s `--plan-total`.

## 7. Pred ostrou prevádzkou (oddelené od testovania)
1. ✅ *30. 11. 2026, kontrola prekladu na Windows notebooku (nič sa neinštalovalo):* všetkých 44 EA a skriptov z repa
   sa preložilo v MetaEditore bez chýb a varovaní (dočasný strom s `/inc`). `python -m tradebot.adapters.ninjatrader check`
   preložil jadro, adaptér, AddOn a 41 šablón proti DLL NinjaTradera. Na cieľovom stroji ostáva `install` a F5
   v NinjaScript Editore (bod 3).
2. Na deme prejsť kroky 7b–7d z `docs/DAILY_STOP.md` a chart stratégiu NT vyskúšať na Sim101.
3. Aktualizovať mimo seansy: hub (v logu over migráciu denného stopu), DLL v8, preklad EA, agenti (`docs/MT5.md`).

## 8. Známe medzery (nesťahovať bez súhlasu)
- ✅ *13. 12. 2026:* skoky pri rolovaní doplnené zo surového exportu Databento (`--rolls-only`): MYM 30 z 30,
  MGC 83 z 83, MNQ 30 z 30 (aj roll 2026-09-15). Všetky `from` sedia, jump 0,993–1,021 (MGC najviac +2 % pri rolle cez dva mesiace).
- Skoky pri rolovaní 6E (0 z 66) chýbajú: surový export `6E.FUT` (ohlcv-1m, 2010-06 až 2026-09) nie je na stroji.
  Treba ho a `./bento-import.sh <export> --symbol 6E --rolls-only`.
- ✅ *13. 12. 2026:* kalendár správ `tester/calendar_us.json` má FOMC, CPI a NFP od 2010; ES trezor 2010–2014 a staršie US500
  majú okno správ fill v2. Kalendár SPRÁV (`tradebot/strategies/spravy/calendar.json`) ostáva od 2021.
- CFD hypotézy dostanú najviac 🟡, kým nebude zmerané bid/ask u brokera. BTCUSD CFD nie je vo fill v2.
- Analytika `catalog_report` a IB štatistika trhu nie sú backtest na trezore, preto nemajú zábranu.
- Testy: `test_entry_confirm` ×4 (kópie trhov dedia vstupný model predlohy) a `test_kalendar_pokryva_buducnost`
  (RETAIL 2027 z harmonogramu OMB) sú 30. 11. opravené. `test_live_journal`, `test_ninjatrader_tools` a `test_host_pull`
  na Windows prechádzajú. Na Macu padajú pre chýbajúci Pillow / pywinauto a stav stromu.

## 9. Pravidlá práce (od používateľa)
- Každá práca ide cez A (námietky) → B (opravy) → C (finálna kontrola). Zvyšky sa dorábajú v ďalšom kole, kým C nepovie áno.
- Používateľovi písať krátko a vecne, kritické veci a blokéry povedať na začiatku.
- Pine nikdy do repa. Tokeny ani telefón nikdy do gitu, iCloudu ani pamäti. Behy sa nemažú hromadne bez archívu.
  RR nikdy pod 0,5.
