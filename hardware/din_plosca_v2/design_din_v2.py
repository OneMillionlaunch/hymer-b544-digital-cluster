# Hymer ploscica 1 DIN – vezje V2, 28. 12. 2026 (JLCPCB, 1,6 mm, 2 sloja). Mere v mm, izhodisce levo spodaj; pogled z zgornje strani = pogled od spredaj.
# Zgornja stran (deli) gleda proti sprednji plosci okvirja; prikljucka J1 (ploscati kabel) in J2 (USB do Pi-ja) sta na SPODNJI strani (gledata nazaj).
# Okvir: okvir.py (ZPCB = 10 mm za sprednjo ploskvijo). Lega v okvirju: vezje (0,0) = okvir (7,6).
G=0.635
BW,BH=174.0,46.0
NX,NY=int(BW/G)+2,int(BH/G)+2
YB=0.0; FY0=FY1=0.0; EXT=(0.0,0.0,0.0); fingers=[]; holes=[]; keepouts=[]; cutouts=[]
holes25=[(5.0,4.0),(5.0,42.0),(169.0,4.0),(169.0,42.0)]          # vijaki M2,5 v stebricke okvirja
parts=[]; pads=[]; silk=[]; outlines=[]
XO=[0.0]
def snap(v): return round(v/G)*G
def P(ref,pin,x,y,net,shape='C',w=1.7,h=None,layers='TB',hole=1.0,zone=False):
    pads.append(dict(zone=zone,ref=ref,pin=str(pin),x=x,y=y,shape=shape,w=w,h=h if h else w,layers=layers,hole=hole if layers=='TB' else 0,net=net))
def part(ref,val,lcsc,fp,x,y,rot=0,tht=False,side='Top'): parts.append(dict(ref=ref,val=val,lcsc=lcsc,fp=fp,x=x,y=y,rot=rot,tht=tht,side=side))
def label(t,x,y,s=0.9,rot=0): silk.append((t,x,y,s,rot))
def box(x0,y0,x1,y1): outlines.append((x0,y0,x1,y1))
def in_ext(x,y,m=0.0): return False
def inside(x,y,m=0.0): return m<=x<=BW-m and m<=y<=BH-m
def outline_poly(): return [(0,0),(BW,0),(BW,BH),(0,BH)]
def ZONE(net,x0,y0,x1,y1):
    P('Z'+net,len([p for p in pads if p['ref']=='Z'+net])+1,(x0+x1)/2,(y0+y1)/2,net,'R',x1-x0,y1-y0,'T',0,zone=True)
def R0805(ref,val,lcsc,x,y,n1,n2):                      # vodoravno, nozica 1 levo
    d=0.9525; P(ref,1,x-d,y,n1,'R',1.0,1.25,'T'); P(ref,2,x+d,y,n2,'R',1.0,1.25,'T'); part(ref,val,lcsc,'0805',x,y,0)
def R0805V(ref,val,lcsc,x,y,n1,n2):                     # navpicno, nozica 1 zgoraj
    d=0.9525; P(ref,1,x,y+d,n1,'R',1.25,1.0,'T'); P(ref,2,x,y-d,n2,'R',1.25,1.0,'T'); part(ref,val,lcsc,'0805',x,y,90)
def C1206(ref,val,lcsc,x,y,n1,n2):                      # navpicno, nozica 1 zgoraj
    P(ref,1,x,y+1.5,n1,'R',1.8,1.15,'T'); P(ref,2,x,y-1.5,n2,'R',1.8,1.15,'T'); part(ref,val,lcsc,'1206',x,y,90); box(x-1.1,y-2.2,x+1.1,y+2.2)
def LED_R(ref,x,y,n1,n2):                               # rdeca C84256 (odtis LED0805-RD: nozica 1 levo pri zasuku 0)
    P(ref,1,x-1.1,y,n1,'R',1.0,1.25,'T'); P(ref,2,x+1.1,y,n2,'R',1.0,1.25,'T'); part(ref,'LED rdeča 0805','C84256','LED0805',x,y,0)
def LED_B(ref,val,lcsc,x,y,n1,n2):                      # rumena C2296 / bela C34499 (odtis LED0805-R-RD: nozica 1 DESNO pri zasuku 0)
    P(ref,1,x+1.05,y,n1,'R',1.0,1.4,'T'); P(ref,2,x-1.05,y,n2,'R',1.0,1.4,'T'); part(ref,val,lcsc,'LED0805',x,y,0)

# ---------- lucke z znaki: upor s +5 V, dve LED vzporedno v nasprotnih smereh (ena sveti ne glede na oznako polov v knjiznici) ----------
IKONE=[(85.0,'OLJE','L1','r'),(101.0,'AKU','L2','r'),(117.0,'SVECKE','L3','y'),(133.0,'TEMP','L4','r'),(69.0,'REZERVA','L5','y')]
for i,(x,ime,net,barva) in enumerate(IKONE):
    a=f'A{i+1}'
    R0805(f'R{i+1}','470 Ω','C17710',x,12.2,'V5',a)
    if barva=='r': LED_R(f'D{2*i+1}',x,17.2,a,net); LED_R(f'D{2*i+2}',x,14.8,net,a)
    else: LED_B(f'D{2*i+1}','LED rumena 0805','C2296',x,17.2,a,net); LED_B(f'D{2*i+2}','LED rumena 0805','C2296',x,14.8,net,a)
    label(ime,x,8.6,0.7)
# ---------- osvetlitev okna: 6 mest, belo ----------
for i,x in enumerate((42.0,60.0,78.0,96.0,114.0,132.0)):
    a=f'W{i+1}'
    R0805(f'R{11+i}','470 Ω','C17710',x,36.8,'V5',a)
    LED_B(f'D{11+2*i}','LED bela 0805','C34499',x,42.0,a,'LW'); LED_B(f'D{12+2*i}','LED bela 0805','C34499',x,39.6,'LW',a)
# ---------- V2: bela osvetlitev oznak (ista veja LW kot napis Hymermobil) ----------
# Vsako mesto = upor + dve LED v nasprotnih smereh; sveti ena od njiju. Upori 470 ohm: 16 mest x ~3,8 mA = ~61 mA (tranzistor Q11 na glavni plosci).
_m=[0]
def BELO(xr,yr,vert,a,b):
    k=_m[0]; _m[0]+=1; n=f'W{7+k}'
    (R0805V if vert else R0805)(f'R{31+k}','470 Ω','C17710',xr,yr,'V5',n)
    LED_B(f'D{31+2*k}','LED bela 0805','C34499',a[0],a[1],n,'LW'); LED_B(f'D{32+2*k}','LED bela 0805','C34499',b[0],b[1],'LW',n)
BELO(11.0,27.5,False,(11.0,32.4),(11.0,30.0))                       # znak za vklop
BELO(45.085,31.2,False,(39.5,31.2),(39.5,28.8))                     # puscica levo
BELO(45.085,28.8,False,(50.7,28.8),(50.7,31.2))                     # puscica desno
BELO(163.1,41.75,False,(159.0,42.95),(159.0,40.55))                 # napis USB
for y,xr1,yr1,v1,xr2,yr2,v2,s_ in ((36.7,159.0,36.7,False,142.2,18.6,True,1),(25.6,159.0,25.6,False,142.2,14.6,True,1)):   # okvircek USB-A
    p=[(159.0+d,y) for d in (-6.8,-3.4,3.4,6.8)]
    if s_==1: BELO(xr1,yr1,v1,p[0],p[1]); BELO(xr2,yr2,v2,p[2],p[3])
    else: BELO(xr1,yr1,v1,p[1],p[0]); BELO(xr2,yr2,v2,p[3],p[2])
BELO(142.2,10.6,True,(153.4,18.9),(164.6,18.9))                     # okvircek USB-C: sveti vedno po diagonali
BELO(142.2,6.6,True,(164.6,10.1),(153.4,10.1))
# ---------- tipka za vklop (TS-1187A, vezana diagonalno) ----------
def BTN(ref,x,y,na,nb):
    P(ref,1,x-3.0,y+1.85,na,'R',1.2,0.9,'T'); P(ref,2,x+3.0,y+1.85,'NC_'+ref+'b','R',1.2,0.9,'T')
    P(ref,3,x-3.0,y-1.85,'NC_'+ref+'c','R',1.2,0.9,'T'); P(ref,4,x+3.0,y-1.85,nb,'R',1.2,0.9,'T')
    part(ref,'tipka TS-1187A','C318884','SW-SMD-4P 5.1x5.1',x,y,0); box(x-2.55,y-2.55,x+2.55,y+2.55)
BTN('SW1',11.0,17.0,'WAKE','GND'); label('VKLOP',11.0,12.6,0.7)
# ---------- vrtljivi dajalnik Alps EC11E18244A5 (C255515); odtis iz knjiznice JLCPCB, os = (EX, EY+0.25) ----------
EX,EY=71*G,16.75
for pin,fx,fy,net in (('A',-2.54,7.25,'ENA'),('C',0.0,7.25,'GND'),('B',2.54,7.25,'ENB'),('D',-2.54,-7.25,'ENS'),('E',2.54,-7.25,'GND')):
    P('ENC1',pin,EX+fx,EY-fy,net,'C',1.8,None,'TB',1.3)
for k,fx in enumerate((5.5,-5.5)): P('ENC1',6+k,EX+fx,EY+0.25,'GND','C',4.2,None,'TB',3.0)     # usesi ohisja: okrogla luknja namesto reze 1,5 x 3
part('ENC1','EC11E18244A5','C255515','EC11',EX,EY,0,True); box(EX-6.2,EY-6.0,EX+6.2,EY+6.5); label('GUMB',EX,EY+11.6,0.7)
R0805('C1','100 nF','C49678',37.5,6.5,'ENA','GND'); R0805('C2','100 nF','C49678',52.5,6.5,'GND','ENB'); R0805('C3','100 nF','C49678',30.5,21.0,'ENS','GND')
# ---------- J1: ploscati kabel 2x7 (C11215), na SPODNJI strani -> odtis zrcaljen po X ----------
J1X,J1Y=166*G,44*G
J1=['V5','V5','GND','GND','L1','L2','L3','L4','LW','ENA','ENB','ENS','WAKE','L5']
for n in range(14):
    fx=-7.62+2.54*(n//2); fy=1.27 if n%2==0 else -1.27
    P('J1',n+1,J1X-fx,J1Y-fy,J1[n],'R' if n==0 else 'C',1.8,None,'TB',1.1)
part('J1','IDC 2x7 2,54','C11215','IDC-2x7',J1X,J1Y,0,True,'Bottom'); box(J1X-10.2,J1Y-4.5,J1X+10.2,J1Y+4.5)
label('J1 (zadaj)',J1X,J1Y+5.4,0.7); label('1',J1X+9.6,J1Y-1.3,0.7)
# ---------- J2: USB-B pokoncen (C6081376) do Pi-ja, na SPODNJI strani -> zrcaljen po X ----------
J2X,J2Y=135.0,28.0
for pin,fx,fy,net in ((1,1.25,-1.6,'NC_VPI'),(2,-1.25,-1.6,'DM'),(3,-1.25,1.6,'DP'),(4,1.25,1.6,'GND')):
    P('J2',pin,J2X-fx,J2Y-fy,net,'R' if pin==1 else 'C',1.8,None,'TB',1.0)
for k,fx in enumerate((6.02,-6.02)): P('J2',5+k,J2X-fx,J2Y-0.9,'GND','C',3.0,None,'TB',2.3)
part('J2','USB-B pokončen','C6081376','USB-B',J2X,J2Y,0,True,'Bottom'); box(J2X-6.0,J2Y-5.5,J2X+6.0,J2Y+5.5); label('J2 USB Pi (zadaj)',J2X,J2Y-6.6,0.65)
# ---------- J3: USB-A pokoncen 10 mm (C42536), spredaj: podatki + polnjenje ----------
J3X,J3Y=159.0,31.5
for pin,fx,net in ((1,-3.5,'VA'),(2,-1.001,'DM'),(3,1.001,'DP'),(4,3.5,'GND')):
    P('J3',pin,J3X+fx,J3Y+0.751,net,'R' if pin==1 else 'C',1.524,None,'TB',0.914)
for k,fx in enumerate((-6.449,6.449)): P('J3',5+k,J3X+fx,J3Y-0.751,'GND','C',2.9,None,'TB',2.1)     # nogici ohisja: okrogla luknja namesto reze 0,6 x 2,1
part('J3','USB-A pokončen 10 mm','C42536','USB-A',J3X,J3Y,0,True); box(J3X-7.2,J3Y-2.9,J3X+7.2,J3Y+2.9)
# ---------- J4: USB-C pokoncen 10 mm (C3151749), spredaj: samo polnjenje (VBUS, GND, CC z 20 k = 1,5 A) ----------
J4X,J4Y=159.0,14.5
CA={'A1':(-2.75,'GND'),'A4':(-1.25,'VC'),'A5':(-0.75,'CC1'),'A6':(-0.25,'NC_a6'),'A7':(0.25,'NC_a7'),'A8':(0.75,'NC_a8'),'A9':(1.25,'VC'),'A12':(2.75,'GND')}
CB={'B1':(2.75,'GND'),'B4':(1.25,'VC'),'B5':(0.75,'CC2'),'B6':(0.25,'NC_b6'),'B7':(-0.25,'NC_b7'),'B8':(-0.75,'NC_b8'),'B9':(-1.25,'VC'),'B12':(-2.75,'GND')}
for pin,(fx,net) in CA.items(): P('J4',pin,J4X+fx,J4Y+0.8,net,'R',0.3,0.87,'T')
for pin,(fx,net) in CB.items(): P('J4',pin,J4X+fx,J4Y-0.8,net,'R',0.3,0.87,'T')
for k,(fx,fy) in enumerate(((-2.4,2.15),(2.4,2.15),(2.4,-2.15),(-2.4,-2.15))): P('J4',f'S{k+1}',J4X+fx,J4Y+fy,'GND','C',1.4,None,'TB',0.9)   # nogice ohisja
for k,fx in enumerate((-3.75,3.75)): P('J4',f'N{k+1}',J4X+fx,J4Y,f'NC_j4n{k}','C',0.95,None,'TB',0.65)                                          # vodilna cepka
part('J4','USB-C pokončen 10 mm','C3151749','USB-C-16P',J4X,J4Y,0); box(J4X-4.6,J4Y-3.2,J4X+4.6,J4Y+3.2)
# drobne blazinice (korak 0,5) povezemo rocno: trak 0,25 mm do vecje blazinice, ki jo doseze samodejni usmerjevalnik
for s in (1,-1):                                         # s=1 vrsta A (zgoraj), s=-1 vrsta B (spodaj)
    y0=J4Y+s*0.8
    for fx in (-2.75,2.75): ZONE('GND',J4X+fx-0.15,min(y0,J4Y+s*2.15),J4X+fx+0.15,max(y0,J4Y+s*2.15))
    for fx in (-1.25,1.25):
        ZONE('VC',J4X+fx-0.125,min(y0,J4Y+s*3.8),J4X+fx+0.125,max(y0,J4Y+s*3.8))
        xa,xb=(J4X-2.9,J4X-1.1) if fx<0 else (J4X+1.1,J4X+2.9)
        ZONE('VC',xa,J4Y+s*3.8-0.5,xb,J4Y+s*3.8+0.5)
    fx,net=(-0.75,'CC1') if s==1 else (0.75,'CC2')
    ZONE(net,J4X+fx-0.125,min(y0,J4Y+s*5.3),J4X+fx+0.125,max(y0,J4Y+s*5.3)); ZONE(net,J4X+fx-0.6,J4Y+s*5.3-0.5,J4X+fx+0.6,J4Y+s*5.3+0.5)
R0805V('R21','20 kΩ','C4328',170.6,18.0,'CC1','VC'); R0805V('R22','20 kΩ','C4328',170.6,11.0,'CC2','VC')
# ---------- napajanje vticnic: +5 V s kabla -> varovalki 2 A (C369659, F1812, navpicno) ----------
def F1812(ref,x,y,n_sp,n_zg):
    P(ref,1,x,y-1.853,n_sp,'R',3.499,1.407,'T'); P(ref,2,x,y+1.853,n_zg,'R',3.499,1.407,'T'); part(ref,'varovalka 2 A 1812','C369659','F1812',x,y,90); box(x-1.9,y-2.7,x+1.9,y+2.7)
F1812('F1',146.4,32.6,'V5','VA'); F1812('F2',146.0,12.0,'VC','V5')
ZONE("V5",J1X+7.62-0.7,22.8,J1X+7.62+0.7,J1Y+1.27); ZONE("V5",J1X+7.62-0.7,22.8,146.7,24.2); ZONE('V5',145.3,13.85,146.7,31.15)      # debel vod +5 V od J1 do varovalk
ZONE('VA',145.3,33.8,156.2,34.9); ZONE('VA',155.1,32.25,156.2,34.9)                                          # do USB-A
ZONE('VC',145.3,6.6,146.7,10.6); ZONE('VC',145.3,6.6,157.6,7.7); ZONE('VC',156.5,6.6,157.6,11.2)                                                                              # do USB-C
C1206('C11','22µF 25V','C12891',146.1,39.6,'GND','VA'); C1206('C12','22µF 25V','C12891',149.25,8.65,'GND','VC')
label('USB-A podatki',159.0,22.2,0.65); label('USB-C polnjenje',159.0,5.4,0.65)
label('HYMER DIN V2',72.0,30.5,1.0); label('1 +5V  3 GND  5-8 lucke  9 okno  10-12 gumb  13 vklop  14 rezerva',72.0,28.0,0.6)
# ---------- V2: povezava stirih skupin VBUS na USB-C po spodnji strani (rocno, 0,8 mm) ----------
VODI=[('VC',[(157.2,18.3),(161.0,18.3)],0.8),('VC',[(157.2,10.7),(161.0,10.7)],0.8),('VC',[(156.4,18.3),(154.0,17.4),(154.0,11.6),(156.4,10.7)],0.8),('VC',[(156.4,18.3),(157.2,18.3)],0.8),('VC',[(156.4,10.7),(157.2,10.7)],0.8)]
VIJE=[('VC',x,y) for x in (156.4,157.2,160.6,161.4) for y in (18.3,10.7)]
# ---------- V2: podatkovni par USB (J2 -> J3) vzporedno po spodnji strani, dolzini izenaceni z zavoji na DM ----------
_dm=[(136.25,29.6),(136.25,32.5),(137.65,33.9)]
for _x in (143.0,145.2,147.4): _dm+=[(_x,33.9),(_x,32.75),(_x+0.9,32.75),(_x+0.9,33.9)]
_dm+=[(157.35,33.9),(158.0,33.25),(158.0,32.251)]
VODI+=[('DM',_dm,0.25),('DP',[(136.25,26.4),(135.0,27.65),(135.0,32.4),(136.9,34.3),(158.9,34.3),(160.0,33.2),(160.0,32.251)],0.25)]
