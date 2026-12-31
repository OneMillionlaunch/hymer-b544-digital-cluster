#!/usr/bin/env python3
"""Hymer Smart Cockpit – most med ESP32 in števcem na Raspberry Pi 5.

* ESP32 je priklopljen ŽIČNO (USB kabel = serijska povezava, 115200 baud).
  Vsaka vrstica je en JSON paket, npr.:  {"speed":62.5,"rpm":2.3,"engine":true}
* Most pakete preveri in jih prek WebSocket (ws://localhost:8765) pošlje števcu.
* Ukaze s števca (samo ventilatorja: {"cmd":"fan","n":1|2,"mode":"auto"|"on"|"off"}) preveri
  in jih pošlje ESP32 – vse ostalo zavrže.
* Doda podatke o Pi-ju: temperatura procesorja (piTemp) in stanje kontakta (ign).
* Ob odvzemu kontakta počaka 30 s in Pi varno ugasne; dotik vrtljivega gumba ali ukaz z daljinca vmes pomeni
  »ostajam« (kamp, privzeto 20 minut po zadnjem dotiku). Plošči V5.6e se javlja ({"cmd":"hb"}) in ji pred izklopom
  pošlje {"cmd":"off"}, da ta 30 s pozneje spusti napajanje. Pretvorbe za V5.6e in zadnjo enoto: dodatki.py.
* Vrtljivi gumb plošče 1DIN (GPIO 27/22/23) pošilja števcu ukaze knob.
* Lokalni daljinec: telefon v istem omrežju odpre http://<pi>:8080 (daljinec.html) in prek
  ws://<pi>:8766 pošilja ukaze števcu (tema, pogled, desni pas, radio ...). Zaščiten s PIN-om
  iz nastavitve.json ("pin"); ukazi gredo samo do števca, nikoli do ESP32.
* Če ESP32 izgine, se most sam znova poveže; če se most sesuje, ga systemd zažene znova.

Namestitev:  sudo apt install python3-serial python3-websockets python3-gpiozero
"""
import asyncio, glob, json, os, random, re, signal, socket, subprocess, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

SERIAL_GLOB = ["/dev/ttyUSB*", "/dev/ttyACM*"]
try:                     # plošča V5.6e: ESP32 je na nožicah 8/10 letvice. Na Pi 5 je to /dev/ttyAMA0 (config.txt: dtparam=uart0=on).
    if "Pi 5" in open("/proc/device-tree/model").read():      # na starejših Pi-jih je ttyAMA0 Bluetooth – tam ga ne odpiramo
        SERIAL_GLOB.append("/dev/ttyAMA0")
except OSError:
    pass
BAUD = 115200
WS_PORT = 8765
IGN_GPIO = 17            # vhod s kontakta prek optospojnika (V1: »Pi 11 / GND«); optospojnik vleče na maso = kontakt vklopljen
SHUTDOWN_DELAY = 30      # s brez kontakta, preden se Pi ugasne
MAX_LINE = 4096
REMOTE_HTTP = 8080      # stran daljinca za telefon
REMOTE_WS = 8766        # ukazi s telefona
HERE = os.path.dirname(os.path.abspath(__file__))
NAST = os.path.join(HERE, "nastavitve.json")

try:                     # meritve: kilometri, umeritve, GPS (merilnik.py v isti mapi)
    import merilnik
    MER = merilnik.Merilnik(HERE)
except Exception as e:   # brez modula most dela kot prej – podatke samo posreduje
    merilnik, MER = None, None
    print("Modul merilnik ni na voljo – kilometri in umeritve so izklopljeni:", e, flush=True)

try:                     # pretvorbe za ploščo V5.6e in zadnjo enoto, vrtljivi gumb, izklop (dodatki.py v isti mapi)
    import dodatki
except Exception as e:
    dodatki = None
    print("Modul dodatki ni na voljo – plošča V5.6e, zadnja enota in vrtljivi gumb so izklopljeni:", e, flush=True)

try:                     # Bluetooth tipala (Victron, Mopeka) in nalaganje programa na ESP32 s Pi-ja
    import ble_senzorji
except Exception as e:
    ble_senzorji = None
    print("Modul ble_senzorji ni na voljo:", e, flush=True)
try:
    import esp_nalaganje
except Exception as e:
    esp_nalaganje = None
    print("Modul esp_nalaganje ni na voljo:", e, flush=True)

try:                     # stražar slike: ustavi aplikacijo, če kazalci obstanejo (strazar.py)
    import strazar
except Exception as e:
    strazar = None
    print("Modul strazar ni na voljo:", e, flush=True)

clients = set()
zasedena = set()        # serijska vrata, ki jih trenutno uporablja nalaganje programa na ESP32
zadnja_voznja = time.time()   # kdaj je avtodom nazadnje vozil (hitrost > 2 km/h)
kontakt_zdaj = None     # zadnje znano stanje kontakta (True/False/None)
MOJE_DATOTEKE = ("pi_bridge.py", "ble_senzorji.py", "esp_nalaganje.py", "dodatki.py", "merilnik.py", "glas.py", "pi_ble.py", "strazar.py")
plosca_v56 = False      # ESP32 se je predstavil kot plošča V5.6e (v paketu je polje "v56")
esp_ign = None          # zadnje stanje kontakta, kot ga vidi ESP32 (True/False), in kdaj
esp_ign_t = 0.0
esp_cut = None          # ESP32 napoveduje izklop napajanja čez toliko sekund
slika = None            # stanje slike na zaslonu: 1 riše, 2 se zaganja, 0 je ni, None ne vemo (strazar.py)
ugasa = False           # Pi se že ugaša ali znova zaganja
izklop = None           # dodatki.Izklop, ko je nadzor kontakta vklopljen
ser_out = None          # odprta serijska povezava za ukaze proti ESP32
last_from_esp = 0.0


def cpu_temp():
    try:
        return int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000
    except OSError:
        return None


def throttled():
    try:
        out = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=2).stdout
        return int(out.strip().split("=")[1], 16) != 0
    except Exception:
        return None


async def broadcast(obj):
    if not clients:
        return
    msg = json.dumps(obj, separators=(",", ":"))
    dead = []
    for ws in clients:
        try:
            await ws.send(msg)
        except Exception:
            dead.append(ws)
    for ws in dead:
        clients.discard(ws)


def valid_cmd(obj):
    """Dovoljen je samo ukaz za ventilator – nič drugega ne gre do ESP32."""
    return (isinstance(obj, dict) and set(obj) == {"cmd", "n", "mode"} and obj["cmd"] == "fan"
            and obj["n"] in (1, 2) and obj["mode"] in ("auto", "on", "off"))


remotes = set()         # telefoni z daljincem
cluster_state = None    # zadnje stanje, ki ga je poslal števec


def nastavitve():
    try:
        with open(NAST) as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


_nast_kes = [0.0, {}]


def nast_kes():
    """Nastavitve za pretvorbe: datoteko prebere največ enkrat na 5 s (paketi prihajajo desetkrat na sekundo)."""
    if time.time() - _nast_kes[0] > 5:
        _nast_kes[0], _nast_kes[1] = time.time(), nastavitve()
    return _nast_kes[1]


async def poslji_esp(obj):
    """Ukaz mostu za ESP32 (javljanje, izklop). Vrne True, če je šel na žico."""
    if ser_out is None:
        return False
    try:
        await asyncio.to_thread(ser_out.write, (json.dumps(obj, separators=(",", ":")) + "\n").encode())
        return True
    except Exception as e:
        print("Ukaza ni bilo mogoče poslati:", e, flush=True)
        return False


def remote_pin():
    """PIN za daljinec; če ga še ni, ga ustvari in shrani v nastavitve.json."""
    d = nastavitve()
    pin = str(d.get("pin", ""))
    if not re.fullmatch(r"\d{4,8}", pin):
        pin = "%04d" % random.SystemRandom().randrange(10000)
        d["pin"] = pin
        try:
            with open(NAST, "w") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
        except OSError as e:
            print("PIN-a ni bilo mogoče shraniti:", e, flush=True)
    return pin


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


def remote_info():
    ip = lan_ip()
    return {"pin": remote_pin(), "url": "" if ip.startswith("127.") else "%s:%d" % (ip, REMOTE_HTTP),
            "host": "%s.local:%d" % (socket.gethostname(), REMOTE_HTTP)}


async def ws_handler(ws, *_):
    global cluster_state
    clients.add(ws)
    try:
        await ws.send(json.dumps({"remoteInfo": remote_info()}))
    except Exception:
        pass
    try:
        async for msg in ws:
            if not isinstance(msg, str) or len(msg) > 16384:
                continue
            try:
                obj = json.loads(msg)
            except ValueError:
                continue
            if isinstance(obj, dict) and set(obj) == {"state"} and isinstance(obj["state"], dict):
                cluster_state = obj["state"]
                await send_remotes({"state": cluster_state})
                continue
            if isinstance(obj, dict) and set(obj) == {"meril"}:       # meni z vrtljivim gumbom: kilometri in umeritve (None = samo stanje)
                u, odg = obj["meril"], {}
                if MER and isinstance(u, dict) and u.get("cmd") in merilnik.UKAZI:
                    try:
                        ok_, kaj = MER.ukaz(u["cmd"], u.get("arg"))
                    except Exception as e:
                        ok_, kaj = False, "napaka"
                        print("Merilnik (meni):", e, flush=True)
                    print("Meni, ukaz meritev:", u["cmd"], "->", kaj, flush=True)
                    odg = {"cmd": u["cmd"], "ok": bool(ok_), "kaj": kaj}
                    if ok_:
                        await send_remotes({"meril": MER.stanje()})
                        if u["cmd"] == "tank":
                            await broadcast({"tank": MER.rezervoar or 0})
                if MER:
                    odg["stanje"] = MER.stanje()
                await ws.send(json.dumps({"merilo": odg}))
                continue
            if valid_cmd(obj) and ser_out is not None:
                line = (json.dumps(obj, separators=(",", ":")) + "\n").encode()
                try:
                    await asyncio.to_thread(ser_out.write, line)
                    print("Ukaz ESP32:", line.decode().strip(), flush=True)
                except Exception as e:
                    print("Ukaza ni bilo mogoče poslati:", e, flush=True)
    finally:
        clients.discard(ws)


def nmea(line):
    """Iz stavka NMEA ...RMC vrne {"lat","lon","spd"[,"hdg"]} ali None (ni fiksa, napacna vsota)."""
    try:
        s = line.decode("ascii", "ignore")
        body, _, cs = s[1:].partition("*")
        if cs:
            x = 0
            for ch in body:
                x ^= ord(ch)
            if "%02X" % x != cs[:2].upper():
                return None
        f = body.split(",")
        if f[0][2:] != "RMC" or len(f) < 9 or f[2] != "A":
            return None
        def deg(v, h, n):
            r = float(v[:n]) + float(v[n:]) / 60
            return -r if h in ("S", "W") else r
        g = {"lat": round(deg(f[3], f[4], 2), 6), "lon": round(deg(f[5], f[6], 3), 6)}
        spd = float(f[7]) * 1.852 if f[7] else 0.0
        g["spd"] = round(min(max(spd, 0.0), 300.0), 1)
        if f[8] and spd > 3:
            g["hdg"] = round(float(f[8]) % 360, 1)
        return g
    except (ValueError, IndexError):
        return None


async def port_reader(port):
    """Bere ena serijska vrata. Po vsebini sam ugotovi, ali je na njih ESP32 (JSON) ali GPS (NMEA)."""
    global last_from_esp, ser_out
    import serial
    mine = None
    try:
        with serial.Serial(port, BAUD, timeout=0.2) as ser:
            mine = ser
            kind = None
            buf = b""
            while True:
                chunk = await asyncio.to_thread(ser.read, 512)
                if not chunk:
                    await asyncio.sleep(0)
                    continue
                buf += chunk
                if len(buf) > MAX_LINE * 4:
                    buf = b""          # smeti na liniji - zavrzi
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    line = line.strip()
                    if not line or len(line) > MAX_LINE:
                        continue
                    if line[:1] == b"$":
                        if kind != "gps":
                            kind = "gps"
                            print("GPS povezan na", port, flush=True)
                        g = nmea(line)
                        if g:
                            if MER:
                                try:
                                    MER.gps(g)
                                except Exception as e:
                                    print("Merilnik (GPS):", e, flush=True)
                            await broadcast({"gps": g})
                        continue
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        continue       # pokvarjen paket - stevec ima se svojo preverbo
                    if isinstance(obj, dict):
                        if kind != "esp":
                            kind = "esp"
                            print("ESP32 povezan na", port, flush=True)
                        ser_out = ser
                        last_from_esp = time.time()
                        await broadcast(meri(obj))
    except Exception as e:
        print("Povezava prekinjena:", port, e, flush=True)
    finally:
        if mine is not None and ser_out is mine:
            ser_out = None


def meri(obj):
    """Paket ESP32 popravi z umeritvami in mu doda kilometre."""
    global plosca_v56, esp_ign, esp_ign_t, esp_cut, zadnja_voznja
    sp = obj.get("speed")
    if isinstance(sp, (int, float)) and not isinstance(sp, bool) and sp > 2:
        zadnja_voznja = time.time()
    if isinstance(obj.get("v56"), dict):
        plosca_v56 = True
        c = obj["v56"].get("cut")
        esp_cut = c if isinstance(c, int) and not isinstance(c, bool) and c >= 0 else None
        if isinstance(obj.get("ign"), bool):
            esp_ign, esp_ign_t = obj["ign"], time.time()
    if dodatki:
        try:
            obj = dodatki.pretvori(obj, nast_kes())
        except Exception as e:
            print("Dodatki (pretvorba):", e, flush=True)
    if not MER:
        return obj
    try:
        obj = MER.esp(obj)
        if "odo" in obj and not MER.odo_vnesen:
            obj["odoUnset"] = True
    except Exception as e:
        print("Merilnik (ESP32):", e, flush=True)
    return obj


async def meril_loop():
    """V načinu samo GPS pošilja števcu hitrost in kilometre; skrbi za redni zapis stanja."""
    n = 0
    while MER:
        try:
            p = MER.tik()
            if p:
                if not MER.odo_vnesen:
                    p["odoUnset"] = True
                await broadcast(p)
            n += 1
            if n % 25 == 1:                   # vsakih 5 s: prostornina rezervoarja za izračun dosega (0 = ni vpisana)
                await broadcast({"tank": MER.rezervoar or 0})
        except Exception as e:
            print("Merilnik:", e, flush=True)
        await asyncio.sleep(0.2)


async def serial_loop():
    """Odpre vsa serijska vrata (ESP32 in GPS hkrati); ob izpadu kabla se znova poveze."""
    tasks = {}
    while True:
        for p in list(tasks):                     # vrata, ki jih potrebuje nalaganje programa, sprostimo
            if p in zasedena and not tasks[p].done():
                tasks[p].cancel()
        if zasedena:
            await asyncio.sleep(0.5)
            continue
        ports = sorted(p for g in SERIAL_GLOB for p in glob.glob(g))
        for p in ports:
            if p not in tasks or tasks[p].done():
                tasks[p] = asyncio.create_task(port_reader(p))
        for p in [p for p, t in tasks.items() if t.done() and p not in ports]:
            del tasks[p]
        await asyncio.sleep(2)


def kontakt_nacin():
    """Kako most nadzira kontakt (nastavitve.json, "kontakt"):
      true   – vhod GPIO 17 (optični sklopnik na plošči)
      "ne"   – nadzor izklopljen: Pi se ne ugasne sam (ostane samo varovalo plošče V5.6e po 4 urah)
      false ali ni vpisano – stara plošča: Pi se ne ugasne sam (miza). Plošča V5.6e pa kontakt meri sama in ga
               pošilja v vsakem paketu, zato pri njej nadzor dela tudi brez nastavitve."""
    k = nastavitve().get("kontakt")
    return "gpio" if k is True else "ne" if k == "ne" else "esp"


def utrip_pi():
    """Javljanje ESP32. "sl" pove, ali se slika riše; brez njega ESP32 slike ne nadzoruje."""
    return {"cmd": "hb"} if slika is None else {"cmd": "hb", "sl": slika}


async def slika_loop():
    """Dvakrat na sekundo preveri, ali aplikacija še riše kazalce."""
    global slika, ugasa
    if strazar is None:
        return
    s = strazar.Strazar()
    while not ugasa:
        zapis = strazar.preberi()
        prej = slika
        slika, dej = s.korak(time.monotonic(), zapis, bool(zapis) and strazar.ziv(zapis[0]))
        if slika != prej:
            await poslji_esp(utrip_pi())             # sprememba gre na ploščo takoj
        if dej == "ubij":
            print("Slika števca je obstala – aplikacija se zažene znova (poskus %d)" % s.poskusov, flush=True)
            try:
                os.kill(zapis[0], signal.SIGKILL)
            except OSError as e:
                print("Aplikacije ni mogoče ustaviti:", e, flush=True)
            await asyncio.sleep(.1)
            strazar.zatemni()                        # raje črn zaslon kot zamrznjena hitrost
        elif dej == "znova" and strazar.sme_znova(os.path.join(HERE, "strazar_zagon.txt"), time.time()):
            ugasa = True
            print("Slike števca ni mogoče vrniti – ponovni zagon Pi-ja", flush=True)
            strazar.zatemni()
            if MER:
                MER.shrani()
            await poslji_esp({"cmd": "straza", "on": 0})
            subprocess.run(["sudo", "systemctl", "reboot"])
            return
        await asyncio.sleep(.5)


async def ugasni_pi(razlog):
    global ugasa
    ugasa = True
    print(razlog, "– varen izklop", flush=True)
    await poslji_esp({"cmd": "off"})          # ESP32 po tem ukazu čez 30 s spusti napajanje plošče
    if MER:
        MER.shrani()
    subprocess.run(["sudo", "systemctl", "poweroff"])


async def pi_loop():
    """Vsako sekundo pošlje stanje Pi-ja, se javi ESP32 in nadzira kontakt."""
    global izklop
    ign = None
    nacin = kontakt_nacin()
    n = nastavitve()
    if nacin == "ne":
        print("Nadzor kontakta izklopljen – Pi se ne bo sam ugasnil", flush=True)
    elif nacin == "esp":
        print("Nadzor kontakta: samo s ploščo V5.6e (stanje kontakta pošilja ESP32); s staro ploščo se Pi ne ugasne sam", flush=True)
    elif nacin == "gpio":
      try:
        from gpiozero import DigitalInputDevice
        ign = DigitalInputDevice(IGN_GPIO, pull_up=True)   # aktivno nizko: value = 1, ko optospojnik sklene na maso
      except Exception as e:
        print("GPIO za kontakt ni na voljo:", e, flush=True)
    if dodatki and nacin != "ne":
        s_ = n.get("izklopS", SHUTDOWN_DELAY)
        k_ = n.get("kampMin", 20)
        ok = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        izklop = dodatki.Izklop(s_ if ok(s_) else SHUTDOWN_DELAY, (k_ if ok(k_) else 20) * 60)
    off_since = None
    zadnji_hb = 0.0
    global kontakt_zdaj
    casi = _casi_datotek()
    while True:
        zdaj = time.time()
        if cas_za_ponovni_zagon(casi, zdaj):
            print("Datoteke mostu so posodobljene – most se zažene znova", flush=True)
            if MER:
                MER.shrani()
            os._exit(0)                            # systemd ga takoj zažene znova
        if zdaj - zadnji_hb >= 3:                 # javljanje: dokler Pi dela, ESP32 po odvzemu kontakta drži napajanje
            zadnji_hb = zdaj
            await poslji_esp(utrip_pi())
        if ign:
            on = bool(ign.value)
        elif nacin == "esp" and plosca_v56 and esp_ign is not None and zdaj - esp_ign_t < 5:
            on = esp_ign
        else:
            on = None                              # stanja kontakta ne poznamo: ne ugašaj
        kontakt_zdaj = on
        pkt = {"ign": on} if ign else {}
        t = cpu_temp()
        if t is not None:
            pkt["piTemp"] = round(t, 1)
        if esp_cut is not None and esp_cut <= 60 and zdaj - last_from_esp < 5:
            # varovalo na plošči: ESP32 bo čez manj kot minuto izklopil napajanje ne glede na Pi
            await broadcast(dict(pkt, izklop=esp_cut))
            if esp_cut <= 45:
                await ugasni_pi("Plošča napoveduje izklop napajanja")
                return
        elif on is None:
            await broadcast(pkt)
        elif izklop:
            dej, sek = izklop.korak(on, zdaj)
            if dej == "opozori":
                pkt["izklop"] = sek
            await broadcast(pkt)
            if dej == "ugasni":
                await ugasni_pi("Kontakt izklopljen")
                return
        else:                                      # brez modula dodatki: kot prej, 30 s po odvzemu kontakta
            await broadcast(pkt)
            if not on:
                off_since = off_since or zdaj
                if zdaj - off_since > SHUTDOWN_DELAY:
                    await ugasni_pi("Kontakt izklopljen")
                    return
            else:
                off_since = None
        if t is not None and t > 85:
            print("OPOZORILO: Pi se pregreva", t, throttled(), flush=True)
        await asyncio.sleep(1)


def _casi_datotek():
    out = {}
    for f in MOJE_DATOTEKE:
        try:
            out[f] = os.path.getmtime(os.path.join(HERE, f))
        except OSError:
            out[f] = None
    return out


def cas_za_ponovni_zagon(casi, zdaj):
    """True, ko je posodobitev zamenjala katero od datotek mostu in avtodom stoji vsaj 60 s."""
    if zdaj - zadnja_voznja < 60 or zasedena:
        return False
    return _casi_datotek() != casi


async def ble_loop():
    """Bluetooth tipala (nastavitve.json, "ble"); brez nastavitev se takoj konča."""
    if not ble_senzorji:
        return
    try:
        await ble_senzorji.zanka(nastavitve().get("ble"), broadcast, lambda *a: print(*a, flush=True))
    except Exception as e:
        print("Bluetooth tipala:", e, flush=True)


async def _cakaj_esp(od, s):
    """Čaka, da ESP32 po zagonu pošlje paket. True, če se je oglasil v s sekundah."""
    konec = time.time() + s
    while time.time() < konec:
        if last_from_esp > od:
            return True
        await asyncio.sleep(0.5)
    return False


async def _nalozi(pot, h, st, log):
    """Zapiše program in preveri, ali se ESP32 oglasi. Vrne True ob uspehu."""
    port = esp_nalaganje.PORT
    zasedena.add(port)
    await broadcast({"espNalaganje": True})
    try:
        await asyncio.sleep(1.5)                   # bralnik vrat se ustavi
        st.d["vTeku"] = h
        st.shrani()
        ok = await asyncio.to_thread(esp_nalaganje.zapisi, pot, port, log)
        await asyncio.to_thread(esp_nalaganje.zazeni)
    finally:
        zasedena.discard(port)
    od = time.time()
    zivi = ok and await _cakaj_esp(od, esp_nalaganje.ODZIV_S)
    await broadcast({"espNalaganje": False})
    return zivi


async def esp_zanka():
    """Nov program za ESP32 (esp32/hymer_esp32_v56e.bin) naloži s Pi-ja, ko avtodom stoji in je kontakt prižgan."""
    if not esp_nalaganje or not os.path.exists(esp_nalaganje.PORT):
        return
    import shutil
    log = lambda *a: print(*a, flush=True)
    while True:
        await asyncio.sleep(10)
        try:
            st = esp_nalaganje.Stanje()
            dej, h = esp_nalaganje.kaj_narediti(st, kontakt_zdaj, time.time() - zadnja_voznja)
            if not dej:
                continue
            nov, star = esp_nalaganje.NOV_BIN, esp_nalaganje.STAR_BIN
            if dej == "popravi":
                pot = nov if os.path.exists(nov) and esp_nalaganje.sha(nov) == h else star
                if not os.path.exists(pot):
                    log("ESP32: prekinjenega nalaganja ni mogoče popraviti (ni datoteke)")
                    st.d["vTeku"] = None
                    st.shrani()
                    continue
                h = esp_nalaganje.sha(pot)
            else:
                pot = nov
            log("ESP32: nalagam program", os.path.basename(pot), h[:12])
            if await _nalozi(pot, h, st, log):
                if pot != star:
                    shutil.copy2(pot, star + ".new")
                    os.replace(star + ".new", star)
                st.d.update(nalozen=h, vTeku=None)
                st.shrani()
                log("ESP32: nov program deluje")
                continue
            log("ESP32: nov program se ne oglasi – nalagam prejšnjega")
            st.d["zavrnjen"] = h
            st.shrani()
            if os.path.exists(star) and esp_nalaganje.sha(star) != h:
                if await _nalozi(star, esp_nalaganje.sha(star), st, log):
                    st.d.update(nalozen=esp_nalaganje.sha(star), vTeku=None)
                    st.shrani()
            else:
                st.d["vTeku"] = None
                st.shrani()
        except Exception as e:
            print("Nalaganje programa ESP32:", e, flush=True)
            zasedena.clear()


# ---------------- vrtljivi gumb na plošči 1DIN ----------------
GUMB_A, GUMB_B, GUMB_T = 27, 22, 23     # letvica Pi: nožice 13, 15, 16 (prek 470 Ω na plošči V5.6e)


def dotik():
    if izklop:
        izklop.dotik(time.time())


def gumb_zazeni(zanka):
    """Vrtenje -> {"remote":{"cmd":"knob","arg":±1}}, kratek pritisk -> "press", držanje 1 s -> "hold".
    Brez plošče 1DIN nožice mirujejo na notranjih uporih in se ne zgodi nič. Izklop: nastavitve.json "gumb": false."""
    n = nastavitve()
    if not dodatki or n.get("gumb") is False:
        return None
    try:
        from gpiozero import DigitalInputDevice, Button
        a = DigitalInputDevice(GUMB_A, pull_up=True)
        b = DigitalInputDevice(GUMB_B, pull_up=True)
        t = Button(GUMB_T, pull_up=True, hold_time=1.0, bounce_time=0.03)
    except Exception as e:
        print("Vrtljivi gumb ni na voljo:", e, flush=True)
        return None
    daj = dodatki.Dajalnik(n.get("gumbKorak", 2), bool(n.get("gumbObrni")), 1 - a.value, 1 - b.value)
    zaklep = threading.Lock()

    def poslji(arg):
        dotik()
        asyncio.run_coroutine_threadsafe(broadcast({"remote": {"cmd": "knob", "arg": arg}}), zanka)

    def zasuk():
        with zaklep:
            k = daj.spremeni(1 - a.value, 1 - b.value)       # value = 1 pomeni sklenjeno na maso
        if k:
            poslji(k)

    for d in (a, b):
        d.when_activated = zasuk
        d.when_deactivated = zasuk
    drzan = [False]

    def drzi():
        drzan[0] = True
        poslji("hold")

    def spusti():
        if not drzan[0]:
            poslji("press")
        drzan[0] = False

    t.when_held = drzi
    t.when_released = spusti
    print("Vrtljivi gumb: GPIO %d/%d, tipka GPIO %d" % (GUMB_A, GUMB_B, GUMB_T), flush=True)
    return a, b, t


# ---------------- lokalni daljinec ----------------
REMOTE_CMDS = {
    "theme": lambda a: isinstance(a, str) and re.fullmatch(r"[a-z0-9]{1,20}", a),
    "page": lambda a: a in ("drive", "nav", "park", "cam", "service", "settings", "cool"),
    "sentry": lambda a: isinstance(a, bool), "voice": lambda a: isinstance(a, bool),
    "auto": lambda a: isinstance(a, bool), "night": lambda a: isinstance(a, bool), "zemauto": lambda a: isinstance(a, bool),
    "boot": lambda a: a is None, "sentrytest": lambda a: a is None,
    "lang": lambda a: a in ("sl", "en", "it", "de", "fr", "es"), "unit": lambda a: a in ("km", "mi"),
    "service": lambda a: isinstance(a, str) and re.fullmatch(r"[a-z]{1,20}", a),
    "side": lambda a: isinstance(a, str) and re.fullmatch(r"[ab]:[a-z]{1,20}", a),
    "radio": lambda a: a in ("play", "stop", "next") or (isinstance(a, int) and not isinstance(a, bool) and 0 <= a < 100),
}
bad_pin = {}            # ip -> (število napak, čas)

try:                     # glasovni ukazi v angleščini (glas.py v isti mapi)
    import glas
except Exception as e:
    glas = None
    print("Modul glas ni na voljo – glasovni ukazi so izklopljeni:", e, flush=True)


def glasovni_ukazi(besedilo):
    """Izgovorjeno besedilo -> seznam veljavnih ukazov daljinca [(cmd, arg), …]."""
    if not glas:
        return []
    return [(c, a) for c, a in glas.razberi(besedilo) if c in REMOTE_CMDS and REMOTE_CMDS[c](a)]


async def glas_loop():
    """Mikrofon na Pi-ju (nastavitve.json: "glas": true). Ukaz velja po sprožilni besedi."""
    n = nastavitve()
    if not glas or not n.get("glas"):
        return
    zanka = asyncio.get_running_loop()

    def ukaz(cmd, arg):
        if cmd in REMOTE_CMDS and REMOTE_CMDS[cmd](arg):
            print("Glasovni ukaz:", cmd, arg, flush=True)
            asyncio.run_coroutine_threadsafe(broadcast({"remote": {"cmd": cmd, "arg": arg}}), zanka)

    def dogodek(kaj, besedilo):
        asyncio.run_coroutine_threadsafe(broadcast({"glas": {"kaj": kaj, "b": besedilo[:60]}}), zanka)

    p = glas.Poslusalec(ukaz, dogodek, HERE, n.get("mikrofon") or None)
    if not p.zazeni():
        print("Glasovni ukazi: poslušanje ni mogoče –", p.napaka, flush=True)
        return
    print("Glasovni ukazi: poslušam (sprožilna beseda: %s)" % glas.SPROZILNA[0], flush=True)
    zadnja = ""
    while True:
        await asyncio.sleep(10)
        if p.napaka and p.napaka != zadnja:
            print("Glasovni ukazi:", p.napaka, flush=True)
        zadnja = p.napaka


async def send_remotes(obj):
    msg = json.dumps(obj, separators=(",", ":"))
    for ws in list(remotes):
        try:
            await ws.send(msg)
        except Exception:
            remotes.discard(ws)


async def remote_handler(ws, *_):
    ip = (ws.remote_address or ("?",))[0]
    ok = False
    try:
        async for msg in ws:
            if not isinstance(msg, str) or len(msg) > 300:
                continue
            try:
                obj = json.loads(msg)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            n, t = bad_pin.get(ip, (0, 0))
            if n >= 5 and time.time() - t < 60:
                await ws.send(json.dumps({"err": "wait"}))
                continue
            if str(obj.get("pin", "")) != remote_pin():
                bad_pin[ip] = (n + 1, time.time())
                await ws.send(json.dumps({"err": "pin"}))
                continue
            bad_pin.pop(ip, None)
            nov = not ok
            if not ok:
                ok = True
                remotes.add(ws)
                print("Daljinec povezan:", ip, flush=True)
                await broadcast({"remoteHello": True})
                await ws.send(json.dumps({"ok": True, "state": cluster_state}))
                if MER:
                    await ws.send(json.dumps({"meril": MER.stanje()}))
            cmd, arg = obj.get("cmd"), obj.get("arg")
            if cmd is None:                   # samo prijava / preverjanje povezave: daljinec vidi, da je most živ
                if not nov:
                    await ws.send(json.dumps({"ok": True, "state": cluster_state}, separators=(",", ":")))
                continue
            if MER and cmd in merilnik.UKAZI:  # kilometri in umeritve: obdela most sam, ne števec
                try:
                    ok_, kaj = MER.ukaz(cmd, arg)
                except Exception as e:
                    ok_, kaj = False, "napaka"
                    print("Merilnik (ukaz):", e, flush=True)
                print("Ukaz meritev:", cmd, "->", kaj, flush=True)
                await ws.send(json.dumps({"meril": MER.stanje(), "res": [cmd, bool(ok_), kaj]}))
                if cmd == "tank" and ok_:
                    await broadcast({"tank": MER.rezervoar or 0})
                continue
            if cmd == "say":                  # besedilo, ki ga je prepoznal telefon (ali vtipkano)
                uk = glasovni_ukazi(arg) if isinstance(arg, str) and len(arg) <= 120 else []
                for c, a in uk:
                    await broadcast({"remote": {"cmd": c, "arg": a}})
                print("Glasovni ukaz s telefona:", repr(arg)[:80], "->", uk, flush=True)
                await ws.send(json.dumps({"said": [[c, a] for c, a in uk]}))
                continue
            if cmd in REMOTE_CMDS and REMOTE_CMDS[cmd](arg):
                dotik()                       # ukaz z daljinca: nekdo še uporablja števec (podaljša kamp)
                await broadcast({"remote": {"cmd": cmd, "arg": arg}})
            else:
                await ws.send(json.dumps({"err": "cmd"}))
    finally:
        remotes.discard(ws)


class RemotePage(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] not in ("/", "/index.html", "/daljinec.html"):
            self.send_error(404)
            return
        try:
            body = open(os.path.join(HERE, "daljinec.html"), "rb").read()
        except OSError:
            self.send_error(404, "daljinec.html manjka")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def http_thread():
    try:
        ThreadingHTTPServer(("0.0.0.0", REMOTE_HTTP), RemotePage).serve_forever()
    except OSError as e:
        print("Stran daljinca se ni zagnala:", e, flush=True)


async def ustavi_most():
    """Namerna ustavitev storitve (systemctl stop, izklop Pi-ja): ESP32 naj tišine ne razume kot zamrznitev."""
    try:
        await asyncio.wait_for(poslji_esp({"cmd": "straza", "on": 0}), 1)
        if MER:
            MER.shrani()
    finally:
        os._exit(0)


async def main():
    import websockets
    threading.Thread(target=http_thread, daemon=True).start()
    info = remote_info()
    async with websockets.serve(ws_handler, "127.0.0.1", WS_PORT, max_size=65536), \
               websockets.serve(remote_handler, "0.0.0.0", REMOTE_WS, max_size=4096):
        print("Most posluša na ws://127.0.0.1:%d" % WS_PORT, flush=True)
        asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, lambda: asyncio.ensure_future(ustavi_most()))
        gumb = gumb_zazeni(asyncio.get_running_loop())      # predmeti morajo ostati živi, dokler most teče
        print("Daljinec: http://%s  (ali http://%s)  PIN %s" % (info["url"], info["host"], info["pin"]), flush=True)
        await asyncio.gather(serial_loop(), pi_loop(), meril_loop(), glas_loop(), ble_loop(), esp_zanka(), slika_loop())


if __name__ == "__main__":
    asyncio.run(main())
