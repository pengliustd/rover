"""Deterministic EasyEDA Pro 4.1 folder projects, generated from board contracts."""
import json
import uuid

def uid(*fields):
    return uuid.uuid5(uuid.NAMESPACE_URL, "rover-a0/" + "/".join(map(str,fields))).hex[:16]

def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))

def mil(v):
    return round(v / .0254, 4)

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")

def json_file(path, data):
    write(path, json.dumps(data, indent=2, ensure_ascii=False)+"\n")

class Stream:
    def __init__(self):
        self.lines = []

    def doc(self, kind, id_, title, **meta):
        self.ticket = 0
        self.add("DOCHEAD", None, docType=kind, uuid=id_, client=uid("client"), editVersion="2.3.0")
        self.add("META", "META", title=title, source="", **meta)

    def add(self, kind, id_=None, **body):
        self.ticket += 1
        head = dict(type=kind, ticket=self.ticket)
        if kind != "DOCHEAD":
            head["id"] = id_ or "e"+str(self.ticket)
        self.lines.append(dump(head)+"||"+dump(body)+"|")
        return head.get("id")

    def save(self, path):
        write(path, "\n".join(self.lines)+"\n")

def font(size=7,align="LEFT_MIDDLE"):
    return dict(rotation=0,color=None,fillColor=None,fontFamily=None,fontSize=size,
                underline=False,italic=False,fontWeight=False,strikeout=False,align=align)
