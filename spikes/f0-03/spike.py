"""Experimento descartável: andares sobrepostos, visão, névoa e tokens em pygame-ce."""
import os, sys, time, math
if not os.environ.get("SPIKE_REAL_WINDOW"):os.environ["SDL_VIDEODRIVER"]="dummy"
os.environ["SDL_AUDIODRIVER"]="dummy"
import numpy as np, pygame as pg
pg.init(); W,H=1920,1080; win=pg.display.set_mode((W,H),pg.HIDDEN if os.environ.get("SPIKE_REAL_WINDOW") else 0); PX=48; MW,MH=2880,1920
rng=np.random.default_rng(4)
def noise(w,h,cells,oct=4):
    out=np.zeros((w,h),np.float32);a=1;t=0
    for o in range(oct):
        c=cells*2**o; g=rng.random((c+1,max(2,int(c*h/w)+1)))
        s=pg.surfarray.make_surface((np.repeat(g[:,:,None],3,2)*255).astype(np.uint8))
        out+=a*pg.surfarray.array3d(pg.transform.smoothscale(s,(w,h)))[:,:,0]/255;t+=a;a*=.55
    return out/t
N1=noise(MW,MH,10);N2=noise(MW,MH,60,3)
def paint(c1,c2,k=1.6):
    n=np.clip((N1-.5)*k+.5+(N2-.5)*.7,0,1)[:,:,None]
    return (np.array(c1)*(1-n)+np.array(c2)*n).astype(np.uint8)
def surf(a): return pg.surfarray.make_surface(a)
def wob(pts,amp=14,step=24,closed=True,seed=1):
    r=np.random.default_rng(seed);o=[];m=len(pts)
    for i in range(m if closed else m-1):
        a=np.array(pts[i],float);b=np.array(pts[(i+1)%m],float);n=max(1,int(np.hypot(*(b-a))/step))
        for j in range(n):o.append(tuple(a+(b-a)*j/n+r.normal(0,amp/2,2)))
    if not closed:o.append(pts[-1])
    return o
def tree(s,x,y,r,seed,base=(58,84,52)):
    R=np.random.default_rng(seed);sh=pg.Surface((r*4,r*4),pg.SRCALPHA)
    pg.draw.circle(sh,(15,12,8,90),(int(r*2+r*.3),int(r*2+r*.35)),int(r*1.05));s.blit(sh,(x-2*r,y-2*r))
    for k in range(46):
        t=k/46;a=R.random()*6.28;d=r*(1-t)*.85*R.random()**.5;q=int(r*(.5-.28*t)*(0.7+.6*R.random()))
        c=[min(255,int(v*(0.62+.85*t)+R.integers(-6,7))) for v in base]
        pg.draw.circle(s,c,(int(x+math.cos(a)*d-r*.16*t),int(y+math.sin(a)*d-r*.2*t)),max(3,q))
def planks(s,rect,c=(126,90,58),vert=True,seed=0):
    R=np.random.default_rng(seed);x,y,w,h=rect;pos=0;L=w if vert else h
    while pos<L:
        q=min(L-pos,int(R.integers(15,23)));k=R.uniform(.82,1.12);col=[min(255,int(v*k)) for v in c]
        r=(x+pos,y,q-2,h) if vert else (x,y+pos,w,q-2)
        pg.draw.rect(s,[int(v*.5) for v in c],(r[0],r[1],r[2]+2,r[3]+(0 if vert else 2)));pg.draw.rect(s,col,r);pos+=q
def stone(s,a,b,t=20,c=(112,106,98)):
    R=np.random.default_rng(int(a[0]+b[1]));a=np.array(a,float);b=np.array(b,float);n=max(1,int(np.hypot(*(b-a))/17))
    pg.draw.line(s,(38,30,24),a,b,t+8)
    for i in range(n+1):
        p=a+(b-a)*i/n+R.normal(0,1.5,2);k=R.uniform(.8,1.18);pg.draw.circle(s,[int(v*k) for v in c],p,int(t*.55));pg.draw.circle(s,[min(255,int(v*k*1.18)) for v in c],p-3,int(t*.3))
RAV=wob([(1130,0),(1230,420),(1060,820),(1150,1250),(1010,1920),(1560,1920),(1640,1400),(1500,960),(1690,500),(1600,0)],16)
# --- andares
f0=surf(paint((62,54,46),(104,90,72)));riv=wob([(1370,-20),(1430,420),(1290,860),(1390,1330),(1270,1940)],10,closed=False,seed=3)
for w,c in((190,(52,66,66)),(160,(58,92,102)),(110,(74,116,124)),(40,(106,148,150))):
    pg.draw.lines(f0,c,False,riv,w); [pg.draw.circle(f0,c,p,w//2) for p in riv]
R=np.random.default_rng(8)
for i in range(260):
    x=R.integers(1020,1680);y=R.integers(0,MH);r=int(R.integers(5,20));k=R.uniform(.8,1.25);pg.draw.circle(f0,(34,28,24),(x+3,y+4),r+2);pg.draw.circle(f0,[int(v*k) for v in(112,102,90)],(x,y),r)
for i,(x,y) in enumerate([(1120,300),(1580,700),(1120,1120),(1560,1500),(1100,1700)]):tree(f0,x,y,46,i,(66,82,50))
f1a=surf(paint((76,96,56),(136,146,86)));path=wob([(0,1010),(500,960),(1080,950),(1600,960),(1980,900)],16,closed=False,seed=5)
for w,c in((104,(112,96,62)),(84,(158,130,88)),(50,(176,148,104))):pg.draw.lines(f1a,c,False,path,w);[pg.draw.circle(f1a,c,p,w//2) for p in path]
pg.draw.polygon(f1a,(70,58,44),RAV,46);pg.draw.polygon(f1a,(48,38,30),RAV,24)
HOUSE=(1980,560,560,560);planks(f1a,HOUSE,(134,100,66),False,2)
for i in range(70):
    x,y=R.integers(0,MW),R.integers(0,MH)
    if (x<960 or x>1780) and not(1900<x<2640 and 470<y<1210) and not(860<y<1080):tree(f1a,int(x),int(y),int(R.integers(34,62)),i+20)
f1=f1a.convert_alpha();hole=pg.Surface((MW,MH),pg.SRCALPHA);hole.fill((255,255,255,255));pg.draw.polygon(hole,(255,255,255,0),RAV);f1.blit(hole,(0,0),special_flags=pg.BLEND_RGBA_MULT)
planks(f1,(1030,895,600,120),(140,102,66),True,4);pg.draw.line(f1,(74,50,32),(1030,893),(1630,893),9);pg.draw.line(f1,(74,50,32),(1030,1017),(1630,1017),9)
x,y,w,h=HOUSE;hw=[((x,y),(x+w,y)),((x+w,y),(x+w,y+h)),((x+w,y+h),(x,y+h)),((x,y+h),(x,y+400)),((x,y+300),(x,y)),((x+300,y),(x+300,y+190)),((x+300,y+280),(x+300,y+h))]
for a,b in hw:stone(f1,a,b)
f2=pg.Surface((MW,MH),pg.SRCALPHA);planks(f2,(1640,600,860,260),(150,112,74),True,9);planks(f2,(2060,600,440,480),(144,106,70),True,10);pg.draw.rect(f2,(0,0,0,0),(2260,900,130,120))
for a,b in(((1640,600),(2500,600)),((1640,600),(1640,860)),((1640,860),(2060,860)),((2060,860),(2060,1080)),((2060,1080),(2500,1080)),((2500,1080),(2500,600))):pg.draw.line(f2,(70,46,30),a,b,12)
FL=[f0.convert(),f1,f2]
# --- paredes (m. para visão)
rs=RAV[::3]
walls=[[(rs[i],rs[(i+1)%len(rs)]) for i in range(len(rs))],list(hw),[]]
for q in range(14):  # troncos
    a=q/14*6.283
TR=[(820,700,20),(760,1180,20),(930,520,20),(1760,700,20),(1840,1250,20)]
for tx,ty,r in TR:
    tree(f1,tx,ty,54,int(tx));c=[(tx+math.cos(i/10*6.283)*r,ty+math.sin(i/10*6.283)*r) for i in range(10)];walls[1]+=[(c[i],c[(i+1)%10]) for i in range(10)]
def vis(o,rng_,segs):
    """Porte do computeVisibilityPolygon do DiceTag, com numpy."""
    an=np.linspace(-math.pi,math.pi,96,endpoint=False)
    if len(segs)==0:return np.stack([o[0]+np.cos(an)*rng_,o[1]+np.sin(an)*rng_],1)
    S=np.asarray(segs,np.float64);A=S[:,0]-o;D=S[:,1]-S[:,0]
    t=np.clip(-(A*D).sum(1)/np.maximum((D*D).sum(1),1e-9),0,1);near=np.hypot(*(A+D*t[:,None]).T)<rng_;A=A[near];D=D[near]
    if len(A)==0:return np.stack([o[0]+np.cos(an)*rng_,o[1]+np.sin(an)*rng_],1)
    P=np.concatenate([A,A+D]);v=np.arctan2(P[:,1],P[:,0]);an=np.sort(np.concatenate([an,v-1e-4,v,v+1e-4]))
    dx=np.cos(an)[:,None];dy=np.sin(an)[:,None];den=dx*D[:,1]-dy*D[:,0];den=np.where(abs(den)<1e-12,np.nan,den)
    with np.errstate(invalid='ignore'):
        t=(A[:,0]*D[:,1]-A[:,1]*D[:,0])/den;u=(A[:,0]*dy-A[:,1]*dx)/den
        t=np.where((t>=0)&(u>=0)&(u<=1),t,np.inf)
    d=np.minimum(np.nanmin(t,1),rng_);return np.stack([o[0]+np.cos(an)*d,o[1]+np.sin(an)*d],1)
def vis_py(o,R,segs):
    an=[-math.pi+i/96*6.283 for i in range(96)]
    for a,b in segs:
        for p in(a,b):
            q=math.atan2(p[1]-o[1],p[0]-o[0]);an+=[q-1e-4,q,q+1e-4]
    out=[]
    for a in sorted(an):
        dx,dy=math.cos(a),math.sin(a);d=R
        for (ax,ay),(bx,by) in segs:
            sx,sy=bx-ax,by-ay;den=dx*sy-dy*sx
            if abs(den)<1e-12:continue
            qx,qy=ax-o[0],ay-o[1];t=(qx*sy-qy*sx)/den;u=(qx*dy-qy*dx)/den
            if t>=0 and 0<=u<=1 and t<d:d=t
        out.append((o[0]+dx*d,o[1]+dy*d))
    return out
PAR=.07;EYE=.35;Q=4  # névoa a 1/4
sc={d:1-PAR*d for d in(-1,0,1,2)}
def prep(s,k,dark):
    r=pg.transform.smoothscale(s,(int(MW*k),int(MH*k)))
    if dark<1:r.fill([int(255*dark*c) for c in(.92,.97,1.06/1.06)]+[255],special_flags=pg.BLEND_RGBA_MULT)
    return r
CACHE={}
def layer(i,d):
    if(i,d) not in CACHE:
        s=prep(FL[i],sc[d],{0:1,1:.68,2:.5,-1:1}[d]);CACHE[i,d]=s.convert() if i==0 else s.premul_alpha()
        if d==-1:CACHE[i,d].fill((85,85,85,85),special_flags=pg.BLEND_RGBA_MULT)
    return CACHE[i,d]
ALPHA=[None]+[pg.transform.smoothscale(f,(MW//Q,MH//Q)) for f in FL[1:]]
OPEN=[None]
for a in ALPHA[1:]:
    m=255-pg.surfarray.array_alpha(a);OPEN.append(surf(np.repeat(m[:,:,None],3,2)))
F=lambda n,s:pg.font.SysFont(n,s)
FT=F("dejavuserif",19);FS=F("dejavusans",14);FI=F("dejavuserif",34)
GOLD=(217,178,95);COURO=(31,20,13)
def token(scr,x,y,r,col,ch,k=1,enemy=False,sel=False,hp=None):
    r=int(r*k);sh=pg.Surface((r*4,r*4),pg.SRCALPHA);pg.draw.circle(sh,(0,0,0,110),(2*r+4,2*r+7),r+3);scr.blit(sh,(x-2*r,y-2*r))
    pg.draw.circle(scr,(163,58,42) if enemy else (235,225,205),(x,y),r+3);pg.draw.circle(scr,[int(c*k**3) for c in col],(x,y),r)
    pg.draw.circle(scr,[min(255,int(c*1.25*k**3)) for c in col],(x-r*.2,y-r*.25),int(r*.62))
    t=pg.transform.rotozoom(FI.render(ch,True,(250,244,230)),0,k);scr.blit(t,t.get_rect(center=(x,y)))
    if sel:pg.draw.circle(scr,GOLD,(x,y),r+8,3)
    if hp is not None:pg.draw.rect(scr,(0,0,0),(x-r,y-r-15,2*r,7),border_radius=3);pg.draw.rect(scr,(224,122,95),(x-r,y-r-15,int(2*r*hp),7),border_radius=3)
TIMES={}
def T(n,t0):TIMES.setdefault(n,[]).append((time.perf_counter()-t0)*1000)
def proj(p,d,cam,k=None):
    s=sc[d];return (p[0]-cam[0])*s+W/2,(p[1]-cam[1])*s+H/2
def fogpass(scr,bright,amb=40):
    """bright: superfície 1/Q em tons de cinza (255 = visível). Multiplica a tela."""
    b=pg.transform.box_blur(bright,2);b.fill((amb,amb*.9,amb*.85),special_flags=pg.BLEND_RGB_MAX)
    scr.blit(pg.transform.smoothscale(b,(W,H)),(0,0),special_flags=pg.BLEND_RGB_MULT)
def mask(poly,d,cam):
    m=pg.Surface((W//Q,H//Q));pts=[((x-cam[0])*sc[d]/Q+W/2/Q,(y-cam[1])*sc[d]/Q+H/2/Q) for x,y in poly];pg.draw.polygon(m,(255,255,255),pts);return m
def frame(scr,focus,hero,tokens,cam,R=15*PX):
    cam=(min(max(cam[0],W/2),MW-W/2),min(max(cam[1],H/2),MH-H/2));scr.fill(COURO)
    t=time.perf_counter();own=vis(hero,R,walls[focus]);low={d:vis(hero,R*1.2,walls[focus-d]) for d in range(1,focus+1)};T("visao",t)
    for d in range(focus,0,-1):
        i=focus-d;t=time.perf_counter();s=layer(i,d);x0=cam[0]*sc[d]-W/2;y0=cam[1]*sc[d]-H/2
        scr.blit(s,(0,0),(x0,y0,W,H)) if i==0 else scr.blit(s,(0,0),(x0,y0,W,H),special_flags=pg.BLEND_PREMULTIPLIED)
        T("andares",t)
        for tk in tokens:
            if tk["f"]==i:
                x,y=proj(tk["p"],d,cam)
                if seen(hero,focus,tk["p"],i,own,low):token(scr,x,y,tk["r"],tk["c"],tk["n"],sc[d]*.97,tk.get("e"),hp=tk.get("hp"))
        t=time.perf_counter();m=mask(low[d],d,cam)
        # abertura do andar de cima, ampliada em volta do herói (linha do olho)
        op=OPEN[i+1];k=1/EYE
        # p_abertura = herói + EYE*(p - herói)
        ow,oh=W/Q/sc[d]*EYE,H/Q/sc[d]*EYE;cx=(hero[0]+EYE*(cam[0]-hero[0]))/Q;cy=(hero[1]+EYE*(cam[1]-hero[1]))/Q
        crop=pg.Surface((int(ow),int(oh)));crop.blit(op,(0,0),(cx-ow/2,cy-oh/2,ow,oh))
        m.blit(pg.transform.smoothscale(crop,m.get_size()),(0,0),special_flags=pg.BLEND_RGB_MULT);fogpass(scr,m,70);T("nevoa",t)
    t=time.perf_counter();s=layer(focus,0);fl=0 if focus==0 else pg.BLEND_PREMULTIPLIED
    scr.blit(s,(0,0),(cam[0]-W/2,cam[1]-H/2,W,H),special_flags=fl);T("andares",t)
    if focus<2:
        t=time.perf_counter();s=layer(focus+1,-1);scr.blit(s,(0,0),(cam[0]*sc[-1]-W/2,cam[1]*sc[-1]-H/2,W,H),special_flags=pg.BLEND_PREMULTIPLIED);T("andares",t)
    t=time.perf_counter();fogpass(scr,mask(own,0,cam),26);T("nevoa",t)
    t=time.perf_counter()
    for tk in tokens:
        if tk["f"]==focus and (not tk.get("e") or seen(hero,focus,tk["p"],focus,own,low)):
            x,y=proj(tk["p"],0,cam);token(scr,x,y,tk["r"],tk["c"],tk["n"],1,tk.get("e"),tk.get("sel"),tk.get("hp"))
    T("tokens",t);return cam
def inside(p,poly):
    x,y=p;a=poly;b=np.roll(poly,1,0);c=(a[:,1]>y)!=(b[:,1]>y)
    with np.errstate(divide='ignore',invalid='ignore'):return bool((c&(x<(b[:,0]-a[:,0])*(y-a[:,1])/(b[:,1]-a[:,1])+a[:,0])).sum()%2)
def seen(h,fh,p,fp,own,low):
    if fp==fh:return inside(p,own)
    if fp>fh:return False
    if not inside(p,low[fh-fp]):return False
    q=(h[0]+EYE*(p[0]-h[0]),h[1]+EYE*(p[1]-h[1]));c=OPEN[fp+1].get_at((int(q[0]/Q),int(q[1]/Q)))[0];return c>128
