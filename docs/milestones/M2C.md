# M2c — lopen over tegels

De lead heeft op 8 december 2026 **M2c geaccepteerd met inwoners die door elkaar heen lopen**:
elkaar blokkeren is niet belangrijk voor deze simulatie. Statische obstakels en toegangsrechten
blijven gelden. [ADR 0009](../decisions/0009-m2c-tile-movement-proposal.md) registreert dit besluit.
Backlog: **M2c**. Implementatie: `feat/m2c`; wijziging: `fix/m2c-pass-through`.

## Gedrag en grenzen

`config/worlds/m2c_demo.json` is een fictieve wereld met versie `m2c` en expliciete
`rules_version: m2c-2`. Daarmee blokkeren inwoners elkaar nooit.
Gebruik een nieuwe database; bestaande M1/M2a/M2b-werelden behouden hun regels en laden zonder
tegelvelden. Bestaande `m2c-1`-werelden houden hun oorspronkelijke botsingsregels voor exacte
replay. M2c-configuraties zonder expliciete `rules_version` blijven daarom historisch `m2c-1`.
De relationele SQLite-schemaversie blijft 1: positie en lopende activiteit staan
in het bestaande atomische JSON-checkpoint. M2c erft inventaris, tijd, sociale acties,
gesprekshistorie, hobby's en creatieve werken van M2b.

| Onderdeel | Regel |
|---|---|
| Coördinaten | Nulgebaseerde gehele `x,y`; oost is +x, zuid is +y. Grids maximaal 64 × 64 |
| Configuratie | Iedere kamer heeft `grid.width`, `height`, `blocked` en `doorways`; iedere inwoner heeft `position` |
| Deuren | `doorways` koppelt iedere buurkamer aan één beloopbare tegel in de huidige kamer; de buurkamer heeft de terugkoppeling naar de huidige kamer |
| Validatie | Grenzen, beloopbare deuren/startposities, unieke statische blokkades en wederzijdse kamerverbindingen. Gedeelde startposities zijn toegestaan |
| Modelvoorstel | Alleen bijvoorbeeld `{"kind":"move","target":"plein"}`; geen pad, coördinaten of willekeurige tegelkeuze |
| Pad | Kortste statische BFS naar de uitgang, buren in volgorde noord/oost/zuid/west. Een onbereikbare uitgang wordt niet aangeboden en niet geaccepteerd |
| Tijd en kosten | Eén tegel of oversteek per tick. Normale honger/energie/vrije-tijdverandering over verstreken ticks; extra `move_energy_extra` alleen bij een geslaagde stap (demo: 1) |
| Oude reistijden | M2c vervangt `travel`/`move_ticks` door werkelijke tegelstappen plus één oversteek. De bestaande kamerrouter kiest nog een volgende buurkamer; hij voorspelt geen exacte wandeltijd |
| Inwoners | Mogen dezelfde tegel delen, door elkaar heen lopen en gelijktijdig dezelfde ingang gebruiken. Geen wachttijd of energiekosten door andere inwoners |
| Historische botsingen | Alleen `m2c-1` behoudt bezettingscontrole en maximaal drie opeenvolgende blokkades voor replay van oude runs |
| Toegang | Opnieuw controleren bij de daadwerkelijke oversteek. Geen toegangsrecht betekent een mislukte beweging zonder binnenkomst |
| Uitkomst | Precies één terminale uitkomst per geaccepteerde beweging: `completed` of `movement_failed`. Alleen aankomst voltooit een bezoekdoel |
| Tussenstappen | Administrator-events `movement_step`; `movement_wait` alleen in historische botsingsregels. Geen extra beslissingen, modelaanroepen of herhaalde herinneringen |
| Privacy | Generieke mislukking in de vertrekruimte, zonder blocker of reden. Geen interieur, deurcoördinaten of bewoners van verboden kamers in observatie, prompt, actieschema of feedback |
| Sociale reikwijdte | Bestaande kamer- en beschikbaarheidsregels blijven gelden; geen afstand per tegel voor gesprekken, geven of maaltijden. Een lopende inwoner blijft sociaal onderweg zoals in M2a/M2b |
| Scheduler | Loop door verschuldigde ticks totdat iemand een beslissing kan nemen; ververs sociale deadlines, doelen en geplande effecten bij iedere verschuldigde tick |
| Opslag | Positie, bestemming, volgende tick, behoeften en geordende events committen samen met de beslissing. Eén beslissingstransactie kan meerdere ticks bevatten. De blokkadeteller blijft voor oude checkpoints aanwezig |

De route wordt deterministisch uit huidige positie, bestemming en statisch grid afgeleid.
Het checkpoint hoeft daarom geen afzonderlijke padlijst te bewaren. Stop/herstart hervat de
laatste gecommitte toestand; er is geen extra commit of inferentie voor iedere tegel nodig.
Ook een slapende of stilstaande inwoner op een deurtegel verhindert binnenkomst niet.
Een ingetrokken toegangsrecht kan nog steeds een eerder geaccepteerde wandeling laten mislukken.

## Mockdemo in PowerShell

Voer uit vanaf de projectmap. Kies voor een nieuwe demonstratie een nieuwe databasenaam.

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:UV_CACHE_DIR = "$PWD\data\uv-cache"
uv run python -m jerba.cli --db data/trials/m2c/demo-pass-through.sqlite3 --config config/worlds/m2c_demo.json run --steps 80 --delay 0
uv run python -m jerba.cli --db data/trials/m2c/demo-pass-through.sqlite3 status
uv run python -m jerba.cli --db data/trials/m2c/demo-pass-through.sqlite3 run --steps 20 --delay 0
uv run python -m jerba.cli --db data/trials/m2c/demo-pass-through.sqlite3 report
```

Dit gebruikt de bestaande mockprovider. De tweede `run` opent dezelfde database en hervat.
De terminal toont bijvoorbeeld `mira: noord_slaapkamer (0,1)` en later een `completed` of
`movement_failed`, naast de laatst gecommitte posities. Tussenstappen kunnen in één transactie
vallen; dit is geen realtime animatie. `observe mira` toont uitsluitend Mira's projectie.

De noordelijke slaapkamer is het exacte 3 × 3-testgrid: Mira begint op (0,1), (1,1) is
geblokkeerd en de uitgang staat op (2,1). De mock kan eerst iets maken; bij vertrek loopt
Mira via (0,0), (1,0), (2,0), (2,1) en vervolgens naar de gekoppelde ingang. Als Sam daar
staat, loopt Mira gewoon door. De muur op (1,1) blijft een obstakel.

Historische `m2c-1` CLI-proef: `data/trials/m2c/demo-review-1.sqlite3`, 80 mockbeslissingen tot tick 68,
80 voorstellen geaccepteerd, 6 voltooide werken en matching replay in het bestaande rapport.
Na heropenen nog 20 beslissingen: 100 totaal, tick 87, replay opnieuw gelijk.
Deze telling betreft mockbeslissingen; de rapportkolom 'Modelaanroepen' is geen echte inferentie.

Nieuwe `m2c-2` CLI-proef: `data/trials/m2c/pass-through-review-1.sqlite3`, 80 beslissingen en na
heropenen nog 20. Eindstand: tick 83, replay gelijk, 50 voltooide bewegingen, 0 `movement_wait`
en 0 `movement_failed`. Beide bestaande `m2c-1`-demodatabases zijn afzonderlijk gecontroleerd:
hun replay blijft gelijk onder de oorspronkelijke regels.

## Verificatie op 8 december 2026

Nieuwe tests in `tests/test_m2c.py` controleren:

- De fixture door een nieuwe Store en een heropende Store, en historische configuraties en
  checkpoints zonder tegelvelden via dezelfde publieke ingang.
- Het exacte 3 × 3-omwegpad, een onbereikbare uitgang en een ongehinderde wandeling die oude
  reistijdvelden negeert.
- Iedere tegel/tick, behoeften en bezoekdoel; door een inwoner lopen, gedeelde deurtegels,
  gelijktijdige aankomst en hercontrole van toegang bij oversteken. Drie blokkades en reset
  na vooruitgang blijven alleen als historische `m2c-1`-regressies getest.
- Afzonderlijk getelde provideraanroepen: Mira op tick 0 en weer op aankomsttick 5, nul
  tijdens haar wandeling; Sams vijf geldige beslissingen tellen afzonderlijk.
- Een gespreksuitnodiging die op tick 4 verloopt terwijl de wandeling doorloopt tot tick 5.
- Afwezigheid van privé-interieur en bewoners in observatie, geserialiseerde modelinput,
  actieschema en afwijzingsfeedback.
- Harde procesexit (`os._exit`) voor en na commits op tick 2 (onderweg), tick 4 (uitgang)
  en tick 5 (oversteek). Heropenen en dezelfde request-ID opnieuw indienen geeft exact
  dezelfde posities, activiteiten, behoeften en geordende events als de controle.
- Precies één oversteek bij dubbele requests; replay uit vastgelegde beslissingen zonder model;
  behoud van de historische blokkadeteller bij herstart en terminalweergave van coördinaten/uitkomsten.
- 1.000 M2c-mockbeslissingen met beloopbare posities na iedere commit en exact
  gelijke replay van wereld en geordende events.
- Oude configuratie zonder `rules_version` en oud checkpoint opnieuw openen en replayen;
  gedeelde startposities toegestaan in `m2c-2` maar nog steeds afgewezen in `m2c-1`.

De herstelfixture plant Sams beslissingen op tick 2 en op de oversteek op tick 5; Rae maakt
op tick 4 de toestand vlak voor de oversteek zichtbaar. Een crash voor commit laat alle effecten
van de transactie achterwege; een crash erna bewaart ze allemaal. De tests controleren ook
normale behoefteberekening voor de slapende Sam en de lezende Rae tijdens Mira's wandeling.

Oorspronkelijke checks: Ruff lint en formatter geslaagd, **381 tests geslaagd** (waarvan 30 M2c-tests),
`git diff --check` schoon. De geaccepteerde wijziging is opnieuw volledig gecontroleerd:
**385 tests geslaagd**, waarvan 34 M2c-tests; Ruff lint/format en diff-controle geslaagd.
Uitgevoerd met Python 3.14.10 en pytest 9.2.0:

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest -p no:cacheprovider --basetemp data/test-m2c-pass-through-full-1
git diff --check
```

Gebruik bij herhaling een nieuwe `--basetemp`-map. De gedeelde uv-cache is op deze machine
niet schrijfbaar; bovenstaande `UV_CACHE_DIR` houdt de cache onder het genegeerde `data`.
De volledige suite omvat historische persistence/replay, architectuur en M2b sociale/creatieve
regressies. Geen nieuwe dependencies, echte modelrun, lange soak of grafische assets.
De M2b-beperkingen in [M2B.md](M2B.md) blijven gelden. Geen uitspraak over natuurlijke
langdurige variatie, bewegingsbalans of algemene modelkwaliteit. Acceptatie van M2c impliceert
geen Phase 3-goedkeuring; het volgende voorstel staat in [ADR 0010](../decisions/0010-phase3-observer-proposal.md).
