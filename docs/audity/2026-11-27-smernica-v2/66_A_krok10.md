# 66_A — Krok 10 (legacy brána) pre stratégie z webapp: námietky prokurátora

*4. 12. 2026, agent A. Iba čítanie kódu a lacné dotazy (`overfit status --dry-run`, `git show`). Nič nespustené ani nezapísané.*

## 0. Blokéry hneď na začiatku
1. **Register dnes legacy nikdy nepustí na 🟡.** `overfit.gates(legacy=True)` dáva medzi „len informácia“ iba
   `dsr, pbo, haircut, haircut_zero`. Povinné ostávajú `candidate` (krok 4), `plateau` (krok 5), `walk_forward`,
   `sortino` (krok 6), `breakeven` a `nulltest`. Overené: `python -m tester.overfit status legacy-noa --dry-run`
   vypíše „⏳ legacy: chýba/neprešlo step3, step3_fail, candidate, plateau, walk_forward, sortino, breakeven,
   nulltest, robust, t2“. Krok 10.1 chce len kroky 1, 3, 7 a 9 s T2. Plató a WF by boli nové hľadanie na legacy,
   a to §2 zakazuje. Bez zmeny kódu skončí celá dávka na ⏳.
2. **`cli run --hypothesis legacy-<rodina>` sa odmietne.** `check_run_request` → `require_header`, ale
   `tester/register/legacy-*.md` neexistuje. Výnimku pre `source: legacy` má len `append`.
3. **Nie je rozhodnuté, čo je „legacy profil“.** Sú tri možné množiny (bod 1). Rozhodnúť musí používateľ.
4. **18 z 41 profilov je už v smernici ❌** (§7, tabuľka „Stav stratégií k 27. 11.“). Register o tom nevie. Krok 10
   by ich mohol „vytiahnuť“ na 🟡.

## 1. Čo je „legacy profil“ — zdroje a počty
ZAKLAD to nie je (krok 3a.4: ZAKLAD je východisko nových hypotéz). Vyladené profily z webapp boli 27. 11. odložené
commitom `4929f9510` („čistý základ“). Ich obsah je v gite:

| množina | zdroj | profilov | stratégií | poznámka |
|---|---|---|---|---|
| **A: top 1 z 27. 11.** (odporúčam) | `git show 4929f9510^:tester/webapp_vyber.json` → `strategies` | **41** | 41 kľúčov, **26 rodín** registra | 1 najlepší + profil živého nasadenia (de80c77aa) |
| B: top 3 z 26. 11. | `git show 39bdf1379:tester/webapp_vyber.json` → `strategies` | 106 | 41 | doslovne „všetko z webapp k 26. 11.“ (§2) |
| C: B + „dole“ | ten istý súbor, `dole` | 106 + 64 | 41 + 23 | „dole“ sú Python predlohy tých istých profilov (duplicitné konfigurácie) a navyše MYM (ibsentrymym, sigmamym, nocponmym), 6E (wpreur), BTC (noabtc, flashorbbtc, rangebtc, sweepengulfbtc) |
| + živé navyše | `SMERNICE_CS_IBS_Entry_Zone_11` (+EOD), `spravy profil_3` | 2–3 | — | IBS EZ 11 je ladená na živom novembri (§0/§7 P3) → nie krok 10, ale rovno ❌/mimo |

**Súbory:** `tester/profiles/*.json` a `tradebot/strategies/<k>/configs/PRESIEL_*` zo stromu `4929f9510^`. Kópie sú
v `tester/tests/fixtures/profiles/_tester/` (494 súborov). **Parametre sú zhodné, overil som všetkých 494.**
Bajtovo sa líšia len v `_`-kľúčoch. Pre `--profile` ber fixture, ale **nikdy s `--save`**, lebo `_robust` by sa
zapísal do testovacích fixtures.

**Množina A (41), domovský trh profilu:** MNQ 25, ES 5, MGC 10, 6E 1.
- **MNQ:** ibsentrynet, ibsentryneteod, tksnet, tksneteod, noanet, noaneteod, vwaporbnet, vwaporbneteod, vwapadxnet,
  vwapadxneteod, voltbreaknet, sigmanet, crt, dailyopen, flashorb, ivb, jss, m2mnq, mag7, mtkzone, nocpon, onbiasorb,
  orb15, svp, sweepengulf.
- **ES:** ibsentryesnet, nyvaesnet, ivbes, orb15es, wpres.
- **MGC:** fibomgcnet, sigmamgcnet, spravynet, noamgcnet, mtkorbnet, ivbmgc, lliqmgc, nqprecmgc, orb15mgc, wprmgc.
- **6E:** spravyeurnet (`spravyeur/configs/profil_1`. Pozor: rovnaký názov `profil_1` má aj `spravy`, naivné
  hľadanie podľa mena vezme MGC profil).

**Dvojíc stratégia × trh = 41.** Krok 10 je „na L daného trhu“, teda len domovský trh. Iný trh = 8c s prepočtom
prahov (§3a.5), čo nie je krok 10. Zoznam je v `scratchpad/legacy41.json` (temp).

**Triedenie podľa smernice §7 (27. 11.) pred krokom 10:**
- **Už ❌ (18), krok 10 nemá zmysel:**
  - tksnet a tksneteod,
  - vwaporbnet a vwaporbneteod,
  - vwapadxneteod,
  - ibsentryesnet, nyvaesnet,
  - ivb, ivbes, ivbmgc,
  - noamgcnet, sigmamgcnet, nqprecmgc,
  - m2mnq, crt, sweepengulf, wpres, flashorb.
- **⏳ alebo vlastný test (6):**
  - mtkorbnet (⏳, ostáva C),
  - nocpon (⏳, dôkaz len z C),
  - ibsentrynet a eod (⚠, najprv T1),
  - orb15es (⚠, najprv T4b),
  - spravynet a spravyeurnet (⚠, negatívny signál).
- **Pre krok 10 ostáva čisto ~17:**
  - noanet, noaneteod, voltbreaknet, onbiasorb, dailyopen,
  - vwapadxnet, sigmanet, fibomgcnet,
  - jss, lliqmgc, mag7, mtkzone, orb15, orb15mgc, svp, wprmgc,
  - (+ spravy ako informácia).

## 2. Čo kód má a čo chýba
| krok 10 | existuje | chýba / problém |
|---|---|---|
| **1** naživo = história, parita | `tester.lookahead` (1b, 1c), `tester.compare.csharp_parity`, `tester/tests/test_csharp_parity_*.py` (pokrývajú všetky net kľúče z A, ale na **predvolených/golden profiloch**) | 1a (6 štartov) a 1d nemajú CLI. Výsledok kroku 1 sa **nezapisuje do registra** a stav ho nevidí. `lookahead` má predvolené okno **20260202–20260316 = rok A**, `csharp_parity` bez `--from/--to` beží na celých dátach (trezor, rok A). Nerobí sa s legacy profilom. Python-only stratégie (crt, dailyopen, jss, mag7, …) majú len 1b/1c. |
| **3** fill v2, PF ≥ 1,15 na L, ≥ 75 obch/rok | `tester.robust` počíta `step3_pf`/`step3_trades` na `windows_for(pair)` = L po rokoch, fill v2 a skip-roll auto. Zapisuje udalosť `robust` aj **bez hlavičky** (`append_event` ju nevyžaduje). | `overfit._step3` kontroluje len PF, **75 obch/rok nie** (`trades_per_year` sa ukladá, ale bránou nie je). `cli run --hypothesis legacy-…` padne na hlavičke (blokér 2). |
| **7** DSR/PBO/haircut ako informácia | `robust` berie N z registra (legacy `n`, napr. noa 110 599, N_eff 2 212), `gates(legacy=True)` ich dáva do `info` | PBO pre legacy nebude (žiadne mesačné rady), to je v poriadku |
| **9** 2× náklad, +1 sviečka, tercily ATR | `robust.verdict` {fee2, delay, atr}, `robust_problems` kontroluje fill v2, `fee_mult` ≥ 2 a celé L | — |
| **T2** | `robust._t2` (podiel TP na high/low minúty, PF po vyradení a SL +1 tick), `gates` ho pri legacy vyžaduje | Stratégie bez TP (NOA má len `session_end`/SL) prejdú T2 triviálne (tp = 0 → podiel 0). To je správne, ale treba to vedieť. |
| **stav** | `python -m tester.overfit status <hyp>` | Blokér 1 (legacy vyžaduje kroky 4–6, nulltest, breakeven). `negative` (⚠ legacy so zápornou správou) `status_of_register` **nikdy neodovzdá**, takže ⚠ z registra nevznikne. CLI `status` nemá `--config`: pri rodine s viacerými profilmi (noa: noanet, noaneteod, noamgcnet) ukáže len konfiguráciu poslednej udalosti `robust`. Krok 1 v stave chýba. Zapísaný ❌ zo smernice (§7) register nepozná. |
| **dávka** | — | Neexistuje dávkový spúšťač. `robust` má predvolené `--pair MNQ/USD --timeframe 3m`: pri NOA (5m), Volt (1h) atď. bez explicitného TF a páru vznikne **iná konfigurácia** s iným `config_id`. `robust` beží len lokálne (nie hub). |

**Prečo noa-clanok hlási „nezmerané: step3“:** nie je to chyba zápisu, je to medzera v postupe. `status_of_register`
berie krok 3 **len z udalosti `robust`** (`rb.get("step3_pf", rb.get("pf"))`). `cli run --hypothesis` zapíše len
pokus (`source: manual`, `pf 1.204`, `trades 762`, beh `20261204-113718-11bb06`) a stav ho ignoruje. Treba ďalší
príkaz: `python -m tester.robust --hypothesis noa-clanok --profile tradebot/strategies/noanet/configs/ZAKLAD_MNQ.json
--pair MNQ/USD --timeframe 5m`. Ten zapíše `robust` (krok 3 aj 9, DSR, haircut, breakeven, nulltest).
- Potom bude ⏳ ešte kvôli `walk_forward`/`sortino`, ktoré pre publikovanú hypotézu ostávajú povinné.
- Over, že `config_id` z robust = `_sole_config` pokusu (normalizácia `config_of` sa zdá zhodná, ale nemeral som).
- Nesúlad s POKRACOVANIE §5, kde krok 3 = `cli run`, treba opraviť v dokumentoch alebo v kóde (krok 3 z pokusu).
- `noa-clanok.jsonl` aj beh sú necommitnuté (`git status`).

## 3. Riziká
- **In-sample L:** legacy sa ladili na 10/2021–9/2025.
  - MGC: L 2023–9/2025 leží **celé v ladení**, takže krok 3 na MGC nič nedokazuje.
  - MNQ, MYM, BTC: posledný rok L (10/2021–9/2022) je in-sample.
  - ES: 4 z 10,7 roka sú in-sample.
  - Čisté OOS je len 6E (2016–9/2021).
  - → PF treba ukázať po rokoch L a zvlášť „pred 10/2021“. Brána na celom L zvýhodní MGC a ES.
- **Rok A / živý november:** profily sa vyberali s „posl. rok PF“ (rok A je v titulkoch všetkých 41). Výber podľa roka
  A je porušenie §0, ale legacy už je legacy, takže stačí zapísať. IBS EZ 11 (živý november) do kroku 10 nepatrí.
- **Bodové prahy:** pri domovskom trhu sa nič neprepočítava. Ak by sa profil púšťal na inom trhu (napr. MNQ profil na
  MYM, NAS100 CFD → L MNQ), je to 8c a podľa §3a.5 je to „netestovateľný bez zmeny kódu“, ak má polia v bodoch.
  Do kroku 10 nedávať.
- **Bez C#:** 21 Python-only kľúčov nemá paritu, krok 1 = len lookahead. Navyše budú bežať pomaly (Python emulátor;
  `robust` aj tak ide cez Python `emulate` pri všetkých kľúčoch).
- **Kópie EOD:** sú to tie isté parametre so zatvorením o 15:59 NY, teda takmer duplicitné obchody. Ak ostanú, nech
  sa rátajú ako jedna informácia, nie ako dva nezávislé 🟡.
- **RR a TF mimo pravidiel:**
  - nyvaesnet RR 0,473 < 0,5 (pravidlo RR ≥ 0,5),
  - m2mnq RR 3 a onbiasorb RR 3 a mag7 2,16 (mimo 0,5–2,0),
  - mtkorbnet a wpres na **1m grafe** (zákaz, limity `*MaxBars` sú v baroch).
  - Legacy sa testuje tak, ako je (zmena = ladenie), ale do výsledku musí ísť príznak.
- **Trailing a koniec seansy:**
  - ibsentry má `enableTrailing: false` (v poriadku),
  - noa `trailVwap` je logika stratégie,
  - vwaporb `closeBeyondVwap`, sigmanet `useCloseAtEnd`.
  - Nemeniť, len zapísať.
- **SPRÁVY:**
  - spravyeur na L 6E (2016–9/2021) nemá kalendár správ (2010–2020 chýba, POKRACOVANIE §8), teda bez okien správ je to
    nezmysel → ⏳ „netestovateľný“,
  - spravy 36 obch/rok < 75 (výnimka je len v pamäti, v smernici ju nevidím),
  - rodina `legacy-spravy` má N len **126**, čo je podozrivo málo oproti ostatným (10⁴–10⁵), C nech overí.
- **Rodina mtkorb → `orb15`** (`family_root`). MTK ORB má vlastnú históriu (ladenie 2010–24). Over, či patrí do orb15.
- **Záťaž:**
  - `robust` je lokálny proces bez hubu. Na Mac mini najviac 2 súčasne, kým používateľ pracuje.
  - MacBooky nikdy.
  - Ak sa krok 3 pustí aj ako `cli run --remote` pre históriu webapp, tak s `--plan-total`.
  - `robust` má predvolene **nulltest 1000 iterácií**.

## 4. Námietky a návrhy pre B
- **A1 (blokér):** Doplň do `overfit.gates` pre legacy (alebo pre nový príznak `legacy_gate`) zoznam `na` =
  `candidate, plateau, walk_forward, sortino`, tak ako pri `no_search`, aby stav krok 10 počítal z krokov 3, 9, T2
  a DSR/PBO/haircut ako info.
  - `breakeven` a `nulltest`: rozhodne C/používateľ, krok 10 ich nevymenúva. Návrh: info, nie HARD.
  - Konflikt so smernicou r. 342 („pri legacy je WF negatívny filter“) treba rozhodnúť. WF je hľadanie, a to §2
    na legacy zakazuje.
  - Test: `overfit status legacy-x` so syntetickou udalosťou `robust` dá 🟡.
- **A2:** `_step3` pre legacy (alebo pre všetky) nech kontroluje aj **≥ 75 obch/rok** z `trades_per_year`. Výnimky
  (SPRÁVY) len zápisom v registri, nie v kóde.
- **A3:** Do `status_of_register` pridaj zdroj ⚠/❌ z registra: udalosť (napr. `verdict` s `status`, `reason`,
  `source: "SMERNICA §7"`, len človekom/commitom). Zapíš 18 ❌ a ⚠ SPRÁVY. Stav potom nesmie ísť nad ne.
  Inak krok 10 prepíše ❌ zo smernice na 🟡.
- **A4:** `python -m tester.overfit status` dostane `--config <config_id>` (alebo `--all-configs`), aby rodina
  s viacerými profilmi mala stav pre každý profil.
- **A5:** Krok 1 v dávke:
  - `lookahead` a `csharp_parity` púšťať s legacy profilom a **s `--from/--to` vnútri L** (nie predvolený rok A, nie
    celé dáta),
  - výsledok zapísať do registra (nová udalosť `step1` alebo pole v `robust`),
  - stav bez `step1` = ⏳.
- **A6:** Dávkový skript (alebo `tester.robust --legacy-batch <zoznam.json>`):
  - pár, TF a rodina z profilu (`_instrument`, `_timeframe`, `family_root`),
  - hypotéza `legacy-<rodina>`,
  - žiadne `--save`,
  - odmietnuť profil mimo L a profil s 1m TF bez výslovného príznaku,
  - zoznam profilov ako commitnutý JSON so zdrojom (`4929f9510^`) a hashom súboru.
- **A7:** Vo výstupe (a v udalosti `robust`) PF zvlášť pre okná L **pred 10/2021** a v ladení. Pri MGC zapísať, že L je
  celé in-sample, takže výsledok je len informácia a nanajvýš ⏳/🟡 bez váhy.
- **A8:** noa-clanok:
  - do REGISTER.md / POKRACOVANIE §5 dopísať, že krok 3 = `tester.robust`, nie `cli run`, alebo brať `step3` aj
    z pokusu `manual` na celom L,
  - pred robust overiť zhodu `config_id`,
  - commitnúť `noa-clanok.jsonl` a beh.
- **A9:** Rozhodnutia používateľa pred dávkou:
  - (a) množina A (41) / B (106) / C (170),
  - (b) či púšťať 18 ❌,
  - (c) EOD kópie áno/nie,
  - (d) výnimka 75 obch/rok pre SPRÁVY,
  - (e) či sa T1 a T4b púšťajú pred krokom 10 pre ibsentrynet a orb15es.
- **A10:** `legacy-spravy` N 126 a rodina mtkorb → orb15 nech C overí proti histórii a `gl_state`.

## 5. Odhad behov a času (množina A po vyradení ❌, ~17 + 6 = 23 profilov)
- **`robust`** = 2 emulácie na rok L (základ a +1 sviečka; 2× náklad pri futures bez behu) + nulltest 1000.
  Python ~20–40 s na rok:
  - MNQ 3,4 r ≈ 3–4 min,
  - ES 10,7 r ≈ 10–12 min,
  - MGC 2,7 r ≈ 3 min,
  - 6E 5,75 r ≈ 6 min,
  - plus nulltest (neodmeraný, odhad 1–3 min).
- **Krok 1** (lookahead 10 utnutí na krátkom okne L + parita pri net) ≈ 2–5 min na profil.
- **Spolu A23:** ~23 × (5 + 4) ≈ **3,5 h CPU → ~1,75 h pri 2 procesoch**.
- **Celé A41:** ~6 h CPU / ~3 h pri 2 procesoch.
- **B106:** ~16 h CPU.
- **C170:** ~25 h CPU (Python predlohy sú duplicitné, nedávať).
- Hub pomôže len pri `cli run --remote` (história), nie pri `robust`.
