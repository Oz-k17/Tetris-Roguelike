import numpy as np, math, sys
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt as DT, gaussian_filter as GF
hx=lambda s:np.array([int(s[i:i+2],16) for i in (1,3,5)],float)
R=lambda *c:np.array([hx(x) for x in c])
RAMP={
'ice':R('#050d14','#0c2632','#133a47','#1f5661','#3a7f86','#74b8b5','#b9e6dc','#f1fff8'),
'crys':R('#0c2632','#1f5661','#3a7f86','#5fb0b4','#8fdcd8','#c8f4ea','#f5fffb','#ffffff'),
'rock':R('#050d14','#0c2632','#133a47','#1f5661','#3a7f86','#74b8b5','#b9e6dc','#f1fff8'),
'fur':R('#071420','#142f42','#27506a','#4d7f9a','#86b2c2','#bfe0e2','#eafaf4','#ffffff'),
'snow':R('#12303f','#2a5a6c','#4f8a98','#86bcc2','#b9e0dc','#def4ec','#f5fffa','#ffffff'),
'skin':R('#1a2c3a','#3f5c70','#6f90a0','#a3c0c6','#cfe2e0','#ecf5ee','#ffffff'),
'blue':R('#060a1c','#101a3c','#1c2e62','#2f4b8e','#4f75b8','#86a8dc','#c4d8f6'),
'dark':R('#04070c','#0a121c','#14202e','#223446','#38506a','#5f7f9c'),
'violet':R('#0c0718','#1e1238','#36225c','#563a88','#8160b8','#b394e0','#e4d2fa'),
'red':R('#12060a','#300d16','#5c1622','#942634','#cc4048','#f07a70','#ffc4b0'),
'gold':R('#1c0e08','#4a2810','#865016','#c4842a','#f0b848','#ffe08a','#fffbd8'),
'green':R('#04140f','#0c3026','#1a5a48','#2f8c70','#60c09c','#a8ead0','#eafff4'),
'wood':R('#120a08','#2a1810','#4a2c1c','#74482c','#a4703e','#d0a068'),
}
WARM=R('#1a0d10','#3b1a18','#6f3019','#b3561f','#ee8b2e','#ffc766','#fff2c4')
ROUGH={'rock':6,'ice':2.6,'fur':2.2,'snow':1.2,'wood':1.5,'green':1.5}
B=np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]])/16+1/32
class M:
    def __init__(s,W=150,H=160,k=1.0,seed=1):
        s.k=k;s.W=int(W*k);s.H=int(H*k);s.Y,s.X=np.mgrid[0:s.H,0:s.W].astype(float);s.X/=k;s.Y/=k
        s.z=np.full((s.H,s.W),-1e9);s.m=np.zeros((s.H,s.W),int);s.names=[''];s.rng=np.random.default_rng(seed);s.post=[];s.p=np.zeros((s.H,s.W),int);s.n=0
    def put(s,z,mask,mat):
        if mat not in s.names:s.names.append(mat)
        s.n+=1;t=mask&(z>s.z);s.z[t]=z[t];s.m[t]=s.names.index(mat);s.p[t]=s.n
    def ell(s,cx,cy,rx,ry,z,mat,a=0):
        c,d=math.cos(math.radians(a)),math.sin(math.radians(a));x,y=s.X-cx,s.Y-cy
        q=1-((x*c+y*d)/rx)**2-((-x*d+y*c)/ry)**2;s.put(z+np.sqrt(np.maximum(q,0))*min(rx,ry),q>0,mat)
    def cap(s,x1,y1,r1,x2,y2,r2,z1,z2,mat):
        vx,vy=x2-x1,y2-y1;t=np.clip(((s.X-x1)*vx+(s.Y-y1)*vy)/(vx*vx+vy*vy+1e-9),0,1)
        d2=(s.X-x1-t*vx)**2+(s.Y-y1-t*vy)**2;r=r1+(r2-r1)*t;q=r*r-d2;s.put(z1+(z2-z1)*t+np.sqrt(np.maximum(q,0)),q>0,mat)
    def chain(s,pts,mat):
        for a,b in zip(pts,pts[1:]):s.cap(a[0],a[1],a[2],b[0],b[1],b[2],a[3] if len(a)>3 else 0,b[3] if len(b)>3 else 0,mat)
    def poly(s,pts,z,mat,b=4,h=1.0,rib=None):
        im=Image.new('L',(s.W,s.H));ImageDraw.Draw(im).polygon([(x*s.k,y*s.k) for x,y in pts],fill=255);k=np.array(im)>0
        d=np.minimum(DT(k)/s.k,b)*h;zz=z+d
        if rib:zz=zz+rib[0]*np.abs(((s.X*rib[2]+s.Y*rib[3])/rib[1])%1-.5)*2
        s.put(zz,k,mat)
    def dot(s,x,y,w,h,c):s.post.append((x,y,w,h,c))
    def noise(s,sc,o=2):
        out=0;a=1;t=0
        for i in range(o):
            q=max(1.5,sc/2**i);g=s.rng.random((int(s.H/s.k/q)+3,int(s.W/s.k/q)+3));y=s.Y/q;x=s.X/q;yi=y.astype(int);xi=x.astype(int);fy=y-yi;fx=x-xi
            out=out+a*((g[yi,xi]*(1-fx)+g[yi,xi+1]*fx)*(1-fy)+(g[yi+1,xi]*(1-fx)+g[yi+1,xi+1]*fx)*fy);t+=a;a*=.5
        return out/t
    def render(s,name,warm=1.0,lx=-10,ly=134):
        body=s.m>0;n1=s.noise(11);n2=s.noise(5);z=np.where(body,s.z,0).copy()
        for i,nm in enumerate(s.names):
            if nm in ROUGH:
                r=ROUGH[nm];a=np.round(n1*5)/5*r+n2*r*.5;z=np.where(s.m==i,z+a,z)
        # normals inside each part only: clamp the jumps between parts
        dy,dx=np.gradient(z,1/s.k);dx=np.clip(dx,-2.2,2.2);dy=np.clip(dy,-2.2,2.2);nz=1/np.sqrt(dx*dx+dy*dy+1);nx,ny=-dx*nz,-dy*nz
        lam=np.clip(nx*.42-ny*-.0-ny*0+ny*-.72+nz*.55,0,1)
        # contact shadow: nearby higher part
        zb=GF(np.where(body,s.z,np.where(body,s.z,0).min() if body.any() else 0),3*s.k);occ=np.clip((zb-np.where(body,s.z,0))/16,0,.45)
        v=.10+.80*lam**1.1*np.clip(1.22-(s.Y-30)/230,.45,1)-occ
        vx,vy=lx-s.X,ly-s.Y;vl=np.sqrt(vx*vx+vy*vy+900);w=np.clip((nx*vx+ny*vy+nz*30)/vl,0,1)*np.clip(1-vl/125,0,1)**1.15*1.0*warm-occ*.6
        pad=lambda a,dy,dx:np.pad(a,((1,1),(1,1)))[1+dy:1+dy+a.shape[0],1+dx:1+dx+a.shape[1]]
        ed=body&~(pad(body,-1,0)&pad(body,1,0)&pad(body,0,-1)&pad(body,0,1))
        rim=body&~pad(body,-1,0)|(body&~pad(body,-1,1));up=np.pad(body,((2,0),(0,0)))[:-2];rim=(body&~up&~ed)
        # part seams
        seam=np.zeros_like(body)
        for d in ((-1,0),(0,-1),(1,0),(0,1)):
            zz=np.pad(s.z,((1,1),(1,1)),constant_values=-1e9)[1+d[0]:1+d[0]+s.H,1+d[1]:1+d[1]+s.W];seam|=(zz-s.z>5)&(zz>-1e8)
        b=np.tile(B,(s.H//4+1,s.W//4+1))[:s.H,:s.W];img=np.zeros((s.H,s.W,3))
        v=np.where(rim,np.maximum(v,.80),v);v=np.where(seam&body,v*.35,v)
        for i,nm in enumerate(s.names):
            if not i:continue
            r=RAMP[nm];q=np.clip(np.floor(np.clip(v,0,1)*(len(r)-1)+b),0,len(r)-1).astype(int);img=np.where((s.m==i)[...,None],r[q],img)
        wi=np.clip(np.floor(np.clip(w*1.05-.12,0,1)*(len(WARM)-1)+b),0,len(WARM)-1).astype(int);wc=WARM[wi]
        img=np.where(((wi>0)&body&(wc.sum(2)>img.sum(2)*.92))[...,None],wc,img)
        img=np.where(ed[...,None],hx('#050d14'),img)
        a=np.where(body,255,0).astype('uint8');im=Image.fromarray(np.dstack([img.astype('uint8'),a]),'RGBA');d=ImageDraw.Draw(im)
        for x,y,w_,h_,c in s.post:
            X,Y=round(x*s.k),round(y*s.k);d.rectangle([X,Y,X+max(1,round(w_*s.k))-1,Y+max(1,round(h_*s.k))-1],fill=c)
        im=im.crop(im.getbbox())
        al=im.getchannel('A');q=im.convert('RGB').quantize(63,dither=0);q=q.point(lambda v:v) if 0 else q;im=q.convert('RGB').convert('RGBA');im.putalpha(al);im.save(f'out/{name}.png');return im
W='#f1fff8';K='#050d14';RD='#ff5a4f';CY='#8ff6ff';GD='#ffd36b'
def eyes(m,x,y,dx,w=6,h=4,c=W,s=3):
    m.dot(x-s,y-2,w+2*s,h+3,K);m.dot(x+dx-s,y-2,w+2*s,h+3,K);m.dot(x,y,w,h,c);m.dot(x+dx,y,w,h,c)
def wolf(m):
    m.chain([(118,88,15,0),(138,66,12,-2),(146,40,8,-2),(140,22,2,-2)],'fur')
    m.ell(98,92,36,27,0,'fur');m.ell(62,88,30,32,6,'fur');m.ell(112,98,24,28,4,'fur')
    m.chain([(118,108,13,2),(126,126,9,2),(116,146,8,2),(106,150,7,4)],'fur');m.chain([(100,110,12,-8),(96,130,8,-8),(92,150,7,-8)],'fur')
    m.chain([(66,104,13,14),(62,130,9,14),(60,148,8,16),(50,151,7,18)],'fur');m.chain([(48,102,11,0),(38,128,8,0),(34,148,7,2),(26,151,6,2)],'fur')
    m.cap(58,78,24,46,56,20,10,16,'fur');m.ell(42,54,22,19,20,'fur');m.cap(34,58,12,10,68,7,28,30,'fur');m.cap(36,72,7,16,80,4,20,20,'fur')
    m.poly([(40,42),(46,12),(58,42)],34,'fur',5);m.poly([(24,44),(26,18),(40,38)],28,'fur',5)
    for x,y,h in ((66,58,22),(80,64,26),(95,66,24),(109,70,18)):m.poly([(x-6,y+6),(x+4,y-h),(x+8,y+6)],22,'crys',4,1.4)
    m.dot(3,62,6,5,K);eyes(m,24,50,16,5,3,RD,2);
    for x in (12,18,25):m.dot(x,74,2,5,W)
def yuki(m):
    m.chain([(75,40,24,-10),(48,84,18,-12),(36,128,12,-12),(26,146,3,-12)],'dark');m.chain([(75,40,24,-10),(102,84,18,-12),(116,126,12,-12),(126,146,3,-12)],'dark')
    m.cap(75,72,17,75,128,34,0,0,'snow');m.poly([(42,122),(108,122),(126,152),(104,146),(88,156),(72,147),(54,157),(40,147),(22,153)],8,'snow',10,.8,(3,13,1,.1))
    m.chain([(60,72,12,10),(36,90,14,14),(20,112,15,16)],'snow');m.chain([(90,72,12,10),(114,84,14,14),(130,70,15,16)],'snow')
    m.poly([(8,104),(34,108),(30,142),(12,136)],24,'snow',6,.8);m.poly([(122,62),(144,66),(140,102),(122,92)],24,'snow',6,.8)
    m.poly([(54,88),(96,88),(98,104),(52,104)],36,'blue',4);m.cap(75,60,7,75,70,8,10,10,'skin');m.ell(75,42,17,19,14,'skin')
    m.ell(75,28,22,16,12,'dark');m.cap(57,34,6,54,70,5,24,22,'dark');m.cap(93,34,6,96,70,5,24,22,'dark');m.poly([(58,30),(75,24),(92,30),(86,36),(75,33),(64,36)],36,'dark',3)
    for a in (-46,-23,0,23,46):
        r=math.radians(a-90);x,y=75+20*math.cos(r),26+18*math.sin(r);m.poly([(x-4,y+3),(x+13*math.cos(r),y+17*math.sin(r)),(x+4,y+3)],40,'crys',3,1.5)
    m.dot(63,42,9,3,K);m.dot(79,42,9,3,K);m.dot(66,42,4,3,RD);m.dot(81,42,4,3,RD);m.dot(72,53,7,2,'#c43a48');m.dot(16,124,3,3,W);m.dot(133,80,3,3,W)
def spider(m):
    for (a,b,c) in (((60,92),(30,46),(8,104)),((62,96),(24,72),(2,134)),((66,102),(34,104),(22,152)),((74,104),(56,118),(52,154)),((92,92),(122,42),(146,100)),((92,96),(130,70),(149,136)),((88,102),(118,104),(130,152)),((80,104),(98,118),(100,154))):
        z=6 if c[1]>140 else -4;m.chain([(*a,7,z),(*b,6.5,z+6),(*c,1.6,z+2)],'violet');m.ell(b[0],b[1],8,8,z+8,'violet')
    m.ell(82,58,40,36,-2,'violet');m.ell(72,92,24,21,20,'violet');m.ell(62,104,15,13,34,'violet')
    for x,y,h in ((60,36,26),(76,28,32),(94,30,28),(108,44,20)):m.poly([(x-7,y+8),(x+(x-82)*.3,y-h),(x+7,y+8)],38,'crys',4,1.5)
    m.poly([(76,54),(90,54),(84,64),(92,76),(74,76),(82,64)],42,'red',4)
    m.cap(54,112,5,48,126,1.5,44,44,'ice');m.cap(68,113,5,68,128,1.5,44,44,'ice')
    for x,y,w in ((52,98,5),(62,97,6),(50,105,3),(58,106,3),(66,106,3),(72,99,3)):m.dot(x-1,y-1,w+2,w+1,K);m.dot(x,y,w,max(3,w-1),RD)
def giant(m):
    X=lambda x:x-210
    m.ell(75,98,44,46,0,'rock');m.ell(75,74,52,30,4,'rock');m.ell(26,82,19,20,6,'rock');m.ell(124,82,19,20,6,'rock');m.ell(18,110,13,23,8,'rock');m.ell(132,110,13,23,8,'rock')
    m.ell(16,136,16,16,14,'rock');m.ell(134,138,15,16,14,'rock');m.ell(52,142,17,20,2,'rock');m.ell(99,142,17,20,2,'rock')
    m.ell(73,46,24,22,20,'rock');m.ell(73,56,20,13,26,'rock');m.ell(58,40,12,5,30,'rock');m.ell(88,40,12,5,30,'rock')
    for x,h,t in ((54,17,-6),(63,24,-3),(74,29,0),(85,23,3),(94,14,6)):m.poly([(x-5,32),(x+t,32-h),(x+5,32)],44,'crys',4,1.6)
    eyes(m,61,46,21,6,4,W,3);m.dot(63,58,24,5,K);[m.dot(x,58,3,3,'#b9e6dc') for x in (65,71,77,83)]
def witch(m):
    m.chain([(75,46,20,-8),(50,80,14,-10),(40,112,6,-10)],'violet');m.chain([(75,46,20,-8),(102,80,14,-10),(112,112,6,-10)],'violet')
    m.cap(75,76,16,75,126,32,0,0,'dark');m.poly([(44,120),(106,120),(120,154),(98,148),(76,156),(52,148),(30,154)],8,'dark',10,.8,(3,14,1,.1))
    m.poly([(68,84),(82,84),(88,150),(62,150)],36,'violet',5,.7);m.ell(75,52,16,17,14,'skin')
    m.cap(60,80,11,30,92,9,14,24,'dark');m.cap(90,80,11,116,98,9,14,24,'dark')
    m.cap(26,44,3,32,152,3,30,30,'wood');m.ell(29,92,7,6,34,'skin');m.ell(118,99,7,6,34,'skin')
    m.poly([(24,46),(12,30),(24,4),(38,28)],40,'crys',7,1.5);m.poly([(20,40),(26,14),(32,40)],50,'crys',4,1.2)
    m.ell(75,38,42,9,30,'violet');m.poly([(50,38),(66,14),(90,4),(110,14),(94,18),(100,38)],34,'violet',10,1.0);m.poly([(52,30),(98,30),(100,38),(50,38)],46,'gold',3)
    for x,y,s in ((128,62,9),(138,86,7),(122,80,6)):m.poly([(x-s*.6,y),(x,y-s*1.5),(x+s*.6,y),(x,y+s*1.2)],40,'crys',4,1.5)
    m.dot(64,51,9,4,K);m.dot(79,51,9,4,K);m.dot(66,52,5,2,CY);m.dot(81,52,5,2,CY);m.dot(70,61,10,2,'#8a2f5a')
def eagle(m):
    for s in (-1,1):
        f=lambda x:75+s*x
        for i,(ex,ey) in enumerate(((75,30),(75,50),(74,70),(68,88),(58,104),(46,116),(34,122))):
            bx=58-i*6;by=44+i*5;m.poly([(f(bx-6),by),(f(bx+4),by-6),(f(ex+2),ey-3),(f(ex-6),ey+8)],-8-i*.8,'blue' if i%2 else 'fur',4,1.0)
        for i in range(5):bx=54-i*9;m.poly([(f(bx-7),36+i*6),(f(bx+7),32+i*6),(f(bx+10),56+i*6),(f(bx-2),64+i*6)],2,'fur',4,1.0)
        m.chain([(f(14),70,10,2),(f(40),40,7,6),(f(66),24,4,4)],'fur')
        m.chain([(f(8),66,12,10),(f(13),46,9,14),(f(18),30,8,18)],'snow');m.ell(f(23),26,12,11,24,'snow')
        m.poly([(f(30),22),(f(48),30),(f(42),36),(f(30),33)],36,'gold',4,1.2)
        for q in (0,1,2):m.poly([(f(12+q*4),18),(f(6+q*5),6-q),(f(18+q*4),16)],30,'crys',3,1.5)
        m.cap(f(14),112,9,f(18),134,5,4,8,'fur');[m.cap(f(18),136,4,f(18+d),150,2,10,12,'gold') for d in (-10,0,10)]
    m.ell(75,86,28,34,8,'snow');[m.poly([(75+i*10-7,y),(75+i*10,y+9),(75+i*10+7,y)],36,'fur',3,.8) for y in (76,86,96) for i in (-1,0,1)]
    for i in (-2,-1,0,1,2):m.cap(75+i*5,112,6,75+i*13,146,4,-4,-6,'blue')
    m.dot(48,23,6,4,K);m.dot(49,24,4,2,RD);m.dot(97,23,6,4,K);m.dot(98,24,4,2,RD)
def dragon(m):
    m.poly([(92,70),(110,8),(118,34),(132,14),(134,44),(149,36),(142,72),(118,92)],-14,'blue',9,1.0,(5,17,1,.35));m.poly([(78,68),(74,14),(62,34),(52,20),(52,46),(44,52),(60,80)],-18,'blue',9,1.0,(5,15,1,-.3))
    m.chain([(110,118,20,0),(134,132,13,0),(146,148,7,2),(126,154,4,6),(108,153,2,8)],'ice');m.ell(94,106,34,38,2,'ice');m.ell(84,110,22,34,16,'snow')
    m.chain([(88,84,21,8),(78,62,17,12),(66,44,15,16),(50,34,14,22)],'ice');m.ell(44,32,18,14,26,'ice');m.cap(38,34,11,14,42,8,34,36,'ice');m.cap(36,46,8,18,54,5,26,26,'ice')
    m.chain([(52,22,5,38),(70,12,3.5,36),(82,14,1,34)],'gold');m.chain([(44,20,5,40),(56,6,3.5,38),(68,2,1,36)],'gold')
    for x,y in ((66,28),(80,44),(90,60),(102,74)):m.poly([(x-5,y+6),(x+9,y-10),(x+7,y+8)],30,'crys',4,1.5)
    m.chain([(76,96,10,26),(54,108,8,32),(40,102,6,36)],'ice');[m.cap(40,102,3,40-d,102+e,1,40,42,'snow') for d,e in ((11,-3),(12,4),(8,10))]
    m.chain([(100,130,16,12),(84,144,11,20),(70,151,8,24)],'ice');[m.cap(68,150,3.5,58,150+e,1.5,30,32,'snow') for e in (-3,3)]
    for y in range(86,140,9):m.dot(70+abs(112-y)*.15,y,24-abs(112-y)*.2,1,'#74b8b5')
    m.dot(33,28,9,5,K);m.dot(35,29,5,3,GD);m.dot(10,38,3,2,K);[m.dot(x,48,2,4,W) for x in (16,21,26,31)]
def king(m):
    m.poly([(36,60),(114,60),(144,154),(118,148),(96,156),(54,156),(30,148),(6,154)],-20,'red',12,1.0,(5,16,1,.12))
    m.cap(75,78,30,75,116,30,0,0,'dark');m.ell(75,76,40,22,8,'dark');m.ell(32,72,20,17,16,'ice');m.ell(118,72,20,17,16,'ice')
    for s in (-1,1):
        for i in (0,1,2):x=75+s*(34+i*10);m.poly([(x-5,64+i*3),(x+s*6,40+i*8),(x+5,64+i*3)],34,'crys',4,1.6)
    m.poly([(46,112),(104,112),(112,150),(92,146),(75,154),(58,146),(38,150)],14,'dark',8,.8,(3,12,1,0));m.poly([(50,104),(100,104),(100,113),(50,113)],40,'gold',4)
    m.cap(28,84,11,38,108,9,16,26,'dark');m.cap(122,84,11,128,112,9,16,24,'dark');m.ell(41,110,9,8,40,'ice');m.ell(129,118,9,9,32,'ice')
    m.poly([(37,108),(45,108),(47,148),(41,157),(35,148)],36,'crys',4,1.6);m.poly([(24,100),(58,100),(58,106),(24,106)],46,'gold',3);m.cap(41,86,3.5,41,100,3.5,44,44,'wood');m.ell(41,82,5,5,46,'red')
    m.ell(75,50,19,21,22,'skin');m.poly([(58,54),(92,54),(88,82),(80,78),(75,94),(70,78),(62,82)],40,'fur',7,1.0,(3,7,1,0))
    m.poly([(54,40),(50,12),(62,26),(66,6),(75,22),(84,6),(88,26),(100,12),(96,40)],44,'gold',5,1.3);[m.ell(x,34,3,3,50,'red') for x in (62,75,88)]
    m.dot(62,46,10,7,K);m.dot(78,46,10,7,K);m.dot(65,48,5,3,RD);m.dot(80,48,5,3,RD);m.dot(73,54,4,4,K)
def fairy(m):
    for s in (-1,1):
        f=lambda x:75+s*x
        m.poly([(f(6),74),(f(26),24),(f(52),4),(f(70),22),(f(60),58),(f(30),82)],-14,'crys',12,1.1,(6,19,1,.5*s));m.poly([(f(6),82),(f(44),84),(f(64),108),(f(46),138),(f(22),116)],-18,'violet',10,1.1,(5,17,.6,.8*s))
        m.poly([(f(20),66),(f(40),24),(f(54),18),(f(48),50),(f(30),70)],-2,'snow',7,1.0)
    m.cap(75,72,11,75,92,8,8,10,'snow');m.poly([(66,88),(84,88),(102,122),(90,118),(82,128),(75,120),(66,128),(60,118),(48,122)],14,'blue',8,1.0,(3,11,1,0))
    m.cap(71,120,5,68,150,3,6,6,'skin');m.cap(80,120,5,84,146,3,4,4,'skin');m.chain([(66,74,5,16),(50,86,4,22),(40,74,3.5,26)],'skin');m.chain([(84,74,5,16),(100,84,4,22),(108,98,3.5,26)],'skin')
    m.poly([(38,72),(26,58),(38,34),(50,58)],36,'crys',7,1.5);m.ell(75,50,17,17,20,'skin');m.ell(75,42,20,15,20,'green');m.cap(57,46,6,56,68,4,28,26,'green');m.cap(93,46,6,94,68,4,28,26,'green');m.ell(75,30,8,6,30,'gold')
    m.dot(63,49,7,7,K);m.dot(80,49,7,7,K);m.dot(64,50,3,3,CY);m.dot(81,50,3,3,CY);m.dot(72,60,7,2,'#c43a68')
def oni(m):
    m.ell(75,96,34,34,0,'red');m.ell(75,74,42,24,6,'red');m.ell(75,112,24,16,18,'red')
    m.chain([(38,72,16,10),(24,96,13,16),(30,120,12,24)],'red');m.chain([(112,72,16,10),(128,54,13,14),(120,30,11,18)],'red')
    m.poly([(110,30),(106,-6),(122,-10),(140,-4),(134,32)],10,'crys',9,1.5);[m.poly([(x,y),(x+d,y-4),(x+1,y+8)],34,'crys',3,1.5) for x,y,d in ((108,8,-8),(134,8,9),(110,20,-8),(133,20,9))]
    m.cap(60,122,16,54,146,12,4,8,'red');m.cap(92,122,16,98,146,12,4,8,'red');m.ell(48,152,13,6,16,'red');m.ell(103,152,13,6,16,'red')
    m.poly([(44,112),(106,112),(104,134),(92,126),(84,140),(74,128),(62,140),(56,126),(46,134)],32,'gold',5,1.0,(3,9,1,.3))
    m.ell(73,48,25,23,22,'red');m.ell(73,60,20,12,28,'red');m.ell(75,30,26,13,18,'fur');m.cap(52,36,8,46,58,5,20,16,'fur');m.cap(96,36,8,102,58,5,20,16,'fur')
    m.chain([(56,30,6,36),(48,14,4,38),(52,2,1,38)],'gold');m.chain([(90,30,6,36),(98,14,4,38),(94,2,1,38)],'gold')
    m.ell(61,43,9,4,38,'fur',18);m.ell(86,43,9,4,38,'fur',-18);m.dot(56,47,10,5,K);m.dot(81,47,10,5,K);m.dot(59,48,5,3,GD);m.dot(83,48,5,3,GD)
    m.dot(60,63,27,6,K);m.dot(62,58,4,8,W);m.dot(81,58,4,8,W);[m.dot(x,66,3,2,W) for x in (68,73,78)]
def ghost(m):
    m.cap(75,46,27,75,112,38,0,0,'fur');m.poly([(38,104),(112,104),(126,156),(112,142),(102,160),(90,144),(78,158),(66,144),(52,160),(42,143),(24,157)],4,'fur',9,1.0,(6,15,1,.15))
    m.chain([(52,72,14,16),(28,84,13,22),(10,74,9,28)],'fur');m.chain([(98,72,14,16),(122,88,13,22),(140,82,9,28)],'fur')
    m.poly([(2,70),(22,68),(24,104),(14,96),(6,106)],26,'fur',5);m.poly([(128,78),(148,78),(144,114),(136,104),(126,110)],26,'fur',5)
    m.poly([(46,40),(58,14),(80,6),(100,22),(106,46),(98,74),(75,84),(54,72)],20,'fur',12,1.0);m.ell(74,50,20,24,34,'dark');s=m
    m.dot(58,34,33,34,K);m.dot(62,30,24,4,K);m.dot(62,68,24,4,K)
    m.dot(62,46,8,6,CY);m.dot(79,46,8,6,CY);m.dot(64,47,4,3,W);m.dot(81,47,4,3,W);[m.dot(x,60,3,4,'#3a7f86') for x in (65,71,77,83)]
    for x,y in ((66,96),(80,108),(60,120),(92,122)):m.dot(x,y,3,2,W)
def knight(m):
    m.poly([(92,62),(130,58),(146,140),(128,132),(116,150),(98,140)],-20,'blue',9,1.0,(5,14,1,.2))
    m.ell(78,92,28,32,0,'ice');m.ell(78,78,34,20,8,'ice');m.ell(46,72,16,14,18,'ice');m.ell(112,72,16,14,18,'ice')
    m.chain([(66,118,13,6),(62,138,10,8),(60,150,10,12)],'ice');m.chain([(94,118,13,2),(100,138,10,4),(104,150,10,8)],'ice');m.ell(54,153,13,6,22,'ice');m.ell(108,153,13,6,16,'ice')
    m.poly([(56,108),(100,108),(98,124),(78,120),(60,126)],26,'blue',5);m.poly([(56,104),(100,104),(100,111),(56,111)],34,'gold',3)
    m.cap(114,78,10,124,98,8,14,20,'ice');m.cap(127,6,2.6,122,156,2.6,30,30,'wood');m.poly([(127,-6),(118,22),(127,36),(136,22)],36,'crys',6,1.6);m.poly([(112,30),(142,30),(134,37),(120,37)],40,'gold',3);m.ell(125,100,8,8,36,'crys')
    m.poly([(14,74),(36,66),(58,74),(56,112),(36,136),(16,112)],36,'blue',7,1.3);m.poly([(36,78),(40,92),(52,96),(41,102),(36,118),(31,102),(20,96),(32,92)],52,'gold',4,1.2)
    m.ell(76,48,20,21,22,'ice');m.poly([(58,44),(94,44),(92,56),(78,60),(60,56)],44,'dark',3);m.poly([(73,24),(80,24),(80,70),(73,70)],48,'gold',3)
    m.chain([(78,28,6,30),(96,12,8,26),(114,22,6,20),(120,36,2,18)],'red');m.dot(61,48,12,4,K);m.dot(81,48,11,4,K);m.dot(65,48,6,3,CY);m.dot(83,48,6,3,CY)
def bat(m):
    for s in (-1,1):
        f=lambda x:75+s*x
        m.poly([(f(8),80),(f(34),44),(f(72),40),(f(62),70),(f(64),92),(f(46),84),(f(36),104),(f(24),92)],-6,'violet',9,1.1,(5,15,1,.3*s));m.poly([(f(6),58),(f(20),30),(f(22),62)],26,'violet',5)
    m.ell(75,84,24,28,6,'violet');m.ell(75,72,24,20,14,'violet');eyes(m,61,68,18,8,6,RD,2);m.dot(65,84,20,4,K);m.dot(67,84,4,8,W);m.dot(79,84,4,8,W);m.cap(66,108,4,64,120,2,8,8,'dark');m.cap(84,108,4,86,120,2,8,8,'dark')
def snowman(m):
    m.ell(75,118,40,36,0,'snow');m.ell(75,64,29,27,10,'snow');m.chain([(42,104,7,20),(22,90,5,24),(10,76,4,26)],'wood');m.chain([(108,104,7,20),(126,96,5,24),(134,80,4,26)],'wood')
    m.cap(134,20,3,134,140,3,30,30,'wood');m.poly([(134,-2),(124,24),(144,24)],34,'crys',5,1.6);m.poly([(48,44),(52,14),(75,4),(98,14),(102,44)],32,'crys',9,1.3);m.poly([(44,40),(106,40),(106,48),(44,48)],44,'gold',4)
    m.poly([(48,84),(102,84),(100,94),(50,94)],40,'red',4);m.poly([(58,90),(70,90),(66,120),(54,118)],44,'red',4);m.cap(72,68,5,48,74,1.5,42,48,'gold')
    m.dot(60,56,8,8,K);m.dot(83,56,8,8,K);m.dot(62,57,3,3,W);m.dot(85,57,3,3,W);[m.dot(75,y,5,5,K) for y in (108,124)]
def slime(m):
    m.ell(75,122,58,34,0,'ice');m.ell(75,100,40,40,10,'ice');m.ell(75,146,62,10,16,'ice');m.ell(60,84,12,8,44,'snow',-30);m.dot(54,104,11,14,K);m.dot(86,104,11,14,K);m.dot(56,106,5,5,W);m.dot(88,106,5,5,W);m.dot(66,124,20,6,K)
    m.poly([(66,128),(80,110),(92,132),(78,142)],30,'violet',5,1.0)
def lizard(m):
    m.chain([(110,116,18,0),(134,112,12,0),(146,92,8,0),(140,74,3,0)],'green');m.ell(88,112,38,24,4,'green');m.cap(60,100,18,40,84,15,10,18,'green');m.ell(34,82,20,15,22,'green');m.cap(26,86,10,8,90,6,28,30,'green')
    for x,y in ((64,122),(108,126)):m.chain([(x,y,10,16),(x-10,y+16,7,20),(x-20,y+26,5,24)],'green');m.chain([(x+14,y-4,9,-6),(x+16,y+18,6,-6),(x+8,y+26,4,-4)],'green')
    for x,y,h in ((56,84,18),(72,88,26),(88,90,30),(104,94,24),(120,100,16)):m.poly([(x-7,y+8),(x+4,y-h),(x+8,y+8)],34,'crys',4,1.6)
    m.dot(24,74,10,7,K);m.dot(27,75,4,5,GD);m.dot(4,90,18,2,K)
BOSS=dict(wolf=wolf,yuki=yuki,spider=spider,giant=giant,witch=witch,eagle=eagle,dragon=dragon,king=king,fairy=fairy,oni=oni,ghost=ghost,knight=knight)
MOB=dict(oni=oni,wolf=wolf,bat=bat,snowman=snowman,ghost=ghost,slime=slime,fairy=fairy,lizard=lizard)
def make(f,name,k,H=164):
    m=M(152,H+14,k,seed=sum(map(ord,name)));m.Y-=14
    oy=m.poly
    def poly(pts,*a,**q):return oy([(x,y+14) for x,y in pts],*a,**q)
    m.poly=poly;od=m.dot
    m.dot=lambda x,y,w,h,c:od(x,y+14,w,h,c)
    f(m);return m.render(name)
if __name__=='__main__':
    want=sys.argv[1:]
    for n,f in BOSS.items():
        if not want or n in want:make(f,'b_'+n,1.0)
    for n,f in MOB.items():
        if not want or n in want:make(f,'m_'+n,.42)
    S=Image.new('RGB',(6*320,3*340+0),(12,38,50))
    for i,n in enumerate(BOSS):
        im=Image.open(f'out/b_{n}.png');im=im.resize((im.width*2,im.height*2),0);S.paste(im,(i%6*320+(310-im.width)//2,i//6*340+335-im.height),im)
    for i,n in enumerate(MOB):
        im=Image.open(f'out/m_{n}.png');im=im.resize((im.width*3,im.height*3),0);S.paste(im,(i*240+(230-im.width)//2,2*340+320-im.height),im)
    S.save('sheet.png')
