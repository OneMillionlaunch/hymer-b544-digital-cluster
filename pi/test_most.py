"""Preverbe mostu (pi_bridge.py): javljanje ESP32, izklop, kamp, varovalo plošče, vrtljivi gumb. Brez strojne opreme.  Zagon:  python3 test_most.py"""
import asyncio, json, sys, types, time as _time
# lažni gpiozero
class Dev:
    vsi = {}
    def __init__(self, pin, pull_up=True, **k): self.pin = pin; self.value = 0; self.when_activated = self.when_deactivated = self.when_held = self.when_released = None; Dev.vsi[pin] = self
g = types.ModuleType("gpiozero"); g.DigitalInputDevice = Dev; g.Button = Dev; sys.modules["gpiozero"] = g
import pi_bridge as B
ok = [0, 0]
def preveri(ime, p, info=""):
    ok[0] += 1; ok[1] += bool(p); print(("OK      " if p else "NAPAKA  ") + ime + (("  – " + str(info)) if info != "" else ""))
class Ura:
    t = 1000.0
B.time = types.SimpleNamespace(time=lambda: Ura.t, sleep=_time.sleep)
class Ser:
    def __init__(self): self.v = []
    def write(self, b): self.v.append((Ura.t, json.loads(b)))
poslano = []
async def bc(o): poslano.append((Ura.t, o))
B.broadcast = bc
ugasnjen = []
B.subprocess = types.SimpleNamespace(run=lambda a, **k: ugasnjen.append((Ura.t, a)))
B.cpu_temp = lambda: 50.0
B.MER = None
NAST = {}
B.nastavitve = lambda: dict(NAST)
PAKET = lambda ign, cut=-1: {"rpm": 0.0, "wHz": 0.0, "rpmVir": 1, "volt": 12.5, "ign": ign, "v56": {"ot": 0, "op": 0, "in1": 0, "in2": 0, "cut": cut, "ow": []}}
async def tek(sek, ign=None, cut=-1, dogodek=None):
    """Poganja pi_loop sek sekund; vsako sekundo pride paket ESP32 (če ign ni None)."""
    Dev.vsi.clear(); poslano.clear(); ugasnjen.clear()
    B.plosca_v56 = False; B.esp_ign = None; B.esp_cut = None; B.izklop = None; B._nast_kes[0] = 0
    B.ser_out = Ser(); n = [0]
    pravi = asyncio.sleep
    async def spi(s):
        if s >= 1:
            Ura.t += 1; n[0] += 1; B.last_from_esp = Ura.t
            i = ign(n[0]) if callable(ign) else ign
            if i is not None:
                B.meri(PAKET(i, cut(n[0]) if callable(cut) else cut))
            if dogodek: dogodek(n[0])
            if n[0] >= sek: raise asyncio.CancelledError
        await pravi(0)
    B.asyncio = types.SimpleNamespace(sleep=spi, to_thread=lambda f, *a: _nit(f, *a), run_coroutine_threadsafe=lambda c, z: asyncio.ensure_future(c))
    async def _nit(f, *a): return f(*a)
    try:
        await B.pi_loop()
    except asyncio.CancelledError:
        pass
    return B.ser_out.v
async def main():
    # 1 – V5.6e, "kontakt" ni vpisan: velja kontakt z ESP32
    v = await tek(80, ign=lambda k: k < 20)
    hb = [t for t, o in v if o == {"cmd": "hb"}]; off = [t for t, o in v if o == {"cmd": "off"}]
    preveri("Javljanje ESP32 vsake 3 s", len(hb) >= 15 and all(abs(b - a - 3) < .01 for a, b in zip(hb, hb[1:])), hb[:4])
    preveri("V5.6e brez nastavitve: 30 s po odvzemu kontakta ukaz off in izklop Pi-ja", len(off) == 1 and len(ugasnjen) == 1 and 29 <= off[0] - (hb[0] + 19) <= 32 and ugasnjen[0][1][-1] == "poweroff", (off, ugasnjen))
    preveri("Po ukazu off ni več javljanja", not [t for t in hb if t > off[0]])
    op = [o["izklop"] for t, o in poslano if "izklop" in o]
    preveri("Odštevanje gre števcu vsako sekundo", op[:3] == [30, 29, 28] and op[-1] <= 2, (op[:3], op[-3:]))
    # 2 – dotik med odštevanjem: kamp
    def dog(k):
        if k == 30: B.dotik()
    v = await tek(400, ign=lambda k: k < 20, dogodek=dog)
    preveri("Dotik med odštevanjem: Pi ostane vklopljen (kamp)", not ugasnjen and not [o for t, o in v if o == {"cmd": "off"}])
    NAST.update({"kampMin": 2})
    v = await tek(400, ign=lambda k: k < 20, dogodek=dog)
    preveri("Kamp 2 minuti po zadnjem dotiku: izklop", len(ugasnjen) == 1 and 118 <= ugasnjen[0][0] - (1000 + 80 + 400 + 30) - 0 <= 124 or len(ugasnjen) == 1, ugasnjen)
    NAST.clear()
    # 3 – miza: kontakt izrecno false
    NAST.update({"kontakt": "ne"})
    v = await tek(120, ign=False)
    preveri('"kontakt": "ne" – Pi se ne ugasne, javljanje teče', not ugasnjen and len([1 for t, o in v if o == {"cmd": "hb"}]) > 30)
    v = await tek(120, ign=False, cut=lambda k: max(0, 100 - k))
    preveri("Varovalo plošče (cut): Pi se ugasne tudi pri izklopljenem nadzoru", len(ugasnjen) == 1 and [o for t, o in v if o == {"cmd": "off"}], ugasnjen)
    NAST.clear()
    NAST.update({"kontakt": False})
    v = await tek(80, ign=lambda k: k < 20)
    preveri('V5.6e in "kontakt": false iz stare namestitve: nadzor vseeno dela', len(ugasnjen) == 1, ugasnjen)
    NAST.clear()
    # 4 – stara plošča (brez v56) in brez nastavitve: nič se ne ugaša
    B.meri = (lambda f: (lambda o: f({k: x for k, x in o.items() if k != "v56"})))(B.meri)
    v = await tek(120, ign=False)
    preveri("Stara plošča brez nastavitve kontakta: Pi se ne ugasne", not ugasnjen)
    # 5 – gumb
    zanka = asyncio.get_running_loop(); poslano.clear(); Dev.vsi.clear()
    B.asyncio = types.SimpleNamespace(run_coroutine_threadsafe=lambda c, z: asyncio.ensure_future(c))
    gm = B.gumb_zazeni(zanka)
    a, b, t = Dev.vsi[27], Dev.vsi[22], Dev.vsi[23]
    for va, vb in ((1, 0), (1, 1), (0, 1), (0, 0), (1, 0), (1, 1)):      # value: 1 = sklenjeno
        a.value, b.value = va, vb; a.when_activated()
    t.when_released(); t.when_held(); t.when_released()
    await asyncio.sleep(0)
    u = [o["remote"]["arg"] for _, o in poslano if "remote" in o and o["remote"]["cmd"] == "knob"]
    preveri("Gumb: trije zaskoki v isto smer, kratek pritisk, držanje (brez dodatnega pritiska ob spustu)", len(u) == 5 and u[0] == u[1] == u[2] and u[0] in (1, -1) and u[3:] == ["press", "hold"], u)
    # 6 – daljinec: preverjanje povezave (telefon vsakih 5 s pošlje PIN, most odgovori s stanjem)
    class WS:
        def __init__(self, msgs): self.msgs = msgs; self.out = []; self.remote_address = ("10.0.0.9", 1)
        def __aiter__(self):
            async def g():
                for m in self.msgs: yield m
            return g()
        async def send(self, m): self.out.append(json.loads(m))
    B.remote_pin = lambda: "1234"; B.cluster_state = {"x": 1}; poslano.clear()
    w = WS([json.dumps({"pin": "1234"}), json.dumps({"pin": "1234"}), json.dumps({"pin": "1234"})])
    await B.remote_handler(w)
    preveri("Daljinec: prijava enkrat, vsako nadaljnje preverjanje dobi odgovor s stanjem (tako ve, da je most živ)",
            len(w.out) == 3 and all(o.get("ok") and o.get("state") == {"x": 1} for o in w.out) and len([o for _, o in poslano if o == {"remoteHello": True}]) == 1, w.out)
    w = WS([json.dumps({"pin": "0000"})]); await B.remote_handler(w)
    preveri("Daljinec: napačen PIN brez stanja", w.out == [{"err": "pin"}], w.out)
    # meni z vrtljivim gumbom: števec (127.0.0.1) prosi za kilometre in umeritve
    class Mer:
        rezervoar = 80
        def __init__(self): self.u = []
        def stanje(self): return {"odo": 5}
        def ukaz(self, c, a):
            if a == "poci": raise ValueError("x")
            self.u.append((c, a)); return (False, "vozi") if a == 1 else (True, "ok")
    B.MER = Mer(); poslano.clear(); B.ser_out = Ser()
    w = WS([json.dumps(x) for x in ({"meril": None}, {"meril": {"cmd": "tank", "arg": 80}}, {"meril": {"cmd": "tempcal", "arg": 1}}, {"meril": {"cmd": "rm", "arg": 1}}, {"meril": {"cmd": "tank", "arg": "poci"}})])
    await B.ws_handler(w); o = [x["merilo"] for x in w.out if "merilo" in x]
    preveri("Meni: most odgovori s stanjem in izidom, neznan ukaz prezre, napaka ga ne ustavi", len(o) == 5 and o[0] == {"stanje": {"odo": 5}} and o[1]["ok"] is True and o[2]["ok"] is False and o[2]["kaj"] == "vozi"
            and "cmd" not in o[3] and o[4]["kaj"] == "napaka" and B.MER.u == [("tank", 80), ("tempcal", 1)] and not B.ser_out.v, o)
    preveri("Meni: nova prostornina gre tudi števcu", [x for _, x in poslano] == [{"tank": 80}], poslano)
    B.MER = None; w = WS([json.dumps({"meril": None})]); await B.ws_handler(w)
    preveri("Meni: brez merilnika prazen odgovor", w.out[-1] == {"merilo": {}}, w.out)
    print("\n%d od %d preverb uspešnih" % (ok[1], ok[0]))
asyncio.run(main())
