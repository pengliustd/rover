"""Validate and open a temporary copy. Keep manual edits and existing sessions intact."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path
from boards import board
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


def compare(parts,wifi,expected=None):
    target={p.ref:dict(value=p.value,footprint=p.package,
            pins={str(i):n for i,(_,n) in enumerate(p.pins,1)}) for p in expected or board(wifi)[2]}
    return [f"{ref}: {parts.get(ref)} != {target.get(ref)}" for ref in sorted(set(target)|set(parts))
            if parts.get(ref)!=target.get(ref)]


def inspect(root,name,detail=None,preview=False,expected=None,pours=False):
    """expected defaults to the A0 contract. pours rebuilds copper areas first, inner supplies are open until then."""
    folder=root/name
    files=[f for f in folder.rglob("*") if f.suffix in (".esch2",".epcb2",".ecfg")]
    if len(files)!=3:
        raise ValueError("Expected exactly three design sources")
    executable()  # Resolve once, before the parallel validators need it.
    with ThreadPoolExecutor(3) as pool:
        checks=list(pool.map(validate,files))
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        copy=shutil.copytree(folder,Path(tmp)/name)
        session=cli("open","--headless","--path",(copy/(name+".eprj3")).resolve().as_posix())["sessionId"]
        try:
            result=cli("invoke","--session",session,"--timeout","240000","--args",json.dumps({"preview":preview,"pours":pours}),
                       "--code-file",Path(__file__).with_name("readback.js").resolve().as_posix(),timeout=300)
        finally:
            if cli("session","close","--session",session,"--destroy")["status"]!="closed":
                raise RuntimeError("Session not closed: "+session)
    files_out=result.pop("preview",None)
    poured=result.pop("poured",None)
    if detail:
        json_file(detail,result)
    sch,pcb=result["schematic"],result["pcb"]
    errors=[(k,d) for k,v in result.items() for d in compare(v["parts"],name=="Dock",expected)]
    report=dict(board=name,format_files=len(checks),components=len(sch["parts"]),
                pins=sum(len(p["pins"]) for p in sch["parts"].values()),mismatches=errors,
                sch_drc=dict(Counter(d["type"]+"/"+d["rule"] for d in sch["drc"])),
                pcb_drc=dict(Counter(d["errorType"] for d in pcb["drc"]["violations"])),
                pcb_state=pcb["drc"]["state"],session_closed=True)
    if pours:
        report["poured"]=poured
    print(json.dumps(report,ensure_ascii=False)[:1100],flush=True)
    if preview and not errors and files_out:
        import zipfile, io
        archive,placements=map(bytes,files_out)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            if not z.namelist() or z.testzip():
                raise ValueError("Invalid Gerber")
        preview_dir=root/"REVIEW_ONLY"
        preview_dir.mkdir(exist_ok=True)
        (preview_dir/(name+"-DRAFT.zip")).write_bytes(archive)
        (preview_dir/(name+"-DRAFT.tsv")).write_bytes(placements)
    return report
