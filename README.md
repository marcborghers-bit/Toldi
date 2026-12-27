# Toldi

App waarmee volwassenen Hongaarse woorden en grammatica oefenen, vanuit het Nederlands, Frans, Engels of Duits. Voor beginners en gevorderden.

Proefversie: 50 woorden in vijf thema's, één grammaticaregel (-ban/-ben), een niveautest en herhaling met groeiende tussenpozen. De voortgang blijft op het toestel; er is geen account of server.

    python3 -m http.server 8000 --directory public   # uitproberen op http://localhost:8000
    pip install playwright && playwright install chromium
    python3 tests/test_toldi.py                       # testen

Het lettertype Alegreya valt onder de licentie in `public/LICENSE-alegreya.txt`.
