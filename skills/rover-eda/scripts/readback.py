"""Rebuild netlist and copper from the emitted files only, then audit them against the contract."""
import json
import csv
from collections import defaultdict,Counter
from dataclasses import replace
from math import isfinite
import boards
from geometry import RULE,audit,placement,ptseg,segseg,within
IN=.0254

def assembly(root,name):
    """Compare both device libraries, placed references, and the assembly list."""
    import project
    parts={p.ref:p for p in boards.boards()[name]["board"][2]}
    with (root/(name+"-BOM.csv")).open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    if len(rows)!=len(parts) or {row["Ref"] for row in rows}!=set(parts):
        raise ValueError(name+" BOM 位号或数量不符")
    for row in rows:
        p=parts[row["Ref"]]
        want=[p.value,p.package,p.lcsc,"yes" if p.fit else "no",*map(str,p.xy),str(p.angle),str(int(p.locked))]
        if [row[k] for k in ("Part","Footprint","LCSC","Fit","X_mm","Y_mm","Rotation","Locked")]!=want:
            raise ValueError(f"{name} {p.ref} BOM 型号、装配或位置不符")
    for f,kind in [(root/name/"pcb"/(name+".epcb2"),"PCB"),(root/name/"sch"/name/"Circuit.esch2","SCH_PAGE")]:
        data=docs(f)
        dev={d["uuid"]:d["rows"]["META","META"]["attributes"] for d in data if d["kind"]=="DEVICE"}
        at=defaultdict(dict)
        for (t,_),v in next(d["rows"] for d in data if d["kind"]==kind).items():
            if t=="ATTR": at[v["parentId"]][v["key"]]=v["value"]
        for attrs in at.values():
            if "Designator" not in attrs: continue
            p=parts[attrs["Designator"]]
            device=dev.get(attrs.get("Device"),{})
            merged={**device,**attrs}
            model=project.model_attrs(p)
            if (not device or merged.get("Add into BOM")!=("yes" if p.fit else "no")
                    or merged.get("Supplier Part","")!=p.lcsc):
                raise ValueError(f"{kind} {p.ref} 物料关联错误")
            if any(merged.get(k)!=model.get(k) for k in ("3D Model","3D Model Title","3D Model Transform","Height")):
                raise ValueError(f"{kind} {p.ref} 3D 模型、旋转或高度错误")
    return sum(p.fit for p in parts.values())
def sheet_coordinates(row):
    """Normalize the current editor's explicit y-up records to the generator's y-down space."""
    if not isinstance(row,dict) or row.get("yAxisDirection")!="up":
        return row
    out=dict(row)
    del out["yAxisDirection"]
    for field in ("y","startY","endY","dotY1","dotY2","referY","centerY"):
        if isinstance(out.get(field),(float,int)):
            out[field]=-out[field]
    if "points" in out:
        out["points"]=[dict(pt,y=-pt["y"]) for pt in out["points"]]
    return out

def docs(path):
    out=[]; cur=None
    for line in path.read_text(encoding="utf-8").splitlines():
        h,v=line.removesuffix("|").split("||",1); h=json.loads(h); v=json.loads(v) if v else None
        if h["type"]=="DOCHEAD": cur=dict(kind=v["docType"],uuid=v["uuid"],rows={}); out.append(cur); continue
        k=(h["type"],h.get("id")); 
        if k not in cur["rows"] or h["ticket"]>cur["rows"][k][0]: cur["rows"][k]=(h["ticket"],v)
    for d in out:
        sheet=d["kind"] in ("SCH_PAGE","SYMBOL")
        d["rows"]={k:(sheet_coordinates(v) if sheet else v) for k,(_,v) in d["rows"].items() if v is not None}
    return out
def stackup(rows):
    """Validate the actual enabled copper and top-to-bottom physical stack independently."""
    copper={1:"TOP",15:"SIGNAL",16:"SIGNAL",2:"BOTTOM"}
    stack=[1,361,15,362,16,363,2]
    layers={}
    physical=[]
    for (kind,key),v in rows.items():
        if kind=="LAYER":
            i=v["layerId"]
            if i!=json.loads(key)[1] or i in layers:
                raise ValueError(f"叠层 ID 冲突 {i}")
            layers[i]=v
        elif kind=="LAYER_PHYS":
            i=json.loads(key)[1]
            if i not in (3,4,5,6,7,8): physical.append((v["zIndex"],i,v))
    enabled={i:v["layerType"] for i,v in layers.items()
             if v["use"] and v["layerType"] in ("TOP","BOTTOM","SIGNAL","PLANE")}
    physical.sort(key=lambda item:item[0])
    order=[i for _,i,_ in physical]
    if enabled!=copper or order!=stack or len({z for z,_,_ in physical})!=len(stack):
        raise ValueError(f"Rover 必须为四层，启用铜层 {enabled}，实际叠层 {order}")
    for (_,i,v),nominal in zip(physical,(1.378,8.283,.598,41.929,.598,8.283,1.378)):
        if not abs(v["thickness"]-nominal)<.001:
            raise ValueError(f"叠层 {i} 厚度偏离 Rover 模板 {nominal} mil")
        if i not in copper and (layers.get(i,{}).get("layerType")!="SUBSTRATE" or v["material"]!="FR4"):
            raise ValueError(f"叠层 {i} 缺少 FR4 介质")
    return [i for i in order if i in copper]

def pour(v):
    paths=v["path"]
    if (v["pourType"]["pourType"]!="SOLID" or v["keepIsland"] or len(paths)!=1 or
            len(paths[0])<9 or paths[0][2]!="L" or paths[0][:2]!=paths[0][-2:]):
        raise ValueError(f"铺铜 {v['name']} 须使用闭合实心多边形并删除孤岛")
    coords=paths[0][:2]+paths[0][3:-2]
    if len(coords)%2 or not all(isinstance(x,(int,float)) and isfinite(x) for x in coords):
        raise ValueError(f"铺铜 {v['name']} 坐标无效")
    return v["layerId"],v["netName"],[(x*IN,y*IN) for x,y in zip(coords[::2],coords[1::2])]

def check_copper(rows,name,d,zones):
    """Compare closed edges independently of polygon winding and the starting vertex."""
    def boundary(item):
        layer,net,pts=item
        rounded=[(round(x,4),round(y,4)) for x,y in pts]
        edges=sorted(tuple(sorted(edge)) for edge in zip(rounded,rounded[1:]+rounded[:1]))
        return layer,net,tuple(edges)
    w,h=d["board"][0]
    outline=d.get("outline",[(.5,.5),(w-.5,.5),(w-.5,h-.5),(.5,h-.5)])
    expected=d["zones"]+[(z,n,outline) for z,n in d["pours"]]
    if Counter(map(boundary,zones))!=Counter(map(boundary,expected)):
        raise ValueError(f"{name} 铺铜的层号、网络、数量或边界与 Rover 定义不符")
    regions=[]
    for (kind,key),v in rows.items():
        if kind=="LINE" and v["layerId"] not in (1,2):
            raise ValueError(f"{name} 走线 {key} 侵入内层或非信号层")
        if kind=="VIA" and v["viaType"]!="NORMAL":
            raise ValueError(f"{name} 过孔 {key} 不是普通通孔")
        if kind=="REGION":
            paths=v["path"]
            if (v["regionType"]!="PROHIBIT" or not {"TRACK","COPPER","VIA"}<=set(v["prohibitType"])
                    or len(paths)!=1 or paths[0][:1]!=["R"] or paths[0][5:]!=[0,0]):
                raise ValueError(f"{name} 禁布区 {key} 未完整限制走线、过孔和铺铜")
            regions.append((v["layerId"],*(round(x*IN,4) for x in paths[0][1:5])))
    required=[(z,x,y,w,h) for zs,x,y,w,h,_ in boards.REGIONS[name] for z in zs]
    if sorted(regions)!=sorted(required):
        raise ValueError(f"{name} 禁布区位置或层号不符")

def check_mechanics(rows,name,d):
    w,h=d["board"][0]
    outlines=[v for (t,_),v in rows.items() if t=="POLY" and v["polyType"]=="BOARD_OUTLINE"]
    if len(outlines)!=1 or outlines[0]["layerId"]!=11 or not outlines[0]["locked"]:
        raise ValueError(f"{name} 需要唯一且锁定的板框")
    path=outlines[0]["path"]
    if path[:1]!=["R"] or [round(v*IN,4) for v in path[1:]]!=[0,h,w,h,0,2]:
        raise ValueError(f"{name} 板框位置、尺寸或圆角错误")
    holes=[]
    for (t,k),v in rows.items():
        if t!="PAD": continue
        hole=v.get("hole") or {}
        if (v["layerId"]!=12 or v["plated"] or not v["locked"] or hole.get("holeType")!="ROUND"
                or hole["width"]!=hole["height"] or round(hole["height"]*IN,4)!=3.2):
            raise ValueError(f"{name} 安装孔 {k} 必须为锁定的 3.2 mm 非金属化圆孔")
        holes.append((round(v["centerX"]*IN,4),round(v["centerY"]*IN,4)))
    if sorted(holes)!=sorted(d["board"][1]):
        raise ValueError(f"{name} 安装孔位置错误 {holes}")
    return holes

def pcbread(path,name,d):
    D=docs(path); fps={d["uuid"]:d["rows"] for d in D if d["kind"]=="FOOTPRINT"}; R=next(d["rows"] for d in D if d["kind"]=="PCB"); at=defaultdict(dict)
    for (t,_),v in R.items():
        if t=="ATTR": at[v["parentId"]][v["key"]]=v["value"]
    stack=stackup(R)
    H=check_mechanics(R,name,d)
    Z=[pour(v) for (t,_),v in R.items() if t=="POUR"]
    check_copper(R,name,d,Z)
    nets={}
    for (t,k),v in R.items():
        if t=="PAD_NET": _,c,n,local=json.loads(k); nets[c,n,local]=v["padNet"]
    comps={}; pad_types={}; npth=[]
    for (t,k),v in R.items():
        if t!="COMPONENT": continue
        ref=at[k]["Designator"]
        if v["layerId"]!=1 or v["angle"]%90 or ref in comps:
            raise ValueError(f"{ref} 位号重复或非 Rover 顶层正交放置")
        P=[]
        for (q,local),f in fps[at[k]["Footprint"]].items():
            if q=="FILL" and f["layerId"]==12:
                paths=f["path"]
                if len(paths)!=1 or paths[0][:1]!=["CIRCLE"] or len(paths[0])!=4:
                    raise ValueError(f"{ref} 无法识别定位孔形状")
                _,x,y,r=paths[0]
                x,y=boards.turn(x,y,v["angle"])
                npth.append((round((v["x"]+x)*IN,4),round((v["y"]+y)*IN,4),round(2*r*IN,4)))
            if q!="PAD": continue
            num=f["num"]
            if (k,num,local) not in nets:
                raise ValueError(f"{ref}.{num} 缺少匹配的 PAD_NET")
            if (not f["plated"] or f["layerId"]!=(12 if f["hole"] else 1) or f["padAngle"]%90
                    or f["padOffsetX"] or f["padOffsetY"] or f["specialPad"]):
                raise ValueError(f"{ref}.{num} 焊盘层、镀孔或形状不符")
            pad_types[ref+"."+num]=f["defaultPad"]["padType"]
            x,y=boards.turn(f["centerX"]*IN,f["centerY"]*IN,v["angle"]); w,h=f["defaultPad"]["width"]*IN,f["defaultPad"]["height"]*IN
            if f["hole"]:
                hole=f["hole"]
                if (hole["holeType"] not in ("SLOT","ROUND") or hole["height"]<=0
                        or min(w-hole["width"]*IN,h-hole["height"]*IN)/2<RULE["ring"]-1e-6):
                    raise ValueError(f"{ref}.{num} 孔形错误或焊环过窄")
            if (v["angle"]+f["padAngle"])%180: w,h=h,w
            P.append((num,"",nets.pop((k,num,local)),v["x"]*IN+x,v["y"]*IN+y,w,h,f["hole"]["height"]*IN if f["hole"] else 0))
        comps[ref]=dict(value=at[k]["Name"],pads=P,xy=(v["x"]*IN,v["y"]*IN),angle=v["angle"],locked=v["locked"])
    if nets: raise ValueError(f"多余的 PAD_NET {next(iter(nets))}")
    if sorted(npth)!=sorted(d["npth"]): raise ValueError(f"{name} 封装定位孔不符 {npth}")
    L=[(v["netName"],v["layerId"],v["startX"]*IN,v["startY"]*IN,v["endX"]*IN,v["endY"]*IN,v["width"]*IN) for (t,_),v in R.items() if t=="LINE"]
    V=[(v["netName"],v["centerX"]*IN,v["centerY"]*IN,v["holeDiameter"]*IN,v["viaDiameter"]*IN) for (t,_),v in R.items() if t=="VIA"]
    return comps,L,V,Z,H,pad_types,stack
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

def split_crossings(lines,zones,power):
    """Review only. Look for connected L4 runs over both L3 rail polygons, before fill."""
    rails=[(n,p) for z,n,p in zones if z==16 and n in ("3V3","5V")]
    if len({n for n,_ in rails})<2: return []

    def crosses_interior(a,b,poly):
        # Split the centreline at every polygon edge, including concave corners.
        # Midpoints on a boundary alone do not count as traversing the plane.
        x,y=a
        dx,dy=b[0]-x,b[1]-y
        cuts={0.,1.}
        edges=list(zip(poly,poly[1:]+poly[:1]))
        for (u,v),(s,t) in edges:
            ex,ey=s-u,t-v
            det=dx*ey-dy*ex
            if abs(det)<1e-12: continue
            along=((u-x)*ey-(v-y)*ex)/det
            edge=((u-x)*dy-(v-y)*dx)/det
            if 0<along<1 and -1e-9<=edge<=1+1e-9: cuts.add(along)
        cuts=sorted(cuts)
        for lo,hi in zip(cuts,cuts[1:]):
            mid=(lo+hi)/2
            p=x+dx*mid,y+dy*mid
            if within(poly,*p) and min(ptseg(*p,*c,*d) for c,d in edges)>1e-5:
                return True
        return False

    # Keep disconnected stretches of one net separate when it changes layers.
    runs=defaultdict(list)
    for net,z,x,y,u,v,width in lines:
        if z!=2 or not net or net in power or (x,y)==(u,v): continue
        a,b=(x,y),(u,v)
        over={n for n,p in rails if crosses_interior(a,b,p)}
        connected=[(a,b,width)]
        for segments,seen in runs[net][:]:
            if any(segseg(a,b,c,d)<=(width+w)/2 for c,d,w in segments):
                runs[net].remove((segments,seen))
                connected.extend(segments)
                over.update(seen)
        runs[net].append((connected,over))
    return sorted(net for net,groups in runs.items() if any(len(seen)>1 for _,seen in groups))

def verify(root,name):
    d=boards.boards()[name]; size,_,parts=d["board"]
    comps,L,V,Z,holes,pad_types,stack=pcbread(root/name/"pcb"/(name+".epcb2"),name,d)
    sch=schread(root/name/"sch"/name/"Circuit.esch2")
    want={p.ref:dict(value=p.value,pins={str(i):n for i,(_,n) in enumerate(p.pins,1)}) for p in parts}
    pcb={r:dict(value=c["value"],pins={k[0]:k[2] for k in c["pads"]}) for r,c in comps.items()}
    diff=sorted(r for r in set(want)|set(sch)|set(pcb) if not sch.get(r)==pcb.get(r)==want.get(r))
    placed=[replace(p,xy=comps[p.ref]["xy"],angle=comps[p.ref]["angle"]) for p in parts if p.ref in comps]
    bad,facts=audit(size,holes,placed,lambda p:comps[p.ref]["pads"],L,V,
                    [item for item in Z if item[0] in (15,16)],d["npth"],pad_types=pad_types,
                    regions=boards.REGIONS[name])
    bad+=placement(size,holes,placed,boards.extent)
    for p in parts:
        c=comps.get(p.ref)
        if p.locked and c and (not c["locked"] or c["angle"]!=p.angle or any(abs(x-y)>.0001 for x,y in zip(c["xy"],p.xy))):
            bad.append(("locked component",p.ref))
    return dict(board=name,netlist_diff=diff,components=len(comps),pins=sum(len(c["pads"]) for c in comps.values()),
                layers=len(stack),stackup=stack,pours=len(Z),split_crossings=split_crossings(L,Z,d["power"]),
                problems=dict(Counter(b[0] for b in bad)),detail=bad[:8],**facts)
