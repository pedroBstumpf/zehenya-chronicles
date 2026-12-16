"""Experimento descartável: mundo vivo por tags de costume (19 hexágonos, 1 ano de 40 dias)."""
import random,time,collections,statistics as st
HEX=[(q,r) for q in range(-2,3) for r in range(-2,3) if abs(q+r)<=2]
def dist(a,b):return (abs(a[0]-b[0])+abs(a[1]-b[1])+abs(a[0]+a[1]-b[0]-b[1]))//2
def nb(h):return [x for x in HEX if dist(x,h)==1]
TOWN=[(-1,0),(1,-1),(0,2)]; PER=["manha","tarde","noite","madrugada"];SEA=["primavera","verao","outono","inverno"]
DAY={"manha","tarde"};NIGHT={"noite","madrugada"}
# tag -> [(prioridade, condição(periodo, estacao), atividade)]
C={"diurno":[(1,lambda p,s:p in DAY,"trabalhar"),(1,lambda p,s:p=="noite","conviver"),(1,lambda p,s:p=="madrugada","dormir")],
"notivago":[(5,lambda p,s:p in NIGHT,"conviver"),(5,lambda p,s:p=="manha","dormir")],
"madrugador":[(5,lambda p,s:p=="madrugada","trabalhar"),(5,lambda p,s:p=="noite","dormir")],
"mercador":[(3,lambda p,s:p in DAY,"rota"),(3,lambda p,s:p in NIGHT,"acampar")],
"rebanho":[(2,lambda p,s:p in DAY,"pastar"),(2,lambda p,s:p in NIGHT,"dormir")],
"migratorio":[(6,lambda p,s:s=="inverno" and p=="manha","migrar")],
"predador":[(3,lambda p,s:p in NIGHT,"cacar"),(3,lambda p,s:p in DAY,"dormir")],
"saqueador":[(3,lambda p,s:p in{"tarde","noite"},"emboscar"),(2,lambda p,s:True,"dormir")],
"patrulheiro":[(3,lambda p,s:p!="madrugada","rota"),(3,lambda p,s:p=="madrugada","acampar")]}
MEET=[("predador","rebanho","cacada"),("saqueador","mercador","assalto"),("patrulheiro","saqueador","prisao"),("patrulheiro","mercador","escolta"),("predador","mercador","ataque")]
def act(a,p,s,R):
    rs=[(pr,ac) for t in a["tags"] for pr,c,ac in C.get(t,()) if c(p,s)]
    m=max(x[0] for x in rs);return R.choice(sorted({x[1] for x in rs if x[0]==m}))
def step(h,g,R):
    o=[x for x in nb(h) if dist(x,g)<dist(h,g)];return R.choice(o) if o else h
def run(seed,days=40):
    R=random.Random(seed);A=[]
    for i in range(30):A.append(dict(tags=["diurno"]+([["notivago"],["madrugador"],[]][i%3]),h=TOWN[i%3],n=1,k="npc"))
    for i in range(4):A.append(dict(tags=["mercador"],h=TOWN[i%3],route=[TOWN[i%3],TOWN[(i+1)%3]],n=4,k="caravana",guard=0))
    for i in range(6):A.append(dict(tags=["rebanho"]+(["migratorio"] if i%2 else []),h=R.choice(HEX),n=6,k="rebanho"))
    for i in range(4):A.append(dict(tags=["predador"],h=R.choice(HEX),n=3,k="matilha"))
    for i in range(3):A.append(dict(tags=["saqueador"],h=R.choice([h for h in HEX if h not in TOWN]),n=3,k="bando"))
    for i in range(3):A.append(dict(tags=["patrulheiro"],h=TOWN[i],route=[TOWN[i],TOWN[(i+1)%3]],n=3,k="patrulha"))
    ev=collections.Counter();stock={t:0 for t in TOWN};scarce=0;log=[]
    for t in range(days*4):
        d=t//4;p=PER[t%4];s=SEA[(d//10)%4]
        for a in A:
            if a["n"]<=0:continue
            ac=act(a,p,s,R)
            if ac=="rota":
                g=a["route"][-1]
                if a["h"]==g:
                    a["route"].reverse()
                    if a["k"]=="caravana":stock[g]=t;ev["entrega"]+=1
                else:a["h"]=step(a["h"],g,R)
            elif ac in("cacar","migrar") :a["h"]=R.choice(nb(a["h"]))
            elif ac=="emboscar" and R.random()<.3:a["h"]=R.choice([x for x in nb(a["h"]) if x not in TOWN])
            elif ac=="pastar" and R.random()<.25:a["h"]=R.choice(nb(a["h"]))
        by=collections.defaultdict(list)
        for a in A:
            if a["n"]>0 and a["k"]!="npc":by[a["h"]].append(a)
        for h in sorted(by):
            used=set()
            for x,y,e in MEET:
                for a in by[h]:
                    for b in by[h]:
                        if x in a["tags"] and y in b["tags"] and id(a) not in used and id(b) not in used and a["n"]>0 and b["n"]>0:
                            used|={id(a),id(b)};w=R.randint(1,12)+R.randint(1,12)+a["n"]-b["n"]>=12;ev[e]+=1;log.append((d,p,h,e))
                            if w and e in("cacada","assalto","prisao"):b["n"]-=1
        if t%40==39:  # troca de estação: grupos se refazem
            for a in A:
                if a["k"]!="npc":a["n"]=min(a["n"]+2,{"caravana":4,"rebanho":6,"matilha":3,"bando":3,"patrulha":3}[a["k"]])if a["n"]>0 else 2
        scarce+=sum(t-v>16 for v in stock.values())
    return ev,scarce/(days*4*3),sum(a["n"]<=0 for a in A),log
t=time.perf_counter();X=[run(i) for i in range(200)];dt=time.perf_counter()-t
print("ms por período: %.2f"%(dt/200/160*1e3));k=sorted({e for x in X for e in x[0]})
for e in k:print(e,"por ano: %.0f (min %d, max %d)"%(st.mean(x[0][e] for x in X),min(x[0][e] for x in X),max(x[0][e] for x in X)))
print("encontros por dia %.1f"%st.mean(len(x[3])/40 for x in X),"| tempo com escassez %.0f%%"%(100*st.mean(x[1] for x in X)),"| grupos extintos ao fim %.1f"%st.mean(x[2] for x in X))
print("mesma semente, mesmo mundo:",run(7)[3]==run(7)[3]);print(*run(7)[3][:8],sep="\n")
