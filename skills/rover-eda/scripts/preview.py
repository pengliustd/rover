"""SVG previews drawn from the emitted project files only. Pours are drawn as they will fill, not as stored outlines."""
import json; from collections import defaultdict; from xml.sax.saxutils import escape
import a1; from readback import docs,IN
C={1:"#d2574b",2:"#4f86d9",15:"#8f8a4e",16:"#b9772f"}; NET={"GND":"#4c8f7f","3V3":"#e0703c","5V":"#d9ad2b"}; BG="#0b2620"; MASK="#114a3b"; PAD="#e3bd6b"; SILK="#f1f4ea"
def path_mm(p):
    if p[0]=="R": x,y,w,h=[v*IN for v in p[1:5]]; return [(x,y),(x+w,y),(x+w,y-h),(x,y-h)]
    if p[0]=="CIRCLE": return None
    v=[q for q in p if not isinstance(q,str)]; return [(v[i]*IN,v[i+1]*IN) for i in range(0,len(v),2)]
def board(root,name,layer,ox,oy,title):
    D=docs(root/name/"pcb"/(name+".epcb2")); fps={d["uuid"]:d["rows"] for d in D if d["kind"]=="FOOTPRINT"}; R=next(d["rows"] for d in D if d["kind"]=="PCB")
    size,holes,parts=a1.boards()[name]["board"]; W,H=size; Y=lambda y:H-y; o=[f'<g transform="translate({ox} {oy})"><text x="0" y="-2.2" font-size="2.7" fill="#cfe5dc">{title}</text><rect width="{W}" height="{H}" rx="2" fill="{MASK}" stroke="#7fb3a2" stroke-width=".15"/>']
    pts=lambda q:" ".join(f"{x:.3f},{Y(y):.3f}" for x,y in q); at=defaultdict(dict)
    for (t,_),v in R.items():
        if t=="ATTR": at[v["parentId"]][v["key"]]=v
    nets={}
    for (t,k),v in R.items():
        if t=="PAD_NET": _,c,n,_=json.loads(k); nets[c,n]=v["padNet"]
    P=[]; S=[]
    for (t,k),v in R.items():
        if t!="COMPONENT": continue
        for (q,_),f in fps[at[k]["Footprint"]["value"]].items():
            if q=="PAD":
                x,y=a1.turn(f["centerX"]*IN,f["centerY"]*IN,v["angle"]); w,h=f["defaultPad"]["width"]*IN,f["defaultPad"]["height"]*IN; hw=[f["hole"][z]*IN for z in("width","height")] if f["hole"] else None
                if (v["angle"]+f["padAngle"])%180: w,h=h,w; hw=hw and hw[::-1]
                P.append((nets[k,f["num"]],v["x"]*IN+x,v["y"]*IN+y,w,h,hw,f["defaultPad"]["padType"]))
            if q=="POLY" and f["layerId"]==3: S.append(([(v["x"]*IN+a,v["y"]*IN+b) for a,b in (a1.turn(*z,v["angle"]) for z in path_mm(f["path"]))],f["width"]*IN))
            if q=="FILL": x,y=a1.turn(f["path"][0][1]*IN,f["path"][0][2]*IN,v["angle"]); P.append((None,v["x"]*IN+x,v["y"]*IN+y,0,0,[f["path"][0][3]*2*IN]*2,"ELLIPSE"))
    L=[(v["netName"],*(v[q]*IN for q in("startX","startY","endX","endY","width"))) for (t,_),v in R.items() if t=="LINE" and v["layerId"]==layer]; V=[(v["netName"],v["centerX"]*IN,v["centerY"]*IN,v["viaDiameter"]*IN,v["holeDiameter"]*IN) for (t,_),v in R.items() if t=="VIA"]
    pours=[(v["netName"],path_mm(v["path"][0])) for (t,_),v in R.items() if t=="POUR" and v["layerId"]==layer]; keep=[path_mm(v["path"][0]) for (t,_),v in R.items() if t=="REGION" and v["layerId"]==layer]; inner=layer>2
    def pad(net,x,y,w,h,kind,grow,fill): r=min(w,h)/2+grow if kind in("OVAL","ELLIPSE") else .05+grow; return f'<rect x="{x-w/2-grow:.3f}" y="{Y(y)-h/2-grow:.3f}" width="{w+2*grow:.3f}" height="{h+2*grow:.3f}" rx="{r:.3f}" fill="{fill}"/>'
    on=lambda p:p[5] or layer==1
    for net,q in pours:
        c=NET[net]; o.append(f'<polygon points="{pts(q)}" fill="{c}" fill-opacity="{.75 if inner else .42}"/>'); cut=[]
        for n,x,y,u,v,w in L:
            if n!=net: cut.append(f'<path d="M{x:.3f} {Y(y):.3f}L{u:.3f} {Y(v):.3f}" stroke="{MASK}" stroke-width="{w+.5:.3f}" stroke-linecap="round"/>')
        cut+=[pad(n,x,y,w or hw[0],h or hw[1],k,.25,MASK) for n,x,y,w,h,hw,k in P if n!=net and (hw or layer==1)]; cut+=[f'<circle cx="{x:.3f}" cy="{Y(y):.3f}" r="{d/2+.25:.3f}" fill="{MASK}"/>' for n,x,y,d,_ in V if n!=net]
        o.append(f'<clipPath id="c{name}{layer}{net}"><polygon points="{pts(q)}"/></clipPath><g clip-path="url(#c{name}{layer}{net})">'+"".join(cut)+"</g>")
    for q in keep: o.append(f'<polygon points="{pts(q)}" fill="{MASK}"/><polygon points="{pts(q)}" fill="none" stroke="#c98" stroke-width=".12" stroke-dasharray=".6 .5"/>')
    for n,x,y,u,v,w in L: o.append(f'<path d="M{x:.3f} {Y(y):.3f}L{u:.3f} {Y(v):.3f}" stroke="{NET.get(n,C[layer])}" stroke-width="{w:.3f}" stroke-linecap="round"/>')
    if not inner: o+=[pad(n,x,y,w,h,k,0,PAD) for n,x,y,w,h,hw,k in P if w and (hw or layer==1)]
    else: o+=[pad(n,x,y,w,h,k,0,NET.get(n,"#6b7f79")) for n,x,y,w,h,hw,k in P if w and hw]
    for n,x,y,d,q in V: o.append(f'<circle cx="{x:.3f}" cy="{Y(y):.3f}" r="{d/2:.3f}" fill="{NET.get(n,"#9fb4ad")}"/><circle cx="{x:.3f}" cy="{Y(y):.3f}" r="{q/2:.3f}" fill="{BG}"/>')
    for n,x,y,w,h,hw,k in P:
        if hw: o.append(f'<rect x="{x-hw[0]/2:.3f}" y="{Y(y)-hw[1]/2:.3f}" width="{hw[0]:.3f}" height="{hw[1]:.3f}" rx="{min(hw)/2:.3f}" fill="{BG}"/>')
    for x,y in holes: o.append(f'<circle cx="{x}" cy="{Y(y)}" r="1.6" fill="{BG}" stroke="#7fb3a2" stroke-width=".15"/>')
    if layer==1:
        for q,w in S: o.append(f'<polyline points="{pts(q)}" fill="none" stroke="{SILK}" stroke-width="{w:.3f}" stroke-linecap="round"/>')
        for (t,_),v in R.items():
            if (t=="STRING" or t=="ATTR" and v["valueVisible"]) and v["x"] is not None:
                s=v.get("text") or v["value"]; h=v["fontSize"]*IN; o.append(f'<text x="{v["x"]*IN:.3f}" y="{Y(v["y"]*IN)+h*.36:.3f}" font-size="{h*1.25:.3f}" text-anchor="{"middle" if v["origin"][:6]=="CENTER" else "start"}" fill="{SILK if t=="STRING" else "#a9c9bd"}">{escape(s)}</text>')
    return "\n".join(o)+"</g>"
def head(w,h,scale): return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w*scale:.0f}" height="{h*scale:.0f}" viewBox="0 0 {w} {h}"><rect width="{w}" height="{h}" fill="{BG}"/><style>text{{font-family:Arial,Helvetica,sans-serif}}</style>'
def layout(root):
    s=head(258,266,7)+'<text x="8" y="11" font-size="5" font-weight="bold" fill="#e8f3ee">ROVER A1</text><text x="250" y="11" font-size="2.7" text-anchor="end" fill="#9fc2b5">Top view, all layers seen from above. Drawn from the project files. Not fabricated.</text>'
    s+=board(root,"Core",1,8,22,"CORE  L1  signals + GND pour      100 x 76 mm")+board(root,"Core",2,118,22,"CORE  L4  signals + GND pour")+board(root,"Core",15,8,106,"CORE  L2  solid GND")+board(root,"Core",16,118,106,"CORE  L3  3V3 (orange) / 5V (yellow)")+board(root,"Dock",1,8,188,"DOCK  L1      132 x 76 mm")
    return s+'<text x="150" y="200" font-size="2.9" fill="#cfe5dc">J1, the four M3 holes and both outlines match A0.</text><text x="150" y="206" font-size="2.9" fill="#cfe5dc">Dock L2 is one unbroken ground plane.</text></svg>\n'
def sheet(root,name):
    D=docs(root/name/"sch"/name/"Circuit.esch2"); syms={d["uuid"]:d["rows"] for d in D if d["kind"]=="SYMBOL"}; R=next(d["rows"] for d in D if d["kind"]=="SCH_PAGE"); at=defaultdict(dict); box=[v for (t,_),v in R.items() if t=="RECT"][0]
    W,H=box["dotX2"]+10,box["dotY2"]+10; o=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" fill="#fff"/><style>text{{font-family:Arial,Helvetica,sans-serif;dominant-baseline:middle}}</style>']
    def text(v,s,dx=0,dy=0,c="#123"): o.append(f'<text x="{v["x"]+dx}" y="{v["y"]+dy}" font-size="{v["fontSize"]*1.05:.1f}" fill="{c}" text-anchor="{dict(LEFT="start",RIGH="end",CENT="middle")[v["align"][:4]]}">{escape(s)}</text>')
    def draw(t,v,dx=0,dy=0,c="#a33"):
        if t=="RECT": o.append(f'<rect x="{min(v["dotX1"],v["dotX2"])+dx}" y="{min(v["dotY1"],v["dotY2"])+dy}" width="{abs(v["dotX2"]-v["dotX1"])}" height="{abs(v["dotY2"]-v["dotY1"])}" fill="none" stroke="{v["strokeColor"] or c}" stroke-width="{v["strokeWidth"]}"/>')
        if t=="POLY": o.append(f'<{"polygon" if v["closed"] else "polyline"} points="{" ".join(str(q["x"]+dx)+","+str(q["y"]+dy) for q in v["points"])}" fill="none" stroke="{c}"/>')
        if t=="ARC": o.append(f'<path d="M{v["startX"]+dx} {v["startY"]+dy}Q{v["referX"]+dx} {2*v["referY"]-v["startY"]+dy} {v["endX"]+dx} {v["endY"]+dy}" fill="none" stroke="{c}"/>')
        if t=="CIRCLE": o.append(f'<circle cx="{v["centerX"]+dx}" cy="{v["centerY"]+dy}" r="{v["radius"]}" fill="none" stroke="{c}"/>')
        if t=="PIN": o.append(f'<path d="M{v["x"]+dx} {v["y"]+dy}h{v["length"]*(1 if v["rotation"]==0 else -1)}" stroke="{c}"/>')
        if t=="ATTR" and v["valueVisible"]: text(v,v["value"],dx,dy,"#246")
    for (t,_),v in R.items():
        if t=="ATTR": at[v["parentId"]][v["key"]]=v
    for (t,k),v in R.items():
        if t in("RECT",): draw(t,v,c="#456")
        if t=="TEXT": text(v,v["value"])
        if t=="COMPONENT":
            for (q,_),a in syms[at[k]["Symbol"]["value"]].items(): draw(q,a,v["x"],v["y"])
            for key in("Designator","Name"): text(at[k][key],at[k][key]["value"],c="#114" if key=="Designator" else "#666")
        if t=="LINE": o.append(f'<path d="M{v["startX"]} {v["startY"]}L{v["endX"]} {v["endY"]}" stroke="#2a7d3a"/>'); a=at[v["lineGroup"]]["NET"]; text(a,a["value"],-2 if a["align"][0]=="R" else 2,0,"#2a7d3a")
    return "\n".join(o)+"</svg>\n"
def render(root):
    (root/"layout.svg").write_text(layout(root),encoding="utf-8",newline="\n")
    for n in("Core","Dock"): (root/(n+"-schematic.svg")).write_text(sheet(root,n),encoding="utf-8",newline="\n")
