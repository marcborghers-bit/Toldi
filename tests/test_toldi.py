"""Controleert de leerstof en speelt Toldi in een browser, in alle talen."""
import concurrent.futures, datetime, functools, http.server, json, multiprocessing, pathlib, re, shutil, tempfile, threading, unicodedata
from playwright.sync_api import sync_playwright

# systeem: (user agent, aantal vingers, aantal stappen, een woord uit de uitleg per taal)
EXTERN = ["externe browser", "navigateur externe", "external browser", "externem Browser", "во внешнем браузере", "u spoljnom pregledaču", "у спољном прегледачу"]
SYSTEMEN = {
    "messenger-iphone": ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 [FBAN/MessengerForiOS;FBAV/540.0.0.0;FBDV/iPhone15,2;FBSN/iOS]", 5, 3, EXTERN),
    "facebook-iphone": ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1 [FBAN/FBIOS;FBAV/540.0.0.0]", 5, 3, EXTERN),
    "app-iphone": ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148", 5, 3, EXTERN),
    "instagram-android": ("Mozilla/5.0 (Linux; Android 15; Pixel 8; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/143.0.0.0 Mobile Safari/537.36 Instagram 410.0.0.0 Android", 5, 3, EXTERN),
    "chrome-iphone": ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/143.0.0.0 Mobile/15E148 Safari/604.1", 5, 3, ["Zet op beginscherm", "Sur l’écran d’accueil", "Add to Home Screen", "Zum Home-Bildschirm", "На экран «Домой»", "Dodaj na početni ekran", "Додај на почетни екран"]),
    "iphone": ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1", 5, 3, ["Zet op beginscherm", "Sur l’écran d’accueil", "Add to Home Screen", "Zum Home-Bildschirm", "На экран «Домой»", "Dodaj na početni ekran", "Додај на почетни екран"]),
    "ipad": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15", 5, 3, ["Zet op beginscherm", "Sur l’écran d’accueil", "Add to Home Screen", "Zum Home-Bildschirm", "На экран «Домой»", "Dodaj na početni ekran", "Додај на почетни екран"]),
    "android": ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36", 5, 3, ["startscherm", "écran d’accueil", "Home screen", "Startbildschirm", "главный экран", "početni ekran", "почетни екран"]),
    "mac": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15", 0, 3, ["Dock"] * 7),
    "windows": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0", 0, 3, ["adresbalk", "barre d’adresse", "address bar", "Adressleiste", "адресной строке", "adresnoj traci", "адресној траци"]),
    "firefox-windows": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:146.0) Gecko/20100101 Firefox/146.0", 0, 2, ["143"] * 7),
    "firefox-linux": ("Mozilla/5.0 (X11; Linux x86_64; rv:146.0) Gecko/20100101 Firefox/146.0", 0, 0, ["Chrome"] * 7),
}

PUB = pathlib.Path(__file__).parent.parent / "public"
TALEN = ["nl", "fr", "en", "de", "ru", "sr-Latn", "sr-Cyrl"]
CYR = dict(zip("dž lj nj a b c č ć d đ e f g h i j k l m n o p r s š t u v z ž".split(), "џ љ њ а б ц ч ћ д ђ е ф г х и ј к л м н о п р с ш т у в з ж".split()))


# woorden op -ni die geen werkwoord zijn; vul aan als er zo een bijkomt
GEEN_WERKWOORD = {"zokni", "nagynéni"}


def getoond(g, i):
    """Zoals de app: het woord op het scherm (szia!) bij elke sleutel (szia), en welk Hongaars in de lijst en na het antwoord bij een woord staat."""
    toon, regit, verwant, werkw, zinnen = g.evaluate("[TOON,REGIT,VERWANT,VERBS,SENTENCES]")
    zuiver = lambda z: re.sub(r"[\[\]]|,?\s*–", "", z)

    def bij(hu):
        uit = [f"{werkw[hu]} {regit[hu]}".replace("/", " vagy ") if hu in werkw else regit[hu]] if hu in regit else []
        r = verwant.get(hu, [])
        return uit + [zuiver(zinnen[hu][0])] + r[:1] + [zuiver(z[0]) for z in r[7:]]
    return lambda hu: toon.get(hu, hu), bij


def in_taal(lijst, i):
    """De tekst in taal i uit een lijst nl, fr, en, de, ru, sr. Het Servisch staat er in Latijns schrift, met wat Latijns blijft tussen _ _."""
    if i < 5:
        return lijst[i]
    delen = lijst[5].split("_")
    if i == 6:
        om = lambda m: CYR[m[0].lower()] if m[0][0].islower() else CYR[m[0].lower()].upper()
        delen[::2] = [re.sub("dž|lj|nj|[a-pr-vzčćđšž]", om, x, flags=re.I) for x in delen[::2]]
    return "".join(delen)


class Stil(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


# speelt in de pagina zelf een oefening uit: geeft per vraag de zin, het antwoord en wat niet past
SPEEL = """goed=>{const uit=[],$=x=>document.querySelector(x);while($('#quiz')){const zin=$('#card .hu').textContent.trim(),ty=!!$('#in'),opties=[...document.querySelectorAll('.o')].map(o=>o.dataset.o),a=goed[zin+'|'+($('#card p')?.textContent||'')]||[goed['<'+zin],goed['>'+zin]].find(x=>ty||opties.includes(x));
if(!ty&&!opties.length){uit.push({nieuw:1,zin});$('#go').click();continue}if(!a||(!ty&&!opties.includes(a)))return[{fout:'geen antwoord: '+zin}];if(ty){$('#in').value=a;$('#go').click()}else document.querySelector(`.o[data-o="${CSS.escape(a)}"]`).click();
const k=$('#card'),h=$('#go').getBoundingClientRect().bottom;uit.push({zin,a,ty,vert:[...document.querySelectorAll('.o small')].map(x=>[x.parentNode.dataset.o,x.textContent]),keus:opties.length,regel:$('#rl p')?.textContent,rijen:document.querySelectorAll('#rl tbody tr').length,uithu:$('#card p')?null:!!$('#card .hu[lang]'),ok:$('#fb').className==='ok',vol:$('#card u')?.textContent,past:k.scrollHeight<=k.clientHeight&&k.scrollWidth<=k.clientWidth&&document.documentElement.scrollWidth<=innerWidth,h:Math.round(h)});$('#go').click()}return uit}"""


# een toestel met een Hongaarse stem, die pas na een tijdje geladen is; gezegd houdt bij wat er voorgelezen is
STEM = """window.gezegd=[];window.stemmen=[];Object.defineProperty(window,'speechSynthesis',{value:{getVoices:()=>stemmen,speak:u=>gezegd.push([u.text,u.lang,u.rate]),cancel(){}}});
window.SpeechSynthesisUtterance=function(x){this.text=x};stemmen=[{lang:'nl-NL'},{lang:'hu-HU',localService:true}];"""


def venster(b, rondleiding=False, stem=True, nieuws=False, groep=False, nieuwjaar=False, feest=False, **opties):
    """Een nieuw toestel; de rondleiding van de eerste start en de berichten over wat nieuw is en over de Facebookgroep zijn al gezien, tenzij de test die zelf nakijkt."""
    c = b.new_context(**opties)
    if stem:
        c.add_init_script(STEM)
    if not nieuwjaar:  # anders mislukken alle tests die op 1 januari draaien
        c.add_init_script("localStorage.toldi1=JSON.stringify({...JSON.parse(localStorage.toldi1||'{}'),ny:9999})")
    if not feest:  # en op een feestdag
        c.add_init_script("localStorage.toldi1=JSON.stringify({...JSON.parse(localStorage.toldi1||'{}'),fd:99999})")
    if not groep:
        c.add_init_script("{const x=JSON.parse(localStorage.toldi1||'{}');if(!x.fb)localStorage.toldi1=JSON.stringify({...x,fb:1})}")
    if not rondleiding and not nieuws:
        c.add_init_script("{const x=JSON.parse(localStorage.toldi1||'{}');if(!(x.nw>5))localStorage.toldi1=JSON.stringify({...x,nw:6})}")
    if not rondleiding:
        c.add_init_script("""{const x=JSON.parse(localStorage.toldi1||'{}');if(!x.level&&!x.tour)localStorage.toldi1=JSON.stringify({...x,tour:1})}""")
    return c


def rij(g, naar):
    """Klik op een rij in de pop-up, eerst in het midden gezet: anders valt de klik soms net op de rand van de vaste balk met Sluiten."""
    g.locator(f'#dlg [data-go="{naar}"]').evaluate("x=>x.scrollIntoView({block:'center'})")
    g.click(f'#dlg [data-go="{naar}"]')


def zinnenlijst(g, i):
    """Het antwoord bij elke zin uit grammar.js, zoals de vraag op de kaart staat in taal i."""
    uit = {}
    for c in g.evaluate("fetch('grammar.js').then(r=>r.text()).then(x=>new Function(x+';return CHAPTERS')())"):
        for z in [z for o in c["topics"] if o["id"] != "ban" for z in o["items"]]:
            voor, keuze, na = re.split(r"[\[\]]", z[0])
            hulp = z[1].replace("!", "")
            uit[voor + "…" + na + (f" ({hulp})" if hulp else "") + "|" + in_taal(z[2:], i)] = keuze.split("|")[0]
    return uit


def vertaald(g, ruw):
    """Elke tabel en elk voorbeeld in gloss.js heeft een vertaling in alle talen."""
    gt, gl, woorden, werkw = g.evaluate("[GT,GL,THEMES.flatMap(t=>t.words.map(w=>w[0])),Object.values(VERBS)]")
    assert all(len(x) == 6 and all(x) for x in gl.values())
    assert all(x.count("_") % 2 == 0 for v in gl.values() for x in v)
    kent = lambda o, x: f"{o}:{x}" in gl or x in gl or x in woorden or x in werkw
    for o in [o for c in ruw for o in c["topics"]]:
        x, tab = gt.get(o["id"], {}), o.get("tab", [])
        assert o["id"] in gt or not tab, f"geen vertaling bij de tabel van {o['id']} in gloss.js"
        assert all(kent(o["id"], w) for w in (x.get("w", "") + "|" + x.get("k", "")).split("|") if w), o["id"]
        assert not x.get("k") or len(x["k"].split("|")) <= len(tab[0]) - 1, o["id"]
        for r in tab:  # in elke rij staat minstens één vertaling; getallen en – hebben er geen nodig
            vormen = [w for w in ([r[0]] if "k" in x and r[0] else r) if w and w != "–" and not w.isdigit()]
            assert not vormen or any(kent(o["id"], w) for w in vormen), (o["id"], r)
    # wat in de uitleg vertaald wordt, staat ook echt in de uitleg of de titel
    for o in [o for c in ruw for o in c["topics"]]:
        for w in filter(None, gt.get(o["id"], {}).get("w", "").split("|")):
            assert w.strip("…?! ").replace("-", "").lower() in (o["rule"][2] + " " + o["name"][2]).replace("-", "").lower(), (o["id"], w)


def grammatica(url, taal):
    """Elke zin uit grammar.js in één taal, en alleen grammatica tot en met het gekozen onderdeel. Draait per taal in een eigen proces."""
    i, fouten = TALEN.index(taal), []
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = venster(b, viewport={"width": 375, "height": 700}, locale=taal, service_workers="block").new_page()
        g.on("pageerror", lambda e: fouten.append(str(e)))
        g.goto(url)
        ruw = g.evaluate("fetch('grammar.js').then(r=>r.text()).then(x=>new Function(x+';return CHAPTERS')())")
        assert [c["n"] for c in ruw] == list(range(1, 26)) and all(len(c["title"]) == 6 and all(c["title"]) for c in ruw)
        goed, zinnen, ids, regels = {}, {}, [], {}
        for c in ruw:
            for o in c["topics"]:
                ids.append(o["id"])
                if o["id"] == "ban":
                    continue
                assert len(o["name"]) == len(o["rule"]) == 6 and all(o["name"] + o["rule"])
                assert len(o["items"]) >= 5 and len({len(r) for r in o.get("tab", [])}) <= 1, o["id"]
                for z in o["items"]:
                    assert len(z) == 8 and all(z[2:]), z
                    voor, keuze, na = re.split(r"[\[\]]", z[0])
                    opties = keuze.split("|")
                    assert len({x.lower() for x in opties}) == len(opties) >= 2, z
                    vol = voor + opties[0] + na
                    assert vol not in zinnen, "dubbele zin " + vol
                    zinnen[vol] = c["n"]
                    regels.setdefault((voor + "…" + na, opties[0]), []).append((in_taal(o["rule"], i), len(o.get("tab", []))))
                    hulp = z[1].replace("!", "")
                    goed[voor + "…" + na + (f" ({hulp})" if hulp else "") + "|" + in_taal(z[2:], i)] = opties[0]
        assert len(set(ids)) == len(ids)
        vertaald(g, ruw)
        ban = {f"{w[0]}|{in_taal(w[1:], i)}": w[7] for t in g.evaluate("THEMES") for w in t["words"] if w[7]}
        woorden = [w for t in g.evaluate("THEMES") for w in t["words"]]
        toon, _ = getoond(g, i)
        alles = {**goed, **ban, **{">" + toon(w[0]): in_taal(w[1:], i) for w in woorden}, **{"<" + in_taal(w[1:], i): toon(w[0]) for w in woorden}}
        stand = lambda: json.loads(g.evaluate("localStorage.toldi1"))
        zet = lambda **d: (g.evaluate("d=>localStorage.toldi1=JSON.stringify(d)", {"lang": taal, "w": {}, "g": {}, "p": {}, **d}), g.reload())
        breed = lambda: g.evaluate("document.documentElement.scrollWidth<=innerWidth&&document.querySelector('#dlg').scrollWidth<=document.querySelector('#dlg').clientWidth")
        # van nul: meteen beginnen, met het eerste onderdeel
        g.click("[data-go=zero]")
        assert g.query_selector("#quiz") and not g.is_visible("#cog")
        # voortgang van voor de instellingen blijft geldig
        aan = lambda: [int(x.get_attribute("value")) for x in g.query_selector_all("[name=ch]:checked")]
        for oud, verwacht in [({}, 16), ({"ch": 0}, 16), ({"ch": 1}, 1), ({"ch": 8}, 8), ({"ch": 16}, 16)]:
            zet(level="a", **oud)
            g.click("#cog")
            assert aan() == list(range(1, verwacht + 1)), (oud, aan())
        # de nieuwe indeling van onderdeel 1 tot 16: een oude keuze wordt één keer omgezet, latere onderdelen blijven
        for uit, verwacht in [([], []), ([3], []), ([1], []), ([4], [4]), ([12, 13], [11]), ([2, 3, 4], [2, 3, 4]), ([*range(5, 26)], [*range(5, 26)]), ([5, 20], [5, 20]), ([*range(1, 26)], [*range(1, 26)])]:
            zet(level=3, off=uit)
            for doel in "10", "30":  # bewaren en opnieuw openen verandert niets meer
                g.click("#cog")
                assert aan() == [n for n in range(1, 26) if n not in verwacht], (uit, aan())
                g.select_option("[data-set=goal]", doel)
                assert (stand()["off"], stand()["ind"]) == (verwacht, 1), (uit, stand())
                g.reload()
            zet(level=3, off=uit, ind=1)
            g.click("#cog")
            assert aan() == [n for n in range(1, 26) if n not in uit]
        zet(level="a")
        g.click("#cog")
        # alles aan en uit met één knop, en onthouden
        g.click("#chall")
        assert aan() == list(range(1, 26)) and stand()["off"] == [] and "ch" not in stand()
        g.click("#chall")
        assert aan() == [] and stand()["off"] == list(range(1, 26))
        g.reload()
        g.click("[data-go=grams]")
        assert g.locator('#dlg .th').count() == 0 and g.locator("#dlg p").count() == 1
        g.click("[data-go=close]")
        g.click("[data-go=all]")  # zonder grammatica: tien woorden
        vragen = [u for u in g.evaluate(SPEEL, alles) if not u.get("nieuw")]
        assert len(vragen) == 10 and all(u["ok"] and u["uithu"] is not None for u in vragen) and not stand()["g"]
        g.click("#home")
        g.click("#cog")
        knop = g.inner_text("#chall")
        g.click("#chall")
        assert aan() == list(range(1, 26)) and stand()["off"] == [] and g.inner_text("#chall") != knop
        g.uncheck("[name=ch][value='4']")
        assert stand()["off"] == [4] and g.inner_text("#chall") == knop
        # overzichten: elk onderdeel en elk onderwerp past op het scherm
        zet(level=2, off=[])
        g.click("[data-go=grams]")
        for c in ruw:
            rij(g, f'c:{c["n"]}')
            assert g.inner_text("#dlgt") == in_taal(c["title"], i)
            for o in c["topics"]:
                rij(g, f'x:{o["id"]}')
                assert breed(), o["id"]
                g.click(".back")
                assert g.inner_text("#dlgt") == in_taal(c["title"], i), (taal, o["id"], g.evaluate("document.querySelector('#dlg').open"), g.inner_text("#dlgt"))
            g.click(".back")
        g.click("[data-go=close]")
        # elk niveau zet zijn onderdelen klaar; een ander niveau zet ze opnieuw
        zet(level="a", off=[5])
        g.click("#cog")
        assert g.input_value("[data-set=level]") == "2" and aan() == [n for n in range(1, 17) if n != 5]
        for niveau, laatste in ((4, 25), (1, 4), (3, 16), (2, 8)):
            g.select_option("[data-set=level]", str(niveau))
            assert aan() == list(range(1, laatste + 1)) and stand()["level"] == niveau
            assert g.evaluate("document.activeElement.dataset.set") == "level" and breed()
        # hoe vaak je zelf schrijft, volgt het niveau: bij 2 alleen zinnen die je al kende
        # alleen schrijfzinnen zijn aan herhaling toe, zodat het aantal niet van het toeval afhangt
        schrijf = {re.sub(r"\[([^|\]]*)[^\]]*\]", r"\1", z[0]) for c in ruw for o in c["topics"] if o["id"] != "ban" for z in o["items"] if z[1] and z[1][0] != "!"}
        zelf = {}
        for niveau in (1, 2, 3, 4):
            zelf[niveau] = [0, 0]
            for beurt in range(8):
                zet(level=niveau, off=[], g={**{w[0]: [1, 10**9] for w in woorden if w[7]}, **{z: [1, 0 if z in schrijf else 10**9] for z in zinnen}}, w={w[0]: [1, 0] for w in woorden})
                g.click("[data-go=all]")
                for u in g.evaluate(SPEEL, alles):
                    zelf[niveau]["…" in u["zin"]] += u["ty"]
                g.click("#home")
        assert [zelf[n][1] for n in (1, 2, 3, 4)] == [0, 16, 24, 40], zelf
        assert zelf[1] == [0, 0] and zelf[2][0] == 0 < zelf[2][1] < zelf[3][1] < zelf[4][1] and 0 < zelf[3][0] < zelf[4][0], zelf
        for niveau in (1, 4):
            # oefenen mengt altijd: vijf woorden en vijf grammaticavragen, tot elke zin aan de beurt was
            zet(level=niveau, off=[])
            hoogte, getypt, gemengd = set(), 0, 0
            for beurt in range(len(zinnen) // 5 + 30):
                g.click("[data-go=all]")
                uit = g.evaluate(SPEEL, alles)
                vragen = [u for u in uit if not u.get("nieuw")]
                assert len(vragen) == 10 and all(u.get("ok") and u["past"] for u in vragen), (taal, [u for u in vragen if not (u.get("ok") and u.get("past"))])
                assert all(u["vol"] == u["a"] for u in vragen if "…" in u["zin"])
                for u in vragen:  # na elke grammaticavraag de volledige regel, met de tabel
                    if "…" in u["zin"]:
                        assert (u["regel"], u["rijen"]) in regels[u["zin"].split(" (")[0], u["a"]], u
                    elif u["uithu"] is not None and not u["ty"]:  # na een woordvraag de vertaling van elk antwoord
                        assert len(u["vert"]) == u["keus"] >= 2 and all(alles[("<" if u["uithu"] else ">") + x] == (re.sub(r" \([^)]+\)$", "", y) if u["uithu"] else y) for x, y in u["vert"]), u  # zonder de woordenboekvorm
                assert sum(u["uithu"] is not None for u in vragen) < 3 or {True, False} <= {u["uithu"] for u in vragen}, "woorden niet in twee richtingen"
                soort = ["…" in u["zin"] for u in vragen]
                gemengd += soort != sorted(soort) and soort != sorted(soort, reverse=True)
                hoogte |= {u["h"] for u in vragen}
                getypt += sum(u["ty"] for u in vragen if "…" in u["zin"])
                g.click("#home")
                if set(zinnen) <= set(stand()["g"]):
                    break
            assert set(zinnen) <= set(stand()["g"]), set(zinnen) - set(stand()["g"])
            assert len(hoogte) == 1, f"knop verspringt: {taal} {hoogte}"
            assert gemengd > beurt / 2 and (getypt > 0) == (niveau == 4)
            assert stand()["q"][1] == (beurt + 1) * 10
        # alleen de gekozen onderdelen, in elke combinatie
        for keuze in ({1}, {2, 9}, {3, 8, 16, 17, 25}):
            zet(level=2, off=[])
            g.click("#cog")
            for c in set(range(1, 26)) - keuze:
                g.uncheck(f"[name=ch][value='{c}']")
            g.click("[data-go=ready]")
            g.click("[data-go=grams]")
            assert [int(x.get_attribute("data-go")[2:]) for x in g.query_selector_all('[data-go^="c:"]')] == sorted(keuze)
            g.click("[data-go=close]")
            gezien = lambda: {zinnen[z] for z in set(stand()["g"]) & set(zinnen)}
            for beurt in range(90):  # minstens 30 beurten, en verder tot ook het kleinste onderdeel aan de beurt was
                if beurt >= 30 and gezien() >= keuze:
                    break
                g.click("[data-go=all]")
                uit = g.evaluate(SPEEL, alles)
                assert all(u.get("ok") or u.get("nieuw") for u in uit), uit
                g.click("#home")
            assert gezien() == keuze, (keuze, gezien())
        b.close()
    return fouten


def uitspraak(url, taal):
    """Alles wat Hongaars is kan voorgelezen worden, maar nooit zo dat het een antwoord verklapt. Draait per taal in een eigen proces."""
    i, fouten = TALEN.index(taal), []
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = venster(b, viewport={"width": 320, "height": 640}, locale=taal, service_workers="block").new_page()
        g.on("pageerror", lambda e: fouten.append(str(e)))
        g.clock.set_fixed_time(datetime.datetime(2035, 1, 1, 12))  # geen nieuwe woorden meer: die gaan bij het oefenen voor
        g.goto(url)
        zet = lambda **d: (g.evaluate("d=>localStorage.toldi1=JSON.stringify(d)", {"lang": taal, "w": {}, "g": {}, "p": {}, "tour": 1, **d}), g.reload())
        zegt = lambda x: g.evaluate("x=>{gezegd=[];x.click();return gezegd.map(y=>y[0])}", x)
        woorden = [w for t in g.evaluate("THEMES") for w in t["words"]]
        scherm, bij = getoond(g, i)
        naar = {scherm(w[0]): in_taal(w[1:], i) for w in woorden}
        werkw = g.evaluate("VERBS")
        zeg = {hu: f"{hu}, {werkw[hu]}" if hu in werkw else hu for hu in naar}  # een werkwoord klinkt met zijn woordenboekvorm
        hoort = {v: k for k, v in zeg.items()}
        toon = {hu: f"{hu} ({werkw[hu]})" if hu in werkw else hu for hu in naar}
        vormen = {w[7] for w in woorden}
        voorbeeld = {scherm(w[0]): bij(w[0]) for w in woorden}
        zinnen = {re.sub(r"\[([^|\]]*)[^\]]*\]", r"\1", z[0]) for c in g.evaluate("fetch('grammar.js').then(r=>r.text()).then(x=>new Function(x+';return CHAPTERS')())") for o in c["topics"] for z in o["items"]}
        zuiver = lambda x: re.sub(r",?\s*–", "", x).strip()
        zinnen = {zuiver(z) for z in zinnen}
        # overzichten: elk woord, en elke vorm in de tabellen
        zet(level=3, off=[])
        g.click("[data-go=words]")
        for th in g.evaluate("THEMES"):
            rij(g, f't:{th["id"]}')
            assert [zegt(x) for x in g.query_selector_all("#dlg .hear")] == [[x] for w in th["words"] for x in (zeg[scherm(w[0])], *voorbeeld[scherm(w[0])])]
            assert [x.inner_text().strip() for x in g.query_selector_all("#dlg .wrd .hu")] == [toon[scherm(w[0])] for w in th["words"]]
            g.click(".back")
        g.click("[data-go=close]")
        g.click("[data-go=grams]")
        for c in [x.get_attribute("data-go") for x in g.query_selector_all("#dlg .th")]:
            rij(g, c)
            for x in [x.get_attribute("data-go") for x in g.query_selector_all("#dlg .th")]:
                rij(g, x)
                assert not g.evaluate("[...document.querySelectorAll('#dlg td[lang=hu],#dlg span.hu')].filter(x=>/[a-z0-9]/i.test(x.textContent)&&!x.querySelector('.hear:enabled')).length"), x
                for h in g.query_selector_all("#dlg .hear"):
                    tekst = zegt(h)[0]
                    assert tekst == re.sub("^-", "", zuiver(h.inner_text())), (x, tekst)
                g.click(".back")
            g.click(".back")
        g.click("[data-go=close]")
        # oefenen: vooraf alleen het Hongaars dat al in de vraag staat, na het antwoord altijd het hele antwoord
        soorten = set()
        for beurt in range(12):
            # om de drie beurten zijn de vormen met -ban en -ben aan herhaling toe, zodat elke soort vraag zeker voorkomt
            zet(level=2 + beurt % 2, off=[list(range(3, 26)), []][beurt % 4 // 2], g={w[0]: [1, 0] for w in woorden if w[7] and beurt % 3 == 0})
            g.click("[data-go=all]")
            while g.query_selector("#quiz"):
                kop, spk = g.inner_text("#card .hu"), g.locator(".spk")
                nieuw = not g.query_selector("#in") and not g.query_selector(".o")
                plek = g.locator(".spk").bounding_box()
                if spk.is_visible():
                    assert kop in naar and zegt(spk.element_handle()) in ([kop], [zeg[kop]]), kop  # bij -ban en -ben klinkt alleen het woord
                    assert g.locator("#card .wb").all_inner_texts() == ([f"({werkw[kop]})"] if kop in werkw else [])
                else:
                    assert kop not in naar or naar[kop] == kop or "…" in kop or kop in naar.values(), kop
                if nieuw:  # een nieuw woord komt met een voorbeeldzin
                    assert [zegt(x) for x in g.query_selector_all("#opts .hear")] == [[x] for x in voorbeeld[kop]]
                else:
                    assert not g.query_selector(".vb"), "de voorbeeldzin komt pas na het antwoord"
                    g.click("#go")
                    assert spk.is_visible() and spk.bounding_box() == plek
                    gezegd = zegt(spk.element_handle())[0]
                    soort = "zin" if "…" in kop else "vorm" if gezegd in vormen else "woord"
                    assert gezegd in {"zin": zinnen, "vorm": vormen, "woord": hoort}[soort], gezegd
                    soorten.add(soort)
                    assert [zegt(x) for x in g.query_selector_all(".vb .hear")] == ([[x] for x in voorbeeld[hoort[gezegd]]] if soort == "woord" else [])
                    if soort == "woord":  # elk mogelijk antwoord is een Hongaars woord dat je kunt beluisteren
                        for o in g.query_selector_all(".o"):
                            x = zegt(o)[0]
                            x = hoort[x]
                            regels = {o.get_attribute("data-o"), o.query_selector("small").inner_text()}
                            assert naar[x] in regels and regels & {x, toon[x]} and toon[x] in o.inner_text(), x
                g.click("#go")
            assert all(zegt(x) for x in g.query_selector_all("#app .hear"))
        assert soorten == {"zin", "vorm", "woord"}, soorten
        # Enter gaat na het antwoord verder, ook als het antwoord nog de focus heeft
        zet(level="b", ch=1)
        g.click("[data-go=all]")
        while not g.query_selector(".o"):
            g.click("#go"), g.click("#go")
        voor = g.inner_html(".top")
        g.click(".o >> nth=0")
        g.keyboard.press("Enter")
        assert g.query_selector("#go") and g.inner_html(".top") != voor
        # zonder Hongaarse stem: geen knoppen, wel uitleg bij de instellingen; komt de stem later, dan verschijnt alles
        c = venster(b, viewport={"width": 320, "height": 640}, locale=taal, service_workers="block")
        c.add_init_script("stemmen=[{lang:'nl-NL'}]")
        g = c.new_page()
        g.on("pageerror", lambda e: fouten.append(str(e)))
        g.goto(url)
        g.click("[data-go=zero]")
        assert not g.is_visible(".spk")
        g.click("#home")
        g.click("[data-go=words]")
        g.click('[data-go="t:groet"]')
        assert g.locator(".hear:enabled").count() == 0 and not g.is_visible(".hear svg")
        g.click("[data-go=close]")
        g.click("#cog")
        assert g.is_visible("#novoice")
        g.evaluate("stemmen=[{lang:'hu_HU'}];document.dispatchEvent(new Event('visibilitychange'))")
        assert not g.is_visible("#novoice")
        c.close()
        b.close()
    return fouten


OOK = {"nl": ("Ook juist:", "Vandaag zeg je"), "fr": ("Aussi correct :", "Aujourd’hui"), "en": ("Also correct:", "The usual form"), "de": ("Auch richtig:", "Heute sagt man"),
       "ru": ("Тоже верно:", "Сегодня обычно говорят"), "sr-Latn": ("Takođe tačno:", "Danas se obično kaže"), "sr-Cyrl": ("Такође тачно:", "Данас се обично каже")}


INFINITIEF = {"nl": "infinitief", "fr": "infinitif", "en": "infinitive", "de": "Infinitiv", "ru": "инфинитив", "sr-Latn": "infinitiv", "sr-Cyrl": "инфинитив"}


def ook_juist(url, taal):
    """also.js: elke andere juiste vorm telt volledig, staat nergens als fout antwoord en geen enkele andere fout glipt mee. Elke taal neemt een deel van de lijst, in een eigen proces."""
    fouten = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = venster(b, viewport={"width": 375, "height": 700}, locale=taal, service_workers="block").new_page()
        g.on("pageerror", lambda e: fouten.append(str(e)))
        g.goto(url)
        ook, woorden, hoofdstukken = g.evaluate("fetch('grammar.js').then(r=>r.text()).then(x=>[ALSO,THEMES.flatMap(t=>t.words),new Function(x+';return CHAPTERS')()])")
        bron = (PUB / "also.js").read_text(encoding="utf-8")
        assert len(re.findall(r"^'", bron, re.M)) == len(ook), "dubbele sleutel in also.js"
        hu = {w[0] for w in woorden}
        zinnen = {re.sub(r"\[([^|\]]*)[^\]]*\]", r"\1", z[0]): (z, c["n"]) for c in hoofdstukken for o in c["topics"] if o["id"] != "ban" for z in o["items"]}
        for k, vormen in ook.items():
            vormen = [v.lstrip("!") for v in vormen]
            assert (k in hu) != (k in zinnen), "onbekende sleutel in also.js: " + k
            assert vormen and (k in zinnen or not hu & set(vormen)), f"{k}: {vormen} is ook een eigen woord"
            if k in zinnen:
                z = zinnen[k][0]
                assert z[1] and z[1][0] != "!", k + " is nooit een schrijfvraag"
                assert not {v.lower() for v in vormen} & {x.lower() for x in re.search(r"\[(.*)\]", z[0])[1].split("|")}, k

        def vraag(k):
            """Zet de vraag klaar als schrijfvraag en laat ze op het scherm staan."""
            z = zinnen.get(k)
            g.evaluate("""([k,n,lang])=>{const w=Object.fromEntries(THEMES.flatMap(t=>t.words).map(w=>[w[0],[2,w[0]===k?0:1e9]]));
localStorage.toldi1=JSON.stringify({lang,level:4,nw:1,tour:1,ind:1,off:CHAPTERS.map(c=>c.n).filter(x=>n&&x!==n),w,g:n?{[k]:[2,0]}:{}})}""", [k, z[1] if z else 0, taal])
            kop = re.sub(r"\[.*\]", "…", z[0][0]) if z else in_taal(next(w for w in woorden if w[0] == k)[1:], TALEN.index(taal))
            for _ in range(40):  # een woord komt één keer op de drie in de andere richting: dan opnieuw; met 9 pogingen faalde zo ongeveer één op de honderd testruns
                g.reload()
                g.click("[data-go=all]")
                while g.query_selector("#quiz"):
                    if g.query_selector("#in") and g.inner_text("#card .hu").startswith(kop):
                        return
                    g.click("#idk" if g.query_selector("#idk") else "#go")
                    g.click("#go")
                g.reload()
            raise AssertionError("vraag niet gevonden: " + k)

        def tik(k, x):
            vraag(k)
            punten = lambda: sum(json.loads(g.evaluate("localStorage.toldi1")).get("p", {}).values())
            voor = punten()
            g.fill("#in", x)
            g.click("#go")
            return g.get_attribute("#fb", "class"), g.inner_text("#fb"), punten() - voor

        for k, vormen in list(ook.items())[TALEN.index(taal)::len(TALEN)]:
            for v in vormen:
                soort, tekst, erbij = tik(k, v.lstrip("!"))
                assert soort == "ok" and erbij == 1 and v.lstrip("!") in tekst and OOK[taal][v[0] == "!"] in tekst, (k, v, tekst, erbij)
        # een tweede betekenis in één taal: alleen daar juist, met het verschil erbij
        alle = g.evaluate("ALSO_TAAL")
        for t, lijst in alle.items():
            for k, vormen in lijst.items():
                for v, verschil in vormen.items():
                    assert k in hu and v not in hu and v not in ook.get(k, []) and verschil
                    soort, tekst, erbij = tik(k, v)
                    eigen = alle.get(taal, {}).get(k, {}).get(v)  # juist in elke taal waar het paar staat, met de uitleg in die taal
                    assert (soort, erbij) == (("ok", 1) if eigen else ("no", 0)) and (eigen or "") in tekst, (t, k, v, tekst)
        # bij een werkwoord zegt de vraag dat de infinitief verwacht wordt; de woordenboekvorm is fout, en beide vormen staan daarna op het scherm
        werkw = g.evaluate("VERBS")
        k, v = list(werkw.items())[TALEN.index(taal)]
        for x, soort in ((k, "ok"), (v, "no"), ("xx", "no")):
            vraag(k)
            assert INFINITIEF[taal] in g.inner_text("#ask") and v not in g.inner_text("#quiz").split(), k
            g.fill("#in", x)
            g.click("#go")
            assert g.get_attribute("#fb", "class") == soort and f"{k} ({v})" in g.inner_text("#fb"), (k, x)
        # een groet of vraagwoord staat er met ! of ?; bij het schrijven is het met en zonder leesteken juist
        toon = g.evaluate("TOON")
        for k, v in list(toon.items())[TALEN.index(taal)::len(TALEN)]:
            for x in {v, v.rstrip("!?"), v.rstrip("!?") + " " + v[-1] if v[-1] in "!?" else v}:
                soort, tekst, erbij = tik(k, x)
                assert (soort, erbij) == ("ok", 1), (k, x, tekst)
        vraag("repülőtér")
        assert INFINITIEF[taal] not in g.inner_text("#ask")
        if taal != "nl":
            b.close()
            return fouten
        assert tik("Te hova mész?", "megy")[0] == "no"  # de verkeerde persoon blijft fout
        assert tik("Te hova mész?", "mész")[1].strip() == "Juist"
        soort, tekst, erbij = tik("repülőtér", "repter")
        assert (soort, erbij) == ("ok", 0) and "accenten: reptér" in tekst, tekst
        b.close()
        return fouten


def lees(g):
    return json.loads(g.evaluate("localStorage.toldi1"))


def laad(g, inhoud):
    with g.expect_file_chooser() as k:
        g.click("[data-go=inn]")
    k.value.set_files({"name": "toldi.txt", "mimeType": "text/plain", "buffer": inhoud if isinstance(inhoud, bytes) else json.dumps(inhoud).encode()})
    g.wait_for_selector("#dlg[open]")
    tekst = g.inner_text("#dlg")
    g.click("[data-go=close]")
    return tekst


def statistiek(url, taal):
    """Mijn statistieken: 7 dagen, 3 maanden, opruimen, bewaren en laden. De klok staat op 10 maart 2027."""
    i, fouten = TALEN.index(taal), []
    with sync_playwright() as p:
        b = p.chromium.launch()
        d0 = datetime.date(2027, 3, 10).toordinal() - datetime.date(1970, 1, 1).toordinal()
        jan1, feb28, dec31 = d0 - 68, d0 - 10, d0 - 69
        st0 = {str(d0 - 1): [10, 7, 6, 5, 2], str(d0 - 6): [4, 4, 4, 4, 0], str(d0 - 7): [5, 1, 0, 0, 1], str(feb28): [20, 11, 10, 6, 3], str(jan1): [30, 20, 15, 10, 4], str(dec31): [99, 99, 99, 99, 0]}
        g = venster(b, viewport={"width": 320, "height": 640}, locale=taal, timezone_id="Europe/Brussels", service_workers="block").new_page()
        g.on("pageerror", lambda e: fouten.append(str(e)))
        g.clock.install(time=datetime.datetime(2027, 3, 10, 12, tzinfo=datetime.timezone.utc))
        g.goto(url)
        basis = {"lang": taal, "level": 3, "goal": 20, "off": [], "tour": 1, "nw": 1, "w": {}, "g": {}, "p": {str(dec31): 5, str(d0 - 1): 7}}
        rijen = lambda: [[c.inner_text() for c in r.query_selector_all("th,td")] for r in g.query_selector_all("#dlg tbody tr")]

        def open_st():
            g.click("#home")
            g.click("[data-go=board]")
            g.click("[data-go=stats]")
            return [r[1:] for r in rijen() if len(r) == 4]

        leeg = ["–"] * 3
        # voortgang van voor de tellers: alles leeg, geen fout
        g.evaluate("d=>localStorage.toldi1=JSON.stringify(d)", basis)
        g.reload()
        assert open_st() == [leeg] * 10 and "Infinity" not in g.inner_text("#dlg") and "NaN" not in g.inner_text("#dlg")
        g.evaluate("d=>localStorage.toldi1=JSON.stringify(d)", {**basis, "st": st0})
        g.reload()
        gisteren, zes = ["10", "7", "2"], ["4", "4", "0"]
        assert open_st() == [leeg, gisteren, leeg, leeg, leeg, leeg, zes, ["19", "12", "3"], ["20", "11", "3"], ["30", "20", "4"]], rijen()
        tekst = g.inner_text("#dlg")
        assert ["Woorden: 5 van 6", "Vocabulaire: 5 sur 6", "Vocabulary: 5 of 6", "Wörter: 5 von 6", "Слова: 5 из 6", "Reči: 5 od 6", "Речи: 5 од 6"][i] in tekst.replace("\u00a0:", ":"), tekst
        assert g.evaluate("document.documentElement.scrollWidth<=innerWidth&&document.querySelector('#dlg').scrollWidth<=document.querySelector('#dlg').clientWidth")
        g.click("[data-go=close]")
        # één keer 'weet ik niet' en een juist antwoord; daarna is december opgeruimd, maar de punten van december niet
        g.click("[data-go=all]")
        g.click("#idk" if g.query_selector("#idk") else "#go")
        g.click("#go")
        assert open_st()[0] == ["1", "0", "1"]
        na = lees(g)
        assert str(dec31) not in na["st"] and str(jan1) in na["st"] and na["p"][str(dec31)] == 5 and na["st"][str(d0)][0] == na["q"][1] == 1
        g.click("[data-go=close]")
        g.evaluate("localStorage.toldi1=JSON.stringify({...JSON.parse(localStorage.toldi1),off:CHAPTERS.map(c=>c.n)})")
        g.reload()
        g.click("[data-go=all]")
        juist = g.evaluate("""i=>{const W=THEMES.flatMap(t=>t.words),z=document.querySelector('#card .hu').textContent,o=[...document.querySelectorAll('.o')],w=W.filter(w=>(TOON[w[0]]||w[0])===z||(i<5?w[1+i]:servisch(w[6],i===6))===z),a=o.find(b=>w.some(w=>b.dataset.o===(TOON[w[0]]||w[0])||b.dataset.o===(i<5?w[1+i]:servisch(w[6],i===6))));if(a)a.click();else{document.querySelector('#in').value=w[0][0];document.querySelector('#go').click()}return document.querySelector('#fb').className==='ok'}""", i)
        g.click("#go")
        assert juist and open_st()[0] == ["2", "1", "1"], rijen()
        g.click("[data-go=close]")
        # laden: per dag de telling met de meeste vragen, twee keer laden telt niet dubbel, onzin en te oude dagen vallen weg
        voor = lees(g)["st"]
        mee = {str(d0 - 1): [12, 8, 6, 5, 1], str(d0 - 6): [3, 3, 3, 3, 0], str(d0 - 2): [6, 5, 6, 5, 0], str(dec31): [9, 9, 9, 9, 0], str(d0 - 3): [1, 2, 0, 0, 0], str(d0 - 4): [1, "x", 0, 0, 0], "x": [1, 1, 1, 1, 0]}
        g.click("#home")
        g.click("#cog")
        for _ in range(2):
            laad(g, {"toldi": 1, "w": {}, "g": {}, "p": {}, "st": mee})
            assert lees(g)["st"] == {**voor, str(d0 - 1): mee[str(d0 - 1)], str(d0 - 2): mee[str(d0 - 2)]}, lees(g)["st"]
        laad(g, {"toldi": 1, "w": {}, "g": {}, "p": {}, "st": "x"})
        with g.expect_download() as dl:
            g.click("[data-go=out]")
        assert json.loads(pathlib.Path(dl.value.path()).read_bytes())["st"] == lees(g)["st"]
        b.close()
    return fouten


def nieuwjaar(url, taal):
    """1 januari: vuurwerk met een Hongaarse wens, één keer per jaar en nooit samen met een ander bericht."""
    fouten = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for minder in ("no-preference", "reduce"):
            c = venster(b, True, groep=True, nieuwjaar=True, viewport={"width": 320, "height": 568}, locale=taal, timezone_id="Europe/Brussels", service_workers="block", reduced_motion=minder)
            g = c.new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            open_ = lambda: g.eval_on_selector_all("dialog[open]", "l=>l.map(x=>x.id)")
            om = lambda *x: g.clock.set_fixed_time(datetime.datetime(*x, tzinfo=datetime.timezone.utc))
            om(2026, 12, 31, 22, 59)  # in Brussel nog net 31 december
            g.goto(url)
            assert open_() == ["tour"], open_()
            om(2026, 12, 31, 23, 0)
            g.reload()  # een nieuwe gebruiker: eerst de wens, dan de rondleiding
            assert open_() == ["ujev"], open_()
            assert "Boldog új évet!" in g.inner_text("#ujt") and "2027" in g.inner_text("#ujt")
            assert g.inner_text("#ujx") == in_taal(["Sluiten", "Fermer", "Close", "Schließen", "Закрыть", "Zatvori"], TALEN.index(taal))
            assert g.evaluate("[...document.querySelectorAll('#ujt,#ujt button,#ujx')].every(x=>{const r=x.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight})")
            g.click("#ujt .hear")
            assert g.evaluate("gezegd.at(-1)[0]") == "Boldog új évet!"
            g.wait_for_function("(()=>{const c=document.querySelector('#vuur');return c.getContext('2d').getImageData(0,0,c.width,c.height).data.some(x=>x)})()")
            g.click("#ujx")
            g.wait_for_selector("#tour[open]")
            assert open_() == ["tour"], open_()
            # wie Toldi al gebruikt: alleen de wens, en het nieuws bij de volgende start
            g.evaluate("localStorage.toldi1=JSON.stringify({level:2,ny:2026})")
            g.reload()
            assert open_() == ["ujev"], open_()
            g.keyboard.press("Escape")
            assert open_() == [], open_()
            g.reload()
            assert open_() == ["dlg"], open_()
            # stond nog open van gisteren
            g.evaluate("localStorage.toldi1=JSON.stringify({level:2,nw:9,fb:1})")
            om(2027, 1, 1, 23, 0)  # in Brussel 2 januari
            g.reload()
            assert open_() == [], open_()
            om(2027, 12, 31, 23, 0)
            g.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
            assert open_() == ["ujev"] and "2028" in g.inner_text("#ujt"), open_()
            c.close()
        b.close()
    return fouten


def feestdagen(url, taal):
    """Feestdagen: op het beginscherm vanaf drie dagen vooraf, en op de dag zelf één keer vanzelf open."""
    fouten, i = [], TALEN.index(taal)
    with sync_playwright() as p:
        b = p.chromium.launch()
        c = venster(b, True, groep=True, feest=True, viewport={"width": 320, "height": 568}, locale=taal, timezone_id="Europe/Brussels", service_workers="block")
        g = c.new_page()
        g.on("pageerror", lambda e: fouten.append(str(e)))
        om = lambda *x: g.clock.set_fixed_time(datetime.datetime(*x, 11, tzinfo=datetime.timezone.utc))
        open_ = lambda: g.eval_on_selector_all("dialog[open]", "l=>l.map(x=>x.id)")
        zet = lambda **d: (g.evaluate("d=>localStorage.toldi1=JSON.stringify(d)", {"lang": taal, "level": 2, "nw": 9, "fb": 1, **d}), g.reload())
        om(2027, 3, 24)
        g.goto(url)
        lijst = g.evaluate("FEEST")
        for f in lijst:
            assert all(len(f[k]) == n and all(f[k]) for k, n in (("naam", 6), ("uitleg", 6), ("zin", 7))) and len(f["woorden"]) == 3 and all(len(w) == 7 and all(w) for w in f["woorden"]), f["hu"]
        # paaszondag, gecontroleerd met bekende datums; Moederdag is de eerste zondag van mei
        dag = lambda *x: (datetime.date(*x) - datetime.date(1970, 1, 1)).days
        for x in ((2024, 3, 31), (2025, 4, 20), (2026, 4, 5), (2027, 3, 28), (2028, 4, 16), (2038, 4, 25)):
            assert g.evaluate("pasen(%d)" % x[0]) == dag(*x), x
        for x in ((2026, 5, 3), (2027, 5, 2), (2033, 5, 1)):
            assert g.evaluate("feesten(%d).find(f=>f.op==='anya').van" % x[0]) == dag(*x), x
        # Pasen: vier dagen vooraf niets, drie dagen vooraf op het beginscherm, daarna één keer vanzelf open
        zet()
        assert g.locator(".feest").count() == 0 and open_() == []
        om(2027, 3, 25)
        g.reload()
        assert "Húsvét" in g.inner_text(".feest") and "28" in g.inner_text(".feest") and open_() == []
        om(2027, 3, 28)
        zet(nw=0)  # ander nieuws wacht
        assert open_() == ["dlg"] and "Húsvét" in g.inner_text("#dlgt")
        g.click("#dlg [data-go=close]")
        g.reload()
        assert "Húsvét" not in g.inner_text("#dlg") and open_() == ["dlg"]
        om(2027, 3, 29)
        zet(fd=dag(2027, 3, 28))
        assert open_() == [] and g.locator(".feest").count() == 1
        om(2027, 3, 30)
        g.reload()
        assert g.locator(".feest").count() == 0
        # stond nog open van gisteren
        om(2027, 8, 20)
        g.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        assert open_() == ["dlg"] and "Augusztus 20." in g.inner_text("#dlgt") and g.locator(".feest").count() == 1
        # een nieuwe gebruiker krijgt gewoon de rondleiding
        g.evaluate("localStorage.removeItem('toldi1')")
        g.reload()
        assert open_() == ["tour"] and g.locator(".feest").count() == 0, (open_(), g.locator(".feest").count())
        # elke feestdag past op een klein scherm, in deze taal
        for f in g.evaluate("feesten(2027)"):
            x = datetime.date(1970, 1, 1) + datetime.timedelta(f["van"])
            om(x.year, x.month, x.day)
            zet()
            tekst = g.inner_text("#dlg")
            assert in_taal(f["uitleg"], i).replace("_", "") in tekst and in_taal(f["naam"], i) in tekst and "_" not in tekst, f["hu"]
            assert g.evaluate("[document.documentElement,document.querySelector('#dlg')].every(x=>x.scrollWidth<=x.clientWidth)"), f["hu"]
            g.click("#dlg .wens .hear")
            assert g.evaluate("gezegd.at(-1)[0]") == f["zin"][0]
        c.close()
        b.close()
    return fouten


def poll(url, taal):
    """Poll over een grotere Toldi: tot er gekozen is, pas na drie dagen oefenen, nooit samen met een ander bericht; het antwoord gaat met de taal naar de dienst en wordt bewaard als dat niet lukt."""
    fouten, gemeld, status = [], [], [204]
    with sync_playwright() as p:
        b = p.chromium.launch()
        c = venster(b, groep=True, viewport={"width": 320, "height": 568}, locale=taal, service_workers="block")
        c.add_init_script("self.DIENST='https://dienst.test'")

        def dienst(r):
            if r.request.post_data.startswith("poll"):
                gemeld.append(r.request.post_data)
            r.fulfill(status=status[0], headers={"Access-Control-Allow-Origin": "*"})
        c.route("https://dienst.test/tel", dienst)
        g = c.new_page()
        g.on("pageerror", lambda e: fouten.append(str(e)))
        g.goto(url)
        zet = lambda **d: (g.evaluate("d=>localStorage.toldi1=JSON.stringify(d)", {"lang": taal, "level": 2, "tour": 1, "nw": 9, "fb": 1, "w": {}, "g": {}, "p": {"20000": 3, "20001": 2, "20002": 4}, "tel": {"web": 1}, **d}), g.reload())
        open_ = lambda: g.locator("#dlg.poll[open]").count() == 1
        zet(p={"20000": 3, "20001": 2})
        assert not open_() and "pl" not in lees(g)
        for pl, weer in ((1, True), ("nl", False), (2, False), (3, False)):  # 1: gezien in versie 46-48, krijgt hem opnieuw
            zet(pl=pl)
            assert open_() == weer, pl
        # via een voortgangsbestand: wie elders koos, krijgt de vraag hier niet opnieuw; wie ze in versie 46-48 alleen zag, wel
        for hier, elders, na in ((None, "nl", 3), (1, "nl", 3), (1, 3, 3), ("fr", "nl", "fr"), ("fr", 2, 2), (2, "nl", 2), (None, 1, None), (2, 1, 2)):
            zet(**({"pl": hier} if hier else {}))
            assert g.evaluate("pl=>merge({toldi:1,w:{},g:{},p:{},pl})", elders)
            assert lees(g).get("pl") == na, (hier, elders)
        zet(fb=0)  # eerst het andere bericht
        assert not open_() and g.is_visible("#dlg")
        g.click("#dlg button[data-go=close]")  # de poll volgt zodra het andere bericht dicht is
        g.wait_for_function("document.querySelector('#dlg.poll[open]')")
        # Toldi bleef openstaan en de derde oefendag begint: geen poll midden in een oefening, wel op het beginscherm bij het terugkeren
        zet(p={"20000": 3, "20001": 2})
        terug = lambda: g.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        g.click("[data-go=all]")
        for _ in range(8):
            if len(lees(g)["p"]) == 3:
                break
            g.click("#idk" if g.query_selector("#idk") else "#go")
        assert len(lees(g)["p"]) == 3
        terug()
        assert not open_()
        g.click("#home")
        terug()
        assert open_()
        # op 1 januari: na de nieuwjaarswens
        h = venster(b, nieuwjaar=True, locale=taal, timezone_id="Europe/Brussels", service_workers="block", reduced_motion="reduce")
        h.add_init_script("self.DIENST='https://dienst.test'")
        h.route("https://dienst.test/tel", lambda r: r.fulfill(status=204, headers={"Access-Control-Allow-Origin": "*"}))
        k = h.new_page()
        k.on("pageerror", lambda e: fouten.append(str(e)))
        k.clock.install(time=datetime.datetime(2027, 1, 1, 12, tzinfo=datetime.timezone.utc))
        k.goto(url)
        k.evaluate("localStorage.toldi1=JSON.stringify({level:2,tour:1,nw:9,fb:1,w:{},g:{},p:{20000:1,20001:1,20002:1},tel:{}})")
        k.reload()
        assert k.is_visible("#ujev") and not k.is_visible("#dlg")
        k.click("#ujx")
        k.wait_for_selector("#dlg.poll[open]")
        h.close()
        zet()
        assert open_()
        tekst = g.inner_text("#dlg")
        assert "MP3" in tekst.upper() and "5" in tekst and not re.search(r"_|undefined|\|", tekst), tekst
        assert g.evaluate("(()=>{const q=document.getElementById('dlg'),r=x=>x.getBoundingClientRect();return q.scrollTop===0&&q.scrollWidth===q.clientWidth&&[...q.querySelectorAll('button')].every(x=>r(x).bottom<=innerHeight&&r(x).height>=44&&x.scrollWidth<=x.clientWidth)})()")
        g.mouse.click(2, 2)  # naast de poll tikken sluit ze niet, Esc ook niet, en na herladen staat ze er opnieuw
        for _ in range(3):
            g.keyboard.press("Escape")
            g.wait_for_timeout(50)
            assert open_()
        g.evaluate("document.getElementById('dlg').close()")
        g.wait_for_timeout(50)
        assert open_() and "pl" not in lees(g) and gemeld == []
        g.reload()
        assert open_()
        status[0] = 500
        g.click("[data-go=pja]")
        g.wait_for_timeout(200)
        code = taal[:2]
        assert gemeld == [f"poll ja {code}"] and open_() and g.locator("#dlg button").count() == 1
        g.click("#dlg [data-go=close]")
        g.wait_for_function("!document.querySelector('#dlg.poll')")
        status[0] = 204
        g.reload()
        g.wait_for_timeout(200)
        g.reload()
        g.wait_for_timeout(200)
        assert gemeld == [f"poll ja {code}"] * 2 and not g.is_visible("#dlg") and "p" not in lees(g)["tel"], gemeld
        zet()
        g.click("#dlg [data-go=pnee]")
        g.wait_for_timeout(200)
        assert gemeld[2:] == [f"poll nee {code}"], gemeld
        zet()
        g.click("#dlg [data-go=plater]")
        assert not g.is_visible("#dlg")
        g.wait_for_timeout(200)
        g.reload()
        assert not g.is_visible("#dlg") and gemeld[3:] == [f"poll later {code}"], gemeld
        # later alsnog, via de instellingen: 'niet nu' telt geen tweede keer en gaat eraf bij een antwoord; daarna is de knop weg
        for knop in ("plater", "pja"):
            g.click("#cog")
            g.click("[data-go=pset]")
            assert open_() and g.evaluate("document.getElementById('dlg').scrollTop") == 0
            g.click(f"#dlg [data-go={knop}]")
            g.wait_for_timeout(200)
            assert gemeld[4:] == ([] if knop == "plater" else [f"poll ja {code} -{code}"]), gemeld
            if knop == "pja":
                g.click("#dlg [data-go=close]")
                assert g.locator("[data-go=pset]").count() == 0
            g.click("#home")
        assert lees(g)["pl"] == 2
        status[0] = 500  # een 'niet nu' die nooit aankwam, hoeft er ook niet af
        zet()
        g.click("#dlg [data-go=plater]")
        g.wait_for_timeout(200)
        g.click("#cog")
        g.click("[data-go=pset]")
        status[0] = 204
        g.click("#dlg [data-go=pnee]")
        g.wait_for_timeout(200)
        assert gemeld[5:] == [f"poll later {code}", f"poll nee {code}"], gemeld
        b.close()
    return fouten


def herhaling(url, taal):
    """Hoe vaak een vraag terugkomt: de pauzes, nieuw naast herhaling, en dezelfde dag zo weinig mogelijk hetzelfde."""
    fouten = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        g = venster(b, service_workers="block").new_page()
        g.on("pageerror", lambda e: fouten.append(str(e)))
        # het script van Toldi staat in een blok: proef() geeft de test toegang tot wat erin staat
        html = (PUB / "index.html").read_text(encoding="utf8")
        assert html.count("}</script>") == 1
        g.route(url, lambda r: r.fulfill(body=html.replace("}</script>", "self.proef=x=>eval(x)}</script>"), content_type="text/html; charset=utf-8"))
        g.goto(url)
        uit = g.evaluate("x=>proef(x)()", """()=>{const D=day(),uit=[],klopt=(naam,x,y)=>{if(JSON.stringify(x)!==JSON.stringify(y))uit.push([naam,x,y])};
            const zet=(o={})=>{Object.assign(d,{level:3,off:[],w:{},g:{},p:{}},o);s={q:[]}},na=(x,...a)=>{zet(x?{w:{'ház':x}}:{});if(a[2])s.q=[{m:'new',w:by('ház')}];mark(by('ház'),0,a[0],a[1]);return d.w['ház']};
            klopt('meteen juist',na(0,true),[2,D+3,D]);klopt('juist na kennismaking',na(0,true,false,true),[1,D+1,D]);klopt('meteen fout',na(0,false),[1,D,D]);klopt('nieuw met hint',na(0,true,true),[1,D+1,D]);
            [[1,2,3],[2,3,7],[3,4,21],[4,5,60],[5,5,60]].forEach(([v,n,w])=>klopt('vakje '+v,na([v,D],true),[n,D+w,D]));
            klopt('hint',na([3,D-1],true,true),[3,D+1,D]);klopt('te vroeg juist',na([3,D+2],true),[3,D+7,D]);klopt('oude lange pauze blijft',na([1,D+9],true),[1,D+9,D]);klopt('te vroeg met hint',na([3,D+2],true,true),[3,D+2,D]);klopt('te vroeg fout',na([4,D+9],false),[1,D,D]);
            const alles=(l,f)=>Object.fromEntries(l.map((w,i)=>[w.hu,f(w,i)])),half=l=>l.filter((w,i)=>i%2),T=chosen().filter(w=>w.top),telt=q=>[q.filter(x=>x.m!=='new'&&!x.g).length,q.filter(x=>x.g).length];
            // veel aan herhaling toe en ook nieuw: drie op de vijf herhaling, twee nieuw
            for(let k=0;k<20;k++){zet({w:alles(half(W),()=>[2,D-1]),g:alles(half(T),()=>[2,D-1])});const q=mixQ();klopt('nieuw naast herhaling',[q.filter(x=>!x.g&&!d.w[x.w.hu]).length,q.filter(x=>x.g&&!d.g[x.w.hu]).length,...telt(q)],[2,2,5,5])}
            // fouten gaan voor, daarna wat het langst wacht
            zet({w:alles(W,(w,i)=>i<2?[1,D,D]:i<5?[3,D-9]:[3,D-1])});klopt('volgorde',pick(W,5).map(w=>W.indexOf(w)<5),[true,true,true,true,true]);
            // niets aan de beurt: wat het langst niet geoefend is, ook met oude voortgang zonder derde getal
            zet({w:alles(W,(w,i)=>i<3?[5,D+10]:i<5?[3,D+7,D-5]:[2,D+3,D])});klopt('langst geleden',pick(W,5).map(w=>W.indexOf(w)<5),[true,true,true,true,true]);
            // grammatica op: meer woorden, en omgekeerd; allebei op: gelijk
            const later=l=>alles(l,()=>[2,D+3,D]),G1=chosen();zet({g:later(G1)});klopt('grammatica op',telt(mixQ()),[9,1]);zet({w:later(W)});klopt('woorden op',telt(mixQ()),[1,9]);zet({w:later(W),g:later(G1)});klopt('alles op',telt(mixQ()),[5,5]);
            // een dag lang alles juist, met één klein onderdeel: geen woord twee keer, en geen lege of dubbele reeks
            zet({level:1,off:CHAPTERS.map(c=>c.n).filter(n=>n>1)});let dubbel=0;const gehad=new Set;for(let i=0;i<40;i++){const q=mixQ();s={q};klopt('tien vragen',telt(q).reduce((a,b)=>a+b),10);klopt('geen dubbels',new Set(q.filter(x=>x.m!=='new').map(x=>!!x.g+x.w.hu)).size,10);
              for(const x of q)if(x.m!=='new'){if(!x.g&&gehad.has(x.w.hu))dubbel++;if(!x.g)gehad.add(x.w.hu);mark(x.w,x.g,true,false)}}klopt('woorden dezelfde dag',dubbel,0);return uit}""")
        assert not uit, uit[:5]
        b.close()
    return fouten


def spelers(url, taal):
    """Een toestel dat oefent, meldt één keer per dag zijn taal, en of het die maand of voor het eerst oefent."""
    fouten = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        c = venster(b, locale="nl", service_workers="block")
        c.add_init_script("self.DIENST='https://dienst.test'")
        g, gemeld, status = c.new_page(), [], [500]
        g.on("pageerror", lambda e: fouten.append(str(e)))

        def dienst(r):
            if r.request.post_data.startswith("speler"):
                gemeld.append(r.request.post_data)
            r.fulfill(status=status[0], headers={"Access-Control-Allow-Origin": "*"})
        c.route("https://dienst.test/tel", dienst)
        # (tijd in Brussel, status van de dienst, taal, wat er gemeld wordt); 23.30 uur UTC is in Brussel al de volgende dag
        for tijd, status[0], l, wat in (("2027-03-30T10:00:00Z", 500, "nl", "speler nl 3"), ("2027-03-30T11:00:00Z", 204, "nl", "speler nl 3"),
                                        ("2027-03-30T12:00:00Z", 204, "fr", None), ("2027-03-30T23:30:00Z", 204, "sr-cyr", "speler sr 1"),
                                        ("2027-03-31T12:00:00Z", 204, "sr", None), ("2027-04-01T08:00:00Z", 204, "de", "speler de 2")):
            g.clock.set_fixed_time(tijd)
            g.goto(url)
            assert not gemeld  # alleen openen is nog geen oefening
            g.evaluate("l=>localStorage.toldi1=JSON.stringify({...JSON.parse(localStorage.toldi1||'{}'),lang:l,level:1,pl:2})", next(x for x in g.evaluate("LANGS") if x.startswith(l[:2]) and (len(l) < 3 or x != "sr")))
            g.reload()
            for _ in range(2):  # een tweede oefening meldt niets meer
                g.click("[data-go=all]")
                g.wait_for_timeout(200)
                g.click("#home")
                if status[0] == 500:
                    break
            assert gemeld == ([wat] if wat else []), (tijd, gemeld)
            gemeld.clear()
        b.close()
    return fouten


def bijwerken(url, taal):
    """Een nieuwe versie laadt vanzelf, met echte service worker en browsercache, maar nooit tijdens een oefening, een open venster of het kiezen van een bestand."""
    fouten = []
    nu = int(re.search(r"toldi-v(\d+)", (PUB / "sw.js").read_text())[1])
    with tempfile.TemporaryDirectory() as m:
        kopie = pathlib.Path(m) / "public"
        shutil.copytree(PUB, kopie)

        def versie(n, paginas=("sw.js", "index.html")):
            for f in paginas:
                (kopie / f).write_text((PUB / f).read_text().replace(f"toldi-v{nu}'", f"toldi-v{n}'").replace(f"?v={nu}\"", f"?v={n}\""))

        class Pages(Stil):  # zoals GitHub Pages: de browser mag alles tien minuten bewaren
            def end_headers(self):
                self.send_header("Cache-Control", "max-age=600")
                super().end_headers()
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Pages, directory=str(kopie)))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        with sync_playwright() as p:
            b = p.chromium.launch()
            c = venster(b, locale=taal)
            # weg() en terug(minuten): de app verdwijnt naar de achtergrond en komt na zoveel minuten terug
            c.add_init_script("""let uit=false,bij=0;const nu=Date.now.bind(Date);Date.now=()=>nu()+bij;Object.defineProperty(document,'hidden',{get:()=>uit});
window.ga=(x,min=0)=>{uit=x;bij+=min*6e4;document.dispatchEvent(new Event('visibilitychange'))};window.weg=()=>ga(true);window.terug=m=>ga(false,m)""")
            g = c.new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.goto(f"http://127.0.0.1:{srv.server_address[1]}/")
            g.evaluate("localStorage.toldi1=JSON.stringify({...JSON.parse(localStorage.toldi1),level:1,pl:2,w:{'ház':[2,1]}})")
            g.evaluate("navigator.serviceWorker.ready.then(()=>{})")
            g.reload()
            laadt = []
            g.on("load", lambda: laadt.append(1))
            draait = lambda: int(g.evaluate("document.querySelector('script[src]').src.split('?v=')[1]"))

            def keer(minuten):
                g.evaluate("weg()")
                g.evaluate("m=>terug(m)", minuten)

            def nog(n):  # niets herladen
                g.wait_for_timeout(500)
                assert draait() == n and not laadt, (draait(), n, laadt)

            def nieuw(n):
                g.wait_for_function("n=>document.querySelector('script[src]')?.src.endsWith('?v='+n)&&document.querySelector('#app')?.children.length", arg=n)
                g.wait_for_timeout(300)
                assert len(laadt) == 1 and lees(g)["w"]["ház"] == [2, 1], laadt
                laadt.clear()
            keer(2)
            nog(nu)  # geen nieuwe versie
            versie(nu + 1)
            keer(2)
            nieuw(nu + 1)  # op het beginscherm meteen
            # tijdens een oefening niet, ook niet na lang; daarna op het beginscherm wel
            versie(nu + 2)
            g.click("[data-go=all]")
            keer(60)
            nog(nu + 1)
            g.click("#home")
            nieuw(nu + 2)
            # een open venster wacht tot het dicht is
            versie(nu + 3)
            g.click("[data-go=words]")
            keer(60)
            nog(nu + 2)
            g.click("#dlg [data-go=close]")
            nieuw(nu + 3)
            # op een ander scherm pas na meer dan vijf minuten weg, en niet terwijl iemand een bestand kiest
            versie(nu + 4)
            g.click("#cog")
            keer(2)
            nog(nu + 3)
            with g.expect_file_chooser():
                g.click("#app [data-go=inn]")
            keer(10)
            nog(nu + 3)
            g.evaluate("document.querySelector('#file').dispatchEvent(new Event('cancel'))")
            keer(10)
            nieuw(nu + 4)
            # de pagina zelf staat nog niet online: wachten; en zonder internet gebeurt er niets
            versie(nu + 5, ["sw.js"])
            keer(2)
            nog(nu + 4)
            c.set_offline(True)
            keer(2)
            nog(nu + 4)
            versie(nu + 5)
            c.set_offline(False)  # terug online is al genoeg, maar niet binnen de minuut
            keer(2)
            nieuw(nu + 5)
            b.close()
        srv.shutdown()
    return fouten


def weergave(url, taal):
    """Licht of donker: volgt het toestel tot er gekozen is, geldt meteen, blijft na een herlading en gaat mee in het bestand naar een nieuw toestel."""
    licht, donker = "rgb(255, 255, 255)", "rgb(18, 32, 26)"
    i, fouten = TALEN.index(taal), []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for toestel in ("light", "dark"):
            g = venster(b, viewport={"width": 320, "height": 640}, locale=taal, color_scheme=toestel, service_workers="block").new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.goto(url)
            beeld = lambda: g.evaluate("[getComputedStyle(document.body).backgroundColor,[...document.querySelectorAll('meta[name=theme-color]')].find(m=>matchMedia(m.media).matches).content]")
            kleuren = {"light": [licht, "#fff"], "dark": [donker, "#12201a"]}
            g.evaluate("l=>localStorage.toldi1=JSON.stringify({...JSON.parse(localStorage.toldi1),lang:l,level:2})", taal)
            g.reload()
            assert beeld() == kleuren[toestel]  # nog niets gekozen
            g.click("#cog")
            vak = g.locator("[data-set=kleur]")
            assert vak.input_value() == "" and vak.locator("option").all_inner_texts()[1:] == [["Licht", "Donker"], ["Clair", "Sombre"], ["Light", "Dark"], ["Hell", "Dunkel"], ["Светлое", "Тёмное"], ["Svetao", "Taman"], ["Светао", "Таман"]][i]
            for keuze in ("light", "dark"):
                vak.select_option(keuze)
                assert beeld() == kleuren[keuze] and g.is_visible("[data-set=kleur]")
                g.reload()
                assert beeld() == kleuren[keuze] and lees(g)["kleur"] == keuze
                g.click("#cog")
                assert vak.input_value() == keuze
            assert g.evaluate("document.documentElement.scrollWidth") <= 320
            vak.select_option("")
            assert beeld() == kleuren[toestel]
            g.reload()
            assert beeld() == kleuren[toestel]
        # g volgt een donker toestel: een bestand neemt de keuze mee naar een nieuw toestel, maar niet naar een toestel met eigen instellingen
        bestand = {"toldi": 1, "level": 2, "lang": taal, "kleur": "light", "w": {}, "g": {}, "p": {}}
        g.click("#cog")
        laad(g, bestand)
        assert beeld() == kleuren["dark"]
        for keuze, verwacht in (("roze", "dark"), ("light", "light")):
            g.evaluate("localStorage.toldi1='{\"tour\":1}'")
            g.reload()
            laad(g, {**bestand, "kleur": keuze})
            assert beeld() == kleuren[verwacht]
        b.close()
    return fouten


def main():
    nummers = re.findall(r"toldi-v(\d+)", (PUB / "sw.js").read_text()) + re.findall(r"\.js\?v=(\d+)", (PUB / "index.html").read_text())
    assert len(nummers) == 9 and len(set(nummers)) == 1, f"nummer in sw.js en index.html verschilt: {nummers}"
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Stil, directory=str(PUB)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    fouten = []
    pool = concurrent.futures.ProcessPoolExecutor(4, multiprocessing.get_context("spawn"))
    taken = [(f.__name__, taal, pool.submit(f, url, taal)) for f in (grammatica, uitspraak, ook_juist, statistiek, nieuwjaar, feestdagen, poll, weergave) for taal in TALEN] + [(f.__name__, "nl", pool.submit(f, url, "nl")) for f in (herhaling, spelers, bijwerken)]
    with sync_playwright() as p:
        b = p.chromium.launch()
        for taal in TALEN:
            g = venster(b, viewport={"width": 375, "height": 700}, locale=taal).new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.on("request", lambda r: None if r.url.startswith(url) else fouten.append("extern: " + r.url))
            g.goto(url)
            assert g.input_value("#lang") == taal
            # de browser mag de Hongaarse woorden niet automatisch vertalen
            assert g.evaluate("document.documentElement.translate===false&&document.documentElement.classList.contains('notranslate')&&document.querySelector('meta[name=google]').content==='notranslate'")
            themes = g.evaluate("THEMES")
            woorden = [w for t in themes for w in t["words"]]
            aantal = len(woorden)
            assert aantal >= 661 and len({w[0] for w in woorden}) == aantal
            i = TALEN.index(taal)
            zinnen = g.evaluate("SENTENCES")
            assert set(zinnen) == {w[0] for w in woorden}, "elk woord heeft precies één voorbeeldzin"
            assert len({z[0] for z in zinnen.values()}) == aantal
            for hu, z in zinnen.items():
                assert len(z) == 7 and all(z) and re.search(r"\[.+?\]", z[0]) and not re.search(r"[\[\]<>&]", "".join(z[1:])), hu
            assert len({in_taal(w[1:], i).lower() for w in woorden}) == aantal, "dubbele vertaling " + taal
            vorm = {w[0]: w[7] for w in woorden if w[7]}
            # elk werkwoord heeft zijn woordenboekvorm, en niets anders
            werkw = g.evaluate("VERBS")
            assert set(werkw) == {w[0] for w in woorden if w[0].endswith("ni")} - GEEN_WERKWOORD, "verbs.js klopt niet met data.js"
            assert all(v and v not in werkw for v in werkw.values())
            # extra.js en de uitgangen: alleen bij bestaande woorden, en in elke taal
            toon, _ = getoond(g, i)
            extra, regit, verwant = g.evaluate("[TOON,REGIT,VERWANT]")
            assert (set(extra) | set(regit) | set(verwant)) <= set(zinnen)
            assert all(re.sub(r" \(.*\)$", "", k) == v.rstrip("!?") for k, v in extra.items())
            assert len({toon(k) for k in zinnen}) == aantal, "twee kaarten zien er gelijk uit"
            assert all(re.search(r"\bvala", v) for v in regit.values())
            assert all(len(r) in (7, 8) and all(r) and r[0] not in zinnen and (len(r) == 7 or len(r[7]) == 7 and all(r[7]) and "[" in r[7][0]) for r in verwant.values())
            for hu, f in vorm.items():
                assert f[:-3] in (hu, hu[:-1] + "á") and f.endswith(("ban", "ben")), f
            naar = {toon(w[0]): in_taal(w[1:], i) for w in woorden}
            terug = {v: k for k, v in naar.items()}
            plaats = set()
            stand = lambda: json.loads(g.evaluate("localStorage.toldi1"))

            zin = zinnenlijst(g, i)

            def antwoord(goed=True):
                kop, inp = g.inner_text("#card .hu"), g.query_selector("#in")
                opties = [o.get_attribute("data-o") for o in g.query_selector_all(".o")]
                plaats.add(round(g.evaluate("document.querySelector('#go').getBoundingClientRect().bottom")))
                assert g.evaluate("document.documentElement.scrollWidth") <= 375
                if not opties and not inp:
                    g.click("#go")
                    return
                if "…" in kop:
                    a = zin[kop + "|" + g.inner_text("#card p")]
                elif kop in vorm and (g.query_selector("#card p") is not None):
                    a = vorm[kop]
                elif kop in naar and (naar[kop] in opties):
                    a = naar[kop]
                else:
                    a = terug[kop]
                if inp:
                    g.fill("#in", a if goed else "xx")
                    g.click("#go")
                else:
                    assert len(set(opties)) == len(opties) and a in opties, (kop, opties)
                    g.click(f'[data-o="{a}"]' if goed else f'[data-o="{next(o for o in opties if o != a)}"]')
                assert g.get_attribute("#fb", "class") == ("ok" if goed else "no")
                assert all(o.bounding_box()["height"] == 48 for o in g.query_selector_all(".vt")), "antwoorden verspringen"
                if g.query_selector("#rl p"):  # bij een fout staat het juiste antwoord bij de regel
                    assert g.locator("#rl .right").count() == (not goed) and (goed or a in g.inner_text("#rl .right"))
                plaats.add(round(g.evaluate("document.querySelector('#go').getBoundingClientRect().bottom")))
                g.click("#go")

            g.click("[data-go=test]")
            assert g.locator("[name=ch]").count() == 0  # de test kiest de grammatica
            assert g.locator("[data-set]").count() == 1 and g.is_visible("#lang")
            assert g.evaluate("document.documentElement.scrollWidth") <= 375
            g.click("[data-go=ready]")
            while g.query_selector("#quiz"):
                antwoord()
            assert stand()["level"] == 4 and stand()["off"] == [] and g.inner_text(".big") == "18"
            assert list(stand()["p"].values()) == [18]
            g.click("#home")
            cijfers = lambda: [b.inner_text() for b in g.query_selector_all(".sb b")]
            assert cijfers() == ["18", "18", "1"]
            # instellingen: alles op één pagina en meteen bewaard
            assert not g.is_visible("#lang") and g.locator("#app .th").count() == 1 and "18" in g.inner_text(".day")
            g.click("#cog")
            assert g.locator("[data-set]").count() == 4
            # de niveautest stopt na het eerste blok van zes met minder dan vijf juiste antwoorden
            for blok in (0, 1, 2):
                g.click("[data-go=test]")
                n = 0
                while g.query_selector("#quiz"):  # twee fouten in dit blok
                    antwoord(n < blok * 6 or n >= blok * 6 + 2)
                    n += 1
                assert (stand()["level"], n) == (blok + 1, blok * 6 + 6) and str(n) in g.inner_text(".lead"), (blok, n)
                assert stand()["off"] == list(range([4, 8, 16][blok] + 1, 26))
                g.click("#cog")
            g.select_option("[data-set=level]", "2")
            g.select_option("[data-set=goal]", "10")
            g.uncheck("[name=ch][value='3']")
            ander = "de" if taal == "nl" else "nl"
            g.select_option("[data-set=lang]", ander)
            assert g.evaluate("document.documentElement.lang") == ander and not g.is_checked("[name=ch][value='3']")
            g.select_option("[data-set=lang]", taal)
            assert [stand()[k] for k in ("lang", "level", "goal", "off")] == [taal, 2, 10, [3, *range(9, 26)]]
            assert g.evaluate("document.documentElement.scrollWidth") <= 375
            g.click("[data-go=ready]")
            assert g.locator("#app .day + p").count() == 1  # doel van vandaag gehaald
            # woorden: per groep een lijst in de pop-up
            g.click("[data-go=words]")
            for t in themes:
                rij(g, f't:{t["id"]}')
                assert g.locator("#dlg tr").count() == len(t["words"])
                # de uitgang staat er voluit en kort: találkozik valakivel (vkivel)
                kort = [re.sub(r"\bvala", "v", regit[w[0]]) for w in t["words"] if w[0] in regit]
                assert [x.inner_text() for x in g.query_selector_all("#dlg .ko")] == [f"({x})" for x in kort], t["id"]
                assert g.evaluate("document.querySelector('#dlg').scrollWidth<=document.querySelector('#dlg').clientWidth"), t["id"]
                g.click(".back")
            g.keyboard.press("Escape")
            assert not g.is_visible("#dlg")
            # fout, juist en herhalen: van nul met de begroetingen
            g.evaluate("d=>localStorage.toldi1=JSON.stringify({lang:d,w:{},g:{},p:{},tour:1})", taal)
            g.reload()
            g.click("[data-go=zero]")
            n = 0
            while g.query_selector("#quiz"):
                antwoord(n != 5)
                n += 1
            assert stand()["q"][1] == 8 and sum(stand()["p"].values()) in (7, 8)
            # scorebord: dagen op rij, laatste 7 dagen en beste dagen
            g.click("#home")
            vandaag = int(max(stand()["p"], key=int))
            punten = {vandaag - k: n for k, n in {1: 30, 2: 0, 3: 8, 5: 50, 7: 40, 9: 1, 400: 20}.items()}
            g.evaluate("p=>{const d=JSON.parse(localStorage.toldi1);d.p=p;localStorage.toldi1=JSON.stringify(d)}", {str(k): n for k, n in punten.items()})
            g.reload()
            assert cijfers() == ["0", "88", "3"]
            # punten van voor de teller tellen mee in de stand van vandaag
            g.evaluate("k=>{const d=JSON.parse(localStorage.toldi1);d.p[k]=7;d.q=undefined;d.goal=20;localStorage.toldi1=JSON.stringify(d)}", str(vandaag))
            g.reload()
            assert "7" in g.inner_text(".day small")
            g.evaluate("k=>{const d=JSON.parse(localStorage.toldi1);delete d.p[k];localStorage.toldi1=JSON.stringify(d)}", str(vandaag))
            g.reload()
            g.click("[data-go=board]")
            assert cijfers() == ["0", "88", "3"]
            assert [c.inner_text() for c in g.query_selector_all(".rule .n")] == ["50", "40", "30", "20", "8", "149"]
            assert g.evaluate("document.documentElement.scrollWidth") <= 375
            # zonder accenten: bijna juist
            g.click("#home")
            # alleen woorden met een accent zijn aan herhaling toe
            g.evaluate("""d=>{const v=Object.fromEntries(THEMES.flatMap(t=>t.words).map(w=>[w[0],[2,/[áéíóöőúüű]/.test(w[0])?0:1e9]]));localStorage.toldi1=JSON.stringify({lang:d,level:'b',ch:1,w:v,g:{}})}""", taal)
            g.reload()
            assert cijfers() == ["0", "0", "0"]  # voortgang van voor het scorebord
            g.click("[data-go=board]")
            assert not g.query_selector(".rule")
            g.click("[data-go=home]")
            g.click("[data-go=all]")
            while "…" in g.inner_text("#card .hu") or not g.query_selector("#in"):  # tot een woord dat je zelf schrijft
                g.click("#go")
                g.click("#go")
            a = terug[g.inner_text("#card .hu")]
            plat = "".join(c for c in unicodedata.normalize("NFD", a) if not unicodedata.combining(c))
            g.fill("#in", plat)
            g.click("#go")
            assert g.get_attribute("#fb", "class") == "ok"
            assert len(plaats) == 1, f"knop verspringt: {plaats}"
        # eerste keer: de eerste taal van het toestel die Toldi kent, anders Engels; een gekozen taal blijft
        for talen, taal in [(["en-US", "nl"], "en"), (["it", "de-AT", "nl"], "de"), (["fr-BE", "nl-BE"], "fr"), (["nl-BE", "en"], "nl"), (["hu", "it"], "en"), (["ru-RU", "en"], "ru"), (["sr-RS", "en"], "sr-Cyrl"), (["sr-Latn-RS", "en"], "sr-Latn"), (["sr"], "sr-Cyrl"), (["hr", "sr-Cyrl-RS"], "sr-Cyrl")]:
            c = venster(b, service_workers="block")
            c.add_init_script(f"Object.defineProperty(navigator,'languages',{{get:()=>{talen}}})")
            g = c.new_page()
            g.goto(url)
            assert g.input_value("#lang") == g.evaluate("document.documentElement.lang") == taal, talen
            g.select_option("#lang", "fr")
            g.reload()
            assert g.input_value("#lang") == "fr"
            c.close()
        # nieuwe woorden: zeven dagen aangegeven bij hun thema, tot ze geoefend zijn
        for i, taal in enumerate(TALEN):
            g = venster(b, viewport={"width": 320, "height": 640}, locale=taal, service_workers="block").new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            laatste = datetime.date.fromisoformat(max(w[8] for w in woorden if len(w) > 8))
            g.clock.set_fixed_time(datetime.datetime.combine(laatste, datetime.time(12)))
            g.goto(url)
            g.evaluate("l=>localStorage.toldi1=JSON.stringify({lang:l,level:'a',w:{},g:{}})", taal)
            g.reload()
            nieuw = {t["id"]: [w[0] for w in t["words"] if len(w) > 8 and (laatste - datetime.date.fromisoformat(w[8])).days < 7] for t in themes}
            g.click("[data-go=words]")
            for th, hu in nieuw.items():
                merk = g.locator(f'[data-go="t:{th}"] em')
                assert merk.count() == bool(hu) and (not hu or str(len(hu)) in merk.inner_text()), th
            assert g.evaluate("document.documentElement.scrollWidth") <= 320
            th = next(t for t, hu in nieuw.items() if hu)
            g.click("[data-go=close]")
            g.click("[data-go=all]")
            while g.query_selector("#card p") and g.query_selector(".o"):  # grammatica overslaan: een zin, of een vorm op -ban of -ben
                g.click("#go")
                g.click("#go")
            assert g.inner_text("#card .hu") in g.evaluate("l=>l.map(h=>TOON[h]||h)", sum(nieuw.values(), []))  # nieuwe woorden komen eerst
            g.click("#home")
            g.evaluate("l=>{const d=JSON.parse(localStorage.toldi1);l.forEach(h=>d.w[h]=[1,0]);localStorage.toldi1=JSON.stringify(d)}", nieuw[th])
            g.reload()
            g.click("[data-go=words]")
            assert g.locator(f'[data-go="t:{th}"] em').count() == 0
            g.clock.set_fixed_time(datetime.datetime.combine(laatste + datetime.timedelta(7), datetime.time(12)))
            g.reload()
            g.click("[data-go=words]")
            assert g.locator("#dlg .th").count() == len(themes) and g.locator(".th em").count() == 0
        # nieuwe woorden met een vorm op -ban of -ben verdringen de andere grammatica niet
        g = venster(b, locale="nl", service_workers="block").new_page()
        g.clock.set_fixed_time(datetime.datetime.combine(laatste, datetime.time(12)))
        g.goto(url)
        zinnen = 0
        for _ in range(4):
            g.evaluate("localStorage.toldi1=JSON.stringify({lang:'nl',level:'a',ch:16,w:Object.fromEntries(THEMES[0].words.map(w=>[w[0],[1,0]])),g:{}})")
            g.reload()
            g.click("[data-go=all]")
            while g.query_selector("#quiz"):
                zinnen += "…" in g.inner_text("#card .hu")
                g.click("#go")
                if g.query_selector("#fb.no"):
                    g.click("#go")
        assert zinnen >= 20, f"te weinig andere grammatica: {zinnen}"
        # weet ik niet: bij elke vraag, toont het antwoord en telt als fout, ook als het juiste antwoord al getypt is
        for i, (taal, idk, hint) in enumerate(zip(TALEN, ["Weet ik niet", "Je ne sais pas", "Don’t know", "Weiß ich nicht", "Не знаю", "Ne znam", "Не знам"], ["Hint", "Indice", "Hint", "Tipp", "Подсказка", "Pomoć", "Помоћ"])):
            g = venster(b, viewport={"width": 320, "height": 568}, locale=taal, service_workers="block").new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.goto(url)
            # alle woorden en drie vormen op -ban of -ben zijn aan herhaling toe: zo komen kiezen en schrijven altijd allebei voor
            g.evaluate("""l=>{const w=THEMES.flatMap(t=>t.words),o=x=>Object.fromEntries(x.map(w=>[w[0],[2,0]]));
                localStorage.toldi1=JSON.stringify({lang:l,level:'b',ch:16,tour:1,w:o(w),g:o(w.filter(w=>w[7]).slice(0,3))})}""", taal)
            g.reload()
            g.click("[data-go=all]")
            toon, _ = getoond(g, i)
            soorten, terug = set(), {in_taal(w[1:], i): toon(w[0]) for t in g.evaluate("THEMES") for w in t["words"]}
            onder = lambda: round(g.evaluate("(scrollTo(0,0),document.querySelector('#go').getBoundingClientRect().bottom)"))
            while g.query_selector("#quiz"):
                typen = g.query_selector("#in") is not None
                knop = "#idk" if typen else "#go"
                assert g.inner_text(knop) == idk and g.inner_text("#hint") == hint and g.evaluate("document.documentElement.scrollWidth") <= 320
                plek = onder()
                if typen and g.inner_text("#card .hu") in terug:
                    g.fill("#in", terug[g.inner_text("#card .hu")])
                g.click(knop)
                assert g.get_attribute("#fb", "class") == "no" and g.locator("#hint, #idk, #tip").count() == 0
                assert g.locator("#rl .right, #fb b").count() and onder() == plek
                soorten.add((typen, g.query_selector("#rl .right") is not None))  # kiezen of schrijven, woord of grammatica
                g.click("#go")
            st = json.loads(g.evaluate("localStorage.toldi1"))
            assert len(soorten) == 4, soorten
            assert g.inner_text(".big") == "0" and not sum(st.get("p", {}).values())
            assert sum(x[0] == 1 for x in [*st["w"].values(), *st["g"].values()]) == 10, "weet ik niet telt als fout"
            # hint: helpt, verklapt niets, en daarna antwoord je zelf nog; juist geeft het punt, maar het woord of de zin schuift niet op.
            # eerst gewone woorden, dan woorden van twee letters: daar kan bij het schrijven geen hint, en is de knop grijs
            ruw = g.evaluate("fetch('grammar.js').then(r=>r.text()).then(x=>new Function(x+';return CHAPTERS')())")
            delen = [(re.split(r"[\[\]]", z[0]), z[1].replace("!", ""), in_taal(z[2:], i)) for c in ruw for o in c["topics"] for z in o["items"]]
            goed = {f"{voor}…{na}" + (f" ({hulp})" if hulp else "") + f"|{uit}": keuze.split("|")[0] for (voor, keuze, na), hulp, uit in delen}
            vormen = {f"{w[0]}|{in_taal(w[1:], i)}": w[7] for t in g.evaluate("THEMES") for w in t["words"] if w[7]}
            heen, soorten = {w: v for v, w in terug.items()}, set()
            for kort in (False, True, False):
                zonder = 0  # hoeveel woorden geen hint hadden; een nieuwe zin begint op 1
                g.evaluate("""([l,kort])=>{const w=THEMES.flatMap(t=>t.words),o=x=>Object.fromEntries(x.map(w=>[w[0],[2,0]]));
                    localStorage.toldi1=JSON.stringify({lang:l,level:3,off:[],tour:1,nw:1,w:o(w.filter(w=>!kort||w[0].length<3)),g:o(w.filter(w=>w[7]).slice(0,3))})}""", [taal, kort])
                g.reload()
                g.click("[data-go=all]")
                while g.query_selector("#quiz"):
                    kop, uitleg, plek = g.evaluate("document.querySelector('#card .hu').textContent"), g.query_selector("#card p"), onder()
                    sleutel = f"{kop}|{uitleg.text_content()}" if uitleg else ""
                    opties, typen = [o.get_attribute("data-o") for o in g.query_selector_all(".o")], g.query_selector("#in") is not None
                    a = goed.get(sleutel) or vormen.get(sleutel) or (heen[kop] if kop in heen and heen[kop] in opties else terug[kop])
                    grijs = g.is_disabled("#hint")
                    if not uitleg:
                        assert grijs == (typen and len(re.findall(r"\w", a)) < 3), a
                    if not grijs:
                        assert g.inner_text("#tip") == ""
                        g.click("#hint")
                        tip, weg = g.inner_text("#tip"), [o.get_attribute("data-o") for o in g.query_selector_all(".o.weg:disabled")]
                        assert g.evaluate("document.querySelector('#tip').getBoundingClientRect().bottom<=document.querySelector('#dock').getBoundingClientRect().top+1"), ("hint achter de knoppen", tip)
                        assert tip and g.is_disabled("#hint") and g.inner_text("#fb") == "" and onder() == plek, a
                        assert a not in weg and len(opties) - len(weg) != 1 and g.evaluate("document.documentElement.scrollWidth") <= 320
                        woorden_tip = re.findall(r"\w+", tip.lower())
                        if typen and sleutel not in vormen:
                            assert len(a) < 2 or a.lower() not in woorden_tip, (a, tip)
                        if not uitleg:
                            assert len(weg) == (0 if typen else 2) and (not typen or f" {a[0]} _" in tip), (a, tip)
                    soorten.add((typen, bool(uitleg), grijs))
                    zonder += grijs and sleutel not in goed
                    if typen:
                        g.fill("#in", a)
                        g.click("#go")
                    else:
                        g.click(f'.o[data-o="{a}"]')
                    assert g.get_attribute("#fb", "class") == "ok" and g.locator("#hint, #idk, #tip, .weg").count() == 0 and onder() == plek, a
                    g.click("#go")
                st = json.loads(g.evaluate("localStorage.toldi1"))
                assert g.inner_text(".big") == "10" and sum(st["p"].values()) == 10 and list(st["st"].values())[0][4] == 0
                assert sum(x[0] == 3 for x in [*st["w"].values(), *st["g"].values()]) == zonder, "alleen zonder hint schuift een woord op"
            assert {(True, False, False), (True, False, True), (False, False, False), (True, True, False), (False, True, False)} <= soorten, soorten
            # in de niveautest is er geen hint
            g.evaluate("localStorage.toldi1=JSON.stringify({...JSON.parse(localStorage.toldi1),level:3})")
            g.reload()
            g.click("#cog")
            g.click("[data-go=test]")
            assert g.is_disabled("#hint") and g.inner_text("#go") == idk
        # rondleiding: vanzelf bij de eerste start, daarna alleen nog via de instellingen
        for breedte, hoogte in ((320, 568), (375, 700), (1280, 800), (740, 360)):
            for i, taal in enumerate(TALEN):
                g = venster(b, True, viewport={"width": breedte, "height": hoogte}, locale=taal, service_workers="block", reduced_motion="reduce").new_page()
                g.on("pageerror", lambda e: fouten.append(str(e)))
                g.goto(url)

                def loop(doelen):
                    knop = set()
                    for n, doel in enumerate(doelen, 1):
                        assert g.inner_text("#tn") == f"{n} / {len(doelen)}"
                        knop.add(round(g.evaluate("document.querySelector('#tnext').getBoundingClientRect().bottom")))
                        assert g.evaluate("(()=>{const k=document.querySelector('#tcard');return k.scrollHeight<=k.clientHeight&&k.scrollWidth<=k.clientWidth&&document.documentElement.scrollWidth<=innerWidth})()"), (taal, breedte, n)
                        if doel:  # het onderdeel is uitgelicht en staat niet achter de kaart
                            a, s = (g.locator(x).first.bounding_box() for x in (doel, "#spot"))
                            assert s["y"] <= a["y"] and s["y"] + s["height"] >= a["y"] + a["height"] and s["x"] <= a["x"] and s["x"] + s["width"] >= a["x"] + a["width"] - 1, (doel, a, s)
                            assert a["y"] >= 0 and (hoogte < 500 or a["y"] + a["height"] <= g.locator("#tcard").bounding_box()["y"]), (taal, breedte, doel)
                        g.click("#tnext")
                    assert len(knop) == 1, f"knop verspringt: {knop}"
                    g.wait_for_function("!document.querySelector('#tour').open&&JSON.parse(localStorage.toldi1).tour===1")

                thuis = ["", "[data-go=all]", ".day", ".sb", "#lists", "#cog"]
                ander = "de" if taal == "nl" else "nl"
                g.select_option("#tl select", ander)
                assert g.evaluate("document.documentElement.lang") == ander and g.inner_text("#tcard h2") == {"nl": "Welkom bij Toldi", "de": "Willkommen bei Toldi"}[ander]
                g.select_option("#tl select", taal)
                g.click("#tnext")
                g.click("#tprev")
                loop(thuis + ["#app .acts"])
                assert g.is_visible("[data-go=test]") and g.is_visible("#lang") and not g.is_visible("#cog")
                g.reload()
                assert not g.is_visible("#tour")
                g.click("[data-go=zero]")
                g.click("#home")
                voor = g.evaluate("localStorage.toldi1")
                g.click("#cog")
                g.click("[data-go=tour]")
                loop(thuis)
                assert g.evaluate("localStorage.toldi1") == voor and g.is_visible("[data-go=all]")
        for weg in ("toets", "knop"):  # overslaan geldt als gezien
            g = venster(b, True, locale="nl", service_workers="block").new_page()
            g.goto(url)
            g.keyboard.press("Escape") if weg == "toets" else g.click("#tskip")
            g.wait_for_function("localStorage.toldi1&&JSON.parse(localStorage.toldi1).tour===1")
            g.reload()
            assert not g.is_visible("#tour") and g.is_visible("[data-go=zero]")
        # wie al oefende voor er een rondleiding was, krijgt ze niet vanzelf
        g.evaluate("localStorage.toldi1=JSON.stringify({lang:'nl',level:'a',w:{},g:{},p:{}})")
        g.reload()
        assert not g.is_visible("#tour")
        # wat er nieuw is: één keer, alleen voor wie Toldi al gebruikte, en pas als de woorden van 31 december er zijn
        data = (PUB / "data.js").read_text()
        laatst = max(re.findall(r"'(20\d\d-\d\d-\d\d)'", data))
        erbij = data if laatst >= "2026-12-31" else data.replace(laatst, "2026-12-31")
        ervoor = re.sub(r"'20\d\d-\d\d-\d\d'", "'2026-12-30'", data)

        def metwoorden(c, js):
            c.unroute("**/data.js*")
            c.route("**/data.js*", lambda r: r.fulfill(body=js, content_type="text/javascript"))

        for i, taal in enumerate(TALEN):
            c = venster(b, nieuws=True, viewport={"width": 320, "height": 568}, locale=taal, service_workers="block")
            metwoorden(c, erbij)
            g = c.new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.goto(url)
            assert not g.is_visible("#dlg")  # nieuw toestel
            g.click("[data-go=zero]")
            g.reload()
            assert not g.is_visible("#dlg")
            for knop in ("nwGo", "close"):
                g.evaluate("l=>localStorage.toldi1=JSON.stringify({lang:l,level:'b',w:{'ház':[2,1]},g:{},p:{}})", taal)
                g.reload()
                tekst = g.inner_text("#dlg")
                assert all(x in tekst for x in ("9", "25", "4", "olvasnom kell", ["Halfgevorderd", "Intermédiaire", "Intermediate", "Mittelstufe", "Средний", "Srednji", "Средњи"][i])), tekst
                assert g.locator("#dlg li").count() == 10 and g.evaluate("document.querySelector('#dlg').scrollTop") == 0
                assert g.evaluate("(x=>x.scrollWidth<=x.clientWidth)(document.querySelector('#dlg'))")
                g.click(f"#dlg [data-go={knop}]")
                assert not g.is_visible("#dlg") and g.is_visible("[data-set=level]") == (knop == "nwGo")
                g.reload()
                assert not g.is_visible("#dlg") and json.loads(g.evaluate("localStorage.toldi1"))["w"] == {"ház": [2, 1]}
            # wie een vorig bericht al zag, krijgt één keer alleen wat daarna kwam, en pas bij de volgende start de Facebookgroep
            hint = [("Hint", "Weet ik niet"), ("Indice", "Je ne sais pas"), ("Hint", "Don’t know"), ("Tipp", "Weiß ich nicht"), ("Подсказка", "Не знаю"), ("Pomoć", "Ne znam"), ("Помоћ", "Не знам")][i]
            assert all(x in tekst for x in hint), tekst
            c = venster(b, nieuws=True, groep=True, viewport={"width": 320, "height": 568}, locale=taal, service_workers="block")
            metwoorden(c, ervoor)
            g = c.new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.goto(url)
            zet = lambda nw, fb: (g.evaluate("([l,nw,fb])=>localStorage.toldi1=JSON.stringify({lang:l,level:2,tour:1,nw,fb,w:{'ház':[2,1]},g:{},p:{}})", [taal, nw, fb]), g.reload())
            zet(1, 1)  # nog niet alles staat online: het bericht wacht
            assert not g.is_visible("#dlg") and lees(g)["nw"] == 1
            metwoorden(c, erbij)
            nieuw = [("Russisch en Servisch", "vertaling"), ("Russe et serbe", "traduction"), ("Russian and Serbian", "translation"), ("Russisch und Serbisch", "Übersetzung"), ("Русский и сербский", "перевода"), ("Ruski i srpski", "prevoda"), ("Руски и српски", "превода")][i]
            ook = ['kérdezni', 'kérni'] if taal in ('nl', 'fr', 'en') else ['krumpli', 'burgonya']
            for nw, punten in ((5, 1), (4, 2), (3, 3), (2, 6), (1, 8)):
                zet(nw, 0)
                tekst = g.inner_text("#dlg")
                assert "Toldi" in tekst and all((x in tekst) == (nw < 4) for x in ook) and all((x in tekst) == (nw < 3) for x in nieuw) and (nw > 2 or re.search(r"\b\d+\b", tekst)) and all((x in tekst) == (nw == 1) for x in hint) and "olvasnom kell" not in tekst, tekst
                assert g.locator("#dlg li").count() == punten and g.locator("#dlg .acts button").count() == 1
                assert g.evaluate("(x=>x.scrollWidth<=x.clientWidth)(document.querySelector('#dlg'))"), taal
                g.click("#dlg [data-go=close]")
                g.reload()
                assert g.query_selector("#dlg a") and not g.query_selector("#dlg li")
                g.click("#dlg [data-go=close]")
                g.reload()
                assert not g.is_visible("#dlg") and lees(g)["w"] == {"ház": [2, 1]}
            c.close()
        # Facebookgroep: één keer per toestel, na de rondleiding of een start na het nieuws, en altijd bij de instellingen
        adres = "https://www.facebook.com/groups/999171486406224"
        for i, taal in enumerate(TALEN):
            c = venster(b, True, groep=True, viewport={"width": 320, "height": 568}, locale=taal, service_workers="block")
            metwoorden(c, erbij)
            c.route("https://www.facebook.com/**", lambda r: r.fulfill(body="ok"))
            g = c.new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.goto(url)
            assert g.is_visible("#tour") and not g.is_visible("#dlg")
            g.click("#tskip")
            g.wait_for_selector("#dlg[open]")
            assert ["Facebookgroep", "Groupe Facebook", "Facebook group", "Facebook-Gruppe", "Группа Toldi в Facebook", "Facebook grupa Toldi", "Facebook група Toldi"][i] in g.inner_text("#dlg h2")
            assert g.evaluate("(x=>x.scrollWidth<=x.clientWidth&&x.scrollHeight<=x.clientHeight)(document.querySelector('#dlg'))"), taal
            with c.expect_page() as nieuw:
                g.click("#dlg a")
            assert nieuw.value.url == adres
            assert not g.is_visible("#dlg") and g.is_visible("[data-go=test]")
            g.reload()
            assert not g.is_visible("#dlg") and not g.is_visible("#tour")
            # wie Toldi al gebruikt: eerst het nieuws, bij de volgende start de groep, daarna niets meer
            g.evaluate("l=>localStorage.toldi1=JSON.stringify({lang:l,level:2,tour:1,w:{'ház':[2,1]},g:{},p:{}})", taal)
            g.reload()
            assert "olvasnom kell" in g.inner_text("#dlg")
            g.click("#dlg [data-go=close]")
            g.reload()
            assert g.get_attribute("#dlg a", "href") == adres
            g.click("#dlg [data-go=close]")
            g.reload()
            assert not g.is_visible("#dlg") and lees(g)["w"] == {"ház": [2, 1]}
            g.click("#cog")
            assert g.get_attribute("#app a", "href") == adres and g.evaluate("document.documentElement.scrollWidth") <= 320
        # voortgang meenemen: bewaren in een bestand en op een ander toestel laden
        dag = datetime.date.today().toordinal() - datetime.date(1970, 1, 1).toordinal()
        oud = {"level": "b", "goal": 30, "off": [3, 5], "tour": 1, "tel": {"web": 1, "a": [1, 1, 1, 1, 0]}, "q": [dag, 14],
               "w": {"ház": [5, dag + 16], "kert": [1, dag], "víz": [2, dag + 1]}, "g": {"szoba": [3, dag + 2]}, "p": {str(dag): 9, str(dag - 1): 4}}
        for i, taal in enumerate(TALEN):
            g = venster(b, viewport={"width": 320, "height": 640}, locale=taal, service_workers="block").new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.goto(url)
            g.evaluate("d=>localStorage.toldi1=JSON.stringify(d)", {"lang": taal, **oud})
            g.reload()
            g.click("#cog")
            assert g.evaluate("document.documentElement.scrollWidth") <= 320
            with g.expect_download() as dl:
                g.click("[data-go=out]")
            assert re.fullmatch(r"toldi-\d{4}-\d\d-\d\d\.txt", dl.value.suggested_filename)
            bestand = pathlib.Path(dl.value.path()).read_bytes()
            assert json.loads(bestand)["toldi"] == 1 and "tel" not in json.loads(bestand)
            # nieuw toestel, ingesteld in een andere taal: alles komt mee, ook de instellingen
            n = venster(b, viewport={"width": 320, "height": 640}, locale="de" if taal == "nl" else "nl", service_workers="block").new_page()
            n.on("pageerror", lambda e: fouten.append(str(e)))
            n.goto(url)
            for fout in (b"", b"geen json", b"[]", b"null", {"w": {}, "g": {}, "p": {}}, {"toldi": 1, "w": [], "g": {}, "p": {}}):
                voor = n.evaluate("localStorage.toldi1")
                laad(n, fout)
                assert n.evaluate("localStorage.toldi1") == voor and n.is_visible("[data-go=test]"), fout
            tekst = laad(n, bestand)
            assert "4" in tekst and "13" in tekst and ["geladen", "chargée", "loaded", "geladen", "загружен", "učitan", "учитан"][i] in tekst, tekst
            # oud onderdeel 3 is over andere verdeeld en blijft aan, oud onderdeel 5 is grotendeels het nieuwe 5
            verwacht = {"lang": taal, "level": 3, "off": [5, *range(17, 26)], **{k: oud[k] for k in ("goal", "w", "g", "p", "q")}}
            assert {k: lees(n)[k] for k in verwacht} == verwacht
            assert [x.inner_text() for x in n.query_selector_all(".sb b")] == ["9", "13", "2"]
            # een bestand van voor de vier niveaus geeft hetzelfde
            n.evaluate("localStorage.toldi1='{\"tour\":1}'")
            n.reload()
            laad(n, {"toldi": 1, "lang": taal, **{k: v for k, v in oud.items() if k != "tel"}})
            assert {k: lees(n)[k] for k in verwacht} == verwacht
        # toestel dat al in gebruik is: samenvoegen, eigen instellingen blijven, twee keer laden maakt niets uit
        n.evaluate("d=>localStorage.toldi1=JSON.stringify(d)", {"lang": "en", "level": "a", "goal": 10, "off": [], "tour": 1, "tel": {"app": 1}, "q": [dag, 20],
                   "w": {"ház": [1, dag - 3], "kert": [4, dag + 1], "víz": [1, dag], "só": [1, dag]}, "g": {}, "p": {str(dag): 12, str(dag - 2): 3}})
        n.reload()
        n.click("#cog")
        for _ in range(2):
            laad(n, bestand)
            st = lees(n)
            assert st["w"] == {"ház": [5, dag + 16], "kert": [1, dag], "víz": [1, dag], "só": [1, dag]}, st["w"]
            assert st["p"] == {str(dag): 12, str(dag - 1): 4, str(dag - 2): 3} and st["q"] == [dag, 20] and st["g"] == oud["g"]
            assert [st[k] for k in ("lang", "level", "goal", "off", "tel")] == ["en", 2, 10, list(range(17, 26)), {"app": 1}]
        # de dag van de laatste keer (derde getal) beslist ook tegenover oude voortgang zonder; een pauze van 60 dagen blijft
        laad(n, {"toldi": 1, "w": {"kert": [5, dag + 60, dag], "só": [5, dag + 58, dag - 2]}, "g": {}, "p": {}})
        assert lees(n)["w"] == {**st["w"], "kert": [5, dag + 60, dag]}  # só is op dit toestel later geoefend
        laad(n, {"toldi": 1, "w": {"kert": [5, dag + 61, dag + 1]}, "g": {}, "p": {}})
        assert lees(n)["w"] == {**st["w"], "kert": [5, dag + 61, dag + 1]}
        st = lees(n)
        # onzin binnen een geldig bestand wordt overgeslagen
        laad(n, {"toldi": 1, "level": "x", "w": {"<b>": [9, 1], "a": "x", "e": ["length", 1], "b": [2, 1e9], "f": [2, dag, "x"], "h": [5, dag + 62], "c": [1.5, 3], "víz": None}, "g": {"d": [0, 1]}, "p": {"x": 3, "1": "9", "99999": 5}, "q": 3, "off": "x"})
        assert lees(n) == st
        # telefoon: het deelvenster; bij annuleren gebeurt er niets, bij een andere fout toch een download
        for ua, vingers, *_ in (SYSTEMEN["iphone"], SYSTEMEN["android"]):
            c = venster(b, locale="nl", user_agent=ua, service_workers="block")
            c.add_init_script("""window.gedeeld=[];window.weigert='';navigator.canShare=x=>x.files.every(f=>/\\.txt$/.test(f.name));navigator.share=async x=>{gedeeld.push(await x.files[0].text());if(weigert)throw new DOMException('',weigert)}""")
            g = c.new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            gedownload = []
            g.on("download", lambda d: gedownload.append(d))
            g.goto(url)
            g.evaluate("d=>localStorage.toldi1=JSON.stringify(d)", {"lang": "nl", **oud})
            g.reload()
            g.click("#cog")
            for weigert in ("", "AbortError"):
                g.evaluate("x=>{weigert=x}", weigert)
                g.click("[data-go=out]")
                g.wait_for_timeout(200)
            assert not gedownload and json.loads(g.evaluate("gedeeld[0]"))["w"] == oud["w"]
            g.evaluate("weigert='NotAllowedError'")
            with g.expect_download():
                g.click("[data-go=out]")
            c.close()
        # installeren als app: uitleg volgens het systeem
        for ua, vingers, stappen, woord in SYSTEMEN.values():
            for i, taal in enumerate(TALEN):
                c = venster(b, viewport={"width": 320, "height": 640}, locale=taal, user_agent=ua, service_workers="block")
                c.add_init_script(f"Object.defineProperty(navigator,'maxTouchPoints',{{get:()=>{vingers}}});addEventListener('beforeinstallprompt',e=>{{if(e.isTrusted)e.stopImmediatePropagation()}})")
                g = c.new_page()
                g.on("pageerror", lambda e: fouten.append(str(e)))
                g.goto(url)
                g.click("[data-go=install]")
                assert g.locator("#dlg li").count() == stappen and woord[i] in g.inner_text("#dlg"), (ua, taal)
                assert g.evaluate("document.querySelector('#dlg').scrollWidth<=document.querySelector('#dlg').clientWidth")
                g.click("[data-go=close]")
                assert not g.is_visible("#dlg")
                c.close()
        # de browser biedt installeren zelf aan; in de geïnstalleerde app is de knop weg
        g = venster(b, locale="nl").new_page()
        g.on("pageerror", lambda e: fouten.append(str(e)))
        g.goto(url)
        g.click("[data-go=install]")
        g.evaluate("()=>{const e=new Event('beforeinstallprompt');e.prompt=()=>{window.gevraagd=1};dispatchEvent(e)}")
        assert g.locator("#dlg li").count() == 0
        g.click("[data-go=prompt]")
        assert g.evaluate("window.gevraagd") == 1 and not g.is_visible("#dlg")
        g.click("[data-go=install]")
        g.mouse.click(5, 5)
        assert not g.is_visible("#dlg")
        g.evaluate("dispatchEvent(new Event('appinstalled'))")
        assert g.locator(".inst").count() == 0
        g.add_init_script("Object.defineProperty(navigator,'standalone',{get:()=>true})")
        g.reload()
        assert g.locator("[data-go=test]").count() == 1 and g.locator(".inst").count() == 0
        # dagtellers: een toestel telt één keer, een beurt na een half uur pauze opnieuw; een mislukte melding komt terug
        for app in (False, True):
            c = venster(b, locale="nl", service_workers="block")
            c.add_init_script("self.DIENST='https://dienst.test'" + (";Object.defineProperty(navigator,'standalone',{get:()=>true})" if app else ""))
            g, gemeld, status = c.new_page(), [], [500]
            g.on("pageerror", lambda e: fouten.append(str(e)))

            def dienst(r):
                if not r.request.post_data.startswith("speler"):  # zie spelers()
                    gemeld.append(r.request.post_data)
                r.fulfill(status=status[0], headers={"Access-Control-Allow-Origin": "*"})
            c.route("https://dienst.test/tel", dienst)
            soort = "app" if app else "web"
            g.clock.install()
            for status[0] in (500, 204, 204):
                g.goto(url)
                g.wait_for_timeout(300)
            assert gemeld == [soort, soort]
            g.evaluate("localStorage.toldi1=JSON.stringify({...JSON.parse(localStorage.toldi1),level:'a'})")
            g.reload()
            for wacht in ("00:01", "10:00", "31:00"):
                g.clock.fast_forward(wacht)
                g.click("[data-go=all]")
                g.click("#home")
            g.wait_for_timeout(300)
            assert gemeld == [soort, soort, "beurt", "beurt"], gemeld
            # antwoorden: één bericht per oefening; wat niet aankomt, gaat met het volgende mee
            tel = lambda: json.loads(g.evaluate("localStorage.toldi1"))["tel"].get("a")
            g.evaluate("localStorage.toldi1=JSON.stringify({...JSON.parse(localStorage.toldi1),level:'b'})")
            g.reload()
            for status[0], samen in ((500, 1), (204, 2)):
                g.click("[data-go=all]")
                for _ in range(samen):  # telkens 'weet ik niet'
                    g.click("#idk" if g.query_selector("#idk") else "#go")
                    g.click("#go")
                g.click("#home")
                g.wait_for_timeout(300)
                n = 1 if status[0] == 500 else 3
                assert re.fullmatch(rf"antw {n} 0 [0-{n}] 0 {n}", gemeld[-1]), gemeld
                assert bool(tel()) == (status[0] == 500), tel()
            assert len(gemeld) == 6, gemeld
            c.close()
        b.close()
    for naam, taal, taak in taken:
        try:
            fouten += taak.result()
        except Exception as e:  # alle fouten samen, met de taal erbij
            fouten.append(f"{naam} {taal}: {e!r}")
    pool.shutdown()
    srv.shutdown()
    assert not fouten, fouten
    print("Alles in orde")


if __name__ == "__main__":
    main()
