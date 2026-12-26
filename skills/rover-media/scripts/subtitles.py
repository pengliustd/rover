"""Export each contiguous shot table to a UTF-8 SubRip track."""
from pathlib import Path
import re
import shutil
import sys

SOURCE = Path(__file__).resolve().parents[1] / "references"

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

def export(folder, preserve=False):
    """Supply missing source files. Restore mode also protects any edited subtitles."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    changed = []
    for name in ("分镜.md", "console.png"):
        dest = folder / name
        if not dest.exists():
            shutil.copyfile(SOURCE / name, dest)
            changed.append(dest)
    try:
        tracks = render((folder / "分镜.md").read_text(encoding="utf-8-sig"))
    except ValueError as exc:
        if not preserve:
            raise
        print(f"保留原分镜与字幕。请检查 {folder/'分镜.md'} 的格式或时间码（{exc}）。", file=sys.stderr)
        return changed
    for length,data in tracks.items():
        f=folder/f"rover-{length}s.srt"
        if preserve and f.exists():
            continue
        f.write_text(data,encoding="utf-8",newline="\n")
        changed.append(f)
        if not preserve:
            print(f)
    return changed

if __name__=="__main__":
    export(Path(__file__).resolve().parents[3]/"output/media")
