"""Deterministic EasyEDA Pro 4.1 folder projects, generated from board contracts."""
import csv
import json
import uuid
from pathlib import Path
from boards import board, lands

def uid(*fields):
    return uuid.uuid5(uuid.NAMESPACE_URL, "rover-a0/" + "/".join(map(str,fields))).hex[:16]

def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))

def mil(v):
    return round(v / .0254, 4)

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")

def json_file(path, data):
    write(path, json.dumps(data, indent=2, ensure_ascii=False)+"\n")

class Stream:
    def __init__(self):
        self.lines = []

    def doc(self, kind, id_, title, **meta):
        self.ticket = 0
        self.add("DOCHEAD", None, docType=kind, uuid=id_, client=uid("client"), editVersion="2.3.0")
        self.add("META", "META", title=title, source="", **meta)

    def add(self, kind, id_=None, **body):
        self.ticket += 1
        head = dict(type=kind, ticket=self.ticket)
        if kind != "DOCHEAD":
            head["id"] = id_ or "e"+str(self.ticket)
        self.lines.append(dump(head)+"||"+dump(body)+"|")
        return head.get("id")

    def save(self, path):
        write(path, "\n".join(self.lines)+"\n")

def ids(p):
    return (uid("sym", p.package, str([i for i,(_,net) in enumerate(p.pins) if not net]), *[k for k,_ in p.pins]), uid("fp",p.package),
            uid("device",p.package,p.value,*[k for k,_ in p.pins]))

def common(p):
    sym,fp,_ = ids(p)
    return {"Symbol":sym, "Footprint":fp, "Name":p.value, "Value":p.value,
            "Add into BOM":"yes", "Convert to PCB":"yes", "Manufacturer Part":p.value}

def attrs(p):
    result = {}
    for kind, key, name in zip(["Symbol","Footprint","Device"],ids(p),[p.value,p.package,p.value]):
        result[kind+"Name"] = dump(dict(name=name,uuid=key,source=""))
        result[kind+"s"] = "[]"
    return result

def font(size=7,align="LEFT_MIDDLE"):
    return dict(rotation=0,color=None,fillColor=None,fontFamily=None,fontSize=size,
                underline=False,italic=False,fontWeight=False,strikeout=False,align=align)

def attr(s, parent, k, val, x=None, y=None, align="LEFT_MIDDLE", **extra):
    s.add("ATTR",parentId=parent,key=k,value=val,keyVisible=False,valueVisible=x is not None,
          x=x,y=y,zIndex=s.ticket,locked=False,**font(7,align),**extra)

def pins(p):
    count = (len(p.pins)+1)//2
    for i,(name,net) in enumerate(p.pins):
        sign = -1 if i < count else 1
        row = i if sign < 0 else len(p.pins)-1-i
        yield str(i+1), name, net, sign, 10*row

def symbol(s,p):
    sym,_,_ = ids(p)
    s.doc("SYMBOL",sym,p.value,docType=2,description="",tags=[])
    s.add("CANVAS","CANVAS",originX=0,originY=0)
    h = (len(p.pins)+1)//2*10
    s.add("PART","-1",title="",BBOX=[-60,-10,60,h])
    s.add("RECT",partId="-1",dotX1=-50,dotX2=50,dotY1=-10,dotY2=h,
          radiusX=0,radiusY=0,rotation=0,zIndex=1,locked=False,strokeColor=None,
          strokeStyle="SOLID",fillColor=None,strokeWidth=1,fillStyle="NONE")
    for num,name,net,side,y in pins(p):
        pin = s.add("PIN",partId="-1",display=True,locked=False,zIndex=s.ticket,x=60*side,
                    y=y,length=10,rotation=0 if side<0 else 180,color=None,pinShape="NONE")
        align = "LEFT_MIDDLE" if side<0 else "RIGHT_MIDDLE"
        attr(s,pin,"Pin Name",name,side*45,y,align,partId="-1")
        attr(s,pin,"Pin Number",num,side*55,y-4,"CENTER_MIDDLE",partId="-1")
        attr(s,pin,"Pin Type","Undefined",partId="-1")
        if not net:
            attr(s,pin,"NO_CONNECT","yes",partId="-1")

def component_id(p):
    # A leading alphabetic run can become a non-default Channel ID prefix in 4.1.
    return "1"+uid("part",p.ref)[1:]

def component_sch(s,p,x,y,idx):
    k = component_id(p)
    s.add("COMPONENT",k,partId="-1",x=x,y=y,rotation=0,isMirror=False,attrs=attrs(p),zIndex=s.ticket)
    for key,val in {"Device":ids(p)[2], "Unique ID":f"gge{idx}", "Designator":p.ref, **common(p)}.items():
        pos = {"Designator":(x-50,y-20),"Name":(x-28,y-20)}.get(key,())
        attr(s,k,key,val,*pos)
    for num,name,net,side,dy in pins(p):
        if not net:
            continue
        w=s.add("WIRE",zIndex=s.ticket)
        s.add("LINE",lineGroup=w,startX=x+60*side,startY=y+dy,endX=x+85*side,endY=y+dy,
              strokeColor=None,strokeWidth=None,strokeStyle=None,fillStyle=None,fillColor=None)
        attr(s,w,"NET",net,x+85*side,y+dy,"RIGHT_MIDDLE" if side<0 else "LEFT_MIDDLE")

def setup_pcb(s):
    s.add("CANVAS","CANVAS",originX=0,originY=0,unit="mm",gridXSize=5,gridYSize=5,
          snapXSize=1,snapYSize=1,gridType="GRID",multiGridType="NONE",highlightValue=.5,layerBrightness="NORMAL")
    layers="TOP BOTTOM TOP_SILK BOT_SILK TOP_SOLDER_MASK BOT_SOLDER_MASK TOP_PASTE_MASK BOT_PASTE_MASK TOP_ASSEMBLY BOT_ASSEMBLY OUTLINE MULTI DOCUMENT MECHANICAL".split()
    for i,l in [*enumerate(layers,1),(47,"HOLE"),(48,"COMPONENT_SHAPE")]:
        color={1:"#FF3333",2:"#3366FF",3:"#FFDD44",11:"#FF55CC"}.get(i,"#999999")
        s.add("LAYER",dump(["LAYER",i]),layerType=l,layerName=l,layerId=i,use=True,show=True,
              locked=False,activeColor=color,activateTransparency=1,inactiveColor=color,inactiveTransparency=.5)
    s.add("ACTIVE_LAYER","ACTIVE_LAYER",layerId=1)

def pad(s,num,x,y,w,h,d,plated=True):
    s.add("PAD","pad"+num,groupId=0,layerId=12 if d else 1,locked=not plated,zIndex=s.ticket,
          netName="",num=num if plated else "",centerX=mil(x),centerY=mil(y),padAngle=0,
          hole=dict(holeType="ROUND",width=mil(d),height=mil(d)) if d else None,
          defaultPad=dict(padType="ELLIPSE",width=mil(w),height=mil(h)) if d and (num!="1" or not plated)
                     else dict(padType="RECT",width=mil(w),height=mil(h),radius=0),
          specialPad=[],padOffsetX=0,padOffsetY=0,relativeAngle=0,plated=plated,padType="NORMAL",
          topSolderExpansion=None,bottomSolderExpansion=None,topPasteExpansion=None,
          bottomPasteExpansion=None,connectMode=None,spokeSpace=None,spokeWidth=None,spokeAngle=None,padLen=0)

def pcb_text(s,x,y,**data):
    s.add("ATTR" if "key" in data else "STRING",layerId=3,locked=False,zIndex=s.ticket,
          groupId=0,x=x,y=y,fontFamily="default",fontSize=36,strokeWidth=6,bold=False,italic=False,
          origin="CENTER_MIDDLE",angle=0,reverse=False,expansion=0,mirror=False,**data)

def outline(s,x,y,w,h,board_edge):
    s.add("POLY",groupId=0,layerId=11 if board_edge else 48,locked=board_edge,zIndex=s.ticket,
          netName="",width=5,path=["R",mil(x),mil(y),mil(w),mil(h),0,0],
          polyType="BOARD_OUTLINE" if board_edge else "NORMAL")

def footprint(s,p):
    s.doc("FOOTPRINT",ids(p)[1],p.package,description="A0 / verify before fabrication",tags=[])
    s.add("CANVAS","CANVAS",originX=0,originY=0,unit="mm",gridXSize=5,gridYSize=5,
          snapXSize=1,snapYSize=1,gridType="NONE",multiGridType="NONE",highlightValue=.5,layerBrightness="NORMAL")
    pads=lands(p)
    for i,item in enumerate(pads,1):
        pad(s,str(i),*item)
    a=max(abs(x)+w/2 for x,y,w,h,d in pads)+.25
    b=max(abs(y)+h/2 for x,y,w,h,d in pads)+.25
    outline(s,-a,b,a*2,b*2,False)

def component_pcb(s,p,idx):
    k=component_id(p)
    x,y=map(mil,p.xy)
    s.add("COMPONENT",k,groupId=0,layerId=1,locked=p.locked,zIndex=s.ticket,x=x,y=y,
          angle=0,attrs={"Unique ID":f"gge{idx}","Channel ID":f"$1I{idx}","DeviceName":attrs(p)["DeviceName"]},footprintPrimitives=True)
    for key,val in {"Designator":p.ref,"Footprint":ids(p)[1],"Device":ids(p)[2],"Name":p.value}.items():
        show=key=="Designator"
        offset=max(abs(b)+h/2 for a,b,w,h,d in lands(p))+1.1
        pcb_text(s,x if show else None,y-mil(offset) if show else None,parentId=k,
                 key=key,value=val,keyVisible=False,valueVisible=show)
    for i,(_,net) in enumerate(p.pins,1):
        s.add("PAD_NET",dump(["PAD_NET",k,str(i),"pad"+str(i)]),padNet=net,padLen=None)

def generate(root,wifi):
    size,holes,parts=board(wifi)
    name="Dock" if wifi else "Core"
    folder=root/name
    b,sch,page,pcb=[uid(name,t) for t in ("board","sch","page","pcb")]
    profile=dict(boards={b:dict(uuid=b,title=name,zIndex=1)},
                 schematics={sch:dict(uuid=sch,name=name,board=b,source="")},
                 sheets={page:dict(uuid=page,title="Circuit",schematic_uuid=sch,zIndex=1,source="")},
                 pcbs={pcb:dict(uuid=pcb,title=name,board=b,parent_uuid="",source="")},
                 panels={},blockSymbols={},simSchematics={},simulations={})
    json_file(folder/(name+".eprj3"),dict(name=name,format="folder",profile=profile,
              config=dict(defaultSheet=page,settings={}),boards=[],ticket=1,g_ticket=1))
    cfg=Stream()
    cfg.doc("SCH",sch,name,board=b,zIndex=1)
    cfg.save(folder/"sch"/name/(name+".ecfg"))
    schematic,layout=Stream(),Stream()
    used=set()
    for p in parts:
        sym,fp,dev=ids(p)
        if sym not in used:
            symbol(schematic,p)
        for s in (schematic,layout):
            if fp not in used:
                footprint(s,p)
            if dev not in used:
                s.doc("DEVICE",dev,p.value,tags=[],images=[],
                      attributes={"Designator":p.ref.rstrip("0123456789")+"?",**common(p)})
        used.update([sym,fp,dev])
    schematic.doc("SCH_PAGE",page,"Circuit",schematic=sch,zIndex=1)
    schematic.add("CANVAS","CANVAS",originX=0,originY=0)
    schematic.add("TEXT",x=10,y=5,zIndex=1,value="ROVER  /  "+name.upper()+"    +    A0   ·   ENGINEERING SAMPLE",**font(14))
    layout.doc("PCB",pcb,name,board=b,parent="",zIndex=1)
    setup_pcb(layout)
    outline(layout,0,size[1],*size,True)
    for i,(x,y) in enumerate(holes,1):
        pad(layout,"H"+str(i),x,y,3.2,3.2,3.2,False)
    for net in sorted(set(net for p in parts for _,net in p.pins)):
        layout.add("NET",dump(["NET",net]),netType=None,specialColor=None,retLine=True,
                   differentialName=None,isPositiveNet=False,equalLengthGroupName=None)
    heights=[70]*(2 if wifi else 5)
    for p in parts:
        col=heights.index(min(heights))
        component_sch(schematic,p,160+310*col,heights[col],parts.index(p)+1)
        heights[col]+=((len(p.pins)+1)//2)*10+60
        component_pcb(layout,p,parts.index(p)+1)
    from route import route
    lines,vias,failed=route(size,holes,parts,wifi)
    print(name, len(lines), "traces,", len(vias), "vias, unresolved", failed, flush=True)
    if failed:
        raise ValueError("Routing incomplete: "+repr(failed))
    for net,layer,x,y,ex,ey,width in lines:
        layout.add("LINE",groupId=0,layerId=layer,locked=False,zIndex=layout.ticket,netName=net,
                   startX=mil(x),startY=mil(y),endX=mil(ex),endY=mil(ey),width=mil(width))
    for net,x,y in vias:
        layout.add("VIA",groupId=0,locked=False,netName=net,ruleName="",centerX=mil(x),
                   centerY=mil(y),holeDiameter=mil(.3),viaDiameter=mil(.6),viaType="NORMAL",
                   topSolderExpansion=None,bottomSolderExpansion=None)
    schematic.save(folder/"sch"/name/"Circuit.esch2")
    layout.save(folder/"pcb"/(name+".epcb2"))
    with (root/(name+"-BOM.csv")).open("w",encoding="utf-8-sig",newline="") as f:
        out=csv.writer(f)
        out.writerow(["Ref","Part","Footprint","Qty","X_mm","Y_mm","Locked"])
        for p in parts:
            out.writerow([p.ref,p.value,p.package,1,*p.xy,int(p.locked)])
    return folder/(name+".eprj3")


