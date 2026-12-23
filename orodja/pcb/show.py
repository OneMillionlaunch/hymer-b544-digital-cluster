import sys; sys.path.insert(0,'/home/claude/pcbtool')
from geom import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from shapely.geometry import box
def draw(ax,geoms,col,a):
    for g in geoms:
        for p in getattr(g,'geoms',[g]):
            if p.geom_type!='Polygon': continue
            x,y=p.exterior.xy; ax.fill(x,y,color=col,alpha=a,lw=0)
            for h in p.interiors:
                x,y=h.xy; ax.fill(x,y,color='white',alpha=1,lw=0)
def view(T,B,D,cx,cy,r,fn,labels=()):
    win=box(cx-r,cy-r,cx+r,cy+r)
    fig,axs=plt.subplots(1,2,figsize=(18,9))
    for ax,L,col,name in ((axs[0],T,'#d0703a','TOP'),(axs[1],B,'#3a70d0','BOTTOM')):
        draw(ax,[g.intersection(win) for g in L if g.intersects(win)],col,.85)
        for x,y,d in D:
            if abs(x-cx)<r and abs(y-cy)<r: ax.add_patch(plt.Circle((x,y),d/2,color='k'))
        for t,x,y in labels: ax.text(x,y,t,fontsize=9,ha='center',color='g',weight='bold')
        ax.set_xlim(cx-r,cx+r);ax.set_ylim(cy-r,cy+r);ax.set_aspect('equal');ax.grid(alpha=.3);ax.set_title(name)
    plt.savefig(fn,dpi=70,bbox_inches='tight')
