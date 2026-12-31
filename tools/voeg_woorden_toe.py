"""Controleert nieuwe woorden en zet ze met een datum achteraan hun thema in public/data.js, met een voorbeeldzin in public/sentences.js.

    python3 tools/voeg_woorden_toe.py nieuw.txt [jjjj-mm-dd]

Een regel per woord: thema|Hongaars|Nederlands|Frans|Engels|Duits|Russisch|Servisch|vorm met -ban/-ben (of leeg)|zin Hongaars|zin Nederlands|zin Frans|zin Engels|zin Duits|zin Russisch|zin Servisch.
Servisch in Latijns schrift; de app maakt er zelf cyrillisch van. Wat Latijns moet blijven (Hongaars, merknamen) staat tussen _ _.
Een werkwoord staat in de infinitief met de woordenboekvorm (hij of zij) erachter: aláírni (aláír). Die gaat naar public/verbs.js. Een ander woord op -ni krijgt (-): zokni (-).
De zin is kort en eenvoudig, met het woord tussen [ ] in de vorm die past: A [kertben] sok virág van.
Een nieuw thema komt voor zijn woorden: @id|naam nl|naam fr|naam en|naam de|naam ru|naam sr.
Met |5 erachter doet het thema pas mee vanaf dat niveau (5 is B2). Zet moeilijke woorden dus in een thema met lv, en gewone woorden niet.
Klopt er iets niet, dan verandert er niets.
"""
import datetime, pathlib, re, sys, unicodedata

PUB = pathlib.Path(__file__).parent.parent / "public"
RIJ = re.compile(r"\[('[^']*'(?:,'[^']*'){7,8})\]")
TALEN = ["Hongaars", "Nederlands", "Frans", "Engels", "Duits", "Russisch", "Servisch"]


def kaal(x):
    return "".join(c for c in unicodedata.normalize("NFD", x.lower()) if not unicodedata.combining(c))


def main(bestand, datum=None):
    datum = datetime.date.fromisoformat(datum or datetime.date.today().isoformat()).isoformat()
    bron = (PUB / "data.js").read_text(encoding="utf-8")
    oud = [re.findall(r"'([^']*)'", r) for r in RIJ.findall(bron)]
    ids = set(re.findall(r"\{id:'([^']*)'", bron))
    # Hongaars zonder accenten vergelijken: de app keurt een antwoord met een accentfout goed.
    gezien = [{(kaal(w[i]) if i == 0 else w[i].lower()): w[0] for w in oud} for i in range(7)]
    # een ander juist antwoord uit also.js wordt geen eigen woord: het zou dan ook als fout antwoord verschijnen
    for w, vormen in re.findall(r"^'([^']*)':\[(.*)\]", (PUB / "also.js").read_text(encoding="utf-8"), re.M):
        for v in re.findall(r"'!?([^']*)'", vormen) if w in gezien[0].values() else []:  # niet bij een zin: daar is het geen fout antwoord
            gezien[0].setdefault(kaal(v), w)
    fouten, themas, nieuw, zinnen, werkw = [], {}, {}, [], []
    for regel in pathlib.Path(bestand).read_text(encoding="utf-8").splitlines():
        regel = unicodedata.normalize("NFC", regel.strip())
        if not regel:
            continue
        d = [x.strip() for x in regel.lstrip("@").split("|")]
        if "'" in regel or "\\" in regel:
            fouten.append(f"gebruik ’ en geen ' of \\: {regel}")
        if regel.startswith("@"):
            if len(d) not in (7, 8) or not all(d) or d[0] in ids or d[7:] and d[7] not in "2345":
                fouten.append(f"thema klopt niet of bestaat al: {regel}")
            ids.add(d[0])
            themas[d[0]] = d[1:]
            continue
        if len(d) != 16 or not all(d[:8] + d[9:]) or d[0] not in ids:
            fouten.append(f"onvolledig of onbekend thema (nodig: 16 velden, met een voorbeeldzin in elke taal): {regel}")
            continue
        th, w, zin = d[0], d[1:9], d[9:]
        m = re.fullmatch(r"(.+?) \((.+)\)", w[0])
        if m:
            w[0] = m[1]
        if w[0].endswith("ni") != bool(m) or m and not re.fullmatch(r"-|[a-záéíóöőúüű ]+", m[2]) or m and m[2] == w[0]:
            fouten.append(f"{w[0]}: zet bij een werkwoord de woordenboekvorm erachter, zoals aláírni (aláír), en bij een ander woord op -ni (-)")
        elif m and m[2] != "-":
            werkw.append(f"'{w[0]}':'{m[2]}'")
        if not re.fullmatch(r"[^\[\]]*(\[[^\[\]]+\][^\[\]]*)+", zin[0]) or re.search(r"[\[\]]", "".join(zin[1:])):
            fouten.append(f"{w[0]}: zet het woord in de Hongaarse zin tussen [ ], en gebruik ze nergens anders")
        for x, lengte in zip(zin, [46, 70, 70, 70, 70, 70, 70]):
            if len(x.replace("_", "")) > lengte:
                fouten.append(f"{w[0]}: de zin '{x}' is langer dan {lengte} tekens")
        zinnen.append(f"'{w[0]}':[" + ",".join(f"'{x}'" for x in zin) + "]")
        for i, taal in enumerate(TALEN):
            k = kaal(w[i]) if i == 0 else w[i].lower()
            if k in gezien[i]:
                fouten.append(f"{w[0]}: {taal} '{w[i]}' bestaat al bij {gezien[i][k]}")
            gezien[i][k] = w[0]
            if len(w[i].replace("_", "")) > 26:
                fouten.append(f"{w[0]}: '{w[i]}' is te lang voor een knop")
        if re.search("[а-яё]", w[6] + zin[6], re.I) or not re.search("[а-яё]", w[5], re.I) or (w[6] + zin[6]).count("_") % 2:
            fouten.append(f"{w[0]}: Russisch in cyrillisch, Servisch in Latijns schrift, en _ altijd per twee")
        if w[7]:
            uit = "ban" if re.search("[aáoóuú]", w[0]) else "ben"
            if w[7] != (w[0][:-1] + "á" if w[0].endswith("a") else w[0]) + uit:
                fouten.append(f"{w[0]}: vorm '{w[7]}' past niet bij de regel in de app; laat ze leeg")
        nieuw.setdefault(th, []).append("[" + ",".join(f"'{x}'" for x in [*w, datum]) + "]")
    fouten += [f"thema zonder woorden: {t}" for t in themas if t not in nieuw]
    if fouten or not nieuw:
        sys.exit("\n".join(fouten) or "geen woorden gevonden")
    for th, rijen in nieuw.items():
        tekst = ",\n".join(rijen)
        if th in themas:
            namen, lv = ",".join(f"'{x}'" for x in themas[th][:6]), "".join(f"lv:{x}," for x in themas[th][6:])
            bron = bron.rstrip()[: -len("\n];")] + f",\n{{id:'{th}',{lv}name:[{namen}],words:[\n{tekst}]}}\n];\n"
        else:
            eind = bron.index("]]}", bron.index(f"{{id:'{th}'")) + 1
            bron = bron[:eind] + ",\n" + tekst + bron[eind:]
    n = sum(map(len, nieuw.values()))
    assert len(RIJ.findall(bron)) == len(oud) + n
    (PUB / "data.js").write_text(bron, encoding="utf-8")
    bron = (PUB / "sentences.js").read_text(encoding="utf-8").rstrip()
    assert bron.endswith("]\n};")
    (PUB / "sentences.js").write_text(bron[: -len("\n};")] + ",\n" + ",\n".join(zinnen) + "\n};\n", encoding="utf-8")
    if werkw:
        bron = (PUB / "verbs.js").read_text(encoding="utf-8").rstrip()
        assert bron.endswith("'\n};")
        (PUB / "verbs.js").write_text(bron[: -len("\n};")] + ",\n" + ",\n".join(werkw) + "\n};\n", encoding="utf-8")
    # het nummer staat in sw.js en achter ?v= in index.html
    for naam, patroon in [("sw.js", r"(toldi-v)(\d+)"), ("index.html", r"(\.js\?v=)(\d+)")]:
        tekst = (PUB / naam).read_text(encoding="utf-8")
        (PUB / naam).write_text(re.sub(patroon, lambda m: f"{m[1]}{int(m[2]) + 1}", tekst), encoding="utf-8")
    print(f"{n} woorden toegevoegd op {datum}, samen {len(oud) + n}")


if __name__ == "__main__":
    main(*sys.argv[1:])
