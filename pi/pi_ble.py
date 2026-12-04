#!/usr/bin/env python3
"""Hymer Remote prek Bluetootha (BLE) – za telefone brez skupnega Wi-Fi omrežja.

Pi se oglaša kot Bluetooth naprava »Hymer«. Telefon (Chrome na Androidu ali brskalnik
Bluefy na iPhonu) odpre Hymer Remote z GitHub Pages in se poveže nanjo.

Ta program ne odloča ničesar sam: vsako sporočilo s telefona pošlje mostu
(ws://127.0.0.1:8766), ki preveri PIN in ukaz, odgovore mostu pa vrne telefonu.

Protokol: sporočila so JSON vrstice, ločene z "\\n".
  RX (pisanje s telefona)  – ukazi, npr. {"pin":"1234","cmd":"theme","arg":"gotham"}
  TX (obvestila na telefon) – odgovori mostu, razrezani na kose velikosti MTU

Potrebuje: python3-dbus, python3-gi, python3-websockets, BlueZ 5.6x (Raspberry Pi OS Bookworm).
"""
import asyncio, json, threading, time
import dbus, dbus.exceptions, dbus.mainloop.glib, dbus.service
from gi.repository import GLib

SVC_UUID = "7e1a0001-5c3b-4f7a-9b8e-48796d657231"
RX_UUID = "7e1a0002-5c3b-4f7a-9b8e-48796d657231"
TX_UUID = "7e1a0003-5c3b-4f7a-9b8e-48796d657231"
NAME = "Hymer"
BRIDGE = "ws://127.0.0.1:8766"

BLUEZ = "org.bluez"
GATT_MGR = "org.bluez.GattManager1"
ADV_MGR = "org.bluez.LEAdvertisingManager1"
OM = "org.freedesktop.DBus.ObjectManager"
PROPS = "org.freedesktop.DBus.Properties"
SVC_IF = "org.bluez.GattService1"
CHR_IF = "org.bluez.GattCharacteristic1"
ADV_IF = "org.bluez.LEAdvertisement1"

loop = None              # asyncio zanka v drugi niti (povezava do mostu)
session = None           # trenutna povezava telefon <-> most


def log(*a):
    print(*a, flush=True)


# ---------------- povezava do mostu ----------------
class Session:
    """Ena seja telefona: WebSocket do mostu + vrsta sporočil."""

    def __init__(self, tx):
        self.tx = tx
        self.q = asyncio.Queue()
        self.closed = False
        self.last_lists = {}
        self.auth = None         # zadnja prijava (PIN) – ob ponovni povezavi z mostom jo pošljemo znova
        self.task = asyncio.run_coroutine_threadsafe(self.run(), loop)

    def send(self, line):
        try:
            o = json.loads(line)
            if isinstance(o, dict) and "pin" in o:
                self.auth = json.dumps({"pin": o["pin"]})
        except ValueError:
            pass
        loop.call_soon_threadsafe(self.q.put_nowait, line)

    def close(self):
        self.closed = True
        loop.call_soon_threadsafe(self.q.put_nowait, None)

    def slim(self, msg):
        """Seznamov (teme, widgeti, servisi, postaje) ne pošiljaj znova, če se niso spremenili."""
        try:
            o = json.loads(msg)
        except ValueError:
            return msg
        st = o.get("state") if isinstance(o, dict) else None
        if isinstance(st, dict):
            for k in ("themes", "sideL", "serv"):
                if k in st:
                    if self.last_lists.get(k) == st[k]:
                        del st[k]
                    else:
                        self.last_lists[k] = st[k]
            r = st.get("radio")
            if isinstance(r, dict) and "list" in r:
                if self.last_lists.get("radio") == r["list"]:
                    del r["list"]
                else:
                    self.last_lists["radio"] = r["list"]
            return json.dumps(o, separators=(",", ":"), ensure_ascii=False)
        return msg

    async def run(self):
        import websockets
        while not self.closed:
            try:
                async with websockets.connect(BRIDGE, max_size=65536) as ws:
                    log("BLE: povezan z mostom")
                    self.last_lists = {}
                    if self.auth and self.q.empty():
                        await ws.send(self.auth)

                    async def up():
                        while True:
                            line = await self.q.get()
                            if line is None:
                                await ws.close()
                                return
                            await ws.send(line)

                    async def down():
                        last_state = 0.0
                        async for msg in ws:
                            if '"state"' in msg[:12] and '"ok"' not in msg[:12]:
                                now = time.time()
                                if now - last_state < 1.0:   # Bluetooth je počasen – stanje največ enkrat na sekundo
                                    continue
                                last_state = now
                            data = self.slim(msg)
                            GLib.idle_add(self.tx.notify_line, data)

                    t_up = asyncio.ensure_future(up())
                    t_down = asyncio.ensure_future(down())
                    done, pending = await asyncio.wait({t_up, t_down}, return_when=asyncio.FIRST_COMPLETED)
                    for t in pending:
                        t.cancel()
            except Exception as e:
                if not self.closed:
                    log("BLE: most ni dosegljiv:", e)
                    await asyncio.sleep(2)


def asyncio_thread():
    global loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_forever()


# ---------------- BlueZ GATT ----------------
class Application(dbus.service.Object):
    def __init__(self, bus):
        self.path = "/si/hymer"
        self.services = []
        dbus.service.Object.__init__(self, bus, self.path)

    @dbus.service.method(OM, out_signature="a{oa{sa{sv}}}")
    def GetManagedObjects(self):
        out = {}
        for s in self.services:
            out[s.get_path()] = s.get_properties()
            for c in s.chars:
                out[c.get_path()] = c.get_properties()
        return out


class Service(dbus.service.Object):
    def __init__(self, bus, index, uuid):
        self.path = "/si/hymer/service%d" % index
        self.uuid = uuid
        self.chars = []
        dbus.service.Object.__init__(self, bus, self.path)

    def get_path(self):
        return dbus.ObjectPath(self.path)

    def get_properties(self):
        return {SVC_IF: {"UUID": self.uuid, "Primary": True,
                         "Characteristics": dbus.Array([c.get_path() for c in self.chars], signature="o")}}

    @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface):
        return self.get_properties()[SVC_IF]


class Characteristic(dbus.service.Object):
    def __init__(self, bus, index, uuid, flags, service):
        self.path = service.path + "/char%d" % index
        self.uuid = uuid
        self.flags = flags
        self.service = service
        dbus.service.Object.__init__(self, bus, self.path)

    def get_path(self):
        return dbus.ObjectPath(self.path)

    def get_properties(self):
        return {CHR_IF: {"Service": self.service.get_path(), "UUID": self.uuid,
                         "Flags": dbus.Array(self.flags, signature="s")}}

    @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface):
        return self.get_properties()[CHR_IF]

    @dbus.service.signal(PROPS, signature="sa{sv}as")
    def PropertiesChanged(self, interface, changed, invalidated):
        pass


class TxChar(Characteristic):
    """Obvestila na telefon."""

    def __init__(self, bus, index, service):
        Characteristic.__init__(self, bus, index, TX_UUID, ["notify", "read"], service)
        self.notifying = False
        self.mtu = 23
        self.out = []          # kosi, ki čakajo na pošiljanje
        self.pumping = False

    @dbus.service.method(CHR_IF, in_signature="a{sv}", out_signature="ay")
    def ReadValue(self, options):
        return dbus.Array([], signature="y")

    @dbus.service.method(CHR_IF)
    def StartNotify(self):
        global session
        if self.notifying:
            return
        self.notifying = True
        self.out = []
        if session:
            session.close()
        session = Session(self)
        log("BLE: telefon povezan")

    @dbus.service.method(CHR_IF)
    def StopNotify(self):
        global session
        self.notifying = False
        self.out = []
        if session:
            session.close()
            session = None
        log("BLE: telefon odklopljen")

    def notify_line(self, line):
        if not self.notifying:
            return False
        data = (line + "\n").encode("utf-8")
        size = max(20, min(self.mtu - 3, 244))
        self.out.extend(data[i:i + size] for i in range(0, len(data), size))
        if len(self.out) > 2000:            # telefon ne bere – ne kopiči v neskončnost
            self.out = self.out[-500:]
        if not self.pumping:
            self.pumping = True
            GLib.timeout_add(8, self.pump)
        return False

    def pump(self):
        """Pošilja kose z majhnim razmikom, da se BlueZ vrsta ne prenapolni."""
        if not self.notifying or not self.out:
            self.pumping = False
            return False
        for _ in range(4):
            if not self.out:
                break
            chunk = self.out.pop(0)
            self.PropertiesChanged(CHR_IF, {"Value": dbus.Array(chunk, signature="y")}, [])
        return True


class RxChar(Characteristic):
    """Ukazi s telefona."""

    def __init__(self, bus, index, service, tx):
        Characteristic.__init__(self, bus, index, RX_UUID, ["write", "write-without-response"], service)
        self.tx = tx
        self.buf = b""

    @dbus.service.method(CHR_IF, in_signature="aya{sv}")
    def WriteValue(self, value, options):
        if "mtu" in options:
            self.tx.mtu = int(options["mtu"])
        self.buf += bytes(value)
        if len(self.buf) > 4096:
            self.buf = b""
            return
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            line = line.strip()
            if line and len(line) <= 300 and session:
                session.send(line.decode("utf-8", "replace"))


class Advertisement(dbus.service.Object):
    def __init__(self, bus):
        self.path = "/si/hymer/adv0"
        dbus.service.Object.__init__(self, bus, self.path)

    def get_path(self):
        return dbus.ObjectPath(self.path)

    @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface):
        return {"Type": "peripheral", "ServiceUUIDs": dbus.Array([SVC_UUID], signature="s"),
                "LocalName": dbus.String(NAME)}

    @dbus.service.method(ADV_IF, in_signature="", out_signature="")
    def Release(self):
        log("BLE: oglaševanje sproščeno")


def find_adapter(bus):
    objs = dbus.Interface(bus.get_object(BLUEZ, "/"), OM).GetManagedObjects()
    for path, ifs in objs.items():
        if GATT_MGR in ifs and ADV_MGR in ifs:
            return path
    return None


def main():
    dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
    threading.Thread(target=asyncio_thread, daemon=True).start()
    while loop is None:
        time.sleep(0.05)
    bus = dbus.SystemBus()
    adapter = None
    while not adapter:
        adapter = find_adapter(bus)
        if not adapter:
            log("BLE: Bluetooth vmesnik ni na voljo – čakam")
            time.sleep(5)
    props = dbus.Interface(bus.get_object(BLUEZ, adapter), PROPS)
    props.Set("org.bluez.Adapter1", "Powered", dbus.Boolean(True))
    try:
        props.Set("org.bluez.Adapter1", "Alias", dbus.String(NAME))
    except dbus.exceptions.DBusException:
        pass

    app = Application(bus)
    svc = Service(bus, 0, SVC_UUID)
    tx = TxChar(bus, 0, svc)
    rx = RxChar(bus, 1, svc, tx)
    svc.chars = [tx, rx]
    app.services = [svc]
    adv = Advertisement(bus)
    ml = GLib.MainLoop()

    def ok(what):
        return lambda: log("BLE:", what, "registriran")

    def fail(what):
        def f(err):
            log("BLE: napaka pri", what, err)
            ml.quit()
        return f

    dbus.Interface(bus.get_object(BLUEZ, adapter), GATT_MGR).RegisterApplication(
        app.path, {}, reply_handler=ok("GATT"), error_handler=fail("GATT"))
    dbus.Interface(bus.get_object(BLUEZ, adapter), ADV_MGR).RegisterAdvertisement(
        adv.get_path(), {}, reply_handler=ok("oglas »%s«" % NAME), error_handler=fail("oglasu"))
    ml.run()
    raise SystemExit(1)     # systemd ga zažene znova


if __name__ == "__main__":
    main()
