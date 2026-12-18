#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Preverbe glasovnih ukazov (brez mikrofona): python3 pi/test_glas.py"""
import os, sys, types, tempfile, json
TU = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, TU)
import glas as G
izidi = []
def preveri(ime, ok, kaj=""):
    izidi.append(bool(ok)); print(("OK      " if ok else "NAPAKA  ") + ime + ("" if ok else "  – " + repr(kaj)))

R = G.razberi
for stavek, pricakovano in (
    ("camera", [("page", "cam")]), ("Show me the camera please", [("page", "cam")]), ("rear camera", [("page", "cam")]),
    ("navigation", [("page", "nav")]), ("show map", [("page", "nav")]), ("go back", [("page", "drive")]), ("dashboard", [("page", "drive")]),
    ("camp", [("page", "park")]), ("service", [("page", "service")]), ("cooling", [("page", "cool")]), ("open settings", [("page", "settings")]),
    ("night mode on", [("night", True)]), ("night mode", [("night", True)]), ("night mode off", [("night", False)]), ("day mode", [("night", False)]),
    ("radio on", [("radio", "play")]), ("radio off", [("radio", "stop")]), ("next station", [("radio", "next")]), ("stop music", [("radio", "stop")]),
    ("voice alerts off", [("voice", False)]), ("voice on", [("voice", True)]), ("guard on", [("sentry", True)]), ("guard off", [("sentry", False)]),
    ("english", [("lang", "en")]), ("radio on and night mode on", [("radio", "play"), ("night", True)]),
    ("Camper, CAMERA!", [("page", "cam")]), ("camera camera camera", [("page", "cam")]),
    ("", []), ("hello how are you", []), ("[unk] [unk]", []), ("navigate to koper", []), ("please show the", []),
):
    preveri("»%s«" % stavek, R(stavek) == pricakovano, R(stavek))
preveri("Ni besedilo ali predolgo ne pade", R(None) == [] and R(5) == [] and R("camera " * 500) == [("page", "cam")])
preveri("Največ dva ukaza na stavek", len(R("camera navigation camp service settings")) == 2)
preveri("Slovar za prepoznavalnik vsebuje sprožilno besedo in besede ukazov", {"camper", "camera", "navigation", "night", "off", "station"} <= set(G.slovar()) and all(b.isalpha() for b in G.slovar()))

# sprožilna beseda
Z = G.Zbujanje()
preveri("Brez sprožilne besede se ukaz iz pogovora ne izvede", Z.obdelaj("turn on the radio", 100.0) == ([], False))
preveri("Sprožilna beseda in ukaz v istem stavku", Z.obdelaj("camper camera", 100.0) == ([("page", "cam")], False))
preveri("Samo sprožilna beseda: čaka na ukaz", Z.obdelaj("camper", 200.0) == ([], True))
preveri("Ukaz v 6 s po sprožilni besedi", Z.obdelaj("night mode on", 203.0) == ([("night", True)], False))
preveri("Po izvedenem ukazu spet rabi sprožilno besedo", Z.obdelaj("radio on", 204.0) == ([], False))
Z.obdelaj("camper", 300.0)
preveri("Po 6 s okno poteče", Z.obdelaj("radio on", 307.0) == ([], False))
Z.obdelaj("computer", 400.0)
preveri("Nerazumljeno v oknu: okno ostane odprto", Z.obdelaj("blah blah", 402.0) == ([], True) and Z.obdelaj("radio on", 404.0) == ([("radio", "play")], False))
preveri("Ukaz pred sprožilno besedo ne šteje", G.Zbujanje().obdelaj("radio on camper", 1.0) == ([], True))

# poslušalec brez mikrofona
ukazi, dogodki = [], []
P = G.Poslusalec(lambda c, a: ukazi.append((c, a)), lambda k, b: dogodki.append(k), tempfile.mkdtemp())
preveri("Brez knjižnice ali modela pove, kaj manjka", ("vosk" in P.na_voljo() or "model" in P.na_voljo()) and P.zazeni() is False and P.napaka != "")
P.stavek("", 1.0); P.stavek("[unk]", 1.0); P.stavek("camper", 2.0); P.stavek("show camera", 3.0); P.stavek("radio on", 4.0)
preveri("Stavki po vrsti: poslušam, ukaz, nato nič", ukazi == [("page", "cam")] and dogodki == ["poslusam", "ukaz"], (ukazi, dogodki))

# most: besedilo s telefona -> samo veljavni ukazi daljinca
for ime in ("serial", "websockets"):
    sys.modules.setdefault(ime, types.ModuleType(ime))
os.environ.setdefault("HOME", tempfile.mkdtemp())
try:
    import pi_bridge as B
    preveri("Most: besedilo s telefona postane ukaz daljinca", B.glasovni_ukazi("show camera and night mode on") == [("page", "cam"), ("night", True)])
    preveri("Most: vsak glasovni ukaz prestane isto preverbo kot gumb", all(c in B.REMOTE_CMDS and B.REMOTE_CMDS[c](a) for _, (c, a) in G.UKAZI))
    preveri("Most: nerazumljivo besedilo ne naredi nič", B.glasovni_ukazi("odoset 5") == [] and B.glasovni_ukazi("") == [])
except Exception as e:
    preveri("Most se naloži za preverbo", False, e)

print("\n%d od %d preverb uspešnih" % (sum(izidi), len(izidi)))
sys.exit(0 if all(izidi) else 1)
