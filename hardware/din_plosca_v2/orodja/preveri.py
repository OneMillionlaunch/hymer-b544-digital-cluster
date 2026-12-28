"""Neodvisno: povezanost vsake mreže prek bakra v Gerber-enakem modelu KiCad + primerjava mrež z V1."""
import pcbnew,runpy,collections,json
b=pcbnew.LoadBoard('din2_r.kicad_pcb');b.BuildConnectivity();c=b.GetConnectivity()
print('nepovezanih',c.GetUnconnectedCount(False))
A=runpy.run_path('/home/claude/hymer-b544-digital-cluster/hardware/din_plosca_v1/design_din_v1.py');N=runpy.run_path('design_din_v2.py')
f=lambda D:{(p['ref'],p['pin']):p['net'] for p in D['pads'] if not p.get('zone')}
a,n=f(A),f(N)
print('spremenjene nozice:',{k:(a[k],n[k]) for k in a if k in n and a[k]!=n[k]}, 'odstranjene',[k for k in a if k not in n])
k={(p.GetParent().GetReference(),p.GetNumber()):p.GetNetname() for f_ in b.GetFootprints() for p in f_.Pads()}
print('KiCad = opis:',all(k.get(q)==(v if not v.startswith('NC_') else '') for q,v in n.items()))
print('novi deli',sorted({q[0] for q in n}-{q[0] for q in a}))
print('LW LED',sum(1 for q,v in n.items() if v=='LW' and q[0][0]=='D'),'mest', sum(1 for q,v in n.items() if v[0]=='W' and v[1:].isdigit() and q[0][0]=='R'))
