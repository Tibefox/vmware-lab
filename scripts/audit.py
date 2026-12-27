"""Check WPS PDF, original evidence, ordered sections and per-page thumbnails."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader


def validate(a):
    doc = PdfReader(str(a.pdf))
    issues = []
    pages = [p.extract_text() or "" for p in doc.pages]
    text = "\n".join(pages)

    def squash(t):
        return re.sub(r"\s+", "", t).lower()

    for term in a.require:
        if squash(term) not in squash(text):
            issues.append("missing " + term)
    for term in a.exclude:
        if squash(term) in squash(text):
            issues.append("unexpected " + term)

    def sections(t):
        return re.findall(a.pattern, t, flags=re.IGNORECASE | re.MULTILINE)

    ids = sections(text)
    for file in a.compare:
        baseline = "\n".join(p.extract_text() or "" for p in PdfReader(str(file)).pages)
        if not ids or ids != sections(baseline):
            issues.append("review section order vs " + file.name)
    if a.figures is not None:
        nums = re.findall(r"(?m)^\s*图\s*(\d+)(?=\s|[、.])", text)
        if list(map(int, nums)) != list(range(1, a.figures + 1)):
            issues.append("check caption numbering " + str(nums))
    if a.archive:
        entries = (
            (a.archive / "index.jsonl").read_text(encoding="utf-8-sig").splitlines()
        )
        if not entries:
            issues.append("empty image index")
        for line in entries:
            entry = json.loads(line)
            path = a.archive / entry["file"]
            if (
                path.resolve().parent != a.archive.resolve()
                or not path.is_file()
                or hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]
            ):
                issues.append("archive mismatch " + path.name)
    if not pages:
        issues.append("no pages")
    a.render.mkdir(parents=True, exist_ok=False)
    subprocess.run(
        [a.pdftoppm, "-png", "-r", "100", str(a.pdf), str(a.render / "p")], check=True
    )
    files = sorted(a.render.glob("p-*.png"), key=lambda f: int(f.stem[2:]))
    if len(files) != len(pages):
        issues.append("page count changed")
    for i, path in enumerate(files):
        if i % 12 == 0:
            sheet = Image.new(
                "RGB", (4 * 230, ((min(12, len(files) - i) + 3) // 4) * 325), "#dddddd"
            )
        with Image.open(path) as im:
            if im.convert("L").getextrema()[0] > 245:
                issues.append("blank page " + str(i + 1))
            im.thumbnail((224, 298))
            x, y = (i % 4) * 230, ((i % 12) // 4) * 325
            sheet.paste(im, (x, y + 19))
            ImageDraw.Draw(sheet).text((x + 4, y + 2), str(i + 1), fill="black")
        if i % 12 == 11 or i == len(files) - 1:
            sheet.save(a.render / f"sheet-{i // 12 + 1:02d}.jpg", quality=90)
    print("Pages", len(pages), "Sections", ids, "Render", a.render)
    if issues:
        sys.exit("\n".join(issues))
    print(
        "Automated checks passed. Inspect rendered pages and evidence before release."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("render", type=Path)
    parser.add_argument("--pdftoppm", default="pdftoppm")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--figures", type=int)
    parser.add_argument("--compare", action="append", type=Path, default=[])
    parser.add_argument("--pattern", default=r"\bSection\s+(\d+)\s*[-–.]")
    for key in ("require", "exclude"):
        parser.add_argument("--" + key, action="append", default=[])
    validate(parser.parse_args())
