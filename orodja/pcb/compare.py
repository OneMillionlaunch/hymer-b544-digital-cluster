import sys; sys.path.insert(0,'/home/claude/pcbtool')
from geom import *
from gerbonara import GerberFile
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
def silk(d):
    g=GerberFile.open(d+'/Hymer_V5.GTO'); out=[]
    for o in g.objects:
        for p in o.to_primitives(MM):
            gg=prim_geom(p)
            if gg is not None: out.append((gg,p.polarity_dark if hasattr(p,'polarity_dark') else True))
    return out
def panel(ax,d,lay,cx,cy,r,title,busn):
    T,B,uf,D=netlist(d+'/Hymer_V5.GTL',d+'/Hymer_V5.GBL',d+'/Hymer_V5.DRL')
    def netat(x,y):
        p=Point(x,y)
        for i,g in enumerate(T):
            if g.contains(p): return uf.f(i)
    col={netat(145.45,55.88):'#e03030',netat(147.95,55.88):'#555555',netat(150.45,55.88):'#2a9d3a',netat(152.95,55.88):'#2b5fd9'}
    L,off=(T,0) if lay=='T' else (B,len(T)); win=box(cx-r,cy-r*0.62,cx+r,cy+r*0.62)
    for i,g in enumerate(L):
        if not g.intersects(win): continue
        c=col.get(uf.f(off+i),'#c9a27a' if lay=='T' else '#8fb0d9')
        gg=g.intersection(win)
        for p in getattr(gg,'geoms',[gg]):
            if p.geom_type!='Polygon': continue
            x,y=p.exterior.xy; ax.fill(x,y,color=c,alpha=.8,lw=0)
            for h in p.interiors: x,y=h.xy; ax.fill(x,y,color='white',lw=0)
    if lay=='T':
        for gg,dark in silk(d):
            if gg.intersects(win):
                gg=gg.intersection(win)
                for p in getattr(gg,'geoms',[gg]):
                    if p.geom_type=='Polygon': x,y=p.exterior.xy; ax.fill(x,y,color='k' if dark else 'white',lw=0,alpha=.9)
    for x,y,dd in D:
        if win.contains(Point(x,y)): ax.add_patch(plt.Circle((x,y),dd/2,color='white',ec='k',lw=.4))
    ax.set_xlim(cx-r,cx+r);ax.set_ylim(cy-r*0.62,cy+r*0.62);ax.set_aspect('equal');ax.set_title(title,fontsize=12);ax.set_xticks([]);ax.set_yticks([])
fig,axs=plt.subplots(2,2,figsize=(16,11))
cx,cy,r=56,43,10
panel(axs[0][0],'/home/claude/v56g','T',cx,cy,r,'PREJ (V5.6g) – zgornja stran',None)
panel(axs[0][1],'/home/claude/v6','T',cx,cy,r,'POTEM (V6) – zgornja stran',None)
panel(axs[1][0],'/home/claude/v56g','B',cx,cy,r,'PREJ (V5.6g) – spodnja stran',None)
panel(axs[1][1],'/home/claude/v6','B',cx,cy,r,'POTEM (V6) – spodnja stran',None)
fig.suptitle('SENZOR 3 → Grove konektor (pini 1 GND · 2 VCC · 3 SDA · 4 SCL)\nrdeča VCC · siva GND · modra SDA · zelena SCL',fontsize=14)
plt.savefig('/mnt/user-data/outputs/Hymer_V6_Grove_prej_potem.png',dpi=90,bbox_inches='tight')
