#!/usr/bin/env python3
"""Hymer Smart Cockpit – most med ESP32 in števcem na Raspberry Pi 5.

* ESP32 je priklopljen ŽIČNO (USB kabel = serijska povezava, 115200 baud).
  Vsaka vrstica je en JSON paket, npr.:  {"speed":62.5,"rpm":2.3,"engine":true}
* Most pakete preveri in jih prek WebSocket (ws://localhost:8765) pošlje števcu.
* Ukaze s števca (samo ventilatorja: {"cmd":"fan","n":1|2,"mode":"auto"|"on"|"off"}) preveri
  in jih pošlje ESP32 – vse ostalo zavrže.
* Doda podatke o Pi-ju: temperatura procesorja (piTemp) in stanje kontakta (ign).
* Ob odvzemu kontakta (vhod GPIO) počaka 30 s in Pi varno ugasne.
* Lokalni daljinec: telefon v istem omrežju odpre http://<pi>:8080 (daljinec.html) in prek
  ws://<pi>:8766 pošilja ukaze števcu (tema, pogled, desni pas, radio ...). Zaščiten s PIN-om
  iz nastavitve.json ("pin"); ukazi gredo samo do števca, nikoli do ESP32.
* Če ESP32 izgine, se most sam znova poveže; če se most sesuje, ga systemd zažene znova.

Namestitev:  sudo apt install python3-serial python3-websockets python3-gpiozero
"""
import asyncio, glob, json, os, random, re, socket, subprocess, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

SERIAL_GLOB = ["/dev/ttyUSB*", "/dev/ttyACM*"]
BAUD = 115200
WS_PORT = 8765
IGN_GPIO = 17            # vhod s kontakta prek optospojnika (V1: »Pi 11 / GND«); optospojnik vleče na maso = kontakt vklopljen
SHUTDOWN_DELAY = 30      # s brez kontakta, preden se Pi ugasne
MAX_LINE = 4096
REMOTE_HTTP = 8080      # stran daljinca za telefon
REMOTE_WS = 8766        # ukazi s telefona
HERE = os.path.dirname(os.path.abspath(__file__))
NAST = os.path.join(HERE, "nastavitve.json")

clients = set()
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
            if valid_cmd(obj) and ser_out is not None:
                line = (json.dumps(obj, separators=(",", ":")) + "\n").encode()
                try:
                    await asyncio.to_thread(ser_out.write, line)
                    print("Ukaz ESP32:", line.decode().strip(), flush=True)
                except Exception as e:
                    print("Ukaza ni bilo mogoče poslati:", e, flush=True)
    finally:
        clients.discard(ws)


async def serial_loop():
    """Bere JSON vrstice z ESP32; ob izpadu kabla se znova poveže."""
    global last_from_esp, ser_out
    import serial
    while True:
        ports = sorted(p for g in SERIAL_GLOB for p in glob.glob(g))
        if not ports:
            await asyncio.sleep(2)
            continue
        try:
            with serial.Serial(ports[0], BAUD, timeout=0.2) as ser:
                print("ESP32 povezan na", ports[0], flush=True)
                ser_out = ser
                buf = b""
                while True:
                    chunk = await asyncio.to_thread(ser.read, 512)
                    if not chunk:
                        await asyncio.sleep(0)
                        continue
                    buf += chunk
                    if len(buf) > MAX_LINE * 4:
                        buf = b""          # smeti na liniji – zavrzi
                    while b"\n" in buf:
                        line, buf = buf.split(b"\n", 1)
                        line = line.strip()
                        if not line or len(line) > MAX_LINE:
                            continue
                        try:
                            obj = json.loads(line)
                        except ValueError:
                            continue       # pokvarjen paket – števec ima še svojo preverbo
                        if isinstance(obj, dict):
                            last_from_esp = time.time()
                            await broadcast(obj)
        except Exception as e:
            ser_out = None
            print("Povezava z ESP32 prekinjena:", e, flush=True)
            await asyncio.sleep(2)


def kontakt_vklopljen():
    """Nadzor kontakta vklopi šele, ko je GPIO 17 res ožičen (nastavitve.json: "kontakt": true).
    Na mizi je izklopljen – sicer bi se Pi brez signala kontakta po 30 s ugasnil."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "nastavitve.json")) as f:
            return bool(json.load(f).get("kontakt", False))
    except (OSError, ValueError):
        return False


async def pi_loop():
    """Vsako sekundo pošlje stanje Pi-ja in nadzira kontakt."""
    ign = None
    if not kontakt_vklopljen():
        print("Nadzor kontakta izklopljen (način za mizo) – Pi se ne bo sam ugasnil", flush=True)
    else:
      try:
        from gpiozero import DigitalInputDevice
        ign = DigitalInputDevice(IGN_GPIO, pull_up=True)   # aktivno nizko: value = 1, ko optospojnik sklene na maso
      except Exception as e:
        print("GPIO za kontakt ni na voljo:", e, flush=True)
    off_since = None
    while True:
        on = bool(ign.value) if ign else True
        pkt = {"ign": on} if ign else {}
        t = cpu_temp()
        if t is not None:
            pkt["piTemp"] = round(t, 1)
        await broadcast(pkt)
        if not on:
            off_since = off_since or time.time()
            if time.time() - off_since > SHUTDOWN_DELAY:
                print("Kontakt izklopljen – varen izklop", flush=True)
                subprocess.run(["sudo", "systemctl", "poweroff"])
                return
        else:
            off_since = None
        if t is not None and t > 85:
            print("OPOZORILO: Pi se pregreva", t, throttled(), flush=True)
        await asyncio.sleep(1)


# ---------------- lokalni daljinec ----------------
REMOTE_CMDS = {
    "theme": lambda a: isinstance(a, str) and re.fullmatch(r"[a-z0-9]{1,20}", a),
    "page": lambda a: a in ("drive", "nav", "park", "cam", "service", "settings"),
    "sentry": lambda a: isinstance(a, bool), "voice": lambda a: isinstance(a, bool),
    "auto": lambda a: isinstance(a, bool), "night": lambda a: isinstance(a, bool),
    "boot": lambda a: a is None, "sentrytest": lambda a: a is None,
    "lang": lambda a: a in ("sl", "en"),
    "service": lambda a: isinstance(a, str) and re.fullmatch(r"[a-z]{1,20}", a),
    "side": lambda a: isinstance(a, str) and re.fullmatch(r"[ab]:[a-z]{1,20}", a),
    "radio": lambda a: a in ("play", "stop", "next") or (isinstance(a, int) and not isinstance(a, bool) and 0 <= a < 100),
}
bad_pin = {}            # ip -> (število napak, čas)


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
            if not ok:
                ok = True
                remotes.add(ws)
                print("Daljinec povezan:", ip, flush=True)
                await broadcast({"remoteHello": True})
                await ws.send(json.dumps({"ok": True, "state": cluster_state}))
            cmd, arg = obj.get("cmd"), obj.get("arg")
            if cmd is None:
                continue                      # samo prijava / osvežitev
            if cmd in REMOTE_CMDS and REMOTE_CMDS[cmd](arg):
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


async def main():
    import websockets
    threading.Thread(target=http_thread, daemon=True).start()
    info = remote_info()
    async with websockets.serve(ws_handler, "127.0.0.1", WS_PORT, max_size=65536), \
               websockets.serve(remote_handler, "0.0.0.0", REMOTE_WS, max_size=4096):
        print("Most posluša na ws://127.0.0.1:%d" % WS_PORT, flush=True)
        print("Daljinec: http://%s  (ali http://%s)  PIN %s" % (info["url"], info["host"], info["pin"]), flush=True)
        await asyncio.gather(serial_loop(), pi_loop())


if __name__ == "__main__":
    asyncio.run(main())
