#!/usr/bin/env python3
"""Runs INSIDE the quarantine VM. Builds a review export of one repo/skill:
text files copied as-is, everything else listed in manifest.yaml with a flag.
Usage: normalise.py <src_dir> <out_dir>"""
import hashlib
import os
import re
import shutil
import sys
import unicodedata

MAX_BYTES = 1_000_000
MAX_LINE = 2000
ARCHIVE_EXT = {".zip", ".docx", ".xlsx", ".pptx", ".jar", ".whl", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar", ".egg", ".apk"}
BYTECODE_EXT = {".pyc", ".pyo", ".class", ".wasm", ".so", ".dll", ".exe", ".dylib", ".node", ".o"}
PICKLE_EXT = {".pkl", ".pickle", ".pt", ".pth", ".bin", ".ckpt", ".joblib"}
INVISIBLE = re.compile("[\U000E0000-\U000E007F​-‏‪-‮⁠-⁤⁦-⁩﻿]")


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def main(src, out):
    src = os.path.abspath(src)
    files_dir = os.path.join(out, "files")
    os.makedirs(files_dir, exist_ok=True)
    rows = []
    for root, dirs, names in os.walk(src, followlinks=False):
        dirs[:] = [d for d in dirs if d != ".git"]
        for d in list(dirs):
            p = os.path.join(root, d)
            if os.path.islink(p):
                rows.append((os.path.relpath(p, src), "", 0, ["symlink->" + os.readlink(p)], False))
        for n in names:
            p = os.path.join(root, n)
            rel = os.path.relpath(p, src)
            flags = []
            if os.path.islink(p):
                rows.append((rel, "", 0, ["symlink->" + os.readlink(p)], False))
                continue
            data = open(p, "rb").read()
            sha = hashlib.sha256(data).hexdigest()
            ext = os.path.splitext(n)[1].lower()
            if n.startswith(".") or any(part.startswith(".") for part in rel.split(os.sep)[:-1]):
                flags.append("hidden")
            if ext in ARCHIVE_EXT or data[:4] in (b"PK\x03\x04", b"\x1f\x8b\x08\x00"):
                flags.append("archive")
            if ext in BYTECODE_EXT or data[:4] in (b"\x7fELF", b"MZ\x90\x00"):
                flags.append("bytecode_or_native")
            if ext in PICKLE_EXT:
                flags.append("pickle_like")
            if os.access(p, os.X_OK):
                flags.append("executable")
            text = None
            if b"\x00" not in data[:8192]:
                try:
                    text = data.decode("utf-8")
                except UnicodeDecodeError:
                    flags.append("non_utf8")
            else:
                flags.append("binary")
            exported = False
            if text is not None:
                lines = text.splitlines()
                if len(data) > MAX_BYTES:
                    flags.append(f"oversize_{len(data)}B")
                if any(len(l) > MAX_LINE for l in lines):
                    flags.append("very_long_line")
                blank_run = max((len(m) for m in re.findall(r"(?:\n[ \t]*){50,}", text)), default=0)
                if blank_run:
                    flags.append("blank_padding")
                inv = len(INVISIBLE.findall(text))
                if inv:
                    flags.append(f"invisible_chars_{inv}")
                if any(unicodedata.category(c) == "Cf" for c in text) and not inv:
                    flags.append("format_chars")
                if len(data) <= MAX_BYTES:
                    dst = os.path.join(files_dir, rel)
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copyfile(p, dst)
                    exported = True
            rows.append((rel, sha, len(data), flags, exported))
    rows.sort()
    with open(os.path.join(out, "manifest.yaml"), "w", encoding="utf-8") as f:
        f.write(f"source: {q(src)}\nfile_count: {len(rows)}\nexported_count: {sum(1 for r in rows if r[4])}\nfiles:\n")
        for rel, sha, size, flags, exported in rows:
            f.write(f"  - path: {q(rel)}\n    size: {size}\n    sha256: {q(sha)}\n    exported: {str(exported).lower()}\n")
            if flags:
                f.write("    flags: [" + ", ".join(q(x) for x in flags) + "]\n")
    print(f"files={len(rows)} exported={sum(1 for r in rows if r[4])} flagged={sum(1 for r in rows if r[3])}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
