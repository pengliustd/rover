"""Compare a calibrated meter's time-aligned ms,v,a,w,wh log to a dashboard CSV."""
import argparse
import csv
import math
from bisect import bisect_left
from pathlib import Path

FIELDS=("v","a","w","wh")

def load(path,shift=0):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        rows=[]
        for row in csv.DictReader(f):
            t=float(row["ms"])+shift
            vals=[float(row[k]) for k in FIELDS]
            if not all(map(math.isfinite,[t,*vals])) or (rows and t<=rows[-1][0]):
                raise ValueError("非有限值、重复时间或设备重启，请先分段")
            rows.append((t,vals))
    if len(rows)<2:
        raise ValueError("至少两条记录")
    return rows

def compare(log,meter,offset=0,max_gap=250):
    samples=load(log)
    reference=load(meter,offset)
    times=[t for t,_ in reference]
    diffs=[]
    for t,values in samples:
        if t<times[0] or t>times[-1]:
            continue
        i=max(1,bisect_left(times,t))
        start,a=reference[i-1]
        end,b=reference[i]
        if end-start>max_gap or (diffs and t-diffs[-1][0]>max_gap):
            raise ValueError("采样缺口过长，请分段或核实允许间隔")
        ref=[x+(y-x)*(t-start)/(end-start) for x,y in zip(a,b)]
        diffs.append((t,values,ref))
    if len(diffs)<2:
        raise ValueError("没有充分重叠的时间窗口")
    print("ms",diffs[0][0],diffs[-1][0],"N",len(diffs))
    for j,label in enumerate(FIELDS[:3]):
        errors=[r[j]-ref[j] for _,r,ref in diffs]
        print(label,"bias",sum(errors)/len(errors),"max_abs",max(map(abs,errors)))
    dwh=[diffs[-1][i][3]-diffs[0][i][3] for i in (1,2)]
    print("Wh rover / meter / delta",*dwh,dwh[0]-dwh[1])
    return dwh[0]-dwh[1]

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("log")
    parser.add_argument("meter")
    parser.add_argument("--offset",type=float,default=0)
    parser.add_argument("--max-gap",type=float,default=250)
    compare(**vars(parser.parse_args()))
