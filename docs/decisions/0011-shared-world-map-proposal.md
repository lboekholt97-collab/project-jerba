# Voorstel voor een gedeelde wereldkaart

Status op 9 december 2026: voorstel ter beoordeling door de lead.
Vervolg op backlogitem M3a en [ADR 0010](0010-phase3-observer-proposal.md).

## Aanleiding

In de stand **Hele wereld** heeft elke kamer een eigen canvas. Tijdens een kamerovergang
houdt de kijker de sprite op de vertrekdeur tot die bij de aankomstdeur verschijnt.
De feedback vraagt om één buurt waarin huizen en kamers herkenbaar zijn en je inwoners
tussen kamers ziet lopen.

## Eerste snede

Gebruik één isometrisch canvas voor het overzicht en plaats de kamers van de fictieve
M2c-demo op een gedeeld tegelraster. Groepeer de kamers per huis rond het plein en houd
het café en de winkel herkenbaar. Teken een verbinding per bestaand deurpaar.
Beschrijf de plaatsing in de kijker aan de hand van de kamer-ID's. Ondersteun werelden waarvoor
geen plaatsing bestaat via de huidige kamerweergave en het bestaande overzicht. Begin met de
huidige Canvas 2D-renderer.

Gebruik de deurparen, posities, route en bewegingsgebeurtenissen uit de bestaande
beheerprojectie. Animeer een oversteek langs de getekende verbinding zodra dezelfde
wandeling gecommitteerd in de bestemmingskamer aankomt. De verbinding geeft de bestaande
oversteek visueel weer. De engine bepaalt de kamers, tegelposities, toegangsrechten en
tijd. De inspecteur toont de gecommitteerde toestand. Bij een gat in de gebeurtenissen
of bij verminderde animatie toont de kijker direct de laatste gecommitteerde positie.

## Acceptatievoorstel

- De hele M2c-demo is herkenbaar als één buurt. Elke getekende route verbindt twee
  bestaande deuren. De selectie van een inwoner en de bijbehorende tekstballon werken
  op de gedeelde kaart.
- Volg een inwoner van een huis via het plein naar het café. De oversteek loopt
  zichtbaar van deur naar deur en eindigt op de tegel uit de beheerprojectie.
- Controleer meerdere stappen met een oversteek in één commit, opnieuw verbinden,
  een tweede tab en verminderde animatie. De M3a-eisen voor uitlezen, heropenen,
  privacy en replay blijven onderdeel van de beoordeling.

GPT-6.2 Astra met High reasoning is de voorgestelde keuze voor het kaartontwerp en de
review. Start bij `buildOverview`, `committedMotion` en `pose` in
[`viewer.js`](../../src/jerba/adapters/observer/static/viewer.js), de projectie in
[`projection.py`](../../src/jerba/adapters/observer/projection.py) en de routeproef in
[`test_observer.py`](../../tests/test_observer.py).
