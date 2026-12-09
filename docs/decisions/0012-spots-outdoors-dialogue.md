# Plekken, buitenruimte en minder herhaling in gesprekken

Status: richting goedgekeurd door de lead op 9 december 2026 ("goedgekeurd"), na de
vloerbewegingsproef van `c566c42`. De goedkeuring geldt voor de drie onderdelen hieronder
en hun volgorde. Push, merge en latere fases vragen afzonderlijke toestemming.
Vervolg op backlogitem M3a, [ADR 0009](0009-m2c-tile-movement-proposal.md) en
[ADR 0011](0011-shared-world-map-proposal.md).

## Aanleiding

In een mock-run van 400 beslissingen op `config/worlds/m2c_demo.json` met `floor_steps` gebruikten
de inwoners per 5×5-kamer 3 tot 9 van de 24 vrije tegels, vrijwel alleen in kolom x=4.
Oorzaken:

- Alle deuren liggen in dezelfde kolom. Aankomst en vertrek vallen dus op dezelfde tegels.
- Een losse stap in een windrichting heeft geen doel. Eten, slapen en opbergen hebben geen
  plek in de kamer, dus er is geen reden de kamer in te lopen.
- Deuren wijzen niet naar de buurkamer op de kaart. Daardoor lopen de getekende straten om
  de kamers heen en worden de deurmarkeringen één lange streep langs de muur.
- Buiten bestaat in de engine alleen het plein van 5×5. De straten in de kijker zijn
  decoratie en een oversteek is één sprong van deur naar deur.

## Besluit

### A. Plekken in ruimtes

- Een ruimte kan in de configuratie plekken hebben: een ID, een naam, een tegel en een of meer
  functies (`sleep`, `eat`, `create`, `leisure`, `sit`). Een container kan naar een plek
  verwijzen. Plekken zijn data: een nieuwe kamer, schuur of marktkraam vraagt geen engine-code.
- Nieuwe actie `go` met als doel een plek in de huidige ruimte. De engine berekent het pad en
  loopt één tegel per tick, zonder modelaanroepen tot aankomst, net als `move`.
- Heeft een ruimte een plek voor een functie, dan moet de inwoner op zo'n plek staan om die
  functie uit te voeren. Voor een container met plek moet de inwoner op die plek staan om
  eruit te pakken of erin op te bergen. Ruimtes zonder zulke plekken werken zoals voorheen.
- Het model ziet alleen de plekken van de eigen ruimte. Het krijgt alleen de acties aangeboden
  die op de huidige tegel mogelijk zijn. De engine controleert elk voorstel opnieuw.
- Nieuwe regelversie `m3b-1`: doorloopbare tegels (zoals `m2c-2`) plus plekken. Oude werelden
  houden hun regels en blijven exact replaybaar. De losse `step`-actie blijft alleen voor
  `m2c-2` met `floor_steps`.

### B. Eén buitenruimte en kaartplaatsing in de configuratie

- Vervang in de demo het plein door één grote buitenruimte met straten en plein. Huizen, café
  en winkel krijgen een voordeur aan de kant die naar buiten wijst. Lopen buiten gaat tegel
  voor tegel in de engine. Buitenplekken zoals een bankje gebruiken hetzelfde mechanisme als A.
- De kaartpositie van elke ruimte komt in de configuratie in plaats van in `neighborhood.js`.
  Het is presentatiedata: de engine gebruikt die niet voor regels. Deuren van aangrenzende
  ruimtes liggen op de kaart tegen elkaar aan.
- De kijker tekent deuren als een opening in de muur met een duidelijke drempel.

### C. Minder herhaling in gesprekken

- Neem de prompt "expliciet reageren en stoppen" uit de taalproef van 9 december over. In het
  Nederlands daalde het aantal letterlijke herhalingen daarmee van 5 naar 1. Het model sloot
  2 van de 6 scènes zelf af. Bekend nadeel: p95 ging van 1338 naar 2483 ms.
- De engine wijst een `say` af als die letterlijk al eerder in hetzelfde gesprek is gezegd.
  Dit is deterministisch en met mocks te testen.
- Verlaag het maximale aantal beurten en voeg een afkoelperiode per paar toe. De precieze
  waarden worden in dat increment gemeten en vastgelegd.

## Volgorde en bewijs

1. A headless: configuratie, `go`, voorwaarden, observatie, mock en tests. Een mock-run toont
   per kamer de bezette tegels. Replay en herstel na onderbreking zijn gelijk.
2. A in de kijker: plekken tekenen en de wandeling naar een plek animeren.
3. B: nieuwe demofixture met buitenruimte, kaartplaatsing uit de configuratie en
   deurweergave. Er is een nieuwe database nodig.
4. C: prompt, afwijzing van herhaling en beurtlimieten, met een korte echte-modelproef.

Na elk increment: `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest`
en `git diff --check`.

## Bewijs increment 1 (9 december 2026)

Op `feat/m3b-spots`, fixture [`config/worlds/m3b_demo.json`](../../config/worlds/m3b_demo.json) (fictief,
nieuwe database nodig). Plekken: bedden, kast, koelkasten, keukentafels, bureau, werktafel,
banken, toonbank, cafétafel, winkelschap en een bankje op het plein. Een mock-run van
400 beslissingen gaf 0 afwijzingen, 69 `go`-acties, 38 keer slapen en 32 keer eten.
Bezette tegels per kamer vergeleken met dezelfde run op `m2c_demo.json` met `floor_steps`:

| Kamer | Voor | Na |
|---|---:|---:|
| Slaapkamer Zuid | 4/24 | 16/24 |
| Winkel | 4/24 | 12/24 |
| Keuken Noord | 3/24 | 8/24 |
| Woonkamers, plein | 6–9/24 | 3–4/24 |

De woonkamers en het plein worden alleen doorkruist, langs de deurkolom x=4. Dat lost
increment 3 (buitenruimte en deuren) op. De mock gaat sinds deze meting af en toe op een
zitplek zitten.

Tests in `tests/test_m3b.py`: validatie, lopen per tick zonder modelaanroepen,
voorwaarden voor slapen, eten en containers, observatie en schema van alleen de eigen
ruimte, urgente behoeften die eerst naar de plek lopen, een mock-run van 300 beslissingen
met exacte replay en heropenen tijdens een wandeling. Totaal 408 tests, Ruff en
`git diff --check` geslaagd. Beperkingen: samen eten (`meal`) is nog niet aan een tafel
gebonden. De kijker tekent plekken nog niet en animeert `go` nog niet (increment 2).
Er is geen echte-modelproef gedaan.

## Bijgestelde volgorde (9 december 2026)

De lead stelde na increment 1 de volgorde bij:

- Increment 2 en 3 worden samen één nieuwe wereld met de indeling uit PROJECT_PLAN.md: het huis
  van Laurens en Nynke, de huizen van Sadi, Guy en Rick, de afgesloten schuur van Rick, een
  speelplein, een markt, een winkel en een café rond één buitenruimte. Die wereld heeft plekken,
  deuren aan de goede kant en een kaartplaatsing in de configuratie. De kijker tekent er
  meubels bij en animeert `go`. In Git krijgt deze wereld fictieve bewoners.
- Increment 4 (gesprekken) blijft goedgekeurd.
- Echte profielen (fase 4) en het profielsjabloon zijn uitgesteld.
- De richting van fase 3 ("de wereld mooier maken") is goedgekeurd. Daarvoor volgt een eigen
  ADR met de keuze voor de renderer en de assets.

## Bewijs increment 2 en 3: de buurt (9 december 2026)

[`config/worlds/buurt.json`](../../config/worlds/buurt.json) volgt de indeling uit
PROJECT_PLAN.md met vijf fictieve bewoners. Het zijn vier huizen, de afgesloten schuur van
Noor, een café en een winkel rond één buitenruimte van 28×20. Op die buitenruimte staan een
markt met een kraam, een plein met een fontein en bankjes, en een speeltuin. Elke ruimte heeft
een kaartpositie. Gebouwen staan op geblokkeerde buitentegels en de tegels van een deurpaar
raken elkaar, wat een test controleert.

- In een mock-run van 600 beslissingen waren er 0 afwijzingen en 156 `go`-acties.
  De inwoners gebruikten 78 verschillende buitentegels en 9 tot 16 tegels per huiskamer.
- De kijker gebruikt de kaartposities uit de configuratie. Werelden zonder kaartpositie houden
  de oude indeling. De kijker tekent meubels per plek en een deurmat in plaats van het
  donkere streepje. Hij animeert `go` op dezelfde manier als `move`. Buiten staan inwoners
  vóór of achter gebouwen volgens hun positie.
- Een headless Chrome-proef op de buurt gaf geen consolefouten.
- `.\jerba start` start nu standaard de buurt.

Beperkingen: de meubels zijn tijdelijke blokjes tot de visuele fase. Het café wordt in de mock
zelden bezocht. Een honger van 90 of meer kwam in de run voor omdat vermoeidheid voorgaat.
Er is geen echte-modelproef met de buurt gedaan.

## Bewijs increment 4: gesprekken (9 december 2026)

Regelversie `m3b-2` (de buurt) heeft maximaal 4 beurten per gesprek. Een paar rust na een
gesprek 40 ticks (vier gesimuleerde uren). Een `say` die letterlijk een eerdere zin uit
hetzelfde gesprek herhaalt, wordt afgewezen. Hoofdletters, spaties en leestekens tellen
daarbij niet mee. De prompt gebruikt de variant "expliciet reageren en stoppen". Werelden op
`m3b-1` en ouder houden hun regels en blijven exact replaybaar, wat tests controleren.

Proef met het echte model: qwen3:8b Q4_K_M via Ollama 0.40.21, digest `500a1f06…`,
temperatuur 0,5. Script en databases staan in `data/trials/m3b/dialogue-bpzax1ij/`.

- **Voorbereide scènes** (hobby, appel, afscheid, elk twee keer, Nederlands, met twee
  vooraf geschreven zinnen). Alle 6 eindigden op de limiet van 4 beurten, en in geen
  enkele koos het model zelf `end`. Er waren 0 letterlijke herhalingen en 0 afwijzingen.
  Verzonnen details bleven voorkomen, zoals een appelboom in de tuin en een MIDI-toetsenbord.
  In één afscheid bijna-kopieerde Sam de zin van Mira, met alleen de naam anders. Alle runs
  replayden exact.
- **Vrije run in de buurt** van 100 beslissingen: 0 providerfouten, 0 afwijzingen, p95
  4232 ms. Het model koos 58 keer `move`, 22 keer `wait` en maar 2 keer `go`. Plekken
  werken dus met het echte model, maar het kiest ze zelden uit zichzelf. Er was één gesprek,
  dat op de limiet eindigde, met het bekende patroon "Wat ben jij aan het doen?".

Conclusie: de limiet en de afkoelperiode begrenzen herhaling, maar maken gesprekken niet
inhoudelijk beter. Mogelijke vervolgstappen, nog niet gekozen:
- de waarde van plekken in de prompt beschrijven (bijvoorbeeld "op de bank: lezen");
- gespreksonderwerpen geven uit wat iemand echt heeft gezien of gedaan;
- de p95 van 4,2 s terugbrengen met een kleinere observatie.
