cd /home/claude/din2; python3 gradi_din.py
python3 - "$1" <<'P'
import re,sys
t=open('din2.dsn').read()
a=t.index('    (class kicad_default'); b=t.index('  (wiring')
ns=re.search(r'\(class kicad_default "" (.*?)\n      \(circuit',t,re.S).group(1).split()
G=[n for n in ns if n in('V5','GND')]; H=[n for n in ns if n in('VA','VC')]; R=[n for n in ns if n not in G+H]
c=lambda n,l,w,cl:f'    (class {n} '+' '.join(l)+f'\n      (circuit\n        (use_via Via[0-1]_600:300_um)\n      )\n      (rule\n        (width {w})\n        (clearance {cl})\n      )\n    )\n'
t=t[:a]+c('kicad_default ""',R,200,150)+c('PWR',G,400,150)+c('USBP',H,int(sys.argv[1]),150)+'  )\n'+t[b:]
open('din2r.dsn','w').write(t)
P
timeout 500 xvfb-run -a java -jar /home/claude/tools/fr19/fr19.jar -de din2r.dsn -do din2.ses -mp 60 > fr.log 2>&1
python3 uvoz.py | grep -v -A3 "track_dangling" | grep -v "^--"
