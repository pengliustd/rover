"""Read-only supplementary checks for the Rover folder projects. Requires Node >= 18."""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import subprocess
import sys

SKILLS = Path(__file__).resolve().parents[2]
HARDWARE = SKILLS.parent / "output/hardware"
SOURCE = SKILLS / "easyeda-format/validate-source.js"
PROJECT = SKILLS / "easyeda-eprj3/scripts"


def run_node(node, *args):
    proc = subprocess.run([node, *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=90, stdin=subprocess.DEVNULL)
    if proc.returncode not in (0, 1) or not proc.stdout.strip():
        raise RuntimeError(f"{Path(args[0]).name} 退出码 {proc.returncode} {proc.stderr.strip()[:500]}")
    return proc


def result(node, script, *args):
    proc = run_node(node, script, *args, "--json")
    try:
        value = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{script.name} 返回的 JSON 无法解析，{exc}") from exc
    if proc.returncode and not (isinstance(value, dict) and
                                 (value.get("errors") or value.get("ok") is False)):
        raise RuntimeError(f"{script.name} 退出码 {proc.returncode}，未返回校验错误详情。")
    return value


def netlists(node, folder):
    """Compare named pins. The PCB CLI reports a count only for pads without a net."""
    def read(*flags):
        return result(node, PROJECT / "netlist.js", "--dir", folder, *flags)

    def pins(docs):
        return Counter((p["ref"], str(p["num"]), n["name"])
                       for doc in docs for n in doc["nets"] for p in n["pins"])

    sheets, pcbs = read(), read("--pcb")
    if not sheets or len(pcbs) != 1:
        raise ValueError(f"{folder.name} 应含原理图和单个 PCB。")
    sch, pcb = pins(sheets), pins(pcbs)
    nc = sum(len(s["unconnected"]) for s in sheets)
    pads = pcbs[0]["pads"]
    duplicates = [k for k, n in Counter((ref, num) for ref, num, _ in sch.elements()).items() if n > 1]
    return {
        "ok": bool(sch) and not duplicates and sch == pcb and pads == sch.total() + nc,
        "connected": sch.total(), "unconnected": nc, "pads": pads,
        "sch_only": sorted((sch - pcb).elements()), "pcb_only": sorted((pcb - sch).elements()),
        "duplicate_pins": duplicates,
    }


def check_board(node, folder):
    if not folder.is_dir() or len(list(folder.glob("*.eprj3"))) != 1:
        raise ValueError(f"{folder} 应含一个 .eprj3 工程索引。")
    report = {"sources": {}, "project": result(node, PROJECT / "validate.js", "--dir", folder)}
    for suffix in (".ecfg", ".esch2", ".epcb2"):
        files = sorted(folder.rglob("*" + suffix))
        if not files:
            report["project"]["errors"].append("缺少 " + suffix)
        for path in files:
            doc = result(node, SOURCE, path)
            report["sources"][path.relative_to(folder).as_posix()] = {
                "ok": doc["ok"], "summary": doc["summary"], "problems": doc["problems"]
            }
    clean = not report["project"]["errors"] and all(
        s["ok"] is True and s["summary"]["error"] == 0 for s in report["sources"].values()
    )
    report["netlist"] = netlists(node, folder) if clean else None
    report["ok"] = clean and report["netlist"]["ok"]
    return report


def show(board, report):
    print(board, "通过" if report["ok"] else "未通过")
    for name, source in report["sources"].items():
        s = source["summary"]
        print(f"  {name}  错误 {s['error']}，警告 {s['warning']}，提示 {s['info']}  {s['byCode']}")
        for issue in source["problems"][:5]:
            if issue["severity"] != "info":
                print(f"    行 {issue.get('fileLine', '?')} {issue['code']} {issue['message']}")
    project = report["project"]
    print(f"  目录索引与引用  错误 {len(project['errors'])}，警告 {len(project['warnings'])}")
    for message in (project["errors"] + project["warnings"])[:5]:
        print("   ", message)
    n = report["netlist"]
    if n is None:
        print("  格式检查失败，跳过网表比对。")
        return
    print(f"  原理图有网 {n['connected']} 脚，空网 {n['unconnected']} 脚，PCB 共 {n['pads']} 焊盘。")
    for field in ("sch_only", "pcb_only", "duplicate_pins"):
        if n[field]:
            print(f"  {field}  共 {len(n[field])} 项，前五项 {n[field][:5]}")


def main():
    p = argparse.ArgumentParser(description="用仓库中的两套 EasyEDA 校验器只读检查 Core 和 Dock。")
    p.add_argument("root", nargs="?", type=Path, default=HARDWARE, help="含 Core、Dock 的硬件目录")
    p.add_argument("--board", choices=("Core", "Dock"), help="只检查其中一板")
    p.add_argument("--node", default="node", help="Node.js 18+ 可执行文件路径或命令名")
    p.add_argument("--json", action="store_true", help="在标准输出保留完整问题列表")
    args = p.parse_args()
    try:
        node = shutil.which(args.node)
        if not node:
            raise RuntimeError("未找到 Node.js 18+。可用 --node 指定路径，默认 Python 校验不依赖它。")
        version = run_node(node, "--version").stdout.strip()
        if int(version.lstrip("v").split(".")[0]) < 18:
            raise RuntimeError(f"当前 Node.js {version}，离线工具需要 18 或更高版本。")
        names = (args.board,) if args.board else ("Core", "Dock")
        checks = {name: check_board(node, args.root.resolve() / name) for name in names}
        ok = all(r["ok"] for r in checks.values())
        if args.json:
            print(json.dumps(dict(node=version, ok=ok, boards=checks), ensure_ascii=False, indent=2))
        else:
            print("Node.js", version, "离线格式与有网引脚检查")
            for name, report in checks.items():
                show(name, report)
            print("另用 rover.cmd check 核对空网位号与板级设计，用 check --eda 复核铺铜、飞线和原生 DRC。")
        return 0 if ok else 1
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError, TypeError, KeyError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False) if args.json else
              f"离线检查未完成，{exc}", file=sys.stdout if args.json else sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
