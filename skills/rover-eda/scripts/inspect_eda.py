"""Validate and open a temporary copy. Keep manual edits and existing sessions intact."""
import json
import os
import shutil
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from boards import board
from eprj import json_file


def cli(*args):
    exe=os.getenv("ROVER_EDA") or shutil.which("lceda-pro") or shutil.which("easyeda-pro")
    if not exe:
        raise RuntimeError("Set ROVER_EDA to the EasyEDA Pro 4.1 executable")
    p=subprocess.run([exe,*args],capture_output=True,encoding="utf-8",timeout=120)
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


def compare(parts,wifi):
    target={p.ref:dict(value=p.value,footprint=p.package,
            pins={str(i):n for i,(_,n) in enumerate(p.pins,1)}) for p in board(wifi)[2]}
    return [f"{ref}: {parts.get(ref)} != {target.get(ref)}" for ref in sorted(set(target)|set(parts))
            if parts.get(ref)!=target.get(ref)]


def inspect(root,name,detail=None,preview=False):
    folder=root/name
    files=[f for f in folder.rglob("*") if f.suffix in (".esch2",".epcb2",".ecfg")]
    if len(files)!=3:
        raise ValueError("Expected exactly three design sources")
    with ThreadPoolExecutor(3) as pool:
        checks=list(pool.map(validate,files))
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        copy=shutil.copytree(folder,Path(tmp)/name)
        session=cli("open","--headless","--path",(copy/(name+".eprj3")).resolve().as_posix())["sessionId"]
        try:
            result=cli("invoke","--session",session,"--args",json.dumps({"preview":preview}),"--code-file",Path(__file__).with_name("readback.js").resolve().as_posix())
        finally:
            if cli("session","close","--session",session,"--destroy")["status"]!="closed":
                raise RuntimeError("Session not closed: "+session)
    files_out=result.pop("preview",None)
    if detail:
        json_file(detail,result)
    sch,pcb=result["schematic"],result["pcb"]
    errors=[(k,d) for k,v in result.items() for d in compare(v["parts"],name=="Dock")]
    report=dict(board=name,format_files=len(checks),components=len(sch["parts"]),
                pins=sum(len(p["pins"]) for p in sch["parts"].values()),mismatches=errors,
                sch_drc=dict(Counter(d["type"]+"/"+d["rule"] for d in sch["drc"])),
                pcb_drc=dict(Counter(d["errorType"] for d in pcb["drc"]["violations"])),
                pcb_state=pcb["drc"]["state"],session_closed=True)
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
