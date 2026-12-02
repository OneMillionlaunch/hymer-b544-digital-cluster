"""HYMER Smart Cockpit V10.2 – avtomatski testi zanesljivosti.
Zagon:  python3 tests/test_reliability.py [pot/do/index.html]
Potrebuje: pip install playwright && playwright install chromium
"""
import asyncio, sys, json, time, pathlib
from playwright.async_api import async_playwright

FILE = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent.parent / 'index.html').resolve()
results = []
def check(name, ok, info=''):
    results.append((name, ok, info)); print(('OK   ' if ok else 'NAPAKA ') + name + (('  – ' + info) if info else ''))

LIVE = "{speed:%s,rpm:%s,temp:.5,fuel:.6,volt:14.1,engine:%s,handbrake:true,lamps:{olje:false,bat:false,temp:false,zavore:false},reverse:false,left:false,right:false,bsL:false,bsR:false}"

async def page(b, q='live&nosmer'):
    pg = await b.new_page(viewport={'width': 1240, 'height': 400})
    errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    await pg.goto(f'file://{FILE}?{q}'); await pg.wait_for_timeout(600)
    return pg, errs

async def feed(pg, ms, speed=0, rpm=0, engine='false', extra=''):
    end = time.time() + ms / 1000
    while time.time() < end:
        await pg.evaluate(f"cluster.set({LIVE % (speed, rpm, engine)});{extra}")
        await pg.wait_for_timeout(100)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-fake-ui-for-media-stream', '--use-fake-device-for-media-stream'])

        # 1. zagonska animacija ne spreminja meritev
        pg, errs = await page(b)
        await pg.evaluate("cluster.set({speed:57,rpm:2.1})")
        await pg.wait_for_timeout(4600)   # sredina pometanja kazalcev
        S = await pg.evaluate("({s:cockpitDbg.S.speed,r:cockpitDbg.S.rpm,d:cockpitDbg.D.speed})")
        check('Zagon ne spremeni izmerjene hitrosti in obratov', S['s'] == 57 and S['r'] == 2.1, json.dumps(S))
        await pg.close()

        # 2. napačni podatki ne sesujejo števca in ne spremenijo stanja
        pg, errs = await page(b)
        await pg.wait_for_timeout(6000)
        await pg.evaluate("cluster.set({speed:80,rpm:2.5,tpms:[4.5,4.5,4.6,4.6]})")
        bad = ["{speed:'abc'}", "{speed:9999}", "{speed:-5}", "{rpm:NaN}", "{tpms:[1,2]}", "{tpms:'x'}", "{lamps:{neobstaja:true}}",
               "{lamps:{olje:'da'}}", "{gps:{lat:500,lon:1}}", "{gps:{lat:46}}", "JSON.parse('{\"__proto__\":{\"x\":1}}')", "{house:{soc:5}}",
               "[1,2,3]", "null", "'niz'", "{engine:1}", "{neznano:1}"]
        for x in bad: await pg.evaluate(f"cluster.set({x})")
        st = await pg.evaluate("({s:cockpitDbg.S.speed,r:cockpitDbg.S.rpm,t:cockpitDbg.S.tpms,rej:cockpitDbg.rejected,p:({}).x})")
        check('Napačni paketi so zavrnjeni', st['s'] == 80 and st['r'] == 2.5 and st['t'] == [4.5, 4.5, 4.6, 4.6] and st['p'] is None and st['rej'] >= len(bad) - 1, json.dumps(st))
        check('Brez napak JavaScripta pri napačnih podatkih', not errs, '; '.join(errs[:2]))
        await pg.close()

        # 3. izpad senzorjev -> opozorilo NI PODATKOV
        pg, errs = await page(b)
        await feed(pg, 1500, 60, 2.2, 'true')
        on1 = await pg.evaluate("getComputedStyle(document.getElementById('v3offline')).display")
        await pg.wait_for_timeout(3000)
        on2 = await pg.evaluate("getComputedStyle(document.getElementById('v3offline')).display")
        check('Izpad senzorjev prikaže opozorilo', on1 == 'none' and on2 == 'flex', f'{on1} -> {on2}')
        await pg.close()

        # 4. kazalec brez prekoračitve
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        mx = 0
        for i in range(30):
            await pg.evaluate("cluster.set({speed:100,rpm:3})"); await pg.wait_for_timeout(60)
            mx = max(mx, await pg.evaluate("cockpitDbg.D.speed"))
        check('Kazalec hitrosti ne prekorači vrednosti', mx <= 100.01, f'največ {mx:.2f} km/h')
        await pg.close()

        # 5. ukazi s telefona med vožnjo
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        await feed(pg, 400, 70, 2.5, 'true')
        await pg.evaluate("cockpitDbg.remoteDo({cmd:'boot',arg:true});cockpitDbg.remoteDo({cmd:'page',arg:'settings'});cockpitDbg.remoteDo({cmd:'page',arg:'park'})")
        r = await pg.evaluate("({b:cockpitDbg.bootT0,st:cockpitDbg.stage})")
        check('Med vožnjo telefon ne more sprožiti zagona, nastavitev ali kampa', r['b'] == 0 and 'park' not in r['st'] and 'v3extra' not in r['st'], r['st'])
        await pg.evaluate("cockpitDbg.remoteDo({cmd:'page',arg:'nav'})"); await pg.wait_for_timeout(300)
        check('Med vožnjo je navigacija dovoljena', 'nav' in await pg.evaluate("cockpitDbg.stage"))
        await feed(pg, 400, 0, 0.8, 'true')
        await pg.evaluate("cockpitDbg.remoteDo({cmd:'page',arg:'service'})"); await pg.wait_for_timeout(300)
        check('Ko vozilo stoji, je servis dovoljen', 'v3extra' in await pg.evaluate("cockpitDbg.stage"))
        await pg.close()

        # 6. varovanje: samo ugasnjen motor, sveži podatki, 10 s mirovanja
        pg, errs = await page(b)
        await pg.evaluate("cockpitDbg.V.sentry=true")
        await feed(pg, 1200, 0, 0.8, 'true')
        a1 = await pg.evaluate("document.getElementById('sentryI').classList.contains('on')")
        await feed(pg, 800, 0, 0, 'false', "cockpitDbg.stillSince=Date.now()-11000")
        a2 = await pg.evaluate("document.getElementById('sentryI').classList.contains('on')")
        await pg.wait_for_timeout(2600)
        a3 = await pg.evaluate("document.getElementById('sentryI').classList.contains('on')")
        check('Varovanje se ne vklopi pri prižganem motorju', not a1)
        check('Varovanje se vklopi pri ugasnjenem motorju po 10 s', a2)
        check('Varovanje se izklopi, ko ni svežih podatkov', not a3)
        await pg.close()

        # 7. samodejne kamere upoštevajo nastavitev
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        await pg.evaluate("cockpitDbg.V.auto=false")
        await feed(pg, 800, 0, 0.8, 'true', "cluster.set({reverse:true})")
        c1 = 'cam' in await pg.evaluate("cockpitDbg.stage")
        await pg.evaluate("cockpitDbg.V.auto=true")
        await feed(pg, 800, 0, 0.8, 'true', "cluster.set({left:true})")
        c2 = await pg.evaluate("cockpitDbg.V.view")
        await feed(pg, 800, 0, 0.8, 'true', "cluster.set({left:true,reverse:true})")
        c3 = await pg.evaluate("cockpitDbg.V.view")
        check('Izklopljen samodejni prikaz kamer ne odpre kamere', not c1)
        check('Pogled preklopi iz bočne v vzvratno kamero', c2 == 'LEVO' and c3 == 'ZADAJ', f'{c2} -> {c3}')
        await pg.close()

        # 8. izguba kamere
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        await feed(pg, 300, 0, 0.8, 'true')
        await pg.evaluate("cockpitDbg.camOpen(true)"); await pg.wait_for_timeout(800)
        await pg.evaluate("cockpitDbg.V.stream&&cockpitDbg.V.stream.getVideoTracks()[0].stop();cockpitDbg.V.stream&&cockpitDbg.V.stream.getVideoTracks()[0].dispatchEvent(new Event('ended'))")
        await feed(pg, 1600, 0, 0.8, 'true')
        h = await pg.evaluate("cockpitDbg.hist().slice(0,5).join(' | ')")
        rec = await pg.evaluate("!!cockpitDbg.V.stream&&cockpitDbg.V.stream.getVideoTracks()[0].readyState==='live'")
        check('Izguba video signala je zaznana in zapisana', 'Izguba video signala' in h, h[:120])
        check('Kamera se po izgubi sama znova poveže', rec)
        await pg.close()

        # 9. motorna opozorila
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        await feed(pg, 600, 60, 2.5, 'true', "cluster.set({egt:780,oilPressure:.6})")
        t = await pg.evaluate("document.getElementById('v3alert').textContent")
        check('Opozorilo za EGT in tlak olja glede na obrate', 'EGT' in t and 'TLAK OLJA' in t, t[:120])
        await pg.close()

        # 10. zagon v živem načinu med vožnjo ne prikaže umetne hitrosti
        pg, errs = await page(b)
        mx = 0
        for i in range(55):
            await pg.evaluate(f"cluster.set({LIVE % (60, 2.2, 'true')})"); await pg.wait_for_timeout(100)
            mx = max(mx, await pg.evaluate("cockpitDbg.D.speed"))
        check('Zagonska animacija med vožnjo ne prikaže umetne hitrosti', mx <= 60.01, f'največ {mx:.1f} km/h')
        await pg.close()

        # 11. enotna blokada: lokalne tipke med vožnjo
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        await feed(pg, 400, 70, 2.5, 'true')
        before = await pg.evaluate("document.body.className+'|'+cockpitDbg.stage")
        for key in ['g', 's', 'p', 'k', 'j', 'd', 'a']:
            await pg.keyboard.press(key); await pg.wait_for_timeout(120)
        await feed(pg, 300, 70, 2.5, 'true')
        st = await pg.evaluate("cockpitDbg.stage")
        check('Med vožnjo lokalne tipke ne odprejo nastavitev, servisa, kampa, teme', 'v3extra' not in st and 'park' not in st and 'th-original' in st and not await pg.evaluate("cockpitDbg.demo"), st)
        await pg.keyboard.press('n'); await feed(pg, 300, 70, 2.5, 'true')
        check('Med vožnjo tipka N (navigacija) deluje', 'nav' in await pg.evaluate("cockpitDbg.stage"))
        await pg.close()

        # 12. delni paket lučk ne osveži ostalih lučk
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        await pg.evaluate("cluster.set({lamps:{olje:true,temp:true}})")
        await pg.wait_for_timeout(2300)
        for i in range(8):
            await pg.evaluate("cluster.set({speed:0,rpm:.8,engine:true,lamps:{bat:false}})"); await pg.wait_for_timeout(100)
        r = await pg.evaluate("({o:cockpitDbg.lampOn('olje'),t:cockpitDbg.lampOn('temp'),off:getComputedStyle(document.getElementById('v3offline')).display})")
        check('Delni paket lučk ne podaljša veljavnosti drugih lučk', not r['o'] and not r['t'] and r['off'] == 'flex', json.dumps(r))
        await pg.close()

        # 13. mrtvi kot s starimi podatki
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        for i in range(6):
            await pg.evaluate("cluster.set({speed:50,rpm:2,engine:true,bsL:true})"); await pg.wait_for_timeout(100)
        a = await pg.evaluate("document.getElementById('bsLr').classList.contains('on')")
        for i in range(25):
            await pg.evaluate("cluster.set({speed:50,rpm:2,engine:true})"); await pg.wait_for_timeout(100)
        b2 = await pg.evaluate("document.getElementById('bsLr').classList.contains('on')")
        check('Mrtvi kot ugasne, ko podatek senzorja zastari', a is True and b2 is False, f'svež {a} -> star {b2}')
        await pg.close()

        # 14. parkirni senzor rearDistance
        pg, errs = await page(b)
        ok1 = await pg.evaluate("cluster.set({rearDistance:42})")
        ok2 = await pg.evaluate("cluster.set({rearDistance:-3})")
        ok3 = await pg.evaluate("cluster.set({rearDistance:'blizu'})")
        check('Podatek rearDistance je sprejet in preverjen', ok1 and not ok2 and not ok3 and await pg.evaluate("cockpitDbg.S.rearDistance") == 42)
        await pg.close()

        # 15. najvišji tlak turba se ponastavi ob zagonu motorja
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        await feed(pg, 400, 80, 3, 'true', "cluster.set({boost:1.3})")
        await feed(pg, 400, 0, 0, 'false')
        await feed(pg, 400, 0, .8, 'true', "cluster.set({boost:.2})")
        await pg.keyboard.press('s'); await pg.wait_for_timeout(500)
        t = await pg.evaluate("(document.getElementById('diag_boostMax')||{}).textContent||''")
        check('Največji tlak turba se ob novem zagonu motorja ponastavi', '0,2' in t, t)
        await pg.close()

        # 16. varovanje brez ročne zavore
        pg, errs = await page(b)
        await pg.evaluate("cockpitDbg.V.sentry=true")
        await feed(pg, 800, 0, 0, 'false', "cluster.set({handbrake:false});cockpitDbg.stillSince=Date.now()-11000")
        check('Varovanje se brez ročne zavore ne vklopi', not await pg.evaluate("document.getElementById('sentryI').classList.contains('on')"))
        await pg.close()

        # 17. napaka v modulu ne ustavi števca
        pg, errs = await page(b)
        await pg.wait_for_timeout(6200)
        await pg.evaluate("cockpitDbg.guard('test',()=>{throw new Error('umetna napaka')})")
        await feed(pg, 600, 90, 3, 'true')
        d = await pg.evaluate("cockpitDbg.D.speed")
        check('Napaka v modulu ne ustavi kazalcev', d > 50, f'{d:.0f} km/h')
        await pg.close()

        # 18./19. samodejna posodobitev: med vožnjo nikoli, parkiran po 30 s
        async def ota_page(speed):
            pg = await b.new_page(viewport={'width': 1240, 'height': 400})
            async def h(route):
                u = route.request.url
                if u.endswith('/cluster/ver'): await route.fulfill(status=200, content_type='application/json', body='{"ver":"99.0"}')
                else: await route.abort()
            await pg.route('https://gentle-salad-1efe.prekont.workers.dev/**', h)
            await pg.goto(f'file://{FILE}?ws=127.0.0.1:9&live'); await pg.wait_for_timeout(500)
            await pg.evaluate("sessionStorage.clear()")
            await feed(pg, 400, speed, 2 if speed else 0, 'true' if speed else 'false')
            await pg.evaluate("cockpitDbg.verCheck()"); await pg.wait_for_timeout(300)
            if not speed: await pg.evaluate("cockpitDbg.stillSince=Date.now()-31000")
            await feed(pg, 200, speed, 2 if speed else 0, 'true' if speed else 'false')
            await pg.evaluate("cockpitDbg.otaTick()")
            await feed(pg, 2200, speed, 2 if speed else 0, 'true' if speed else 'false')
            r = await pg.evaluate("sessionStorage.getItem('ota')")
            await pg.close(); return r
        check('Posodobitev se med vožnjo ne namesti', await ota_page(70) is None)
        check('Posodobitev se namesti, ko avtodom stoji 30 s', '99.0' in (await ota_page(0) or ''))

        await b.close()
    bad = [r for r in results if not r[1]]
    print(f'\n{len(results) - len(bad)}/{len(results)} testov uspešnih')
    sys.exit(1 if bad else 0)

asyncio.run(main())
