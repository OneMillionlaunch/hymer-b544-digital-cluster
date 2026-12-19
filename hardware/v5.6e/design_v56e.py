# Hymer B544 – V5 (V4 + napajanje Pi 5 + 40-pin) SMD (JLCPCB sestava), 1,6 mm, leži vodoravno v ohišju v2 (jezički nazaj)
G=0.635
OFF=134*0.635; BW,BH=200.0+OFF,78.0; YT,YB=3.0,16.0
TOP=63.0; TT=77.4   # rob telesa; vrh usesc za Pi (V5.5)
TABS=[(227.2,236.2),(276.0,BW)]
NX,NY=int(BW/G)+2,int(BH/G)+2
parts=[]   # dict(ref,val,lcsc,fp,x,y,rot,side,tht)
pads=[]    # dict(ref,pin,x,y,shape,w,h,layers,hole,net)
silk=[];outlines=[]
def snap(v): return round(v/G)*G
XO=[OFF]
def P(ref,pin,x,y,net,shape='C',w=1.7,h=None,layers='TB',hole=1.0,zone=False):
    x=x+XO[0]
    pads.append(dict(zone=zone,ref=ref,pin=str(pin),x=x,y=y,shape=shape,w=w,h=h if h else w,layers=layers,hole=hole if layers=='TB' else 0,net=net))
def part(ref,val,lcsc,fp,x,y,rot=0,tht=False): parts.append(dict(ref=ref,val=val,lcsc=lcsc,fp=fp,x=x+XO[0],y=y,rot=rot,tht=tht))
def label(t,x,y,s=0.9,rot=0): silk.append((t,x+XO[0],y,s,rot))
def box(x0,y0,x1,y1): outlines.append((x0+XO[0],y0,x1+XO[0],y1))
# ---------- odtisi ----------
def R0805(ref,val,lcsc,x,y,n1,n2,vert=False):
    d=0.9525
    if vert: P(ref,1,x,y-d,n1,'R',1.0,1.25,'T'); P(ref,2,x,y+d,n2,'R',1.0,1.25,'T') if False else None
    if vert:
        pads.pop(); P(ref,1,x,y-d,n1,'R',1.25,1.0,'T'); P(ref,2,x,y+d,n2,'R',1.25,1.0,'T'); rot=90
    else:
        P(ref,1,x-d,y,n1,'R',1.0,1.25,'T'); P(ref,2,x+d,y,n2,'R',1.0,1.25,'T'); rot=0
    part(ref,val,lcsc,'0805',x,y,rot)
def SOP4(ref,x,y,n):   # x,y = pin1 ; vrsti vodoravno, pin1 levo spodaj
    S=9.525
    for pin,(dx,dy) in {1:(0,0),2:(2.54,0),3:(2.54,S),4:(0,S)}.items():
        P(ref,pin,x+dx,y+dy,n[pin-1],'R',1.5,2.2,'T')
    part(ref,'EL814S','C414647','SMD-4 (SOP-4 2.54)',x+1.27,y+S/2,0)
    box(x-1.2,y+1.5,x+3.74,y+S-1.5)
def SOIC(ref,val,lcsc,x,y,npins,nets,span,padl,flip=False):   # x,y = levo spodaj; vrsti vodoravno
    h=npins//2
    for i in range(h):
        a,b=(i+1,npins-i) if not flip else (h+1+i,h-i)
        P(ref,a,x+1.27*i,y,nets.get(a,f'NC_{ref}{a}'),'R',0.6,padl,'T')
        P(ref,b,x+1.27*i,y+span,nets.get(b,f'NC_{ref}{b}'),'R',0.6,padl,'T')
    part(ref,val,lcsc,f'SOIC-{npins}',x+1.27*(h-1)/2,y+span/2,180 if flip else 0)
    box(x-0.9,y+padl/2+0.2,x+1.27*(h-1)+0.9,y+span-padl/2-0.2)
def HDR(ref,val,x,y,nets,d=1.7,hole=1.0,pitch=2.54,lcsc=''):
    for i,n in enumerate(nets): P(ref,i+1,snap(x+pitch*i),snap(y),n,'C',d,None,'TB',hole)
    part(ref,val,lcsc,'THT',x+pitch*(len(nets)-1)/2,y,0,True)
    box(x-1.3,y-1.3,x+pitch*(len(nets)-1)+1.3,y+1.3)
def XH4(ref,xc,y,name,lab_up=False):   # JST XH 4P (B4B-XH-A): korak 2,5 mm, telo 12,4 x 5,75 mm; nozica 1 = kvadratna = VCC
    for i,n in enumerate(['V33','GND','SCL','SDA']):
        P(ref,i+1,xc-3.75+2.5*i,y,n,'R' if i==0 else 'C',1.7,None,'TB',1.0)
        label(['VCC','GND','SCL','SDA'][i],xc-3.75+2.5*i,y+(5.0 if lab_up else -5.0),0.55,90)
    part(ref,'JST XH 4P','C144395','JST-XH-4',xc,y,0,True)
    box(xc-6.2,y-3.4,xc+6.2,y+3.4)
    label(name,xc,y+(7.0 if lab_up else -7.0),0.7)
def DIODE(ref,val,lcsc,x,y,nk,na,smb=False):   # vodoravno, katoda levo (pin1)
    d,w,h=(2.15,2.2,2.4) if smb else (2.0,1.6,1.8)
    P(ref,1,x-d,y,nk,'R',w,h,'T'); P(ref,2,x+d,y,na,'R',w,h,'T')
    part(ref,val,lcsc,'SMB' if smb else 'SMA',x,y,0); box(x-d-w/2-0.3,y-h/2-0.3,x+d+w/2+0.3,y+h/2+0.3)
    silk.append(('|',x-d+w/2+0.6+XO[0],y,1.2,0))
# ---------- jezički ----------
# V5.6e (18. 12.): vrstni red obrnjen po meritvi v vozilu. Z voznikovega sedeža (jezički stran od voznika, deli gor) so vtiči
# od leve proti desni K4, K3, K2, K1, kontakti pa tečejo od desne proti levi (K1-1 skrajno desno).
# Plošča stoji POKONCI za zaslonom, jezički gledajo DOL, stran z deli gleda NAZAJ (proti motorju).
# Na risbi (stran z deli, jezički spodaj = pogled z zadnje strani) je zato K1 LEVO in kontakt 1 levo.
TONG=[('K1',18.0,25.0,['NC_K11','NC_K12','NC_K13','K1_4','K1_5']),
      ('K2',58.0,30.0,['FUEL','NC_K22','NC_K23','K2_4','K2_5','K2_6']),
      ('K3',118.0,30.0,['TEMP','K3_2','P15','K3_4','K35','K3_6']),
      ('K4',164.0,30.0,['GND','K4_2','K4_3','K4_4','K4_5','K4_6'])]
FW,FY0,FY1=3.0,3.0,13.0
fingers=[]
for name,x0,w,nets in TONG:
    for i,n in enumerate(nets):
        xe=x0+2.5+5*i; xc=snap(xe); P(name,i+1,xc,snap(14.4),n,'C',1.6,None,'TB',0.8); fingers.append((xe+OFF,n))
        label(str(i+1),xc,11.0,0.8)
    label(name,x0+w/2,7.0,1.4)
# GND jeziček: veriga GND blazinic navzgor, da ga steze ne odrežejo od zalivke
for xc,n in fingers:
    if n=='GND':
        for j,yy in enumerate((16.51,)): P('GNDF',j+1,snap(xc-OFF),snap(yy),'GND','C',1.0,None,'TB',0.3)
EXT=(0.0,93.5,3.0)   # x0,x1,y_spodaj: dodatna povrsina levo spodaj (pretvornik 24 V)
def in_ext(x,y,m=0.0): return EXT[0]+m<=x<=EXT[1]-m and EXT[2]+m<=y<=YB+5
def inside(x,y,m=0.0):
    if m<=x<=BW-m and YB+m<=y<=TOP-m: return True
    for a,b in TABS:
        if a+m<=x<=b-m and TOP-1<=y<=TT-m: return True
    if in_ext(x,y,m): return True
    for name,x0,w,_ in TONG:
        x0=x0+OFF
        if x0+m<=x<=x0+w-m and FY0+m<=y<=YB+5: return True
    return False
def outline_poly():
    Q=[(0,EXT[2]),(EXT[1],EXT[2]),(EXT[1],YB)]
    for name,x0,w,_ in sorted(TONG,key=lambda t:t[1]): x0=x0+OFF; Q+=[(x0,YB),(x0,FY0),(x0+w,FY0),(x0+w,YB)]
    return Q+[(BW,YB),(BW,TT),(TABS[1][0],TT),(TABS[1][0],TOP),(TABS[0][1],TOP),(TABS[0][1],TT),(TABS[0][0],TT),(TABS[0][0],TOP),(0,TOP),(0,EXT[2])]
holes=[(3.2,19.6),(3.2,58.8)]+[(x+OFF,y) for x,y in ((3.2,19.6),)]
cutouts=[]
keepouts=[]   # brez bakra (antena ESP32)
# ---------- sponke spredaj ----------
groups=[['W','VZV','PLOV','VAR1','VAR2'],['K35','K3_6'],['_SKIP3'],['FAN1','FAN2'],['NTC','GNDN'],
 ['OILT','GNDA'],['P5V','OILP','GNDB'],['IN1','IN1C','IN2','IN2C'],['OUT1','OUT2','BUZO']]
lab={'BUZO':'PISK','K35':'68R a','K3_6':'68R b','P30':'+30','P12F':'BUCK+','OILT':'T olja','OILP':'P olja','P5V':'+5V','IN1C':'IN1 sk','IN2C':'IN2 sk','NTC':'NTC'}
TERMX={}
x=8.89; tcount={2:0,3:0}
for gr in groups:
    if gr==['_SKIP3']: continue
    sizes=[2]*(len(gr)//2) if len(gr)%2==0 else ([3] if len(gr)==3 else [2,3])
    k=0
    for s in sizes:
        ref=f'J{len([p for p in parts if p["ref"].startswith("J") and p["fp"]=="KF301"])+1}'
        nets=[]
        for i in range(s):
            n=gr[k]; net='GND' if n.startswith('GND') else {'P5V':'V5'}.get(n,n)
            P(ref,i+1,snap(x),snap(58.4),net,'C',2.3,None,'TB',1.3); TERMX[n]=snap(x)
            label('GND' if n.startswith('GND') else lab.get(n,n),snap(x),52.3,0.75,90); x+=5.08; k+=1
        part(ref,f'KF301-5.0-{s}P','C474881' if s==2 else 'C474882','KF301',snap(x-5.08*(s+1)/2-0.0),58.4,180,True)
        parts[-1]['fp']='KF301'
        box(snap(x-5.08*s)-2.0,54.6,snap(x-5.08)+2.5,61.8)
    x+=2.54
# ---------- 21 kanalov: R 0805 + EL814S ----------
chans=[('K1/4','K1_4','P15','D23','2k2'),('K1/5','K1_5','P15','D22','2k2'),('K2/4','K2_4','P15','D21','2k2'),
 ('K2/5','K2_5','P15','D19','2k2'),('K2/6','K2_6','P15','D18','2k2'),('K3/2','K3_2','P15','D5','2k2'),
 ('K3/4','K3_4','K35','D4','2k2'),('K3/6','K3_6','K35','D15','2k2'),
 ('K4/2','K4_2','GND','D32','2k2'),('K4/3','K4_3','GND','D33','2k2'),('K4/4','K4_4','GND','D25','2k2'),
 ('K4/5','K4_5','GND','D26','2k2'),('K4/6','K4_6','GND','D27','2k2'),('W','W','GND','D14','4k7'),
 ('VZV','VZV','GND','GPA5','2k2'),('PLOV','PLOV','P15','GPA0','2k2'),('VAR1','VAR1','GND','GPA1','2k2'),
 ('VAR2','VAR2','GND','GPA2','2k2'),('PI','P15','GND','PI_C','2k2'),('IN1','IN1','IN1C','GPA3','2k2'),('IN2','IN2','IN2C','GPA4','2k2')]
fx={n:x for x,n in fingers}
def srcx(c):
    n=c[1]
    if c[0]=='PI': return fx['P15']
    return fx.get(n,TERMX.get(n,100))
chans.sort(key=srcx)
CP=8.89
for k,(name,inp,com,out,rv) in enumerate(chans):
    i=k+1; cx=snap(9.525+CP*k)
    R0805(f'R{i}','4,7 kΩ' if rv=='4k7' else '2,2 kΩ','C17673' if rv=='4k7' else 'C17520',cx,snap(19.3),inp,f'M{i}',vert=True)
    SOP4(f'U{i}',cx,snap(23.5),[f'M{i}',com,'GND','O_'+out])
    label(name,cx+1.27,35.6,0.75,90)
# ---------- ESP32 (DevKit 30-pin na ženskih letvicah) ----------
EX,EY=365*G-OFF,snap(35.56)   # V5.5: ESP32 premaknjen levo, da gre mimo letvice za Pi pri vsaki izvedbi ploscice
bot=['EN','VP','VN','D34','D35','D32','D33','D25','D26','D27','D14','D12','D13','GND','VIN']
top=['D23','D22','TX0','RX0','D21','D19','D18','D5','D17','D16','D4','D2','D15','GND','3V3']
en={n:'O_'+n for n in ['D23','D22','D21','D19','D18','D5','D4','D15','D32','D33','D25','D26','D27','D14','D13']}
en.update({'GND':'GND','3V3':'V33','D17':'SDA','D16':'SCL','D34':'OILT','D35':'OILPD','VIN':'V5','D13':'OW','VP':'TANK1','VN':'TANK2','D2':'HOLD','D12':'KILL','RX0':'URX','TX0':'UTX'})
# ---------- MCP23017 SOIC-28 ----------
mcp={1:'O_GPB0',2:'O_GPB1',3:'O_GPB2',4:'O_GPB3',9:'V33',10:'GND',
     12:'SCL',13:'SDA',15:'GND',16:'GND',17:'GND',18:'MRST',21:'O_GPA0',22:'O_GPA1',23:'O_GPA2',24:'O_GPA3',
     25:'O_GPA4',26:'O_GPA5',27:'IGN',28:'BUZ',5:'X_B4',6:'X_B5',7:'X_B6',8:'X_B7'}
MX,MY=snap(104.0),snap(38.1)
SOIC('U22','MCP23017-E/SO','C47023',MX,MY,28,mcp,9.525,2.0,flip=True); label('MCP23017',MX+8.3,MY+4.8,0.9)
R0805('R27','10 kΩ','C17414',snap(MX+20.5),snap(MY+3.0),'MRST','V33',vert=True)
R0805('C4','100 nF','C49678',snap(MX+20.5),snap(MY+7.0),'V33','GND',vert=True)
# ---------- ULN2003 (izhodi) ----------
uln={1:'O_GPB0',2:'O_GPB0',3:'O_GPB1',4:'O_GPB1',5:'O_GPB2',6:'O_GPB3',7:'BUZ',8:'GND',9:'P15',
     16:'FAN1',15:'FAN1',14:'FAN2',13:'FAN2',12:'OUT1',11:'OUT2',10:'BUZO'}
UX,UY=snap(134.0),snap(40.0)
SOIC('U23','ULN2003ADR','C7512',UX,UY,16,uln,5.4,1.6); label('ULN2003',UX+4.4,UY-2.0,0.8)

# ---------- moduli in priključki ----------
# (V5.6e: podnožji za modula ADS1115 in MPU6050 odstranjeni; ADS1115 je prispajkan čip U29, MPU6050 se priklopi na SENZOR 1-3)
XH4('JS1',149.2-OFF,76*G,'SENZOR 1')
XH4('JS2',162.6-OFF,76*G,'SENZOR 2')
HDR('JPI','Pi 1x2',snap(87.6),snap(48.9),['O_PI_C','GND']); label('Pi11/GND',88.9,51.4,0.6)
# ---------- analogni del + olje ----------
an=[('R30','220 Ω','C17557','V33','FUEL'),('R31','220 Ω','C17557','V33','TEMP'),('R32','47 kΩ','C17713','P15','VDIV'),
    ('R33','10 kΩ','C17414','VDIV','GND'),('R34','10 kΩ','C17414','V33','NTC'),('R28','10 kΩ','C17414','V33','OILT'),
    ('R29','10 kΩ','C17414','OILP','OILPD'),('R35','20 kΩ','C4328','OILPD','GND'),
    ('C1','100 nF','C49678','FUEL','GND'),('C2','100 nF','C49678','TEMP','GND'),('C3','100 nF','C49678','NTC','GND'),
    ('C5','100 nF','C49678','OILT','GND'),('C6','100 nF','C49678','OILPD','GND')]
for k,(r,v,l,a,b) in enumerate(an):
    R0805(r,v,l,snap(9.525+3.81*k),snap(40.0),a,b,vert=True)
# ---------- napajanje ----------
label('HYMER B544 · V5.6f',95,37.7,1.0)

# ================= V5 razširitev (levo, x 0..OFF) =================
XO[0]=0.0
def ZONE(net,x0,y0,x1,y1):
    P('Z'+net,len([p for p in pads if p['ref']=='Z'+net])+1,(x0+x1)/2,(y0+y1)/2,net,'R',x1-x0,y1-y0,'T',0,zone=True)
def C1206(ref,val,lcsc,x,y,n1,n2):   # navpično, pin1 zgoraj
    P(ref,1,x,y+1.5,n1,'R',1.8,1.15,'T'); P(ref,2,x,y-1.5,n2,'R',1.8,1.15,'T'); part(ref,val,lcsc,'1206',x,y,90)
    box(x-1.1,y-2.2,x+1.1,y+2.2)
sn=snap
# vhod +30 -> D1 (SMC, 5 A) -> VPRO (TVS D2) -> Q1 (P-MOSFET, stikalo) -> VINB (pretvornik 5 V + izhod za zaslon)
def TERM2(ref,x,nets,labs,ly=52.9):
    for i,(n,l) in enumerate(zip(nets,labs)):
        P(ref,i+1,sn(x+5.08*i),sn(58.4),n,'C',2.3,None,'TB',1.3); label(l,sn(x+5.08*i),ly,0.75,90)
    part(ref,'KF301-5.0-2P','C474881','KF301',sn(x+2.54),58.4,180,True); box(sn(x)-2.0,54.6,sn(x+5.08)+2.5,61.8)
TERM2('JIN',9.525,['P30X','GND'],['+30','GND'],54.0)
TERM2('JMON',19.685,['GND','VINB'],['GND','12V'])
# D1 navpično: anoda zgoraj (P30X), katoda spodaj (VPRO)
D1X,D1Y=9.6,48.0
P('D1',1,D1X,D1Y-3.4,'VPRO','R',3.3,2.5,'T'); P('D1',2,D1X,D1Y+3.4,'P30X','R',3.3,2.5,'T')
part('D1','SS54C (SMC, 5 A)','C16103','SMC',D1X,D1Y,90); box(D1X-3.2,D1Y-3.7,D1X+3.2,D1Y+3.7)
silk.append(('-',D1X,D1Y-1.2,1.6,0))
ZONE('P30X',8.3,50.2,10.8,58.4)
DIODE('D2','SMBJ24A','C353373',11.0,40.0,'VPRO','GND',smb=True)
ZONE('VPRO',7.7,34.2,10.6,40.9); ZONE('VPRO',7.7,40.5,11.25,45.85)
# Q1 TO-252, obrnjen (nožice zgoraj: levo S, desno G; jeziček = D spodaj)
Q1X=11.0
P('Q1',3,Q1X-2.28,35.4,'VPRO','R',1.2,2.8,'T'); P('Q1',1,Q1X+2.28,35.4,'GATE','R',1.2,2.8,'T')
P('Q1',2,Q1X,28.8,'VINB','R',6.0,6.2,'T')
part('Q1','NCE60P50K','C130104','TO-252',Q1X,31.5,270); box(Q1X-3.4,25.5,Q1X+3.4,36.8)
R0805('R45','100 kΩ','C96346',Q1X,35.4,'VPRO','GATE')
P('DZ1',1,Q1X-1.635,37.8,'VPRO','R',0.9,1.2,'T'); P('DZ1',2,Q1X+1.635,37.8,'GATE','R',0.9,1.2,'T')
part('DZ1','BZT52C12 (12 V)','C19077410','SOD-123',Q1X,37.8,0)
ZONE('VINB',8.3,24.4,21.6,27.6)
ZONE('VINB',14.0,28.0,16.5,31.0); ZONE('VINB',14.8,28.0,16.5,54.0); ZONE('VINB',14.8,51.8,26.0,54.0); ZONE('VINB',23.5,51.8,26.0,58.4)
# AP64500 (SO-8EP): spodaj 1 BST 2 VIN 3 EN 4 RT ; zgoraj 8 SW 7 GND 6 COMP 5 FB
UXX,UYY=sn(20.32),sn(30.48)
SOIC('U24','AP64500SP-13','C2070920',UXX,UYY,8,{1:'BST',2:'VINB',3:'NC_EN',4:'RT',5:'FB',6:'COMP',7:'GND',8:'SW'},5.4,1.6)
P('U24',9,UXX+1.905,UYY+2.7,'GND','R',3.0,2.2,'T')
ZONE('VINB',UXX+1.27-0.3,27.0,UXX+1.27+0.3,UYY)
C1206('C7','10µF 50V','C13585',sn(15.24),sn(24.765),'VINB','GND')
C1206('C8','10µF 50V','C13585',sn(18.415),sn(24.765),'VINB','GND')
R0805('C9','100 nF','C49678',sn(17.78),UYY+2.25,'BST','SW',vert=True)
ZONE('SW',17.0,UYY+2.7,19.6,34.8); ZONE('SW',17.0,34.8,UXX+0.3,UYY+7.6)
L1X,L1Y=sn(23.5),sn(45.7)
P('L1',1,L1X-4.6,L1Y,'SW','R',3.4,4.6,'T'); P('L1',2,L1X+4.6,L1Y,'V5','R',3.4,4.6,'T')
part('L1','4,7 µH 9,5 A MAPM1040F','C280937','SMD 11.5x10',L1X,L1Y,0); box(L1X-5.9,L1Y-5.1,L1X+5.9,L1Y+5.1)
ZONE('SW',17.0,34.8,L1X-4.6+1.7,L1Y+2.3)
for i,cx in enumerate((32.385,35.56,38.735)):
    C1206(f'C{10+i}','22µF 25V','C12891',sn(cx),sn(44.45),'V5','GND')
ZONE('V5',L1X+4.6-1.7,44.9,40.2,L1Y+2.3); ZONE('V5',L1X+4.6-1.7,sn(44.45)+0.9,40.2,48.9)
P('JOUT',1,sn(38.735),sn(58.4),'V5','C',2.3,None,'TB',1.3); P('JOUT',2,sn(43.815),sn(58.4),'GND','C',2.3,None,'TB',1.3)
part('JOUT','KF301-5.0-2P','C474881','KF301',sn(41.275),58.4,180,True); box(sn(38.735)-2.0,54.6,sn(43.815)+2.5,61.8)
ZONE('V5',37.4,44.45+0.9,40.1,62.4)
label('5V Pi',sn(38.735)-2.3,52.0,0.75,90); label('GND',sn(43.815),53.5,0.75,90)
# povratna vezava, kompenzacija, frekvenca
R0805('R36','27 kΩ','C17593',sn(27.305),sn(38.735),'FB','V5',vert=True)
R0805('R37','4,99 kΩ','C17677',sn(27.305),sn(34.29),'GND','FB',vert=True)
R0805('R38','15 kΩ','C17475',sn(29.845),sn(38.1),'CMPN','COMP',vert=True)
R0805('C14','2,7 nF','C237203',sn(29.845),sn(33.655),'GND','CMPN',vert=True)
R0805('R39','200 kΩ','C17539',sn(27.305),sn(28.575),'GND','RT',vert=True)
label('5,1V 5A',35.5,40.6,0.9)
label('HYMER CLUSTER v5.6f · Daniel Klavs · Koper · 2026',60.0,30.9,0.95)

# ---- V5.2: opcijski priključki (DS18B20 1-Wire, 2x nivo rezervoarja) ----
def TERM3(ref,x,nets,labs):
    for i,(n,l) in enumerate(zip(nets,labs)):
        P(ref,i+1,sn(x+5.08*i),sn(58.4),n,'C',2.3,None,'TB',1.3); label(l,sn(x+5.08*i),52.6,0.75,90)
    part(ref,'KF301-5.0-3P','C474882','KF301',sn(x+5.08),58.4,180,True); box(sn(x)-2.0,54.6,sn(x+10.16)+2.5,61.8)
TERM3('JOW',52.07,['V33','OW','GND'],['3V3','TEMP','GND'])
TERM3('JTK',69.85,['TK1','TK2','GND'],['REZ 1','REZ 2','GND'])
R0805('R40','4,7 kΩ','C17673',sn(57.15),sn(36.83),'OW','V33',vert=True)
R0805('R41','220 Ω','C17557',sn(69.85),sn(36.83),'TK1','V33',vert=True)
R0805('R42','220 Ω','C17557',sn(74.93),sn(36.83),'TK2','V33',vert=True)
R0805('R43','10 kΩ','C17414',sn(72.39),sn(36.83),'TK1','TANK1',vert=True)
R0805('R44','10 kΩ','C17414',sn(77.47),sn(36.83),'TK2','TANK2',vert=True)
R0805('C15','100 nF','C49678',sn(80.01),sn(36.83),'TANK1','GND',vert=True)
R0805('C16','100 nF','C49678',sn(82.55),sn(36.83),'TANK2','GND',vert=True)
label('TEMP = do 8x DS18B20 · REZ = uporovno tipalo nivoja',64.0,33.6,0.7)
XH4('JS3',55.88,67*G,'SENZOR 3',lab_up=True)

# ---- V5.3: samodejni izklop (Q1 drzi ESP32), kontakt na MCP, tri lucke mimo Pi-ja ----
def SOT23(ref,val,lcsc,x,y,nets):   # 1 (B) levo spodaj, 2 (E) desno spodaj, 3 (C) zgoraj
    P(ref,1,x,y,nets[0],'R',0.8,1.0,'T'); P(ref,2,x+1.905,y,nets[1],'R',0.8,1.0,'T'); P(ref,3,x+0.9525,y+2.2,nets[2],'R',0.8,1.0,'T')
    part(ref,val,lcsc,'SOT-23',x+0.9525,y+1.1,270); box(x-0.6,y+0.6,x+2.5,y+1.6)
RY=sn(26.035)
R0805('R46','10 kΩ','C17414',sn(33.02),RY,'GATE','QC',vert=True)
R0805('R47','100 kΩ','C96346',sn(35.56),RY,'P15','B2',vert=True)
R0805('R48','20 kΩ','C4328',sn(38.1),RY,'HOLD','B2',vert=True)
R0805('R49','100 kΩ','C96346',sn(40.64),RY,'B2','GND',vert=True)
R0805('R50','10 kΩ','C17414',sn(45.72),RY,'KILL','B3',vert=True)
R0805('R51','100 kΩ','C96346',sn(48.26),RY,'B3','GND',vert=True)
R0805('R52','47 kΩ','C17713',sn(53.34),RY,'P15','IGN',vert=True)
R0805('R53','20 kΩ','C4328',sn(55.88),RY,'IGN','GND',vert=True)
R0805('C18','100 nF','C49678',sn(58.42),RY,'IGN','GND',vert=True)
SOT23('Q2','MMBT3904','C20526',sn(36.195),sn(20.32),['B2','GND','QC'])
SOT23('Q3','MMBT3904','C20526',sn(45.085),sn(20.32),['B3','GND','B2'])
C1206('C17','10µF 50V','C13585',sn(50.8),sn(21.59),'B3','GND')
label('SAMODEJNI IZKLOP',42.0,28.75,0.7)
# (V5.6e: letvica JLED in R54-R56 odstranjeni; lučke so na plošči 1DIN, glej JDIN spodaj)

# ---- V5.3: pretvornik 12 -> 24 V za zaslon (XL6019, po podatkovnem listu: 47 uH, 220 uF/35 V, FB 1,25 V) ----
def ELKO(ref,x,y,npos,nneg):   # SMD elektrolit D8, navpicno: + zgoraj
    P(ref,1,x,y+3.45,npos,'R',2.1,4.1,'T'); P(ref,2,x,y-3.45,nneg,'R',2.1,4.1,'T')
    part(ref,'220µF 35V (D8x10,2)','C242057','SMD D8',x,y,270); box(x-4.15,y-4.15,x+4.15,y+4.15); label('+',x+3.0,y+3.2,1.0)
BY=10.5
ELKO('C19',12.0,BY,'VINB','GND')
ZONE('VINB',9.0,14.0,13.0,24.4); ZONE('VINB',11.0,12.0,20.6,13.2)
L2X=26.0
P('L2',1,L2X-5.6,BY,'VINB','R',3.2,5.4,'T'); P('L2',2,L2X+5.6,BY,'SW24','R',3.2,5.4,'T')
part('L2','47 µH 5 A ZEMS1265-470M','C41415658','SMD 13.5x12.8',L2X,BY,0); box(L2X-6.75,BY-6.4,L2X+6.75,BY+6.4)
# U25 XL6019 (TO-263-5), jezicek (SW) levo, nozice desno: od spodaj 1 GND, 2 EN, 3 SW, 4 VIN, 5 FB
U5X=39.5
P('U25',6,U5X,BY,'SW24','R',9.4,10.8,'T')
for k,n in enumerate(['GND','NC_EN24','SW24','VINB','FB24']):
    P('U25',k+1,U5X+9.15,BY-3.4+1.7*k,n,'R',4.6,1.1,'T')
part('U25','XL6019E1','C73018','TO-263-5',U5X+2.0,BY,180); box(U5X-5.0,BY-5.2,U5X+5.6,BY+5.2)
ZONE('SW24',29.4,BY-2.75,35.5,BY+2.75)
# D3 vodoravno: anoda levo (SW), katoda desno (24 V)
D3X=57.1
P('D3',2,D3X-3.4,BY,'SW24','R',2.5,3.3,'T'); P('D3',1,D3X+3.4,BY,'V24','R',2.5,3.3,'T')
part('D3','SS54C (SMC, 5 A)','C16103','SMC',D3X,BY,180); box(D3X-3.7,BY-3.2,D3X+3.7,BY+3.2)
silk.append(('|',D3X+1.6,BY,1.2,0))
ZONE('SW24',46.35,BY-0.5,53.0,BY+0.5)
ZONE('V24',59.25,BY+1.65,61.75,17.2); ZONE('V24',59.25,15.2,84.97,17.2); ZONE('V24',82.67,8.255,84.97,17.2)
C1206('C21','10µF 50V','C13585',64.5,14.2,'V24','GND')
C1206('C22','10µF 50V','C13585',67.5,14.2,'V24','GND')
ELKO('C20',74.5,11.9,'V24','GND')
# povratna vezava: 20k + 20k zgoraj, 2,2k spodaj -> 1,25 V x (1 + 40/2,2) = 23,98 V
R0805('R57','20 kΩ','C4328',sn(57.15),sn(16.51),'V24','FBM',vert=True)
R0805('R58','20 kΩ','C4328',sn(54.61),sn(16.51),'FBM','FB24',vert=True)
R0805('R59','2,2 kΩ','C17520',sn(52.07),sn(16.51),'FB24','GND',vert=True)
R0805('C24','100 nF','C49678',sn(46.99),sn(17.145),'VINB','GND',vert=True)
for j,(vx,vy) in enumerate([(47.6,5.08),(49.5,5.08),(51.4,5.08),(9.5,6.35),(14.6,6.35),(64.5,10.16),(67.3,10.16),(72.4,6.35),(76.8,6.35)]):
    P('GV',j+1,sn(vx),sn(vy),'GND','C',1.0,None,'TB',0.3)
# sponka 24 V na spodnjem robu (zice od spodaj)
P('J24',1,sn(84.0),sn(8.0),'V24','C',2.3,None,'TB',1.3); P('J24',2,sn(89.08),sn(8.0),'GND','C',2.3,None,'TB',1.3)
part('J24','KF301-5.0-2P','C474881','KF301',sn(86.5),sn(8.0),0,True); box(sn(84.0)-2.0,sn(8.0)-3.4,sn(89.08)+2.5,sn(8.0)+3.8)
label('24V',sn(84.0),13.6,0.75,90); label('GND',sn(89.08),13.6,0.75,90)
label('24 V ZASLON (po želji)',40.0,17.6,0.7)

# ================= V5.5: Raspberry Pi 5 pokonci nad ESP32 (absolutne koordinate) =================
XO[0]=0.0
# Pi obrnjen z deli proti plosci, letvica ob desnem robu, USB/Ethernet gor cez zgornji rob. Rob Pi-ja pri SD: Y0 = 11.95
PX1,PX2,PY1=440*G,444*G,32*G     # notranji stolpec (lihi), zunanji (sodi), nozica 1/2
PIN={13:'PI_ENA',15:'PI_ENB',16:'PI_ENS',29:'PI_EN',31:'PI_IO0',2:'V5',4:'V5',6:'GND',14:'GND',20:'GND',30:'GND',34:'GND',39:'GND',11:'O_PI_C',8:'PI_TX',10:'PI_RX'}
for n in range(1,41):
    P('JP1',n,PX1 if n%2 else PX2,PY1+2.54*((n-1)//2),PIN.get(n,f'NC_JP{n}'),'R' if n==1 else 'C',1.7,None,'TB',1.0)
part('JP1','letvica 2x20 ž (Pi 5)','C2897421','THT 2x20',(PX1+PX2)/2,PY1+2.54*9.5,90,True)
box(PX1-1.4,PY1-1.4,PX2+1.4,PY1+2.54*19+1.4)
HY=PY1-8.37+61.5
holes25=[((PX1+PX2)/2,HY),((PX1+PX2)/2-49.0,HY)]   # M2,5 distancnika
# 5 V do Pi-ja: pas ob zgornjem robu, skozi polje ESP32 in ob desnem robu navzdol do nozic 2 in 4
ZONE('V5',37.4,60.2,228.6,62.4); ZONE('V5',226.0,58.6,278.15,62.4)
ZONE('V5',276.3,16.7,278.15,62.4); ZONE('V5',276.3,16.7,283.2,18.9); ZONE('V5',280.95,16.7,283.2,24.0)
# ---------- ESP32-WROOM-32E modul, prispajkan (antena desno); odtis po podatkovnem listu: korak 1,27, blazinice 0,9 x 1,5 ----------
MXC,MYC=418*G-5.26,73*G
M={1:'GND',2:'V33',3:'ESP_EN',4:'TANK1',5:'TANK2',6:'OILT',7:'OILPD',8:'O_D32',9:'O_D33',10:'O_D25',11:'O_D26',12:'O_D27',13:'O_D14',14:'KILL',
   15:'GND',16:'OW',23:'O_D15',24:'HOLD',25:'ESP_IO0',26:'O_D4',27:'SCL',28:'SDA',29:'O_D5',30:'O_D18',31:'O_D19',33:'O_D21',34:'URX',35:'UTX',36:'O_D22',37:'O_D23',38:'GND'}
for k in range(14): P('U27',1+k,MXC+5.26-1.27*k,MYC+8.75,M.get(1+k,f'NC_M{1+k}'),'R',0.9,1.5,'T')
for j in range(10): P('U27',15+j,MXC-12.5,MYC+5.715-1.27*j,M.get(15+j,f'NC_M{15+j}'),'R',1.5,0.9,'T')
for i in range(14): P('U27',25+i,MXC-11.25+1.27*i,MYC-8.75,M.get(25+i,f'NC_M{25+i}'),'R',0.9,1.5,'T')
part('U27','ESP32-WROOM-32E-N8','C701342','ESP32-WROOM-32E',MXC,MYC,180)
box(MXC-12.75,MYC-9.0,MXC+12.75,MYC+9.0); label('ESP32',MXC-2.0,MYC,1.2); label('antena',MXC+9.6,MYC,0.6,90)
keepouts.append((MXC+6.4,MYC-9.4,MXC+13.3,MYC+9.4))
R0805('C28','100 nF','C49678',MXC+5.26-0.635,sn(57.4),'V33','GND')
# 3,3 V regulator (AMS1117-3.3, SOT-223 obrnjen: nozice zgoraj 3-2-1, jezicek spodaj)
RXC,RYC=372*G,82*G
P('U26',3,RXC-2.3,RYC+3.15,'VREG','R',1.0,2.0,'T'); P('U26',2,RXC,RYC+3.15,'V33','R',1.0,2.0,'T'); P('U26',1,RXC+2.3,RYC+3.15,'GND','R',1.0,2.0,'T')
P('U26',4,RXC,RYC-3.15,'V33','R',3.3,2.0,'T')
part('U26','AMS1117-3.3','C6186','SOT-223',RXC,RYC,90); box(RXC-3.3,RYC-1.8,RXC+3.3,RYC+1.8)
ZONE('VREG',RXC-2.8,RYC+3.0,RXC-1.8,58.2); ZONE('VREG',231.0,56.6,RXC-1.8,58.2); ZONE('VREG',231.0,55.0,232.0,57.0)
C1206('C26','10µF 50V','C13585',364*G,84*G,'VREG','GND')
C1206('C25','22µF 25V','C12891',sn(241.3),sn(51.4),'V33','GND')
label('3V3',RXC,RYC,0.7)
# EN: 10 k + 1 uF; povezave do Pi-ja (serijska, EN, IO0) cez 470 ohm; PROG = rezervne luknje za nalaganje brez Pi-ja
RY2=67*G
R0805('R60','470 Ω','C17710',364*G,RY2,'URX','PI_TX',vert=True)
R0805('R61','470 Ω','C17710',368*G,RY2,'UTX','PI_RX',vert=True)
R0805('R63','470 Ω','C17710',372*G,RY2,'ESP_EN','PI_EN',vert=True)
R0805('R64','470 Ω','C17710',376*G,RY2,'ESP_IO0','PI_IO0',vert=True)
R0805('R62','10 kΩ','C17414',380*G,RY2,'ESP_EN','V33',vert=True)
R0805('C29','1 µF','C28323',384*G,RY2,'ESP_EN','GND',vert=True)
def BTN(ref,x,y,na,nb,name):   # TS-1187A-B-A-B 5,1x5,1 (C318884): 4 blazinice, razmik 3,7, razpon 6,5; vezano diagonalno
    P(ref,1,x-3.0,y+1.85,na,'R',1.2,0.9,'T'); P(ref,2,x+3.0,y+1.85,'NC_'+ref+'b','R',1.2,0.9,'T')
    P(ref,3,x-3.0,y-1.85,'NC_'+ref+'c','R',1.2,0.9,'T'); P(ref,4,x+3.0,y-1.85,nb,'R',1.2,0.9,'T')
    part(ref,'tipka TS-1187A','C318884','SW-SMD-4P 5.1x5.1',x,y,0); box(x-2.55,y-2.55,x+2.55,y+2.55); label(name,x,y+2.65,0.55)
BTN('SW1',366*G,60*G,'ESP_EN','GND','RESET')
BTN('SW2',379*G,60*G,'ESP_IO0','GND','BOOT')
label('Pi 5',PX1-3.2,45.0,1.2,90); label('1',PX1-2.0,PY1,0.7); label('2',PX2+2.0,PY1,0.7)
XO[0]=OFF

# gumb za zbujanje (po izbiri): +12 V -47k- gumb -47k- baza Q2; brez gumba plosca dela enako
HDR('JWK','letvica 1x2 ž',137*G,73*G,['WK1','WK2'],lcsc='C49661')
R0805('R65','47 kΩ','C17713',133*G,73*G,'VPRO','WK1',vert=True)
R0805('R66','47 kΩ','C17713',145*G,73*G,'WK2','B2',vert=True)
label('GUMB',137*G+1.27,73*G-4.3,0.8); label('zbujanje',137*G+1.27,73*G-5.6,0.6)

# ---- V5.6c: rezervno nalaganje (PROG), piskac, rezervne nozice MCP, lucke ----
XO[0]=0.0
YB2=79*G
HDR('JPG','letvica 1x6',334*G,YB2,['VUSB','GND','PRX','UTX','DTR','RTS'],lcsc='C40877')
for i,t in enumerate(['5V','GND','RX','TX','DTR','RTS']): label(t,334*G+2.54*i,YB2-2.3,0.55)
label('PROG',209.9,52.3,0.6)
def SMA(ref,x,y,nk,na,k='L'):   # SS14 SMA (DO-214AC): blazinici +-2,0 mm, 2,2 x 1,8; k = stran katode (L, R, D)
    if k in 'LR':
        s_=-1 if k=='L' else 1
        P(ref,1,x+2.0*s_,y,nk,'R',2.2,1.8,'T'); P(ref,2,x-2.0*s_,y,na,'R',2.2,1.8,'T'); box(x-3.3,y-1.4,x+3.3,y+1.4)
        silk.append(('|',x+0.6*s_,y,1.2,0)); rot=0 if k=='L' else 180
    else:
        P(ref,1,x,y-2.0,nk,'R',1.8,2.2,'T'); P(ref,2,x,y+2.0,na,'R',1.8,2.2,'T'); box(x-1.4,y-3.3,x+1.4,y+3.3); rot=90
    part(ref,'SS14','C2480','SMA',x,y,rot)
SMA('D11',229.8,57.4,'VREG','V5','R'); ZONE('V5',227.0,57.4,228.6,58.8)   # 5 V s plosce -> regulator 3,3 V
SMA('D12',230.9,47.8,'VREG','VUSB','L')                                   # 5 V iz USB vmesnika -> regulator 3,3 V
SMA('D13',208.5,51.0,'PRX','URX','D')                                     # RX: vmesnik lahko samo vlece na 0 (varno tudi pri 5 V)
R0805('R74','4,7 kΩ','C17673',359*G,83*G,'URX','V33',vert=True)
R0805('R75','10 kΩ','C17414',231.0,45.4,'DTR','QBA'); R0805('R76','10 kΩ','C17414',235.2,45.4,'RTS','QBB')
SOT23('Q8','MMBT3904','C20526',238.6,45.1,['QBA','RTS','ESP_EN'])          # samodejni reset (kot na razvojni ploscici)
SOT23('Q9','MMBT3904','C20526',242.4,45.1,['QBB','DTR','ESP_IO0'])
HDR('JRZ','letvica 1x6',296*G,YB2,['V33','GND','X_B7','X_B6','X_B5','X_B4'],lcsc='C40877')
label('3V3 GND B7 B6 B5 B4',182.2,YB2,0.55); label('REZ',186.9,52.3,0.6)
def LED(ref,x,name,src):
    R0805('R'+ref,'1 kΩ','C17513',x,67*G,src,'LA'+ref,vert=True)
    R0805('LD'+ref,'LED rdeča 0805','C84256',x,73*G,'LA'+ref,'GND',vert=True)
    parts[-1]['rot']=270   # JLCPCB predogled: '+' (anoda) mora biti spodaj
    label(name,x,73*G+2.3,0.6)
LED('71',67*G,'5V','V5'); LED('72',71*G,'3V3','V33'); LED('73',75*G,'ESP','HOLD')

# ================= V5.6e: priključek za ploščo 1DIN (ploščati kabel 2x7, enak razpored kot J1 na plošči Hymer_DIN_V1) =================
# 1,2 +5V · 3,4 GND · 5 L1 olje · 6 L2 aku · 7 L3 svečke · 8 L4 temp · 9 LW osvetlitev · 10 ENA · 11 ENB · 12 ENS · 13 WAKE · 14 GND
# L1-L3: katoda lučke gre čez diodo na žico vozila, ki ob vklopu lučke pade na maso -> delujejo tudi brez Pi-ja in ESP32.
# L4 in LW vklaplja MCP23017 (B4, B5) čez tranzistor. Vrtljivi gumb gre čez 470 ohm naravnost na Pi (GPIO27, 22, 23).
# WAKE: tipka VKLOP na masi potegne vrata Q1 čez 10 k -> plošča se zbudi kot ob kontaktu.
XO[0]=0.0
JDX,JDY=116*G,71*G
JD=['V5','V5','GND','GND','DL1','DL2','DL3','DL4','DLW','ENA','ENB','ENS','WAKE','GND']
for n in range(14):
    P('JDIN',n+1,JDX-7.62+2.54*(n//2),JDY+(-1.27 if n%2==0 else 1.27),JD[n],'R' if n==0 else 'C',1.8,None,'TB',1.1)
part('JDIN','IDC 2x7 2,54','C11215','IDC-2x7',JDX,JDY,0,True); box(JDX-10.2,JDY-4.5,JDX+10.2,JDY+4.5)
label('1DIN PLOŠČA (kabel 2x7)',JDX,JDY-5.6,0.7); label('1',JDX-9.3,JDY-1.3,0.7)
ZONE('V5',JDX-7.62-0.7,JDY-1.27,JDX-7.62+0.7,60.4)
SMA('D14',104*G,37*G,'K3_4','DL1','D'); SMA('D15',110*G,37*G,'K3_6','DL2','D'); SMA('D16',116*G,37*G,'K1_5','DL3','D')
label('OLJE AKU SVEČ',110*G,18.9,0.6)
R0805('R77','1 kΩ','C17513',124*G,RY,'X_B4','BQ10',vert=True)
R0805('R78','1 kΩ','C17513',128*G,RY,'X_B5','BQ11',vert=True)
SOT23('Q10','MMBT3904','C20526',123*G,32*G,['BQ10','GND','DL4'])
SOT23('Q11','MMBT3904','C20526',130*G,32*G,['BQ11','GND','DLW'])
R0805('R79','470 Ω','C17710',136*G,65*G,'ENA','PI_ENA',vert=True)
R0805('R80','470 Ω','C17710',136*G,71*G,'ENB','PI_ENB',vert=True)
R0805('R81','470 Ω','C17710',136*G,77*G,'ENS','PI_ENS',vert=True)
R0805('R82','10 kΩ','C17414',140*G,71*G,'WAKE','GATE',vert=True)
XO[0]=OFF

# ================= V5.6e: ADS1115 kot čip, obrati iz valovitosti napajanja, zakasnitev izklopa =================
XO[0]=OFF
def _crta(net,x0,y0,x1,y1,w=0.25):   # ozek bakren vod (ročna povezava drobnih nožic)
    ZONE(net,min(x0,x1)-w/2,min(y0,y1)-w/2,max(x0,x1)+w/2,max(y0,y1)+w/2)
def VSSOP10(ref,val,lcsc,xc,yc,nets):
    """TI DGS (VSSOP-10): korak 0,5, blazinice 0,3 x 1,45, razmik vrst 4,4. Nožica 1 levo spodaj, 10 levo zgoraj.
    Vsaka uporabljena nožica je ročno razpeljana do blazinice 0,8 x 0,8 na mreži (korak 1,27), kamor se priklopi usmerjevalnik."""
    for k in range(5):
        for vrsta,pin,s_ in ((0,k+1,-1),(1,10-k,1)):
            n=nets.get(pin); px=xc+(k-2)*0.5
            P(ref,pin,px,yc+s_*2.2,n or f'NC_{ref}{pin}','R',0.3,1.45,'T')
            if not n: continue
            tx=xc+(k-2)*1.27; ye=yc+s_*8*G
            yt=yc+s_*(3.3 if k in (0,4) else 3.8 if k in (1,3) else 3.3)
            _crta(n,px,yc+s_*2.2,px,yt)
            if k!=2: _crta(n,px,yt,tx,yt)
            _crta(n,tx,yt,tx,ye)
            ZONE(n,tx-0.4,ye-0.4,tx+0.4,ye+0.4)
    part(ref,val,lcsc,'VSSOP-10',xc,yc,0); box(xc-1.6,yc-1.5,xc+1.6,yc+1.5); label('ADS1115',xc+5.0,yc-3.0,0.6)
VSSOP10('U29','ADS1115IDGSR','C37593',32*G,76*G,{1:'GND',3:'GND',4:'FUEL',5:'TEMP',6:'VDIV',7:'NTC',8:'V33',9:'SDA',10:'SCL'})
R0805('C30','100 nF','C49678',42*G,76*G,'V33','GND',vert=True)
# Obrati iz valovitosti napajanja (alternator): 12 V -> RC filter -> ojačevalnik x14 -> primerjalnik s histerezo -> Q12 na isti vhod kot W (D14).
# Vklop v programu: MCP B6 kot izhod na 0 (emitor Q12). Ob zagonu je B6 vhod -> vezje ne vpliva na vhod W.
SOIC('U28','LM358DR2G','C7950',70*G,71*G,8,{1:'RPA',2:'RPN',3:'RPB',4:'GND',5:'RPP',6:'RPB',7:'RPO',8:'V5'},5.4,1.6)
for ref,val,lcsc,gx,gy,a,b in (('C31','2,7 nF','C237203',58,70,'RP1','GND'),('C32','100 nF','C49678',58,78,'RP1','RP2'),
    ('R84','10 kΩ','C17414',62,78,'RP2','RPN'),('R85','200 kΩ','C17539',66,78,'RPN','RPA'),
    ('R86','10 kΩ','C17414',62,70,'V33','RPB'),('R87','10 kΩ','C17414',66,70,'RPB','GND'),('C33','100 nF','C49678',82,70,'RPB','GND'),
    ('R88','10 kΩ','C17414',82,78,'RPA','RPP'),('R89','200 kΩ','C17539',86,78,'RPP','RPO'),('R90','10 kΩ','C17414',86,70,'RPO','BQ12')):
    R0805(ref,val,lcsc,gx*G,gy*G,a,b,vert=True)
R0805('C34','100 nF','C49678',73*G,53.0,'V5','GND')
SOT23('Q12','MMBT3904','C20526',57*G,52.4,['BQ12','X_B6','O_D14'])
label('OBRATI IZ NAPAJANJA',73*G,43.0,0.6)
XO[0]=0.0
R0805('R83','4,7 kΩ','C17673',45*G,86*G,'VINB','RP1',vert=True)
# (kondenzatorja za tipko VKLOP ni: tipko se drži, dokler se plošča ne zbudi – odločitev 18. 12.)
XO[0]=OFF

# ---------- prag na vhodih lučk: 470 Ω vzporedno z diodo sklopnika ----------
# Brez njega sklopnik vklopi že pri ~2 V. V vozilu je na žici dolgih luči pri kratkih lučeh 3,6 V (stara masa žarometa),
# zato je modri znak gorel ves čas. S 470 Ω (ob 2,2 kΩ zaporedno) vhod vklopi šele nad ~6,5 V; pri 12 V gre skozi diodo še ~2,3 mA.
# Ne dobijo ga: W (izmenični signal alternatorja), K3/4 in K3/6 (olje, akumulator: lučki z lastnim tokokrogom), PI (kontakt: med zaganjanjem
# napetost pade in Pi se ne sme ugasniti), IN1/IN2 (prosta vhoda za poljubno napetost).
PRAG={'K1/4','K1/5','K2/4','K2/5','K2/6','K3/2','K4/2','K4/3','K4/4','K4/5','K4/6','VZV','PLOV','VAR1','VAR2'}
for k,(name,inp,com,out,rv) in enumerate(chans):
    if name not in PRAG: continue
    i=k+1; cx=snap(9.525+CP*k); yy=21.6
    P(f'R{100+i}',1,cx+0.77,yy,f'M{i}','R',0.5,0.6,'T'); P(f'R{100+i}',2,cx+1.77,yy,com,'R',0.5,0.6,'T')
    part(f'R{100+i}','470 Ω','C25117','0402',cx+1.27,yy,0)
    ZONE(f'M{i}',cx+0.42,yy,cx+0.75,22.6); ZONE(com,cx+1.79,yy,cx+2.12,22.6)

# ================= V5.6e: telo plošče višje za 7,62 mm (12 korakov mreže) =================
# Vrsta sklopnikov spodaj ostane, vse nad njo (čipi, ESP32, sponke, pas +5 V) gre gor; levi napajalni del ostane, gor gredo le sponke.
# Pi 5 in njegova distančnika ostanejo na mestu (Pi je že prej segal čez zgornji rob), zato se zunanja mera plošče ne spremeni.
DV=12*G
def _prag(x): return 51.0 if x<93.4 else 34.6 if x<278.3 else 1e9
_sr={}
for p in pads:
    if not p.get('zone'): _sr.setdefault(p['ref'],[]).append(p)
_gor=set()
for r,ps in _sr.items():
    cx=sum(p['x'] for p in ps)/len(ps); cy=sum(p['y'] for p in ps)/len(ps)
    if cy>_prag(cx): _gor.add(r)
for p in pads:
    if p.get('zone'):
        y0,y1=p['y']-p['h']/2,p['y']+p['h']/2; t=_prag(p['x'])
        if y0>t: p['y']+=DV
        elif y1>t: p['h']+=DV; p['y']+=DV/2
    elif p['ref'] in _gor: p['y']+=DV
for q in parts:
    if q['ref'] in _gor: q['y']+=DV
outlines=[(x0,y0+DV,x1,y1+DV) if (y0+y1)/2>_prag((x0+x1)/2) else (x0,y0,x1,y1) for x0,y0,x1,y1 in outlines]
silk=[(t,x,y+DV,s,r) if y>max(_prag(x),36.6) else (t,x,y,s,r) for t,x,y,s,r in silk]
keepouts=[(x0,y0+DV,x1,y1+DV) for x0,y0,x1,y1 in keepouts]
TOP=TOP+DV

# ================= V5.6f (20. 12.): tipalo nagiba LIS3DH kot čip + dvižna upora vodila I2C =================
# Dodano PO premiku telesa plošče, zato so tu KONČNE koordinate. Tipalo svetlobe odpade (dan/noč po soncu iz GPS-a),
# modul za nagib na kablu tudi: čip je na plošči, osi in ničlo nastavi Pi (nastavitve.json, "nagib").
# LIS3DHTR (C15134, 2,2 $) namesto MPU-6050 (C24112, 21,5 $ pri JLCPCB 20. 12. 2026).
# Dvižna upora 4,7 k na SDA in SCL: odkar sta ADS1115 in tipalo nagiba čipa (ne modula s svojimi upori), jih na vodilu sicer ne bi bilo.
XO[0]=0.0
def LGA16_LIS3DH(ref,xc,yc):
    """LIS3DHTR (LGA-16, 3 x 3 mm, korak 0,5; razpored 5 blazinic levo/desno, 3 zgoraj/spodaj). Nožica 1 levo zgoraj, štetje v
    nasprotni smeri urinega kazalca (pogled od zgoraj): 1-5 levo navzdol, 6-8 spodaj, 9-13 desno navzgor, 14-16 zgoraj.
    1 Vdd_IO · 4 SCL · 5 GND · 6 SDA · 7 SA0 (na 3,3 V: naslov 0x19) · 8 CS (na 3,3 V: I2C) · 10 RES (GND) · 12 GND · 14 Vdd.
    Blazinice 0,28 x 0,6, središča 1,2 mm od sredine. Uporabljene nožice so ročno razpeljane do blazinic 0,8 x 0,8 na mreži."""
    N={1:'V33',4:'SCL',5:'GND',6:'SDA',7:'V33',8:'V33',10:'GND',12:'GND',14:'V33'}
    lega={}
    for k in range(5): lega[1+k]=(-1.2,1.0-0.5*k,'L'); lega[9+k]=(1.2,-1.0+0.5*k,'D')
    for k in range(3): lega[6+k]=(-0.5+0.5*k,-1.2,'S'); lega[14+k]=(0.5-0.5*k,1.2,'Z')
    for pin,(dx,dy,st) in lega.items():
        n=N.get(pin)
        if st in 'LD': P(ref,pin,xc+dx,yc+dy,n or f'NC_{ref}{pin}','R',0.6,0.28,'T')
        else: P(ref,pin,xc+dx,yc+dy,n or f'NC_{ref}{pin}','R',0.28,0.6,'T')
    def pot(n,tocke,pad=True):
        for (x0,y0),(x1,y1) in zip(tocke,tocke[1:]): _crta(n,xc+x0,yc+y0,xc+x1,yc+y1)
        if pad:
            x,y=tocke[-1]; ZONE(n,xc+x-0.4,yc+y-0.4,xc+x+0.4,yc+y+0.4)
    pot('V33',[(-1.2,1.0),(-5*G,1.0),(-5*G,2*G)])                       # 1 Vdd_IO
    pot('SCL',[(-1.2,-0.5),(-7*G,-0.5),(-7*G,-G)])                      # 4
    pot('GND',[(-1.2,-1.0),(-5*G,-1.0),(-5*G,-3*G)])                    # 5
    pot('SDA',[(-0.5,-1.2),(-0.5,-2.4),(-G,-2.4),(-G,-7*G)])            # 6
    pot('V33',[(0.0,-1.2),(0.0,-2.4),(0.5,-2.4)],pad=False)             # 7 SA0 -> k 8
    pot('V33',[(0.5,-1.2),(0.5,-2.4),(G,-2.4),(G,-7*G)])                # 8 CS
    pot('GND',[(1.2,-0.5),(5*G,-0.5),(5*G,-G)])                         # 10 RES
    pot('GND',[(1.2,0.5),(5*G,0.5),(5*G,G)])                            # 12
    pot('V33',[(0.5,1.2),(0.5,2.4),(G,2.4),(G,7*G)])                    # 14 Vdd
    part(ref,'LIS3DHTR','C15134','LGA-16 3x3',xc,yc,0); box(xc-1.5,yc-1.5,xc+1.5,yc+1.5); label('NAGIB',xc-6.6,yc-0.2,0.6,90)
    silk.append(('o',xc-2.1,yc+2.1,0.6,0))                       # oznaka nožice 1
MPX,MPY=140*G,89*G
LGA16_LIS3DH('U30',MPX,MPY)
R0805('C37','100 nF','C49678',152*G,84*G,'V33','GND',vert=True)      # Vdd
R0805('C38','100 nF','C49678',152*G,92*G,'V33','GND',vert=True)      # Vdd_IO
R0805('R91','4,7 kΩ','C17673',128*G,92*G,'SDA','V33',vert=True)
R0805('R92','4,7 kΩ','C17673',128*G,84*G,'SCL','V33',vert=True)
XO[0]=OFF
# ================= V5.6f: piskač na plošči (aktiven, 5 V, TMB12A05, premer 12 mm, razmik nožic 7,6 mm) =================
# + na V5, - na izhod BUZO (ULN2003, nožica 10; isti izhod kot sponka PISK). Končne koordinate.
XO[0]=0.0
BZX,BZY=338*G,64*G
P('BZ1',1,BZX-6*G,BZY,'V5','R',1.9,None,'TB',1.0)
P('BZ1',2,BZX+6*G,BZY,'BUZO','C',1.9,None,'TB',1.0)
part('BZ1','piskač TMB12A05 5 V','C781860','BUZ-12x9.5',BZX,BZY,0,True)
label('+',BZX-6*G,BZY+2.0,0.9); label('PISK',BZX,BZY+2.6,0.6)
XO[0]=OFF
