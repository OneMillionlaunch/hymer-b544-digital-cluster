# Hymer – zadnja enota V1 (rezervoarja, akumulatorja, tok prek merilnega upora, temperature) – brezžični oddajnik z ESP32.
# JLCPCB, 1,6 mm, 2 sloja. Mere v mm, izhodišče levo spodaj, pogled z zgornje strani (stran z deli). Sponke so ob zgornjem robu.
G=0.635
BW,BH=138.0,63.5
NX,NY=int(BW/G)+2,int(BH/G)+2
YB=0.0; FY0=FY1=0.0; EXT=(0.0,0.0,0.0); fingers=[]; holes=[]; keepouts=[]; cutouts=[]
holes25=[(3.5,3.5),(3.5,47.0),(100.0,3.5),(134.5,36.5)]          # vijaki M2,5
parts=[]; pads=[]; silk=[]; outlines=[]
XO=[0.0]
def snap(v): return round(v/G)*G
sn=snap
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
def R0805(ref,val,lcsc,x,y,n1,n2,vert=False):          # vodoravno: 1 levo; navpično: 1 spodaj
    d=0.9525
    if vert: P(ref,1,x,y-d,n1,'R',1.25,1.0,'T'); P(ref,2,x,y+d,n2,'R',1.25,1.0,'T'); rot=90
    else: P(ref,1,x-d,y,n1,'R',1.0,1.25,'T'); P(ref,2,x+d,y,n2,'R',1.0,1.25,'T'); rot=0
    part(ref,val,lcsc,'0805',x,y,rot)
def C1206(ref,val,lcsc,x,y,n1,n2):                     # navpično, 1 zgoraj
    P(ref,1,x,y+1.5,n1,'R',1.8,1.15,'T'); P(ref,2,x,y-1.5,n2,'R',1.8,1.15,'T'); part(ref,val,lcsc,'1206',x,y,90); box(x-1.1,y-2.2,x+1.1,y+2.2)
def SOIC(ref,val,lcsc,x,y,npins,nets,span,padl):       # x,y = nožica 1 (levo spodaj)
    h=npins//2
    for i in range(h):
        a,b=i+1,npins-i
        P(ref,a,x+1.27*i,y,nets.get(a,f'NC_{ref}{a}'),'R',0.6,padl,'T'); P(ref,b,x+1.27*i,y+span,nets.get(b,f'NC_{ref}{b}'),'R',0.6,padl,'T')
    part(ref,val,lcsc,f'SOIC-{npins}',x+1.27*(h-1)/2,y+span/2,0); box(x-0.8,y+1.2,x+1.27*(h-1)+0.8,y+span-1.2)
def DIODE(ref,val,lcsc,x,y,nk,na,smb=False):
    d,w,h=(2.15,2.2,2.4) if smb else (2.0,1.6,1.8)
    P(ref,1,x-d,y,nk,'R',w,h,'T'); P(ref,2,x+d,y,na,'R',w,h,'T')
    part(ref,val,lcsc,'SMB' if smb else 'SMA',x,y,0); box(x-d-w/2-0.3,y-h/2-0.3,x+d+w/2+0.3,y+h/2+0.3); silk.append(('|',x-d+w/2+0.6,y,1.2,0))
def SMA(ref,x,y,nk,na,k='L'):                          # SS14; k = stran katode (L, R, D = spodaj)
    if k in 'LR':
        s_=-1 if k=='L' else 1
        P(ref,1,x+2.0*s_,y,nk,'R',2.2,1.8,'T'); P(ref,2,x-2.0*s_,y,na,'R',2.2,1.8,'T'); box(x-3.3,y-1.4,x+3.3,y+1.4); silk.append(('|',x+0.6*s_,y,1.2,0)); rot=0 if k=='L' else 180
    else:
        P(ref,1,x,y-2.0,nk,'R',1.8,2.2,'T'); P(ref,2,x,y+2.0,na,'R',1.8,2.2,'T'); box(x-1.4,y-3.3,x+1.4,y+3.3); rot=90
    part(ref,'SS14','C2480','SMA',x,y,rot)
def SOT23(ref,val,lcsc,x,y,nets):                      # 1 (B) levo spodaj, 2 (E) desno spodaj, 3 (C) zgoraj
    P(ref,1,x,y,nets[0],'R',0.8,1.0,'T'); P(ref,2,x+1.905,y,nets[1],'R',0.8,1.0,'T'); P(ref,3,x+0.9525,y+2.2,nets[2],'R',0.8,1.0,'T')
    part(ref,val,lcsc,'SOT-23',x+0.9525,y+1.1,270); box(x-0.6,y+0.6,x+2.5,y+1.6)
def ELKO(ref,x,y,npos,nneg):
    P(ref,1,x,y+3.45,npos,'R',2.1,4.1,'T'); P(ref,2,x,y-3.45,nneg,'R',2.1,4.1,'T')
    part(ref,'220µF 35V (D8x10,2)','C242057','SMD D8',x,y,270); box(x-4.15,y-4.15,x+4.15,y+4.15); label('+',x+3.0,y+3.2,1.0)
def BTN(ref,x,y,na,nb,name):
    P(ref,1,x-3.0,y+1.85,na,'R',1.2,0.9,'T'); P(ref,2,x+3.0,y+1.85,'NC_'+ref+'b','R',1.2,0.9,'T')
    P(ref,3,x-3.0,y-1.85,'NC_'+ref+'c','R',1.2,0.9,'T'); P(ref,4,x+3.0,y-1.85,nb,'R',1.2,0.9,'T')
    part(ref,'tipka TS-1187A','C318884','SW-SMD-4P 5.1x5.1',x,y,0); box(x-2.55,y-2.55,x+2.55,y+2.55); label(name,x,y+3.6,0.6)
def TERM(ref,x,nets,labs):                             # KF301 5,08 mm, 2 ali 3 sponke
    n=len(nets)
    for i,(net,l) in enumerate(zip(nets,labs)):
        P(ref,i+1,sn(x+5.08*i),sn(58.4),net,'C',2.3,None,'TB',1.3); label(l,sn(x+5.08*i),53.2,0.7,90)
    part(ref,f'KF301-5.0-{n}P','C474881' if n==2 else 'C474882','KF301',sn(x+2.54*(n-1)),58.4,180,True); box(sn(x)-2.0,54.6,sn(x+5.08*(n-1))+2.5,61.8)
def _crta(net,x0,y0,x1,y1,w=0.25): ZONE(net,min(x0,x1)-w/2,min(y0,y1)-w/2,max(x0,x1)+w/2,max(y0,y1)+w/2)
def VSSOP10(ref,val,lcsc,xc,yc,nets):                  # korak 0,5; uporabljene nožice razpeljane na blazinice 0,8 x 0,8 v mreži
    for k in range(5):
        for vrsta,pin,s_ in ((0,k+1,-1),(1,10-k,1)):
            n=nets.get(pin); px=xc+(k-2)*0.5
            P(ref,pin,px,yc+s_*2.2,n or f'NC_{ref}{pin}','R',0.3,1.45,'T')
            if not n: continue
            tx=xc+(k-2)*1.27; ye=yc+s_*8*G
            yt=yc+s_*(3.3 if k in (0,4) else 3.8 if k in (1,3) else 3.3)
            _crta(n,px,yc+s_*2.2,px,yt)
            if k!=2: _crta(n,px,yt,tx,yt)
            _crta(n,tx,yt,tx,ye); ZONE(n,tx-0.4,ye-0.4,tx+0.4,ye+0.4)
    part(ref,val,lcsc,'VSSOP-10',xc,yc,0); box(xc-1.6,yc-1.5,xc+1.6,yc+1.5)

# ================= napajanje: +12 V -> D1 -> (TVS D2) VINB -> pretvornik 5,1 V (isti sklop kot na glavni plošči V5.6e) =================
TERM('JIN',9.525,['P30X','GND'],['+12V','GND'])
D1X,D1Y=9.6,48.0
P('D1',1,D1X,D1Y-3.4,'VINB','R',3.3,2.5,'T'); P('D1',2,D1X,D1Y+3.4,'P30X','R',3.3,2.5,'T')
part('D1','SS54C (SMC, 5 A)','C16103','SMC',D1X,D1Y,90); box(D1X-3.2,D1Y-3.7,D1X+3.2,D1Y+3.7); silk.append(('-',D1X,D1Y-1.2,1.6,0))
ZONE('P30X',8.3,50.2,10.8,58.4)
DIODE('D2','SMBJ24A','C353373',11.0,40.0,'VINB','GND',smb=True)
ZONE('VINB',7.7,34.2,10.6,40.9); ZONE('VINB',7.7,40.5,11.25,45.85); ZONE('VINB',8.3,27.0,10.6,34.6)
ZONE('VINB',8.3,24.4,21.6,27.6)
UXX,UYY=sn(20.32),sn(30.48)
SOIC('U1','AP64500SP-13','C2070920',UXX,UYY,8,{1:'BST',2:'VINB',3:'NC_EN',4:'RT',5:'FB',6:'COMP',7:'GND',8:'SW'},5.4,1.6)
P('U1',9,UXX+1.905,UYY+2.7,'GND','R',3.0,2.2,'T')
ZONE('VINB',UXX+1.27-0.3,27.0,UXX+1.27+0.3,UYY)
C1206('C7','10µF 50V','C13585',sn(15.24),sn(24.765),'VINB','GND'); C1206('C8','10µF 50V','C13585',sn(18.415),sn(24.765),'VINB','GND')
R0805('C9','100 nF','C49678',sn(17.78),UYY+2.25,'BST','SW',vert=True)
ZONE('SW',17.0,UYY+2.7,19.6,34.8); ZONE('SW',17.0,34.8,UXX+0.3,UYY+7.6)
L1X,L1Y=sn(23.5),sn(45.7)
P('L1',1,L1X-4.6,L1Y,'SW','R',3.4,4.6,'T'); P('L1',2,L1X+4.6,L1Y,'V5','R',3.4,4.6,'T')
part('L1','4,7 µH 9,5 A MAPM1040F','C280937','SMD 11.5x10',L1X,L1Y,0); box(L1X-5.9,L1Y-5.1,L1X+5.9,L1Y+5.1)
ZONE('SW',17.0,34.8,L1X-4.6+1.7,L1Y+2.3)
for i,cx in enumerate((32.385,35.56,38.735)): C1206(f'C{10+i}','22µF 25V','C12891',sn(cx),sn(44.45),'V5','GND')
ZONE('V5',L1X+4.6-1.7,44.9,40.2,L1Y+2.3); ZONE('V5',L1X+4.6-1.7,sn(44.45)+0.9,40.2,48.9)
R0805('R36','27 kΩ','C17593',sn(27.305),sn(38.735),'FB','V5',vert=True)
R0805('R37','4,99 kΩ','C17677',sn(27.305),sn(34.29),'GND','FB',vert=True)
R0805('R38','15 kΩ','C17475',sn(29.845),sn(38.1),'CMPN','COMP',vert=True)
R0805('C14','2,7 nF','C237203',sn(29.845),sn(33.655),'GND','CMPN',vert=True)
R0805('R39','200 kΩ','C17539',sn(27.305),sn(28.575),'GND','RT',vert=True)
ELKO('C19',12.0,10.5,'VINB','GND')
label('12V -> 5,1V',36.5,30.5,0.7)
# ---------- 3,3 V: V5 ali USB (prek diod) -> AMS1117 ----------
SMA('D11',sn(44.45),sn(46.355),'VREG','V5','R'); ZONE('V5',39.9,45.6,42.0,47.2)
SMA('D12',sn(45.72),sn(27.305),'VREG','VBUS','D')
RXC,RYC=sn(53.975),sn(40.005)
P('U2',3,RXC-2.3,RYC+3.15,'VREG','R',1.0,2.0,'T'); P('U2',2,RXC,RYC+3.15,'V33','R',1.0,2.0,'T'); P('U2',1,RXC+2.3,RYC+3.15,'GND','R',1.0,2.0,'T')
P('U2',4,RXC,RYC-3.15,'V33','R',3.3,2.0,'T')
part('U2','AMS1117-3.3','C6186','SOT-223',RXC,RYC,90); box(RXC-3.3,RYC-1.8,RXC+3.3,RYC+1.8); label('3V3',RXC,RYC,0.7)
C1206('C26','10µF 50V','C13585',sn(48.26),sn(39.37),'VREG','GND'); C1206('C25','22µF 25V','C12891',sn(59.69),sn(39.37),'V33','GND')
# ---------- USB-C pokončen (C3151749) + CH340C: nalaganje programa in napajanje pri mizi ----------
J4X,J4Y=sn(52.07),sn(12.7)
CA={'A1':(-2.75,'GND'),'A4':(-1.25,'VBUS'),'A5':(-0.75,'CC1'),'A6':(-0.25,'DP'),'A7':(0.25,'DM'),'A8':(0.75,'NC_a8'),'A9':(1.25,'VBUS'),'A12':(2.75,'GND')}
CB={'B1':(2.75,'GND'),'B4':(1.25,'VBUS'),'B5':(0.75,'CC2'),'B6':(0.25,'DP'),'B7':(-0.25,'DM'),'B8':(-0.75,'NC_b8'),'B9':(-1.25,'VBUS'),'B12':(-2.75,'GND')}
for pin,(fx,net) in CA.items(): P('J4',pin,J4X+fx,J4Y+0.8,net,'R',0.3,0.87,'T')
for pin,(fx,net) in CB.items(): P('J4',pin,J4X+fx,J4Y-0.8,net,'R',0.3,0.87,'T')
for k,(fx,fy) in enumerate(((-2.4,2.15),(2.4,2.15),(2.4,-2.15),(-2.4,-2.15))): P('J4',f'S{k+1}',J4X+fx,J4Y+fy,'GND','C',1.4,None,'TB',0.9)
for k,fx in enumerate((-3.75,3.75)): P('J4',f'N{k+1}',J4X+fx,J4Y,f'NC_j4n{k}','C',0.95,None,'TB',0.65)
part('J4','USB-C pokončen 10 mm','C3151749','USB-C-16P',J4X,J4Y,0); box(J4X-4.6,J4Y-3.2,J4X+4.6,J4Y+3.2); label('USB',J4X-7.0,J4Y,0.7,90)
for s in (1,-1):
    y0=J4Y+s*0.8
    for fx in (-2.75,2.75): ZONE('GND',J4X+fx-0.15,min(y0,J4Y+s*2.15),J4X+fx+0.15,max(y0,J4Y+s*2.15))
    for fx in (-1.25,1.25):
        ZONE('VBUS',J4X+fx-0.125,min(y0,J4Y+s*3.8),J4X+fx+0.125,max(y0,J4Y+s*3.8))
        xa,xb=(J4X-2.9,J4X-1.1) if fx<0 else (J4X+1.1,J4X+2.9)
        ZONE('VBUS',xa,J4Y+s*3.8-0.5,xb,J4Y+s*3.8+0.5)
    cx_,net=(-0.75,'CC1') if s==1 else (0.75,'CC2')           # CC: trak navzven, blazinica stran od podatkovnih
    ZONE(net,J4X+cx_-0.125,min(y0,J4Y+s*5.3),J4X+cx_+0.125,max(y0,J4Y+s*5.3))
    ZONE(net,*( (J4X-1.95,J4Y+s*5.3-0.5,J4X-0.625,J4Y+s*5.3+0.5) if s==1 else (J4X+0.625,J4Y+s*5.3-0.5,J4X+1.95,J4Y+s*5.3+0.5) ))
    for fx,net in (((-0.25,'DP'),(0.25,'DM')) if s==1 else ((0.25,'DP'),(-0.25,'DM'))):   # podatka: trak 0,25 do blazinice dlje od priključka
        ZONE(net,J4X+fx-0.125,min(y0,J4Y+s*7.0),J4X+fx+0.125,max(y0,J4Y+s*7.0))
        xa,xb=(J4X-1.5,J4X-0.125) if fx<0 else (J4X+0.125,J4X+1.5)
        ZONE(net,xa,J4Y+s*7.0-0.1 if s==1 else J4Y+s*7.0-0.9,xb,J4Y+s*7.0+0.9 if s==1 else J4Y+s*7.0+0.1)
R0805('R40','5,1 kΩ','C27834',sn(58.42),sn(18.415),'GND','CC1',vert=True); R0805('R41','5,1 kΩ','C27834',sn(58.42),sn(6.985),'CC2','GND',vert=True)
CHX,CHY=sn(62.865),sn(9.525)
SOIC('U3','CH340C','C84681',CHX,CHY,16,{1:'GND',2:'URX',3:'UTX',4:'V33',5:'DP',6:'DM',13:'DTR',14:'RTS',16:'V33'},5.4,1.6); label('CH340C',CHX+4.4,CHY+2.7,0.6)
R0805('C2','100 nF','C49678',sn(74.93),sn(12.065),'GND','V33',vert=True)
R0805('R75','10 kΩ','C17414',sn(78.74),sn(8.89),'DTR','QBA',vert=True); R0805('R76','10 kΩ','C17414',sn(83.82),sn(8.89),'RTS','QBB',vert=True)
SOT23('Q8','MMBT3904','C20526',sn(78.105),sn(13.97),['QBA','RTS','ESP_EN']); SOT23('Q9','MMBT3904','C20526',sn(83.185),sn(13.97),['QBB','DTR','ESP_IO0'])
R0805('R62','10 kΩ','C17414',sn(88.9),sn(8.89),'ESP_EN','V33',vert=True); R0805('C29','1 µF','C28323',sn(92.71),sn(8.89),'GND','ESP_EN',vert=True)
BTN('SW1',sn(80.01),sn(24.13),'ESP_EN','GND','RESET'); BTN('SW2',sn(92.075),sn(24.13),'ESP_IO0','GND','BOOT')
# ---------- ESP32-WROOM-32E (antena desno, ob robu plošče) ----------
MXC,MYC=sn(122.555),sn(18.415)
M={1:'GND',2:'V33',3:'ESP_EN',4:'A_L1',5:'A_L2',6:'A_L3',7:'A_L4',8:'A_B2',9:'A_IN1',10:'TA_G',11:'TB_G',12:'BIAS',13:'D_IN2',
   15:'GND',24:'LEDN',25:'ESP_IO0',26:'OW',33:'SDA',34:'URX',35:'UTX',36:'SCL',38:'GND'}
for k in range(14): P('U4',1+k,MXC+5.26-1.27*k,MYC+8.75,M.get(1+k,f'NC_M{1+k}'),'R',0.9,1.5,'T')
for j in range(10): P('U4',15+j,MXC-12.5,MYC+5.715-1.27*j,M.get(15+j,f'NC_M{15+j}'),'R',1.5,0.9,'T')
for i in range(14): P('U4',25+i,MXC-11.25+1.27*i,MYC-8.75,M.get(25+i,f'NC_M{25+i}'),'R',0.9,1.5,'T')
part('U4','ESP32-WROOM-32E-N8','C701342','ESP32-WROOM-32E',MXC,MYC,180)
box(MXC-12.75,MYC-9.0,MXC+12.75,MYC+9.0); label('ESP32',MXC-2.0,MYC,1.2); label('antena',MXC+9.6,MYC,0.6,90)
keepouts.append((MXC+6.4,MYC-9.4,min(BW,MXC+13.3),MYC+9.4))
R0805('C28','100 nF','C49678',sn(MXC+4.6),sn(31.75),'V33','GND')
R0805('RL','1 kΩ','C17513',sn(104.14),sn(22.86),'LA','LEDN',vert=True); R0805('LD1','LED rdeča 0805','C84256',sn(104.14),sn(17.145),'GND','LA',vert=True); parts[-1]['rot']=270
label('STANJE',sn(104.14),13.6,0.55)
# ---------- sponke ob zgornjem robu ----------
TERM('JOW',45.72,['V33','OW','GND'],['3V3','TEMP','GND'])
TERM('JB',63.5,['B1T','B2T'],['AKU1+','AKU2+'])
TERM('JS',76.2,['SHPT','SHNT'],['SHUNT+','SHUNT-'])
TERM('JT1',88.9,['TAT','TBT','L1T'],['REZ A','REZ B','ST 1'])
TERM('JT2',106.68,['L2T','L3T','L4T'],['ST 2','ST 3','ST 4'])
TERM('JI',124.46,['IN1T','IN2T','GND'],['VHOD 1','VHOD 2','GND'])
Y1,Y2=sn(49.53),sn(44.45)
X=lambda v: sn(v)
R0805('R1','4,7 kΩ','C17673',X(50.8),Y1,'V33','OW',vert=True)
# akumulatorja: AKU1 -> INA226 (napetost), AKU2 -> delilnik 100k/15k
R0805('R2','1 kΩ','C17513',X(63.5),Y1,'VB1','B1T',vert=True)
R0805('R3','100 kΩ','C96346',X(68.58),Y1,'A_B2','B2T',vert=True); R0805('R4','15 kΩ','C17475',X(68.58),Y2,'GND','A_B2',vert=True); R0805('C3','100 nF','C49678',X(71.12),Y2,'GND','A_B2',vert=True)
# merilni upor (na minus kablu): 10 Ω + 100 nF filter -> INA226
R0805('R5','10 Ω','C17415',X(76.2),Y1,'SHP','SHPT',vert=True); R0805('R6','10 Ω','C17415',X(81.28),Y1,'SHN','SHNT',vert=True)
R0805('C5','100 nF','C49678',X(78.74),sn(45.72),'SHP','SHN')
IX,IY=X(78.74),sn(36.195)
VSSOP10('U5','INA226AIDGSR','C49851',IX,IY,{1:'GND',2:'GND',4:'SDA',5:'SCL',6:'V33',7:'GND',8:'VB1',9:'SHN',10:'SHP'}); label('INA226',IX+6.5,IY-6.6,0.6)
R0805('C6','100 nF','C49678',X(85.09),IY,'GND','V33',vert=True)
R0805('R7','4,7 kΩ','C17673',X(69.85),sn(34.29),'SDA','V33',vert=True); R0805('R8','4,7 kΩ','C17673',X(66.04),sn(34.29),'SCL','V33',vert=True)
# rezervoarja: skupni elektrodi prek 100 Ω + 1 kΩ z zaščitno diodo na 3,3 V; stopnje prek 100 kΩ na merilni vhod, 1 MΩ na skupni vod BIAS
for k,(x,t,nn,g) in enumerate(((88.9,'TAT','TAN','TA_G'),(93.98,'TBT','TBN','TB_G'))):
    R0805(f'R{10+2*k}','1 kΩ','C17513',X(x),Y1,nn,t,vert=True); R0805(f'R{11+2*k}','100 Ω','C17408',X(x),Y2,g,nn,vert=True)
SMA('D3',X(88.9),sn(39.37),'V33','TAN','L'); SMA('D4',X(96.52),sn(39.37),'V33','TBN','L')
for k,x in enumerate((99.06,106.68,111.76,116.84)):
    R0805(f'R{20+2*k}','100 kΩ','C96346',X(x),Y1,f'A_L{k+1}',f'L{k+1}T',vert=True); R0805(f'R{21+2*k}','1 MΩ','C17514',X(x),Y2,'BIAS',f'A_L{k+1}',vert=True)
    R0805(f'C{20+k}','100 nF','C49678',X(x+2.54),Y2,'GND',f'A_L{k+1}',vert=True)
# prosta vhoda: 1 = merilni (0–25 V), 2 = da/ne (12 V)
R0805('R30','100 kΩ','C96346',X(124.46),Y1,'A_IN1','IN1T',vert=True); R0805('R31','15 kΩ','C17475',X(124.46),Y2,'GND','A_IN1',vert=True); R0805('C30','100 nF','C49678',X(127.0),Y2,'GND','A_IN1',vert=True)
R0805('R32','100 kΩ','C96346',X(129.54),Y1,'D_IN2','IN2T',vert=True); R0805('R33','47 kΩ','C17713',X(129.54),Y2,'GND','D_IN2',vert=True)
# ---------- radarska tipala nivoja (npr. Simarine STR1: rdeča +8–35 V, črna masa, zelena izhod 0–5 V) ----------
# sponke: +12V (neposredno z vhoda), GND, RADAR 1, RADAR 2. Izhod 0–5 V -> delilnik 47k/47k (do 2,5 V) -> ADS1115 (I2C 0x48), 100 nF filter.
TERM('JR1',20.32,['P30X','GND'],['+12V','GND'])
TERM('JR2',30.48,['RD1T','RD2T'],['RADAR 1','RADAR 2'])
AX,AY=sn(34.29),sn(13.97)
VSSOP10('U6','ADS1115IDGSR','C37593',AX,AY,{1:'GND',3:'GND',4:'A_R1',5:'A_R2',6:'GND',7:'GND',8:'V33',9:'SDA',10:'SCL'}); label('ADS1115',AX,AY-7.2,0.6)
R0805('C31','100 nF','C49678',sn(39.37),AY,'GND','V33',vert=True)
for k,x in enumerate((24.13,41.91)):
    R0805(f'R{42+2*k}','47 kΩ','C17713',X(x),sn(18.415),f'A_R{k+1}',f'RD{k+1}T',vert=True); R0805(f'R{43+2*k}','47 kΩ','C17713',X(x),sn(13.335),'GND',f'A_R{k+1}',vert=True)
    R0805(f'C{32+k}','100 nF','C49678',X(x+2.54),sn(13.335),'GND',f'A_R{k+1}',vert=True)
label('HYMER ZADAJ V1 · Daniel Klavs · Koper · 2026',72.0,29.5,0.8)
