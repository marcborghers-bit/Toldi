"""Maakt een Excel-lijst van alle woorden en hun voorbeeldzin, met de datum waarop ze online kwamen. Nieuwste eerst.

    pip install openpyxl
    python3 tools/woordenlijst.py woordenlijst.xlsx
"""
import datetime, pathlib, re, sys
from openpyxl import Workbook
from openpyxl.styles import Font

EERSTE = "2026-12-27"  # de app ging online met de woorden zonder datum
PUB = pathlib.Path(__file__).parent.parent / "public"
bron = (PUB / "data.js").read_text(encoding="utf-8")
zinnen = {r[0]: [re.sub(r"[\[\]_]", "", x) for x in r[1:]] for r in (re.findall(r"'([^']*)'", x) for x in (PUB / "sentences.js").read_text(encoding="utf-8").splitlines() if x.startswith("'"))}
vorm = dict(re.findall(r"^'([^']*)':'([^']*)'", (PUB / "verbs.js").read_text(encoding="utf-8"), re.M))  # woordenboekvorm van de werkwoorden
toon = dict(re.findall(r"^'([^']*)':'([^']*)'", (PUB / "extra.js").read_text(encoding="utf-8"), re.M))  # het woord zoals het op het scherm staat
rijen = []
for blok in re.split(r"\n(?=\{id:')", bron)[1:]:
    thema = re.search(r"name:\['([^']*)'", blok)[1]
    for r in re.findall(r"\[('[^']*'(?:,'[^']*'){7,8})\]", blok):
        w = [x.replace("_", "") for x in re.findall(r"'([^']*)'", r)]
        rijen.append([datetime.date.fromisoformat(w[8] if len(w) > 8 else EERSTE), thema, toon.get(w[0], w[0]), *w[1:8], len(w) > 8, [*(zinnen.get(w[0]) or [None] * 7), vorm.get(w[0])]])
rijen.sort(key=lambda r: (r[0], r[10]), reverse=True)
wb = Workbook()
s = wb.active
s.title = "Woorden"
s.append(["Online sinds", "Thema", "Hongaars", "Nederlands", "Frans", "Engels", "Duits", "Russisch", "Servisch", "Vorm met -ban/-ben", "Correctie", "Voorbeeldzin", "Zin Nederlands", "Zin Frans", "Zin Engels", "Zin Duits", "Zin Russisch", "Zin Servisch", "Woordenboekvorm"])
for r in rijen:
    s.append(r[:10] + [None] + r[11])
    s.cell(s.max_row, 1).number_format = "dd-mm-yyyy"
for c in s[1]:
    c.font = Font(bold=True)
for kolom, breedte in zip("ABCDEFGHIJKLMNOPQRS", [14, 30, 22, 27, 27, 27, 27, 27, 27, 20, 36, 44, 50, 50, 50, 50, 50, 50, 20]):
    s.column_dimensions[kolom].width = breedte
s.freeze_panes = "D2"
s.auto_filter.ref = s.dimensions
wb.save(sys.argv[1])
print(len(rijen), "woorden, laatste datum", rijen[0][0])
