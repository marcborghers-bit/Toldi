"""Maakt een Excel-lijst van alle woorden, met de datum waarop ze online kwamen. Nieuwste eerst.

    pip install openpyxl
    python3 tools/woordenlijst.py woordenlijst.xlsx
"""
import datetime, pathlib, re, sys
from openpyxl import Workbook
from openpyxl.styles import Font

EERSTE = "2026-12-27"  # de app ging online met de woorden zonder datum
bron = (pathlib.Path(__file__).parent.parent / "public" / "data.js").read_text(encoding="utf-8")
rijen = []
for blok in re.split(r"\n(?=\{id:')", bron)[1:]:
    thema = re.search(r"name:\['([^']*)'", blok)[1]
    for r in re.findall(r"\[('[^']*'(?:,'[^']*'){5,6})\]", blok):
        w = re.findall(r"'([^']*)'", r)
        rijen.append([datetime.date.fromisoformat(w[6] if len(w) > 6 else EERSTE), thema, *w[:6], len(w) > 6])
rijen.sort(key=lambda r: (r[0], r[8]), reverse=True)
wb = Workbook()
s = wb.active
s.title = "Woorden"
s.append(["Online sinds", "Thema", "Hongaars", "Nederlands", "Frans", "Engels", "Duits", "Vorm met -ban/-ben", "Correctie"])
for r in rijen:
    s.append(r[:8])
    s.cell(s.max_row, 1).number_format = "dd-mm-yyyy"
for c in s[1]:
    c.font = Font(bold=True)
for kolom, breedte in zip("ABCDEFGHI", [14, 30, 22, 27, 27, 27, 27, 20, 36]):
    s.column_dimensions[kolom].width = breedte
s.freeze_panes = "D2"
s.auto_filter.ref = s.dimensions
wb.save(sys.argv[1])
print(len(rijen), "woorden, laatste datum", rijen[0][0])
