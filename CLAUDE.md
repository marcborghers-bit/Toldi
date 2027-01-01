# Toldi

App om Hongaars te oefenen. Doelgroep: volwassenen, beginners en gevorderden. Brontalen: nl, fr, en, de, ru en sr (Servisch, in Latijns en cyrillisch schrift). Gewone HTML, CSS en JavaScript, zonder bouwstap.

- `public/data.js`: woorden en thema's. `public/sentences.js`: één voorbeeldzin per woord, met het woord tussen [ ]; elk woord heeft er een. `public/index.html`: teksten (`TX`), oefeningen en schermen. `public/sw.js`: werkt zonder internet; verhoog bij elke versie het nummer, ook achter `?v=` in `index.html`.
- `public/grammar.js`: grammatica in vijfentwintig onderdelen met een eigen titel, uitleg en zinnen. Neem niets over uit een leerboek en verwijs er in de app niet naar. Onderdeel 1-16 zijn eigen groepen per onderwerp (plaats, bezit, verleden tijd); volg ook in de indeling en volgorde nooit een leerboek. De volledige zin is de sleutel van de voortgang.
- `public/gloss.js`: vertalingen in de grammaticatabellen en van de voorbeelden in de uitleg. Een nieuw onderwerp met een tabel krijgt er een regel in `GT`; de opmaak staat bovenaan in het bestand.
- `public/also.js`: andere juiste antwoorden bij een woord of zin (mégy naast mész). Zet een tweede juiste vorm altijd daar en nooit bij de foute antwoorden. `ALSO_TAAL` is voor een vertaling die in één taal twee betekenissen heeft (nl: alleen, csak of egyedül; heel, nagyon of egész).
- `public/verbs.js`: de woordenboekvorm (derde persoon enkelvoud) van elk werkwoord, zoals aláír bij aláírni. De app toont beide vormen, maar vraagt de infinitief: bij het schrijven is alleen die juist (keuze van Marc). De infinitief is ook de sleutel. Elk werkwoord in `data.js` heeft er een.
- `REGIT` in `public/verbs.js`: de uitgang die een woord vraagt, voluit (valakivel); de app zet de korte vorm (vkivel) er zelf bij. Marc wil altijd beide vormen.
- `public/extra.js`: `TOON` (het woord zoals het op het scherm staat: szia! en mi?, met de sleutel zonder leesteken) en `VERWANT` (verwant woord bij het voorbeeld). Verander voor zo'n aanpassing nooit de sleutel in `data.js`. Bij het schrijven is een antwoord met en zonder ! of ? juist (keuze van Marc). Mi (wij) heeft de sleutel `mi (többes szám)`.
- Vier niveaus (`LV` in `index.html`): Starter (onderdeel 1-4), A1 (1-8), A2 (1-16) en B1 (alles). Een niveau bepaalt hoe je oefent en zet de onderdelen klaar; bij een nieuw onderdeel hoort dus ook `top` nagekeken. Oude voortgang met niveau `a` of `b` wordt omgezet in `niveau()`. Een onderwerp verhuist alleen binnen zijn niveau; de keuze van onderdelen (`d.off`) van voor de nieuwe indeling zet `herdeel()` één keer om (`d.ind`).
- `dienst/`: de dagtellers op Cloudflare (Worker met D1-databank). Test: `node tests/test_dienst.mjs`.
- `tests/test_toldi.py`: draai na elke wijziging.
- `tools/voeg_woorden_toe.py`: voeg woorden hiermee toe, altijd met een voorbeeldzin. Het controleert op dubbels en lengte, zet de datum erbij en verhoogt het nummer in `sw.js` en `index.html`.
- `tools/voeg_zinnen_toe.py`: voeg grammaticazinnen hiermee toe aan een bestaand onderwerp. Zonder bestand toont het welke onderwerpen de minste zinnen hebben. Het controleert op dubbels, lengte en schrift en verhoogt het nummer.
- `tools/woordenlijst.py`: maakt een Excel-lijst van alle woorden in alle talen, met de datum waarop ze online kwamen.

## Afspraken

- Toon: zakelijk en vlot, niet kinderachtig. Spreek aan met "je" (nl), "vous" (fr), "you" (en) en "Sie" (de), "вы" (ru) en "vi" (sr).
- Elke tekst en elk woord bestaat altijd in alle talen, in de volgorde nl, fr, en, de, ru, sr. Het Servisch staat er één keer, in Latijns schrift; `servisch()` in `data.js` maakt er cyrillisch van. Zet in het Servisch tussen _ _ wat Latijns moet blijven: Hongaarse woorden en uitgangen, merknamen.
- Laat nieuwe Hongaarse woorden, vormen en regels nalezen door iemand die de taal goed kent.
- De voortgang staat in localStorage onder `toldi1`, met het Hongaarse woord als sleutel. Bestaande voortgang moet blijven laden. Gebruikers bewaren ze ook in een bestand (`out` en `merge` in `index.html`): ook oude bestanden moeten blijven laden, en een nieuw veld in `d` hoort ook in `merge`. `d.p` (punten per dag) blijft altijd bewaard; `d.st` (mijn statistieken) alleen van deze maand en de twee ervoor.
- Het beginscherm blijft eenvoudig: oefenen, scorebord en knoppen naar de overzichten. Oefenen mengt altijd woorden en grammatica. Instellingen staan samen op één pagina.
- Alle Hongaarse tekst kan voorgelezen worden, met de stem van het toestel (`hear` in `index.html`). Bij een vraag nooit zo dat het antwoord verklapt wordt.
- Bij elke vraag staan een hint (`hintOf` in `index.html`) en ‘Weet ik niet’. Een hint verklapt het antwoord nooit; kan dat niet anders, dan is de knop grijs. Na een hint geeft een juist antwoord een punt, maar schuift het woord niet op. ‘Weet ik niet’ telt als fout.
- Op 1 januari (tijd van het toestel) toont `ujev` in `index.html` één keer vuurwerk met een Hongaarse wens. In de tests staat die uit (`nieuwjaar` in `venster`), zodat ze ook op 1 januari slagen.
- `public/feest.js`: de Hongaarse feestdagen, met uitleg, een zin en drie woorden. Vanaf drie dagen vooraf staat het feest op het beginscherm; op de dag zelf opent de uitleg één keer vanzelf (`feestdag` in `index.html`, uit in de tests via `feest` in `venster`). Controleer feiten met een bron. Een rouwdag krijgt geen feestwens.
- Wat juist was, komt terug na 1, 3, 7, 21 en 60 dagen (`WAIT` in `index.html`); wat meteen juist was zonder kennismaking, na 3 dagen. Een fout komt dezelfde dag terug. Zolang er nieuwe vragen zijn, zijn twee op de vijf nieuw (`pick`). `d.w` en `d.g` bewaren per woord of zin [vakje, dag waarop het terugkomt, dag van de laatste keer]; oude voortgang heeft dat derde getal niet.
- `poll` in `index.html`: de vraag of iemand € 5 per maand zou betalen voor een grotere Toldi, na drie dagen oefenen (`d.pl`). Ze blijft staan, en komt terug, tot er op Ja, Nee of Niet nu gedrukt is; ook te beantwoorden via de instellingen. Wat er nu is, blijft gratis (keuze van Marc). Komt een functie uit de poll gratis online, pas dan de tekst aan.
- Knoppen verspringen niet tussen vragen. Geen tracking of externe bestanden. Uitzondering op vraag van Marc: anonieme dagtellers via `dienst/` (Cloudflare), alleen aantallen per dag.
- Automatisch vertalen door de browser staat uit (`translate="no"` en `notranslate` in `index.html`): anders vertaalt de browser ook de Hongaarse woorden.
