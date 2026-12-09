# Phase 0 — beslisdocument

Datum: 7 december 2026. Status: architectuur en uitsluitend M1a goedgekeurd door de technical lead.
Goedkeuring en bewijsgrenzen staan in decisions/0001-phase-0-proposal.md.
M1b, M1c en latere fasen vereisen afzonderlijke toestemming. Onderzoeksnotities blijven historie.

## Aanbevolen keuze

Een lokale Python-applicatie met één schrijver naar SQLite en één gedeeld Ollama-model.
Gebruik Python 3.14.10, uv/uv.lock, Pydantic aan invoergrenzen, pytest en Ruff. Gebruik
sqlite3 met versiebeheer voor SQL-migraties. Geen API, frontend, ORM of agentframework in M1.

Kies Qwen3 8B Q4_K_M voorlopig als ontwikkelmodel voor doelen en dialoog. Gemeten artifact:
`500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`, Ollama 0.40.21.
Provider blijft vervangbaar; dit is geen bewijs dat dit het beste beschikbare model is.
Qwen3 4B was minder betrouwbaar in onze kleine vergelijking; geen nieuwe aankoop nodig.

De engine bepaalt urgente behoeften, tijd, middelen, toegang en effecten. Het model krijgt
alleen toegestane observaties en mogelijke acties. Ook na het aanbieden van legale keuzes
controleert de engine de uiteindelijke aanvraag opnieuw. Doelen zijn wensen, geen bevoegdheden.

## Bewijs en grenzen

| Proef | Waarneming | Wat dit wel/niet aantoont |
|---|---|---|
| 4B, prompt v2, 10 situaties | 90% legaal, 80% voorkeur | Basale beperkingen en prioriteiten worden soms gemist. |
| 8B, zelfde 10 situaties | 100% legaal en voorkeur | Veelbelovend, onvoldoende dekking op zichzelf. |
| 8B, 50 situaties x3 | 96% legaal, 78% voorkeur; mediaan 0,447 s | Elf situaties falen iedere herhaling; geen betrouwbare autonome regelspecialist. |
| Hybride, 50 situaties | 100% legaal, 90% voorkeur | 16 keuzes door code; model 29/34 volgens voorkeur. Verbetering geldt voor de combinatie. |
| Doelen en gesprekken v1 | Vier toegestane doelen; korte weigering | Privéscène stopte vóór antwoord eigenaar; beperkte dekking. |
| Gesprekken met vaste opening v2 | Weigering gerespecteerd; eigenaar kan weigeren; reactie op gedeeld feit | Model verzint ook gedichtinhoud. Geen bewijs voor langetermijngeheugen of algemene privacy. |

Bronnen in lokale, niet ingecheckte rapporten:
- data/trials/benchmarks/20261207T133703547307Z (4B v2)
- data/trials/benchmarks/20261207T133918792790Z (8B starter)
- data/trials/benchmarks/20261207T134253804068Z (8B uitgebreid)
- data/trials/benchmarks/20261207T134722254133Z (hybride)
- data/trials/behavior/20261207T135321444543Z en 20261207T135633688364Z

GPU: hybride run piek 6857 MiB van 8192 MiB en 57,94 C; gespreksproeven pieken
60,19 C en 59,28 C. Dit zijn steekproeven van totaal GPU-gebruik, geen exclusief modelgebruik.
De eerder gemelde 82 C is een gebruikerswaarneming zonder temperatuurreeks. Pauzes en minder
aanvragen veranderden tegelijk; we kunnen het afzonderlijke effect niet kwantificeren.
De gebruiker zag niets ongewoons in Taakbeheer: praktische bevestiging, geen formele RAM-meting.
RAM-verbruik, langlopende stabiliteit en concurrerend gamen zijn nog niet gevalideerd.

## Uitspraken zijn geen wereldfeiten

Bewaar een gesprek als een uitspraak met spreker, ontvangers en simulatietijd. Een personage
dat zegt een gedicht te schrijven heeft daarmee nog geen fysiek object gemaakt. Vrije tekst
mag geen inventaris, bezit, geld, toestemming of gebeurtenis wijzigen. Daarvoor is een expliciete,
gevalideerde actie nodig. Creatieve modeltekst is geen bron van waarheid over de wereldstaat.

Onderscheid waargenomen feiten, gehoorde claims en persoonlijke doelen. Een bewust gedeeld
privéfeit mag bij ontvangers terechtkomen; de globale database of adminlog mag nooit automatisch
in hun context belanden. De engine beschermt toegang; overtuigende modeltekst vervangt dat niet.

## Beoordeling die we voorstellen

1. Harde beperkingen: ongeldige invoer/effecten worden altijd afgewezen. Bewijs via negatieve
   tests, niet alleen via het ontbreken van incidenten in een modelrun.
2. Behoeftenbeleid: code behandelt urgente behoeften met beschikbare middelen. Drempels zijn
   configureerbare spelregels; product owner kan ze later wijzigen.
3. Vrij gedrag: meerdere legale keuzes mogen zinvol zijn. De bestaande preferred_rate blijft
   behouden als naleving van een specifieke testprioriteit, niet als universele autonomiescore.

De oorspronkelijke voorgestelde gates van >=98% schema, >=95% legale eerste keuzes en
warm p95 <=15 s zijn in deze uitgebreide 8B-run gehaald. Dat sluit Phase 0 niet af:
afwijzing van alle verboden effecten, privacy van het uiteindelijke systeem en foutafhandeling
zijn slechts gedeeltelijk onderzocht. Fallback <=5% hoort bij de nog te bouwen M1-soak.
We stellen voor deze verschillende bewijslagen expliciet te accepteren, niet de gates stil te wijzigen.

## Eerstvolgende kleine implementatiestap: M1a

Goedgekeurd: twee fictieve configuraties (Mira en Sam) in een terminal met een mockprovider.
Eén publieke en twee private ruimten; alleen wachten, verplaatsen, eten en slapen in deze eerste
slice. Honger/energie, eindige voedselvoorraad, lopende activiteit, integer klok en privéwaarnemingen.
Geen echte inference, gesprek, economie of grafische interface in M1a.

Bewaar staat, activiteit, klok en events atomair in SQLite. Gebruik unieke actie-ID's voor
herstartveiligheid. Geen offline inhaaltijd: herstart hervat op de laatst vastgelegde tick.
Stabiele eventvolgorde en opgeslagen random state waar nodig. Alle bevolking via configuratie.

Acceptatie van M1a:
- 1000 mockbeslissingen zonder negatieve voorraad of ongeautoriseerde toegang.
- Gelijke start en beslissingen geven dezelfde canonieke staat en eventvolgorde.
- Onderbreking vóór/na commit levert geen dubbele consumptie; herstart herstelt lopende activiteit.
- Privégegevens ontbreken in onbevoegde observaties, ook bij afwijzingen.
- Terminal kan status tonen, stoppen en hervatten; tests hebben geen GPU/netwerk nodig.

Daarna M1b: bounded gesprekken, herinneringen en doelen; M1c: Ollama-adapter, foutafhandeling,
budgetten en twee uur soak. M1 als geheel blijft de twee autonome persistente inwoners uit BACKLOG.md.
Deze opsplitsing voorkomt dat een geslaagde databaseproef ten onrechte als complete autonomie telt.

## Open acties en eigenaar

| Prioriteit | Actie | Eigenaar / moment |
|---|---|---|
| Afgerond | Architectuur, voorlopige modelkeuze en M1a goedgekeurd | Technical lead, 2026-12-07 |
| P0 | RAM/diskruimte en operationele marge vastleggen | Development agent, vóór echte inference-integratie |
| Afgerond | Bewijsgrenzen geaccepteerd en ADR-status bijgewerkt | Technical lead + development agent, 2026-12-07 |
| P1 | Providerweigering, ongeldige schema's, time-outs en herstel volledig integreren | M1c; bestaande harness-tests zijn geen producttests |
| P1 | Rapporteren van fallbackfrequentie, herhaling, RAM, temperatuur en contextgroei | M1c-soak |
| Later | Vijf bewoners, renderer, economie, creation engine, website | Afzonderlijk goed te keuren fasen |

## Goedkeuring

Gevraagd besluit: bovenstaande lokale hybride architectuur, Qwen3 8B als voorlopig model,
SQLite zonder ORM, geen offline inhaaltijd, fictieve Mira/Sam als testconfiguraties en uitsluitend
M1a als volgende implementatieopdracht. Echte personen en hun ontbrekende eigenschappen worden
hiermee niet vastgesteld. Publiceren, pushen en betaalde diensten zijn niet inbegrepen.

Goedkeuring: expliciet ontvangen van de technical lead op 2026-12-07 voor bovenstaande
architectuur en uitsluitend M1a. Geen toestemming voor pushen, publiceren, betaalde diensten
of latere milestones. Zie ADR 0001 voor het vastgelegde akkoord.
