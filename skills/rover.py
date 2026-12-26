"""Rover A0 project CLI. Python 3.10+, standard library only."""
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
from audit import verify
from eprj import generate,write,json_file
from inspect_eda import inspect

EXAMPLES=SKILLS/"rover-select/examples"
BENCH=EXAMPLES/"bench.json"
PROJECT=OUTPUT/"hardware/A0"

def hardware_dir(value):
    """Resolve revision names and legacy hardware/... arguments from any working directory."""
    path=Path(value)
    if not path.is_absolute():
        if path.parts[:1]==("output",):
            path=ROOT/path
        elif path.parts[:1]==("hardware",):
            path=OUTPUT/path
        else:
            path=OUTPUT/"hardware"/path
    path=path.resolve()
    if OUTPUT.resolve() not in path.parents:
        raise ValueError("工程和报告请放在 output 下，例如 output/hardware/A1。")
    return path

def read(path):
    path=Path(path)
    if path.parts[:1]==("examples",) and not path.exists():
        path=EXAMPLES.joinpath(*path.parts[1:])
    return json.loads(path.read_text(encoding="utf-8-sig"))

def preflight(c,demo):
    if not isinstance(c.get("revision"),str) or not c["revision"].strip():
        raise ValueError("请为工程指定 revision 版次。")
    if demo:
        if c!=read(BENCH) or c.get("confirmed") is not False:
            raise ValueError("样例模式仅适用于原始未确认 bench.json。")
    elif c.get("confirmed") is not True:
        raise ValueError("先展示选型结果，取得用户确认后在配置副本标记 confirmed。")
    result=assess(c)
    if result["issues"] or result["questions"]:
        raise ValueError(summary(c))
    if c["shunt_mohm"]!=1 or c.get("platform","pico-a0")!="pico-a0":
        raise ValueError("超出 A0 板型或采样配置，请调整板级定义和固件再生成。")
    if c["mode"] in ("can","uart") and c[c["mode"]]["protocol"]!="bench-v1":
        raise ValueError("先为指定驱动实现协议适配并验证。")
    if c["speed_mps"]>1.2 or c["rated_wheel_rpm"]>3276.7:
        raise ValueError("目标超出当前指令或转速编码范围，请同步更新固件和调试台。")

def freeze(root,c):
    json_file(root/"profile.json",c)
    write(root/"selection.md",summary(c))
    mode=c["mode"]
    nodes=c[mode]["nodes" if mode=="can" else "channels"] if mode!="pwm" else [1,2,3,4]
    settings=dict(MODE=mode,NODES=tuple(nodes),CPR_X4=(c.get("encoder") or {}).get("counts_per_rev",0) if mode=="pwm" else 0,
                  DIAMETER=c["wheel_mm"]/1000,TRACK=c["track_mm"]/1000,LIMIT=c["rated_wheel_rpm"],
                  PWM_HZ=c["pwm_hz"] if mode=="pwm" else 16000,
                  UART_BAUD=c["uart"]["baud"] if mode=="uart" else 115200)
    write(root/"settings.py","".join(f"{k} = {v!r}\n" for k,v in settings.items()))
    write(root/"revision.md","# "+c["revision"]+" · 工程审查样例\n\n"+
          "驱动候选 "+c["driver"]+"，本次模式 "+c["mode"]+"。三种接口共板，驱动和四端分流器在板外。"+
          "两板同向安装。J1 与四个 M3 孔锁定。自动布线待电气、装配和热设计复核。"+
          "REVIEW_ONLY 为导出流程验证，禁止直接用于投板。\n")

def build(root,c,demo):
    preflight(c,demo)
    root=hardware_dir(root)
    if root.exists():
        raise ValueError("为保留手工编辑，请输出到新的修订目录。")
    root.mkdir(parents=True)
    freeze(root,c)
    for wifi in (False,True):
        print(generate(root,wifi))
        print(verify(root,wifi))
    from drawing import render
    render(root)

def check(root,eda=False,preview=False):
    root=hardware_dir(root)
    for wifi in (False,True):
        name="Dock" if wifi else "Core"
        print(name,verify(root,wifi))
        if eda or preview:
            report=inspect(root,name,preview=preview)
            json_file(root/(name+"-drc.json"),report)
            if any(report[k] for k in ("mismatches","sch_drc","pcb_drc")) or report["pcb_state"]!="passed":
                raise ValueError(name+" 检查有差异，见报告。")

def main():
    ap=argparse.ArgumentParser()
    cmds=ap.add_subparsers(dest="cmd",required=True)
    q=cmds.add_parser("select")
    q.add_argument("config",nargs="?",type=Path,default=BENCH)
    q=cmds.add_parser("build")
    q.add_argument("output",type=Path,help="版次或 output 下的目录，默认写入 output/hardware/<版次>")
    q.add_argument("--config",type=Path,default=BENCH)
    q.add_argument("--demo",action="store_true")
    q=cmds.add_parser("check")
    q.add_argument("folder",nargs="?",type=Path,default=PROJECT)
    q.add_argument("--eda",action="store_true")
    q.add_argument("--preview",action="store_true")
    q=cmds.add_parser("console")
    q.add_argument("--port",type=int,default=8765)
    q.add_argument("--bridge",help="Pico W 的内网 IP，省略则离线模拟")
    q.add_argument("--take",action="store_true",help="45 秒循环录屏脚本，仅模拟")
    cmds.add_parser("subtitles",help="从 output/media/分镜.md 生成同目录 SRT")
    cmds.add_parser("test",help="运行项目自检")
    args=ap.parse_args()
    if args.cmd=="select":
        print(summary(read(args.config)))
    if args.cmd=="build":
        build(args.output,read(args.config),args.demo)
    if args.cmd=="check":
        check(args.folder,args.eda,args.preview)
    if args.cmd=="console":
        from console import serve
        serve(args.port,args.bridge,args.take,OUTPUT/"logs")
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
