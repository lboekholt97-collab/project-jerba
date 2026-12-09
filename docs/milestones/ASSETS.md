# Plaatjes voor de wereld (ADR 0013)

De kijker tekent vloeren, muren, deuren en ramen zelf. Inwoners en meubels kunnen een plaatje
krijgen. Zonder plaatje tekent de kijker het eigen poppetje of meubel. Plaatjes zijn alleen
uiterlijk: ze veranderen niets aan de regels of de replay.

## Waar plaatjes staan

| Map | Voor | In Git |
|---|---|---|
| `assets/shared/inbox/` | Nieuwe gedeelde plaatjes: meubels en buitenobjecten | nee (inbox) |
| `assets/shared/furniture/`, `assets/shared/items/` | Verwerkte gedeelde plaatjes | ja |
| `assets/shared/inhabitants/<id>/` | Plaatjes van fictieve inwoners, zoals `mira` | ja |
| `config/private/inhabitants/<id>/inbox/` | Nieuwe privéplaatjes van een echte inwoner | nooit |
| `config/private/inhabitants/<id>/sprites/`, `items/` | Verwerkte privéplaatjes | nooit |

Een privémap wint van een gedeelde map met dezelfde id. De kijker geeft alleen plaatjes van
inwoners uit de geopende wereld, alleen op `127.0.0.1`.

Nieuwe privémap: `.\jerba assets -Init <id>`. De id is de `id` uit de configuratie, zoals `noor`.

## Verwerken

1. Zet het plaatje in de juiste `inbox/` met de naam uit de tabel hieronder (`.png`, `.jpg`
   of `.webp`).
2. Draai `.\jerba assets`. De tool haalt een effen achtergrond weg, en ook een vlak
   vloertegeltje onder de voeten. Daarna snijdt hij bij, verkleint en slaat het resultaat op.
   Het origineel gaat naar `inbox/verwerkt/`.
3. Herlaad de kijker.

| Bestandsnaam | Wat | Wordt |
|---|---|---|
| `front` | Staand, 3/4 van voren, kijkt naar links-onder | `sprites/front.png` |
| `back` | Staand, 3/4 van achteren, kijkt naar rechts-boven | `sprites/back.png` |
| `sit` | Zittend, zelfde richting als `front` | `sprites/sit.png` |
| `sleep` | Liggend, hoofd links | `sprites/sleep.png` |
| `portrait` | Hoofd en schouders | `sprites/portrait.png` |
| `item-<naam>` | Een eigen voorwerp, zoals `item-zitzak` | `items/<naam>.png` |
| `bed`, `table`, `sofa`, `chair`, `desk`, `fridge`, `cupboard`, `counter`, `stall`, `swing`, `sandbox`, `bench`, `plant`, `lamp`, `rug`, `tree`, `beanbag` | Meubel of buitenobject, alleen in `assets/shared/inbox/` | `furniture/<naam>.png` |

Alleen `front` is genoeg om te beginnen. Ontbreekt `back`, dan gebruikt de kijker `front`.
Ontbreekt `sit`, dan zit het bovenlichaam van `front` op de stoel. Ontbreekt `sleep`, dan
ligt het hoofd onder een deken. Loopt iemand naar rechts, dan spiegelt de kijker het plaatje.

## Zo maak je een goed plaatje

- Eén figuur of één meubel per plaatje, helemaal in beeld.
- Effen, lichte achtergrond. Geen vloer, schaduw, tekst of kader.
- Isometrisch 3/4-aanzicht, zoals in de conceptbladen.
- Liever een losse figuur dan een heel conceptblad. Een uitsnede van een conceptblad werkt
  ook (zo zijn de eerste sprites gemaakt), maar een losse figuur wordt scherper.

### Voorbeeldprompt voor een inwoner (ChatGPT)

> Pixel art sprite of [korte beschrijving: haar, bril, kleding] in a warm, detailed isometric
> pixel-art style, cozy palette of cream, warm brown, olive and terracotta. Full body, standing,
> 3/4 front view facing the lower left. One character only, centered, on a plain flat
> light-beige background. No floor tile, no shadow, no text, no frame.

Voor de andere poses vervang je de zin over de houding:

- `back`: "3/4 back view, facing the upper right, we see the back of the head".
- `sit`: "sitting on an invisible chair, 3/4 front view facing the lower left".
- `sleep`: "lying down asleep on their back, head on the left, seen from the side".
- `portrait`: "head and shoulders portrait, facing forward, slight smile".

### Voorbeeldprompt voor een meubel

> Isometric pixel-art [bed / sofa / desk ...] for a cozy home, warm wooden tones, cream and
> olive fabrics, same style as a detailed isometric pixel-art room. The object stands on one
> floor tile seen from the front corner. Single object, centered, plain flat light-beige
> background, no floor, no shadow, no text.

## Grenzen

- De achtergrond moet echt effen zijn. Bij een verloop of patroon blijft er rand over;
  maak dan het plaatje opnieuw of knip het zelf uit. Een PNG die al transparant is rond de
  figuur laat de tool zoals hij is; hij snijdt alleen bij en verkleint.
- Losse pixels van een vloertegel kunnen bij de voeten blijven staan.
- De kijker tekent een inwoner altijd even groot. Een plaatje met veel lege ruimte boven
  het hoofd maakt de figuur kleiner; de tool snijdt daarom bij op de figuur.
