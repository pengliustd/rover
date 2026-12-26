"""Offline preflight for a flat STM32G0B1VET6 binary on the J4 ROM FDCAN path.

No network, adapter, device, or flash access. Only a requested JSON report is written.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct


OUTPUT=Path(__file__).resolve().parents[3]/"output"
BASE=0x08000000
FLASH=512*1024
RAM=0x20000000
PAGE=2048
FRAME=64
BLOCK=256
VECTORS=47*4  # ST startup_stm32g0b1xx.s, 16 core entries and IRQ0..30


def validate(image,sram_kib=128):
    """Conventional ST startup layout, no outer header or application offset."""
    if sram_kib not in (128,144):
        raise ValueError("仅支持 128 或 144 KiB SRAM 配置")
    if not VECTORS+2<=len(image)<=FLASH:
        raise ValueError("镜像过短或超出 STM32G0B1VET6 的 512 KiB Flash")
    sp,reset,nmi,hardfault=struct.unpack_from("<4I",image)
    if sp%8 or not RAM<sp<=RAM+sram_kib*1024:
        raise ValueError(f"初始 MSP 0x{sp:08X} 未按 8 字节对齐或超出所选 SRAM")
    for label,entry in (("Reset",reset),("NMI",nmi),("HardFault",hardfault)):
        offset=(entry & ~1)-BASE
        if not entry & 1 or not VECTORS<=offset<=len(image)-2:
            raise ValueError(f"{label} 向量 0x{entry:08X} 缺少 Thumb 标志或入口不在镜像代码区")
        if image[offset:offset+2]==b"\xff\xff":
            raise ValueError(f"{label} 入口位于空白区域")
    return sp,reset


def blocks(image):
    """AN5405 model. Pad the last data frame, and defer the vector frame to the end."""
    padded=image+b"\xff"*(-len(image)%FRAME)
    # Preserve 256-byte boundaries so each command stays within an erase page.
    for offset in range(BLOCK,len(padded),BLOCK):
        yield offset,padded[offset:offset+BLOCK]
    if len(padded)>FRAME:
        yield FRAME,padded[FRAME:BLOCK]
    yield 0,padded[:FRAME]


def commands(image):
    """Construct only the AN5405 §4.6 address/count and data payloads for the model."""
    for offset,data in blocks(image):
        header=struct.pack(">IB",BASE+offset,len(data)-1)
        yield header,tuple(data[i:i+FRAME] for i in range(0,len(data),FRAME))


def compare(expected,actual):
    if len(expected)!=len(actual):
        raise ValueError(f"回读长度不符，期望 {len(expected)} 字节，收到 {len(actual)} 字节")
    if expected!=actual:
        i=next(i for i,(a,b) in enumerate(zip(expected,actual)) if a!=b)
        raise ValueError(f"回读不一致，首个差异在 0x{BASE+i:08X}")


def simulate(image,sram_kib=128,*,interrupt_at=None):
    """Model an erased target and data frames. This does not implement a CAN transport."""
    sp,reset=validate(image,sram_kib)
    pages=(len(image)+PAGE-1)//PAGE
    target=bytearray(b"\xff"*(pages*PAGE))
    writes=frames=0
    seen=set()
    for header,payloads in commands(image):
        address=int.from_bytes(header[:4],"big")
        offset=address-BASE
        n=header[4]
        if not (n+1==len(payloads)*FRAME and all(len(p)==FRAME for p in payloads)
                and address%FRAME==0 and
                BASE<=address and address+n<BASE+len(target) and offset%PAGE+n<PAGE):
            raise ValueError("模拟写入分块的地址、长度或页边界不符")
        writes+=1
        for j,payload in enumerate(payloads):
            if frames==interrupt_at:
                raise ValueError("模拟传输中断，禁止启动，恢复后须重新擦写并校验")
            start=offset+j*FRAME
            if start in seen or 0 in seen:
                raise ValueError("模拟分块重复或初始向量写入过早")
            seen.add(start)
            target[start:start+FRAME]=payload
            frames+=1
    if seen!=set(range(0,len(image),FRAME)):
        raise ValueError("模拟传输缺帧或越过镜像边界")
    compare(image+b"\xff"*(len(target)-len(image)),target)
    return {
        "mode":"offline_only","target":"STM32G0B1VET6","port":"J4 FDCAN1 PD0/PD1",
        "format":"CAN FD+BRS, standard 11-bit","nominal_bps":250000,"data_bps":1000000,
        "base":f"0x{BASE:08X}","bytes":len(image),"sha256":hashlib.sha256(image).hexdigest(),
        "sram_kib":sram_kib,"msp":f"0x{sp:08X}","reset":f"0x{reset:08X}",
        "page_bytes":PAGE,"pages":pages,"erase_end_exclusive":f"0x{BASE+len(target):08X}",
        "touches_bank2":len(target)>FLASH//2,"simulated_write_commands":writes,
        "simulated_data_frames":frames,"pad_bytes":frames*FRAME-len(image),
        "simulated_compare":"match","readback_file":"not_supplied","hardware_access":False,
    }


def read_bin(path):
    path=Path(path)
    if path.suffix.lower()!=".bin":
        raise ValueError("仅接受从 0x08000000 开始的原始 .bin 文件，请勿改名使用 ELF 或 HEX")
    with path.open("rb") as f:
        data=f.read(FLASH+1)
    if len(data)>FLASH:
        raise ValueError("文件超出 512 KiB Flash")
    return data


def preflight(path,readback=None,sram_kib=128):
    image=read_bin(path)
    report=simulate(image,sram_kib)
    if readback is not None:
        actual=read_bin(readback)
        if Path(path).samefile(readback):
            raise ValueError("镜像和回读文件必须是两个不同文件")
        page_size=report["pages"]*PAGE
        if len(actual) not in (len(image),page_size):
            raise ValueError("回读长度应等于原始镜像长度或本次覆盖的完整页长度")
        compare(image+b"\xff"*(len(actual)-len(image)),actual)
        report.update(readback_file="match",compared_bytes=len(actual))
    return report


def register(subparsers):
    cmd=subparsers.add_parser("can-check",help="J4 原厂 FDCAN 升级镜像离线预检，不访问硬件")
    cmd.add_argument("image",type=Path,help="从 0x08000000 链接的主应用 .bin")
    cmd.add_argument("--readback",type=Path,help="可选，另行获取的同起点 .bin 回读文件")
    cmd.add_argument("--sram-kib",type=int,choices=(128,144),default=128,help="仅实板已核实关闭 SRAM 奇偶校验时选 144")
    cmd.add_argument("--report",type=Path,help="新建 output 下的 JSON 报告，不覆盖已有文件")


def run(args):
    report=preflight(args.image,args.readback,args.sram_kib)
    data=json.dumps(report,indent=2,ensure_ascii=False)+"\n"
    if args.report:
        path=args.report.resolve()
        if OUTPUT.resolve() not in path.parents or path.suffix.lower()!=".json":
            raise ValueError("报告仅可新建为 output 下的 .json 文件")
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("x",encoding="utf-8",newline="\n") as f:
            f.write(data)
    print(data,end="")
    print("仅离线预检。未连接硬件、未烧录，回读文件来源和固件适配性须另行确认。")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    register(parser.add_subparsers(required=True))
    try:
        run(parser.parse_args())
    except (OSError,ValueError) as exc:
        parser.error(str(exc))
