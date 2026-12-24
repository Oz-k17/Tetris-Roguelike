# cave wall, icicles and ground as three layers; reuses the painter's helpers
import numpy as np
from PIL import Image
src=open('cave.py').read().split("yi=y.astype")[0]
rng=np.random.default_rng(4);W,H=540,250;AX,GY=350,222
from sculpt import WARM,B,hx
COLD=np.array([hx(c) for c in ['#050d14','#081822','#0c2632','#133a47','#1f5661','#3a7f86','#74b8b5','#b9e6dc','#f1fff8']])
Y,X=np.mgrid[0:H,0:W].astype(float)
def noise(sc,o=4):
    out=0;a=1;t=0
    for i in range(o):
        s=max(2,sc/2**i);g=rng.random((int(H/s)+3,int(W/s)+3));y=Y/s;x=X/s;yi=y.astype(int);xi=x.astype(int);fy=y-yi;fx=x-xi;fy=fy*fy*(3-2*fy);fx=fx*fx*(3-2*fx)
        out=out+a*((g[yi,xi]*(1-fx)+g[yi,xi+1]*fx)*(1-fy)+(g[yi+1,xi]*(1-fx)+g[yi+1,xi+1]*fx)*fy);t+=a;a*=.5
    return out/t
b=np.tile(B,(H//4+1,W//4+1))[:H,:W];di=lambda v,n:np.clip(np.floor(np.clip(v,0,1)*(n-1)+b),0,n-1).astype(int)
def save(im,name,al=None):
    p=Image.fromarray(im.astype('uint8'))
    if al is None:p.quantize(16,dither=0).save(name,optimize=True)
    else:
        q=p.quantize(15,dither=0);a=np.array(q);pal=q.getpalette()[:45];a=np.where(al,a+1,0).astype('uint8');o=Image.fromarray(a,'P');o.putpalette([0,0,0]+pal);o.save(name,transparency=0,optimize=True)
rock=noise(34);fine=noise(9,3)
glow=np.exp(-(((X-AX+10)/100)**2+((Y-78)/66)**2))
cold=.10+.52*glow+.22*(rock-.5)+.10*(fine-.5)
cr=np.abs(np.sin(Y*.16+rock*9+X*.03));cold-=.07*(cr<.12)
far=np.clip(1-(np.abs(X-AX)-90)/330,.4,1);cold*=far
save(COLD[di(cold,9)],'out/bg_wall.png')
# warm lantern light on the wall, its own layer (flickers)
LX,LY=AX-62,GY-16
wd=np.hypot(X-LX,(Y-LY)*1.25);w=np.clip(1-wd/84,0,1)**1.7*.62*(.75+.5*fine);wi=di(w*1.05-.12,7)
yy,xx=np.where(wi>0);print('warm box',xx.min(),yy.min(),xx.max(),yy.max(),'LX',LX,LY)
sl=np.s_[yy.min():yy.max()+1,xx.min():xx.max()+1];save(WARM[wi][sl],'out/bg_warm.png',(wi>0)[sl])
# icicles
c=np.zeros((H,W));m0=np.zeros((H,W),bool)
for i in range(70):
    x0=rng.uniform(-5,W+5);wd=rng.uniform(4,14);edge=min(1,abs(x0-AX)/150);l=rng.uniform(8,44)*(.45+.95*edge)
    d=np.abs(X-x0-1.5*np.sin(Y*.2+i));q=np.clip(1-Y/l,0,1)**1.25;m=(Y<l)&(d<wd*q)
    c=np.where(m,.12+.34*np.clip((X-x0)/wd+.15,0,1)*np.clip(1.1-abs(x0-AX)/300,.25,1)+.06*fine,c);m0|=m
save(COLD[di(c,9)][:64],'out/bg_ice.png',m0[:64])
# ground
gl=GY+3*np.sin(X*.045)+2*np.sin(X*.13)+3*(noise(20)-.5);gd=Y-gl;gm=gd>0
g=np.where(gd<2,.56*np.clip(1.15-np.abs(X-AX-20)/330,.35,1),.17-.0062*gd+.10*(fine-.5)*np.clip(1-gd/24,0,1))
gw=np.clip(1-np.abs(X-LX)/95,0,1);ww=np.where(gm,np.where(gd<2.2,gw*.95,gw**1.5*.5*np.clip(1-gd/26,0,1)*(.6+.8*fine)),0);wi=di(ww*1.05-.12,7)
im=np.where((wi>0)[...,None],WARM[wi],COLD[di(g,9)]);y0=int(gl.min());save(im[y0:],'out/bg_ground.png',gm[y0:]);print('ground y0',y0)
import json;json.dump([int(v) for v in np.ceil(gl[0])],open('out/gl.json','w'))
