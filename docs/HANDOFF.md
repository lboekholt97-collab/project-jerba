# Overdracht na M3a

## Stand op 9 december 2026

- `main` bevat alles tot en met ADR 0013 (de visuele fase).
- Opgeruimd: werelden staan in `config/worlds/`, historische fixtures in `tests/fixtures/`,
  echte afbeeldingen in `config/private/` (niet in Git). Docs zijn verdeeld over
  `milestones/`, `research/`, `decisions/` en `original/`. In `data/` staan `runs/` (per wereld
  en provider), `trials/` (bewaarde metingen) en `tmp/` (testuitvoer). Zie de README.
- `.\jerba start` draait nu de nieuwe wereld `buurt` (ADR 0012, increment 2 en 3) met de mock.
  Andere werelden kies je met `-World`.
- `uv run pytest` schrijft zonder extra opties naar `data/tmp/pytest`.
- ADR 0012 is volledig uitgevoerd: plekken, de buurt met buitenruimte en de gespreksregels
  `m3b-2`. Bekijk de modelproef onderaan de ADR. Het model gebruikt plekken zelden uit zichzelf.
- [ADR 0013](decisions/0013-visual-phase-proposal.md) is goedgekeurd en uitgevoerd: warme
  pixelart-stijl, zoomen en schuiven, echte deuren, dag en nacht, een dichte schuur met dak en
  slot die ook de kijker niet van binnen toont, en plaatjes per inwoner. Gedeelde plaatjes staan
  in `assets/shared/`, privéplaatjes in `config/private/inhabitants/<id>/`. Zie
  [ASSETS.md](milestones/ASSETS.md).
- De echte wereld staat in `config/private/jerba.json` (niet in Git): `.\jerba start -World jerba`.
  Alleen naam, huis en huishouden; andere eigenschappen zijn nog leeg.
- De buurt heeft na deze levering een nieuwe database nodig: `.\jerba start -Fresh`.
- Volgende stappen (voorstel, niet besloten): eigen plaatjes per inwoner maken met de prompts uit
  ASSETS.md, gedeelde meubelplaatjes, en het profielsjabloon voor echte eigenschappen.
- Voor de lead: 24 lege testmappen in `data/` vragen beheerdersrechten om te verwijderen.

## Vloerbeweging in de demo

Met `.\jerba start` kunnen inwoners nu ook op gewone vloertegels stappen in kamers en op
het plein. De deurmarkering is een smalle drempel. De launcher gebruikt hiervoor aparte
werelden met de suffix `-floor.sqlite3`. Zie [M3A.md](milestones/M3A.md).

## Gedeelde kaart klaar voor beoordeling (9 december 2026)

Astra heeft op verzoek van de lead [ADR 0011](decisions/0011-shared-world-map-proposal.md)
uitgevoerd op `feat/shared-world-map`. Start de demo met `.\jerba start` en kies **Hele wereld**.
Selecteer een inwoner en klik op **Volgen** om de oversteek tussen huizen en plein te bekijken.
De browserproef volgde Mira tot het café. Bediening, verificatie en grenzen staan in
[M3A.md](milestones/M3A.md). De volgende stap is de kaart visueel beoordelen.

## Eerder M3a-checkpoint

De lead heeft op 8 december 2026 opdracht gegeven voor de lokale M3a-kijker.
De implementatie staat op `main` bij commit `aba9279` en is klaar voor beoordeling door de lead.
Start de simulatie en de browserkijker volgens [M3A.md](milestones/M3A.md). De kijker leest dezelfde
SQLite-database via een afzonderlijk proces. De volgende stap is de kijker beoordelen
met de criteria uit [ADR 0010](decisions/0010-phase3-observer-proposal.md).

## Taalproef en overdracht naar Astra (9 december 2026)

**Model voor de inwoners:** behoud `qwen3:8b` Q4_K_M via Ollama. De Engelse hobby- en
appelscènes lazen in deze proef natuurlijker. In het Engels herhaalden beide inwoners
hun afscheid tot aan de beurtlimiet. Ook kwamen verzonnen details voor, zoals een
optreden in het café. De proef geeft onvoldoende reden om de standaardtaal te wijzigen.

Sol draaide drie voorbereide scènes met de fictieve Mira en Sam (hobby, appel, afscheid),
elk twee keer per taal en per prompt. Elke scène begon met twee vooraf geschreven
uitspraken. Het model koos vervolgens maximaal vier acties met beperkte alternatieven.
Per run is een nieuwe M2c-database gebruikt. Zelfde modeldigest en Ollama-versie als in
[het Phase 0-besluit](milestones/PHASE_0_DECISION.md), temperatuur 0,5 en context 4096.

| Prompt | Taal | Modelaanroepen | Letterlijk herhaalde uitspraken | Zelf afgerond | p95 |
|---|---|---:|---:|---:|---:|
| Bestaand | Nederlands | 24 | 5 | 0/6 | 1338 ms |
| Bestaand | Engels | 24 | 6 | 0/6 | 1217 ms |
| Expliciet reageren en stoppen | Nederlands | 22 | 1 | 2/6 | 2483 ms |
| Expliciet reageren en stoppen | Engels | 24 | 8 | 0/6 | 1348 ms |

Een herhaling is een modeluitspraak die letterlijk eerder in dezelfde scène voorkwam,
inclusief de twee vooraf geschreven uitspraken. In beide promptvarianten ging elke
scène die het model zelf niet afsloot tot de beurtlimiet. De twee Nederlandse afsluitingen
waren beide afscheidsscènes. Alle 24 databases replayden exact en de 94 modelaanroepen
hadden nul providerfouten en nul engineafwijzingen. Dit zijn korte voorbereide
gesprekken. De alternatieve prompt draaide uitsluitend in de proef. Lokale scripts,
rapporten en databases staan onder `data/trials/m3a/dialogue-u16k_4gv/` en
`data/trials/m3a/dialogue-prompt-xfxfaz53/`.

**Voor Astra:** beoordeel de eerste snede van de gedeelde kaart in
[ADR 0011](decisions/0011-shared-world-map-proposal.md). Het voorstel bevat het startpunt
in de code en de controle voor één zichtbare wandeling van huis via het plein naar
het café. De keuze is GPT-6.2 Astra met High reasoning voor ontwerp en review. De lead
beoordeelt M3a en beslist over de uitvoering van het kaartvoorstel.

## Gebruikersfeedback na eerste proef met de kijker (8 december 2026)

Dit zijn waarnemingen en wensen, geen goedgekeurd scope; elke uitbreiding vraagt een voorstel
van de lead (zie [ADR 0010](decisions/0010-phase3-observer-proposal.md)).

- **Gesprekken:** blijven vaag en herhalend. Dit is dezelfde beperking als in de M2b-metingen
  hieronder, maar nu zichtbaar in de kijker. Mogelijke richtingen (nog niet gekozen): minder
  frequente spreekbeurten, herhalingsdetectie of sterkere gespreksgeschiedenis in de prompt. Bijv: ik houd van x, waar houd jij van? Ik houd van y, waar houd jij van? Ik houd van x, vind jij y leuk? etc,
- **Wereldindeling:** de kamers staan nu als losse blokjes naast elkaar en de inwoners lijken
  "hier en daar te spawnen". Gewenst: één samenhangende omgeving waarin huisjes en kamers op
  hetzelfde beeld staan, met zichtbare verbindingen, zodat een oversteek als lopen leest. Dit raakt
  de kijker (één gezamenlijke kaart) en mogelijk de wereldlayout (kamerposities in de config).
  De `Hele wereld`-weergave is een tussenstap: alle kamers tegelijk, nog zonder gedeelde kaart.
- **Starten:** `.\jerba start` is de snelle route, zie [M3A.md](milestones/M3A.md). `-Ollama` en `-Fresh`
  zijn te combineren: `.\jerba start -Ollama -Fresh` wist alleen de Ollama-database
  (`data/trials/m3a/ollama.sqlite3`), nooit de mockdemo.

## Historische overdracht na M2c

Bijgewerkt op 8 december 2026. De lead heeft de vier M2c-implementatiestappen uit commit
`f19b395` op 8 december opgedragen. Die autorisatie staat in
[ADR 0009](decisions/0009-m2c-tile-movement-proposal.md). De lead heeft M2c daarna geaccepteerd
met de wijziging dat inwoners elkaar niet blokkeren: de simulatie is belangrijker.

- M2c is gebouwd op `feat/m2c`; wijziging op `fix/m2c-pass-through`. Nieuwe fixture: versie
  `m2c`, expliciete `rules_version: m2c-2`, uitsluitend headless.
- Nieuwe fictieve fixture `config/worlds/m2c_demo.json`; begin met een nieuwe database.
- Grids, posities, vaste BFS-volgorde, lopen per tick, toegangscontrole bij oversteken en
  atomair herstel/replay zijn geïmplementeerd. Inwoners mogen dezelfde tegel delen; alleen
  statische obstakels en toegangsrechten begrenzen lopen. Oude `m2c-1`-databases behouden
  de oorspronkelijke botsingsregels en blijven replaybaar. Start voor de wijziging een nieuwe database.
- De beheerderterminal toont kamer, coördinaten, lopende bestemming en bewegingsuitkomst.
- Handleiding, exacte regels, bewijs en beperkingen: [M2C.md](milestones/M2C.md).
- Checks na de wijziging: Ruff lint/format en diff-controle geslaagd, 385 tests geslaagd;
  34 M2c-tests inclusief harde procesexit, dubbele requests en 1.000 mockbeslissingen/replay.
  Nieuwe CLI-proef: 80 beslissingen + heropenen en 20 hervatten, replay gelijk op tick 83;
  50 aankomsten, geen wachtende of mislukte bewegingen. Oude demo's blijven exact replaybaar.
- Volgende voorstel: een kleine lokale visuele observer, zie
  [ADR 0010](decisions/0010-phase3-observer-proposal.md). Push/merge en Phase 3-implementatie
  zijn niet geautoriseerd.
  De onderstaande M2b-meetgrenzen blijven gelden; M2c voegt geen echte-modelsoak toe.

## Historische overdracht na M2b

Bijgewerkt op 7 december 2026. Lees AGENTS.md, PROJECT_PLAN.md, docs/milestones/PHASE_0.md en
[ADR 0008](decisions/0008-m2b-time-leisure-social.md) voor de autorisatie en invarianten.

## Wat is uitgevoerd

- M2a-soak geanalyseerd: 273 seconden sampledekking over twee delen, herstart op tick 35,
  replay gelijk, 0 fouten, vrij RAM minimaal 6846 MB. De lead wil niet langer draaien.
  De twee-uurs-eis is niet gehaald; zie M2A.md en ADR 0007.
- Alle zes stappen van M2b zijn op opdracht van de lead ge?mplementeerd: Nederlands,
  geven, tijd/vrije tijd, gesprekshistorie, samen eten, tekenen/beats/knutselen en export.
- Nieuwe wereldversie m2b-1, nieuwe database nodig. Bestaande M1/M2a-werelden blijven werken.
- Zie [M2B.md](milestones/M2B.md) voor commando's, exacte grenzen, tests en modelmetingen.
- Echte-modelvoorbeelden: `data/trials/m2b/atelier/index.html` (buiten Git), met drie voltooide werken.
  De modellen maken eenvoudige blokvormen en stappenpatronen; dit zijn geen hoogwaardige assets.

## Gemeten beperkingen

- Taalproef: 24/24 Nederlands, geen fouten, maar p95 1732 ms is boven het oorspronkelijke
  doel van 1177,2 ms. Gesprekken herhalen en verzinnen nog feiten; claims blijven claims.
- De taal- en maaltijdproeven zijn voorbereide situaties. De atelierfixture zet inwoners
  thuis met materialen. Geen bewijs voor spontane variatie in lange autonome runs.
- Herinnering, werkvoorraad en modelaanroepen zijn begrensd. Werken staan in de kamer van
  de maker; geven/verplaatsen van unieke werken is geen actie in deze snede.
- Geen lange soak gedraaid; geen stilzwijgende acceptatie van alle oorspronkelijke meetdoelen.

## Git en volgende opdracht

De lead autoriseerde na M2b alle open branches naar main te brengen. De werkbranches
`docs/before-world`, `feat/m2a`, `docs/m2b-proposal` en `feat/m2b` vormen ??n keten;
??n merge van de tip neemt de hele keten mee. Oude M1-branches zijn al in main opgenomen.
Controleer altijd de actuele refs/status voor nieuwe Git-operaties. Deze leveringsopdracht
is geen algemene autorisatie voor latere merges of pushes.

Op dit historische M2b-checkpoint waren M2c-tegels en latere fases **niet goedgekeurd**.
Eerst een volgende opdracht van de lead; geen automatische uitbreiding naar graphics,
echte profielen, economie of vrije constructie.

Checks op deze machine: `uv run ruff check .`, `uv run ruff format --check .`,
`uv run pytest`, `git diff --check`.
Er zijn 349 tests geslaagd; standaard Temp en pytest-cache hebben permissieproblemen.
