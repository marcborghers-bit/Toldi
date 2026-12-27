# Toldi

App waarmee volwassenen Hongaarse woorden en grammatica oefenen, vanuit het Nederlands, Frans, Engels of Duits. Voor beginners en gevorderden.

Proefversie: 661 woorden in 25 thema’s, één grammaticaregel (-ban/-ben), een niveautest en herhaling met groeiende tussenpozen. De voortgang blijft op het toestel; er is geen account of server.

    python3 -m http.server 8000 --directory public   # uitproberen op http://localhost:8000
    pip install playwright && playwright install chromium
    python3 tests/test_toldi.py                       # testen

## Online zetten

Elke wijziging op `main` gaat na een geslaagde test vanzelf online via GitHub Pages (`.github/workflows/online.yml`), op https://marcborghers-bit.github.io/Toldi/ (met hoofdletter T). Daarvoor moet de repository openbaar zijn en moet bij Settings > Pages de bron op "GitHub Actions" staan.

Verander het webadres later liever niet: de voortgang op elk toestel hoort bij dat adres.

Het lettertype Alegreya valt onder de licentie in `public/LICENSE-alegreya.txt`.
