from spike import *
I=dict(f=1,p=(1290,950),r=34,c=(84,108,131),n="I",sel=True);K=dict(f=1,p=(985,985),r=34,c=(128,98,140),n="K")
EN=[dict(f=0,p=(1230,1330),r=34,c=(120,70,52),n="L",e=True,hp=.7),dict(f=0,p=(1180,780),r=34,c=(120,70,52),n="L",e=True,hp=1),dict(f=1,p=(1800,960),r=34,c=(96,74,58),n="S",e=True,hp=.5),dict(f=1,p=(2150,900),r=34,c=(96,74,58),n="S",e=True,hp=1)]
for name,foc,hero,toks in(("a",1,I["p"],[I,K]+EN),("b",0,(1380,1150),[dict(I,f=0,p=(1380,1150)),dict(K,f=0,p=(1290,1290))]+EN),("c",2,(1715,735),[dict(I,f=2,p=(1715,735)),dict(K,f=2,p=(1850,790))]+EN)):
    s=pg.Surface((W,H)).convert();frame(s,foc,hero,toks,hero);pg.image.save(s,f"{name}.png")
