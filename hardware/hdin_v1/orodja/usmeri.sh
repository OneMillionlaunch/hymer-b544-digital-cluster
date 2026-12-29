cd /home/claude/hdin; python3 gradi.py
python3 - "$1" <<'P'
import re,sys
t=open('hdin.dsn').read()
a=t.index('    (class kicad_default'); b=t.index('  (wiring')
ns=re.search(r'\(class kicad_default "" (.*?)\n      \(circuit',t,re.S).group(1).split()
G=[n for n in ns if n in('V5','GND')]; H=[n for n in ns if n in('VA','VC')]; R=[n for n in ns if n not in G+H]
c=lambda n,l,w,cl:f'    (class {n} '+' '.join(l)+f'\n      (circuit\n        (use_via Via[0-1]_600:300_um)\n      )\n      (rule\n        (width {w})\n        (clearance {cl})\n      )\n    )\n'
g0=t.index('    (net GND'); g1=t.index('    (net ',g0+5) if '    (net ' in t[g0+5:] else t.index('    (class',g0)
t=t[:g0]+t[g1:]; G.remove('GND')
a=t.index('    (class kicad_default'); b=t.index('  (wiring')
t=t[:a]+c('kicad_default ""',R,200,150)+c('PWR',G,400,150)+c('USBP',H,int(sys.argv[1]),150)+'  )\n'+t[b:]
open('hdinr.dsn','w').write(t)
P
timeout 500 xvfb-run -a java -jar /home/claude/tools/fr19/fr19.jar -de hdinr.dsn -do hdin.ses -mp 60 > fr.log 2>&1
python3 uvoz.py | grep -v -A3 "track_dangling" | grep -v "^--"
