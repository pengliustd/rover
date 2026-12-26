"""Export each contiguous shot table to a UTF-8 SubRip track."""
from pathlib import Path
import re

def stamp(second):
    return f"00:{second//60:02}:{second%60:02},000"

def render(text):
    tracks={}
    for seconds,body in re.findall(r"^## (\d+)s [^\n]+\n(.*?)(?=^## |\Z)",text,re.M|re.S):
        end=0
        entries=[]
        for start,stop,words in re.findall(r"^\|(\d+)–(\d+)\|[^|\n]+\|([^|\n]+)\|$",body,re.M):
            start,stop=int(start),int(stop)
            if start!=end or stop<=start:
                raise ValueError(f"时间码不连续 {seconds}s / {start}")
            end=stop
            entries.append(f"{len(entries)+1}\n{stamp(start)} --> {stamp(stop)}\n{words}\n")
        if end!=int(seconds):
            raise ValueError(seconds)
        tracks[seconds]="\n".join(entries)
    if not tracks:
        raise ValueError("没有分镜表")
    return tracks

def export(folder):
    for length,data in render((folder/"分镜.md").read_text(encoding="utf8")).items():
        f=folder/f"rover-{length}s.srt"
        f.write_text(data,encoding="utf-8")
        print(f)

if __name__=="__main__":
    export(Path(__file__).resolve().parents[3]/"output/media")
