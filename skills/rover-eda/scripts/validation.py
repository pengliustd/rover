"""Render only the review evidence present in this workspace. Keep bench notes intact."""
import csv
import json
from pathlib import Path

START="<!-- rover-check:start -->"
END="<!-- rover-check:end -->"
BENCH=Path(__file__).resolve().parents[2]/"rover-project/references/台架验收.md"

def summary(output):
    root=output/"hardware"
    rows=[START,"## 当前硬件与检查记录","",
          "STM32G0B1VET6 核心板与 Pico W 调试底板均为四层。主控方案使用两路 FDCAN，固件与装车尚待验证。","",
          "|板卡|BOM 位号|拟装件|网表差异|PCB DRC|飞线|原理图警告组|STEP 实例|",
          "|---|---:|---:|---:|---|---:|---:|---:|"]
    notes=[]
    for name in ("Core","Dock"):
        with (root/f"{name}-BOM.csv").open(encoding="utf-8-sig",newline="") as f:
            parts=list(csv.DictReader(f))
        fitted=sum(p["Fit"]=="yes" for p in parts)
        report=root/f"{name}-drc.json"
        if not report.is_file():
            rows.append(f"|{name}|{len(parts)}|{fitted}|未运行|未运行|—|—|—|")
            continue
        data=json.loads(report.read_bytes())
        checks=data["python"]
        warnings=sum(n for k,n in data["sch_drc"].items() if k.startswith("warn/"))
        rows.append(f"|[{name}](../hardware/{report.name})|{len(parts)}|{fitted}|{len(data['mismatches'])}|"
                    f"{data['pcb_state']}|{data['ratlines']}|{warnings}|{data.get('step_parts','未导出')}|")
        notes.append(f"- **{name}** 嘉立创专业版 {data['client']} 回读铜层 {data['copper_layers']}，"
                     f"{data['pins']} 脚，{checks['nets']} 个网络，{checks['tracks']} 段线，{checks['vias']} 个过孔，"
                     f"{data['poured']} 个铜区。Python 最小异网间距 {checks['min_gap']} mm，"
                     f"底层跨电源分割信号 {len(checks['split_crossings'])} 个。")
        for w in data.get("sch_details",[]):
            notes.append(f"  - 原理图 `{w['rule']}` 涉及 {', '.join(w['refs'])}。"
                         "涉及物料匹配时，下单前核对库属性、制造商型号、订货后缀和自定义封装。")
        if data["failures"]:
            notes.append("  - 未通过项目包括 "+"、".join(data["failures"])+"。")
        if "step_parts" in data:
            notes.append(f"  - [客户端 3D 截图](../hardware/REVIEW_ONLY/{name}-3D.png) 与 [BOM](../hardware/{name}-BOM.csv)。"
                         f"Gerber 核对了四个铜层、板框、{data['npth']} 个非镀孔及 {data['via_drills']} 个过孔钻孔记录。"
                         f"坐标表含 {data['placements']} 个位号，装配前剔除未装件和测试点。")
    rows.extend(["",*notes,"",
        "原生数据只来自当前目录的嘉立创报告。没有报告时不会沿用历史结论。"
        "如修改了设计或仅执行了离线恢复，运行 `.\\skills\\rover.cmd check --preview --fill` 更新检查和审查导出。"
        "运行 `.\\skills\\rover.cmd check` 和 `.\\skills\\rover.cmd test` 复核 Python 结果。","",
        "内层连通按 0.2 mm 网格估算，跨区判断依据线段中心线，未计算阻抗、压降与温升。"
        "系统库模型与 [本地装配示意](../hardware/3D.html) 均需对照实物核对尺寸。"
        "所有导出仅用于审查。参见[接口与投板前事项](接口.md)。",END])
    return "\n".join(rows)

def render(output):
    return "# 复现与验收\n\n"+summary(output)+"\n\n"+BENCH.read_text(encoding="utf8").rstrip()+"\n"

def refresh(output):
    """Only replace the generated block in a marked report."""
    target=output/"docs/验证.md"
    if not target.is_file():
        return
    text=target.read_text(encoding="utf8")
    before,begin,tail=text.partition(START)
    _,end,after=tail.partition(END)
    if begin and end:
        target.write_text(before+summary(output)+after,encoding="utf8",newline="\n")
