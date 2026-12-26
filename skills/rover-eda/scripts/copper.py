"""Merge hand and searched copper, then strengthen it: wider supply stubs, extra vias on bulk parts, ground stitching."""
from geometry import gap,box,within
from collections import defaultdict
from math import hypot,cos,sin,pi
W=.61/2; M=.17
class Copper:
    def __init__(s,size,holes,parts,padsof,npth):
        s.size,s.holes,s.npth=size,holes,npth; s.g=defaultdict(list); s.items=[]; s.bores=[]
        for p in parts:
            for num,_,net,x,y,w,h,d in padsof(p):
                for z in ((1,2) if d else (1,)): s.add(z,net or "~"+p.ref+num,("R",x-w/2,y-h/2,x+w/2,y+h/2),"pad")
                if d: s.bores.append((x,y,d/2))
    def add(s,z,net,shape,kind=""):
        k=len(s.items); s.items.append((z,net,shape,kind)); a,b,c,d=box(shape)
        for i in range(int(a//2)-1,int(c//2)+2):
            for j in range(int(b//2)-1,int(d//2)+2): s.g[z,i,j].append(k)
        return k
    def via(s,net,x,y):
        for z in (1,2): s.add(z,net,("S",x,y,x,y,W),"via")
        s.bores.append((x,y,.1525))
    def clear(s,z,net,shape,m=M,pads=False):
        a,b,c,d=box(shape)
        if min(a,b,s.size[0]-c,s.size[1]-d)<.5: return False
        if any(gap(shape,("S",x,y,x,y,3.3))<0 for x,y in s.holes) or any(gap(shape,("S",x,y,x,y,q/2))<.22 for x,y,q in s.npth): return False
        for i in range(int(a//2),int(c//2)+1):
            for j in range(int(b//2),int(d//2)+1):
                for k in s.g[z,i,j]:
                    _,n,q,kind=s.items[k]
                    if (n!=net or (pads and kind=="pad")) and gap(shape,q)<(m if n!=net else .06): return False
        return True
    def viaok(s,net,x,y,m=M):
        t=("S",x,y,x,y,W)
        return s.clear(1,net,t,m,True) and s.clear(2,net,t,m,True) and all(hypot(x-a,y-b)-r-.1525>.46 for a,b,r in s.bores)
def strengthen(size,holes,parts,padsof,npth,zones,lines,vias,hand,power,bulk,pitch):
    t,v=hand; L=[tuple(l) for l in lines]; fixed=[(n,l,*a,*b,w) for n,l,w,p in t for a,b in zip(p,p[1:])]; V=[tuple(x) for x in vias]+list(v)
    for n,x,y in v:                       # join every hand via to its track centre line, no reliance on overlap alone
        best=None
        for m,l,w,p in t:
            for a,b in zip(p,p[1:]):
                if m!=n: continue
                Q=(b[0]-a[0])**2+(b[1]-a[1])**2; k=max(0,min(1,((x-a[0])*(b[0]-a[0])+(y-a[1])*(b[1]-a[1]))/Q)) if Q else 0
                q=(a[0]+k*(b[0]-a[0]),a[1]+k*(b[1]-a[1])); d=hypot(x-q[0],y-q[1])
                if best is None or d<best[0]: best=(d,l,q,w)
        if best and .001<best[0]<1.2: fixed.append((n,best[1],x,y,round(best[2][0],4),round(best[2][1],4),min(best[3],.6)))
    c=Copper(size,holes,parts,padsof,npth); fine=[(x,y,w,h,net) for p in parts for _,_,net,x,y,w,h,d in padsof(p) if min(w,h)<.45]
    for n,z,x,y,u,q,w in L+fixed: c.add(z,n,("S",x,y,u,q,w/2),"t")
    for x in V: c.via(*x)
    out=[]; wide=0
    for n,z,x,y,u,q,w in L:
        if n in power:
            top=.3 if any(n==m and (abs(a-px)<pw/2+.01 and abs(b-py)<ph/2+.01) for px,py,pw,ph,m in fine for a,b in ((x,y),(u,q))) else .6
            for k in (.6,.5,.4,.3):
                if k<=top and c.clear(z,n,("S",x,y,u,q,k/2)): w=k; wide+=1; c.add(z,n,("S",x,y,u,q,k/2),"t"); break
        out.append((n,z,x,y,u,q,w))
    extra=0
    def ok(net,x,y): return any(n==net and all(within(poly,x+a,y+b) for a,b in ((.5,0),(-.5,0),(0,.5),(0,-.5))) for z,n,poly in zones)
    for p in parts:
        for num,_,net,x,y,w,h,d in padsof(p):
            if net not in ("GND","3V3","5V") or d or p.ref not in bulk: continue
            got=0
            for r in (.38,.5,.65):
                for k in range(24):
                    a=2*pi*k/24; X=x+(w/2+r)*max(-1,min(1,1.42*cos(a))); Y=y+(h/2+r)*max(-1,min(1,1.42*sin(a))); X,Y=round(X,2),round(Y,2)
                    if got<bulk[p.ref] and ok(net,X,Y) and c.viaok(net,X,Y):
                        sx,sy=min(max(X,x-w/2+.2),x+w/2-.2),min(max(Y,y-h/2+.2),y+h/2-.2)
                        if c.clear(1,net,("S",X,Y,sx,sy,.2)): c.via(net,X,Y); c.add(1,net,("S",X,Y,sx,sy,.2),"t"); V.append((net,X,Y)); out.append((net,1,X,Y,sx,sy,.4)); got+=1; extra+=1
    stitch=0; gnd=[(x,y) for n,x,y in V if n=="GND"]
    nx,ny=int(size[0]/1.1),int(size[1]/1.1)
    pts=sorted(((i+.5)*size[0]/nx,(j+.5)*size[1]/ny) for i in range(nx) for j in range(ny)); edge=[p for p in pts if min(p[0],p[1],size[0]-p[0],size[1]-p[1])<2]
    for group,gapmin in ((edge,pitch*.85),(pts,pitch)):
        for x,y in group:
            x,y=round(x,2),round(y,2)
            if min((hypot(x-a,y-b) for a,b in gnd),default=99)>gapmin and ok("GND",x,y) and c.viaok("GND",x,y,.25): c.via("GND",x,y); V.append(("GND",x,y)); gnd.append((x,y)); stitch+=1
    return out+fixed,V,dict(widened=wide,extra=extra,stitch=stitch)
