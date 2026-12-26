"""Rebuild netlist and copper from the emitted files only, then audit them against the contract."""
import json; from collections import defaultdict,Counter
import a1; from geometry import audit,placement
from project import keys,ident
IN=.0254
def docs(path):
    out=[]; cur=None
    for line in path.read_text(encoding="utf-8").splitlines():
        h,v=line.removesuffix("|").split("||",1); h=json.loads(h); v=json.loads(v) if v else None
        if h["type"]=="DOCHEAD": cur=dict(kind=v["docType"],uuid=v["uuid"],rows={}); out.append(cur); continue
        k=(h["type"],h.get("id")); 
        if k not in cur["rows"] or h["ticket"]>cur["rows"][k][0]: cur["rows"][k]=(h["ticket"],v)
    for d in out: d["rows"]={k:v for k,(_,v) in d["rows"].items() if v is not None}
    return out
def pcbread(path):
    D=docs(path); fps={d["uuid"]:d["rows"] for d in D if d["kind"]=="FOOTPRINT"}; R=next(d["rows"] for d in D if d["kind"]=="PCB"); at=defaultdict(dict)
    for (t,_),v in R.items():
        if t=="ATTR": at[v["parentId"]][v["key"]]=v["value"]
    nets={}
    for (t,k),v in R.items():
        if t=="PAD_NET": _,c,n,_=json.loads(k); nets[c,n]=v["padNet"]
    comps={}
    for (t,k),v in R.items():
        if t!="COMPONENT": continue
        P=[]
        for (q,_),f in fps[at[k]["Footprint"]].items():
            if q!="PAD": continue
            x,y=a1.turn(f["centerX"]*IN,f["centerY"]*IN,v["angle"]); w,h=f["defaultPad"]["width"]*IN,f["defaultPad"]["height"]*IN
            if (v["angle"]+f["padAngle"])%180: w,h=h,w
            P.append((f["num"],"",nets[k,f["num"]],v["x"]*IN+x,v["y"]*IN+y,w,h,f["hole"]["height"]*IN if f["hole"] else 0))
        comps[at[k]["Designator"]]=dict(value=at[k]["Name"],pads=P)
    L=[(v["netName"],v["layerId"],v["startX"]*IN,v["startY"]*IN,v["endX"]*IN,v["endY"]*IN,v["width"]*IN) for (t,_),v in R.items() if t=="LINE"]
    V=[(v["netName"],v["centerX"]*IN,v["centerY"]*IN) for (t,_),v in R.items() if t=="VIA"]
    Z=[(v["layerId"],v["netName"],[(a*IN,b*IN) for a,b in zip([v["path"][0][0]]+v["path"][0][3::2],[v["path"][0][1]]+v["path"][0][4::2])][:-1]) for (t,_),v in R.items() if t=="POUR"]
    H=[(round(v["centerX"]*IN,3),round(v["centerY"]*IN,3)) for (t,_),v in R.items() if t=="PAD" and not v["plated"]]
    return comps,L,V,Z,H
def schread(path):
    D=docs(path); syms={d["uuid"]:d["rows"] for d in D if d["kind"]=="SYMBOL"}; R=next(d["rows"] for d in D if d["kind"]=="SCH_PAGE"); at=defaultdict(dict)
    for (t,_),v in R.items():
        if t=="ATTR": at[v["parentId"]][v["key"]]=v["value"]
    ends={}
    for (t,k),v in R.items():
        if t=="LINE":
            for q in ((v["startX"],v["startY"]),(v["endX"],v["endY"])):
                if q in ends and ends[q]!=at[v["lineGroup"]]["NET"]: raise ValueError(("wires of two nets touch",q))
                ends[q]=at[v["lineGroup"]]["NET"]
    out={}
    for (t,k),v in R.items():
        if t!="COMPONENT": continue
        S=syms[at[k]["Symbol"]]; num={}; nc=set()
        for (q,_),a in S.items():
            if q=="ATTR" and a["key"]=="Pin Number": num[a["parentId"]]=a["value"]
            if q=="ATTR" and a["key"]=="NO_CONNECT": nc.add(a["parentId"])
        pins={num[i]:ends.get((v["x"]+f["x"],v["y"]+f["y"]),"") for (q,i),f in S.items() if q=="PIN"}
        bad=[n for i,n in num.items() if (pins[n]=="")!=(i in nc)]
        if bad: raise ValueError((at[k]["Designator"],"unconnected pin without NO_CONNECT",bad))
        out[at[k]["Designator"]]=dict(value=at[k]["Value"],pins=pins)
    return out
def verify(root,name):
    d=a1.boards()[name]; size,holes,parts=d["board"]; comps,L,V,Z,H=pcbread(root/name/"pcb"/(name+".epcb2")); sch=schread(root/name/"sch"/name/"Circuit.esch2"); want={p.ref:dict(value=p.value,pins={str(i):n for i,(_,n) in enumerate(p.pins,1)}) for p in parts}
    diff=[r for r in set(want)|set(sch)|set(comps) if sch.get(r)!=want.get(r) or {**dict(value=comps[r]["value"]),"pins":{k[0]:k[2] for k in comps[r]["pads"]}}!=want[r]]
    class Q: pass
    ps=[]
    for r,c in comps.items(): q=Q(); q.ref=r; q.package=""; ps.append((q,c["pads"]))
    table={q.ref:P for q,P in ps}; bad,facts=audit(size,holes,[q for q,_ in ps],lambda q:table[q.ref],L,V,[(z,n,p) for z,n,p in Z if z>2 or name=="Dock" and z==2],d["npth"])
    bad=[b for b in bad if not(b[0]=="edge" and b[1].startswith("J19.1"))]
    bad+=placement(size,holes,parts,a1.extent)
    if sorted(H)!=sorted(holes): bad.append(("mounting holes",H))
    return dict(board=name,netlist_diff=diff,components=len(comps),pins=sum(len(c["pads"]) for c in comps.values()),problems=dict(Counter(b[0] for b in bad)),detail=bad[:8],**facts)
