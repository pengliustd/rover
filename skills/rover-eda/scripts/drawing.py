"""Small SVG for documentation, using the A0 netlist and routed copper."""
from xml.sax.saxutils import escape
from collections import defaultdict
from boards import board, lands
from audit import atoms
from eprj import write

def render(root):
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1560" height="720" viewBox="0 0 260 120">',
         '<rect width="260" height="120" fill="#0d2028"/>',
         '<style>text{font-family:Arial,sans-serif;fill:#d3e8e3} .silk{font-size:1.45px;fill:#e0f5dd}</style>',
         '<text x="9" y="10" font-size="4.7" font-weight="bold">ROVER  /  A0</text>',
         '<text x="250" y="10" font-size="2.6" text-anchor="end">TOP VIEW   +   ROUTING STUDY   /   REVIEW ONLY</text>']
    for wifi,name,ox in [(False,"Core",9),(True,"Dock",119)]:
        (width,height),holes,parts=board(wifi)
        rows=atoms(root/name/"pcb"/(name+".epcb2"),"PCB")
        svg.extend([f'<text x="{ox}" y="20" font-size="3.5">{name.upper()}   /   {width} × {height} mm</text>',
                    f'<g transform="translate({ox} 24)">',
                    f'<rect width="{width}" height="{height}" rx=".5" fill="#105449" stroke="#507e70" stroke-width=".18"/>'])
        for x,y in holes:
            svg.append(f'<circle cx="{x}" cy="{height-y}" r="1.6" fill="#0d2028" stroke="#adc4a3" stroke-width=".18"/>')
        traces=defaultdict(list)
        for (kind,_),v in rows.items():
            if kind=="LINE":
                x,y,u,w=[v[k]*.0254 for k in ("startX","startY","endX","endY")]
                traces[v["layerId"]].append(f'M{x:.3f} {height-y:.3f}L{u:.3f} {height-w:.3f}')
            if kind=="VIA":
                x,y=v["centerX"]*.0254,height-v["centerY"]*.0254
                svg.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r=".245" fill="#092324" stroke="#dcbe72" stroke-width=".14"/>')
        for layer,color in [(2,"#4394a0"),(1,"#80c6a1")]:
            svg.append(f'<path fill="none" stroke="{color}" stroke-width=".18" stroke-linecap="round" d="{"".join(traces[layer])}"/>')
        for p in parts:
            x,y=p.xy
            points=lands(p)
            w=max(abs(a)+c/2 for a,b,c,d,h in points)+.32
            h=max(abs(b)+d/2 for a,b,c,d,t in points)+.32
            svg.append(f'<g transform="translate({x} {height-y})"><title>{p.ref} · {escape(p.value)}</title>')
            svg.append(f'<rect x="{-w:.2f}" y="{-h:.2f}" width="{2*w:.2f}" height="{2*h:.2f}" fill="none" stroke="#c8e5c7" stroke-width=".1"/>')
            for i,(dx,dy,a,b,drill) in enumerate(points):
                radius=.9 if drill and i else 0
                svg.append(f'<rect x="{dx-a/2:.3f}" y="{-dy-b/2:.3f}" width="{a}" height="{b}" rx="{radius}" fill="#f4c672"/>')
                if drill:
                    svg.append(f'<circle cx="{dx:.3f}" cy="{-dy:.3f}" r="{drill/2}" fill="#092225"/>')
            if p.ref.startswith("J") or p.ref.startswith("U"):
                label=p.ref+(" "+p.value if p.ref not in ["J1","J2","J3","J4","J5"] else "")
                ty=.5 if p.ref=="U1" else h+1.6
                svg.append(f'<text class="silk" x="0" y="{ty}" text-anchor="middle">{label}</text>')
            svg.append('</g>')
        svg.append('</g>')
    svg.extend(['<path stroke="#9bdfba" stroke-width=".55" d="M9 110h10"/><text x="21" y="111" font-size="2.6">TOP</text>',
                '<path stroke="#4394a0" stroke-width=".55" d="M35 110h10"/><text x="47" y="111" font-size="2.6">BOTTOM</text>',
                '<text x="251" y="111" text-anchor="end" font-size="2.6">J1  /  GND   ·   TX CORE   ·   RX CORE   ·   GND</text></svg>'])
    write(root/"layout.svg","\n".join(svg)+"\n")
