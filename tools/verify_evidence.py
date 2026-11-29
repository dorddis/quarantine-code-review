"""Checks a reviewer's YAML verdict against the export: every cited file must exist in
files/, every line number must be in range, and every quote must appear on that line
(or within 2 lines). Prints one line per citation and a summary; exit 1 on any mismatch.
Usage: py -3 -X utf8 verify_evidence.py <export_dir> <verdict.yaml>"""
import re
import sys
from pathlib import Path

import yaml


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def main(export_dir, verdict_path):
    root = Path(export_dir) / "files"
    doc = yaml.safe_load(Path(verdict_path).read_text(encoding="utf-8"))
    cites = []
    for key in ("findings", "injection_attempts"):
        for item in doc.get(key) or []:
            cites.append((key, item))
    bad = 0
    for key, c in cites:
        rel, line, quote = c.get("file", ""), c.get("line"), c.get("quote", "")
        p = (root / rel).resolve()
        if root.resolve() not in p.parents or not p.is_file():
            print(f"FAIL {key} {rel}:{line} file not in export")
            bad += 1
            continue
        lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if not isinstance(line, int) or not 1 <= line <= len(lines):
            print(f"FAIL {key} {rel}:{line} line out of range (1-{len(lines)})")
            bad += 1
            continue
        window = norm(" ".join(lines[max(0, line - 3): line + 2]))
        if norm(quote) and norm(quote) in window:
            print(f"OK   {key} {rel}:{line}")
        else:
            print(f"FAIL {key} {rel}:{line} quote not found near that line")
            bad += 1
    print(f"citations={len(cites)} mismatches={bad} verdict={doc.get('verdict')}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
