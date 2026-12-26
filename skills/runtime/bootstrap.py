"""Build the isolated Windows runtime from a local CPython installation, without pip."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
TARGET = HERE / "python"

# The desktop CLI needs HTTP on localhost, XML and ZIP, but no TLS or GUI bindings.
SKIP = {"__pycache__", "site-packages", "test", "tests", "idlelib", "tkinter",
        "turtledemo", "ensurepip", "venv", "sqlite3", "pydoc_data"}
EXTENSIONS = {
    "_asyncio", "_bz2", "_ctypes", "_decimal", "_elementtree", "_lzma",
    "_multiprocessing", "_overlapped", "_queue", "_socket", "_uuid", "_wmi",
    "_zoneinfo", "_zstd", "pyexpat", "select", "unicodedata",
}
SMOKE = """
import sys, base64, html, struct, math, zlib, hashlib, zipfile, uuid, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from xml.etree import ElementTree
import subprocess, tempfile
home = Path(sys.executable).parent.resolve()
assert all(Path(p).resolve().is_relative_to(home) for p in sys.path)
assert ElementTree.fromstring('<pcb/>').tag == 'pcb'
assert hashlib.sha256(b'').digest_size == 32
print('Rover CPython', sys.version.split()[0], 'isolated in skills/runtime/python', file=sys.stderr)
"""


def prepare(folder):
    source = Path(sys.base_prefix)
    stem = "python" + sys.winver.replace(".", "")
    for name in ("python.exe", stem + ".dll", "LICENSE.txt"):
        shutil.copyfile(source / name, folder / name)
    for file in source.glob("vcruntime*.dll"):
        shutil.copyfile(file, folder / file.name)
    for file in (source / "DLLs").iterdir():
        if ((file.suffix == ".pyd" and file.stem in EXTENSIONS)
                or file.match("libffi*.dll") or file.name in ("zlib1.dll", "libtommath.dll")):
            shutil.copyfile(file, folder / file.name)
    lib = source / "Lib"
    with ZipFile(folder / (stem + ".zip"), "w", ZIP_DEFLATED) as archive:
        for root, dirs, names in os.walk(lib):
            dirs[:] = sorted(d for d in dirs if d not in SKIP)
            for name in sorted(names):
                if name.endswith(".py"):
                    path = Path(root) / name
                    archive.write(path, path.relative_to(lib))
    (folder / (stem + "._pth")).write_text(f"{stem}.zip\n.\n", encoding="ascii")
    subprocess.run([folder / "python.exe", "-I", "-B", "-X", "utf8", "-c", SMOKE],
                   check=True, timeout=60)


def main():
    if (TARGET / "python.exe").is_file():
        return
    if os.name != "nt" or sys.implementation.name != "cpython" or sys.version_info < (3, 10):
        sys.exit("Use a standard Windows CPython 3.10+ installation to prepare the runtime.")
    if TARGET.exists():
        sys.exit("skills/runtime/python is incomplete. Move it aside and retry.")
    # Only expose a complete runtime. Concurrent first launches can share the winner.
    with TemporaryDirectory(dir=HERE, prefix=".build-") as tmp:
        folder = Path(tmp) / "python"
        folder.mkdir()
        prepare(folder)
        try:
            folder.rename(TARGET)
        except FileExistsError:
            if not (TARGET / "python.exe").is_file():
                raise


if __name__ == "__main__":
    main()
