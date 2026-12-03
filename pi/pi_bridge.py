#!/usr/bin/env python3
"""Hymer Smart Cockpit – most med ESP32 in števcem na Raspberry Pi 5.

* ESP32 je priklopljen ŽIČNO (USB kabel = serijska povezava, 115200 baud).
  Vsaka vrstica je en JSON paket, npr.:  {"speed":62.5,"rpm":2.3,"engine":true}
* Most pakete preveri in jih prek WebSocket (ws://localhost:8765) pošlje števcu.
* Ukaze s števca (samo ventilatorja: {"cmd":"fan","n":1|2,"mode":"auto"|"on"|"off"}) preveri
  in jih pošlje ESP32 – vse ostalo zavrže.
* Doda podatke o Pi-ju: temperatura procesorja (piTemp) in stanje kontakta (ign).
* Ob odvzemu kontakta (vhod GPIO) počaka 30 s in Pi varno ugasne.
* Če ESP32 izgine, se most sam znova poveže; če se most sesuje, ga systemd zažene znova.

Namestitev:  sudo apt install python3-serial python3-websockets python3-gpiozero
"""
import asyncio, glob, json, os, subprocess, time

SERIAL_GLOB = ["/dev/ttyUSB*", "/dev/ttyACM*"]
BAUD = 115200
WS_PORT = 8765
IGN_GPIO = 17            # vhod s kontakta (prek optospojnika!), HIGH = kontakt vklopljen
SHUTDOWN_DELAY = 30      # s brez kontakta, preden se Pi ugasne
MAX_LINE = 4096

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


async def ws_handler(ws, *_):
    clients.add(ws)
    try:
        async for msg in ws:
            if not isinstance(msg, str) or len(msg) > 200:
                continue
            try:
                obj = json.loads(msg)
            except ValueError:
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
        ign = DigitalInputDevice(IGN_GPIO, pull_up=False)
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


async def main():
    import websockets
    async with websockets.serve(ws_handler, "127.0.0.1", WS_PORT, max_size=65536):
        print("Most posluša na ws://127.0.0.1:%d" % WS_PORT, flush=True)
        await asyncio.gather(serial_loop(), pi_loop())


if __name__ == "__main__":
    asyncio.run(main())
