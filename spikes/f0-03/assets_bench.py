import os,io,time,math
os.environ["SDL_VIDEODRIVER"]="dummy"
import numpy as np,pygame as pg
from PIL import Image
pg.init();W,H=1920,1080;scr=pg.display.set_mode((W,H));MW,MH=2880,1920;rng=np.random.default_rng(1)
def prop(r,seed):
    s=pg.Surface((2*r,2*r),pg.SRCALPHA);R=np.random.default_rng(seed)
    for k in range(30):
        t=k/30;pg.draw.circle(s,(int(60+90*t),int(80+110*t),int(50+60*t),255),(r+R.normal(0,r*.25),r+R.normal(0,r*.25)),int(r*(.6-.4*t)))
    return s.convert_alpha()
lib=[prop(int(rng.integers(48,130)),i) for i in range(24)]
ground=pg.surfarray.make_surface((rng.random((MW//8,MH//8,3))*40+np.array([90,110,70])).astype(np.uint8));ground=pg.transform.smoothscale(ground,(MW,MH)).convert()
def med(f,n=80):
    f(0);t=[]
    for i in range(n):
        a=time.perf_counter();f(i);t.append((time.perf_counter()-a)*1e3)
    return np.percentile(t,50),np.percentile(t,95)
print("so imagem unica: %.2f / %.2f ms"%med(lambda i:scr.blit(ground,(0,0),(i*4,i*3,W,H))))
for n in(100,400,1500):
    P=[(lib[i%24],int(rng.integers(0,MW)),int(rng.integers(0,MH))) for i in range(n)]
    def live(i):
        ox,oy=i*4,i*3;scr.blit(ground,(0,0),(ox,oy,W,H))
        scr.fblits([(s,(x-ox,y-oy)) for s,x,y in P if x-ox<W and y-oy<H and x-ox>-260 and y-oy>-260])
    t=time.perf_counter();b=ground.copy();b.fblits([(s,(x,y)) for s,x,y in P]);bk=(time.perf_counter()-t)*1e3
    print(n,"assets soltos a cada quadro: %.1f / %.1f ms"%med(live),"| fundidos: %.2f / %.2f ms"%med(lambda i:scr.blit(b,(0,0),(i*4,i*3,W,H))),"| fundir uma vez: %.0f ms"%bk)
# pinceis: 4 texturas com mascaras
tex=[pg.surfarray.make_surface((rng.random((512,512,3))*50+np.array(c)).astype(np.uint8)).convert() for c in((90,110,70),(150,120,80),(70,110,120),(110,110,110))]
brush=pg.Surface((256,256),pg.SRCALPHA)
yy,xx=np.mgrid[0:256,0:256];a=pg.surfarray.pixels_alpha(brush);d=np.hypot(xx-128,yy-128)/128;a[:]=(np.clip(1-d,0,1)**.8*255).astype(np.uint8);del a
def stroke(n):
    x,y=200+n*9,400;t=tex[1];p=pg.Surface((256,256),pg.SRCALPHA)
    for ax in range(-(x%512),256,512):
        for ay in range(-(y%512),256,512):p.blit(t,(ax,ay))
    p.blit(brush,(0,0),special_flags=pg.BLEND_RGBA_MULT);ground.blit(p,(x-128,y-128))
print("carimbo de pincel 256px: %.2f / %.2f ms"%med(stroke,60))
m=[np.array(Image.fromarray((rng.random((60,90))*255).astype(np.uint8)).resize((720,480),Image.BICUBIC)) for _ in range(3)]
bf=io.BytesIO();Image.merge("RGB",[Image.fromarray(q) for q in m]).save(bf,"PNG");print("mascaras de pincel do andar (720x480, 3 texturas): %.0f kB"%(len(bf.getvalue())/1e3))
# animados
fr=[]
for k in range(12):
    s=Image.new("RGBA",(128,128));px=np.array(s);d=np.hypot(*(np.mgrid[0:128,0:128]-64));v=np.clip(1-d/(50+8*math.sin(k/12*6.28)),0,1);px[...,0]=255;px[...,1]=(v*200).astype(np.uint8);px[...,2]=40;px[...,3]=(v*255).astype(np.uint8);fr.append(Image.fromarray(px))
fr[0].save("f.gif",save_all=True,append_images=fr[1:],duration=80,loop=0,disposal=2);fr[0].save("f.webp",save_all=True,append_images=fr[1:],duration=80,loop=0,quality=85)
for f in("f.gif","f.webp"):
    try:
        r=pg.image.load_animation(f);al=pg.surfarray.array_alpha(r[0][0].convert_alpha());print(f,"quadros",len(r),"duracao",r[0][1],"niveis de transparencia",len(np.unique(al)),"kB %.0f"%(os.path.getsize(f)/1e3))
    except Exception as e:print(f,type(e).__name__,e)
A=[s.convert_alpha() for s,_ in pg.image.load_animation("f.webp")]
for n in(20,60):print(n,"animados na tela: %.2f / %.2f ms"%med(lambda i:scr.fblits([(A[(i//5+j)%12],((j*173)%1800,(j*97)%950)) for j in range(n)])),"| RAM por tipo de asset: %.1f MB"%(12*128*128*4/1e6))
