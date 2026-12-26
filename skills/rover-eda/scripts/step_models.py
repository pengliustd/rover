"""Small AP214 assembly proxies. Units are mm, the footprint origin is (0,0,0).

Pin positions come from the board contract. Colours, details and heights are
illustrative, not manufacturer CAD or mechanical clearance guarantees.
"""
from math import cos, hypot, pi, sin
from pathlib import Path

import boards


def numbers(values):
    return "(" + ",".join(f"{x:.6f}".rstrip("0") for x in values) + ")"


class Step:
    """Extrude simple counterclockwise polygons into closed, coloured solids."""

    def __init__(self, name):
        self.name = name
        self.lines = []
        self.geometries = {}
        self.solids = []
        self.styles = []
        for row in (
            "APPLICATION_CONTEXT('automotive design')",
            "APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,#1)",
            "PRODUCT_CONTEXT('',#1,'mechanical')",
            f"PRODUCT('{name}','{name}','',(#3))",
            "PRODUCT_DEFINITION_FORMATION('','',#4)",
            "PRODUCT_DEFINITION_CONTEXT('part definition',#1,'design')",
            "PRODUCT_DEFINITION('design','',#5,#6)",
            "PRODUCT_DEFINITION_SHAPE('','',#7)",
            "(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))",
            "(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))",
            "(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())",
            "UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-6),#9,'distance_accuracy_value','')",
            "(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#12))"
            "GLOBAL_UNIT_ASSIGNED_CONTEXT((#9,#10,#11))REPRESENTATION_CONTEXT('','3D'))",
        ):
            self.add(row)

    def add(self, row):
        ref = f"#{len(self.lines)+1}"
        self.lines.append(f"{ref}={row};")
        return ref

    def shared(self, row):
        if row not in self.geometries:
            self.geometries[row] = self.add(row)
        return self.geometries[row]

    def style(self, rgb):
        ref = self.shared(f"COLOUR_RGB('',{numbers(rgb)[1:-1]})")
        for fmt in (
            "FILL_AREA_STYLE_COLOUR('',{})", "FILL_AREA_STYLE('',({}))",
            "SURFACE_STYLE_FILL_AREA({})", "SURFACE_SIDE_STYLE('',({}))",
            "SURFACE_STYLE_USAGE(.BOTH.,{})", "PRESENTATION_STYLE_ASSIGNMENT(({}))",
        ):
            ref = self.shared(fmt.format(ref))
        return ref

    def prism(self, xy, z0, z1, rgb, axes=None):
        def rotate(x, y, z):
            if axes is None:
                return (x, y, z)
            # Local XY is an outward-facing vertical section of a lead.
            u, v = axes
            return (u*x+v*z, v*x-u*z, y)

        def face(loop, normal, tangent):
            polygon = self.add(f"POLY_LOOP('',({','.join(loop)}))")
            bound = self.add(f"FACE_OUTER_BOUND('',{polygon},.T.)")
            n, t = (self.shared(f"DIRECTION('',{numbers(rotate(*v))})") for v in (normal, tangent))
            axes = self.shared(f"AXIS2_PLACEMENT_3D('',{loop[0]},{n},{t})")
            plane = self.shared(f"PLANE('',{axes})")
            return self.add(f"FACE_SURFACE('',({bound}),{plane},.T.)")

        bottom, top = ([self.shared(f"CARTESIAN_POINT('',{numbers(rotate(x,y,z))})") for x,y in xy]
                       for z in (z0,z1))
        faces = [face(bottom[::-1],(0,0,-1),(1,0,0)), face(top,(0,0,1),(1,0,0))]
        for i, (x,y) in enumerate(xy):
            dx, dy = x-xy[i-1][0], y-xy[i-1][1]
            d = hypot(dx, dy)
            faces.append(face([bottom[i-1],bottom[i],top[i],top[i-1]], (dy/d,-dx/d,0), (0,0,1)))
        shell = self.add(f"CLOSED_SHELL('',({','.join(faces)}))")
        body = self.add(f"FACETED_BREP('',{shell})")
        self.solids.append(body)
        self.styles.append(self.add(f"STYLED_ITEM('',({self.style(rgb)}),{body})"))

    def box(self, x, y, w, h, z0, z1, rgb):
        self.prism([(x-w/2,y-h/2),(x+w/2,y-h/2),(x+w/2,y+h/2),(x-w/2,y+h/2)],z0,z1,rgb)

    def disc(self, x, y, r, z0, z1, rgb):
        self.prism([(x+r*cos(i*pi/8), y+r*sin(i*pi/8)) for i in range(16)], z0, z1, rgb)

    def save(self, path):
        shape = self.add(f"FACETED_BREP_SHAPE_REPRESENTATION('',({','.join(self.solids)}),#13)")
        self.add(f"SHAPE_DEFINITION_REPRESENTATION(#8,{shape})")
        self.add("MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',"
                 f"({','.join(self.styles)}),#13)")
        rows = [
            "ISO-10303-21;", "HEADER;", "FILE_DESCRIPTION(('Rover preview model'),'2;1');",
            f"FILE_NAME('{self.name}.step','2026-12-26T00:00:00',('Rover'),('Rover'),'Python','Rover','');",
            "FILE_SCHEMA(('AUTOMOTIVE_DESIGN'));", "ENDSEC;", "DATA;", *self.lines,
            "ENDSEC;", "END-ISO-10303-21;", "",
        ]
        path.write_text("\n".join(rows), encoding="ascii", newline="\n")


# Outlines are approximate. Keep the top Z and through-hole extensions explicit.
BLACK = (.13,.14,.16)
GRAY = (.32,.33,.35)
IVORY = (.96,.95,.89)
TIN = (.75,.76,.80)
GOLD = (.90,.67,.28)
BEIGE = (.80,.61,.37)
GREEN = (.12,.49,.36)

# Body length along X, width along Y, height and colour.
CHIPS = {
    "C0603": (1.6,.8,.8,BEIGE), "C0805": (2,1.25,1.25,BEIGE),
    "C1206": (3.2,1.6,1.6,BEIGE), "R0603": (1.6,.8,.46,BLACK),
    "R1206": (3.2,1.6,.6,BLACK), "F1206": (3.2,1.6,.9,GREEN),
    "LED0603": (1.6,.8,.65,(.95,.85,.40)),
}
IC = {
    "LQFP100": (14,14,1.6), "SOIC8": (3.9,4.9,1.7), "TSSOP24": (4.4,7.8,1.2),
    "VSSOP10": (3,3,1.1), "SOT235": (1.6,2.9,1.2), "SOT236": (1.6,2.9,1.2),
    "SOT23": (1.3,2.9,1.1), "SC706": (1.25,2,.95),
}
HEIGHTS = {
    **{name: dims[2] for name,dims in {**CHIPS, **IC}.items()},
    "XH2": 7, "XH3": 7, "XH4": 7, "HDR2": 8.5, "HDR5": 8.5, "HDR4_DOWN": 1.2,
    "HDR4_SOCKET": 8.5, "PICO40": 6.6, "USBC16": 3.2, "TS1187A": 4.3, "RN4": .55,
    "SMA": 2.3, "IND4030": 3, "LGA14": 1, "XTAL3225": .85, None: 0,
}


def model(p):
    if not p.fit or p.package in ("TP15", "OPT0603"):
        return None
    if p.package == "HDR4":
        return "HDR4_SOCKET" if p.value.startswith("Socket") else "HDR4_DOWN"
    return p.package


def height(p):
    return HEIGHTS[model(p)]


def integrated(s, pads):
    w, h, z = IC[s.name]
    s.box(0,0,w,h,.12,z-.02,BLACK)
    r = min(w/12, .45)
    s.disc(-w/2+1.8*r,h/2-1.8*r,r,z-.02,z,GRAY)
    for x,y,pw,ph,_ in pads:
        # Gull-wing lead: vertical section from mould edge to solder toe.
        u,v = ((1 if x>0 else -1),0) if pw>ph else (0,(1 if y>0 else -1))
        edge = (w if u else h)/2
        toe = abs(u*x+v*y) + max(pw,ph)*.28
        width = min(pw,ph)*.73
        shoulder = (toe-edge)*.25
        z1 = z*.45
        profile = [(edge,z1-.1), (edge+shoulder-.05,z1-.1), (edge+shoulder+.06,0),
                   (toe,0), (toe,.10), (edge+shoulder+.16,.10),
                   (edge+shoulder+.05,z1), (edge,z1)]
        a = v*x-u*y
        s.prism(profile, a-width/2, a+width/2, TIN, (u,v))


def connector(s, pads):
    z = HEIGHTS[s.name]
    if s.name.startswith("XH"):
        a,b,c,d = boards.BODY[s.name]
        middle = (b+d)/2
        s.box(0,middle,c-a,d-b,0,1.4,IVORY)
        for side in (-1,1):
            s.box(side*(c-.37),middle,.74,d-b,1.4,z,IVORY)
        s.box(0,b+.35,c-a-1.48,.7,1.4,z,IVORY)
        s.box(0,d-.35,c-a-1.48,.7,1.4,z-1.4,IVORY)
        s.box(0,d-.51,3.4,1.02,z-1.4,z,IVORY)
        low, high = -3.3, z-.8
    elif s.name == "HDR4_DOWN":
        # Header mounted on the opposite side of the 1.6 mm Core PCB.
        s.box(0,0,10.16,2.5,-4.1,-1.6,BLACK)
        low, high = -10.1, z
    elif s.name == "HDR4_SOCKET":
        s.box(0,0,10.16,2.5,0,z-1,BLACK)
        for y in (-.9,.9):
            s.box(0,y,10.16,.7,z-1,z,BLACK)
        for x,*_ in pads:
            for sign in (-1,1):
                s.box(x+sign*.935,0,.67,1.1,z-1,z,BLACK)
            s.box(x,0,1.2,1.1,z-1,z-.97,GOLD)
        low, high = -3.2, .01
    else:
        s.box(0,0,len(pads)*2.54,2.5,0,2.5,BLACK)
        low, high = -3, z
    for x,y,*_ in pads:
        s.box(x,y,.64,.64,low,high,GOLD)


def pico(s, pads):
    s.box(0,0,21,51,2.5,3.5,GREEN)
    for x in (-8.89,8.89):
        s.box(x,0,2.5,50.8,0,2.5,BLACK)
    for x,y,*_ in pads:
        s.box(x,y,1.65,1.65,3.5,3.56,GOLD)
        s.box(x,y,.64,.64,-3,4.1,TIN)
    s.box(0,23.1,7.6,5.4,3.5,6.6,TIN)
    s.box(0,25.82,6.6,.04,3.95,6.1,BLACK)
    s.box(-1,3,7,7,3.5,4.5,BLACK)
    s.box(-2,15,4.3,3.6,3.5,4.6,TIN)
    s.disc(-2,15,1.3,4.6,5.4,IVORY)
    s.box(0,-11,12.9,12.4,3.5,5.8,TIN)
    for y in (-22,-20.8,-19.6):
        s.box(0,y,9,.4,3.5,3.54,GOLD)


def usb(s, pads):
    # Plug opening towards -Y. The footprint is rotated by the PCB editor.
    s.box(0,0,8.94,7.3,.10,.36,TIN)
    s.box(0,0,8.94,7.3,2.94,3.2,TIN)
    for x in (-4.32,4.32):
        s.box(x,0,.30,7.3,.36,2.94,TIN)
    s.box(0,2.9,8.34,1.5,.36,2.94,BLACK)
    s.box(0,-.3,6.5,4.9,1.3,1.95,BLACK)
    for x,y,w,h,d in pads:
        if d:
            s.box(x,y,.36,h*.65,-1.8,.10,TIN)
        else:
            s.box(x,3.6,w*.75,1.8,0,.10,TIN)
            s.box(x*.82,-1.3,w*.68,2.3,1.95,1.98,GOLD)


def shape(p):
    s = Step(model(p))
    pk, z, pads = s.name, height(p), boards.lands(p.package)
    if pk in IC:
        integrated(s,pads)
    elif pk in CHIPS:
        w,h,_,color = CHIPS[pk]
        s.box(0,0,w*.64,h,.05,z-.05,color)
        for x in (-.41*w,.41*w):
            s.box(x,0,w*.18,h,0,z,TIN)
    elif pk.startswith(("XH","HDR")):
        connector(s,pads)
    elif pk == "PICO40":
        pico(s,pads)
    elif pk == "USBC16":
        usb(s,pads)
    elif pk == "TS1187A":
        for x,y,*_ in pads:
            s.box(x*.88,y,1.35,.55,0,.18,TIN)
        s.box(0,0,5.8,5,.18,2.3,BLACK)
        s.box(0,0,5.8,5,2.3,2.6,TIN)
        s.disc(0,0,1.5,2.6,z,BLACK)
    elif pk == "SMA":
        for x in (-2.25,2.25):
            s.box(x,0,.85,1.55,0,.20,TIN)
        s.box(0,0,4.45,2.7,.20,z-.03,BLACK)
        s.box(-1.55,0,.56,2.7,z-.03,z,IVORY)
    elif pk == "IND4030":
        for x in (-1.5,1.5):
            s.box(x,0,1,3.5,0,.18,TIN)
        s.box(0,0,4,4,.18,z-.14,GRAY)
        s.disc(0,0,1.72,z-.14,z,BLACK)
    elif pk in ("LGA14", "RN4", "XTAL3225"):
        for x,y,w,h,_ in pads:
            s.box(x,y,w*.75,h*.78,0,.12,TIN)
        w,h = {"LGA14": (3,2.5), "RN4": (1.6,3.2), "XTAL3225": (3.2,2.5)}[pk]
        s.box(0,0,w,h,.12,z-.08,BLACK)
        if pk == "XTAL3225":
            s.box(0,0,3,2.3,z-.08,z,TIN)
        elif pk == "LGA14":
            s.disc(-1,.78,.18,z-.08,z,GRAY)
        else:
            s.box(0,0,w,h,z-.08,z,GRAY)
    else:
        raise ValueError(f"未定义封装的 3D 模型 {pk}")
    return s


def generate(folder, parts):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    by_name = {model(p): p for p in parts if model(p)}
    for name, part in sorted(by_name.items()):
        shape(part).save(folder/f"{name}.step")
