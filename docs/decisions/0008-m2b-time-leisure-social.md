# ADR 0008: M2b, Nederlands, vrije tijd en sociale activiteiten

Status: **Alle stappen van M2b goedgekeurd voor implementatie**. Datum: 2026-12-07.
De lead: "ik wil dat je alles uit deze fase in één keer oppakt. En help me daarna alle
openstaande branches netjes op main te krijgen. Ik wil dadelijk wel een voorbeeldje
geknutselde dingen enzo". Dit keurt stappen 1-6 samen goed, inclusief voorbeelden en het
samenvoegen van de open branches naar main na verificatie. Implementatie op `feat/m2b`.
M2a gaat hiermee verder met de vastgelegde korte-soakafwijking; de twee-uurs-eis is niet gehaald.
M2c-tegels en latere fases blijven buiten deze opdracht. De voorstellen hieronder zijn het
implementatieplan; echte-modelmetingen worden als gemeten of nog niet gemeten gerapporteerd.

## Doel

Inwoners praten Nederlands en kunnen meer doen dan lopen en eten. Bouw voort op de
inventarissen, eigendom en permission-filtered observaties van M2a. De engine blijft de enige
schrijver van wereldstaat; modellen leveren begrensde voorstellen en creatieve data.

De repetitie had 87% `move`; de verkorte soak 78,3% van de modelkeuzes. In de soak waren alle
24 uitspraken Engels, met 22 unieke teksten maar veel inhoudelijke herhaling. Appels en soep
werden beloofd zonder overdracht. Gesprekken bestaan nu uit hoogstens zes uitspraken en het
model ziet de laatste vier. Zie [M2A.md](../milestones/M2A.md) voor meetduur en beperkingen: de twee-uurs
gate is niet gehaald. Deze waarnemingen motiveren het voorstel; ze bewijzen geen oorzaken.

## Opdeling en kleine stappen

Alle zes stappen zijn samen goedgekeurd. De tabel bewaart de oorspronkelijke opdeling.

| Stap | Inhoud | Resultaat |
|---|---|---|
| 1 — eerst bouwen na akkoord | Configureerbare taal, Nederlandse samenvatting en `say`-instructie | Een kleine taalwijziging, zonder nieuwe wereldacties |
| 2 | `give` voor gestapelde voorwerpen | Een werkelijk uitgevoerde overdracht naast gesproken beloften |
| 3 | Tijd van de dag, vrije tijd en eenvoudige hobbyactiviteiten | Alternatieven voor doelloos lopen |
| 4 | Begrensde gesprekshistorie en één gezamenlijke activiteit | Aansluiten op eerdere gesprekken en samen iets doen |
| 5 | Eén creatieve hobby als proef: tekenen | Uniek werk dat de beheerder kan bekijken |
| 6 — later binnen apart akkoord | Beats en knutselen | Beluisterbare werken en materiaalverbruik |

## Detail

### Stap 1: gesprekken in het Nederlands

Voorgesteld veld `language` op M2a-configuraties, aanvankelijk alleen `nl` en `en`. Nieuwe
fictieve M2a-configuratie kiest `nl`; ontbrekend veld behoudt Engels voor bestaande werelden.
De taal wordt met de wereldconfiguratie opgeslagen en verandert bij herstart niet stilzwijgend.
De samenvatting in `adapters/providers/ollama.py` gebruikt die taal. De systeemtekst instrueert
expliciet dat `say.text` in de wereldtaal moet zijn. JSON-sleutels en actienamen blijven Engels.
M1-prompts blijven byte-voor-byte gelijk, bewaakt door `test_m2a_prompt.py`.

Geen automatische taalherkenner, vertaalmodel of extra reparatie-aanroepen. Promptsturing is
geen taalgarantie: meet het resultaat handmatig in een korte repetitie door de lead. Voorstel:
minstens 20 uitspraken, minstens 95% Nederlands, providerfouten en breaker elk <=5%, en p95
latentie hoogstens 20% boven de soakbaseline van 981 ms bij dezelfde modelinstellingen.
Rapporteer aantallen, taalverdeling, latentie en prompttokens; een te kleine steekproef blijft
onvoldoende bewijs. Dit zijn voorgestelde criteria, nog niet goedgekeurd.

### Geven

`give(target, item, quantity)` draagt 1-3 stuks uit de eigen inventaris over aan een aanwezige
ontvanger met voldoende ruimte. Geen overdracht onderweg of op afstand. Controleer voorraad,
co-locatie en capaciteit onafhankelijk van het modelschema; wijzig beide inventarissen en het
event atomair met een stabiel actie-ID. Hoeveelheden blijven behouden. Een uitspraak zoals
"hier is een appel" is een claim en heeft zelf geen effect. Het schema onthult geen private
inventaris van de ontvanger; de exacte manier om capaciteit zonder lek te valideren moet bij
deze stap worden uitgewerkt (bijvoorbeeld generieke afwijzing zonder aantallen).

### Tijd, vrije tijd en hobby's

Leid dag en dagdeel deterministisch af uit integer ticks en configureerbare daglengte/starttijd,
zonder wandklok of offline inhaalstappen. Voeg een begrensde vrije-tijdsbehoefte toe met integer
verval en herstel; hobbyactiviteiten kosten ticks. Gebruik eerst fictieve, configureerbare
waarden en hobby's. Behoeftenbeleid blijft urgente honger en slaap afhandelen. Tijdinformatie
helpt keuzes maken, maar dwingt geen volledig dagschema af.

### Herinnering en sociale activiteit

Begin met maximaal twee eerdere gesprekken per gesprekspartner, maximaal vier uitspraken per
gesprek, binnen het bestaande contextbudget. Selecteer deterministisch uit eigen ontvangen
claims met spreker en tick; geen globale transcriptzoeker en geen extra samenvattingsmodel.
Claims blijven claims. Test expliciet dat gesprekken tussen anderen niet worden opgehaald.

Begin sociaal met samen eten: uitnodiging, acceptatie, een eindige duur, en per deelnemer eten
uit de eigen inventaris volgens de eetdrempel. Valideer beschikbaarheid bij acceptatie en
voorkom dubbel voedselverbruik bij herstart. Geen nieuwe onbegrensde gespreksketen; spelletjes
kunnen volgen nadat deze eerste gezamenlijke activiteit is beoordeeld.

### Creatieve werken

Volg ADR 0007: model levert data, eigen code exporteert bestanden. Eerst tekenen met een
16x16 raster en maximaal acht paletkleuren, titel en korte beschrijving. Eén extra begrensde
aanroep met vast schema, expliciete context/outputlimiet en zonder automatische retryketen.
Meet vooraf of 256 cellen plus metadata binnen het gekozen budget passen; neem de eerdere
schatting van ongeveer 300 tekens niet als bewezen tokenbudget over.

Na validatie plant de engine de activiteit; voltooiing maakt precies één uniek voorwerp met
stabiel ID, maker, eigenaar, locatie en gevalideerde inhoud. Bewaar externe beslissingen zodat
replay geen model hoeft aan te roepen. Ongeldige inhoud geeft een begrensde fallback, geen werk.
Een herstart tijdens maken mag geen extra modelbeslissing of dubbel voorwerp opleveren.

`jerba works` is een beheerderlijst; `jerba export <werk>` schrijft door eigen code gebouwde
SVG naar `data/works/`. Escape tekst, gebruik vaste elementen en kleuren, geen scripts, externe
verwijzingen of door het model gekozen bestandspaden. Inwoners zien alleen werken die hun
observatierechten toelaten; beheerderinzage geeft inwoners geen kennis.

Beats volgen eventueel met 16/32 stappen, 60-180 BPM en allowlisted sporen/noten; eigen
standaardbibliotheekcode maakt WAV. Knutselen verbruikt geconfigureerde materialen en maakt
een uniek voorwerp. Dit is geen vrije constructie-engine of uitvoerbare modelcode.

## Acceptatie (voorgesteld)

1. Stap 1 haalt de taalmeting hierboven; alle M1-promptregressies blijven gelijk.
2. `give` behoudt voorraad en eigendom, respecteert capaciteit/toegang en is herstartveilig.
3. Tijd, vrije tijd en activiteiten zijn deterministisch en worden atomair opgeslagen.
4. Gespreksherinneringen bevatten alleen eigen ontvangen claims en blijven binnen vaste grenzen.
5. Een gezamenlijke maaltijd met echte gevolgen is met mocks en een korte modelrun aangetoond.
6. Eén tekening kan veilig geëxporteerd worden; ongeldige creatieve data, privacy, budgetlimieten
   en onderbroken voltooiing zijn getest. Beats/knutselen krijgen eigen criteria bij hun akkoord.
7. Ruff, pytest en architectuurtests slagen; echte-modelruns blijven apart en door de lead gestart.

Geen nieuwe twee-uurs gate stilzwijgend opleggen: de lead bepaalt gewenste duur en bewijsniveau
voor M2b vooraf. Vermeld kortere metingen steeds als beperking.

## Buiten scope

M2c-tegels, graphics/website, echte personen of hun eigenschappen, Phase 4-relaties en reflectie,
economie, vrije constructie, externe generatieve diensten, nieuwe dependencies en groepschat.
De concept-images in `config/*.jpg` zijn geen bron voor deze fictieve configuraties.

## Oorspronkelijke open vragen (beantwoord met de opdracht voor alle stappen)

1. M2a afsluiten met de vastgelegde afwijking van de twee-uurs gate?
2. Alleen stap 1 (Nederlands) nu goedkeuren, inclusief de voorgestelde taalmeting?
3. Is de resterende volgorde passend, met tekenen als eerste creatieve proef?
4. Welke korte meetduur en gedragscriteria wil de lead voor de latere stappen accepteren?

## Implementatie en gemeten afwijkingen (2026-12-07)

- Nieuwe wereldversie `m2b` / `m2b-1`, zonder automatische migratie. M1- en bestaande
  M2a-prompts behouden hun eerdere vorm; taal is configureerbaar voor M2a/M2b en wordt opgeslagen.
- Fictieve regels: dag 240 ticks vanaf 08:00, vrije tijd daalt 1/tick en herstelt 40 na een
  activiteit. Lezen duurt 6 ticks, maken 8, samen eten 3. Starten van lezen/maken kan bij
  vrije tijd <=70. Een modelproef bleef anders ontspannen bij 100/100. Lezen is `leisure`;
  tekenen, beats en knutselen zijn altijd `create`, zodat de activiteit een werk oplevert.
- Werken staan als unieke eigendommen in de kamer waar ze gemaakt zijn (thuis), maximaal 12
  per maker, configureerbaar. Ze zijn in deze snede niet verplaatsbaar/verhandelbaar. `give`
  draagt gestapelde inventarisvoorwerpen over; capaciteit van anderen blijft verborgen en een
  volle ontvanger geeft een generieke afwijzing. Het schema belooft dus geen succes bij geven.
- Samen eten: uitnodiging verloopt na 4 ticks. Acceptatie controleert beide deelnemers en
  reserveert hun eigen eten atomair; beiden voltooien op dezelfde tick. Een korte wachtactie
  van de uitnodiger kan worden onderbroken, met een event. Geen dubbele portie na herstart.
- Gesprekshistorie: per partner twee afgeronde gesprekken met vier eigen/ontvangen claims;
  observatie maximaal 16 eerdere claims bij aanwezige gesprekspartners. Oudste claims worden
  uit de prompt gelaten bij budgetdruk, niet uit de opgeslagen geschiedenis.
- **Pixelrepresentatie aangepast na meting:** het model leverde bij het directe raster drie
  lege beelden (eerste ook met te lange beschrijving). Nu stelt het 1-24 gekleurde rechthoeken
  voor, begrensd binnen 16x16; eigen code maakt het raster. De engine valideert het uiteindelijke
  raster opnieuw. De opgenomen beslissing bevat het raster, dus replay vraagt niets aan het
  model. Geen gegenereerde SVG-code. Beats blijven patronen; stille beats/lege rasters weigeren.
- Eén extra ontwerpaanroep per `create`, geen retries. Eigen budget: maximaal 2000 geschatte
  prompttokens en 1024 outputtokens (lager bij kleinere context), binnen de ingestelde context.
  Het bestaande lokale HTTP-time-outbeleid geldt per aanroep. Het rapport toont ontwerpaanroepen
  apart: `model_calls` blijft beslisaanroepen, `model_requests_total` telt ontwerpen mee.
- Knutselen verbruikt in de fictieve configuratie 2 papier + 1 lijm, meteen bij de geaccepteerde
  start; een invalide ontwerp verbruikt niets. Materialen worden via de winkel aangevuld.
- **Metingen en voorbeelden:** zie M2B.md. Atelierproef geslaagd, 24/24 Nederlandse uitspraken,
  gezamenlijke maaltijd met echte porties. Het voorgestelde p95-taaldoel is **niet gehaald**:
  1732 ms tegenover maximaal 1177,2 ms. Gesprekken blijven herhalen en kunnen zaken verzinnen.
  Dit is geen volledige acceptatie van alle oorspronkelijke meetdoelen en geen lange soak.
