"""Two outer signal layers with negotiated congestion, standard library only.
Plane nets drop a via into their inner zone. Hand copper is a fixed obstacle."""
from heapq import heappush,heappop
from math import hypot,ceil,floor
from collections import defaultdict
import time
from geometry import segseg,ptseg
G=10; HW=.1; CLR=.155; VR=.305; EPS=.012
VIA=170; TURN=6

def disc(r2): 
    m=int(r2**.5)+1
    return [(u,v) for u in range(-m,m+1) for v in range(-m,m+1) if u*u+v*v<=r2]

def inside(poly,x,y):
    c=False
    for (a,b),(e,f) in zip(poly,poly[1:]+poly[:1]):
        if (b>y)!=(f>y) and x<(e-a)*(y-b)/(f-b)+a: c=not c
    return c

class Board:
    def __init__(s,size,holes,parts,padsof,zones,npth,tracks,vias,links,joins=(),keepout=()):
        s.t0=time.time(); s.nx,s.ny=size[0]*G+1,size[1]*G+1; n=s.pl=s.nx*s.ny
        s.id={}; s.pads={}; s.pos=defaultdict(list)
        for p in parts:
            for num,name,net,x,y,w,h,d in padsof(p):
                s.pads[p.ref+"."+num]=(net,x,y,w,h,d)
                if net: s.pos[net].append(p.ref+"."+num); s.id.setdefault(net,len(s.id)+1)
        s.ht=[[0]*n,[0]*n]; s.hv=[0]*n
        s.st=[bytearray(n),bytearray(n)]; s.sv=bytearray(n); s.hist=[{},{}]
        s.own=defaultdict(lambda:({},{},{})); s.vias=defaultdict(lambda:defaultdict(int))
        s.zone={}
        for layer,net,poly in zones:
            z=s.zone.setdefault(s.id[net],bytearray(n)); xs=[q[0] for q in poly]; ys=[q[1] for q in poly]
            for j in range(ceil(min(ys)*G),floor(max(ys)*G)+1):
                for k in range(ceil(min(xs)*G),floor(max(xs)*G)+1):
                    x,y=k/G,j/G
                    if all(inside(poly,x+dx,y+dy) for dx,dy in ((-.5,0),(.5,0),(0,-.5),(0,.5))): z[k+j*s.nx]=1
        W,H=size
        for x,y,w,h in ((0,H/2,1,H),(W,H/2,1,H),(W/2,0,W,1),(W/2,H,W,1)): s.rect(x,y,w,h,-1,(0,1))
        for x,y in holes: s.seg(x,y,x,y,3.2,-1,(0,1))
        for x,y,d in npth: s.seg(x,y,x,y,d/2+.05,-1,(0,1))
        for net,x,y,w,h,d in s.pads.values():
            s.rect(x,y,w,h,s.id.get(net,-1),(0,1) if d else (0,)); s.rect(x,y,w,h,-1,(),keep=.3+.05 if not d else .45)
        for net,l,w,pts in tracks:
            for a,b in zip(pts,pts[1:]): s.seg(*a,*b,w/2,s.id[net],(l-1,))
        for net,x,y in vias: s.seg(x,y,x,y,VR,s.id[net],(0,1)); s.seg(x,y,x,y,0,-1,(),keep=.62)
        s.tt,s.tv,s.vv,s.hh=disc(12),disc(31),disc(58),disc(58)
        for l,x0,y0,x1,y1,ok in keepout:
            ids={s.id[n] for n in ok if n in s.id}; s.block=getattr(s,"block",[{},{}])
            for j in range(ceil(y0*G),floor(y1*G)+1):
                for k in range(ceil(x0*G),floor(x1*G)+1): s.block[l-1][k+j*s.nx]=ids
        s.block=getattr(s,"block",[{},{}]); s.joins=joins; s.links=links; s.tracks=tracks; s.hvias=vias; s.route={}
    def put(s,m,k,i): m[k]=i if m[k] in (0,i) else -1
    def seg(s,x,y,u,v,r,i,layers,keep=None):
        rt,rv=r+CLR+HW+EPS,r+CLR+VR+EPS
        if keep is not None: rt,rv=0,keep
        R=max(rt,rv); L=(u-x)**2+(v-y)**2
        for j in range(max(0,ceil((min(y,v)-R)*G)),min(s.ny-1,floor((max(y,v)+R)*G))+1):
            for k in range(max(0,ceil((min(x,u)-R)*G)),min(s.nx-1,floor((max(x,u)+R)*G))+1):
                a,b=k/G,j/G; q=max(0,min(1,((a-x)*(u-x)+(b-y)*(v-y))/L)) if L else 0
                d=hypot(a-x-q*(u-x),b-y-q*(v-y)); c=k+j*s.nx
                if d<rt:
                    for z in layers: s.put(s.ht[z],c,i)
                if d<rv: s.put(s.hv,c,i)
    def rect(s,x,y,w,h,i,layers,keep=None):
        rt,rv=(CLR+HW+EPS,CLR+VR+EPS) if keep is None else (0,keep)
        R=max(rt,rv)
        for j in range(max(0,ceil((y-h/2-R)*G)),min(s.ny-1,floor((y+h/2+R)*G))+1):
            for k in range(max(0,ceil((x-w/2-R)*G)),min(s.nx-1,floor((x+w/2+R)*G))+1):
                d=hypot(max(abs(k/G-x)-w/2,0),max(abs(j/G-y)-h/2,0)); c=k+j*s.nx
                if d<rt:
                    for z in layers: s.put(s.ht[z],c,i)
                if d<rv: s.put(s.hv,c,i)
    def cells(s,ref):
        """Grid nodes well inside a pad."""
        net,x,y,w,h,d=s.pads[ref]; out=[]; m=.06
        for j in range(ceil((y-h/2+m)*G-1e-6),floor((y+h/2-m)*G+1e-6)+1):
            for k in range(ceil((x-w/2+m)*G-1e-6),floor((x+w/2-m)*G+1e-6)+1):
                # A plated pad's bounding-box corners can be outside the annulus.
                # Aim at its central disk, also safe for oblong and square pads.
                if d and hypot(k/G-x,j/G-y)>min(w,h)*.30: continue
                c=k+j*s.nx; out+=[c,c+s.pl] if d else [c]
        return out
    def search(s,i,src,goal,pres,plane=False,layers=(0,1)):
        nx,pl=s.nx,s.pl; ht0,ht1=s.ht; st0,st1=s.st; hv,sv,zone=s.hv,s.sv,s.zone.get(i)
        own0,own1,ownv=s.own[i]; h0,h1=s.hist; mine=s.vias[i]
        mv=((1,10),(-1,10),(nx,10),(-nx,10),(nx+1,14),(nx-1,14),(1-nx,14),(-1-nx,14))
        goal=set(goal)
        if goal:
            gx=[c%pl%nx for c in goal]; gy=[c%pl//nx for c in goal]; x0,x1,y0,y1=min(gx),max(gx),min(gy),max(gy)
        def est(c):
            if not goal: return 0
            c%=pl; x=c%nx; y=c//nx
            dx=x0-x if x<x0 else x-x1 if x>x1 else 0; dy=y0-y if y<y0 else y-y1 if y>y1 else 0
            return 10*dx+4*dy if dx>dy else 10*dy+4*dx
        cost={}; prev={}; q=[]
        for c in src:
            cost[c]=0; heappush(q,(est(c),0,c))
        both=len(layers)==2; B0,B1=s.block
        while q:
            f,g,c=heappop(q)
            if c>=2*pl:
                path=[c]; 
                while path[-1] in prev: path.append(prev[path[-1]])
                return path
            if cost[c]<g: continue
            if c in goal:
                path=[c]
                while path[-1] in prev: path.append(prev[path[-1]])
                return path
            z=c>=pl; b=c-pl if z else c
            H,S,O,E,base,B=(ht1,st1,own1,h1,pl,B1) if z else (ht0,st0,own0,h0,0,B0)
            p=prev.get(c); turn=c-p if p is not None else 0
            for o,w in mv:
                k=b+o; t=H[k]
                if t and t!=i: continue
                if k in B and i not in B[k]: continue
                g2=g+w
                if turn and turn!=o: g2+=TURN
                t=S[k]
                if t:
                    t-=O.get(k,0)
                    if t>0: g2+=pres*t
                if k in E: g2+=E[k]
                k+=base
                if g2<cost.get(k,1<<60):
                    cost[k]=g2; prev[k]=c; heappush(q,(g2+est(k),g2,k))
            t=hv[b]
            if (t==0 or t==i) and mine.get(b,0)<=0 and not (b in B0 and i not in B0[b]) and not (b in B1 and i not in B1[b]):
                t=sv[b]-ownv.get(b,0) if sv[b] else 0
                g2=g+VIA+pres*4*t+h0.get(b,0)+h1.get(b,0)
                if plane and zone[b]:
                    k=2*pl+b; g3=g2-120
                    if g3<cost.get(k,1<<60): cost[k]=g3; prev[k]=c; heappush(q,(g3,g3,k))
                if both:
                    t=(ht0 if z else ht1)[b]
                    if t==0 or t==i:
                        k=b if z else b+pl
                        if g2<cost.get(k,1<<60): cost[k]=g2; prev[k]=c; heappush(q,(g2+est(k),g2,k))
        return None
    def mark(s,i,path,sign):
        nx,pl=s.nx,s.pl; o=s.own[i]
        def hit(m,d,c,D):
            for u,v in D:
                k=c+u+v*nx; m[k]+=sign; d[k]=d.get(k,0)+sign
        seen=set()
        for a,b in zip(path,path[1:]+[None]):
            if a<2*pl and a not in seen: seen.add(a); z=a//pl; hit(s.st[z],o[z],a%pl,s.tt); hit(s.sv,o[2],a%pl,s.tv)
            if b is not None and a%pl==b%pl:
                c=a%pl; hit(s.st[0],o[0],c,s.tv); hit(s.st[1],o[1],c,s.tv); hit(s.sv,o[2],c,s.vv)
                for u,v in s.hh: s.vias[i][c+u+v*nx]+=sign
    def clash(s,i,path):
        pl=s.pl; o=s.own[i]; bad=[]
        drops=[a%pl for a,b in zip(path,path[1:]) if a%pl==b%pl]
        for m,a in enumerate(drops):            # two holes of one path may not crowd each other
            for b in drops[:m]:
                if (a%s.nx-b%s.nx)**2+(a//s.nx-b//s.nx)**2<=58: bad+=[(z,c+u+v*s.nx) for c in (a,b) for u,v in s.tt for z in (0,1)]*3
        for a,b in zip(path,path[1:]+[None]):
            if a<2*pl:
                z=a//pl; c=a%pl
                if s.st[z][c]>o[z].get(c,0): bad.append((z,c))
            if b is not None and a%pl==b%pl and s.sv[a%pl]>o[2].get(a%pl,0): bad.append((0,a%pl)); bad.append((1,a%pl))
        return bad
    def tasks(s,planes):
        """Signal nets as trees, plane pads as fanouts, declared same-layer links."""
        out=[]; parent={}
        def find(a):
            while parent.setdefault(a,a)!=a: a=parent[a]
            return a
        def touch(net,l,w,pts,ref):
            n,x,y,pw,ph,d=s.pads[ref]
            if n!=net or (l==2 and not d): return False
            for a,b in zip(pts,pts[1:]):
                if d:
                    if ptseg(x,y,*a,*b)<min(pw,ph)/2: return True
                    continue
                for t in range(21):
                    u=a[0]+(b[0]-a[0])*t/20; v=a[1]+(b[1]-a[1])*t/20
                    if hypot(max(abs(u-x)-pw/2,0),max(abs(v-y)-ph/2,0))<.05: return True
        done=set()
        for k,(net,l,w,pts) in enumerate(s.tracks):
            for r in s.pos[net]:
                if touch(net,l,w,pts,r): parent[find(r)]=find(("t",k))
            for m,(n2,l2,w2,p2) in enumerate(s.tracks[:k]):
                if n2==net and l2==l and any(segseg(a,b,c,d)<(w+w2)/2 for a,b in zip(pts,pts[1:]) for c,d in zip(p2,p2[1:])): parent[find(("t",m))]=find(("t",k))
            for m,(n2,x,y) in enumerate(s.hvias):
                if n2==net and any(ptseg(x,y,*a,*b)<w/2+VR for a,b in zip(pts,pts[1:])): parent[find(("v",m))]=find(("t",k))
        for a,b in s.joins: parent[find(a)]=find(b)
        for a,b in [*s.links,*s.joins]: out.append((s.pads[a][0],"link",[a,b]))
        for net,refs in s.pos.items():
            groups=defaultdict(list)
            for r in refs: groups[find(r)].append(r)
            if net in planes:
                live={find(("v",m)) for m,(n2,*_) in enumerate(s.hvias) if n2==net}
                for g,rs in groups.items():
                    if g in live: continue
                    rs=[r for r in rs if not (s.pads[r][5] and s.zone[s.id[net]][round(s.pads[r][1]*G)+round(s.pads[r][2]*G)*s.nx])] if len(rs)==1 else rs
                    if rs: out.append((net,"plane",rs))
            elif len(groups)>1: out.append((net,"net",list(groups.values())))
        return out
    def solve(s,task,pres):
        net,kind,data=task; i=s.id[net]
        if kind=="link":
            a,b=data; return [s.search(i,s.cells(a),s.cells(b),pres,layers=(0,))]
        if kind=="plane": return [s.search(i,[c for r in data for c in s.cells(r)],[],pres,plane=True)]
        left=[[c for r in g for c in s.cells(r)] for g in data]; ctr=[[(s.pads[r][1],s.pads[r][2]) for r in g] for g in data]
        tree=set(left.pop(0)); seen=ctr.pop(0); out=[]
        while left:
            k=min(range(len(left)),key=lambda k:min(hypot(a[0]-b[0],a[1]-b[1]) for a in ctr[k] for b in seen))
            path=s.search(i,tree,left[k],pres)
            if not path: out.append(None); left.pop(k); ctr.pop(k); continue
            tree|=set(path)|set(left.pop(k)); seen=seen+ctr.pop(k)+[(c%s.pl%s.nx/G,c%s.pl//s.nx/G) for c in path[::15]]; out.append(path)
        return out
    def run(s,planes,limit=540,log=True,rounds=60):
        T=s.tasks(planes)
        def span(t):
            r=[q for g in t[2] for q in (g if isinstance(g,list) else [g])]; X=[s.pads[q][1] for q in r]; Y=[s.pads[q][2] for q in r]
            return ({"link":0,"plane":1,"net":2}[t[1]],max(X)-min(X)+max(Y)-min(Y))
        order=sorted(range(len(T)),key=lambda k:span(T[k])); pres=30
        for rnd in range(rounds):
            for k in order:
                i=s.id[T[k][0]]
                for p in s.route.pop(k,[]): 
                    if p: s.mark(i,p,-1)
                r=s.solve(T[k],pres); s.route[k]=r
                for p in r:
                    if p: s.mark(i,p,1)
            fails=[k for k,r in s.route.items() if None in r]; bad=[]
            for k,r in s.route.items():
                b=[c for p in r if p for c in s.clash(s.id[T[k][0]],p)]
                if b:
                    bad.append(k)
                    for z,c in b: s.hist[z][c]=s.hist[z].get(c,0)+12
            if log: print(f"round {rnd} {time.time()-s.t0:.0f}s rerouted {len(order)} clashing {len(bad)} failed {[(T[k][0],T[k][1],T[k][2]) for k in fails][:4]}",flush=True)
            if not bad: break
            if time.time()-s.t0>limit: print("time limit"); break
            pres=min(900,pres*1.45); order=sorted(set(bad)|set(fails),key=lambda k:(span(T[k]),(k*7+rnd)%5))
            if rnd%3==2: order=order[::-1]
        s.T=T; return [T[k] for k in bad],[T[k] for k in fails]
    def copper(s):
        """Collapse cell paths to segments."""
        nx,pl=s.nx,s.pl; xy=lambda c:(c%pl%nx/G,c%pl//nx/G); lines=[]; vias=set()
        for k,r in s.route.items():
            net=s.T[k][0]
            for path in r:
                if not path: continue
                a=path[0]
                for j in range(1,len(path)):
                    b,c=path[j-1],path[j]
                    if b%pl==c%pl:
                        vias.add((net,*xy(c)))
                        if a!=b: lines.append((net,b//pl+1,*xy(a),*xy(b),2*HW))
                        a=c
                    elif j+1<len(path) and path[j+1]-c==c-b: continue
                    else:
                        if a!=c and c<2*pl: lines.append((net,c//pl+1,*xy(a),*xy(c),2*HW))
                        a=c
        return lines,sorted(vias)
