# Visuele fase: een mooiere wereld

Status: **voorstel**, nog niet goedgekeurd. Op 9 december 2026 keurde de lead de richting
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
