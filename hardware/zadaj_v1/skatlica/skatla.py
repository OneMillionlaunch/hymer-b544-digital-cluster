# Škatlica za zadnjo enoto Hymer_ZADAJ_V1 (plošča 138 x 63,5 mm). Dva kosa: dno s stebrički in pokrov. Mere v mm, z = višina od mize.
import numpy as np, greedy as G, pickle, sys
sys.path.insert(0,'/home/claude/zadaj1'); import design as D
R=0.25
BW,BH=D.BW,D.BH; CL=0.6; W=2.0; F=2.0; PST=4.0; PCB=1.6; NAD=12.6
ZB=F+PST; ZT=ZB+PCB; ZW=ZT+NAD; LT=2.0            # spodnja/zgornja ploskev plošče, vrh stene, debelina pokrova
X0,X1,Y0,Y1=-CL-W,BW+CL+W,-CL-W,BH+CL+W
HOLES=D.holes25
OKNO=(5.0,BW-1.5,ZT+1.0)                            # odprtina za žice ob sponkah: x od, x do, od višine
BOSS=[(X0-4.0,10.0),(X1+4.0,10.0)]                  # stebra za vijaka pokrova (M3 samorezni, luknja 2,6)
EAR=[(X0-7.0,34.0),(X1+7.0,34.0)]                   # ušesi za pritrditev na steno (luknja 4,2)
USB=(52.07,12.7,13.5,8.5); LED=(104.14,17.145)
def grid(z0,z1,m=16.0):
    xs=np.arange(X0-m,X1+m,R)+R/2; ys=np.arange(Y0-2,Y1+2,R)+R/2; zs=np.arange(z0,z1,R)+R/2
    X,Y=np.meshgrid(xs,ys,indexing='ij'); return xs,ys,zs,X,Y
def rr(px,py,hx,hy,r):
    qx=np.abs(px)-(hx-r); qy=np.abs(py)-(hy-r)
    return np.sqrt(np.maximum(qx,0)**2+np.maximum(qy,0)**2)+np.minimum(np.maximum(qx,qy),0)-r
CX,CY=(X0+X1)/2,(Y0+Y1)/2; HX,HY=(X1-X0)/2,(Y1-Y0)/2
def dno():
    xs,ys,zs,X,Y=grid(0,ZW); V=np.zeros((len(xs),len(ys),len(zs)),bool)
    out=rr(X-CX,Y-CY,HX,HY,3.0)<0; inn=rr(X-CX,Y-CY,HX-W,HY-W,1.5)<0
    okno=(X>OKNO[0])&(X<OKNO[1])&(Y>Y1-W-0.5)
    ear=np.zeros_like(X,bool); earh=np.zeros_like(X,bool); boss=np.zeros_like(X,bool); bossh=np.zeros_like(X,bool)
    for ex,ey in EAR:
        ear|=rr(X-(ex+(3.5 if ex<CX else -3.5)),Y-ey,8.0,8.0,3.0)<0; earh|=(X-ex)**2+(Y-ey)**2<2.1**2
    for bx,by in BOSS:
        boss|=rr(X-(bx+(2.0 if bx<CX else -2.0)),Y-by,6.0,4.5,2.0)<0; bossh|=(X-bx)**2+(Y-by)**2<1.3**2
    for k,z in enumerate(zs):
        s=out&~inn if z>=F else out.copy()
        if z<3.0: s|=ear
        s&=~earh
        s|=boss&~out
        if z>=ZW-13.0: s&=~bossh
        if z>=OKNO[2]: s&=~okno
        if F<=z<ZB:
            for hx,hy in HOLES: s|=((X-hx)**2+(Y-hy)**2<3.2**2)
        if F<=z<F+1.5:
            for hx,hy in HOLES: s|=((X-hx)**2+(Y-hy)**2<(4.4-(z-F)*0.8)**2)
        if z>=0.6:                                   # luknja 2,1 za vijak M2,5 x 6 (0,6 mm dna ostane zaprtega)
            for hx,hy in HOLES: s&=~((X-hx)**2+(Y-hy)**2<1.05**2)
        V[:,:,k]=s
    return xs,ys,zs,V
def pokrov():
    """Narisan v legi na škatli (z od ZW-3 do ZW+LT); za tisk se obrne."""
    LIP=3.0
    xs,ys,zs,X,Y=grid(OKNO[2]+7.0,ZW+LT); V=np.zeros((len(xs),len(ys),len(zs)),bool)
    out=rr(X-CX,Y-CY,HX,HY,3.0)<0
    lipo=rr(X-CX,Y-CY,HX-W-0.25,HY-W-0.25,1.3)<0; lipi=rr(X-CX,Y-CY,HX-W-0.25-1.4,HY-W-0.25-1.4,0.8)<0
    tab=np.zeros_like(X,bool); tabh=np.zeros_like(X,bool)
    for bx,by in BOSS:
        tab|=rr(X-(bx+(2.0 if bx<CX else -2.0)),Y-by,6.0,4.5,2.0)<0; tabh|=(X-bx)**2+(Y-by)**2<1.75**2
    krilo=(X>OKNO[0]+0.3)&(X<OKNO[1]-0.3)&(Y>Y1-W)&out                 # krilo nad odprtino za žice (zapre steno do okna)
    usb=rr(X-USB[0],Y-USB[1],USB[2]/2,USB[3]/2,2.5)<0; led=(X-LED[0])**2+(Y-LED[1])**2<1.6**2
    for k,z in enumerate(zs):
        if z>=ZW: s=(out|tab)&~tabh&~usb&~led
        else:
            s=np.zeros_like(X,bool)
            if z>=ZW-LIP: s|=lipo&~lipi&~((Y>Y1-W-2.5)&(X>OKNO[0]-1)&(X<OKNO[1]+1))
            s|=krilo
        V[:,:,k]=s
    return xs,ys,zs,V
if __name__=='__main__':
    from scipy import ndimage
    out={}
    for n,f in (('dno',dno),('pokrov',pokrov)):
        xs,ys,zs,V=f(); print(n,'kosov',ndimage.label(V)[1],'cm3',round(V.sum()*R**3/1000,1))
        T=np.array(G.mesh(V,(xs[0]-R/2,ys[0]-R/2,zs[0]-R/2),R),float); out[n]=T
        np.save(n+'.npy',V); pickle.dump((xs,ys,zs),open(n+'_grid.pkl','wb'))
        P=T.reshape(-1,3); print('   mere %.1f x %.1f x %.1f'%tuple(np.ptp(P,0)),len(T),'trikotnikov')
    pickle.dump(out,open('mesh.pkl','wb'))
    T=out['dno'].copy(); T-=T.reshape(-1,3).min(0); G.write('Hymer_ZADAJ_skatlica_dno.stl',T,b'Hymer zadaj dno')
    T=out['pokrov'].copy(); T[:,:,2]*=-1; T=T[:,::-1,:]; T-=T.reshape(-1,3).min(0); G.write('Hymer_ZADAJ_skatlica_pokrov.stl',T,b'Hymer zadaj pokrov')
