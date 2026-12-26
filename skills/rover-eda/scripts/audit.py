"""Independent checks on the emitted layout, CSV BOM and locked interface."""
import csv
import json
from boards import board, HOST, HOLES, HEADER, WHEELS
from eprj import mil, ids

def require(condition,message):
    if not condition:
        raise ValueError(message)

def atoms(file,doc):
    active=False
    data={}
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        if not line:
            continue
        h,v=line.removesuffix("|").split("||",1)
        h=json.loads(h)
        if h["type"]=="DOCHEAD":
            active=json.loads(v)["docType"]==doc
        elif active:
            key=h["type"],h["id"]
            ticket=h["ticket"]
            if key not in data or ticket>data[key][0]:
                data[key]=ticket,json.loads(v) if v else None
    return {(kind,k):v for (kind,k),(_,v) in data.items() if v}

def verify(root,wifi):
    name="Dock" if wifi else "Core"
    size,holes,parts=board(wifi)
    pcb=atoms(root/name/"pcb"/(name+".epcb2"),"PCB")
    with (root/(name+"-BOM.csv")).open(encoding="utf-8-sig",newline="") as f:
        bom=list(csv.DictReader(f))
    require(len(bom)==len(parts),name+" BOM count")
    names={v["value"]:v["parentId"] for (t,k),v in pcb.items() if t=="ATTR" and v["key"]=="Designator"}
    require(set(names)=={p.ref for p in parts},name+" designators")
    pads={}
    for (t,k),v in pcb.items():
        if t=="PAD_NET":
            _,ref,num,pad=json.loads(k)
            require(pad=="pad"+num and (ref,num) not in pads, k)
            pads[ref,num]=v["padNet"]
    expected={}
    for p in parts:
        k=names[p.ref]
        comp=pcb["COMPONENT",k]
        if p.locked:
            require(comp["locked"] and (comp["x"],comp["y"])==tuple(map(mil,p.xy))
                    and comp["angle"]==0 and comp["layerId"]==1,name+" locked "+p.ref)
        require(any((b["Ref"],b["Part"],b["Footprint"],b["Qty"])==(p.ref,p.value,p.package,"1") for b in bom),"BOM "+p.ref)
        require(json.loads(comp["attrs"]["DeviceName"])["uuid"]==ids(p)[2],"device "+p.ref)
        for i,(_,net) in enumerate(p.pins,1):
            expected[k,str(i)]=net
    require(pads==expected,name+" PAD_NET mismatch")
    found={(v["centerX"],v["centerY"]) for (t,_),v in pcb.items() if t=="PAD" and v["locked"]
           and not v["plated"] and v["hole"]["width"]==mil(3.2)}
    require(found=={(mil(x),mil(y)) for x,y in HOLES},name+" locked holes")
    require(any(t=="POLY" and v["locked"] and v["layerId"]==11 and
                v["path"]==["R",0,mil(size[1]),mil(size[0]),mil(size[1]),0,0] for (t,_),v in pcb.items()),name+" outline")
    require(any(t=="LINE" for t,k in pcb),name+" no routing")
    def signals(ref):
        return tuple(net for pin,net in next(p for p in parts if p.ref==ref).pins)
    require(signals("J1")==HOST and parts[1].xy==HEADER,"J1")
    require(signals("U1")[:2]==(HOST[2:0:-1] if wifi else HOST[1:3]),"host crossover")
    if not wifi:
        require(signals("U2")[7:]==("SENSE_P","SH_N","SH_P") and
                signals("R1")==("SENSE_P","SH_P") and signals("R2")==("SENSE_N","SH_N"),"Kelvin")
        for i,w in enumerate(WHEELS):
            require(signals(f"J{6+i}")==("PWM_"+w,"DIR_"+w,"A_"+w,"B_"+w,"GND"),w)
    return {"components":len(parts),"pins":len(pads),"vias":sum(t=="VIA" for t,k in pcb),
            "traces":sum(t=="LINE" for t,k in pcb)}
