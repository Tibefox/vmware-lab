"""Keep private progress in the course, optionally archive a reviewed report once."""

import argparse
import datetime
import hashlib
import json
import shutil
import sys
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("chapter", type=int)
    p.add_argument(
        "details",
        type=Path,
        help="JSON: state, verified, next, evidence, optional environment and open_issues",
    )
    p.add_argument("--release", type=Path)
    p.add_argument("--dest", type=Path)
    a = p.parse_args()
    root = a.root.resolve(strict=True)
    d = json.loads(a.details.read_text(encoding="utf-8-sig"))
    if not all(
        isinstance(d.get(k), str) and d[k].strip()
        for k in ["state", "verified", "next"]
    ):
        sys.exit("Need state, verified, next")
    if not isinstance(d.get("evidence"), list):
        sys.exit("Expected evidence array")
    files = []
    for rel in d["evidence"]:
        f = (root / rel).resolve(strict=True)
        if not f.is_relative_to(root) or not f.is_file():
            sys.exit("Expected course file: " + str(f))
        files.append((f.relative_to(root), sha(f)))
    if bool(a.release) != bool(a.dest):
        sys.exit("Use both --release and --dest")
    if a.release:
        if not files or d.get("reviewed") is not True or d.get("open_issues"):
            sys.exit(
                "Resolve issues, inspect evidence and set reviewed=true before archiving"
            )
        ext = a.release.suffix.lower()
        if ext not in (".doc", ".docx", ".pdf") or ext != a.dest.suffix.lower():
            sys.exit("Use same format. Convert first.")
        magic = {
            ".doc": bytes.fromhex("d0cf11e0a1b11ae1"),
            ".docx": b"PK",
            ".pdf": b"%PDF-",
        }[ext]
        with a.release.open("rb") as src:
            if not src.read(8).startswith(magic):
                sys.exit("File format mismatch")
        h = sha(a.release)
        a.dest.parent.mkdir(parents=True, exist_ok=True)
        if not a.dest.exists():
            with a.release.open("rb") as src, a.dest.open("xb") as out:
                shutil.copyfileobj(src, out)
        if h != sha(a.dest):
            sys.exit("Archive differs. No replacement. Review both files.")
        files.append((a.dest.resolve(), h))
    stamp = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    md = root / "00 自动化进度.md"
    lines = ["", f"## 实验 {a.chapter:02d} · {d['state']} · {stamp}"]
    for key, label in [
        ("environment", "环境"),
        ("verified", "已验证"),
        ("open_issues", "待处理"),
        ("next", "下一步"),
    ]:
        if d.get(key):
            lines.append("- " + label + "　" + str(d[key]))
    for f, h in files:
        lines.append("- " + str(f) + "　SHA256 " + h)
    with md.open("a", encoding="utf8") as out:
        out.write("\n".join(lines) + "\n")
    print(md)


if __name__ == "__main__":
    main()
