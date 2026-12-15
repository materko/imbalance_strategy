# 19 — Návrhy E1R (rodina hypotéz) a E1H (t-štatistika pri sériovej závislosti) (NÁVRH, 15. 12. 2026)

**Stav:**
- Len návrh podľa bodu 6 schválenia z 15. 12. 2026. **Nespúšťa sa.** Pred spustením treba samostatné schválenie,
  metodiku a kontrolu A → B → C.
- Produkčná korekcia (BY pri k_eff), prahy, trezor ani register sa nemenia.

**Prečo:**
- E1 meral trezor pre jednu hypotézu pri pevnom prahu. O tom, či korekcia drží FWER alebo FDR **celej rodiny**
  hypotéz, nehovorí nič ([10](10_METODIKA_E1.md) § 10, [11](11_AUDIT_T_REQ.md)).
- E1 ukázal, že t-kritérium pri sériovej závislosti prekračuje nominál 2,8–29×.

## Časť A — E1R: štatistické vlastnosti celej rodiny hypotéz

### Otázky

1. **Skutočné FWER a FDR** produkčného postupu (BY pri m = k_eff, postupné otváranie trezorov) pri rôznom podiele π₁
   skutočne výhodných hypotéz.
2. **Platnosť k_eff namiesto k:** drží sa FWER/FDR, keď sa korekcia počíta z k_eff (zhluky) a nie z celkového k?
   Pri akej sile závislosti medzi hypotézami k_eff podhodnocuje?
3. **Závislosť medzi stratégiami:** spoločný trh, spoločný faktor (napríklad trend alebo volatilita), podobné
   konfigurácie, rovnaký TF a susedné TF ([14](14_DLHODOBY_PLAN.md) bod 1).
4. **Postupné otváranie trezorov:** hypotézy prichádzajú v čase, prah sa pri každom otvorení prepočíta z vtedajšieho
   k_eff. Drží sa FWER cez celú históriu („alpha spending“), alebo rastie s počtom otvorení?
5. **Rast počtu hypotéz v čase:** k rastie (dnes 167 kľúčov → 1 000+ hypotéz). Ako sa správajú skoré schválenia,
   keď sa neskôr k zväčší?
6. **Opakované testovanie podobných konfigurácií:** tá istá stratégia na viacerých trhoch a TF, legacy kópie
   (`…eod`, `…btc`, `…eur`).
7. **Porovnanie korekcií:**
   - produkčná BY pri k_eff;
   - BY pri k;
   - Bonferroni a Holm pri k_eff aj k;
   - BH (pri nezávislosti a kladnej závislosti PRDS);
   - Storey q;
   - online metódy pre postupné otváranie (LORD, SAFFRON, alpha-investing).
8. **Duplicitne evidované otvorenia:** vplyv započítania pozretí a opakovaných otvorení toho istého kľúča. Audit
   t_req odhadol +0,015 až +0,02 t; E1R to overí na celej rodine.
9. **Podiel skutočne výhodných hypotéz** π₁ ∈ {0, 0,01, 0,05, 0,10, 0,20}, pri rôznom rozdelení ich sily
   (PF 1,10–1,50).

### Generátor

**Rodina** = m hypotéz s t-štatistikami trezoru. Svety sa nesimulujú, vychádza sa z rozdelení t z E1.
- **Marginálne:**
  - nulová hypotéza má t z presného nulového rozdelenia E1 (podľa rodiny výsledkov, aj so sériovou závislosťou);
  - výhodná má t z mapy sily E1 pri jej N a PF.
- **Závislosť:**
  - t hypotéz sa korelujú cez gaussovskú kopulu s blokovou štruktúrou: trh × stratégia × TF;
  - korelácie zo zhlukov registra: medzi kľúčmi jednej rodiny, medzi trhmi jedného podkladu (NAS100 ↔ MNQ),
    medzi TF;
  - podobnosť sa odhadne z korelácie mesačného PnL východiskových konfigurácií na L (len L, diagnostika
    [15](15_L_DIAGNOSTIKA.md) dáva obchody);
  - citlivostne silnejšia a slabšia závislosť.
- **Čas:** hypotézy prichádzajú podľa histórie registra (dátumy prvých pokusov). Otvorenie trezoru nastane po
  dosiahnutí kroku 8 s pravdepodobnosťou z lievika E2.
- **Duplicitné otvorenia:** časť hypotéz sa otvorí viackrát. Variant „započítané dvakrát“ proti „raz“.

### Metriky

- FWER = P(aspoň jedno falošné schválenie);
- FDR = E[V / max(R, 1)];
- sila = podiel schválených výhodných;
- všetko s presnými intervalmi;
- pri postupnom otváraní FWER a FDR v čase (po 100, 300 a 1 000 hypotézach).

### Rozhodovacie pravidlá (návrh)

- Korekcia „drží FWER“: horná hranica 95 % CI FWER ≤ 0,05 (tá istá hladina ako α produkcie) pri π₁ = 0, pre všetky
  testované štruktúry závislosti.
- „Drží FDR“: horná hranica FDR ≤ 0,05 pri každom π₁ > 0.
- **Ak E1R nedokáže korektne simulovať spoločné rozdelenie p-hodnôt rodiny**, porovnanie prahov sa nevykladá ako dôkaz
  kontroly FWER ani FDR (požiadavka schválenia E1). Uvedie sa len ako citlivosť.

### Rozsah

- **Lacný**, lebo bez hľadania a bez svetov: 10⁴ až 10⁵ simulácií rodiny na kombináciu (π₁ × závislosť × korekcia ×
  časový model); minúty až desiatky minút.
- **Seedy** z vývojového podrozsahu 3 600 000+.

## Časť B — E1H: t-štatistika odolná voči sériovej závislosti

### Otázka

Ktorý odhad t udrží nominálnu hladinu pri sériovej závislosti (E1: mk10, mk30; E2-AC) a koľko pritom stratí sily
pri nezávislých výsledkoch?

### Porovnávané štatistiky (rovnaký prah t_req)

1. **produkčné** t = min(obchodné, mesačné) pri ≥ 24 mesiacoch, inak HAC;
2. **HAC / Newey–West** na obchodoch, šírka okna:
   - pravidlo 4(n/100)^{2/9};
   - Andrews (automatické);
   - pevné šírky;
3. **HAC na denných výnosoch** (spoločné dni a prekrývajúce sa obchody sa zlúčia);
4. **mesačné t** samotné;
5. **blokový bootstrap:**
   - stacionárny (Politis–Romano) a kruhový pohyblivý blok;
   - dĺžka bloku podľa Politis–White;
   - p-hodnota studentizovaná, pri hladinách ~10⁻⁴ s presnosťou cez dvojfázový bootstrap alebo extrapoláciu chvosta,
     inak ho tak malé p nevie odhadnúť;
6. **t s korekciou n_eff:** t · √(n_eff / n).

### Generátor

Vzorky trezoru ako v E1 (bez sveta):
- rodiny E1 (b15, t3, garch, mk10, mk30);
- scenáre E2-AC (Markov po dňoch, zhluky, závislosť + volatilita);
- rad s prekrývajúcimi sa obchodmi a overnight (dĺžka držania z diagnostiky L).

### Metriky

- **Veľkosť pri PF 1,00** na hladinách 10⁻², 10⁻³ a pri t_req (presná nulová časť ako E1-N, 2 · 10⁶ vzoriek na
  rodinu);
- **sila pri PF 1,22 a 1,42** a N z E1 (775, 2 400);
- **pomer veľkosti k nominálu** s rovnakým pravidlom tolerancie ako H1d (≤ 1,25 bodovo, horná simultánna ≤ 1,5).

### Rozhodovacie pravidlo (návrh)

Kandidát na náhradu produkčného t musí:
- byť v tolerancii hladiny **vo všetkých** rodinách vrátane sériovej závislosti;
- pri nezávislých výsledkoch stratiť najviac 5 b. b. sily proti produkcii pri PF 1,42 a N = 775.

Ak žiadny nevyhovie, uvedie sa hranica (čo stojí odolnosť v sile). Zmena smernice by aj potom vyžadovala nezávislé
potvrdenie na nových mechanizmoch generovania.

### Rozsah

Bootstrap je drahý: 2 · 10⁶ nulových vzoriek × B replikácií. Presná nulová časť sa preto robí len pre HAC
a mesačné t. Pre bootstrap stačí hladina 10⁻³ a extrapolácia s výhradou.

## Odporúčané poradie

Na rozhodnutie po E2:
1. **E1H**, ak diagnostika L ukáže, že reálne hypotézy majú závislosť v pásme, kde E1/E2-AC vidia infláciu hladiny;
2. **E1R**;
3. **E3** (počet obchodov a frekvencia, [14](14_DLHODOBY_PLAN.md));
4. E4.

E1H a E1R sú lacné, lebo nepotrebujú hľadanie. E3 je drahý.
