"""Rover project CLI. Python 3.10+, standard library only."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILLS=Path(__file__).resolve().parent
ROOT=SKILLS.parent
OUTPUT=ROOT/"output"
FIRMWARE=SKILLS/"rover-bench/firmware"
for d in ("rover-eda/scripts","rover-select/scripts","rover-bench/firmware",
          "rover-bench/scripts","rover-media/scripts"):
    sys.path.insert(0,str(SKILLS/d))
from selection import assess,summary
import boards
from eprj import write,json_file
from inspect_eda import inspect,probe

EXAMPLES=SKILLS/"rover-select/examples"
BENCH=EXAMPLES/"bench.json"
PROJECT=OUTPUT/"hardware"
TEMPLATES=SKILLS/"rover-project/templates"

def hardware_dir(value):
    """Keep project files under output. Scratch builds go under output/.work."""
    path=Path(value)
    if not path.is_absolute():
        if path.parts[:1]==("output",):
            path=ROOT/path
        elif path.parts[:1]==("hardware",):
            path=OUTPUT/path
        else:
            path=OUTPUT/".work"/path
    path=path.resolve()
    if path!=PROJECT.resolve() and (OUTPUT/".work").resolve() not in path.parents:
        raise ValueError("工程路径必须是 output/hardware 或 output/.work 内的临时目录。")
    return path

def read(path):
    path=Path(path)
    if path.parts[:1]==("examples",) and not path.exists():
        path=EXAMPLES.joinpath(*path.parts[1:])
    return json.loads(path.read_text(encoding="utf-8-sig"))

def preflight(c,demo):
    if demo:
        if c!=read(BENCH) or c.get("confirmed") is not False:
            raise ValueError("样例模式只适用于未经修改的 bench.json。")
    elif c.get("confirmed") is not True:
        raise ValueError("先展示选型结果，取得用户确认后在配置副本标记 confirmed。")
    result=assess(c)
    if result["issues"] or result["questions"]:
        raise ValueError(summary(c))
    if c["shunt_mohm"]!=1 or c.get("platform","g0b1")!="g0b1":
        raise ValueError("超出现有板型或采样配置，请调整板级定义和固件再生成。")
    if c["mode"] in ("can","uart") and c[c["mode"]]["protocol"]!="bench-v1":
        raise ValueError("先为指定驱动实现协议适配并验证。")
    if c["speed_mps"]>1.2 or c["rated_wheel_rpm"]>3276.7:
        raise ValueError("目标超出当前指令或转速编码范围，请同步更新固件和调试台。")

def build(root,c,demo,replace=False):
    """Regenerate the current board set in scratch space, then publish checked files."""
    import preview,project,viewer,header,step_models,interconnect
    preflight(c,demo)
    root=hardware_dir(root)
    if root.exists() and not replace:
        raise ValueError("目录已存在。确认 Git 已保留手工改动后加 --replace，或用临时目录试生成。")
    work=OUTPUT/".work"
    work.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        target=Path(tmp)
        json_file(target/"profile.json",c)
        write(target/"selection.md",summary(c))
        write(target/"rover.h",header.render(c))
        interconnect.export(target)
        parts=[]
        for name,d in boards.boards().items():
            project.generate(target,name)
            parts.extend(d["board"][2])
            print(name,reread(target,name))
        preview.render(target)
        step_models.generate(target/"models",parts)
        viewer.render(target)
        shutil.copytree(target,root,dirs_exist_ok=replace)
        expire_review(root)

def expire_review(root):
    """Invalidate only known generated evidence after replacing board sources."""
    review=root/"REVIEW_ONLY"
    for name in boards.boards():
        (root/(name+"-drc.json")).unlink(missing_ok=True)
        if review.is_dir() and review.resolve().parent==root.resolve():
            for suffix in ("-3D.png","-DRAFT.zip","-DRAFT.tsv"):
                (review/(name+suffix)).unlink(missing_ok=True)
    if root==PROJECT:
        from validation import refresh
        refresh(OUTPUT)

def reread(root,name):
    """Audit the emitted files alone: netlist, clearances, connectivity, planes, placement."""
    from readback import verify as audit,assembly
    facts=audit(root,name)
    if facts["netlist_diff"] or facts["problems"]:
        raise ValueError(f"{name} 网表差异 {facts['netlist_diff']}，几何问题 {facts['detail']}")
    facts["fitted_models"]=assembly(root,name)
    return {k:v for k,v in facts.items() if k not in ("netlist_diff","problems","detail","board")}

def check(root,eda=False,preview=False,fill=False):
    import interconnect
    root=hardware_dir(root)
    interconnect.wiring()
    failures=[]
    for name,d in boards.boards().items():
        try:
            facts=reread(root,name)
            print(name,"Python",facts,flush=True)
            if eda or preview or fill:
                report=inspect(root,name,preview=preview,expected=d["board"][2],save_pours=fill)
                if fill:
                    facts=reread(root,name)
                report["python"]=facts
                json_file(root/(name+"-drc.json"),report)
                if report["failures"]:
                    failures.append(f"{name} {report['failures']}")
        except (ValueError,OSError,RuntimeError,KeyError) as e:
            failures.append(f"{name} {e}")
    if failures:
        raise ValueError("\n".join(failures))
    if root==PROJECT and (eda or preview or fill):
        from validation import refresh
        refresh(OUTPUT)

def restore(*,config=None,eda=False,preview=False,fill=False):
    """Bootstrap a missing hardware tree from the skills, never merge into a user's project."""
    from subtitles import export
    if PROJECT.exists() or PROJECT.is_symlink():
        raise ValueError("output/hardware 已存在，未覆盖。用 check 复核，或运行 build trial --demo 另存。")
    c=read(config or BENCH)
    if not boards.LAYOUT.exists():
        preflight(c,config is None)
        from solve import save
        print("缺少 copper.json，先重新布线并独立检查。",flush=True)
        save()
    build(PROJECT,c,config is None)
    for name in ("README.md","docs/接口.md"):
        target=OUTPUT/name
        target.parent.mkdir(parents=True,exist_ok=True)
        try:
            with (TEMPLATES/name).open("rb") as src, target.open("xb") as dest:
                shutil.copyfileobj(src,dest)
        except FileExistsError:
            print("保留已有文档",name)
    export(OUTPUT/"media",preserve=True)
    print("已生成 Core 和 Dock，Python 回读通过。",flush=True)
    report=OUTPUT/"docs/验证.md"
    if not report.exists():
        from validation import render
        text=render(OUTPUT)
        with report.open("x",encoding="utf-8",newline="\n") as f:
            f.write(text)
    if eda or preview or fill:
        check(PROJECT,eda,preview,fill)
    else:
        print("尚未执行嘉立创原生检查。需要时运行 check --preview --fill。")

# Source subsets and licenses are recorded in rover-project/references/嘉立创技能来源.md.
EDA_SKILLS={
    "easyeda-cli":("0bbcd31",7,"133208cdd7bd25d68552b924f6d08906eea47b4fcfa4c2d37311fcaf9593e9db"),
    "easyeda-format":("c0ffeb4",750,"6ae23206d19270a1ae897a378ec67dfbf81c0bc7ff3ffde6ec80b301b86c26c2"),
    "easyeda-eprj3":("594be6e",162,"9d9ee6b516b37aaefa05b124217f9efe4488fd29746c8406c80a5be16ff33ce9"),
}

def skill_digest(folder):
    """Hash sorted UTF-8 paths and contents, independent of Git line endings."""
    ignored={".git","node_modules",".cache",".dsh","eval/.build","eval/.intake","format","tmp","dist"}
    paths=[]
    for base,dirs,names in os.walk(folder):
        relative=Path(base).relative_to(folder)
        dirs[:]=[d for d in dirs if (relative/d).as_posix() not in ignored]
        paths.extend((relative/f).as_posix() for f in names if f not in (".DS_Store","Thumbs.db"))
    digest=hashlib.sha256()
    for path in sorted(paths):
        data=(folder/path).read_bytes().replace(b"\r\n",b"\n")
        digest.update(path.encode("utf-8")+b"\0"+data+b"\0")
    return len(paths),digest.hexdigest()

def verify_eda_skill(folder):
    revision,count,digest=EDA_SKILLS[folder.name]
    actual,checksum=skill_digest(folder)
    if actual!=count or checksum!=digest:
        raise ValueError(f"{folder.name} 与官方 {revision} 不一致，实有 {actual} 个文件，预期 {count} 个。请核对版本、路径和内容。")
    return count

def portable(*,reroute=False):
    """Prove that skills alone can regenerate the two boards in an empty workspace."""
    with tempfile.TemporaryDirectory(prefix="Rover 迁移 ") as tmp:
        root=Path(tmp)
        skip=shutil.ignore_patterns("__pycache__","*.py[co]",".build-*","wifi_local.py","*.log",".git",
                                    "node_modules",".cache",".venv")
        skills=shutil.copytree(SKILLS,root/"skills",ignore=skip)
        total=sum(verify_eda_skill(skills/name) for name in EDA_SKILLS)
        if reroute:
            (skills/boards.LAYOUT.relative_to(SKILLS)).unlink(missing_ok=True)
            print("正在临时副本中从零布线，原来的 copper.json 保持不变。",flush=True)
        local=skills/"runtime/python/python.exe"
        exe=local if sys.platform=="win32" and local.is_file() else sys.executable
        for command in ("restore","check"):
            p=subprocess.run([exe,"-IB","-X","utf8",skills/"rover.py",command],cwd=root,
                             capture_output=True,encoding="utf-8",errors="replace")
            if p.returncode:
                raise RuntimeError(f"迁移 {command} 失败\n{p.stdout}{p.stderr}")
        output=root/"output"
        files=["README.md","docs/接口.md","docs/验证.md","media/分镜.md","media/console.png","hardware/rover.h",
               "hardware/Core-pinout.csv","hardware/JST-harness.csv","hardware/JST-harness.svg",
               "hardware/layout.svg","hardware/3D.html","hardware/selection.md",
               "hardware/profile.json"]
        files.extend(f"media/rover-{t}s.srt" for t in (15,45,90))
        for name in boards.boards():
            files.extend([f"hardware/{name}/{name}.eprj3",f"hardware/{name}/pcb/{name}.epcb2",
                          f"hardware/{name}/sch/{name}/Circuit.esch2",f"hardware/{name}/sch/{name}/{name}.ecfg",
                          f"hardware/{name}-BOM.csv",f"hardware/{name}-schematic.svg"])
        for name in files:
            if not (output/name).stat().st_size:
                raise ValueError("迁移后文件为空 "+name)
        import step_models
        models={step_models.model(p) for d in boards.boards().values() for p in d["board"][2] if p.fit}
        if {p.stem for p in (output/"hardware/models").glob("*.step") if p.stat().st_size}!=models:
            raise ValueError("迁移后 STEP 模型与拟装件不符")
        print(f"仅复制 skills 后恢复成功，Core 和 Dock 均通过独立 Python 回读。{len(EDA_SKILLS)} 套嘉立创技能共 {total} 个文件一致。")

def native_flags(q):
    q.add_argument("--eda",action="store_true",help="使用嘉立创桌面版检查原理图和 PCB")
    q.add_argument("--preview",action="store_true",help="另查 Gerber、贴装坐标、3D 装配与截图")
    q.add_argument("--fill",action="store_true",help="仅回写原生重铺铜结果")

def main():
    import can_update,interconnect
    if sys.argv[1:2]==["wifi"]:
        import wifi
        return wifi.main(sys.argv[2:])
    ap=argparse.ArgumentParser()
    cmds=ap.add_subparsers(dest="cmd",required=True)
    cmds.add_parser("wifi",help="筛选常见 Wi-Fi 模块和开发板，wifi --help 查看筛选条件")
    can_update.register(cmds)
    interconnect.register(cmds)
    q=cmds.add_parser("select")
    q.add_argument("config",nargs="?",type=Path,default=BENCH)
    q=cmds.add_parser("build")
    q.add_argument("output",nargs="?",type=Path,default=PROJECT,help="默认 output/hardware，短名称用于 output/.work 下试生成")
    q.add_argument("--replace",action="store_true",help="替换生成的同名文件，先用 Git 保留手工修改")
    q.add_argument("--config",type=Path,default=BENCH)
    q.add_argument("--demo",action="store_true")
    q=cmds.add_parser("check")
    q.add_argument("folder",nargs="?",type=Path,default=PROJECT)
    native_flags(q)
    q=cmds.add_parser("restore",help="仅凭 skills 恢复丢失的硬件工程和配套资料，默认离线校验")
    q.add_argument("--config",type=Path,help="已确认的配置，默认用未确认的 bench.json 做演示")
    native_flags(q)
    q=cmds.add_parser("portable",help="仅复制 skills 到独立空目录，恢复并再次校验，不改当前工程")
    q.add_argument("--reroute",action="store_true",help="先删除临时副本的铜缓存，验证自动布线")
    q=cmds.add_parser("console")
    q.add_argument("--port",type=int,default=8765)
    q.add_argument("--bridge",help="Pico W 内网 IP[:8766–8769]，默认 J1，省略参数则离线模拟")
    q.add_argument("--take",action="store_true",help="45 秒循环录屏脚本，仅模拟")
    cmds.add_parser("route",help="改动布局或网络后重新布线，独立检查通过才保存")
    cmds.add_parser("probe",help="检测嘉立创 EDA 客户端，将本机版本的格式定义存到 output/.work/eda.json")
    cmds.add_parser("subtitles",help="从 output/media/分镜.md 生成同目录 SRT")
    cmds.add_parser("test",help="运行项目自检")
    args=ap.parse_args()
    if args.cmd=="can-check":
        can_update.run(args)
    if args.cmd=="link":
        interconnect.run(args)
    if args.cmd=="select":
        print(summary(read(args.config)))
    if args.cmd=="build":
        build(args.output,read(args.config),args.demo,args.replace)
    if args.cmd=="check":
        check(args.folder,args.eda,args.preview,args.fill)
    if args.cmd=="restore":
        restore(config=args.config,eda=args.eda,preview=args.preview,fill=args.fill)
    if args.cmd=="portable":
        portable(reroute=args.reroute)
    if args.cmd=="console":
        from console import serve
        serve(args.port,args.bridge,args.take,OUTPUT/"logs")
    if args.cmd=="route":
        from solve import save
        save()
    if args.cmd=="probe":
        print(json.dumps(probe(OUTPUT/".work/eda.json"),ensure_ascii=False,indent=2))
    if args.cmd=="subtitles":
        from subtitles import export
        export(OUTPUT/"media")
    if args.cmd=="test":
        import unittest
        suite=unittest.defaultTestLoader.discover(str(SKILLS/"rover-project/tests"))
        if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
            sys.exit(1)

if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,RuntimeError) as e:
        sys.exit(str(e))
