"""Controleert de leerstof en speelt Toldi in een browser, in de vier talen."""
import datetime, functools, http.server, json, pathlib, threading, unicodedata
from playwright.sync_api import sync_playwright

# systeem: (user agent, aantal vingers, aantal stappen, een woord uit de uitleg per taal)
SYSTEMEN = {
    "iphone": ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1", 5, 3, ["Zet op beginscherm", "Sur l’écran d’accueil", "Add to Home Screen", "Zum Home-Bildschirm"]),
    "ipad": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15", 5, 3, ["Zet op beginscherm", "Sur l’écran d’accueil", "Add to Home Screen", "Zum Home-Bildschirm"]),
    "android": ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36", 5, 3, ["startscherm", "écran d’accueil", "Home screen", "Startbildschirm"]),
    "mac": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Safari/605.1.15", 0, 3, ["Dock"] * 4),
    "windows": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0", 0, 3, ["adresbalk", "barre d’adresse", "address bar", "Adressleiste"]),
    "firefox-windows": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:146.0) Gecko/20100101 Firefox/146.0", 0, 2, ["143"] * 4),
    "firefox-linux": ("Mozilla/5.0 (X11; Linux x86_64; rv:146.0) Gecko/20100101 Firefox/146.0", 0, 0, ["Chrome"] * 4),
}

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
            aantal = len(woorden)
            assert aantal >= 661 and len({w[0] for w in woorden}) == aantal
            i = ["nl", "fr", "en", "de"].index(taal) + 1
            assert len({w[i] for w in woorden}) == aantal, "dubbele vertaling " + taal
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
        # nieuwe woorden: zeven dagen aangegeven bij hun thema, tot ze geoefend zijn
        for i, taal in enumerate(["nl", "fr", "en", "de"]):
            g = b.new_context(viewport={"width": 320, "height": 640}, locale=taal, service_workers="block").new_page()
            g.on("pageerror", lambda e: fouten.append(str(e)))
            laatste = datetime.date.fromisoformat(max(w[6] for w in woorden if len(w) > 6))
            g.clock.set_fixed_time(datetime.datetime.combine(laatste, datetime.time(12)))
            g.goto(url)
            g.evaluate("l=>localStorage.toldi1=JSON.stringify({lang:l,level:'a',w:{},g:{}})", taal)
            g.reload()
            nieuw = {t["id"]: [w[0] for w in t["words"] if len(w) > 6 and (laatste - datetime.date.fromisoformat(w[6])).days < 7] for t in themes}
            for th, hu in nieuw.items():
                merk = g.locator(f'[data-go="t:{th}"] em')
                assert merk.count() == bool(hu) and (not hu or str(len(hu)) in merk.inner_text()), th
            assert g.evaluate("document.documentElement.scrollWidth") <= 320
            th = next(t for t, hu in nieuw.items() if hu)
            g.click(f'[data-go="t:{th}"]')
            assert g.inner_text("#card .hu") in nieuw[th]  # nieuwe woorden komen eerst
            g.click("[data-go=home]")
            g.evaluate("l=>{const d=JSON.parse(localStorage.toldi1);l.forEach(h=>d.w[h]=[1,0]);localStorage.toldi1=JSON.stringify(d)}", nieuw[th])
            g.reload()
            assert g.locator(f'[data-go="t:{th}"] em').count() == 0
            g.clock.set_fixed_time(datetime.datetime.combine(laatste + datetime.timedelta(7), datetime.time(12)))
            g.reload()
            assert g.locator(".th em").count() == 0
        # installeren als app: uitleg volgens het systeem
        for ua, vingers, stappen, woord in SYSTEMEN.values():
            for i, taal in enumerate(["nl", "fr", "en", "de"]):
                c = b.new_context(viewport={"width": 320, "height": 640}, locale=taal, user_agent=ua, service_workers="block")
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
        g = b.new_context(locale="nl").new_page()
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
        b.close()
    srv.shutdown()
    assert not fouten, fouten
    print("Alles in orde")


if __name__ == "__main__":
    main()
