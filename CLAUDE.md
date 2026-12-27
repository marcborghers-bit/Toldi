# Toldi

App om Hongaars te oefenen. Doelgroep: volwassenen, beginners en gevorderden. Brontalen: nl, fr, en, de. Gewone HTML, CSS en JavaScript, zonder bouwstap.

- `public/data.js`: woorden en thema's. `public/index.html`: teksten (`TX`), oefeningen en schermen. `public/sw.js`: werkt zonder internet; verhoog het nummer bij elke versie.
- `tests/test_toldi.py`: draai na elke wijziging. Pas het aantal woorden daar aan als je woorden toevoegt.

## Afspraken

- Toon: zakelijk en vlot, niet kinderachtig. Spreek aan met "je" (nl), "vous" (fr), "you" (en) en "Sie" (de).
- Elke tekst en elk woord bestaat altijd in de vier talen, in de volgorde nl, fr, en, de.
- Laat nieuwe Hongaarse woorden, vormen en regels nalezen door iemand die de taal goed kent.
- De voortgang staat in localStorage onder `toldi1`, met het Hongaarse woord als sleutel. Bestaande voortgang moet blijven laden.
- Knoppen verspringen niet tussen vragen. Geen tracking of externe bestanden.
