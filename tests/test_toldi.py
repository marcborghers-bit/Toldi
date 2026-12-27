"""Controleert de leerstof en speelt Toldi in een browser, in de vier talen."""
import functools, http.server, json, pathlib, threading, unicodedata
from playwright.sync_api import sync_playwright

PUB = pathlib.Path(__file__).parent.parent / "public"


class Stil(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Stil, directory=str(PUB)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    fouten = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for taal in ["nl", "fr", "en", "de"]:
            g = b.new_context(viewport={"width": 375, "height": 700}, locale=taal).new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            g.on("request", lambda r: None if r.url.startswith(url) else fouten.append("extern: " + r.url))
            g.goto(url)
            assert g.input_value("#lang") == taal
            themes = g.evaluate("THEMES")
            woorden = [w for t in themes for w in t["words"]]
            assert len(woorden) == 661 and len({w[0] for w in woorden}) == 661
            i = ["nl", "fr", "en", "de"].index(taal) + 1
            assert len({w[i] for w in woorden}) == 661, "dubbele vertaling " + taal
            vorm = {w[0]: w[5] for w in woorden if w[5]}
            for hu, f in vorm.items():
                assert f[:-3] in (hu, hu[:-1] + "á") and f.endswith(("ban", "ben")), f
            naar = {w[0]: w[i] for w in woorden}
            terug = {v: k for k, v in naar.items()}
            plaats = set()

            def antwoord(goed=True):
                kop, inp = g.inner_text("#card .hu"), g.query_selector("#in")
                opties = [o.get_attribute("data-o") for o in g.query_selector_all(".o")]
                plaats.add(round(g.evaluate("document.querySelector('#go').getBoundingClientRect().bottom")))
                assert g.evaluate("document.documentElement.scrollWidth") <= 375
                if not opties and not inp:
                    g.click("#go")
                    return
                if "-ban" in opties:
                    a = "-" + vorm[kop][-3:]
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
                plaats.add(round(g.evaluate("document.querySelector('#go').getBoundingClientRect().bottom")))
                g.click("#go")

            g.click("[data-go=test]")
            while g.query_selector("#quiz"):
                antwoord()
            stand = lambda: json.loads(g.evaluate("localStorage.toldi1"))
            assert stand()["level"] == "b" and g.inner_text(".big") == "12"
            assert list(stand()["p"].values()) == [12]
            g.click("#home")
            cijfers = lambda: [b.inner_text() for b in g.query_selector_all(".sb b")]
            assert cijfers() == ["12", "12", "1"]
            g.select_option("#level", "a")
            for go in ["t:groet", "t:eigenschap", "t:plaats"]:
                g.click(f'[data-go="{go}"]')
                n = 0
                while g.query_selector("#quiz"):
                    antwoord(n != 5)
                    n += 1
                g.click("[data-go=home]")
            g.click("[data-go=rule]")
            g.click("[data-go=gram]")
            while g.query_selector("#quiz"):
                antwoord()
            g.click("[data-go=home]")
            g.select_option("#level", "b")
            g.click("[data-go=rule]")
            g.click("[data-go=gram]")
            while g.query_selector("#quiz"):
                antwoord()
            # scorebord: dagen op rij, laatste 7 dagen en beste dagen
            g.click("#home")
            vandaag = int(max(stand()["p"], key=int))
            punten = {vandaag - k: n for k, n in {1: 30, 2: 0, 3: 8, 5: 50, 7: 40, 9: 1, 400: 20}.items()}
            g.evaluate("p=>{const d=JSON.parse(localStorage.toldi1);d.p=p;localStorage.toldi1=JSON.stringify(d)}", {str(k): n for k, n in punten.items()})
            g.reload()
            assert cijfers() == ["0", "88", "3"]
            g.click("[data-go=board]")
            assert cijfers() == ["0", "88", "3"]
            assert [c.inner_text() for c in g.query_selector_all(".rule .n")] == ["50", "40", "30", "20", "8", "149"]
            assert g.evaluate("document.documentElement.scrollWidth") <= 375
            # zonder accenten: bijna juist
            g.click("#home")
            g.evaluate("d=>localStorage.toldi1=JSON.stringify({lang:d,level:'b',w:Object.fromEntries(THEMES[1].words.map(w=>[w[0],[2,0]])),g:{}})", taal)
            g.reload()
            assert cijfers() == ["0", "0", "0"]  # voortgang van voor het scorebord
            g.click("[data-go=board]")
            assert not g.query_selector(".rule")
            g.click("[data-go=home]")
            g.click('[data-go="t:plaats"]')
            a = terug[g.inner_text("#card .hu")]
            plat = "".join(c for c in unicodedata.normalize("NFD", a) if not unicodedata.combining(c))
            g.fill("#in", plat)
            g.click("#go")
            assert g.get_attribute("#fb", "class") == "ok"
            assert len(plaats) == 1, f"knop verspringt: {plaats}"
        b.close()
    srv.shutdown()
    assert not fouten, fouten
    print("Alles in orde")


if __name__ == "__main__":
    main()
