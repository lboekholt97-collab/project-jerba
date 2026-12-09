# M3a · Lokale wereldkijker

Open de kijker om de fictieve inwoners van een draaiende M2c-wereld te volgen.
Python bewaart hun wereld in SQLite. De kijker leest als lokale beheerder uit die database.

## Snel starten

Open PowerShell in de projectmap en gebruik het startscript. Het zet de omgeving klaar,
draait simulatie en kijker op de achtergrond en opent de browser.

```powershell
.\jerba start                    # wereld m3b_demo met de mock; hervat bij de laatste tick
.\jerba start -World m2c_demo    # een andere wereld uit config/worlds (of config/private)
.\jerba start -Ollama            # lokale Ollama-beslissingen (eigen database, model qwen3:8b)
.\jerba start -Fresh             # opnieuw beginnen met deze wereld en provider
.\jerba stop                     # stopt alles (ook als je het venster al sloot)
.\jerba status                   # wat draait er en welke werelden zijn opgeslagen
.\jerba clean                    # maakt data/tmp leeg (testuitvoer)
```

Extra opties: `-Model <naam>`, `-Steps <n>`, `-Delay <seconden>`, `-Port <n>`, `-NoBrowser`.
Wereld en provider zijn losse keuzes. Elke combinatie krijgt een eigen map
`data/runs/<wereld>-<mock|ollama>/` met `world.sqlite3` en logboeken, dus mock- en modelruns
lopen nooit door elkaar. Het script stopt altijd eerst lopende Jerba-processen.
De handmatige stappen hieronder blijven werken. Oudere M3a-databases staan in `data/trials/m3a/`.

## Start de demo handmatig

Open twee PowerShell-vensters in de projectmap. Voer **in beide vensters** deze regels uit.

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:UV_CACHE_DIR = "$PWD\data\uv-cache"
```

Start in het eerste venster de bestaande simulatie met een fictieve fixture, een nieuwe
databasenaam en de deterministische mockprovider. De pauze tussen beslissingen maakt
het lopen en de gesprekken goed te volgen.

```powershell
uv run python -m jerba.cli --db data/runs/m2c_demo-mock/world.sqlite3 --config config/worlds/m2c_demo.json run --steps 3600 --delay 1
```

Start in het tweede venster de kijker zodra de database bestaat.

```powershell
uv run python -m jerba.cli --db data/runs/m2c_demo-mock/world.sqlite3 viewer
```

Open [de wereldkijker](http://127.0.0.1:8765/) in een recente desktop- of mobiele browser
op hetzelfde apparaat. Gebruik bij een bezette poort bijvoorbeeld `viewer --port 8766`.

- Klik op een figuur of kies een naam onder **Inwoners**. Het paneel toont kamer, tegel,
  huidige activiteit en de opgeslagen waarden voor honger, energie en vrije tijd.
- De kijker opent op **Hele wereld**. In de M2c-demo staan beide huizen, het plein,
  het café en de winkel op één kaart. Paden verbinden de groene deurtegels. Op een smal scherm
  kun je horizontaal schuiven. Klik op een kamernaam of kies onder **Weergave** een detailkamer.
  Een wereld met een onbekende indeling krijgt een eigen miniatuur per kamer.
- Kies **Volgen** om de geselecteerde inwoner op de kaart in beeld te houden. In de
  detailweergave wisselt de kamer mee zodra de inwoner oversteekt. Met **Weergave**
  kies je zelf het uitzicht en stopt het volgen.
- Een tekstballon verschijnt bij een afgeleverde uitspraak. **Recent in deze kamer** toont
  de laatste activiteiten en uitspraken uit het recente eventvenster, ook als niemand meer
  in de kamer staat. Het aanbod hangt af van wat de inwoners werkelijk doen.
- Sluit alle browsertabs terwijl het eerste venster draait. Open de URL opnieuw om
  de actuele tick te zien. Je kunt ook het tweede venster met Ctrl+C stoppen en herstarten.
- Ctrl+C in het **eerste** venster stopt de simulatie. Dezelfde opdracht met hetzelfde
  databasepad hervat bij de laatst opgeslagen beslissing. Na het ingestelde aantal
  beslissingen eindigt de run vanzelf. “Verbonden” beschrijft de verbinding met de kijker.

## Gegevens en animatie

`GET /api/world` levert de actuele tick, dag/tijd, kamergrids, inwoners en een selectie
uit de laatste 96 gecommitte events. De cursor is het hoogste eventvolgnummer.
Een tab pollt circa elke 350 ms met `?since=<cursor>`; bij dezelfde cursor antwoordt
de server met HTTP 204. Checkpoint en events komen uit één SQLite-leestransactie
(`mode=ro`). De server bindt uitsluitend aan IPv4-loopback en serveert vaste assets.
De projectie bevat geen modelvoorstellen, privénotities, inventarissen of herinneringen.
Een beheerder ziet wel alle kamers en afgeleverde gesprekstekst.

De bestaande router bepaalt voor een lopende beweging de resterende tegels. Bij een
volgende update koppelt de kijker de gecommitte `movement_step`- en aankomstevents aan
diezelfde wandeling en controleert de eindpositie. Zo kan één commit meerdere zichtbare
stappen opleveren. Sprites op dezelfde tegel krijgen een kleine visuele verschuiving.
Gebruikers met verminderde animatie zien de gecommitte eindposities direct.

Bij heropenen, verbroken verbinding of ontbrekende routegegevens springt de weergave naar
het laatste checkpoint. Oude uitspraken spelen dan niet opnieuw als tekstballon.
Een snelle run kan tussen twee polls een hele wandeling afronden. De kijker bewaart
geen onbeperkte animatieachterstand. De decorstukken zijn originele aanduidingen van
statische obstakels. Er zijn geen externe assets, frontendbuild of extra dependencies.

## Verificatie van de gedeelde kaart op 9 december 2026

De kaartproef gebruikte een nieuwe fictieve SQLite-wereld en voorbereide acties. In
Chrome liep Mira van de slaapkamer via Woonkamer Noord en het plein naar het café.
De kijker tekende tussenbeelden op elk van de drie oversteken. De proef controleerde
acht wederzijdse deurverbindingen, selectie via een sprite, de afgeleverde tekstballon,
onafhankelijke selectie in twee tabs, herverbinden en horizontaal schuiven bij 390 px.
Een actieve tab met verminderde animatie tekende direct de eindpositie bij terugkeer
naar het plein. Een tweede database met een afwijkende kamer-ID opende het
miniatuuroverzicht en kon naar een detailkamer schakelen.

De 393 tests, Ruff lint en de formatcontrole slaagden. Een hele wandeling tussen twee
polls kan de kijker ook animeren wanneer alle stappen van dezelfde wandeling zichtbaar
zijn vanaf het vorige checkpoint. Bij ontbrekende stappen toont hij de eindpositie.

## Verificatie op 8 december 2026

De volledige suite telt 393 geslaagde tests. Vijf integratietests in
`tests/test_observer.py` controleren onder meer de projectie, afgeleverde tekst,
een omweg van vier tegels plus oversteek in één commit, rollback en heropenen.
Een controlewereld kreeg dezelfde 70 mockbeslissingen als de bekeken wereld.
Checkpoint, events, beslissingen en geregistreerde aanroep-ID's kwamen overeen.

Een browserproef in Chrome opende twee tabs op dezelfde fictieve wereld. Eén volgde
Mira vanuit de slaapkamer, terwijl de ander het café bekeek. De proef controleerde
de drie behoeften, de tekstballon, de zichtbare tussenbeelden en de aankomst in de
woonkamer. Beide tabs werden gesloten. Na een volgende beslissing opende de kijker
op tick 8. Een tab die zijn verbinding verloor, haalde na tien ongeziene beslissingen
tick 19 op, zonder oude tekstballonnen te herhalen. De mobiele indeling is gecontroleerd
bij een breedte van 390 pixels.
De verificatie gebruikte mockbeslissingen en een voorbereid gesprek.

Backlog **M3a**. De [scope en acceptatiecriteria](../decisions/0010-phase3-observer-proposal.md)
gelden voor de lokale beheerder.
