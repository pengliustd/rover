"""Validate and open a temporary copy. Keep manual edits and existing sessions intact."""
import json
import base64
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from eprj import json_file

DETECTOR=Path(__file__).resolve().parents[2]/"easyeda-cli/scripts"
# Record types this project writes. Their fields are bound to the installed client version.
FORMAT_TYPES="""TMPcb TCanvas TLayerWire TLayerPhys TNet TPcbLine TPcbArc TPcbVia TPcbPad THoleDef TPadNetWire
TPcbPoly TPcbFill TPcbPour TPcbPoured TPourType TPcbRegion ERegionType TPcbString TPcbAttr TPcbTeardrop
TMPcbComponent TPcbComplexPolygon TPcbSinglePolygon TRuleTemplate TRuleWire TRuleSelectorWire ERuleType
EPadConnect EPadShapeType EViaType ELayerCode ELayerType TSilkOpts TPreference TMFootprint TMSchematic TMSheet
TMSchComponent TSchAttr TSchPin TSchRect TSchText TWire TSchLine TSchPoly TNetClassWire TDifferentialPairWire
TMSymbol TPart TMDevice TMBoard""".split()


@cache
def detect():
    """Read-only client report from the easyeda-cli skill. It never launches the editor."""
    if os.name=="nt":
        args=["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",
              str(DETECTOR/"detect-easyeda-cli.ps1"),"-Doctor"]
    else:
        args=["bash",str(DETECTOR/"detect-easyeda-cli.sh"),"--doctor"]
    p=subprocess.run(args,capture_output=True,encoding="utf-8-sig",errors="replace",timeout=300)
    try:
        return json.loads(p.stdout)
    except ValueError:
        raise RuntimeError("客户端检测失败："+(p.stderr or p.stdout)[:500]) from None


@cache
def executable():
    """ROVER_EDA wins. Otherwise follow the detector and stop on anything it cannot settle."""
    chosen=os.getenv("ROVER_EDA")
    if chosen:
        return chosen
    found=detect()
    for line in found.get("warnings",[]):
        print("EDA:",line,file=sys.stderr)
    if not found.get("ok"):
        raise RuntimeError("未找到嘉立创 EDA 专业版桌面客户端，CLI 需要 4.1.70 或更高版本。")
    if found.get("ambiguous"):
        raise RuntimeError("同时装有国内版和国际版，请用 ROVER_EDA 指定本次使用的可执行文件。")
    if found["selected"]["cliCapable"] is not True:
        raise RuntimeError("客户端命令行不可用："+found["selected"]["probeError"])
    return found["executable"]


def cli(*args,timeout=120):
    p=subprocess.run([executable(),*args],capture_output=True,encoding="utf-8",timeout=timeout)
    try:
        reply=json.loads(p.stdout)
    except ValueError:
        raise RuntimeError((p.stderr or p.stdout)[:500]) from None
    if not reply.get("ok") or p.returncode:
        raise RuntimeError(str(reply.get("error") or reply.get("value",{}).get("problems"))[:1200])
    return reply["value"]


def validate(path):
    res=cli("format","validate","--file",path.resolve().as_posix())
    if not res["ok"] or res["summary"]["error"] or res["summary"]["warning"]:
        raise ValueError(res["problems"][:5])
    return res["summary"]


def probe(path):
    """Save client facts and this version's format definitions, so offline generation can match them."""
    def define(name):
        try:
            return cli("doc","format","--class-name",name)
        except RuntimeError as e:
            return dict(error=str(e))
    exe=executable()
    info=dict(executable=exe,client=detect(),mode=cli("mode","query"))
    with ThreadPoolExecutor(4) as pool:
        info["format"]=dict(zip(FORMAT_TYPES,pool.map(define,FORMAT_TYPES)))
    json_file(path,info)
    return dict(client=info["client"].get("distribution"),version=info["client"].get("version"),
                mode=info["mode"],types=len(FORMAT_TYPES),
                unknown=[k for k,v in info["format"].items() if "error" in v],saved=str(path))


def compare(parts,expected):
    target={p.ref:dict(value=p.value,footprint=p.package,
            pins={str(i):n for i,(_,n) in enumerate(p.pins,1)}) for p in expected}
    return [f"{ref}: {parts.get(ref)} != {target.get(ref)}" for ref in sorted(set(target)|set(parts))
            if parts.get(ref)!=target.get(ref)]


def manufacturing(archive,placements,expected,vias,holes):
    import csv,io,zipfile
    layers=["TopLayer.GTL","InnerLayer1.G1","InnerLayer2.G2","BottomLayer.GBL"]
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        if z.testzip(): raise ValueError("Gerber 压缩包损坏")
        for layer in layers+["BoardOutlineLayer.GKO"]:
            data=z.read("Gerber_"+layer)
            if b"M02*" not in data or b"D01*" not in data:
                raise ValueError("Gerber 层缺少有效图形 "+layer)
        for layer,count in [("NPTH_Through",holes),("PTH_Through_Via",vias)]:
            drill=z.read("Drill_"+layer+".DRL")
            if sum(row.startswith(b"X") for row in drill.splitlines())!=count:
                raise ValueError("钻孔数不符 "+layer)
    rows=list(csv.DictReader(io.StringIO(placements.decode("utf-16")),delimiter="\t"))
    by_ref={row["Designator"]:row for row in rows}
    if len(rows)!=len(expected) or set(by_ref)!={p.ref for p in expected}:
        raise ValueError("贴装位号与设计不符")
    for p in expected:
        row=by_ref[p.ref]
        offsets=[abs(float(row[key].removesuffix("mm"))-value) for key,value in zip(("Ref X","Ref Y"),p.xy)]
        if (max(offsets)>.001 or row["Footprint"]!=p.package or row["Layer"]!="T"
                or (float(row["Rotation"])-p.angle)%360):
            raise ValueError("贴装原点或角度不符 "+p.ref)
    return dict(gerber=layers,placements=len(rows),npth=holes,via_drills=vias)


def apply_fills(target,original,saved):
    """Only import POURED caches. Never replace a user's PCB with a client-rewritten copy."""
    from eprj import dump
    if target.read_bytes()!=original: raise ValueError("校验中 PCB 被修改，已停止回写")
    rows=[]; pours=set(); fills={}; ticket=0
    for row in original.decode("utf8").splitlines():
        k=json.loads(row.split("||",1)[0])
        if k["type"]=="POURED": continue
        if k["type"]=="POUR": pours.add(k["id"])
        if k["type"]=="DOCHEAD": ticket=0
        ticket=max(ticket,k["ticket"])
        rows.append(row)
    for row in saved.decode("utf8").splitlines():
        h,data=row.split("||",1)
        k=json.loads(h)
        if k["type"]=="POURED" and data!="|":
            _,key=json.loads(k["id"])
            data=data.removesuffix("|")+"|"
            if not json.loads(data[:-1])["pourFill"]: raise ValueError("空铺铜 "+key)
            fills[key]=(k,data)
    if set(fills)!=pours: raise ValueError("铺铜与区域编号不对应")
    for key,(k,data) in sorted(fills.items()):
        ticket+=1; k["ticket"]=ticket
        rows.append(dump(k)+"||"+data)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        f=Path(tmp)/target.name
        f.write_text("\n".join(rows)+"\n",encoding="utf8",newline="\n")
        validate(f)
        if target.read_bytes()!=original: raise ValueError("文件已变动，已停止回写")
        f.replace(target)


def inspect(root,name,*,expected,preview=False,save_pours=False):
    import boards,project
    from readback import docs
    d=boards.boards()[name]
    folder=root/name
    pcb_file=folder/"pcb"/(name+".epcb2")
    original=pcb_file.read_bytes()
    files=[f for f in folder.rglob("*") if f.suffix in (".esch2",".epcb2",".ecfg")]
    if len(files)!=3: raise ValueError("Expected exactly three design sources")
    executable()
    with ThreadPoolExecutor(3) as pool:
        checks=list(pool.map(validate,files))
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        copy=shutil.copytree(folder,Path(tmp)/name)
        session=cli("open","--headless","--path",(copy/(name+".eprj3")).resolve().as_posix())["sessionId"]
        try:
            args=json.dumps({"preview":preview,"save":save_pours})
            result=cli("invoke","--session",session,"--timeout","420000","--args",args,
                       "--code-file",Path(__file__).with_name("readback.js").resolve().as_posix(),timeout=450)
        finally:
            if cli("session","close","--session",session,"--destroy")["status"]!="closed":
                raise RuntimeError("Session not closed: "+session)
        if save_pours: saved=(copy/"pcb"/pcb_file.name).read_bytes()
    sch,pcb=result["schematic"],result["pcb"]
    errors=[(k,err) for k in ("schematic","pcb") for err in compare(result[k]["parts"],expected)]
    stack=result["stack"]
    copper=[i["layerId"] for i in stack["layers"] if i["kind"]=="copper"]
    models={p.ref:project.model_attrs(p).get("3D Model","") for p in expected}
    fitted={ref for ref,v in models.items() if v}
    failures=[]
    report=dict(board=name,client=result["version"],format_files=len(checks),components=len(sch["parts"]),
                pins=sum(len(p["pins"]) for p in sch["parts"].values()),mismatches=errors,
                sch_drc=dict(Counter(d["type"]+"/"+d["rule"] for d in sch["drc"])),
                sch_details=[dict(rule=x["rule"],refs=[p["name"].split("(")[0] for p in x.get("primitives",[])]) for x in sch["drc"]],
                pcb_drc=dict(Counter(d["errorType"] for d in pcb["drc"]["violations"])),
                pcb_state=pcb["drc"]["state"],ratlines=result["ratlines"],copper_layers=copper,
                thickness_mil=stack["totalThickness"],poured=result["poured"],session_closed=True,
                models=sum(bool(v) for v in result["models"].values()),failures=failures)
    if errors: failures.append("网表差异")
    if copper!=[1,15,16,2] or stack["unit"]!="mil" or abs(stack["totalThickness"]-63.235)>.01:
        failures.append("层叠异常")
    if result["models"]!=models: failures.append("3D 模型关联错误")
    if result["poured"]!=len(d["zones"])+len(d["pours"]): failures.append("铺铜数量不符")
    if report["pcb_drc"] or report["pcb_state"]!="passed" or report["ratlines"]!=0: failures.append("PCB DRC 或飞线异常")
    if any(x["type"]!="warn" or x["rule"]!="ATTRMATCHCODE" for x in sch["drc"]): failures.append("原理图检查异常")
    if preview and not failures:
        archive,pos=map(base64.b64decode,result["preview"])
        board=next(x["rows"] for x in docs(pcb_file) if x["kind"]=="PCB")
        report.update(manufacturing(archive,pos,expected,sum(k=="VIA" for k,_ in board),len(d["board"][1])+len(d["npth"])))
        report["step_parts"]=len(result["step"])
        if Counter(result["step"])!=Counter(fitted): failures.append("装配导出缺件 "+str(sorted(fitted-set(result["step"]))))
        png=base64.b64decode(result["pic"],validate=True)
        if not png.startswith(b"\x89PNG\r\n\x1a\n"): failures.append("3D 截图格式错误")
        if not failures:
            review=root/"REVIEW_ONLY"
            review.mkdir(exist_ok=True)
            (review/(name+"-DRAFT.zip")).write_bytes(archive)
            (review/(name+"-DRAFT.tsv")).write_bytes(pos)
            (review/(name+"-3D.png")).write_bytes(png)
    if save_pours and not failures:
        apply_fills(pcb_file,original,saved)
    print(json.dumps(report,ensure_ascii=False)[:1350],flush=True)
    return report
