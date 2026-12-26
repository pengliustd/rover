"""Re-route the Rover boards and save the copper, only when the independent audit is clean."""
import json
import boards
from copper import strengthen
from geometry import audit,placement
from router import Board

def fixed_copper_errors(name,d):
    """Check hand-drawn copper before pathfinding. The router will complete open nets."""
    size,holes,parts=d["board"]
    tracks,vias=d["hand"]
    lines=[(net,z,*a,*b,w) for net,z,w,pts in tracks for a,b in zip(pts,pts[1:])]
    bad,_=audit(size,holes,parts,boards.pads,lines,vias,[],d["npth"],regions=boards.REGIONS[name])
    return [item for item in bad if item[0] not in ("open","floating copper","floating via")]

def solve(name,log=True):
    d=boards.boards()[name]; size,holes,parts=d["board"]; zones=d.get("route_zones") or d["zones"]; t,v=d["hand"]
    bad=placement(size,holes,parts,boards.extent)
    if bad: raise ValueError(f"{name} 布局有冲突：{bad[:6]}")
    bad=fixed_copper_errors(name,d)
    if bad: raise ValueError(f"{name} 固定走线或焊盘有冲突：{bad[:6]}")
    b=Board(size,holes,parts,boards.pads,zones,d["npth"],t,v,d["links"],d["joins"],d["keepout"]); clash,failed=b.run(d["planes"],log=log); lines,vias=b.copper()
    if clash or failed: raise ValueError(f"{name} 未布通 {failed} 冲突 {clash}")
    lines,vias,extra=strengthen(size,holes,parts,boards.pads,d["npth"],zones,lines,vias,(t,v),d["power"],d["bulk"],d["pitch"])
    bad,facts=audit(size,holes,parts,boards.pads,lines,vias,zones,d["npth"],regions=boards.REGIONS[name])
    if bad: raise ValueError(f"{name} 独立检查未通过：{bad[:6]}")
    return dict(contract=boards.fingerprint(name),lines=[[n,z,*(round(q,4) for q in r)] for n,z,*r in lines],vias=[[n,round(x,4),round(y,4)] for n,x,y in vias]),{**facts,**extra}

def save(log=True):
    out={}
    for name in boards.boards():
        out[name],facts=solve(name,log); print(name,facts,flush=True)
    boards.LAYOUT.parent.mkdir(exist_ok=True)
    boards.LAYOUT.write_text("{\n"+",\n".join(f'{json.dumps(n)}: {{"contract":{json.dumps(d["contract"])},\n"lines":[\n'+",\n".join(json.dumps(r,separators=(",",":")) for r in d["lines"])+'],\n"vias":[\n'+",\n".join(json.dumps(r,separators=(",",":")) for r in d["vias"])+"]}" for n,d in out.items())+"\n}\n",encoding="utf-8",newline="\n")
