# Toldi

App waarmee volwassenen Hongaarse woorden en grammatica oefenen, vanuit het Nederlands, Frans, Engels, Duits, Russisch of Servisch (Latijns en cyrillisch schrift). Voor beginners en gevorderden.

Proefversie: meer dan 650 woorden in 25 thema’s, grammatica in vijfentwintig onderdelen, vier niveaus (Starter, A1, A2 en B1), een niveautest en herhaling met groeiende tussenpozen. De voortgang blijft op het toestel; er is geen account. Via de instellingen gaat ze in een bestand mee naar een ander toestel. Bij het scorebord toont Mijn statistieken de vragen, de juiste antwoorden en hoe vaak je ‘Weet ik niet’ koos, van de laatste zeven dagen en drie maanden, alleen op het toestel. Bij de eerste start en in de instellingen staat een link naar de Facebookgroep. Een kleine dienst telt anoniem het aantal toestellen, oefenbeurten en antwoorden per dag.

    python3 -m http.server 8000 --directory public   # uitproberen op http://localhost:8000
    pip install playwright && playwright install chromium
    python3 tests/test_toldi.py                       # testen

## Nieuwe woorden

    python3 tools/voeg_woorden_toe.py nieuw.txt       # controleert de woorden en voegt ze toe met een voorbeeldzin en de datum van vandaag

De opmaak van het bestand staat bovenaan in het script. In het overzicht van de woorden toont de app bij elk thema zeven dagen lang hoeveel nieuwe woorden er nog te oefenen zijn.

## Grammatica

Het niveau zet de passende onderdelen aan; in de instellingen kan de gebruiker elk onderdeel apart aan- of uitzetten. Toldi vraagt de gekozen onderdelen door elkaar met de woorden. De onderwerpen en zinnen staan in `public/grammar.js`; de opmaak staat bovenaan in dat bestand. Schrijf eigen zinnen en neem niets over uit een leerboek: de repository is openbaar.

De vertalingen van de woorden in de tabellen en van de voorbeelden in de uitleg staan in `public/gloss.js`.

`public/uitleg.js` bevat de langere uitleg achter de knop Meer uitleg: de letterlijke betekenis, een rijtje met alle gevallen en een ezelsbruggetje per taal.

## Meer dan één juist antwoord

`public/also.js` bevat bij een woord of zin de andere juiste antwoorden, zoals burgonya naast krumpli en mégy naast mész. Wie zo’n vorm schrijft, krijgt de volle punten en ziet daarna het antwoord uit de leerstof.

Werkwoorden staan er met de infinitief en de woordenboekvorm: aláírni (aláír). Wie zelf schrijft, geeft de infinitief; de vraag zegt dat erbij. De woordenboekvormen staan in `public/verbs.js`, samen met de uitgang waarmee een woord samengaat (`REGIT`), zoals találkozik valakivel (vkivel).

`public/extra.js` bevat hoe een groet of vraagwoord op het scherm staat (szia!, mi?) en verwante woorden, zoals indul bij indulás. Bij het schrijven mag het leesteken weg.

## Dagtellers

`dienst/worker.js` draait als Cloudflare Worker `toldi`, met een D1-databank `toldi` onder de naam `DB` (tabellen in `dienst/schema.sql`). Hij bewaart per dag alleen drie aantallen: nieuwe toestellen in de browser, nieuwe toestellen met de app en oefenbeurten. Na een half uur pauze begint een nieuwe beurt. Daarnaast bewaart hij per dag het aantal vragen, juiste antwoorden, vragen over woorden en hoe vaak iemand ‘Weet ik niet’ koos (kolom `hints`). De app stuurt die antwoorden in één bericht per oefening, zodat het gebruik ruim onder de gratis daglimiet van Cloudflare blijft (100.000 verzoeken en 100.000 geschreven rijen, voor alle apps op het account samen). De koppeling `REM` laat per adres hoogstens 60 meldingen per minuut toe. Bekijken kan op `https://toldi.getallenstraat.workers.dev/cijfers?code=…`. De code staat alleen in de databank `toldi`, in de tabel `instelling` bij `cijfers`; zet ze nooit in deze openbare repository. Vervang de code daar om de oude link te sluiten.

### Opmerkingen

Wie niet akkoord is met een antwoord of een fout ziet, kan een opmerking sturen. `POST /opm` bewaart ze in de tabel `opmerkingen`, met de vraag, het antwoord van de gebruiker en dat van Toldi, zonder naam of adres. Per dag aanvaardt de dienst er hoogstens 200. Een beslissing komt in dezelfde rij, met een korte uitleg in de taal van de gebruiker (kolom `l`):

    UPDATE opmerkingen SET besluit = 1, uitleg = '…', beslist = date('now') WHERE i = '…'

`besluit` is 1 (de gebruiker heeft gelijk) of 0. Alleen het toestel dat de opmerking stuurde, kan de beslissing ophalen (`POST /besl`). Negentig dagen na de beslissing verdwijnt de rij.

Een wijziging in `dienst/` gaat niet vanzelf online, maar wordt apart op Cloudflare gezet.

Het adres van de dienst staat bij `DIENST` in `public/index.html`. Alleen de echte site telt; lokaal uitproberen telt niet mee.

    node tests/test_dienst.mjs                        # testen

## Online zetten

Elke wijziging op `main` gaat na een geslaagde test vanzelf online via GitHub Pages (`.github/workflows/online.yml`), op https://marcborghers-bit.github.io/Toldi/ (met hoofdletter T). Daarvoor moet de repository openbaar zijn en moet bij Settings > Pages de bron op "GitHub Actions" staan.

Verander het webadres later liever niet: de voortgang op elk toestel hoort bij dat adres.

Het lettertype Alegreya valt onder de licentie in `public/LICENSE-alegreya.txt`.
