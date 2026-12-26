"""Exact geometry and connectivity audit. Shares no code or data structure with the router."""
from math import hypot
from collections import defaultdict
RULE=dict(clearance=.1521,edge=.3,hole=.3,npth=.2,width=.15,ring=.13,screw=3.2)

def ptseg(px,py,x,y,u,v):
    L=(u-x)**2+(v-y)**2; t=max(0,min(1,((px-x)*(u-x)+(py-y)*(v-y))/L)) if L else 0
    return hypot(px-x-t*(u-x),py-y-t*(v-y))
def cross(a,b,c,d):
    o=lambda p,q,r:(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    return o(a,b,c)*o(a,b,d)<0 and o(c,d,a)*o(c,d,b)<0
def segseg(a,b,c,d):
    return 0 if cross(a,b,c,d) else min(ptseg(*a,*c,*d),ptseg(*b,*c,*d),ptseg(*c,*a,*b),ptseg(*d,*a,*b))
def gap(p,q):
    """Copper gap between ('S',x,y,u,v,r) capsules and ('R',x0,y0,x1,y1) boxes."""
    if p[0]=="S" and q[0]=="S": return segseg(p[1:3],p[3:5],q[1:3],q[3:5])-p[5]-q[5]
    if p[0]=="R" and q[0]=="R": return hypot(max(p[1]-q[3],q[1]-p[3],0),max(p[2]-q[4],q[2]-p[4],0))
    if p[0]=="R": p,q=q,p
    a,b,(_,x0,y0,x1,y1)=p[1:3],p[3:5],q
    if any(x0<=x<=x1 and y0<=y<=y1 for x,y in (a,b)): return -p[5]
    c=((x0,y0),(x1,y0),(x1,y1),(x0,y1)); return min(segseg(a,b,c[i],c[(i+1)%4]) for i in range(4))-p[5]
def box(s):
    return (s[1],s[2],s[3],s[4]) if s[0]=="R" else (min(s[1],s[3])-s[5],min(s[2],s[4])-s[5],max(s[1],s[3])+s[5],max(s[2],s[4])+s[5])
def within(poly,x,y):
    c=False
    for (a,b),(e,f) in zip(poly,poly[1:]+poly[:1]):
        if (b>y)!=(f>y) and x<(e-a)*(y-b)/(f-b)+a: c=not c
    return c

def audit(size,holes,parts,padsof,lines,vias,zones,npth=(),drill=.305,dia=.61):
    """lines: net,layer(1|2),x,y,u,v,w   vias: net,x,y   returns list of problems and facts"""
    bad=[]; items=[]; bores=[]
    for p in parts:
        for num,_,net,x,y,w,h,d in padsof(p):
            ref=p.ref+"."+num
            for z in ((1,2,15,16) if d else (1,)): items.append((z,net,("R",x-w/2,y-h/2,x+w/2,y+h/2),ref))
            if d:
                bores.append((x,y,d/2,ref)); 
                if (min(w,h)-d)/2<RULE["ring"]: bad.append(("ring",ref))
    for i,(net,z,x,y,u,v,w) in enumerate(lines):
        items.append((z,net,("S",x,y,u,v,w/2),f"track{i}"))
        if w<RULE["width"]-1e-6: bad.append(("width",net,w))
    for i,(net,x,y) in enumerate(vias):
        for z in (1,2,15,16): items.append((z,net,("S",x,y,x,y,dia/2),f"via{i}"))
        bores.append((x,y,drill/2,f"via{i}"))
    grid=defaultdict(list); low=9
    for k,(z,net,s,_) in enumerate(items):
        x0,y0,x1,y1=box(s)
        if min(x0,y0,size[0]-x1,size[1]-y1)<RULE["edge"] and not items[k][3].startswith("J19.1"): bad.append(("edge",items[k][3],net))
        for i in range(int((x0-.2)//2),int((x1+.2)//2)+1):
            for j in range(int((y0-.2)//2),int((y1+.2)//2)+1): grid[z,i,j].append(k)
        if z in (1,2):
            for x,y in holes:
                if gap(s,("S",x,y,x,y,RULE["screw"]))<0: bad.append(("screw",items[k][3],net))
            for x,y,d in npth:
                if gap(s,("S",x,y,x,y,d/2))<RULE["npth"]: bad.append(("npth",items[k][3],net))
    parent=list(range(len(items)))
    def find(a):
        while parent[a]!=a: parent[a]=parent[parent[a]]; a=parent[a]
        return a
    seen=set()
    for ks in grid.values():
        for a in range(len(ks)):
            for b in range(a):
                i,j=ks[a],ks[b]
                if (i,j) in seen: continue
                seen.add((i,j)); g=gap(items[i][2],items[j][2])
                if items[i][1]==items[j][1] and items[i][1]:
                    if g<=1e-6: parent[find(i)]=find(j)
                else:
                    low=min(low,g)
                    if g<RULE["clearance"]-1e-6: bad.append(("clearance",round(g,3),items[i][3],items[i][1],items[j][3],items[j][1],{1:"L1",2:"L4",15:"L2",16:"L3"}[items[i][0]]))
    last={}
    for k,(z,net,s,ref) in enumerate(items):          # barrels join layers
        if ref in last: parent[find(k)]=find(last[ref])
        last[ref]=k
    for i,(x,y,r,a) in enumerate(bores):
        for u,v,q,b in bores[:i]:
            if hypot(x-u,y-v)-r-q<RULE["hole"]-1e-6: bad.append(("holes",a,b,round(hypot(x-u,y-v)-r-q,3)))
    # inner copper: flood each zone on a 0.2 mm raster with real antipads
    slivers={}
    for z,net,poly in zones:
        S=.2; X=[q[0] for q in poly]; Y=[q[1] for q in poly]; nx,ny=int((max(X)-min(X))/S)+1,int((max(Y)-min(Y))/S)+1
        free={(i,j) for i in range(nx) for j in range(ny) if within(poly,min(X)+i*S+.01,min(Y)+j*S+.01)}; full=len(free)
        for k,(l,n,s,ref) in enumerate(items):
            if l!=z or n==net: continue
            x0,y0,x1,y1=box(s); m=.25
            for i in range(int((x0-m-min(X))/S),int((x1+m-min(X))/S)+2):
                for j in range(int((y0-m-min(Y))/S),int((y1+m-min(Y))/S)+2):
                    if gap(s,("S",min(X)+i*S,min(Y)+j*S,min(X)+i*S,min(Y)+j*S,0))<m: free.discard((i,j))
        comp={}; 
        for c in free:
            if c in comp: continue
            q=[c]; comp[c]=c
            while q:
                i,j=q.pop()
                for d in ((i+1,j),(i-1,j),(i,j+1),(i,j-1)):
                    if d in free and d not in comp: comp[d]=c; q.append(d)
        anchor={}
        for k,(l,n,s,ref) in enumerate(items):
            if l!=z or n!=net: continue
            x0,y0,x1,y1=box(s); c=(round(((x0+x1)/2-min(X))/S),round(((y0+y1)/2-min(Y))/S))
            if c in comp:
                a=anchor.setdefault(comp[c],k); parent[find(k)]=find(a)
        slivers[net]=dict(open=round(100*len(free)/full,1),islands=len(anchor))
    nets=defaultdict(set)
    for k,(z,net,s,ref) in enumerate(items):
        if net and not ref.startswith(("track","via")): nets[net].add(find(k))
    for net,g in nets.items():
        if len(g)>1:
            who=defaultdict(set)
            for k,(z,n,s,ref) in enumerate(items):
                if n==net and not ref.startswith(("track","via")): who[find(k)].add(ref)
            bad.append(("open",net,len(g),sorted(map(sorted,who.values()),key=len)[:3]))
    live={find(k) for k,(z,n,s,ref) in enumerate(items) if not ref.startswith(("track","via"))}
    dead=[ref for k,(z,n,s,ref) in enumerate(items) if ref.startswith("track") and find(k) not in live]
    if dead: bad.append(("floating copper",len(dead),dead[:4]))
    return bad,dict(nets=len(nets),min_gap=round(low,3),tracks=len(lines),vias=len(vias),planes=slivers)

def placement(size,holes,parts,extent,open_edge=("USBC16","PICO40"),margin=.1):
    """Courtyard overlaps, screw heads and board edge. Electrical DRC does not see any of these."""
    bad=[]; E=[(p,extent(p,margin)) for p in parts]
    for i,(p,a) in enumerate(E):
        if p.package not in open_edge and min(a[0],a[1],size[0]-a[2],size[1]-a[3])<.3: bad.append(("edge",p.ref))
        for x,y in holes:
            if hypot(max(a[0]-x,0,x-a[2]),max(a[1]-y,0,y-a[3]))<3.2: bad.append(("screw",p.ref,(x,y)))
        for q,b in E[i+1:]:
            if a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3]: bad.append(("overlap",p.ref,q.ref))
    return bad
