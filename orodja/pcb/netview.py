import sys; sys.path.insert(0,'/home/claude/pcbtool')
from geom import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
import numpy as np
COL={722:'red',558:'black',719:'green',585:'blue'}
def netview(T,B,uf,D,cx,cy,r,fn,extra=(),title=''):
    win=box(cx-r,cy-r,cx+r,cy+r)
    fig,axs=plt.subplots(1,2,figsize=(18,9))
    for ax,L,off,name in ((axs[0],T,0,'ZGORAJ'),(axs[1],B,len(T),'SPODAJ')):
        for i,g in enumerate(L):
            if not g.intersects(win): continue
            gg=g.intersection(win); c=COL.get(uf.f(off+i),'#aaaaaa')
            for p in getattr(gg,'geoms',[gg]):
                if p.geom_type!='Polygon': continue
                x,y=p.exterior.xy; ax.fill(x,y,color=c,alpha=.55,lw=.3,ec='k')
                for h in p.interiors: x,y=h.xy; ax.fill(x,y,color='white',lw=0)
        for x,y,d in D:
            if abs(x-cx)<r and abs(y-cy)<r: ax.add_patch(plt.Circle((x,y),d/2,color='y',ec='k',lw=.5))
        for e in extra: e(ax)
        ax.set_xlim(cx-r,cx+r);ax.set_ylim(cy-r,cy+r);ax.set_aspect('equal');ax.grid(alpha=.4)
        ax.set_title(f'{title} {name}  (rdeča VCC, črna GND, zelena SCL, modra SDA)')
    plt.savefig(fn,dpi=72,bbox_inches='tight'); plt.close()
