#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zajem slik števca iz dashboard/index.html z brskalnikom brez zaslona (za teme samostojne aplikacije).
Stanje (hitrost, lučke, tema, dodatni CSS) se poda v naslovu; skripta na strani ga vsili namesto demo vožnje."""
import json, os, subprocess, sys, tempfile, time, urllib.parse, hashlib
from concurrent.futures import ThreadPoolExecutor
TU = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(TU, "..", "dashboard", "index.html")
MERILO = 1.55                      # 1240 x 400 -> 1922 x 620
DELO = "/tmp/zajem"
SKRIJ = "#boot,#v4picker,#v3bar,#toast,#upd,#merB,#v3alert,#partial,#pip,#side,#mask{display:none!important}*,*::before,*::after{transition:none!important}"
GLAVA = r"""
<script>
(function(){
  var q={};try{q=JSON.parse(decodeURIComponent(location.hash.slice(1)||'{}'))}catch(e){}
  try{localStorage.setItem('theme',q.theme||'original');localStorage.setItem('side','0')}catch(e){}
  window.__q=q;
  var st=document.createElement('style');st.textContent=%s+(q.css||'');document.head.appendChild(st);
})();
</script>
"""
# vrinjeno NA KONEC glavne skripte (ta je v bloku { }, zato so S, D, LAMPS vidni samo od znotraj)
KAVELJ = r"""
try{
  const q=window.__q||{};
  LAMPS.forEach(l=>{l.blink=0});
  demoStep=function(T,dt){
    Object.assign(S,q.S||{});
    for(const k of ['speed','rpm','fuel','temp'])if(k in S)D[k]=S[k];
    VEL.speed=0;VEL.rpm=0;
    LAMPS.forEach(l=>{S.lamps[l.id]=q.lamps==='all'||(q.lamps||[]).indexOf(l.id)>=0});
    bootT0=0;T0=performance.now()-5000;
  };
  if(q.digits){const _sd=setDigits;setDigits=function(cls,str){_sd(cls,(cls in q.digits)?q.digits[cls]:str)};}
  if(q.js)try{eval(q.js)}catch(e){document.title='NAPAKA js '+e}
  if(q.probe)setTimeout(function(){
    const out={};q.probe.forEach(function(s){out[s]=[].map.call(document.querySelectorAll(s),function(e){const r=e.getBoundingClientRect(),c=getComputedStyle(e);
      return [r.left,r.top,r.width,r.height,(e.textContent||'').slice(0,40),c.fontSize,(c.fill&&c.fill!=='none'&&e instanceof SVGElement)?c.fill:c.color,c.fontWeight,c.fontFamily.slice(0,40),c.fontStyle,c.textAnchor,c.letterSpacing]})});
    const sr=stage.getBoundingClientRect();out.__stage=[sr.left,sr.top,sr.width,sr.height];
    const p=document.createElement('pre');p.id='__probe';p.textContent='@@'+JSON.stringify(out)+'@@';document.body.appendChild(p);},900);
}catch(e){document.title='NAPAKA '+e}
"""
KONEC = "setTheme(themeI);setNav(false);fit();requestAnimationFrame(frame);\n}"


def stran():
    """index.html z vrinjeno skripto (enkrat)."""
    pot = os.path.join(DELO, "stran.html")
    src = open(INDEX, encoding="utf-8").read()
    assert src.count(KONEC) == 1 and src.count("<head>") == 1
    out = src.replace("<head>", "<head>" + GLAVA % json.dumps(SKRIJ), 1).replace(KONEC, KAVELJ + KONEC, 1)
    os.makedirs(DELO, exist_ok=True)
    if not os.path.exists(pot) or open(pot, encoding="utf-8").read() != out:
        open(pot, "w", encoding="utf-8").write(out)
    return pot


def _chrome(q, izhod=None, dom=False, cas=2500):
    url = "file://" + stran() + "?vp=0,0,1240,400&side=0&lang=" + ("en" if q.get("lang") == "en" else "sl") + "#" + urllib.parse.quote(json.dumps(q, separators=(",", ":")))
    prof = tempfile.mkdtemp(prefix="p", dir=DELO)
    ukaz = ["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--window-size=1240,400",
            "--force-device-scale-factor=%s" % MERILO, "--virtual-time-budget=%d" % cas, "--user-data-dir=" + prof,
            "--default-background-color=00000000"]
    ukaz += ["--dump-dom"] if dom else ["--screenshot=" + izhod]
    r = subprocess.run(ukaz + [url], capture_output=True, text=True, timeout=240)
    subprocess.run(["rm", "-rf", prof])
    return r.stdout


def slika(q, ime):
    """Zajame sliko za stanje q v DELO/ime.png (predpomni po vsebini q)."""
    k = hashlib.sha1((json.dumps(q, sort_keys=True) + str(os.path.getmtime(INDEX)) + KAVELJ + GLAVA + SKRIJ).encode()).hexdigest()[:12]
    pot = os.path.join(DELO, "%s_%s.png" % (ime, k))
    if not os.path.exists(pot):
        _chrome(q, pot)
    return pot


def vec(seznam, hkrati=2):
    """seznam [(q, ime)] -> poti, vzporedno."""
    with ThreadPoolExecutor(hkrati) as ex:
        return list(ex.map(lambda a: slika(*a), seznam))


def sonda(q, izbirniki):
    q = dict(q, probe=izbirniki)
    dom = _chrome(q, dom=True, cas=3000)
    a = dom.find('@@{"')
    b = dom.find("}@@", a + 2) + 1
    if a < 0 or b < 1:
        raise RuntimeError("sonda ni vrnila podatkov: " + dom[dom.find("<title>"):dom.find("</title>") + 8])
    import html
    return json.loads(html.unescape(dom[a + 2:b]))


if __name__ == "__main__":
    t = time.time()
    p = slika({"theme": sys.argv[1] if len(sys.argv) > 1 else "original", "S": {"speed": 90, "rpm": 2.5, "fuel": .5, "temp": .5, "odo": 187432, "trip": 57.3}, "lamps": ["olje", "poz"]}, "poskus")
    print(p, round(time.time() - t, 1), "s")
