import platform
import spike as S; from spike import *
print("cpu",platform.processor(),platform.platform())
toks=[dict(f=1,p=(1290,950),r=34,c=(84,108,131),n="I",sel=True)]+[dict(f=i%3,p=(1100+i*30,600+i*25),r=34,c=(120,70,52),n="L",e=i%2,hp=.5) for i in range(20)]
for (w,h) in ((1920,1080),(1600,900),(1280,720)):
    S.W,S.H=w,h;win=pg.display.set_mode((1920,1080));scr=pg.Surface((w,h)).convert()
    for foc in(0,1,2):
        S.TIMES.clear();ts=[]
        for n in range(130):
            t=time.perf_counter();p=(1715-n,735+n);frame(scr,foc,p,toks,p)
            t2=time.perf_counter()
            if (w,h)!=(1920,1080):pg.transform.smoothscale(scr,(1920,1080),win)
            else:win.blit(scr,(0,0))
            pg.display.flip();S.T("janela",t2);ts.append((time.perf_counter()-t)*1000)
        ts=sorted(ts[10:]);print(w,h,"andar",foc,"mediana %.1f p95 %.1f"%(ts[60],ts[114]),{k:round(sorted(v)[len(v)//2]*len(v)/130,1) for k,v in S.TIMES.items()})
for n in(50,150,400):
    r=np.random.default_rng(1);a=r.uniform(0,2000,(n,2));seg=[(tuple(q),tuple(q+r.uniform(-60,60,2))) for q in a];o=(1000.,1000.)
    t=time.perf_counter();[vis(o,1500,seg) for _ in range(20)];t1=(time.perf_counter()-t)/20*1e3;t=time.perf_counter();vis_py(o,1500,seg);print(n,"paredes: numpy %.1f ms, python puro %.0f ms"%(t1,(time.perf_counter()-t)*1e3))
