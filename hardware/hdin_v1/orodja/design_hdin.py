# Hymer ploscica 1/2 DIN – vezje V1, 29. 12. 2026 (JLCPCB, 1,6 mm, 2 sloja). Mere v mm, izhodisce levo spodaj; pogled od spredaj (zgornja stran).
# Elektricno enaka plosci 1-DIN V2: isti prikljucek J1 (ploscati kabel 2x7) in J2 (USB do Pi-ja). Potrebuje glavno plosco V6.1.
# Spredaj: lucke, tipka, dajalnik, USB-A, USB-C. Zadaj: J1, J2, upori, kondenzatorji, varovalki.
G=0.635
BW,BH=80.0,58.0
NX,NY=int(BW/G)+2,int(BH/G)+2
YB=0.0; FY0=FY1=0.0; EXT=(0.0,0.0,0.0); fingers=[]; holes=[]; keepouts=[]; cutouts=[]
holes25=[(3.2,37.0),(76.8,37.0),(3.3,3.3),(76.7,3.3)]          # vijaki M2,5 v stebricke okvirja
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
def ZONE(net,x0,y0,x1,y1,sl='T'):
    P('Z'+net,len([p for p in pads if p['ref']=='Z'+net])+1,(x0+x1)/2,(y0+y1)/2,net,'R',x1-x0,y1-y0,sl,0,zone=True)
def R0805(ref,val,lcsc,x,y,n1,n2):                      # vodoravno, nozica 1 levo
    d=0.9525; P(ref,1,x-d,y,n1,'R',1.0,1.25,'B'); P(ref,2,x+d,y,n2,'R',1.0,1.25,'B'); part(ref,val,lcsc,'0805',x,y,0,False,'Bottom')
def R0805V(ref,val,lcsc,x,y,n1,n2):                     # navpicno, nozica 1 zgoraj
    d=0.9525; P(ref,1,x,y+d,n1,'R',1.25,1.0,'B'); P(ref,2,x,y-d,n2,'R',1.25,1.0,'B'); part(ref,val,lcsc,'0805',x,y,90,False,'Bottom')
def C1206(ref,val,lcsc,x,y,n1,n2):                      # navpicno, nozica 1 zgoraj
    P(ref,1,x,y+1.5,n1,'R',1.8,1.15,'B'); P(ref,2,x,y-1.5,n2,'R',1.8,1.15,'B'); part(ref,val,lcsc,'1206',x,y,90,False,'Bottom')
def LED_R(ref,x,y,n1,n2):                               # rdeca C84256 (odtis LED0805-RD: nozica 1 levo pri zasuku 0)
    P(ref,1,x-1.1,y,n1,'R',1.0,1.25,'T'); P(ref,2,x+1.1,y,n2,'R',1.0,1.25,'T'); part(ref,'LED rdeča 0805','C84256','LED0805',x,y,0)
def LED_B(ref,val,lcsc,x,y,n1,n2):                      # rumena C2296 / bela C34499 (odtis LED0805-R-RD: nozica 1 DESNO pri zasuku 0)
    P(ref,1,x+1.05,y,n1,'R',1.0,1.4,'T'); P(ref,2,x-1.05,y,n2,'R',1.0,1.4,'T'); part(ref,val,lcsc,'LED0805',x,y,0)


IKONE=[(40+13.76*k,ime,net,b) for k,ime,net,b in ((-2,'REZERVA','L5','y'),(-1,'OLJE','L1','r'),(0,'AKU','L2','r'),(1,'SVECKE','L3','y'),(2,'TEMP','L4','r'))]
_i={'L1':1,'L2':2,'L3':3,'L4':4,'L5':5}; _rx={'L5':12.5,'L1':26.2,'L2':40.0,'L3':50.6,'L4':67.5}
LY=36.6                                                  # sredina lucke
for x,ime,net,barva in IKONE:
    i=_i[net]-1; a=f'A{i+1}'
    R0805(f'R{i+1}','470 Ω','C17710',_rx[net],33.0 if net!='L2' else 32.4,'V5',a)
    if barva=='r': LED_R(f'D{2*i+1}',x,LY+1.2,a,net); LED_R(f'D{2*i+2}',x,LY-1.2,net,a)
    else: LED_B(f'D{2*i+1}','LED rumena 0805','C2296',x,LY+1.2,a,net); LED_B(f'D{2*i+2}','LED rumena 0805','C2296',x,LY-1.2,net,a)
# napis Hymermobil: 5 mest
for i,x in enumerate((12.0,26.0,40.0,54.0,68.0)):
    a=f'W{i+1}'
    R0805(f'R{11+i}','470 Ω','C17710',x,55.6,'V5',a)
    LED_B(f'D{11+2*i}','LED bela 0805','C34499',x,54.9,a,'LW'); LED_B(f'D{12+2*i}','LED bela 0805','C34499',x,52.7,'LW',a)
_m=[0]
def BELO(xr,yr,vert,a,b):
    k=_m[0]; _m[0]+=1; n=f'W{7+k}'
    (R0805V if vert else R0805)(f'R{31+k}','470 Ω','C17710',xr,yr,'V5',n)
    LED_B(f'D{31+2*k}','LED bela 0805','C34499',a[0],a[1],n,'LW'); LED_B(f'D{32+2*k}','LED bela 0805','C34499',b[0],b[1],'LW',n)
SX,SY=9.0,10.5; EX,EY=28.2,12.25; J3X,J3Y=51.5,14.3; J4X,J4Y=71.0,14.3; J1X,J1Y=19.5,48.0; J2X,J2Y=54.0,48.0
BELO(9.0,20.6,False,(SX,SY+15.4),(SX,SY+13.0))                                  # znak za vklop
BELO(21.6,26.0,False,(EX-5.585,EY+14.45),(EX-5.585,EY+12.05))                   # puscica levo
BELO(32.8,28.4,False,(EX+5.615,EY+12.05),(EX+5.615,EY+14.45))                   # puscica desno
BELO(49.6,27.4,False,(J3X,J3Y+11.45),(J3X,J3Y+9.05))                            # napis USB
for y,r1,r2 in ((J3Y+5.2,(49.6,22.2),(49.6,24.8)),(J3Y-5.9,(48.6,9.4),(54.4,9.4))):   # okvircek USB-A
    p=[(J3X+d,y) for d in (-6.8,-3.4,3.4,6.8)]
    BELO(r1[0],r1[1],False,p[0],p[1]); BELO(r2[0],r2[1],False,p[2],p[3])
BELO(62.2,11.0,True,(J4X-5.6,J4Y+4.4),(J4X+5.6,J4Y+4.4))                         # okvircek USB-C
BELO(62.2,17.0,True,(J4X+5.6,J4Y-4.4),(J4X-5.6,J4Y-4.4))
def BTN(ref,x,y,na,nb):
    P(ref,1,x-3.0,y+1.85,na,'R',1.2,0.9,'T'); P(ref,2,x+3.0,y+1.85,'NC_'+ref+'b','R',1.2,0.9,'T')
    P(ref,3,x-3.0,y-1.85,'NC_'+ref+'c','R',1.2,0.9,'T'); P(ref,4,x+3.0,y-1.85,nb,'R',1.2,0.9,'T')
    part(ref,'tipka TS-1187A','C318884','SW-SMD-4P 5.1x5.1',x,y,0); box(x-2.55,y-2.55,x+2.55,y+2.55)
BTN('SW1',SX,SY,'WAKE','GND')
for pin,fx,fy,net in (('A',-2.54,7.25,'ENA'),('C',0.0,7.25,'GND'),('B',2.54,7.25,'ENB'),('D',-2.54,-7.25,'ENS'),('E',2.54,-7.25,'GND')):
    P('ENC1',pin,EX+fx,EY-fy,net,'C',1.8,None,'TB',1.3)
for k,fx in enumerate((5.5,-5.5)): P('ENC1',6+k,EX+fx,EY+0.25,'GND','C',4.2,None,'TB',3.0)     # usesi ohisja: okrogla luknja namesto reze 1,5 x 3
part('ENC1','EC11E18244A5','C255515','EC11',EX,EY,0,True); box(EX-6.2,EY-6.0,EX+6.2,EY+6.5)
R0805('C1','100 nF','C49678',21.9,5.0,'ENA','GND'); R0805('C2','100 nF','C49678',34.4,5.0,'GND','ENB'); R0805('C3','100 nF','C49678',21.6,20.6,'ENS','GND')
J1=['V5','V5','GND','GND','L1','L2','L3','L4','LW','ENA','ENB','ENS','WAKE','L5']
for n in range(14):
    fx=-7.62+2.54*(n//2); fy=1.27 if n%2==0 else -1.27
    P('J1',n+1,J1X-fx,J1Y-fy,J1[n],'R' if n==0 else 'C',1.8,None,'TB',1.1)
part('J1','IDC 2x7 2,54','C11215','IDC-2x7',J1X,J1Y,0,True,'Bottom'); box(J1X-10.2,J1Y-4.5,J1X+10.2,J1Y+4.5)

for pin,fx,fy,net in ((1,1.25,-1.6,'NC_VPI'),(2,-1.25,-1.6,'DM'),(3,-1.25,1.6,'DP'),(4,1.25,1.6,'GND')):
    P('J2',pin,J2X-fx,J2Y-fy,net,'R' if pin==1 else 'C',1.8,None,'TB',1.0)
for k,fx in enumerate((6.02,-6.02)): P('J2',5+k,J2X-fx,J2Y-0.9,'GND','C',3.0,None,'TB',2.3)
part('J2','USB-B pokončen','C6081376','USB-B',J2X,J2Y,0,True,'Bottom'); box(J2X-6.0,J2Y-5.5,J2X+6.0,J2Y+5.5)
for pin,fx,net in ((1,-3.5,'VA'),(2,-1.001,'DM'),(3,1.001,'DP'),(4,3.5,'GND')):
    P('J3',pin,J3X+fx,J3Y+0.751,net,'R' if pin==1 else 'C',1.524,None,'TB',0.914)
for k,fx in enumerate((-6.449,6.449)): P('J3',5+k,J3X+fx,J3Y-0.751,'GND','C',2.9,None,'TB',2.1)     # nogici ohisja: okrogla luknja namesto reze 0,6 x 2,1
part('J3','USB-A pokončen 10 mm','C42536','USB-A',J3X,J3Y,0,True); box(J3X-7.2,J3Y-2.9,J3X+7.2,J3Y+2.9)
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
R0805V('R21','20 kΩ','C4328',76.6,24.0,'CC1','VC'); R0805('R22','20 kΩ','C4328',69.5,6.0,'CC2','VC')
def F1812(ref,x,y,n_sp,n_zg):
    P(ref,1,x,y-1.853,n_sp,'R',3.499,1.407,'B'); P(ref,2,x,y+1.853,n_zg,'R',3.499,1.407,'B'); part(ref,'varovalka 2 A 1812','C369659','F1812',x,y,90,False,'Bottom')
F1812('F1',37.0,39.0,'VA','V5'); F1812('F2',43.0,39.0,'VC','V5')
ZONE('V5',26.42,41.0,27.82,49.27,'B'); ZONE('V5',26.42,40.3,44.7,41.7,'B')                         # +5 V od J1 do varovalk
ZONE('VA',36.3,16.6,37.7,37.6,'B'); ZONE('VA',36.3,16.6,48.6,17.8,'B'); ZONE('VA',47.4,15.05,48.6,17.8,'B')   # do USB-A
ZONE('VC',42.3,29.5,43.7,37.6,'B'); ZONE('VC',42.3,29.5,47.0,30.9,'B'); ZONE('VC',42.3,33.2,47.3,34.2,'B')
ZONE('VC',42.3,29.5,71.7,30.9); ZONE('VC',70.3,20.7,71.7,30.9); ZONE('VC',68.1,20.7,73.9,21.9)     # zgoraj do USB-C
ZONE('VC',68.1,17.6,69.3,21.9); ZONE('VC',72.3,17.6,73.9,21.9)
C1206('C11','22µF 25V','C12891',41.0,20.4,'GND','VA'); ZONE('VA',40.1,17.0,41.9,19.0,'B')
C1206('C12','22µF 25V','C12891',46.9,35.4,'GND','VC')
label('HYMER 1/2 DIN V1',40.0,44.6,1.0)
VODI=[('VC',[(J4X+a,J4Y+b),(J4X+c,J4Y+d)],0.8) for a,b,c,d in ((-1.8,3.8,2.0,3.8),(-1.8,-3.8,2.0,-3.8),(-2.6,3.8,-5.0,2.9),(-5.0,2.9,-5.0,-2.9),(-5.0,-2.9,-2.6,-3.8),(-2.6,3.8,-1.8,3.8),(-2.6,-3.8,-1.8,-3.8))]
VIJE=[('VC',J4X+x,J4Y+y) for x in (-2.6,-1.8,1.6,2.4) for y in (3.8,-3.8)]+[('VC',x,30.2) for x in (42.9,43.9,44.9,45.9)]
VODI+=[('DM',[(55.25,49.6),(54.0,48.35),(54.0,45.0),(54.65,44.35),(54.65,19.2),(50.499,15.051)],0.25),('DP',[(55.25,46.4),(55.25,19.09),(52.501,16.341),(52.501,15.051)],0.25)]
