# ADR 0007: Phase 2, levende wereld (voorstel)

Status: **M2a goedgekeurd voor implementatie**. Datum: 2026-12-07. Geschreven door de
ontwikkelagent. De technische lead koos "Akkoord met alles" op open vragen 1 tot en met 5 (zie
onderaan) en "Commit, feat/m2a erop" voor de branch. Dit autoriseert alleen M2a zoals hieronder,
op branch `feat/m2a`, gestapeld op `docs/before-world`. Geen push, PR of merge. M2b en M2c vragen
elk een aparte goedkeuring. M1 is afgesloten in [ADR 0006](0006-m1-closed-with-deviations.md); de
eisen die daar naar Phase 2 zijn doorgeschoven, staan hieronder in de acceptatie.

## Doel van Phase 2

Uit [PROJECT_PLAN.md](../../PROJECT_PLAN.md), Phase 2: wereldklok, kamers, tegelgebaseerde
beweging, inventarissen, eigendom, kamerpermissies, huishoudens, slapen/eten/vrije tijd, sociale
activiteiten en een wereld-eventgeschiedenis. Acceptatie volgens het plan: inwoners werken in een
persistente wereld en kunnen fysieke, inventaris- en permissiebeperkingen niet omzeilen.

Er is al: integer klok, kamers met toegang, eindig voedsel per kamer, honger en energie, eten en
slapen, begrensde gesprekken, persistente events en replay. Nog niet: tegels, inventarissen,
eigendom, huishoudens, vrije tijd, tijd van de dag.

## Voorgestelde opdeling

Drie sneden, elk apart goed te keuren. Dit ADR vraagt alleen goedkeuring voor **M2a**; M2b en M2c
staan er om de richting te tonen.

| Snede | Inhoud | Waarom in deze volgorde |
|---|---|---|
| **M2a** | Voorwerpen, inventarissen, eigendom, huishoudens, voedselaanvoer, de regels uit ADR 0006, een grotere fictieve wereld | Raakt gedrag, privacy en de M1-bevindingen het meest. Zonder dit is een langere soak weer een uithongeringsrun |
| M2b | Tijd van de dag, vrije tijd als behoefte, hobby's met **creatieve werken** (tekeningen, beats, knutselwerk) die je kunt bekijken en beluisteren, sociale activiteiten, geven van voorwerpen | Bouwt op voorwerpen en huishoudens. Geeft inwoners iets eigens om te doen en iets om over te praten |
| M2c | Tegelbeweging binnen kamers (posities, bezetting, paden) | Dient vooral Phase 3 (visueel). Kamers met reistijd volstaan tot die tijd voor het gedrag |

## M2a in detail

### Voorwerpen en inventarissen

- Voorwerpsoorten staan in de configuratie (fictief), bijvoorbeeld `brood` en `appel`, met
  eigenschappen als `edible` en `meal_relief`. Hoeveelheden zijn integers.
- In M2a alleen gestapelde hoeveelheden. Het ontwerp laat ruimte voor unieke voorwerpen met inhoud
  (creatieve werken in M2b, zie hieronder). Echte constructie met materialen, gereedschap en
  kwaliteit blijft de creatie-engine van Phase 6.
- Een voorwerp ligt altijd op één plek: in de inventaris van een inwoner of in een **container** in
  een kamer (koelkast, kast, winkelschap). Er ontstaat of verdwijnt niets behalve door eten en
  aanvoer; dat is een invariant die getest wordt.
- Een inventaris heeft een maximum (voorstel: 5 stuks), zodat hamsteren begrensd is.

### Eigendom en toegang

- Elke container heeft een eigenaar: een inwoner, een huishouden of publiek.
- Pakken uit een container mag alleen voor de eigenaar, leden van het eigenaarshuishouden, of bij
  een publieke container. De engine controleert dit, niet de prompt.
- Een inwoner ziet een container in de kamer, maar de **inhoud** alleen als die toegang heeft.
  Sentineltests bewaken dat inhoud zonder toegang nooit in een observatie of prompt komt.
- Kamertoegang kan naar een huishouden verwijzen in plaats van naar losse inwoners.

### Huishoudens

- Configureerbaar, niet hardcoded: een huishouden heeft leden, kamers en containers.
- In M2a alleen gedeelde toegang. Gedeelde uitgaven en gezamenlijke aankopen wachten op de economie
  (Phase 5).

### Acties

| Actie | Voorwaarde (engine) |
|---|---|
| `take` container, voorwerp, aantal 1-3 | In dezelfde kamer, toegang, voorraad aanwezig, ruimte in inventaris |
| `put` container, voorwerp, aantal 1-3 | In dezelfde kamer, toegang, voorwerp in eigen inventaris |
| `eat` voorwerp | Eetbaar voorwerp in eigen inventaris, honger boven de drempel |
| `move`, `wait`, `sleep` en de gespreksacties | Zoals in M1, met de wijzigingen hieronder |

### Regels uit ADR 0006

Alle getallen zijn fictieve ontwikkelwaarden, versie `m2a-1`, en staan in de configuratie.

1. **Eetdrempel**: eten kan pas bij honger >= 30. Het schema biedt `eat` daaronder niet aan, en de
   engine weigert het ook.
2. **Aanvoer**: de publieke winkelcontainer wordt elke N ticks deterministisch aangevuld tot een
   maximum. Geen geld; dat komt in Phase 5.
3. **Lopen kost meer**: tijdens `move` daalt de energie sneller dan tijdens `wait`. De reistijd per
   verbinding staat in de configuratie in plaats van één vaste `move_ticks`.
4. **Onderweg**: wie vertrekt, staat niet meer in de oude kamer. `present` toont alleen wie er echt
   is, en wie onderweg is, ziet ook geen events in een kamer.
5. **Uitnodigen**: kan naar iemand in dezelfde kamer die niet onderweg en niet in gesprek is, ook als
   die nog kort bezig is (eten, wachten). De uitnodiging staat open tot de deadline; de ander kan
   reageren zodra die vrij is.
6. **Behoeftenbeleid**: urgente honger met eten in de eigen inventaris -> eten; met eten in een
   toegankelijke container in deze kamer -> pakken. Anders kiest het model, zoals in M1.

### Observatie en prompt

- Bovenaan een korte samenvatting in gewone taal, uit dezelfde gefilterde observatie gebouwd,
  bijvoorbeeld: "Je bent in de keuken. Sam is hier en kan praten. Je hebt 1 appel."
- `present` en `invitees` gebruiken dezelfde vorm (naam en id samen).
- Het schema per observatie blijft: alleen mogelijke acties, met doelen uit de eigen observatie.
- Het tokenbudget blijft; de prompt wordt groter, dus contextgroei wordt opnieuw gemeten.

### Wereld en configuratie

- Een nieuwe fictieve configuratie `tests/fixtures/m2a.json`, bijvoorbeeld: twee huizen (woonkamer, keuken,
  slaapkamer), een plein, een café en een winkel. Samen ongeveer 9 kamers met reistijden.
- Voorstel: **drie fictieve inwoners**, waarvan twee in één huishouden. Zo zijn huishoudens en
  populatieconfiguratie echt getest. Geen echte personen of hun eigenschappen.
- Een nieuwe wereldversie. M1-databases worden niet gemigreerd; een M2a-run start met een nieuwe
  database. Het relationele schema blijft zo mogelijk ongewijzigd (de wereld zit in het checkpoint).

### Rapport en meting

Het soakrapport krijgt erbij:

- per actiesoort: hoe vaak die mogelijk was en hoe vaak die gekozen werd;
- voorraad over de tijd (winkel, containers, inventarissen);
- honger op het moment van eten;
- aantal gesprekken, uitspraken en verschillende uitspraken per inwonerpaar.

## Vooruitblik M2b: hobby's en creatieve werken

Dit deel vraagt nu geen goedkeuring. Het staat hier omdat het bepaalt hoe voorwerpen in M2a
ontworpen worden. De technische lead gaf als voorbeelden: een inwoner die tekent, een die knutselt
en een die beats maakt, met de vraag of wij die werken kunnen zien en horen.

### Het idee: het model beschrijft, de engine maakt

Een lokaal taalmodel kan geen afbeelding of geluid maken. Het kan wel een kleine, gestructureerde
beschrijving geven. De engine controleert die beschrijving en eigen code zet haar om in een bestand.
Er draait geen code van het model; het werk is data.

| Hobby | Wat het model voorstelt | Wat de engine ervan maakt | Bekijken of luisteren |
|---|---|---|---|
| Tekenen | Pixelart: 16x16 rasters met een palet van hoogstens 8 kleuren, plus titel en korte omschrijving | Een SVG-bestand, opgebouwd door onze code, nooit door het model | Openen in de browser; later in de wereld (Phase 3) |
| Beats | Een stappenpatroon: tempo 60-180 BPM, 16 of 32 stappen, sporen voor kick, snare, hihat en bas met noten uit een toonladder | Een WAV-bestand, gesynthetiseerd met de standaardbibliotheek (`wave`, `math`), zonder extra dependency | Afspelen met elke mediaspeler |
| Knutselen | Een ontwerp uit materialen in de eigen inventaris (papier, lijm, hout), met titel, omschrijving en een pixelart-afbeelding | Een nieuw voorwerp; de materialen worden verbruikt. De engine controleert of de materialen er zijn | Afbeelding zoals bij tekenen; het voorwerp ligt echt in de wereld |

Pixelart past bij de Habbo-achtige stijl uit het plan, is klein genoeg voor het outputbudget
(ongeveer 300 tekens) en is door een 8B-model haalbaar. Een echt beeldgeneratiemodel (diffusie)
is nu niet realistisch: `qwen3:8b` gebruikt al ongeveer 6,8 van de 8 GB GPU-geheugen. Het plan stelt
"automatische beeldgeneratie voor elk object" ook uit.

### Regels

- Maken is een activiteit die tijd kost en de behoefte aan vrije tijd vervult. Het werk wordt pas
  zichtbaar als de activiteit klaar is, en een herstart midden in het maken geeft geen dubbel werk.
- Het maken kost precies één extra begrensde modelaanroep met een eigen schema. Bij een fout of
  ongeldige inhoud ontstaat er geen werk en wacht de inwoner, net als bij andere fouten.
- Een werk is een **uniek voorwerp** met een eigenaar en een plek. M2a ontwerpt voorwerpen daarom
  zo dat naast gestapelde hoeveelheden (brood: 3) later ook unieke voorwerpen met inhoud passen.
- Privacy volgt de wereld: een werk in een privékamer of eigen inventaris is voor anderen
  onzichtbaar. Anderen zien alleen titel en omschrijving als ze het werk echt waarnemen, of als het
  getoond of gegeven wordt. Een titel is een claim van de maker, geen geverifieerd feit.
- Welke hobby's iemand heeft, staat per inwoner in de configuratie. Echte profielen blijven buiten
  Git; testconfiguraties gebruiken fictieve inwoners.

### Voor de beheerder

- `jerba works`: lijst van werken met maker, tijdstip, titel en plek.
- `jerba export <werk>`: schrijft de SVG of WAV naar `data/works/` (buiten Git).
- Later toont de website (Phase 3 en 7) dezelfde bestanden in de wereld.

## Acceptatie van M2a (voorstel)

1. Een mockrun van 1000 beslissingen zonder invariantfouten. Replay geeft dezelfde staat en events.
2. Invarianten met tests: geen negatieve hoeveelheden, geen voorwerp dat ontstaat of verdwijnt
   buiten eten en aanvoer, geen pakken zonder toegang, geen eten onder de drempel.
3. Privacy: inhoud van containers zonder toegang en privéhuishoudens komt nooit in een observatie,
   herinnering of prompt (sentineltests, ook bij afgewezen acties).
4. Herstart en faultinjectie rond `take`, `put` en `eat`: geen dubbele consumptie of verplaatsing.
5. Repetitie met het echte model (ongeveer 20 minuten): minstens één geaccepteerd gesprek met
   minstens twee uitspraken; voedsel raakt niet op; het rapport toont mogelijk/gekozen per actie.
6. **Twee-uurs soak** met het echte model, met na enkele minuten een herstart (Ctrl+C en hervatten).
   Criteria worden vooraf door de lead bevestigd. Het voorstel blijft: fouten <= 5% van de aanroepen,
   prompttokens laatste kwart <= +20%, vrij RAM >= 2 GB, GPU-temperatuur < 80 C, hervatten op
   dezelfde tick zonder dubbele effecten.
7. Normale checks slagen zonder GPU, netwerk of Ollama.

## Buiten scope voor M2a

Geld, markt en prijzen; tegels en graphics; geven van voorwerpen; tijd van de dag en vrije tijd;
vijf inwoners of echte personen; creatie; groepschat; reflectie; nieuwe dependencies.

## Kleine stappen na goedkeuring

1. Domeintypen en configuratie voor voorwerpen, containers, eigendom en huishoudens, met tests.
2. Acties `take`, `put`, `eat` uit inventaris; aanvoer; invariant- en privacytests.
3. Regels uit ADR 0006: eetdrempel, energie bij lopen, reistijd, onderweg, uitnodigen.
4. Observatie met samenvatting, schema per observatie, behoeftenbeleid.
5. Rapportuitbreiding, `tests/fixtures/m2a.json`, gids `docs/milestones/M2A.md`, repetitie en soak met de lead.

Eén agent, branch `feat/m2a` vanaf `main`. Geen push, PR of merge zonder aparte autorisatie.

## Open vragen voor de technische lead

1. Akkoord met de volgorde M2a (voorwerpen) -> M2b (tijd en sociaal) -> M2c (tegels)?
2. Twee of drie fictieve inwoners in M2a?
3. Akkoord met de fictieve startwaarden (eetdrempel 30, inventaris max 5, extra energie bij lopen),
   of liever andere waarden?
4. Is de twee-uurs soak de gate aan het einde van M2a, en zijn de criteria in punt 6 goed?
5. Akkoord dat M1-databases niet gemigreerd worden?
6. Is de richting voor creatieve werken goed (pixelart, stappenpatroon voor beats, knutselen met
   materialen), zodat M2a voorwerpen daarop voorbereidt? En wil je liever eerst één hobby als proef?

## Antwoorden van de technische lead (2026-12-07)

1-5. "Akkoord met alles": volgorde M2a -> M2b -> M2c; drie fictieve inwoners, twee in één
   huishouden; eetdrempel 30; inventaris hoogstens 5; M1-databases niet migreren; twee-uurs soak met
   herstart als gate aan het einde van M2a, met de criteria uit acceptatiepunt 6.
6. Niet apart beantwoord. De lead reageerde positief op de richting en zei over een
   tentoonstellingspagina "als we dat al hebben komt dat wel goed". M2a laat alleen ruimte voor
   unieke voorwerpen; de keuze zelf valt bij de goedkeuring van M2b.

## Concept-images (genoteerd, niet in scope)

De karakterbladen in `config/*.jpg` zijn referenties voor uiterlijk (Phase 3, sprites) en
profielen (Phase 4, vijf inwoners). Ze bevatten profielinformatie van echte mensen en staan sinds
commit `3734d58` in Git. De lead koos ze voorlopig te laten staan; hun plek is een open punt.

## Aanvulling na implementatie van M2a (2026-12-07)

Geïmplementeerd op `feat/m2a`; zie [M2A.md](../milestones/M2A.md). Afwijkingen en aanvullingen ten opzichte van
het voorstel, geen van alle buiten de scope van M2a:

- **Versie en M1-compatibiliteit.** Een configuratie met `"version": "m2a"` krijgt regelversie `m2a-1`.
  Nieuwe velden hebben standaardwaarden die precies het M1-gedrag geven. Nieuw gedrag (onderweg,
  uitnodigen bij kort bezig, eten uit de inventaris) geldt alleen bij `m2a-1`. Alle M1-tests slagen
  ongewijzigd en M1-prompts zijn byte-voor-byte gelijk.
- **Routes (toegevoegd).** Met huizen van meerdere kamers ligt "thuis" niet meer naast het plein.
  Zonder routes liepen de mock en het behoeftenbeleid vast (energie 0). Inwoners kennen nu de kortste
  weg door kamers waar ze in mogen (`domain/routes.py`), en doelen mogen elke bekende kamer zijn.
  Een route gaat nooit door een kamer zonder toegang, dus dit onthult niets nieuws.
- **`people` (aanvulling).** Anderen in de kamer staan als ID en naam samen; `present` en `food` zijn
  daarom uit de M2a-prompt gehaald.
- **Schema per voorwerp.** `take` en `put` krijgen een branch per voorwerp, zodat het maximale aantal
  klopt. Een test die tijdens een mockrun elke aangeboden branch tegen de engine controleert, vond
  dat een gedeeld maximum `put` met meer stuks aanbood dan iemand had.
- **Rapport via replay.** Het rapport speelt de opgeslagen beslissingen opnieuw af in plaats van extra
  opslag te gebruiken. Op de M1-soakdatabase geeft het exact de handmatige analyse uit ADR 0006
  (`invite` 30 keer mogelijk, 0 keer gekozen).
- **Aanvoer zonder events.** Aanvoer verandert alleen de containerinhoud in het checkpoint. Er komt
  geen event bij, want elk event moet bij een beslissing horen.
- **Rooktest.** 20 beslissingen met `qwen3:8b`: 0 fouten, alle voorstellen geaccepteerd. Het liet
  zien dat een uitgenodigde wegliep omdat de samenvatting "not your turn" zei; dat is gerepareerd.
- **RAM (na de repetitie).** De repetitie toonde opnieuw minimaal ongeveer 770 MB vrij RAM. Oorzaak:
  Ollama's aparte `llama-server`-proces, dat de sampler miste, hield met mmap ongeveer 5 GB van het
  model in RAM vast. De adapter zet nu `use_mmap: false` (925 MB in plaats van 5235 MB) en de sampler
  telt `llama-server` mee. De uitleg in ADR 0006 is daar gecorrigeerd.
- **Prompt-cache (eerste soakpoging).** Ook zonder mmap groeide `llama-server` in 3 minuten tot
  ongeveer 8 GB: de prompt-cache van llama.cpp (`--cache-ram`, standaard 8192 MiB). Op aanwijzing
  van de agent zette de technische lead `LLAMA_ARG_CACHE_RAM=1024` als gebruikersvariabele en
  herstartte Ollama: daarna 1806 MB, latentie gelijk. De eerste soakpoging (`data/trials/m2a/soak.sqlite3`)
  telt niet mee; de soak start opnieuw met een nieuwe database.

## Besluit over de soakduur (2026-12-07)

De lead meldde: "ik heb net een soak gedaan van ~15 minuten weer incl herstart. Langer ga ik
hem niet laten lopen want ik heb het gevoel dat het allemaal wel goed gaat lol."
Daarmee is besloten de run niet te verlengen. De meetbestanden van `soak2.sqlite3` bevatten
273 seconden sampledekking over twee delen (ongeveer 5 min 24 s van starts tot rapporten),
niet 15 minuten. Zie [M2A.md](../milestones/M2A.md) voor de zeven criteria en herstartbewijs.
De eis van 120 minuten is niet gehaald; langdurige stabiliteit blijft onbewezen.
Dit legt geen afsluiting van M2a of goedkeuring van M2b vast.
