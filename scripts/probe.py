"""Local tool-chain smoke test. Synthetic files stay outside the course."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from docx import Document
from docx.shared import Pt
from pypdf import PdfReader

scripts = Path(__file__).resolve().parent


def run(*args):
    subprocess.run(list(map(str, args)), check=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--vmx", type=Path, help="optional read-only VMware state check")
    cli.add_argument("--answer", nargs=2, metavar=("PROBE_DIR", "VISIBLE_CODE"))
    a = cli.parse_args()
    if a.answer:
        d = Path(a.answer[0])
        if (
            d.name[:9] != "lab-test-"
            or d.resolve().parent != Path(tempfile.gettempdir()).resolve()
        ):
            sys.exit("Use the temp directory from probe.py")
        if (d / "expected.txt").read_text(encoding="ascii").strip() != a.answer[
            1
        ].upper():
            sys.exit("Visual check failed")
        print(
            "Visual check passed. This does not test guest login or actual application behavior."
        )
        return
    if (
        os.name != "nt"
        or not shutil.which("powershell.exe")
        or not shutil.which("pdftoppm")
    ):
        sys.exit("Need Windows PowerShell, WPS COM and pdftoppm on this host")
    work = Path(tempfile.mkdtemp(prefix="lab-test-"))
    print("Probe directory:", work, flush=True)
    if a.vmx:
        run(sys.executable, scripts / "vm_lab.py", "--vmx", a.vmx, "status")
    wps = ["powershell.exe", "-NoProfile", "-STA", "-File", scripts / "wps.ps1"]
    code = uuid.uuid4().hex[:6].upper()
    (work / "expected.txt").write_text(code, encoding="ascii")
    d = Document()
    d.add_heading("Synthetic test only", level=1)
    d.add_paragraph().add_run("READ " + code).font.size = Pt(36)
    d.save(work / "sample.docx")
    run(
        *wps,
        "-Source",
        work / "sample.docx",
        "-OutDir",
        work / "sample",
        "-Format",
        "pdf",
    )
    run(
        "pdftoppm",
        "-singlefile",
        "-png",
        "-r",
        "85",
        "-x",
        "0",
        "-y",
        "0",
        "-W",
        "650",
        "-H",
        "340",
        work / "sample/review.pdf",
        work / "test",
    )
    run(
        sys.executable,
        scripts / "vm_lab.py",
        "archive",
        work,
        1,
        "01",
        "test",
        work / "test.png",
    )
    f = next(work.glob("04 */*/*.png"))
    d = Document()
    d.add_heading("Section 1 - Tool test", level=1)
    d.save(work / "template.docx")
    cfg = {
        "archive": str(f.parent),
        "sections": [
            {
                "anchor": "Section 1 - Tool test",
                "blocks": [
                    {
                        "file": f.name,
                        "text": "Temporary verification file",
                        "caption": "自检",
                    }
                ],
            }
        ],
    }
    (work / "plan.json").write_text(json.dumps(cfg), encoding="utf8")
    run(
        sys.executable,
        scripts / "report.py",
        work / "template.docx",
        work / "plan.json",
        work / "draft.docx",
    )
    run(
        *wps,
        "-Source",
        work / "draft.docx",
        "-OutDir",
        work / "result",
        "-Format",
        "doc",
    )
    run(
        sys.executable,
        scripts / "audit.py",
        work / "result/review.pdf",
        work / "render",
        "--require",
        "Tool test",
        "--figures",
        "1",
        "--archive",
        f.parent,
    )
    if not any(
        len(pg.images) > 0 for pg in PdfReader(work / "result/review.pdf").pages
    ):
        sys.exit("No image found in PDF")
    print(
        "Open the following rendered image, read the six characters after READ and pass --answer PROBE_DIR CODE"
    )
    print(next((work / "render").glob("p-*.png")))


if __name__ == "__main__":
    main()
