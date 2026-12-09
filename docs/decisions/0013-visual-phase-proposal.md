# Visuele fase: een mooiere wereld

Status: **goedgekeurd** door de lead op 9 december 2026, met de aanvullingen in het
besluit hieronder, en uitgevoerd op dezelfde dag (zie Uitvoering). Het oorspronkelijke
voorstel staat eronder ter verwijzing.

## Besluit van de lead (9 december 2026)

- De huidige stijl is te simpel. De wereld moet de stijl krijgen van de conceptbladen in
  `config/private/`: warme, gedetailleerde pixelart.
- Inzoomen en schuiven op de kaart.
- Echte deuren. Een privéruimte zoals de schuur krijgt een slot en een dak. Ook de beheerder
  kan er niet in kijken: de kijker toont alleen dat iemand binnen is.
- Gezelliger: warm palet, planten, kleden, lampen, dag en nacht.
- Gedeelde en privé assets. Gedeelde assets (`assets/shared/`, in Git) zijn voor de hele
  wereld. Privé assets staan per inwoner in `config/private/inhabitants/<id>/`, nooit in Git.
  Beide hebben een `inbox/` voor nieuwe plaatjes, zoals plaatjes die met ChatGPT zijn
  gegenereerd. `.\jerba assets` verwerkt ze tot sprites.
- Pillow is toegestaan, alleen in de asset-tool.
- De echte bewoners komen in dezelfde ene wereld, in een configuratie in `config/private/`.
  Alleen naam, huis en huishouden uit PROJECT_PLAN.md; ontbrekende eigenschappen blijven leeg.
- Renderer: Canvas 2D. Vloeren, muren en deuren worden door code getekend in het palet van de
  conceptbladen. Personages en spullen zijn plaatjes, met het huidige poppetje als terugval.
- Alles in één levering.

## Uitvoering (9 december 2026)

Wat er nu is:

- **Stijl.** Warm palet uit de conceptbladen: houten vloeren met planken, crème muren met
  lambrisering en houten lijst, ramen met gordijnen, kleden, planten, staande lampen, een
  stenen buitenkant, gras met bloemetjes en een hekje rond de buurt. Tuinpaden volgen de
  kortste wegen tussen de deuren. Ook de pagina zelf heeft het warme palet.
- **Dag en nacht** volgt de simulatieklok: donker tussen 20:30 en 05:00, met schemering ervoor
  en erna. 's Nachts geven lampen licht en gloeien de ramen van kamers waar iemand is.
- **Zoomen en schuiven.** Scrollen zoomt rond de muis, slepen verschuift, knoppen `+`, `−` en
  `Passend`. Volgen houdt de inwoner in het midden en zoomt in. Een link als
  `#kamer=buiten&zoom=3` opent ingezoomd op een ruimte; `#weergave=cafe` opent één ruimte.
- **Deuren.** Elke deur heeft een kozijn en een deur die open staat naar binnen, met een knop.
  Een deur naar een geheime ruimte is dicht en heeft een hangslot.
- **Geheime ruimte** (`"secret": true` in de configuratie, nu de schuur). De kijker tekent een
  dichte schuur met een dak en een hangslot. De projectie stuurt geen inrichting, plekken,
  posities, activiteiten of gebeurtenissen van binnen mee, alleen wie er binnen is en het
  binnenkomen en weggaan. Is er iemand binnen, dan brandt er licht achter de gordijnen en
  rookt de schoorsteen. Een geheime ruimte kan niet openbaar zijn.
- **Plaatjes.** `.\jerba assets` verwerkt elke `inbox/` (gedeeld en per inwoner) met Pillow. De
  kijker laadt `front`, `back`, `sit`, `sleep` en `portrait` per inwoner en meubels per soort,
  en tekent zelf als een plaatje ontbreekt. Uitleg en ChatGPT-prompts:
  [ASSETS.md](../milestones/ASSETS.md). De server geeft alleen PNG's uit de twee asset-mappen,
  alleen voor inwoners van de geopende wereld, met een vaste padvorm.
- **Echte wereld.** `config/private/jerba.json` (niet in Git) heeft dezelfde indeling als de buurt
  met de vijf bewoners uit PROJECT_PLAN.md en een schuur als geheime ruimte. Alleen naam,
  huis en huishouden; de notitie is "Niet opgegeven.", hobby's zijn leeg. Een wereld met
  `"fictional": false` moet `"private": true` hebben, en de CLI weigert zo'n wereld buiten
  `config/private/`. Start met `.\jerba start -World jerba`.
- **Eerste sprites** zijn uitsneden van de conceptbladen (vooraanzicht en achteraanzicht van elke
  inwoner), verwerkt met de tool. Ze staan in de privémappen.

Bewijs: `uv run ruff check .`, `uv run ruff format --check .` en `uv run pytest` (421 tests)
slagen. Nieuwe tests in `tests/test_visual.py`: de projectie laat in 40 mock-stappen niets van
binnen de schuur zien terwijl de regels de werkbank houden; de configuratieregels; de CLI-weigering;
de asset-tool op synthetische plaatjes (achtergrond en vloertegel weg, maat, plaats, origineel
verplaatst, onbekende naam overgeslagen, geen pad buiten de map); de asset-server (geen andere
inwoners, geen conceptblad, geen `..`). Headless Chrome zonder consolefouten op de buurt overdag
en 's nachts, ingezoomd, de dichte schuur en de privéwereld met de vijf sprites.

Grenzen:

- De schuur is alleen in de kijker dicht. De database bevat de volledige staat, want de regels
  hebben die nodig. Wie het SQLite-bestand zelf opent, kan erin kijken.
- Meubels zijn nog door code getekend; er staan nog geen gedeelde meubelplaatjes in
  `assets/shared/`. De kijker gebruikt ze zodra ze er zijn.
- De sprites uit de conceptbladen zijn klein en hebben soms resten van een sokkel of schaduw
  bij de voeten. Losse plaatjes per pose worden beter.
- Lopen is een verschuiving met een kleine wip, geen loopanimatie met frames. Er zijn twee
  richtingen (voor en achter), gespiegeld voor links en rechts.
- Werelden zonder kaartposities (de oude demo's) houden het tegeloverzicht zonder zoom.
- De buurt heeft een nieuwe database nodig (`.\jerba start -Fresh`), omdat de configuratie
  is veranderd (de schuur is geheim).

## Oorspronkelijk voorstel

Op 9 december 2026 keurde de lead de richting
goed ("de wereld mooier maken", fase 3 in PROJECT_PLAN.md). Dit document vraagt om de keuze
voor de renderer en de bron van de assets. Vervolg op [ADR 0010](0010-phase3-observer-proposal.md)
en [ADR 0012](0012-spots-outdoors-dialogue.md).

## Uitgangspunt

De kijker tekent nu alles met code in Canvas 2D, met blokjes in tegelcoördinaten. Dat werkt
en is snel, maar de meubels en personages zijn tijdelijk. PROJECT_PLAN.md vraagt om
isometrische pixelart in de stijl van Habbo, herkenbare personages, bewegingsanimatie,
blijvende meubels, tekstballonnen en dag en nacht. De assets moeten origineel zijn: geen
Habbo-materiaal.

Ongewijzigde invarianten: de browser bepaalt niets over de wereld. Uiterlijk en kaartplaatsing
zijn presentatiedata zonder invloed op regels. Echte profielen en afbeeldingen blijven in
`config/private/`.

## Keuze 1: renderer

| Optie | Voordeel | Nadeel |
|---|---|---|
| **Canvas 2D houden** (aanbevolen) | Geen nieuwe afhankelijkheid of buildstap. De bestaande dieptesortering, animatie en tests blijven bruikbaar. | Bij veel animaties zelf optimaliseren. |
| Phaser 3 | Sprites, animaties, camera en zoom zitten erin. Het projectplan noemt Phaser. | Extra JavaScript-bibliotheek en herschrijven van de kijker. Meer werk voordat je iets mooiers ziet. |

Advies: Canvas 2D houden en sprites als afbeeldingen laden. Overstappen kan later als de
prestaties dat vragen. De tekencode staat al los van de projectie, dus dat blijft mogelijk.

## Keuze 2: bron van de assets

| Optie | Hoe | Kosten |
|---|---|---|
| **A. Eigen pixelart, door code getekend en verfijnd** | Dezelfde aanpak als nu, maar met echte vormen, schaduw en details. Personages worden samengesteld uit lagen (huid, haar, baard, bril, kleding). | €0, alles in Git. Wordt minder rijk dan getekende art. |
| **B. Vrije isometrische assetpakketten (CC0) plus eigen personages** | Meubels en buitenobjecten uit een CC0-pakket, zoals de isometrische sets van Kenney. Personages zelf in lagen zoals bij A. | €0. Licentie per pakket vastleggen. Stijl moet bij elkaar passen. |
| C. Zelf of samen getekende sprites | Een sprite sheet per meubel en personage, bijvoorbeeld in Aseprite (ongeveer €20). | €0–30, past binnen het plan. Kost de meeste tijd. |

Advies: begin met **A** voor personages, en kies voor meubels tussen A en B na een korte proef
met beide in één kamer.

## Voorgestelde stappen na goedkeuring

1. **Uiterlijk in de configuratie.** Inwoners krijgen een optioneel veld `appearance` (huid,
   haar, baard, bril, kleding). Dat is presentatie, net als `map`. Ruimtes krijgen een `theme`
   in plaats van kleuren die van de kamer-ID afhangen. Fictieve bewoners krijgen een fictief
   uiterlijk. Een uiterlijk voor echte mensen komt later uit `config/private/`.
2. **Personages in lagen.** Een sprite met loop- en zitpose, getekend vanuit het uiterlijk. Ook
   het portret in de inspecteur komt daaruit.
3. **Meubels per soort plek.** Bed, tafel, bank, koelkast, kast, toonbank, kraam, schommel en
   meer, met een vaste tekenfunctie of afbeelding per soort.
4. **Dag en nacht.** Een belichting die de bestaande simulatieklok volgt, met lampen
   bij de plekken.
5. **Inzoomen en volgen op de kaart** van de buurt, zodat je ook op een groot scherm de
   personages goed ziet.

Bewijs per stap: een screenshot met headless Chrome zonder consolefouten en de bestaande
observertests. Na stap 1 ook een test dat `appearance` en `theme` geen invloed hebben op regels
en replay.

## Gevraagd besluit van de lead

Kies de renderer (advies: Canvas 2D) en de bron van de assets (advies: A voor personages,
A of B voor meubels na een proef). Zeg of `appearance` en `theme` in de configuratie mogen.
