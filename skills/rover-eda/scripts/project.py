"""EasyEDA Pro 4.1 folder project writer for both boards: stackup, pours, rules, grouped schematic, silkscreen."""
import csv,json,uuid
from pathlib import Path
from math import hypot
import boards
import g0
import step_models
from eprj import Stream,dump,mil,write,json_file,font

LIB=json.loads((Path(__file__).resolve().parents[1]/"references/models.json").read_bytes())
def model_attrs(p):
    key=step_models.model(p)
    if not key: return {}
    ref=LIB["models"][key]
    return {"3D Model":ref["uuid"]+"|"+LIB["library"],"3D Model Title":ref["title"],
            "3D Model Transform":ref["transform"],"Height":f"{step_models.height(p)}mm"}

# Keep the legacy UUID namespace stable so the editor can track existing objects.
def uid(*f): return uuid.uuid5(uuid.NAMESPACE_URL,"rover-a1/"+"/".join(map(str,f))).hex[:16]
def ident(p): return "1"+uid("part",p.ref)[1:]          # numeric first digit, see case E01
def kind(p):
    v=p.value
    if p.package in("TP15","OPT0603"): return "T"
    if p.ref.startswith("JP"): return "JP"
    if p.ref.startswith("RN") or len(p.pins)!=2 or p.ref[0] in "JU": return "BOX"
    return "LED" if p.ref.startswith("LED") else "FB" if p.ref.startswith("FB") else p.ref[0]
def keys(p):
    nc=[i for i,(_,n) in enumerate(p.pins) if not n]; names=[k for k,_ in p.pins]; k=kind(p)
    sym=uid("sym",p.ref if p.ref=="U1" else k,p.package if k=="BOX" else "",nc,names)
    return sym,uid("fp",p.package),uid("dev",p.package,p.value,sym,p.lcsc,p.fit)
def common(p):
    sym,fp,_=keys(p); d={"Symbol":sym,"Footprint":fp,"Name":p.value,"Value":p.value,"Manufacturer Part":p.value,
       "Add into BOM":"yes" if p.fit else "no","Convert to PCB":"yes"}
    if p.lcsc:
        dev=LIB["devices"][p.lcsc]
        d.update({"Supplier":"LCSC","Supplier Part":p.lcsc,"Manufacturer Part":dev["mpn"],"Manufacturer":dev["manufacturer"]})
    return d
def links(p):
    out={}
    for k,key,name in zip(("Symbol","Footprint","Device"),keys(p),(p.value,p.package,p.value)):
        out[k+"Name"]=dump(dict(name=name,uuid=key,source="")); out[k+"s"]="[]"
    return out

# ---------------------------------------------------------------- schematic
def mcu_sides(p):
    """Group by function and maintain equal column heights when the pin map changes."""
    index={net:i for i,(_,net) in enumerate(p.pins,1) if net}
    left=[11,13,64,12,14,63,15,16,17,25]
    for pair in (("PWM","DIR"),("ENC_{}_A","ENC_{}_B")):
        for w in boards.WHEELS:
            for name in pair:
                left.append(index["M_"+(name.format(w) if "{}" in name else name+"_"+w)])
    left.extend(index[n] for n in ("MOTOR_EN_N","PWM_OE_N"))
    right=[index[n] for n in ("CAN1_TX","CAN1_RX","CAN2_TX","CAN2_RX","M_HOST_TX","M_HOST_RX",
           "M_UA_TX","M_UA_RX","M_UB_TX","M_UB_RX","IMU_SCK","IMU_MISO","IMU_MOSI","IMU_CS",
           "IMU_INT","I2C_SCL","I2C_SDA","INA_ALERT","USB_DM","USB_DP","SWDIO","SWCLK","LED_RUN","LED_ERR")]
    nc=sorted(g0.FREE)
    if sorted(left+right+nc)!=list(range(1,101)):
        raise ValueError("MCU 符号未逐一覆盖全部引脚")
    return left+nc[:50-len(left)],right+nc[50-len(left):]

def sides(p):
    n=len(p.pins)
    if p.ref=="U1" and p.package=="LQFP100":
        return mcu_sides(p)
    if p.ref[0]=="J" and p.package!="USBC16": return list(range(1,n+1)),[]
    h=(n+1)//2; return list(range(1,h+1)),list(range(n,h,-1))
def hot(p):
    """pin number -> (x,y,side) in symbol units, page y grows downward"""
    if kind(p)=="BOX":
        L,R=sides(p); return {**{i:(-70,10*k,-1) for k,i in enumerate(L)},**{i:(70,10*k,1) for k,i in enumerate(R)}}
    return {1:(-30,0,-1)} if len(p.pins)==1 else {1:(-30,0,-1),2:(30,0,1)}
def attr(s,parent,k,val,x=None,y=None,align="LEFT_MIDDLE",size=7,**e):
    s.add("ATTR",parentId=parent,key=k,value=val,keyVisible=False,valueVisible=x is not None,x=x,y=y,zIndex=s.ticket,locked=False,**font(size,align),**e)
def poly(s,pts,closed=False,**e):
    s.add("POLY",locked=False,zIndex=s.ticket,points=[dict(x=x,y=y) for x,y in pts],closed=closed,strokeColor=None,strokeStyle=None,
          fillColor="",strokeWidth=None,fillStyle=None,startShape=None,endShape=None,**e)
def rect(s,x,y,u,v,width=1,color=None,**e):
    s.add("RECT",dotX1=x,dotY1=y,dotX2=u,dotY2=v,radiusX=0,radiusY=0,rotation=0,zIndex=s.ticket,locked=False,strokeColor=color,
          strokeStyle="SOLID",fillColor=None,strokeWidth=width,fillStyle="NONE",**e)
def symbol(s,p):
    k=kind(p); H=hot(p); s.doc("SYMBOL",keys(p)[0],p.value if k=="BOX" else k,docType=2,description="",tags=[]); s.add("CANVAS","CANVAS",originX=0,originY=0)
    low=max(y for _,y,_ in H.values()); s.add("PART","-1",title="",BBOX=[min(x for x,*_ in H.values()),-12,max(30,max(x for x,*_ in H.values())),low+12]); q=dict(partId="-1")
    if k=="BOX": rect(s,-60,-10,60,low+10,**q)
    if k in("R","FB"): rect(s,-14,-5,14,5,**q)
    if k=="F": rect(s,-14,-5,14,5,**q); poly(s,[(-14,0),(14,0)],**q)
    if k=="C": poly(s,[(-3,-9),(-3,9)],**q); poly(s,[(3,-9),(3,9)],**q)
    if k=="L":
        for x in (-15,-5,5): s.add("ARC",locked=False,zIndex=s.ticket,startX=x,startY=0,referX=x+5,referY=-5,endX=x+10,endY=0,strokeColor=None,strokeStyle=None,fillColor="",strokeWidth=None,fillStyle=None,**q)
    if k in("D","LED"):
        poly(s,[(7,-7),(7,7),(-6,0)],True,**q); poly(s,[(-6,-7),(-6,7)],**q)
        if k=="LED": poly(s,[(-2,-9),(-7,-15)],**q); poly(s,[(3,-9),(-2,-15)],**q)
        else: poly(s,[(-6,-7),(-9,-9)],**q); poly(s,[(-6,7),(-3,9)],**q)
    if k=="JP": poly(s,[(-10,0),(-6,-8),(8,-8)],**q)
    if k=="T": s.add("CIRCLE",centerX=-14,centerY=0,radius=4,strokeColor=None,strokeStyle=None,fillColor="",strokeWidth=None,fillStyle=None,zIndex=s.ticket,locked=False,**q)
    reach={"BOX":10,"C":27,"D":24,"LED":24,"JP":20,"T":12,"L":15}.get(k,16)
    for i,(x,y,side) in sorted(H.items()):
        name,net=p.pins[i-1]
        pin=s.add("PIN",display=True,locked=False,zIndex=s.ticket,x=x,y=y,length=reach,rotation=0 if side<0 else 180,color=None,pinShape="NONE",**q)
        show=k=="BOX"; al="LEFT_MIDDLE" if side<0 else "RIGHT_MIDDLE"
        attr(s,pin,"Pin Name",name,*((57*side,y) if show else ()),align=al,**q); attr(s,pin,"Pin Number",str(i),*((65*side,y-4) if show else ()),align="CENTER_MIDDLE",size=5,**q)
        attr(s,pin,"Pin Type","Undefined",**q)
        if not net: attr(s,pin,"NO_CONNECT","yes",**q)
def arrange(name,parts):
    """Shelf-pack each functional block, then stack blocks in columns. Returns part positions, frames and page size."""
    by={p.ref:p for p in parts}; frames=[]; pos={}; colw=940; gap=30; heights=[90,90,90] if name=="Core" else [90]
    blocks=boards.BLOCKS[name]; listed=[r for _,b in blocks for r in b.split()]
    if sorted(listed)!=sorted(by): raise ValueError("schematic blocks do not list every part once: "+str(set(listed)^set(by)))
    for title,refs in blocks:
        col=heights.index(min(heights)); X=40+col*(colw+gap); Y=heights[col]; x,y,row=20,46,0
        for r in sorted(refs.split(),key=lambda r:(kind(by[r])!="BOX",)):
            p=by[r]; H=hot(p); w,h=(300,max(v for _,v,_ in H.values())+58) if kind(p)=="BOX" else (228,48)
            if row and kind(p)!="BOX" and row>48: x,y,row=20,y+row,0
            if x+w>colw-10: x,y,row=20,y+row,0
            pos[r]=(10*round((X+x+w//2)/10),10*round((Y+y+(14 if kind(p)=="BOX" else 8))/10)); x+=w; row=max(row,h)
        end=y+row+8; frames.append((title,X,Y,X+colw,Y+end)); heights[col]+=end+gap
    return pos,frames,(40+len(heights)*(colw+gap)+10,max(heights)+70)
def schematic(s,name,parts,page,sch):
    pos,frames,(W,H)=arrange(name,parts)
    s.doc("SCH_PAGE",page,"Circuit",schematic=sch,zIndex=1); s.add("CANVAS","CANVAS",originX=0,originY=0); rect(s,10,10,W,H,2)
    def text(x,y,v,size,align="LEFT_MIDDLE"): s.add("TEXT",x=x,y=y,zIndex=s.ticket,value=v,locked=False,**font(size,align))
    text(40,44,"ROVER  "+name.upper(),26); text(40,72,"Engineering sample, not fabricated. Nets join by name. Power enters at J2 (regulated 5 V only)." if name=="Core" else "Debug base for ROVER CORE. Remove for vehicle use.",11)
    text(W-20,H-20,"github.com/pengliustd/rover   units 0.01 inch",10,"RIGHT_MIDDLE")
    for title,x,y,u,v in frames: rect(s,x,y,u,v,1,"#8899AA"); text(x+12,y+18,title,14)
    for n,p in enumerate(parts,1):                          # emission order defines the channel ids
        x,y=pos[p.ref]; k=ident(p); s.add("COMPONENT",k,partId="-1",x=x,y=y,rotation=0,isMirror=False,attrs=links(p),zIndex=s.ticket); top={"BOX":-20,"LED":-19}.get(kind(p),-13)
        for key,val in {"Device":keys(p)[2],"Unique ID":f"gge{n}","Designator":p.ref,**common(p)}.items():
            at={"Designator":(x-(58 if kind(p)=="BOX" else 16),y+top)}.get(key,()); 
            if key=="Name": at=(x-(20 if kind(p)=="BOX" else 16),y+(top if kind(p)=="BOX" else 14))
            attr(s,k,key,val,*at)
        for i,(dx,dy,side) in hot(p).items():
            net=p.pins[i-1][1]
            if not net: continue
            w=s.add("WIRE",zIndex=s.ticket); a,b=x+dx,x+dx+20*side
            s.add("LINE",lineGroup=w,startX=a,startY=y+dy,endX=b,endY=y+dy,strokeColor=None,strokeWidth=None,strokeStyle=None,fillStyle=None,fillColor=None)
            attr(s,w,"NET",net,b,y+dy,"RIGHT_MIDDLE" if side<0 else "LEFT_MIDDLE")
    return W,H

# ---------------------------------------------------------------- footprints
def silk(pk):
    """Polylines and pin-1 dots at angle 0, clear of copper."""
    L=boards.lands(pk); q=lambda x,y:[[(-x,y),(x,y)],[(-x,-y),(x,-y)]]
    if pk in("R0603","C0603","LED0603","C0805","C1206","R1206","F1206","SMA","IND4030"):
        dx,_,w,h,_=L[1]; e=q(max(dx-w/2-.15,.2),max(h/2,2.0 if pk=="IND4030" else 0)+.16)
        return e+([[(-dx-w/2-.2,-h/2),(-dx-w/2-.2,h/2)]] if pk in("LED0603","SMA") else []),[]
    if pk=="LQFP100": return [[(sx*7.25,sy*6.5),(sx*7.25,sy*7.25),(sx*6.5,sy*7.25)] for sx in(-1,1) for sy in(-1,1)],[(-8.2,7.0)]
    if pk=="LGA14": return [[(sx*1.75,sy*1.0),(sx*1.75,sy*1.5),(sx*1.0,sy*1.5)] for sx in(-1,1) for sy in(-1,1)],[(-2.1,1.0)]
    if pk in("SOIC8","VSSOP10","TSSOP24","RN4","SC706","SOT236","SOT235"):
        x=abs(L[0][0])-L[0][2]/2-.17; y=max(abs(v[1])+v[3]/2 for v in L)+.22; return q(max(x,.15),y),[(L[0][0],L[0][1]+L[0][3]/2+.35)]
    if pk=="SOT23": return q(.15,1.55),[(-.94,1.6)]
    if pk=="XTAL3225": return [[(-2,-1.65),(2,-1.65),(2,1.65),(-2,1.65),(-2,-1.65)]],[(-2.4,-1.2)]
    if pk.startswith("XH"): a,b,c,d=boards.BODY[pk]; return [[(a,b),(c,b),(c,d),(a,d),(a,b)]],[]   # pin 1 is the square pad, every pin is named on the board
    if pk.startswith("HDR"): e=len(L)*1.27; return [[(-e,-1.27),(e,-1.27),(e,1.27),(-e,1.27),(-e,-1.27)],[(-e+2.54,-1.27),(-e+2.54,1.27)]],[]
    if pk=="TS1187A": return q(2.1,2.65),[]
    if pk=="USBC16": return [[(sx*4.6,.1),(sx*4.6,1.75)] for sx in(-1,1)],[]
    if pk=="PICO40": return [[(-10.5,-25.5),(10.5,-25.5),(10.5,25.5),(-10.5,25.5),(-10.5,-25.5)],[(-4,25.5),(-4,20),(4,20),(4,25.5)]],[(-10,24.9)]
    return [],[]
def line_path(pts): return [mil(pts[0][0]),mil(pts[0][1]),"L"]+[mil(v) for q in pts[1:] for v in q]
def shape(s,layer,path,width=6,kind="NORMAL",locked=False):
    s.add("POLY",groupId=0,layerId=layer,locked=locked,zIndex=s.ticket,netName="",width=width,path=path,polyType=kind)
def pad(s,num,x,y,w,h,d,plated=True):
    slot=plated and d and max(w,h)>1.99 and num.isdigit() and d<.7; ang=90 if slot and h>w else 0
    if ang: w,h=h,w
    hole=None if not d else dict(holeType="SLOT",width=mil(max(w,h)-.4),height=mil(d)) if slot else dict(holeType="ROUND",width=mil(d),height=mil(d))
    form=dict(padType="OVAL",width=mil(w),height=mil(h)) if slot or (d and plated and num!="1" and w!=h) else dict(padType="ELLIPSE",width=mil(w),height=mil(h)) if (d and (num!="1" or not plated)) or num=="TP" else dict(padType="RECT",width=mil(w),height=mil(h),radius=0)
    s.add("PAD","pad"+num,groupId=0,layerId=12 if d else 1,locked=not plated,zIndex=s.ticket,netName="",num=num if plated else "",centerX=mil(x),centerY=mil(y),padAngle=ang,
          hole=hole,defaultPad=form,specialPad=[],padOffsetX=0,padOffsetY=0,relativeAngle=0,plated=plated,padType="NORMAL",topSolderExpansion=None,bottomSolderExpansion=None,
          topPasteExpansion=None,bottomPasteExpansion=None,connectMode=None,spokeSpace=None,spokeWidth=None,spokeAngle=None,padLen=0)
def hole(s,x,y,d):
    s.add("FILL",groupId=0,netName="",layerId=12,width=.2,fillStyle="SOLID",path=[["CIRCLE",mil(x),mil(y),mil(d/2)]],locked=False,zIndex=s.ticket,isBridgingCopper=False,networkList=[],refs=[])
def footprint(s,p,npth):
    s.doc("FOOTPRINT",keys(p)[1],p.package,description="ROVER, land pattern checked against KiCad a2aff25",tags=[])
    s.add("CANVAS","CANVAS",originX=0,originY=0,unit="mm",gridXSize=5,gridYSize=5,snapXSize=1,snapYSize=1,gridType="NONE",multiGridType="NONE",highlightValue=.5,layerBrightness="NORMAL")
    L=boards.lands(p.package)
    for i,item in enumerate(L,1): pad(s,str(i),*item)
    if p.package=="USBC16":
        for x,y,d in npth: hole(s,*boards.turn(x-p.xy[0],y-p.xy[1],-p.angle),d)
    a=max(abs(x)+w/2 for x,y,w,h,d in L); b=max(abs(y)+h/2 for x,y,w,h,d in L); box=(-a,-b,a,b)
    if p.package in boards.BODY: c=boards.BODY[p.package]; box=(min(-a,c[0]),min(-b,c[1]),max(a,c[2]),max(b,c[3]))
    x0,y0,x1,y1=box; e=.1; shape(s,48,line_path([(x0-e,y0-e),(x1+e,y0-e),(x1+e,y1+e),(x0-e,y1+e),(x0-e,y0-e)]),5)
    lines,dots=silk(p.package)
    for pts in lines: shape(s,3,line_path(pts))
    for x,y in dots: shape(s,3,line_path([(x-.08,y),(x+.08,y)]),10)

# ---------------------------------------------------------------- board
def rules(s,layers):
    def rule(k,n,c): s.add("RULE",dump(["RULE",k,n]),ruleState="DEFAULT",ruleContext=c)
    one=lambda **k:dict(isOpen=True,content=[dict(layerId=1,**k)]); spoke=dict(connType="DIVERGENCE",spoSpac=10,spoWidth=10,spoAng=90); a=5.9843
    s.add("RULE_TEMPLATE","RULE_TEMPLATE",name=f"ROVER {layers} layers, JLC process")
    m=[[a]*(i+1) for i in range(7)]+[[10]*8,[11.811]+[6]*6+[10,6],[6]*7+[10,11.811,6],[6]*7+[10,6,6,6],[11.8]*7+[10]+[11.8]*3,[6.929]*7+[10]+[6.929]*4]
    rule("SAFE","copperThickness1oz",dict(unit="mm",isForAll="ALL",safeSpacing=[dict(layerId=1,isOpen=True,content=m,columnNames=[])]))
    rule("OTHER","otherClearance",dict(unit="mm",deviceClearance=0,thru2SmdClearance=0,holeClearance=11.811))
    rule("TRACK","copperThickness1oz",dict(unit="mm",track=one(stroMin=5.9,stroDef=7.874,stroMax=100)))
    rule("DIFFER_ENTAIL","differentialPair",dict(unit="mm",stroWidth=one(stroMin=5,stroMax=100,stroDef=7.874),spacing=one(spacMin=6,spacDef=7.874),differPairLenTolerMax=100,toleranceUnit="mm"))
    rule("BLIND","blindVia",dict(blinds=dict(content=[]))); rule("RADIUS","viaSize",dict(unit="mm",minRadius=9.8425,defRadius=12.0079,maxRadius=196.8504,minInner=5.9055,defInner=6.0039,maxInner=124.0157))
    rule("PLANE","innerPlane",dict(unit="mm",mulPad=one(**spoke))); rule("COPPER","copperRegion",dict(unit="mm",sglPad=one(**spoke),mulPad=one(**spoke),track=one(connType="DIRECT")))
    rule("SOLDER","solderMaskExpansion",dict(unit="mm",padTopExpan=2,padBotExpan=2,viaTopExpan=-1000,viaBotExpan=-1000,testPointTopExpan=2,testPointBotExpan=2))
def setup(s,layers):
    s.add("CANVAS","CANVAS",originX=0,originY=0,unit="mm",gridXSize=5,gridYSize=5,snapXSize=1,snapYSize=1,gridType="GRID",multiGridType="NONE",highlightValue=.5,layerBrightness="NORMAL")
    names="TOP BOTTOM TOP_SILK BOT_SILK TOP_SOLDER_MASK BOT_SOLDER_MASK TOP_PASTE_MASK BOT_PASTE_MASK TOP_ASSEMBLY BOT_ASSEMBLY OUTLINE MULTI DOCUMENT MECHANICAL".split()
    table=[(i,l,l) for i,l in enumerate(names,1)]+[(47,"HOLE","HOLE"),(48,"COMPONENT_SHAPE","COMPONENT_SHAPE")]
    if layers==4: table+=[(15,"SIGNAL","L2 GND"),(16,"SIGNAL","L3 PWR")]
    table+=[(361+i,"SUBSTRATE",f"Dielectric{i+1}") for i in range(layers-1)]; col={1:"#FF3333",2:"#3366FF",3:"#FFDD44",11:"#FF55CC",15:"#999966",16:"#C07020"}
    for i,t,n in table:
        c=col.get(i,"#999999"); on=i<361
        s.add("LAYER",dump(["LAYER",i]),layerType=t,layerName=n,layerId=i,use=on,show=on,locked=False,activeColor=c,activateTransparency=1,inactiveColor=c,inactiveTransparency=.5)
    cu=lambda t:(None,t,None,None); die=lambda t,e:("FR4",t,e,.02)          # thickness in mil, JLC04161H-7628 style 1.6 mm stack
    stack=[(1,cu(1.378)),(361,die(8.283,4.4)),(15,cu(.598)),(362,die(41.929,4.6)),(16,cu(.598)),(363,die(8.283,4.4)),(2,cu(1.378))] if layers==4 else [(1,cu(1.378)),(361,die(59.449,4.5)),(2,cu(1.378))]
    for z,(i,(m,t,e,l)) in enumerate([(3,cu(0)),(7,cu(0)),(5,("",.394,3.3,.02))]+stack+[(6,("",.394,3.3,.02)),(8,cu(0)),(4,cu(0))],1):
        s.add("LAYER_PHYS",dump(["LAYER_PHYS",i]),material=m,thickness=t,permittivity=e,lossTangent=l,isKeepIsland=False,zIndex=z)
    s.add("ACTIVE_LAYER","ACTIVE_LAYER",layerId=1); rules(s,layers)
def text(s,x,y,size,origin="C",angle=0,**d):
    s.add("ATTR" if "key" in d else "STRING",layerId=3,locked=False,zIndex=s.ticket,groupId=0,x=None if x is None else mil(x),y=None if y is None else mil(y),fontFamily="default",fontSize=size,
          strokeWidth=max(4,round(size/6)),bold=False,italic=False,origin={"C":"CENTER_MIDDLE","L":"LEFT_MIDDLE"}[origin],angle=angle,reverse=False,expansion=0,mirror=False,**d)
def width(t,size): return len(t)*size*.0254*.74
def designators(size,holes,parts,fixed):
    """Pick a free spot for every reference. Returns ref -> (x,y,height mil) or None when nothing fits."""
    H=30; hard=[(k[3]-k[5]/2,k[4]-k[6]/2,k[3]+k[5]/2,k[4]+k[6]/2) for p in parts for k in boards.pads(p)]; bodies=[boards.extent(p,.02) for p in parts]; used=[]
    for t,x,y,h,o in fixed: w=width(t,h); x0=x-w/2 if o=="C" else x; used.append((x0-.1,y-h*.0127-.1,x0+w+.1,y+h*.0127+.1))
    hit=lambda a,b:a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3]; out={}
    for p,e in sorted(zip(parts,bodies),key=lambda q:-(q[1][2]-q[1][0])*(q[1][3]-q[1][1])):
        w=width(p.ref,H); h=H*.0254; cx,cy=(e[0]+e[2])/2,(e[1]+e[3])/2; out[p.ref]=None; spots=[]
        for off in (.12,.45,.8):
            for f in (0,-.5,.5,-1,1):
                spots+=[(cx+f*max(0,(e[2]-e[0]-w)/2+.4),e[3]+off+h/2),(cx+f*max(0,(e[2]-e[0]-w)/2+.4),e[1]-off-h/2),(e[2]+off+w/2,cy+f*(e[3]-e[1])/2),(e[0]-off-w/2,cy+f*(e[3]-e[1])/2)]
        if p.package in("LQFP100",): spots=[(cx,cy)]
        for x,y in spots:
            b=(x-w/2-.06,y-h/2-.06,x+w/2+.06,y+h/2+.06)
            if b[0]<.4 or b[1]<.4 or b[2]>size[0]-.4 or b[3]>size[1]-.4 or any(hypot(max(b[0]-u,0,u-b[2]),max(b[1]-v,0,v-b[3]))<3.3 for u,v in holes): continue
            if any(hit(b,q) for q in hard) or any(hit(b,q) for q in used) or any(hit(b,q) for r,q in zip(parts,bodies) if r is not p): continue
            out[p.ref]=(round(x,3),round(y,3),H); used.append(b); break
    return out
def generate(root,name,copper=None):
    copper=copper or boards.saved(name); d=boards.boards()[name]; size,holes,parts=d["board"]; folder=root/name; b,sch,page,pcb=[uid(name,t) for t in("board","sch","page","pcb")]
    prof=dict(boards={b:dict(uuid=b,title=name,zIndex=1)},schematics={sch:dict(uuid=sch,name=name,board=b,source="")},sheets={page:dict(uuid=page,title="Circuit",schematic_uuid=sch,zIndex=1,source="")},
              pcbs={pcb:dict(uuid=pcb,title=name,board=b,parent_uuid="",source="")},panels={},blockSymbols={},simSchematics={},simulations={})
    who=uid("owner")+uid("project"); prof["owner"]=dict(uuid=who); when="2026-12-26 00:00:00"
    json_file(folder/(name+".eprj3"),dict(name=name,owner_uuid=who,creator_uuid=who,modifier_uuid=who,created_at=when,updated_at=when,content="",archive=False,cbb_project=0,thumb="",default_sheet=page,branch_uuid="",pcb_count=1,block_symbol_attrs_groups={},format="folder",profile=prof,config=dict(defaultSheet=page,settings={}),boards=[],ticket=1,g_ticket=1))
    cfg=Stream(); cfg.doc("SCH",sch,name,board=b,zIndex=1); cfg.save(folder/"sch"/name/(name+".ecfg"))
    S,L=Stream(),Stream(); used=set()
    for p in parts:
        sym,fp,dev=keys(p)
        if sym not in used: symbol(S,p)
        for s in (S,L):
            if fp not in used: footprint(s,p,d["npth"])
            if dev not in used: s.doc("DEVICE",dev,p.value,tags=[],images=[],attributes={"Designator":p.ref.rstrip("0123456789")+"?",**common(p),**model_attrs(p)})
        used|={sym,fp,dev}
    schematic(S,name,parts,page,sch)
    L.doc("PCB",pcb,name,board=b,parent="",zIndex=1); setup(L,d["layers"]); shape(L,11,["R",0,mil(size[1]),mil(size[0]),mil(size[1]),0,mil(2)],5,"BOARD_OUTLINE",True)
    for i,(x,y) in enumerate(holes,1): pad(L,"H"+str(i),x,y,3.2,3.2,3.2,False)
    for n in sorted({n for p in parts for _,n in p.pins}): L.add("NET",dump(["NET",n]),netType=None,specialColor=None,retLine=True,differentialName=None,isPositiveNet=False,equalLengthGroupName=None)
    marks=boards.labels(name); spot=designators(size,holes,parts,marks)
    for n,p in enumerate(parts,1):
        k=ident(p); x,y=map(mil,p.xy); L.add("COMPONENT",k,groupId=0,layerId=1,locked=p.locked,zIndex=L.ticket,x=x,y=y,angle=p.angle,attrs={"Unique ID":f"gge{n}","Channel ID":f"$1I{n}","DeviceName":links(p)["DeviceName"]},footprintPrimitives=True)
        for key,val in {"Designator":p.ref,"Footprint":keys(p)[1],"Device":keys(p)[2],"Name":p.value}.items():
            at=spot[p.ref] if key=="Designator" else None; text(L,at and at[0],at and at[1],at[2] if at else 30,parentId=k,key=key,value=val,keyVisible=False,valueVisible=bool(at))
        for i,(_,net) in enumerate(p.pins,1): L.add("PAD_NET",dump(["PAD_NET",k,str(i),"pad"+str(i)]),padNet=net,padLen=None)
    for net,z,x,y,u,v,w in copper["lines"]: L.add("LINE",groupId=0,layerId=z,locked=False,zIndex=L.ticket,netName=net,startX=mil(x),startY=mil(y),endX=mil(u),endY=mil(v),width=mil(w))
    for net,x,y in copper["vias"]: L.add("VIA",groupId=0,locked=False,netName=net,ruleName="",centerX=mil(x),centerY=mil(y),holeDiameter=mil(.305),viaDiameter=mil(.61),viaType="NORMAL",topSolderExpansion=None,bottomSolderExpansion=None)
    full=[(.5,.5),(size[0]-.5,.5),(size[0]-.5,size[1]-.5),(.5,size[1]-.5)]
    for o,(z,net,pts) in enumerate([(z,n,q) for z,n,q in d["zones"]]+[(z,n,d.get("outline",full)) for z,n in d["pours"]],1):
        L.add("POUR",groupId=0,netName=net,layerId=z,width=.2,name=f"{net}_{z}",order=o,path=[line_path(pts+pts[:1])],pourType=dict(pourType="SOLID",fineness=8),keepIsland=False,locked=False,zIndex=L.ticket)
    for zs,x,y,w,h,n in boards.REGIONS[name]:
        for z in zs: L.add("REGION",groupId=0,layerId=z,width=.2,prohibitType=["TRACK","VIA","COPPER"],path=[["R",mil(x),mil(y),mil(w),mil(h),0,0]],locked=True,zIndex=L.ticket,regionType="PROHIBIT",name=f"{n}_{z}")
    for t,x,y,h,o in marks: text(L,x,y,h,o,text=t)
    S.save(folder/"sch"/name/"Circuit.esch2"); L.save(folder/"pcb"/(name+".epcb2"))
    with (root/(name+"-BOM.csv")).open("w",encoding="utf-8-sig",newline="") as f:
        o=csv.writer(f); o.writerow(["Ref","Part","Footprint","LCSC","Fit","X_mm","Y_mm","Rotation","Locked"])
        for p in parts: o.writerow([p.ref,p.value,p.package,p.lcsc,"yes" if p.fit else "no",*p.xy,p.angle,int(p.locked)])
    if name=="Core":
        with (root/"Core-pinout.csv").open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.writer(f)
            writer.writerow(["Pin","Pad","Net","Function","AF"])
            for i,pin in sorted(g0.PINS.items()):
                net=g0.NETS.get(i,"")
                func,af=g0.AF.get(net,(g0.GPIO.get(net,"fixed" if net else "NC"),""))
                writer.writerow([i,pin,net,func,af])
    return dict(hidden=[r for r,v in spot.items() if not v],parts=len(parts))
