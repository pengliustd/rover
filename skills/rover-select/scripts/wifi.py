"""Offline Wi-Fi candidate filter. No project writes or BOM substitutions."""
import argparse
import json
from math import isfinite
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "references/wifi.json"
WARNING = ("仅筛选候选。Dock U1 使用 Pico W，J5 外接 5 V。J1–J4 送出 5 V，UART 为 3.3 V。"
           "替换须另核四路并发和供电。"
           "芯片 CAN 控制器还需独立收发器、引脚和固件，不能直连 CANH/CANL。")


def catalog(path=CATALOG):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    items = []
    for family in data["families"]:
        fields = {k: v for k, v in family.items() if k != "parts"}
        for name, antenna, width, length in family["parts"]:
            items.append(dict(fields, name=name, antenna=antenna, width_mm=width, length_mm=length,
                              dock=name == data["dock_part"], checked=data["checked"]))
    if len(set(r["name"] for r in items)) != len(items) or sum(r["dock"] for r in items) != 1:
        raise ValueError("清单中有重名型号或缺失当前 Dock 的器件。")
    return items


def quote_totals(path, rows):
    """Use only user-provided comparable quotations for the same batch size."""
    q = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    n, prices = q["quantity"], q["prices"]
    if type(n) is not int or n <= 0 or not isinstance(prices, dict) or not prices:
        raise ValueError("报价需要正整数 quantity 和非空 prices。")
    names = {row["name"] for row in rows}
    totals = {}
    for name, item in prices.items():
        if name not in names:
            raise ValueError(f"报价型号未在清单中找到 {name}")
        unit, support, setup = (item[k] for k in ("module_cny", "support_cny", "setup_cny"))
        if any(type(x) not in (int, float) or not isfinite(x) or x < 0 for x in (unit, support, setup)):
            raise ValueError(f"{name} 价格须为非负有限数。")
        totals[name] = round((unit + support) * n + setup, 2)
    return totals


def candidates(rows, *, form=None, band=None, wifi6=False, antenna=None, can=None, supply=None,
               current_ma=None, max_size=None, dock=False, search=None):
    for row in rows:
        if dock and not row["dock"]:
            continue
        if search and search.casefold() not in " ".join((row["vendor"], row["name"], row["chip"])).casefold():
            continue
        if form and form != row["form"] or antenna and antenna != row["antenna"]:
            continue
        if band and band not in row["bands"] or wifi6 and row["wifi"] < 6:
            continue
        if can and row["can"] != can and not (can == "classic" and row["can"] == "fd"):
            continue
        if supply is not None and not row["supply_v"][0] <= supply <= row["supply_v"][1]:
            continue
        if current_ma is not None:
            need = row["source_ma"]
            if need is None or current_ma < need or (current_ma == need and row.get("strict_ma")):
                continue
        if max_size and (row["width_mm"] > max_size[0] or row["length_mm"] > max_size[1]):
            continue
        yield row


def positive(text):
    n = float(text)
    if not isfinite(n) or n <= 0:
        raise argparse.ArgumentTypeError("需要大于零的有限数。")
    return n


def summary(row):
    form = "开发板" if row["form"] == "board" else "模组"
    ant = "板载天线" if row["antenna"] == "onboard" else "外接天线"
    power = row["supply_pin"] + " 引脚 " + "–".join(f"{v:.1f}" for v in row["supply_v"]) + " V"
    amps = row["source_ma"]
    power += " 电流待核" if amps is None else f" {'>' if row.get('strict_ma') else '≥'}{amps} mA"
    can = {"unknown": "CAN 待核", "none": "无原生 CAN", "fd": "CAN FD", "classic": "经典 TWAI"}[row["can"]]
    if row["channels"]:
        can = f"{row['channels']}×{can}"
    band = "/".join(map(str, row["bands"]))
    cost = "" if "batch_cny" not in row else f" · 整批 ¥{row['batch_cny']:.2f}"
    mark = "【现用 Dock】" if row["dock"] else ""
    return (f"{mark}{row['name']} · {form} · {row['width_mm']}×{row['length_mm']} mm · "
            f"Wi-Fi {row['wifi']} {band} GHz · {ant}{cost}\n"
            f"  {power} · {row['uart']} · {can} · {row['note']}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="rover wifi", description="离线筛选 Wi-Fi 模组和开发板，保留当前底板。")
    ap.add_argument("--dock", action="store_true", help="只看现有底板的选用件")
    ap.add_argument("--search", help="厂商、模组型号或芯片名的一部分")
    ap.add_argument("--form", choices=("module", "board"), help="模组或开发板")
    ap.add_argument("--band", type=float, choices=(2.4, 5), help="所需 Wi-Fi 频段，单位 GHz")
    ap.add_argument("--wifi6", action="store_true", help="支持 Wi-Fi 6")
    ap.add_argument("--antenna", choices=("onboard", "external"), help="板载或外接天线")
    ap.add_argument("--can", choices=("classic", "fd"), help="芯片原生 CAN 能力，经典模式也纳入 FD 控制器")
    ap.add_argument("--supply", type=positive, help="输入电压 V，Pico 按 VSYS，其余按模组电源")
    ap.add_argument("--current-ma", type=positive, help="独享的供电能力 mA，排除资料未给最低值的候选")
    ap.add_argument("--max-size", type=positive, nargs=2, metavar=("W", "L"), help="标称本体宽、长上限 mm")
    ap.add_argument("--quotes", type=Path, help="只比较已有本地人民币报价的候选，按整批费用排序")
    ap.add_argument("--json", action="store_true", help="列出完整字段和厂家资料链接")
    args = vars(ap.parse_args(argv))
    as_json, quotes = args.pop("json"), args.pop("quotes")
    try:
        all_rows = catalog()
        rows = list(candidates(all_rows, **args))
        if quotes:
            totals = quote_totals(quotes, all_rows)
            rows = [dict(r, batch_cny=totals[r["name"]]) for r in rows if r["name"] in totals]
            rows.sort(key=lambda r: r["batch_cny"])
    except (KeyError, TypeError, ValueError, OSError, OverflowError) as exc:
        ap.error(f"清单或报价文件有误，{exc}")
    if as_json:
        print(json.dumps(dict(count=len(rows), candidates=rows, note=WARNING), ensure_ascii=False, indent=2))
    else:
        print(f"符合条件的候选 {len(rows)} 项。{WARNING}")
        for row in rows:
            print(summary(row))
        if not rows:
            print("没有已知满足全部条件的候选。请核对端口、电压、天线、外形和已提供的报价。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
