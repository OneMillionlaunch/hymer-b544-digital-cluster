# Ohisje v6 za 12,3" zaslon (308,1 x 130 x 7,6) + plosca V5.6e (19. 12.: vrstni red vticev K4..K1 od leve, gledano od voznika) + Pi 5.  Vse mere v mm.
# X levo->desno gledano od voznika, Y navzgor, Z v globino (0 = sprednja ploskev zaslona, + proti motorju)
import numpy as np, greedy as G, pickle, sys
from scipy import ndimage
R=0.2
DW,DH,DT=308.1,130.0,7.6
PW,PH=DW+0.8,DH+0.8             # nosilna plosca = zep za zaslon
PT=2.4; ZP=DT+0.2               # plosca z ZP..ZP+PT
BW=285.09; XB=(PW-BW)/2; YO=13.0
bx=lambda x:XB+BW-x; by=lambda y:y+YO
# ===== RAZLIČICA ZA DANIELOV HYMER (19. 12.): glavnik V1 (200 x 46) v okvirjih vtičev, vmesnik V1 (100 x 100) desno, Pi 5 nad glavnikom =====
GX0=199.9                                                    # X nosilca = GX0 - x glavnika (jezički K1..K4 se ujemajo z okvirji)
POST3=[(GX0-x,YO+41.5) for x in (3.5,91.0,144.0,196.5)]      # 4 od 5 lukenj glavnika (peta bi padla na stik kosov)
V1X,V1Y=305.0,14.0; PV1=[(V1X-x,V1Y+y) for x,y in ((3.3,15.0),(3.3,55.0),(96.7,15.0),(96.7,55.0))]; HV1=8.0     # vmesnik V1, luknje 3,2
PPI=[(11.5,63.0),(60.5,63.0),(11.5,121.0),(60.5,121.0)]; HPI=26.0  # Pi 5 pokonci levo (od voznika): X 8..64, Y 39,5..124,5; USB navzdol, HDMI proti sredini, reža SD zgoraj
POST25=[]
PH_=12.0                        # visina stebrickov: pod plosco morajo priti okvirji vticev K1-K4 (13,6 mm)
SEAM=161.0; FSEAM=135.0
EARY=(PH/2-9,PH/2+9); EARX=8.0; ROBX=160.0-0.35; ROBY=67.5-0.3; HX=(PW/2-157.0,PW/2+157.0)
WIN=[(88,136,60,116),(235,290,98,120)]   # levo okno povečano 19. 12.: priključek LVDS je po sliki prodajalca približno pri X 114, Y 70
AS=[(150.0,100.0),(191.0,100.0)]   # nosilec senzorja hitrosti (dve luknji 41 mm narazen), tam kjer je bil prej Pi   # nosilec senzorja hitrosti: dve luknji 41 mm narazen (kot na prejsnjem ohisju)
TABS=[42.0,75.0,108.0]
HK=[22,70,118,148,170,200,245,290]; HKS=[25.0,105.0]
import json
KD=json.load(open('/home/claude/test_vtic/okv_v12.json'))     # preverjeni prerezi okvirjev (v12: vtici zaskocijo)
KC={k:XB+BW-(134*0.635+x0+w/2) for k,x0,w in (('K1',18.0,25.0),('K2',58.0,30.0),('K3',118.0,30.0),('K4',164.0,30.0))}   # sredisca jezickov
ZV0=PT+PH_+1.6            # lokalni z ploskve plosce z deli (V=0); V raste proti zaslonu
YT0=YO+3.0+10.0           # nicelna ravnina okvirja: 10 mm nad konico jezicka
SLOT_H=1.8; BUT=1.6
def kframe(X,V,y):
    """prerez okvirjev pri visini y; X polje, V skalar"""
    m=np.zeros_like(X,bool); e=YT0-y           # e = globina vzdolz vtikanja (0..14)
    if not (0<=V<=ZV0-PT+0.01) or not (-1.0<=e<14.0): return m
    for k,d in KD.items():
        x=X-(KC[k]-d['slot'][0]); S=d['S']; sc,sw,_=d['slot']
        slot=(np.abs(x-sc)<sw/2)&(V<SLOT_H)
        def FT(xx,vv,tooth):
            f=np.zeros_like(xx,bool)
            for rx,ry,rw,rh in d['rects']:
                top=ry+rh if ry+rh<13.3 else 99.0
                f|=(xx>=rx)&(xx<rx+rw)&(vv>=ry)&(vv<top)
            if tooth:
                tx,ty,tw,th,td=d['tooth']; f|=(xx>=tx)&(xx<tx+tw)&(vv>=ty)&(vv<ty+th)
            return f&~((np.abs(xx-sc)<sw/2)&(vv<SLOT_H))
        xmin=min(r[0] for r in d['rects'])
        but=((x>=min(xmin,0)-BUT)&(x<0))|((x>=S)&(x<S+BUT))
        if e<1.5: f=(x>=min(xmin,0)-BUT)&(x<S+BUT)&~slot                 # osnovna stena z zarezo za jezicek
        elif e<12.5: f=FT(x,V,False)|but
        elif e<13.0: f=FT(x,V,True)|but
        else:
            dd=0.15 if e<13.5 else 0.3
            f=but.copy(); g_=np.ones_like(x,bool)
            for sx in (-dd,dd):
                for sv in (-dd,dd): g_&=FT(x+sx,V+sv,True)
            f|=g_
        m|=f
    return m
def rr(px,py,hx,hy,r):
    qx=np.abs(px)-(hx-r); qy=np.abs(py)-(hy-r)
    return np.sqrt(np.maximum(qx,0)**2+np.maximum(qy,0)**2)+np.minimum(np.maximum(qx,qy),0)-r
def grid(x0,x1,y0,y1):
    xs=np.arange(x0,x1,R)+R/2; ys=np.arange(y0,y1,R)+R/2
    X,Y=np.meshgrid(xs,ys,indexing='ij'); return xs,ys,X,Y
def tabmask(X,Y,grow=0.0):
    m=np.zeros_like(X,bool)
    for yc in TABS:
        neck=(X>=SEAM-0.01)&(X<SEAM+3+grow)&(np.abs(Y-yc)<5+grow)
        head=(X>=SEAM+3-grow)&(X<SEAM+7.5+grow)&(np.abs(Y-yc)<8.5+grow)
        m|=neck|head
    return m
def edges(a,b,extra=()):
    e=set(np.round(np.arange(a,b+1e-9,R),4)); e|=set(round(float(v),4) for v in extra if a<v<b)
    return np.array(sorted(e))
def tray():
    ex=[];ez=[]
    for k,d in KD.items():
        X0=KC[k]-d['slot'][0]; sc,sw,_=d['slot']; tx,ty,tw,th,td=d['tooth']
        for rx,ry,rw,rh in d['rects']: ex+=[X0+rx,X0+rx+rw]; ez+=[ZV0-ry,ZV0-ry-rh]
        ex+=[X0+sc-sw/2,X0+sc+sw/2,X0+tx,X0+tx+tw,X0-BUT,X0+d['S'],X0+d['S']+BUT,X0+min(r[0] for r in d['rects'])-BUT]; ez+=[ZV0-SLOT_H,ZV0-ty,ZV0-ty-th]
    xe=edges(-EARX-1,PW+EARX+1,ex); ye=edges(-EARX-1,PH+EARX+1,[YT0-v for v in (1.5,12.5,13.0,13.5,14.0,-1.0)]); ze=edges(0,PT+HPI,ez)
    xs=(xe[:-1]+xe[1:])/2; ys=(ye[:-1]+ye[1:])/2; zs=(ze[:-1]+ze[1:])/2
    X,Y=np.meshgrid(xs,ys,indexing='ij')
    V=np.zeros((len(xs),len(ys),len(zs)),bool)
    d=rr(X-PW/2,Y-PH/2,PW/2,PH/2,1.0)
    plate=d<0
    for s in (-1,1):
        cx=-EARX/2+1 if s<0 else PW+EARX/2-1
        pass                                              # 19. 12. zvečer: ušes ni več, vijaka sta v robu
    # 19. 12.: naslonski rob vse naokoli (kot ušesi, iz enega kosa z nosilcem); reže za jezičke okrasnega okvirja
    # izmerjeno 19. 12.: odprtina v armaturi 310 x 125, naslon za rob 320 x 135 -> rob nosilca 319,3 x 134,4 (0,3 mm zraka)
    plate|=rr(X-PW/2,Y-PH/2,ROBX,ROBY,3.0)<0
    fdi=rr(X-PW/2,Y-PH/2,PW/2+0.2,PH/2+0.2,1.2); fdo=rr(X-PW/2,Y-PH/2,PW/2+2.2,PH/2+2.2,4.0)
    band=np.zeros_like(X,bool)
    for hx_ in HK: band|=(np.abs(X-hx_)<6.2)&(np.abs(Y-PH/2)>PH/2-3)
    for hy_ in HKS: band|=(np.abs(Y-hy_)<6.2)&(np.abs(X-PW/2)>PW/2-3)
    plate&=~((d>0)&(fdi<1.7)&band)                        # zareze v robu: tu gredo jezički držala mimo roba plošče (nič ne sega za ploščo)
    utor=(d>-0.45)&band                                   # utor v robu plošče, v katerega zaskoči izboklina jezička
    for hx in HX:
        slot=(np.abs(X-hx)<1.75)&(np.abs(Y-PH/2)<4.0)|((X-hx)**2+(Y-PH/2-4)**2<1.75**2)|((X-hx)**2+(Y-PH/2+4)**2<1.75**2)
        plate&=~slot
    for a,b,c,e in WIN: plate&=~(rr(X-(a+b)/2,Y-(c+e)/2,(b-a)/2,(e-c)/2,3.0)<0)
    rib=(d<-5.6)&(d>-8.0)&~((Y<12)&(X>10)&(X<200))
    for k,z in enumerate(zs):
        s=np.zeros_like(X,bool)
        if z<PT: s|=plate
        if 0.6<=z<1.8: s&=~utor
        elif z<PT+8.0: s|=rib
        if PT<=z<PT+PH_:
            for cx,cy in POST3: s|=(X-cx)**2+(Y-cy)**2<3.6**2
            for cx,cy in POST25: s|=(X-cx)**2+(Y-cy)**2<3.3**2
        if PT<=z<PT+3.0:                                   # prehod ob vznozju stebrickov
            for cx,cy in POST3+POST25: s|=(X-cx)**2+(Y-cy)**2<(5.6-(z-PT)*0.7)**2
        if PT<=z<PT+6.0:
            for cx,cy in AS: s|=(X-cx)**2+(Y-cy)**2<4.5**2
        for cx,cy in AS:
            s&=~((X-cx)**2+(Y-cy)**2<(3.3 if z<3.0 else 1.7)**2)   # skoznja luknja 3,4 + ugrez 6,6 x 3 s strani zaslona
        if PT<=z<ZV0:                                      # okvirji vticev K1-K4 (iz enega kosa z nosilcem)
            for j,y in enumerate(ys):
                if YT0-14.0<=y<YT0+1.0: s[:,j]|=kframe(X[:,j],ZV0-z,y)
        if PT<=z<PT+HV1:
            for cx,cy in PV1: s|=(X-cx)**2+(Y-cy)**2<3.6**2
        if PT<=z<PT+3.0:
            for cx,cy in PV1: s|=(X-cx)**2+(Y-cy)**2<(5.6-(z-PT)*0.7)**2
        if PT<=z<PT+HPI:
            for cx,cy in PPI: s|=(X-cx)**2+(Y-cy)**2<(3.4 if z>=PT+12 else 3.4+(PT+12-z)*0.22)**2      # visok stebriček, spodaj odebeljen
        if z>=PT: s&=(X>-0.3)&(X<PW+0.3)                   # nič za ploščo ne sme čez rob odprtine v armaturi (310 mm)
        if z>=PT+HV1-7.0:
            for cx,cy in PV1: s&=~((X-cx)**2+(Y-cy)**2<1.25**2)
        if z>=PT+HPI-9.0:
            for cx,cy in PPI: s&=~((X-cx)**2+(Y-cy)**2<1.05**2)
        if z>=PT+PH_-9.0:
            for cx,cy in POST3: s&=~((X-cx)**2+(Y-cy)**2<1.25**2)
            for cx,cy in POST25: s&=~((X-cx)**2+(Y-cy)**2<1.05**2)
        V[:,:,k]=s
    tm=tabmask(X,Y); tg=tabmask(X,Y,0.2)
    L=V&(((X<SEAM)|tm)[:,:,None]); Rr=V&((((X>=SEAM+0.2)&~tg))[:,:,None])
    return xe,ye,ze,L,Rr
GX=[46.0,94.0,185.0,222.0,268.0]; GY=[45.0,86.0]; GZ=(3.4,4.4); CSEAM=150.0   # mesta zaskočk pokrova (med jezički držala)
def gband(X,Y,h):
    m=np.zeros_like(X,bool)
    for gx in GX: m|=(np.abs(X-gx)<h)&(np.abs(Y-PH/2)>PH/2-3)
    for gy in GY: m|=(np.abs(Y-gy)<h)&(np.abs(X-PW/2)>PW/2-3)
    return m
def cap():
    """Črn okrasni pokrov: natakne se na koncu čez sivo držalo in rob nosilca, skrije vijaka. Drži ga 14 zaskočk v utorih držala."""
    c=0.2; T=2.0; FT=1.4; Z0=-2.0-FT; CXH=161.2; CYH=PH/2+c+T+0.25+1.2; ZK=2.0     # zunanja mera 322,4 x 138,1; krilo sega do 5,8 mm pred naslon
    xs,ys,X,Y=grid(PW/2-CXH-1,PW/2+CXH+1,PH/2-CYH-1,PH/2+CYH+1); zs=np.arange(Z0,4.8,R)+R/2
    V=np.zeros((len(xs),len(ys),len(zs)),bool)
    do=rr(X-PW/2,Y-PH/2,PW/2+c+T,PH/2+c+T,4.0)
    dc=rr(X-PW/2,Y-PH/2,CXH,CYH,5.0)
    op=rr(X-PW/2,Y-PH/2,PW/2-3.2,PH/2-3.2,2.0)
    fing=gband(X,Y,10.0); bump=gband(X,Y,4.0)
    for k,z in enumerate(zs):
        s=np.zeros_like(X,bool)
        if z<ZK: s|=(dc<0)&(dc>-1.2)                                 # krilo ob zunanjem robu
        if z<-2.0: s|=(dc<0)&(op>0)                                  # sprednja ploskev
        else:
            s|=(do>=0.25)&(do<1.25)&fing                             # prožni prsti ob steni držala
            pz=0.3*(1-abs(z-3.9)/0.5)
            if pz>0: s|=(do>=0.25-0.25-pz)&(do<0.3)&bump            # zaskočka (poševna z obeh strani: pokrov se da sneti)
        V[:,:,k]=s
    L=V&((X<CSEAM)[:,:,None]); Rr=V&((X>=CSEAM+0.2)[:,:,None])
    return xs,ys,zs,L,Rr
def frame():
    c=0.2; T=2.0; LIPZ=2.0; ZE=ZP+PT-0.2            # nič ne sega za zadnjo ploskev nosilca (tam je armatura)
    xs,ys,X,Y=grid(-7.0,PW+7.0,-c-T-1,PH+c+T+1); zs=np.arange(-LIPZ,ZE,R)+R/2
    V=np.zeros((len(xs),len(ys),len(zs)),bool)
    d=rr(X-PW/2,Y-PH/2,PW/2,PH/2,1.0)                  # <0 znotraj zepa
    do=rr(X-PW/2,Y-PH/2,PW/2+c+T,PH/2+c+T,4.0)         # zunanji obris
    di=rr(X-PW/2,Y-PH/2,PW/2+c,PH/2+c,1.2)             # notranja stena oboda
    op=rr(X-PW/2,Y-PH/2,PW/2-2.8,PH/2-2.8,2.0)         # odprtina spredaj
    hk=np.zeros_like(X,bool); sl=np.zeros_like(X,bool)
    for hx in HK:
        for top in (0,1):
            side=(Y>PH/2) if top else (Y<PH/2)
            hk|=(np.abs(X-hx)<5.0)&side&(np.abs(Y-PH/2)>PH/2-3)
            sl|=(np.abs(np.abs(X-hx)-5.5)<0.5)&side&(np.abs(Y-PH/2)>PH/2-0.5)
    for hy in HKS:
        for right in (0,1):
            side=(X>PW/2) if right else (X<PW/2)
            hk|=(np.abs(Y-hy)<5.0)&side&(np.abs(X-PW/2)>PW/2-3)
            sl|=(np.abs(np.abs(Y-hy)-5.5)<0.5)&side&(np.abs(X-PW/2)>PW/2-0.5)
    ear=(np.abs(Y-PH/2)<9.6)&((X<1)|(X>PW-1))
    hkb=np.zeros_like(X,bool)                           # pas izbokline (ožji od jezička)
    for hx in HK: hkb|=(np.abs(X-hx)<4.0)&(np.abs(Y-PH/2)>PH/2-3)
    for hy in HKS: hkb|=(np.abs(Y-hy)<4.0)&(np.abs(X-PW/2)>PW/2-3)
    # ušesi držala: ležita na robu nosilca, vijak v armaturo gre skozi oba -> držalo in nosilec stisne isti vijak
    eart=(np.abs(Y-PH/2)<11.0)&(((X>-4.9)&(X<-0.2))|((X<PW+4.9)&(X>PW+0.2)))
    for hx in HX: eart&=~((np.abs(X-hx)<1.75)&(np.abs(Y-PH/2)<4.0)|((X-hx)**2+(Y-PH/2-4)**2<1.75**2)|((X-hx)**2+(Y-PH/2+4)**2<1.75**2))
    for k,z in enumerate(zs):
        if z<0:
            zz=z+LIPZ; ins=1.5-np.sqrt(max(1.5**2-(1.5-zz)**2,0)) if zz<1.5 else 0.0
            s=(do<-ins)&(op>0)&~ear
        else:
            s=(do<0)&(di>0)
            if z>=1.0: s&=~sl
            s&=~ear
            if GZ[0]<=z<GZ[1]: s&=~((do>-0.45)&gband(X,Y,6.0))     # utori za zaskočke črnega pokrova
            if ZP-2.0<=z<ZP-0.2: s|=eart
        if z>=ZP-0.2:                                   # ob robu plošče samo jezički (1,2 mm) z izboklino, ki zaskoči v utor v robu
            s=hk&(di>=0.05)&(di<1.25)
            pz=0.3*(1-abs(z-(ZP+1.2))/0.5)
            if pz>0: s|=hkb&(di>=-0.2-pz)&(di<0.1)
        V[:,:,k]=s
    L=V&((X<FSEAM)[:,:,None]); Rr=V&((X>=FSEAM+0.2)[:,:,None])
    return xs,ys,zs,L,Rr
def spacer():
    xs,ys,X,Y=grid(-4,4,-4,4); zs=np.arange(0,11.0,R)+R/2
    s=(X**2+Y**2<3.0**2)&~(X**2+Y**2<1.5**2)
    return xs,ys,zs,np.repeat(s[:,:,None],len(zs),axis=2)
if __name__=='__main__':
    out={}
    xe,ye,ze,L,Rr=tray()
    vol=np.diff(xe)[:,None,None]*np.diff(ye)[None,:,None]*np.diff(ze)[None,None,:]
    for n,V in (('nosilec_L',L),('nosilec_D',Rr)):
        print(n,'kosov',ndimage.label(V)[1],'cm3',round((V*vol).sum()/1000,1),flush=True)
        out[n]=G.mesh_rect(V,xe,ye,ze)
    np.save('trayL.npy',L); np.save('trayR.npy',Rr); pickle.dump((xe,ye,ze),open('traygrid.pkl','wb'))
    xs,ys,zs,L,Rr=frame()
    for n,V in (('okvir_L',L),('okvir_D',Rr)):
        print(n,'kosov',ndimage.label(V)[1],'cm3',round(V.sum()*R**3/1000,1),flush=True)
        T=G.mesh(V,(xs[0]-R/2,ys[0]-R/2,zs[0]-R/2),R); out[n]=T
    np.save('frameL.npy',L); np.save('frameR.npy',Rr); pickle.dump((xs,ys,zs),open('framegrid.pkl','wb'))
    xs,ys,zs,L,Rr=cap()
    for n,V in (('pokrov_L',L),('pokrov_D',Rr)):
        print(n,'kosov',ndimage.label(V)[1],'cm3',round(V.sum()*R**3/1000,1),flush=True)
        out[n]=G.mesh(V,(xs[0]-R/2,ys[0]-R/2,zs[0]-R/2),R)
    np.save('capL.npy',L); np.save('capR.npy',Rr); pickle.dump((xs,ys,zs),open('capgrid.pkl','wb'))
    xs,ys,zs,V=spacer(); out['distancnik']=G.mesh(V,(xs[0]-R/2,ys[0]-R/2,0),R)
    pickle.dump(out,open('mesh.pkl','wb'))
    for n,T in out.items(): print(n,len(T),'trikotnikov',np.array(T).reshape(-1,3).min(0).round(1),np.array(T).reshape(-1,3).max(0).round(1))
