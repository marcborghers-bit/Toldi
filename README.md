# Toldi

App waarmee volwassenen Hongaarse woorden en grammatica oefenen, vanuit het Nederlands, Frans, Engels of Duits. Voor beginners en gevorderden.

Proefversie: meer dan 650 woorden in 25 thema’s, grammatica per hoofdstuk (hoofdstuk 1 tot 8 van MagyarOK A1+, deel 1, tekstboek en werkboek, met eigen zinnen), een niveautest en herhaling met groeiende tussenpozen. De voortgang blijft op het toestel; er is geen account. Een kleine dienst telt anoniem het aantal toestellen en oefenbeurten per dag.

    python3 -m http.server 8000 --directory public   # uitproberen op http://localhost:8000
    pip install playwright && playwright install chromium
    python3 tests/test_toldi.py                       # testen

## Nieuwe woorden

    python3 tools/voeg_woorden_toe.py nieuw.txt       # controleert de woorden en voegt ze toe met de datum van vandaag

De opmaak van het bestand staat bovenaan in het script. Bij elk thema toont de app zeven dagen lang hoeveel nieuwe woorden er nog te oefenen zijn.

## Grammatica per hoofdstuk

Bij de start kiest de gebruiker een hoofdstuk; Toldi vraagt dan alle grammatica tot en met dat hoofdstuk. De onderwerpen en zinnen staan in `public/grammar.js`; de opmaak staat bovenaan in dat bestand. Schrijf eigen zinnen en neem niets over uit het boek: de repository is openbaar.

## Dagtellers

`dienst/worker.js` draait als Cloudflare Worker `toldi`, met een D1-databank `toldi` onder de naam `DB` (tabellen in `dienst/schema.sql`). Hij bewaart per dag alleen drie aantallen: nieuwe toestellen in de browser, nieuwe toestellen met de app en oefenbeurten. Na een half uur pauze begint een nieuwe beurt. Bekijken kan op `https://toldi.getallenstraat.workers.dev/cijfers?code=…`. De code staat alleen in de databank `toldi`, in de tabel `instelling` bij `cijfers`; zet ze nooit in deze openbare repository. Vervang de code daar om de oude link te sluiten.

Een wijziging in `dienst/` gaat niet vanzelf online, maar wordt apart op Cloudflare gezet.

Het adres van de dienst staat bij `DIENST` in `public/index.html`. Alleen de echte site telt; lokaal uitproberen telt niet mee.

    node tests/test_dienst.mjs                        # testen

## Online zetten

Elke wijziging op `main` gaat na een geslaagde test vanzelf online via GitHub Pages (`.github/workflows/online.yml`), op https://marcborghers-bit.github.io/Toldi/ (met hoofdletter T). Daarvoor moet de repository openbaar zijn en moet bij Settings > Pages de bron op "GitHub Actions" staan.

Verander het webadres later liever niet: de voortgang op elk toestel hoort bij dat adres.

Het lettertype Alegreya valt onder de licentie in `public/LICENSE-alegreya.txt`.
