"""Insert verified evidence under unique template anchors. Never overwrite the source."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph
from PIL import Image


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def paragraphs(d):
    yield from d.paragraphs
    seen = set()
    for t in d.tables:
        for row in t.rows:
            for cell in row.cells:
                if cell._tc in seen:
                    continue
                seen.add(cell._tc)
                yield from paragraphs(cell)


def after(anchor, text="", pt=10.5, keep=False, center=False):
    el = OxmlElement("w:p")
    anchor._p.addnext(el)
    p = Paragraph(el, anchor._parent)
    fmt = p.paragraph_format
    fmt.keep_together = True
    fmt.keep_with_next = keep
    fmt.space_after = Pt(4)
    fmt.line_spacing = 1.08
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if text:
        r = p.add_run(text)
        r.font.size = Pt(pt)
        r.font.name = "Times New Roman"
        r._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "宋体")
    return p


def build(template, plan, output):
    require(
        template.suffix.lower() == output.suffix.lower() == ".docx",
        "convert legacy files with wps.ps1 first",
    )
    cfg = json.loads(plan.read_text(encoding="utf-8-sig"))
    doc = Document(template)
    refs = list(paragraphs(doc))
    for field in cfg.get("fields", []):
        # Address the row by physical cells, avoiding duplicate grid columns in merged tables.
        require(
            field["table"] > 0 and field["row"] > 0,
            "use one-based table and row indices",
        )
        row = doc.tables[field["table"] - 1].rows[field["row"] - 1]
        cells = [
            x
            for i, x in enumerate(row.cells)
            if i == 0 or x._tc is not row.cells[i - 1]._tc
        ]
        col = field["label_col"] - 1
        require(
            0 <= col < len(cells) - 1 and cells[col].text.strip() == field["label"],
            "check label: " + field["label"],
        )
        target = cells[col + 1]
        require(
            target.text.strip() == field["before"].strip()
            and not target._tc.xpath(".//w:drawing|.//w:pict|.//w:tbl|.//w:fldChar"),
            "check destination: " + field["label"],
        )
        require(len(target.paragraphs) == 1, "complex field: edit separately")
        target.paragraphs[0].text = str(field["value"])
    used = set()
    count = 0
    hashes = set()
    archive = plan.parent / cfg["archive"]
    index = {}
    if (archive / "index.jsonl").is_file():
        for line in (
            (archive / "index.jsonl").read_text(encoding="utf-8-sig").splitlines()
        ):
            v = json.loads(line)
            index[v["file"]] = v["sha256"]
    require(cfg["sections"], "empty plan")
    for sec in cfg["sections"]:
        name = sec["anchor"].strip()
        candidates = [x for x in refs if x.text.strip() == name]
        require(
            name and name not in used and len(candidates) == 1,
            "ambiguous/missing anchor: " + name,
        )
        used.add(name)
        cursor = candidates[0]
        width = float(sec.get("width_cm", cfg.get("width_cm", 14)))
        height = float(cfg.get("height_cm", 13))
        require(width > 0 and height > 0, "invalid bounds")
        require(sec["blocks"], "empty section")
        for block in sec["blocks"]:
            if block.get("text"):
                cursor = after(cursor, block["text"], keep=bool(block.get("file")))
            if not block.get("file"):
                require(block.get("text"), "empty block")
                continue
            filename = block["file"]
            path = archive / filename
            require(
                path.resolve().parent == archive.resolve() and path.name == filename,
                "expected one archived filename",
            )
            h = hashlib.sha256(path.read_bytes()).hexdigest()
            require(
                h == index.get(filename, block.get("sha256")),
                "missing or mismatched source hash: " + filename,
            )
            require(block["caption"].strip(), "missing caption")
            hashes.add(h)
            with Image.open(path) as im:
                w, hgt = im.size
                im.verify()
            cursor = after(cursor, keep=True, center=True)
            cursor.add_run().add_picture(
                str(path),
                width=Cm(min(width, height * w / hgt)),
                height=Cm(min(height, width * hgt / w)),
            )
            count += 1
            cursor = after(cursor, f"图 {count}　{block['caption']}", 9.5, center=True)
    with output.open("xb") as stream:
        doc.save(stream)
    Document(output)
    with ZipFile(output) as z:
        actual = {
            hashlib.sha256(z.read(s)).hexdigest()
            for s in z.namelist()
            if s.startswith("word/media/")
        }
    require(hashes <= actual, "embedded image verification failed")
    print("Sections:", len(used), "Figures:", count, "File:", output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("template", "plan", "output"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    build(a.template, a.plan, a.output)
