import numpy as np, json, math, os, sys
from PIL import Image, ImageDraw
from scipy import ndimage
OUT=sys.argv[1]
CREAM='#f4ecd8'; AMBER='#f7a51c'

import cv2
STD=['smer','poz','dolge','megle','utrip','svecke','voda','zstek','bat','olje','temp','gorivo','zavore','filter']
SRC='/home/claude/hymer-b544-digital-cluster/pi/teme/arcs'
def std_lucke(bg, odstrani, cy, x0, x1, h, Y0):
    """odstrani AI lučke (maska), nariše vseh 14 standardnih (retro simboli) ugasnjenih v ozadje, vrne slike prižganih"""
    if odstrani is not None:
        bg=cv2.inpaint(bg.astype(np.uint8),odstrani.astype(np.uint8)*255,7,cv2.INPAINT_TELEA).astype(int)
    imgs=[]
    for k in STD:
        im=Image.open(f'{SRC}/l_{k}.png').convert('RGBA'); bb=im.getbbox(); im=im.crop(bb)
        im=im.resize((max(1,round(im.size[0]*h/im.size[1])),h),Image.LANCZOS); imgs.append((k,im))
    korak=(x1-x0)/(len(STD)-1); L={}
    B=Image.fromarray(bg.astype(np.uint8)).convert('RGBA')
    for i,(k,im) in enumerate(imgs):
        cx=x0+i*korak; x=int(round(cx-im.size[0]/2)); y=int(round(cy-im.size[1]/2))
        a=np.array(im).astype(float); a[...,:3]*=0.22; dim=Image.fromarray(a.astype(np.uint8),'RGBA')
        B.alpha_composite(dim,(x,y)); L[k]=[x,y-Y0,im]
    return np.array(B.convert('RGB')).astype(int),L
def maska_barv(im, y0, y1):
    sat=im.max(axis=2)-im.min(axis=2); m=(sat>60)&(im.max(axis=2)>90)
    m[:y0]=0; m[y1:]=0
    return ndimage.binary_dilation(m,iterations=5)
def rgba(arr, a): return Image.fromarray(np.dstack([arr.astype(np.uint8),(np.clip(a,0,1)*255).astype(np.uint8)]),'RGBA')
def lucke(im, boxes, y0):
    bg=im.copy(); L={}
    for ime,(x1,y1,x2,y2) in boxes.items():
        x1-=6;y1-=6;x2+=6;y2+=6
        kos=im[y1:y2,x1:x2].astype(float)
        L[ime]=[x1,y1-y0,rgba(kos,(kos.max(axis=2)-25)/120.0)]
        lum=kos.max(axis=2)*0.2
        bg[y1:y2,x1:x2]=np.stack([lum,lum,lum*1.05],-1).astype(int)
    return bg,L
def igla(rt, rb, sir, barva, pad=6):
    H=rt+pad; W=sir+2*pad; s=4
    im=Image.new('RGBA',(W*s,H*s),(0,0,0,0)); d=ImageDraw.Draw(im)
    d.line((W*s/2,pad*s,W*s/2,(H-rb)*s),fill=barva,width=sir*s)
    for y in (pad,H-rb): d.ellipse((W*s/2-sir*s/2,y*s-sir*s/2,W*s/2+sir*s/2,y*s+sir*s/2),fill=barva)
    return im.resize((W,H),Image.LANCZOS),[W/2,H]
def shrani(mapa, bg, L, T, extra={}):
    os.makedirs(mapa,exist_ok=True)
    Image.fromarray(bg.astype(np.uint8)).save(f'{mapa}/ozadje.png')
    T['lucke']={}
    for k,(x,y,img) in L.items(): img.save(f'{mapa}/l_{k}.png'); T['lucke'][k]=[x,y]
    for n,img in extra.items(): img.save(f'{mapa}/{n}')
    json.dump(T,open(f'{mapa}/tema.json','w'),indent=1,ensure_ascii=False)

# ---------------- TEMA A: vodoravni lok ----------------
Y0=95
A=np.array(Image.open('/mnt/user-data/uploads/be706166-image.png').convert('RGB')).astype(int)[Y0:Y0+620]
Afull=np.array(Image.open('/mnt/user-data/uploads/be706166-image.png').convert('RGB')).astype(int)
bg,L=std_lucke(Afull, maska_barv(Afull,615,722), 667, 160, 1890, 58, Y0)
# --- obrati: AI črtice ne ustrezajo številkam, zato jih nadomestim s svojimi pod vsako številko ---
PR=(235.3,466.3)
ob=Afull[195:300,55:430]; m=(ob.max(axis=2)>60); bg[195:300,55:430][m]=0
lbl=[(72.5,158),(143,147.5),(210.5,146),(273,146.5),(338,147.5),(406,157.5)]
rp_ang=[math.degrees(math.atan2(x-PR[0],PR[1]-y)) for x,y in lbl]
sc=4; tk=Image.new('RGBA',(375*sc,120*sc),(0,0,0,0)); d=ImageDraw.Draw(tk)
def crt(ang,r0,r1,w,c):
    t=math.radians(ang); P=lambda r:((PR[0]+r*math.sin(t)-55)*sc,(PR[1]-r*math.cos(t)-180)*sc)
    d.line((*P(r0),*P(r1)),fill=c,width=int(w*sc))
for i in range(11):
    v=i/2; a=np.interp(v,range(6),rp_ang)
    crt(a,(196 if i%2==0 else 222),262,(9 if i%2==0 else 5),('#ff2a1a' if v>=4.5 else CREAM))
tk=tk.resize((375,120),Image.LANCZOS); bgi=Image.fromarray(bg.astype(np.uint8)); bgi.paste(tk,(55,180),tk); bg=np.array(bgi).astype(int)
# --- hitrost: zunanji konci črtic -> pokrov, ki skrije kazalec nad črticami ---
PS=(1034.4,821.5)
w_=Afull.min(axis=2)>150; sub=w_[235:395,520:1600]; lab,n=ndimage.label(sub); kon=[]
for i in range(1,n+1):
    yy,xx=np.where(lab==i)
    if len(yy)<150: continue
    X=xx+520;Y=yy+235; r=np.hypot(X-PS[0],Y-PS[1]); j=r.argmax()
    kon.append((math.degrees(math.atan2(X[j]-PS[0],PS[1]-Y[j])),r[j]))
kon.sort(); ka=np.array([k[0] for k in kon]); kr=np.array([k[1] for k in kon])
bg=bg[Y0:Y0+620]
iz=[470,95,1680,398]
yy,xx=np.mgrid[iz[1]:iz[3],iz[0]:iz[2]]
ang=np.degrees(np.arctan2(xx-PS[0],PS[1]-(yy+Y0))); rr=np.hypot(xx-PS[0],(yy+Y0)-PS[1])
rlim=np.interp(ang,ka,kr)-2
alpha=np.clip(rr-rlim,0,1)
pok=rgba(bg[iz[1]:iz[3],iz[0]:iz[2]],alpha)
print('konci',len(kon),kr.min().round(),kr.max().round())
# kazalca
sp_ang=[-40.69,-35.02,-29.31,-23.21,-17.07,-10.59,-3.98,2.72,9.41,16.06,22.5,28.47,34.14,39.12,44.13]
nsp,osp=igla(int(kr.max())+10,335,7,'#ff6a14'); nrp,orp=igla(262,118,5,'#ff6a14')
# gorivo: 6 segmentov, prižgani = jantar
fs=np.zeros((620,2048),bool); g=Afull[Y0:Y0+620]
segm=(g.max(axis=2)>45)&(g.max(axis=2)-g.min(axis=2)<30)&(g.max(axis=2)<140); segm[:,:1780]=0; segm[:120]=0; segm[200:]=0
lab,n=ndimage.label(segm); S=sorted([s for s in ndimage.find_objects(lab) if (s[0].stop-s[0].start)>20],key=lambda s:s[1].start)
fx0=S[0][1].start; fy0=min(s[0].start for s in S); fx1=S[-1][1].stop; fy1=max(s[0].stop for s in S)
st=Image.new('RGBA',(fx1-fx0,fy1-fy0),(0,0,0,0)); d=ImageDraw.Draw(st)
for s in S: d.rounded_rectangle((s[1].start-fx0,s[0].start-fy0,s[1].stop-fx0-1,s[0].stop-fy0-1),radius=3,fill=AMBER)
meje=[0]+[s[1].stop-fx0 for s in S]
print('A gorivo',len(S),fx0,fy0,meje)
T={"tema":"lok","vrsta":"plasti","plasti":True,"velikost":[2048,620],"merilo":1.6,
 "kazalci":[
  {"kljuc":"speed","deli":1,"slika":"kazalec.png","os_slike":osp,"os":[1034.4,821.5-Y0],"ref":270,
   "kot":{"a0":270+float(ka[0]),"razpon":float(ka[-1]-ka[0]),"omeji":1.0,"tabela":[[v*10,270+float(a)] for v,a in enumerate(ka)]},"izrez":[470,95,1680,398]},
  {"kljuc":"rpm","deli":1,"slika":"kazalec_m.png","os_slike":orp,"os":[235.3,466.3-Y0],"ref":270,
   "kot":{"a0":270+rp_ang[0],"razpon":rp_ang[-1]-rp_ang[0],"omeji":1.0,"tabela":[[v,270+a] for v,a in enumerate(rp_ang)]},"izrez":[40,85,440,200]}],
 "pokrovi":[{"slika":"pokrov.png","x":iz[0],"y":iz[1]}],
 "napisi":[
  {"kljuc":"trip_km","cx":428,"by":467-Y0,"px":46,"barva":CREAM,"krepko":True,"por":"d"},
  {"kljuc":"odo_t","cx":428,"by":555-Y0,"px":40,"barva":CREAM,"krepko":True,"por":"d"},
  {"kljuc":"tempC","cx":2010,"by":176-Y0,"px":50,"barva":CREAM,"krepko":True,"por":"d"},
  {"kljuc":"volt_v","cx":2010,"by":410-Y0,"px":50,"barva":CREAM,"krepko":True,"por":"d"},
  {"kljuc":"zunaj_c","cx":2010,"by":536-Y0,"px":50,"barva":CREAM,"krepko":True,"por":"d"}],
 "stolpci":[{"kljuc":"fuel","deli":1,"slika":"s_fuel.png","x":fx0,"y":fy0,"meje":meje}],
 "stevilke":[{"kljuc":"speed","cx":1035,"by":563-Y0,"px":74,"barva":CREAM,"krepko":True,"mest":3,"enota":{"b":"km/h","px":40,"dx":14}}]}
shrani(f'{OUT}/lok',bg,L,T,{'kazalec.png':nsp,'kazalec_m.png':nrp,'s_fuel.png':st,'pokrov.png':pok})

# ---------------- TEMA B: trak obratov ----------------
Y0=38; H=686
Bf=np.array(Image.open('/mnt/user-data/uploads/6d97e983-image.png').convert('RGB')).astype(int)
bg,L=std_lucke(Bf, maska_barv(Bf,28,114), 72, 90, 1960, 56, Y0)
# trak: sivi in rdeči segmenti
sat=Bf.max(axis=2)-Bf.min(axis=2)
wh=ndimage.binary_dilation(Bf.min(axis=2)>150,iterations=3)
gr=(Bf.max(axis=2)>40)&(sat<35)&(Bf.max(axis=2)<150)&~wh
rd=(Bf[...,0]>150)&(Bf[...,1]<90)
rib=(gr|rd); rib[:115]=0; rib[300:]=0
lab,n=ndimage.label(rib); keep=np.zeros_like(rib)
for i,s in enumerate(ndimage.find_objects(lab)):
    if (s[0].stop-s[0].start)>=8 and (s[1].stop-s[1].start)>=4: keep[s]|=(lab[s]==i+1)
ys,xs=np.where(keep); rx0,rx1,ry0,ry1=xs.min(),xs.max()+1,ys.min(),ys.max()+1
sub=Bf[ry0:ry1,rx0:rx1].astype(float); k=keep[ry0:ry1,rx0:rx1]; kr=rd[ry0:ry1,rx0:rx1]&k
lit=np.zeros_like(sub); lit[...]=[244,236,216]; lit[kr]=[255,58,42]
a=np.where(k,np.clip((sub.max(axis=2)-20)/60.0,0,1),0)
ribim=rgba(lit,a)
# meje: obrati 0..5 po 0,1 (51 vrednosti); x iz oznak, zaokroženo na konec segmenta
tx=[83,483,857,1230,1603,1965]
col=k.any(axis=0); ends=[i+1 for i in range(len(col)-1) if col[i] and not col[i+1]]+[len(col)]
meje=[0]
for j in range(1,51):
    x=np.interp(j/10.0,range(6),tx)-rx0
    e=min(ends,key=lambda q:abs(q-x)); meje.append(int(max(e,meje[-1])))
print('B trak',rx0,ry0,rx1,ry1,'segm',len(ends))
# gorivo 8
F=[(293,324),(332,363),(371,402),(411,442),(450,481),(490,520),(529,560),(569,600)]
st=Image.new('RGBA',(600-293,529-480),(0,0,0,0)); d=ImageDraw.Draw(st)
for x0,x1_ in F: d.rectangle((x0-293,0,x1_-293-1,48),fill=AMBER)
bg=bg[Y0:Y0+H]
T={"tema":"trak","vrsta":"plasti","plasti":True,"velikost":[2048,H],"merilo":1.6,"kazalci":[],"pokrovi":[],
 "napisi":[
  {"kljuc":"tempC","cx":612,"by":628-Y0,"px":62,"barva":AMBER,"krepko":True,"por":"d"},
  {"kljuc":"volt_v","cx":1960,"by":520-Y0,"px":62,"barva":AMBER,"krepko":True,"por":"d"},
  {"kljuc":"trip_km","cx":1975,"by":630-Y0,"px":62,"barva":AMBER,"krepko":True,"por":"d"}],
 "stolpci":[{"kljuc":"rpm","deli":5,"slika":"s_rpm.png","x":int(rx0),"y":int(ry0-Y0),"meje":meje},
            {"kljuc":"fuel","deli":1,"slika":"s_fuel.png","x":293,"y":480-Y0,"meje":[0]+[q[1]-293 for q in F]}],
 "stevilke":[{"kljuc":"speed","cx":1024,"by":640-Y0,"px":300,"barva":CREAM,"krepko":True,"mest":3}]}
shrani(f'{OUT}/trak',bg,L,T,{'s_rpm.png':ribim,'s_fuel.png':st})

# ---------------- TEMA C: kamper ----------------
Y0=28; H=690
Cf=np.array(Image.open('/mnt/user-data/uploads/8025259d-image.png').convert('RGB')).astype(int)
bg,L=std_lucke(Cf, maska_barv(Cf,620,722), 668, 160, 1890, 58, Y0)
bg=bg[Y0:Y0+H]
PSc=(335,325-Y0); PRc=(1712,325-Y0)
def gumb(P,r=42):
    x0,y0_=int(P[0]-r),int(P[1]-r); k=bg[y0_:y0_+2*r,x0:x0+2*r].astype(float)
    yy,xx=np.mgrid[0:2*r,0:2*r]; a=np.clip(r-0.5-np.hypot(xx-r+0.5,yy-r+0.5),0,1)
    return rgba(k,a),x0,y0_
gs,gsx,gsy=gumb(PSc); gr,grx,gry=gumb(PRc)
nC,oC=igla(226,24,7,'#ff6a14')
F=[(725,756),(762,793),(799,830),(836,867),(873,904),(912,945)]
st=Image.new('RGBA',(945-725,36),(0,0,0,0)); d=ImageDraw.Draw(st)
for a_,b_ in F: d.rectangle((a_-725,0,b_-725-1,35),fill=AMBER)
T={"tema":"kamper","vrsta":"plasti","plasti":True,"velikost":[2048,H],"merilo":1.6,
 "kazalci":[
  {"kljuc":"speed","deli":140,"slika":"kazalec.png","os_slike":oC,"os":list(PSc),"ref":270,"kot":{"a0":270-122.0,"razpon":243.5,"omeji":1.0}},
  {"kljuc":"rpm","deli":5,"slika":"kazalec.png","os_slike":oC,"os":list(PRc),"ref":270,"kot":{"a0":270-114.7,"razpon":229.4,"omeji":1.0}}],
 "pokrovi":[{"slika":"gumb_s.png","x":gsx,"y":gsy},{"slika":"gumb_r.png","x":grx,"y":gry}],
 "napisi":[
  {"kljuc":"zunaj_c","cx":1005,"by":100-Y0,"px":46,"barva":CREAM,"krepko":True,"por":"d"},
  {"kljuc":"trip_km","cx":1432,"by":100-Y0,"px":46,"barva":CREAM,"krepko":True,"por":"d"},
  {"kljuc":"tempC","cx":1215,"by":575-Y0,"px":62,"barva":AMBER,"krepko":True}],
 "stolpci":[{"kljuc":"fuel","deli":1,"slika":"s_fuel.png","x":725,"y":518-Y0,"meje":[0]+[b_-725 for a_,b_ in F]}],
 "stevilke":[{"kljuc":"speed","cx":340,"by":540-Y0,"px":52,"barva":CREAM,"krepko":True,"mest":3,"enota":{"b":"km/h","px":34,"dx":12}}]}
shrani(f'{OUT}/kamper',bg,L,T,{'kazalec.png':nC,'s_fuel.png':st,'gumb_s.png':gs,'gumb_r.png':gr})
