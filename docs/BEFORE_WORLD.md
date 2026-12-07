# Voordat we de wereld gaan bouwen

Status op 7 december 2026, na de merge van M1c in `main` (`59ab76b`).
Dit document is een **voorstel en overzicht**. Er staat niets in dat al is goedgekeurd, behalve
wat expliciet als gemerged of vastgelegd is genoemd. Beslissingen liggen bij de technische lead;
goedkeuringen komen in `docs/decisions`.

## 1. Waar staan we

| Stap | Status |
|---|---|
| M1a mock, persistentie, privé-observaties | gemerged (PR #1) |
| M1b.1 herinneringen en doelen | gemerged (PR #2) |
| M1b.2 begrensde gesprekken met mocks | gemerged (PR #3) |
| M1c lokale Ollama, breaker, schema, behoeftenbeleid, soaktools, herindeling | gemerged in `main` (`59ab76b`), zonder PR |

## 2. M1-acceptatie (BACKLOG.md) tegen wat bewezen is

Dit is de inschatting van de ontwikkelagent. De technische lead beslist of M1 af is.

| # | Eis | Stand |
|---|---|---|
| 1 | 1000 mockbeslissingen, replay geeft gelijke staat en events | Bewezen met tests |
| 2 | Beide inwoners doen activiteiten en voeren een begrensd gesprek; later ophalen van een echt gezien event | **Alleen met de mock** (demo M1b.2). Met het echte model nog niet: 0 uitnodigingen en 0 uitspraken |
| 3 | Herstart behoudt klok, behoeften, locatie, doel, herinneringen, activiteit; faultinjectie zonder dubbele effecten | Bewezen met tests (mock). Met het echte model: eenmaal hervat in de repetitie, niet als soakstap |
| 4 | Permissie- en privé-sentineltests, geen onmogelijke staat | Bewezen met tests |
| 5 | Ongeldige JSON, illegale acties, time-out, Ollama onbereikbaar: begrensde fallback en herstel | Tests met nep-transport. Echt waargenomen: `invalid_action`, breaker, herstel na herstart. Echte time-out en onbereikbaarheid zijn niet voorgekomen |
| 6 | **Twee uur** lokaal-model soak, fallback <= 5%, geen onbegrensde gesprekken, budget gehaald; rapport met latentie, geheugen, aanroepen en herhaling | **Niet gehaald als bedoeld.** 13 minuten gedraaid: 0% fallback, stabiele resources, maar 82% `move` |
| 7 | Normale checks slagen zonder GPU, netwerk of Ollama | 241 tests slagen; ze gebruiken nep-transport. Niet apart met netwerk uit geverifieerd |

Conclusie: de infrastructuur is stabiel, maar **M1 is volgens zijn eigen acceptatie nog niet af**
(punten 2 en 6, en deels 3 en 5 met het echte model).

## 3. Open punten vóór de wereld

| Punt | Wat | Actie | Wie |
|---|---|---|---|
| A | Gedrag met het echte model: 82% `move`, geen gesprekken (acceptatie 2) | Eigen voorstel (ADR 0006): bijvoorbeeld gesprekken eerder aanbieden, lopen duurder maken, promptronde. Kleine gerichte stap, daarna opnieuw meten | Agent schrijft voorstel; lead kiest richting |
| B | De 2-uurs soak (acceptatie 6) | Pas draaien **nadat A klaar is**, zodat we niet twee keer twee uur draaien. Nieuwe database, zware programma's sluiten (vrij RAM zakte tot 769 MB) | Lead draait, agent loopt mee |
| C | Soakcriteria in M1C.md zijn voorstellen van de agent, niet bevestigd | Bevestigen of wijzigen vóór B | Lead |
| D | Herstart als aparte stap in de soak | In B na enkele minuten Ctrl+C en hervatten, daarna de rest van de run | Lead |
| E | Marge voor RAM en schijfruimte vastleggen (open P0 in PHASE_0_DECISION) | Schijfruimte is niet gemeten; RAM/GPU zijn bekend (16 GB totaal, GPU piek 6,8 van 8 GB) | Agent |
| F | Nette afronding | Branch `feat/m1c` op GitHub verwijderen; `gh` installeren zodat PR's weer kunnen; map `pytest-of-laure` in Temp herstellen; oude testdatabases in `data/m1c` opruimen | Lead / agent |

## 4. Beslissingen die alleen de technische lead kan nemen

1. Welke richting voor A (gedrag), of is het huidige gedrag voorlopig acceptabel?
2. Zijn de soakcriteria goed (fouten <= 5%, tokens <= +20%, RAM >= 2 GB, temperatuur < 80 C)?
3. Telt M1 pas als af na de 2-uurs soak, zoals de backlog zegt, of wil je dat gate wijzigen?
4. Wil je de volgende fase al laten voorbereiden terwijl A en B lopen (alleen een voorstel, nog geen code)?

## 5. Daarna: Phase 2, levende wereld

Volgens PROJECT_PLAN (Phase 2): wereldklok, kamers, tegelgebaseerde beweging, inventarissen,
eigendom, kamerpermissies, huishoudens, slapen/eten/vrije tijd, sociale activiteiten en een
wereld-eventgeschiedenis. Acceptatie: inwoners werken in een persistente wereld en kunnen fysieke,
inventaris- en permissiebeperkingen niet omzeilen.

Naar de huidige code is er al: kamers met toegang, eindige voedselvoorraad, honger en energie,
eten en slapen, sociale gesprekken, klok en events. Nog niet: tegelbeweging, inventarissen,
eigendom, huishoudens en vrije tijd.

Het plan zegt dat we **fase voor fase opnieuw plannen** en dat dit geen implementatie-autorisatie
inhoudt. De eerste stap voor Phase 2 is dus een voorstel (ADR) met een kleine eerste snede,
bijvoorbeeld inventarissen en eigendom vóór tegelbeweging, om voor goedkeuring voor te leggen.
Phase 2 begint pas na een expliciete goedkeuring.

## 6. Voorgestelde volgorde

1. Beslissingen 1 en 2 uit sectie 4.
2. A: gedragsvoorstel, goedkeuring, bouwen, korte repetitie.
3. E en F: marges vastleggen en opruimen (klein, kan tussendoor).
4. B en D: de 2-uurs soak met herstartstap.
5. M1 afsluiten of aanpassen in de backlog, met de gemeten cijfers.
6. Phase 2-voorstel schrijven en voorleggen.
