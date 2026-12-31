"""Preverbe stražarja slike (strazar.py, pi_bridge.slika_loop) – tudi s pravo aplikacijo, ki jo namenoma zamrzne.  Zagon: python3 test_strazar.py"""
import asyncio, os, shutil, signal, subprocess, sys, tempfile, time, types
import strazar as S
ok = [0, 0]
def preveri(ime, p, info=""):
    ok[0] += 1; ok[1] += bool(p); print(("OK      " if p else "NAPAKA  ") + ime + (("  – " + str(info)) if info != "" else ""))

class Sim:
    """Navidezna ura, korak .5 s. vir(t) vrne (zapis, živ)."""
    def __init__(self): self.s, self.t, self.d, self.sl = S.Strazar(), 1000.0, [], []
    def tek(self, sek, vir):
        for _ in range(int(sek * 2)):
            self.t += .5; z, zivi = vir(self.t); sl, d = self.s.korak(self.t, z, zivi); self.sl.append(sl)
            if d: self.d.append((self.t, d))
riše = lambda t: ((10, S.RISE, t - .03), True)
x = Sim(); x.tek(600, riše); preveri("Normalna vožnja 10 min: vedno 1, brez posega", set(x.sl) == {1} and not x.d)
x = Sim(); x.tek(60, riše); t0 = x.t; x.tek(5, lambda t: ((10, S.RISE, t0), True)); preveri("Obstala slika: ustavi po 3 s, enkrat", len(x.d) == 1 and x.d[0][1] == "ubij" and 3 <= x.d[0][0] - t0 <= 4, x.d)
x.sl.clear(); x.tek(4, lambda t: ((10, S.RISE, t0), False)); x.tek(60, lambda t: ((11, S.RISE, t - .03), True)); preveri("Po ponovnem zagonu spet riše: brez piskanja in brez drugega posega", 0 not in x.sl and x.sl[-1] == 1 and len(x.d) == 1)
x = Sim(); x.tek(60, riše); t0 = x.t; x.tek(100, lambda t: ((10, S.RISE, t0), False) if x.d else ((10, S.RISE, t0), True))
preveri("Slike ni nazaj: 0 po 20 s, ponovni zagon Pi-ja po 60 s", 0 in x.sl and x.d[1][1] == "znova" and 60 <= x.d[1][0] - x.d[0][0] <= 61, x.d[:2])
x = Sim(); x.tek(60, riše); t0 = x.t; x.tek(8, lambda t: ((10, S.GRADI, t0), True)); preveri("Menjava teme 8 s: ne ustavi", not x.d)
x.tek(20, lambda t: ((10, S.GRADI, t0), True)); preveri("Menjava teme obvisi: ustavi po 20 s", len(x.d) == 1 and 20 <= x.d[0][0] - t0 <= 21, x.d)
x = Sim(); x.tek(300, lambda t: ((10, S.ZAGON, 1000.0), True)); preveri("Zagon brez priklopljenega zaslona: nikoli ne poseže, ne piska", not x.d and 0 not in x.sl)
x = Sim(); x.tek(300, lambda t: ((10, S.RISE, 990.0), False)); preveri("Ročno ustavljena aplikacija: ne poseže, ne piska", not x.d and 0 not in x.sl)
x = Sim(); x.tek(60, lambda t: (None, False)); preveri("Števec v brskalniku (brez datoteke): ne nadzoruje", set(x.sl) == {None} and not x.d)
x = Sim(); x.tek(10, riše); t0 = x.t; x.t += 6; x.tek(.5, lambda t: ((10, S.RISE, t0), True)); preveri("Ves Pi zaseden 6 s (tudi most ni tekel): počaka", not x.d); x.tek(5, riše); preveri("… in nadaljuje brez posega", not x.d)
x = Sim()
for i in range(5): x.tek(5, lambda t: ((20 + i, S.RISE, t), True)); t0 = x.t; x.tek(4, lambda t: ((20 + i, S.RISE, t0), True))
preveri("Obstaja znova in znova: po treh ustavitvah ponovni zagon Pi-ja", [d for _, d in x.d][:4] == ["ubij"] * 3 + ["znova"], [d for _, d in x.d])
with tempfile.TemporaryDirectory() as m:
    p = m + "/z"; preveri("Ponovni zagon Pi-ja največ enkrat na 10 minut", [S.sme_znova(p, u) for u in (5000, 5300, 5599, 5601)] == [True, False, False, True])
    q = m + "/u"; a = S.Utrip(q); a(); z = S.preberi(q); preveri("Zapis in branje utripa", z and z[0] == os.getpid() and z[1] == S.RISE and abs(z[2] - time.monotonic()) < .5)
    open(q, "wb").write(b"smeti"); preveri("Pokvarjena datoteka: None", S.preberi(q) is None and S.preberi(m + "/ni") is None)
    S.Utrip(m + "/ni/mape")(); preveri("Pisanje ni mogoče: aplikacija dela naprej", True)
    os.makedirs(m + "/sys"); open(m + "/sys/stride", "w").write("40\n"); open(m + "/sys/virtual_size", "w").write("10,5\n"); open(m + "/fb", "wb").write(b"\xff" * 200)
    S.zatemni(m + "/fb", m + "/sys/"); preveri("Zatemnitev zaslona", open(m + "/fb", "rb").read() == bytes(200))

async def prava():
    """Prava stevec_app.py v zanki kot na Pi-ju; most teče v tem procesu. Aplikacijo zamrzne SIGSTOP."""
    import pi_bridge as B
    tu = os.path.dirname(os.path.abspath(__file__)); m = tempfile.mkdtemp()
    for f in os.listdir(tu):
        if f.endswith(".py") or f in ("splash.png", "teme"): os.symlink(os.path.join(tu, f), os.path.join(m, f))
    os.remove(m + "/stevec_app.py"); shutil.copy(tu + "/stevec_app.py", m)
    shutil.copy(tu + "/../index.html", m) if os.path.exists(tu + "/../index.html") else None
    open(m + "/nastavitve.json", "w").write("{}")
    if os.path.exists(S.POT): os.remove(S.POT)
    klici, poslano, zat = [], [], []
    async def esp(o): poslano.append((time.monotonic(), o)); return True
    B.poslji_esp = esp; B.MER = None; B.HERE = m
    B.subprocess = types.SimpleNamespace(run=lambda a, **k: klici.append(a)); S.zatemni = lambda *a: zat.append(time.monotonic())
    okolje = dict(os.environ, SDL_VIDEODRIVER="dummy", HYMER_ZASLON="pygame", HOME=m)
    zanka = subprocess.Popen(["bash", "-c", "while true; do python3 %s/stevec_app.py >> %s/log 2>&1; sleep 1; done" % (m, m)], env=okolje, start_new_session=True)
    nal = asyncio.create_task(B.slika_loop())
    async def cakaj(pogoj, sek):
        t = time.monotonic()
        while time.monotonic() - t < sek:
            if pogoj(): return time.monotonic() - t
            await asyncio.sleep(.1)
        return None
    try:
        t = await cakaj(lambda: B.slika == 1, 60); preveri("Prava aplikacija: most vidi, da kazalci rišejo", t is not None, "%.1f s" % t if t else open(m + "/log").read()[-600:])
        if t is None: return
        await asyncio.sleep(8); z = S.preberi(); preveri("8 s mirnega dela brez posega", B.slika == 1 and not zat)
        os.kill(z[0], signal.SIGSTOP); t0 = time.monotonic()
        t1 = await cakaj(lambda: zat, 15); preveri("Zamrznjena aplikacija: zaslon črn in ustavitev", t1 is not None and 2.5 <= t1 <= 5, "%.1f s" % (t1 or -1))
        t2 = await cakaj(lambda: B.slika == 1 and S.preberi()[0] != z[0], 40); preveri("Kazalci spet rišejo v novem procesu", t2 is not None, "%.1f s po zamrznitvi" % (time.monotonic() - t0))
        preveri("Brez piskanja in brez ponovnega zagona Pi-ja", not klici and not [o for _, o in poslano if o.get("sl") == 0], [o.get("sl") for _, o in poslano])
        preveri("Javljanje ESP32 nosi stanje slike", B.utrip_pi() == {"cmd": "hb", "sl": 1})
    finally:
        nal.cancel(); os.killpg(zanka.pid, signal.SIGKILL); os.path.exists(S.POT) and os.remove(S.POT); shutil.rmtree(m, ignore_errors=True)
asyncio.run(prava())
print("%d/%d" % (ok[1], ok[0])); sys.exit(ok[0] != ok[1])
