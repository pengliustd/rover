"""Rover project CLI. Python 3.10+, standard library only."""
import argparse
import json
import sys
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
    if c["shunt_mohm"]!=1 or c.get("platform","h723")!="h723":
        raise ValueError("超出现有板型或采样配置，请调整板级定义和固件再生成。")
    if c["mode"] in ("can","uart") and c[c["mode"]]["protocol"]!="bench-v1":
        raise ValueError("先为指定驱动实现协议适配并验证。")
    if c["speed_mps"]>1.2 or c["rated_wheel_rpm"]>3276.7:
        raise ValueError("目标超出当前指令或转速编码范围，请同步更新固件和调试台。")

def build(root,c,demo,replace=False):
    """Regenerate the current board set in scratch space, then publish checked files."""
    import preview,project,viewer,header,step_models,shutil,tempfile
    preflight(c,demo)
    root=hardware_dir(root)
    if root.exists() and not replace:
        raise ValueError("目录已存在。确认 Git 已保留手工改动后加 --replace，或用临时目录试生成。")
    work=OUTPUT/".work"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        target=Path(tmp)
        json_file(target/"profile.json",c)
        write(target/"selection.md",summary(c))
        write(target/"rover.h",header.render(c))
        parts=[]
        for name,d in boards.boards().items():
            project.generate(target,name)
            parts.extend(d["board"][2])
            print(name,reread(target,name))
        preview.render(target)
        step_models.generate(target/"models",parts)
        viewer.render(target)
        shutil.copytree(target,root,dirs_exist_ok=True)
        for name in boards.boards():
            # A successful report must never describe a previous generation.
            (root/(name+"-drc.json")).unlink(missing_ok=True)

def reread(root,name):
    """Audit the emitted files alone: netlist, clearances, connectivity, planes, placement."""
    from readback import verify as audit,assembly
    facts=audit(root,name)
    if facts["netlist_diff"] or facts["problems"]:
        raise ValueError(f"{name} 网表差异 {facts['netlist_diff']}，几何问题 {facts['detail']}")
    facts["fitted_models"]=assembly(root,name)
    return {k:v for k,v in facts.items() if k not in ("netlist_diff","problems","detail","board")}

def check(root,eda=False,preview=False,fill=False):
    root=hardware_dir(root)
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

def main():
    ap=argparse.ArgumentParser()
    cmds=ap.add_subparsers(dest="cmd",required=True)
    q=cmds.add_parser("select")
    q.add_argument("config",nargs="?",type=Path,default=BENCH)
    q=cmds.add_parser("build")
    q.add_argument("output",nargs="?",type=Path,default=PROJECT,help="默认 output/hardware，短名称用于 output/.work 下试生成")
    q.add_argument("--replace",action="store_true",help="替换生成的同名文件，先用 Git 保留手工修改")
    q.add_argument("--config",type=Path,default=BENCH)
    q.add_argument("--demo",action="store_true")
    q=cmds.add_parser("check")
    q.add_argument("folder",nargs="?",type=Path,default=PROJECT)
    q.add_argument("--eda",action="store_true")
    q.add_argument("--preview",action="store_true",help="另查 Gerber、贴装坐标、3D 装配与截图")
    q.add_argument("--fill",action="store_true",help="仅回写原生重铺铜结果")
    q=cmds.add_parser("console")
    q.add_argument("--port",type=int,default=8765)
    q.add_argument("--bridge",help="Pico W 的内网 IP，省略则离线模拟")
    q.add_argument("--take",action="store_true",help="45 秒循环录屏脚本，仅模拟")
    cmds.add_parser("route",help="改动布局或网络后重新布线，独立检查通过才保存")
    cmds.add_parser("probe",help="检测嘉立创 EDA 客户端，将本机版本的格式定义存到 output/.work/eda.json")
    cmds.add_parser("subtitles",help="从 output/media/分镜.md 生成同目录 SRT")
    cmds.add_parser("test",help="运行项目自检")
    args=ap.parse_args()
    if args.cmd=="select":
        print(summary(read(args.config)))
    if args.cmd=="build":
        build(args.output,read(args.config),args.demo,args.replace)
    if args.cmd=="check":
        check(args.folder,args.eda,args.preview,args.fill)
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
