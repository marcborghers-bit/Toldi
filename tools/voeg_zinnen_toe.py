"""Controleert nieuwe grammaticazinnen en zet ze achteraan hun onderwerp in public/grammar.js, met andere juiste vormen in public/also.js.

    python3 tools/voeg_zinnen_toe.py                 toont welke 10 plaatsen eerst aan de beurt zijn: de onderdelen en onderwerpen met de minste zinnen
    python3 tools/voeg_zinnen_toe.py nieuw.txt

Een regel per zin, met # ertussen: onderwerp#zin Hongaars#hulp (of leeg)#Nederlands#Frans#Engels#Duits#Russisch#Servisch, en zo nodig #andere juiste vorm,nog een.
De zin zoals in grammar.js: Hol [laksz|lakol|lakik]? met eerst het juiste antwoord. Hulp met ! ervoor, of geen hulp: altijd een keuzevraag.
Een andere juiste vorm kan alleen bij een schrijfvraag (hulp zonder !). Is een fout antwoord met deze vertaling ook juist, kies dan een andere fout.
Servisch in Latijns schrift, met wat Hongaars blijft tussen _ _. Klopt er iets niet, dan verandert er niets.
"""
import pathlib, re, sys, unicodedata

PUB = pathlib.Path(__file__).parent.parent / "public"
TOT = 25  # hoger dan dit onderdeel komt er niets vanzelf bij
PLAATSEN, PER_DEEL = 10, 2
ZIN = re.compile(r"^\['([^']*)'" + r",'([^']*)'" * 7 + r"\]")
LENGTE = [52, 75, 75, 75, 75, 75, 75]  # zo lang als de langste zin die er al staat


def vol(zin, keuze=None):
    voor, opties, na = re.split(r"[\[\]]", zin)
    return voor + (opties.split("|")[0] if keuze is None else keuze) + na


def lees(bron):
    """Per onderwerp: het onderdeel, de zinnen en de regel van de laatste zin."""
    onderwerpen, deel, nu = {}, 0, None
    for i, regel in enumerate(bron):
        if m := re.match(r"\{n:(\d+),", regel):
            deel = int(m[1])
        if m := re.match(r"\{id:'([^']*)'", regel):
            nu = onderwerpen[m[1]] = {"deel": deel, "zinnen": [], "eind": None}
        if m := ZIN.match(regel):
            nu["zinnen"].append(m.groups())
            nu["eind"] = i
    return onderwerpen


def stand(onderwerpen):
    per_deel, gekozen = {}, []
    for id, o in onderwerpen.items():
        if o["zinnen"] and o["deel"] <= TOT:
            per_deel.setdefault(o["deel"], {})[id] = len(o["zinnen"])
    begin = {n: sum(x.values()) for n, x in per_deel.items()}
    for _ in range(PLAATSEN):
        open_ = [n for n in per_deel if sum(g[0] == n for g in gekozen) < PER_DEEL]
        n = min(open_, key=lambda n: (sum(per_deel[n].values()), n))
        id = min(per_deel[n], key=per_deel[n].get)
        per_deel[n][id] += 1
        gekozen.append((n, id))
    print(f"{sum(begin.values())} zinnen. Eerst aan de beurt (onderdeel, onderwerp):")
    for n, id in sorted(gekozen):
        print(f"  {n:2} ({begin[n]} zinnen)  {id}")


def main(bestand=None):
    bron = (PUB / "grammar.js").read_text(encoding="utf-8").split("\n")
    onderwerpen = lees(bron)
    oud = [z for o in onderwerpen.values() for z in o["zinnen"]]
    assert len(oud) == sum(x.startswith("['") for x in bron), "grammar.js ziet er anders uit dan dit script verwacht"
    if not bestand:
        return stand(onderwerpen)
    ook = (PUB / "also.js").read_text(encoding="utf-8")
    data = (PUB / "data.js").read_text(encoding="utf-8")
    woorden = set(re.findall(r"^\['([^']*)'", data, re.M))
    bekend = {vol(z[0]).lower() for z in oud}
    # dezelfde zin met dezelfde hulp en vertaling mag maar één antwoord hebben
    vraag = lambda z, i: (vol(z[0], "…").lower(), z[1].lstrip("!"), z[i].lower())
    vragen = {vraag(z, i): vol(z[0]) for z in oud for i in range(2, 8)}
    fouten, letop, nieuw, extra = [], [], {}, []
    for regel in pathlib.Path(bestand).read_text(encoding="utf-8").splitlines():
        regel = unicodedata.normalize("NFC", regel.strip())
        if not regel:
            continue
        d = [x.strip() for x in regel.split("#")]
        if len(d) not in (9, 10) or not all(d[:2] + d[3:]):
            fouten.append(f"onvolledig (nodig: 9 velden, of 10 met een andere juiste vorm): {regel}")
            continue
        id, z, vormen = d[0], tuple(d[1:9]), [x.strip() for x in d[9].split(",")] if len(d) == 10 else []
        fout = lambda x: fouten.append(f"{z[0]}: {x}")
        if re.search(r"['\\<>&]", regel):
            fout("gebruik ’ en geen ', \\, <, > of &")
        if not onderwerpen.get(id, {}).get("zinnen") or onderwerpen[id]["deel"] > TOT:
            fout(f"onbekend onderwerp, of na onderdeel {TOT}: {id}")
        if not re.fullmatch(r"[^\[\]|]*\[[^\[\]|]+(\|[^\[\]|]+){1,2}\][^\[\]|]*", z[0]):
            fout("zet twee of drie antwoorden tussen [ ], met | ertussen")
            continue
        opties = re.split(r"[\[\]]", z[0])[1].split("|")
        klein = [x.lower() for x in opties]
        if len(set(klein)) < len(opties) or any(x != x.strip() for x in opties):
            fout("dubbel antwoord, of een spatie te veel")
        for x, n in zip((vol(z[0]), *z[2:]), LENGTE):
            if len(x.replace("_", "")) > n:
                fout(f"'{x}' is langer dan {n} tekens")
        if any(len(x) > 23 for x in opties) or len(z[1]) > 18:
            fout("antwoord of hulp is te lang")
        if re.search("[а-яё]", z[7], re.I) or not re.search("[а-яё]", z[6], re.I) or z[7].count("_") % 2 or "_" in "".join(z[:7]):
            fout("Russisch in cyrillisch, Servisch in Latijns schrift, en _ alleen in het Servisch, altijd per twee")
        if vol(z[0]).lower() in bekend:
            fout("bestaat al")
        bekend.add(vol(z[0]).lower())
        for i in range(2, 8):
            if vragen.setdefault(vraag(z, i), vol(z[0])) != vol(z[0]):
                fout(f"zelfde vraag als bij {vragen[vraag(z, i)]}")
                break
        if vormen:
            if not z[1] or z[1][0] == "!":
                fout("een andere juiste vorm kan alleen bij een schrijfvraag")
            if {v.lstrip("!").lower() for v in vormen} & set(klein):
                fout("een andere juiste vorm staat ook bij de antwoorden")
            if {v.lstrip("!") for v in vormen} & woorden:
                fout("een andere juiste vorm is ook een eigen woord in data.js; dat laat de test niet toe")
            extra.append(f"'{vol(z[0])}':[" + ",".join(f"'{v}'" for v in vormen) + "]")
        letop += [f"let op, elders juist: {vol(z[0], x)} (hier een fout antwoord: klopt dat met '{z[2]}'?)" for x in opties[1:] if vol(z[0], x).lower() in bekend]
        nieuw.setdefault(id, []).append("[" + ",".join(f"'{x}'" for x in z) + "]")
    if fouten or not nieuw:
        sys.exit("\n".join(fouten) or "geen zinnen gevonden")
    n = sum(map(len, nieuw.values()))
    for id, rijen in nieuw.items():
        i = onderwerpen[id]["eind"]
        eind = ZIN.match(bron[i]).end()
        bron[i] = bron[i][:eind] + ",\n" + ",\n".join(rijen) + bron[i][eind:]
    tekst = "\n".join(bron)
    assert sum(len(o["zinnen"]) for o in lees(tekst.split("\n")).values()) == len(oud) + n
    # ALSO is de eerste lijst in also.js; daarna komt nog ALSO_TAAL
    eind = ook.index("\n};")
    assert ook[:eind].rstrip(",").endswith("]"), "also.js ziet er anders uit dan dit script verwacht"
    (PUB / "grammar.js").write_text(tekst, encoding="utf-8")
    if extra:
        (PUB / "also.js").write_text(ook[:eind].rstrip(",") + ",\n" + ",\n".join(extra) + ook[eind:], encoding="utf-8")
    # het nummer staat in sw.js en achter ?v= in index.html
    for naam, patroon in [("sw.js", r"(toldi-v)(\d+)"), ("index.html", r"(\.js\?v=)(\d+)")]:
        x = (PUB / naam).read_text(encoding="utf-8")
        (PUB / naam).write_text(re.sub(patroon, lambda m: f"{m[1]}{int(m[2]) + 1}", x), encoding="utf-8")
    print("\n".join([*letop, f"{n} zinnen toegevoegd, samen {len(oud) + n}"]))


if __name__ == "__main__":
    main(*sys.argv[1:])
