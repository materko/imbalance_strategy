# 68_C — Krok 10 (legacy brána): finálna kontrola práce B (67_B) k námietkam 66_A

*4. 12. 2026, agent C. Čítanie kódu, `ruff`, pytest, `legacy_gate plan/headers/verdicts` bez zápisu (verdikty len na kópii
registra v scratchpade), `run_step1` naostro pre noanet a jss (nič nezapisuje). `git status` pred aj po je zhodný.*

## Verdikt: commit **NIE**, kým B neopraví C1 a C2. Obe opravy sú malé. Zvyšok kódu je v poriadku.

Overené, že sedí:
- **Strop legacy je 🟡.** Vetva `legacy` v `_status` nikdy nevráti ✅.
- **❌ a ⚠ zo smernice majú prednosť.** Verdikt ❌ sa vráti ešte pred bránami. ⚠ prebije všetko okrem vypočítaného ❌.
  ⏳ je strop.
- **WF je pri legacy len negatívny filter.** Neprejde → `failed` → HARD → ❌. Ak sa nemeral, na stav nemá vplyv.
- **Kroky 3 a 9 bežia len na L.** `robust` dostane `l_windows`, `check_windows` je poistka a `robust_problems` stráži
  fill v2, 2× náklad a celé L.
- **Utnutie dát (lookahead)** končí na `_ms(b)`, teda bez konca okna. Okno je vnútri L.
- **Profily ani fixtures sa nezapisujú.** Nikde nie je `--save`. `git status` sa po plan, headers, verdicts, run_step1
  ani po testoch nezmenil.
- **Register pri hlavičke `## Krok 10` odmietne** grid, hyperopt, plató, štúdiu a ručný pokus s inou konfiguráciou.
  Robí to však až pri zápise (pozri C2).
- **Rodina mtkorb → orb15 (A10) je správne.** `mtkorb` má `logic_of="orb15"` a `market` GOLD, takže je to trhová kópia
  (3a.8). Má vlastný verdikt ⏳ podľa kľúča.
- **`ruff check .`** je čistý.
- **pytest:**
  - `test_legacy_gate`, `test_overfit`, `test_register` a `test_robust`: 81 passed,
  - 12 súborov, ktoré importujú register, overfit, robust, legacy_gate alebo walkforward: 249 passed.
- **`run_step1` naostro na posledných 8 týždňoch L MNQ** (20220806–20221001):
  - noanet: lookahead OK (10 utnutí), parita noa ↔ noanet 0 rozdielov, 10 992 barov,
  - jss: lookahead OK, bez C#,
  - čas spolu 7 s.
- **Plán na množine 41** (scratchpad `legacy41.json`):
  - bez verdiktov: 37 spustiteľných, 25 rodín,
  - po `verdicts --apply` (na kópii registra, 51 verdiktov): **21 spustiteľných, 17 rodín.**

  | čo | počet | kľúče |
  |---|---|---|
  | Bežia | 21 | ibsentrynet, ibsentryneteod (⚠ do T1), noanet, noaneteod, vwapadxnet, fibomgcnet, voltbreaknet, sigmanet, spravynet (⚠), dailyopen, jss, lliqmgc, mag7, mtkzone, nocpon (⏳ strop), onbiasorb, orb15, orb15es (⚠ do T4b), orb15mgc, svp, wprmgc |
  | Nespustia sa: ❌ podľa §7 | 16 | tksnet, tksneteod, vwaporbnet, vwaporbneteod, vwapadxneteod, ibsentryesnet, noamgcnet, sigmamgcnet, nqprecmgc, crt, flashorb, ivb, ivbes, ivbmgc, m2mnq, sweepengulf |
  | Nespustia sa: iný dôvod | 4 | nyvaesnet (RR 0,473), mtkorbnet a wpres (1m graf), spravyeurnet (*) |

  (*) **spravyeurnet:** zoznam od A ukazuje na MGC `spravy/configs/profil_1`, to je chyba zoznamu. Ani so správnym
  súborom (`fixtures/profiles/spravyeur/configs/profil_1.json`) sa nespustí: kalendár je od 2021-01-01 a L 6E je od
  2016-01-03, teda je netestovateľný. Overené.

  **Príznaky v pláne:** RR mimo 0,5–2,0 (lliqmgc 3, m2mnq 3, onbiasorb 3, mag7 2,16), EOD kópie, MGC „L celé v ladení“.

## Nálezy

### Blokujúce
- **C1 — parita pri kroku 1 siaha jeden deň do trezoru alebo roku A.**
  - `step1_window` vracia koniec `b` = L + 1 deň, čo je **výlučná** hranica (`l_timerange`).
  - `run_step1` ho ako `date_to` posiela do `csharp_parity.compare`. `compare_frames` berie
    `date < date_to + 1 deň`, teda **vrátane celého dňa `b`**.
  - Dôsledok podľa trhu:
    - MGC a ES: zahrnie 2025-09-04 = **prvý deň roka A** (štvrtok, bary sú),
    - 6E: 2021-10-01 = prvý deň trezoru B (piatok),
    - MNQ a MYM: 2022-10-01 je sobota, takže dnes bez barov, ale len náhodou.
  - Poistka `zones(...) == ["L"]` to nechytí, lebo `zones` berie koniec výlučne.
  - Lookahead je v poriadku (`to_ms` výlučne).
  - **Oprava:** do parity posielať `b − 1 deň`. Test na MGC alebo ES má overiť, že posledný bar parity je < `L[1] + 1`.
- **C2 — „register pri legacy-* nepripustí hľadanie“ platí len pri zápise, nie pred behom. Tvrdenie v 67_B (A6b) je
  širšie, ako kód robí.**
  - (a) `check_run_request` pri hypotéze s `## Krok 10` nekontroluje konfiguráciu ani zdroj pred behom.
    - Pri publikovanej hypotéze to robí (47_B D8).
    - Dôsledok: `cli run`, webapp a hub s inými parametrami **prebehnú na L** a pokus sa až potom odmietne. Beh je
      v histórii, ale nie v N.
    - To isté platí pre hyperopt a plató: výpočet prebehne, zápis zlyhá s „POZOR“.
  - (b) `walkforward` pri legacy-* hypotéze s hlavičkou prejde.
    - `lock_wf` spáli zámok a zapíše sa `wf_result` (`append_event` nekontroluje Krok 10).
    - WF s reoptimalizáciou je hľadanie na legacy (§2).
    - Ako negatívny filter by mal ísť len v pevnom režime (`fixed`, ako pri publikovanej hypotéze), alebo sa má
      odmietnuť.
  - (c) `tester.robust --hypothesis legacy-x --profile <ľubovoľný>` (`record_robust`) a udalosť `step1` nekontrolujú,
    či je `config_id` v `## Krok 10`. Ladený profil (napr. IBS EZ 11) tak dostane v legacy hypotéze vlastnú udalosť
    `robust` a s `--all-configs` vlastný stav.
  - **Oprava:**
    - v `check_run_request` odmietnuť pred behom (zdroj ≠ manual, konfigurácia mimo `## Krok 10`),
    - v `walkforward` pri Krok 10 len `fixed` alebo odmietnuť,
    - v `record_robust` a pri zápise `step1` odmietnuť konfiguráciu mimo hlavičky,
    - ku každému test.

### Neblokujúce (dorobiť v ďalšom kole alebo pri spustení)
- **C3 — miernejšia legacy brána sa zapne každej hypotéze, ktorá má riadok `source: legacy`**
  (`ctx["legacy"] = any(...)`). Nie len legacy-* s `## Krok 10`.
  - REGISTER.md r. 71 ukazuje `register legacy ibsentry …`, teda legacy N v bežnej hypotéze.
  - Taká hypotéza by sa posudzovala bránou kroku 10 (bez kandidáta, plató a WF) a bez `step1` by navždy ostala na ⏳.
  - Na 🟡 ju to dnes nepustí, lebo `step1` zapisuje len `legacy_gate`, ktorý potrebuje hlavičku.
  - Návrh: bránu 10.1 viazať na hlavičku s `## Krok 10` (alebo na meno `legacy-*`), inak ponechať pôvodnú legacy bránu.
  - Smernica 10.1 chce tú istú cestu aj pre hypotézy zo štúdií. To dnes nie je, ale nie je to ani úloha kroku 10.
- **C4 — chýba CLI na verdikt.**
  - Výsledok T1 a T4b (❌ / ⏳ / zrušenie ⚠) sa dá zapísať len Pythonom (`append_event`).
  - Pozor: `legacy_gate verdicts --apply` **nie je idempotentné voči neskoršiemu verdiktu**. Porovnáva len posledný
    záznam kľúča, takže po zrušení ⚠ (výsledok T1) by opätovný `--apply` vrátil „⚠ do T1“.
  - Návrh:
    - `legacy_gate verdict --hypothesis --key --status --reason --source`,
    - `--apply` nech preskočí kľúč, ktorý už má akýkoľvek verdikt.
  - Dovtedy: **`verdicts --apply` spustiť raz, pred T1 a T4b.**
- **C5 — výnimka SPRÁVY (rozhodnutie 4. 12.) sa do hlavičky sama nedostane.** `header_text` píše
  `## Výnimka\nŽiadna.` Pred commitom `legacy-spravy.md` treba ručne:
  ```
  ## Výnimka
  Menej ako 75 obchodov za rok L (SPRÁVY, rozhodnutie používateľa 4. 12. 2026, ako pri spravyeur 21. 11.).
  ```
  Inak ide `step3_years` (36 obch/rok) do povinných a spravynet ostane ⏳. Výsledok aj tak ostane ⚠, lebo platí
  verdikt §7.
- **C6 — zoznam profilov nie je commitnutý a nemá `source` ani `sha256`** (A6). `legacy41.json` je holý zoznam
  v scratchpade a `spravyeurnet` v ňom ukazuje na zlý súbor.
  - Pred `headers` ho uložiť ako commitnutý JSON so zdrojom `4929f9510^:tester/webapp_vyber.json` a sha256
    fixtures, napr. `docs/audity/2026-11-27-smernica-v2/krok10_profily.json`.
  - `spravyeurnet` opraviť na `tester/tests/fixtures/profiles/spravyeur/configs/profil_1.json`. Plán ho potom správne
    vyradí pre kalendár.
- **C7 — `legacy-spravy` N 126 je hrubé podhodnotenie (A10).**
  - V `.nightsearch/spravy/profiles` je 4 347 profilov a 375 výstupov.
  - V `.nightsearch/spravyeur` je 117 profilov a `study.csv` so 790 riadkami. Mimo histórie a stavu automatu.
  - Pre krok 10 je DSR len informácia, preto to neblokuje. Pred akýmkoľvek trezorom alebo C treba doplniť riadok
    legacy:
    ```
    python -m tester.register legacy legacy-spravy --keys spravy,spravynet,spravyeur,spravyeurnet --n <odhad> --note "…"
    ```
    Odhad N dá používateľ alebo Mac mini.
- **C8 — `tester/audit.json` (zmenený 05:30, automat) nie je práca B.** Do commitu kroku 10 nepatrí.
  `noa-clanok.jsonl` a beh `20261204-113718-11bb06` dať do samostatného commitu.
- **C9 — `--jobs 2` (ProcessPool, pickle `Report`) nie je otestované naostro.** Prvý beh pustiť na jednom profile
  s `--jobs 1`.
- **C10 — krok 1 s výsledkom False** (lookahead alebo nezhoda parity) dá ⏳ „neprešlo step1“, nie ❌. Dá sa to
  obhájiť (chyba kódu, nie dôkaz proti edge), ale v správe to treba vypísať zvlášť.

## T1 a T4b — existuje cesta?
**Hotový príkaz neexistuje.** Ručná cesta cez `cli run` **bez `--hypothesis`** existuje:
- legacy-* zatiaľ nemá hlavičku a po jej zápise by iná konfigurácia nebola pripustená,
- beh na L pustí `guard_run`,
- výsledok sa zapíše verdiktom (C4).

Nevýhoda: 2–8 behov T1/T4b nie je v N rodiny. Dorobiť treba:
- (a) CLI verdikt (C4),
- (b) voliteľne `legacy_gate t1` (prepočet prahov a behy po rokoch),
- (c) ak má T4b znamenať +1 tick **navyše k v2**, prepínač sklzu.

**T4b (ORB 15/5 ES):**
- Fill v2 pre ES má `slip_ticks 1` na SL, stop vstup aj market. To je presne „+1 tick na stop a market“ oproti v1,
  ktorým bola T4b 27. 11. myslená (v2 je predvolená až od 29. 11.).
- Návrh: T4b = v2. Ak používateľ chce +1 tick navyše k v2, kód chýba.

**T1 (IBS EZ MNQ a MYM):**
- Prahy v bodoch a tickoch (`SIZE_FIELDS`: abs a ticks) × pomer mediánu denného ATR(14).
- Pomer = okno T1 / okno ladenia 10/2021–9/2025 (`tester.matrix.median_atr(pair, "1d", …)`). Zmerané:
  - MNQ 181,1 / 263,9 = **0,686**,
  - MYM 352,3 / 417,0 = **0,845**.
- Polia `pct` a `*MaxBars` sa nemenia. Tickové polia zaokrúhliť.
- MYM profil v množine 41 nie je. Treba `PRESIEL_SMERNICAMI_IBS_EZ_MYM_1` (fixtures `_tester`, `39bdf1379` „dole“).
- Kritérium: PF ≥ 1,10 a ≥ 2 z 3 rokov v pluse na oboch trhoch, inak ❌.

## Poradie spustenia (Mac mini, najviac 2 procesy, MacBooky nie)
```
# 0. B opraví C1 a C2 (+ C6 zoznam, C5 sa robí v kroku 5) → C skontroluje → commit kódu bez tester/audit.json;
#    noa-clanok.jsonl a beh 20261204-113718-11bb06 zvlášť
PY=.venv/bin/python; LIST=docs/audity/2026-11-27-smernica-v2/krok10_profily.json   # commitnutý zoznam (C6)

# 1. verdikty §7 RAZ (pred T1/T4b, C4)
$PY -m tester.legacy_gate verdicts            # kontrola
$PY -m tester.legacy_gate verdicts --apply    # 51 verdiktov
git add tester/register/legacy-*.jsonl && git commit -m "Zapíš verdikty §7 …"

# 2. T4b — ORB 15/5 ES, len L 2015-01 – 2021-09, fill v2 (= +1 tick stop/market)
$PY -m tester.webapp.cli run --strategy orb15 --engine multicharts --pair ES/USD --timeframe 5m \
  --profile tester/tests/fixtures/profiles/_tester/PRESIEL_SMERNICAMI_ORB_15_5_ES_1.json \
  --timerange 20150101-20211001 --fill v2 --skip-roll auto --note "T4b ORB 15/5 ES, L 2015-01–2021-09, v2"
#    PF < 1,00 → ❌ ; 1,00–1,03 → ⏳ ; ≥ 1,03 → zrušiť ⚠ (status "")
$PY -c "from tester.register import append_event as e; e('legacy-orb15','verdict',{'key':'orb15es','status':'<❌|⏳|>','reason':'T4b PF <x>, beh <id>','source':'SMERNICA V2 §7 P8 T4b'})"

# 3. T1 — IBS EZ MNQ (ibsentrynet, SMERNICE_CS_IBS_Entry_Zone_1) a MYM (ibsentrymymnet, PRESIEL_SMERNICAMI_IBS_EZ_MYM_1),
#    abs/ticks polia × 0,686 (MNQ) / 0,845 (MYM) cez --set, tri ročné okná:
#    20190601-20200601, 20200601-20210601, 20210601-20211001 (MYM od 20190602)
$PY -m tester.webapp.cli run --strategy ibsentrynet --engine multicharts --pair MNQ/USD --timeframe 3m \
  --profile tester/tests/fixtures/profiles/_tester/SMERNICE_CS_IBS_Entry_Zone_1.json \
  --set pbMinRangePoints=… --set engMinRangePoints=… --set srClusterPoints=… --set liqSweepMinWick=… \
  --set ewMinWavePoints=… --set minImbSizePoints=… --set fvgMinSize=… --set imbMaxDistTicks=… --set state2ConfirmTicks=… \
  --timerange <okno> --fill v2 --skip-roll auto --note "T1 IBS EZ MNQ, prahy × 0,686, <okno>"
#    (to isté pre MYM) → PF ≥ 1,10 a ≥ 2/3 roky na OBOCH, inak ❌; zápis verdiktu pre ibsentry, ibsentrynet,
#    ibsentryneteod, ibsentrymym, ibsentrymymnet (❌ alebo status "" = do kroku 10)
git add tester/register tester/runs && git commit -m "Zapíš T1 a T4b …"

# 4. plán (bez zápisu) — čakám 21 alebo menej, ak T1/T4b dali ❌
$PY -m tester.legacy_gate plan --profiles $LIST

# 5. hlavičky: zapísať, do legacy-spravy.md doplniť „## Výnimka“ (C5), skontrolovať, commitnúť PRED behom
$PY -m tester.legacy_gate headers --profiles $LIST --write
$PY -m tester.register check legacy-spravy      # (a ostatné legacy-*)
git add tester/register/legacy-*.md && git commit -m "Pridaj hlavičky kroku 10 …"

# 6. dymová skúška jedného profilu, potom dávka (2 procesy)
$PY -m tester.legacy_gate run --profiles noanet=tester/tests/fixtures/profiles/_tester/SMERNICE_CS_NOA_1.json --jobs 1
$PY -m tester.legacy_gate run --profiles $LIST --jobs 2 --json /tmp/krok10.json      # ~2–3 h pri 2 procesoch

# 7. stav len z registra, potom commit registra
for h in $(ls tester/register | sed -n 's/^\(legacy-.*\)\.md$/\1/p'); do $PY -m tester.overfit status $h --all-configs --dry-run; done
git add tester/register && git commit -m "Zapíš krok 10.1 legacy …"
```
