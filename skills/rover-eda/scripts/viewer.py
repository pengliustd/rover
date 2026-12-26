"""Generate a portable assembly inspector with no external assets or dependencies."""
import json
from pathlib import Path
import re

import boards
import step_models


def _solids(part):
    """Pack each extruded STEP solid once as its coloured end loop plus offset."""
    step = step_models.shape(part)
    rows = dict(row[:-1].split("=", 1) for row in step.lines)

    def refs(key):
        return re.findall(r"#\d+", rows[key])

    def values(key):
        return [round(float(v), 4) for v in rows[key].split("',")[-1].rstrip(")").lstrip("(").split(",")]

    def loop(face):
        poly = refs(refs(face)[0])[0]
        return [values(key) for key in refs(poly)]

    for style in step.styles:
        colour, solid = refs(style)
        while not rows[colour].startswith("COLOUR_RGB"):
            colour, = refs(colour)
        rgb = sum(round(n*255) << (16-8*i) for i,n in enumerate(values(colour)))
        faces = refs(refs(solid)[0])
        lower = loop(faces[0])[::-1]
        upper = loop(faces[1])
        offset = [round(a-b, 4) for a,b in zip(upper[0], lower[0])]
        yield [rgb, *offset, *(v for point in lower for v in point)]


def _scene():
    models = {}
    scene = {}
    for name, design in boards.boards().items():
        (width, depth), holes, parts = design["board"]
        copper = boards.saved(name)
        components, pads = [], []
        for p in parts:
            for num, _, _, x, y, w, h, drill in boards.pads(p):
                pads.append([x, y, w, h, drill, int(bool(drill and num != "1"))])
            key = step_models.model(p)
            if key:
                if key not in models:
                    models[key] = list(_solids(p))
                components.append([key, *p.xy, p.angle, p.ref, p.value, step_models.height(p)])
        scene[name] = dict(w=width, h=depth, layers=design["layers"], holes=holes,
                           drill=design["npth"], parts=components, pads=pads,
                           via=[[x, y] for _, x, y in copper["vias"]],
                           lines=[line[1:] for line in copper["lines"]],
                           silk=boards.labels(name))
    return dict(models=models, boards=scene)


def render(root):
    data = json.dumps(_scene(), separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")
    script = Path(__file__).with_suffix(".js").read_text(encoding="utf-8")
    page = HTML + "\nconst scene=" + data + ";\n" + script + "\n</script>\n</body></html>\n"
    (Path(root) / "3D.html").write_text(page, encoding="utf-8", newline="\n")


HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ROVER · 3D 装配预览</title>
<style>
*{box-sizing:border-box}
:root{font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif;color:#172d32;background:#f4f7f7}
body{margin:0;display:flex;flex-flow:column;height:100vh;height:100dvh}
header,footer,.bar,.controls,.pair,nav{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header,footer,.bar{justify-content:space-between}
header,footer{background:#fff;padding:14px 3vw}
header{border-bottom:1px solid #d6e1e1}
h1{margin:0;font-weight:500;font-size:17px}
b{font-weight:750;letter-spacing:2px;font-size:18px}
.mark{display:grid;grid-template-columns:repeat(2,8px);gap:3px;transform:rotate(45deg);margin:4px}
i{display:block;background:#126659;border-radius:2px;height:8px}
i:last-child{background:#daa545}
nav{background:#e9eeee;border-radius:9px;gap:3px;padding:3px}
button{border:none;font:inherit;cursor:pointer;color:inherit;background:transparent;padding:7px 14px;border-radius:6px}
button:hover{background:#d7e1df}
button[aria-pressed=true]{color:white;background:#10594f}
button:focus-visible{outline:2px solid #bd8125}
main{flex:auto;display:flex;min-height:0;flex-direction:column;padding:12px 3vw;gap:6px;
background:radial-gradient(ellipse at center,#fff9,transparent 70%),radial-gradient(#dae4e4 .75px,transparent 1px) 50% 50%/19px 19px}
canvas{display:block;flex:1;min-height:0;width:100%;outline:none;touch-action:none;cursor:grab;filter:drop-shadow(0 16px 15px #15392a33)}
canvas:active{cursor:grabbing}
#stats,footer,.hint{color:#52676b}
#stats{font-variant-numeric:tabular-nums}
#info{font-weight:600;max-width:100%;overflow-wrap:anywhere}
.controls{gap:4px;background:#fff;padding:4px;box-shadow:0 1px 6px #17373214;border-radius:10px}
.controls button{min-width:38px}
#percent{font-variant-numeric:tabular-nums;min-width:48px;text-align:center}
footer{font-size:13px;border-top:1px solid #d6e1e1}
@media(max-width:760px){header,footer,.bar{justify-content:center;gap:6px;text-align:center}
header,footer,main{padding:8px}.controls button,button{padding:6px 8px}.hint{display:none}footer{font-size:12px}}
@media(max-height:520px){header,footer,main{padding:4px 10px}.hint,.mark,footer span+span{display:none}button{padding:4px 8px}}
</style></head>
<body>
<header>
<div class="pair"><span class="mark" aria-hidden="true"><i></i><i></i><i></i><i></i></span><b>ROVER</b><h1>3D 装配预览</h1></div>
<nav aria-label="板卡"><button data-board="Core">核心板 Core</button><button data-board="Dock">底板 Dock</button><button data-board="Both">JST 线束连接</button></nav>
</header>
<main>
<div class="bar"><span id="stats"></span><span class="hint">拖动旋转 · 滚轮缩放 · 右键平移 · 单击查看器件</span></div>
<canvas id="board" aria-label="可旋转的装配模型" tabindex="0">请在支持 Canvas 的浏览器打开此文件。</canvas>
<div class="bar"><span id="info" aria-live="polite"></span><div class="pair">
<nav aria-label="角度"><button data-view="iso">立体</button><button data-view="top">顶面</button><button data-view="side">侧面</button><button data-view="bottom">底面</button></nav>
<div class="controls"><button id="minus" aria-label="缩小">−</button><span id="percent"></span><button id="plus" aria-label="放大">＋</button><button id="reset">复位</button></div>
</div></div>
</main>
<footer><span>器件外形、高度和线束走向仅为示意，请按实物及厂商图纸复核。</span><span>离线预览 · 使用方向键旋转，双击复位</span></footer>
<script>
"use strict";"""
