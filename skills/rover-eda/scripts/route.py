"""A0 two-layer fanout prototype. Return unresolved connections explicitly."""
from collections import defaultdict
from heapq import heappop, heappush
from math import dist, ceil
from boards import lands

SCALE = 8  # cells/mm
TRACE = .18

def route(size, holes, parts, wifi):
    nx,ny = [int(a*SCALE)+1 for a in size]
    plane = nx*ny
    moves = [(1,10),(-1,10),(nx,10),(-nx,10),(nx+1,14),(nx-1,14),(1-nx,14),(-1-nx,14)]
    occupied = [0]*(plane*2)
    no_via = bytearray(plane)
    points = defaultdict(list)

    def block(pos,net):
        occupied[pos] = net if occupied[pos] in (0,net) else -1

    def obstacle(x,y,w,h,net=-1,both=True):
        # Rectangular bounding box + rounded clearance contour.
        for i in range(max(0,int((x-w/2-1)*SCALE)),min(nx,ceil((x+w/2+1)*SCALE))):
            for j in range(max(0,int((y-h/2-1)*SCALE)),min(ny,ceil((y+h/2+1)*SCALE))):
                d2=max(0,abs(i/SCALE-x)-w/2)**2+max(0,abs(j/SCALE-y)-h/2)**2
                k=i+j*nx
                if d2 < .54**2:
                    no_via[k]=1
                if d2 < (.17+TRACE/2)**2:
                    block(k,net)
                    if both:
                        block(k+plane,net)
    for x,y in holes:
        obstacle(x,y,6,6)
    for x,y,w,h in [(0,size[1]/2,2,size[1]),(size[0],size[1]/2,2,size[1]),
                    (size[0]/2,0,size[0],2),(size[0]/2,size[1],size[0],2)]:
        obstacle(x,y,w,h)
    if wifi:
        obstacle(116,23.5,14,8)  # Pico W antenna
    for p in parts:
        for (_,net),(dx,dy,w,h,d) in zip(p.pins,lands(p),strict=True):
            x,y=dx+p.xy[0],dy+p.xy[1]
            obstacle(x,y,w,h,net or -1,bool(d))
            if net:
                points[net].append((round(x*SCALE),round(y*SCALE),bool(d)))
    def search(net,a,b):
        x,y,thru=a
        tx,ty,through=b
        start=x+y*nx
        goal=tx+ty*nx
        queue=[]
        costs={}
        prev={}
        for z in ([0,plane] if thru else [0]):
            if occupied[start+z] in (0,net):
                costs[start+z]=0
                heappush(queue,(0,0,start+z))
        while queue and len(costs)<420000:
            _,g,k=heappop(queue)
            if costs[k]!=g:
                continue
            if k==goal or (through and k==goal+plane):
                path=[k]
                while k in prev:
                    k=prev[k]
                    path.append(k)
                return path
            turn=k-prev.get(k,k)
            for offset,cost in moves:
                q=k+offset
                if occupied[q] not in (0,net):
                    continue
                score=g+cost+(4 if turn and turn!=offset else 0)
                if score>=costs.get(q,10**9):
                    continue
                dx=abs(q%nx-tx)
                dy=abs(q%plane//nx-ty)
                heuristic=11*max(dx,dy)+5*min(dx,dy)
                costs[q]=score
                prev[q]=k
                heappush(queue,(score+heuristic,score,q))
            q=(k+plane)%(plane*2)
            if not no_via[k%plane] and occupied[q] in (0,net) and g+160<costs.get(q,10**9):
                costs[q]=g+160
                prev[q]=k
                dx=abs(q%nx-tx)
                dy=abs(q%plane//nx-ty)
                heappush(queue,(g+160+11*max(dx,dy)+5*min(dx,dy),g+160,q))

    tasks=[]
    for net,pts in points.items():
        linked=[pts[0]]
        for _ in range(len(pts)-1):
            length,a,b=min((dist(a[:2],b[:2]),a,b) for a in linked for b in pts if b not in linked)
            tasks.append((length,net,a,b))
            linked.append(b)
    lines, vias, failed=[],[],[]
    def xy(k):
        return k%nx/SCALE,k%plane//nx/SCALE
    urgent = ["SCL","SDA","DIR_RL","PWM_RR","DIR_RR","PWM_FR","DIR_FR"]
    def priority(t):
        length,net,*_=t
        if net.startswith("HOST_"): return (length*.4,net)
        if net=="GND" and length < 75: return (length*.35,net)
        return (length if net not in urgent else length*.23, net)
    for length,net,a,b in sorted(tasks, key=priority):
        path=search(net,a,b)
        if not path:
            failed.append((net,a,b))
            continue
        first=path[0]
        for i,k in enumerate(path):
            for u in range(-4,5):
                for v in range(-4,5):
                    if u*u+v*v<=8:
                        block(k+u+v*nx,net)
                    if u*u+v*v<=21:
                        no_via[k%plane+u+v*nx]=1
            if i==0:
                continue
            step=k-path[i-1]
            if abs(step)==plane:
                vias.append((net,*xy(k)))
                obstacle(*xy(k),.6,.6,net)
            elif i<len(path)-1 and step==path[i+1]-k:
                continue
            else:
                lines.append((net,k//plane+1,*xy(first),*xy(k),TRACE))
            first=k
    return lines,vias,failed
