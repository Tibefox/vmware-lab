"""Offline checks. No real course data, guest credentials, WPS or VMware required."""

import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import Mock

from docx import Document
from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from report import build
from vm_lab import archive, batch


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        sample = self.root / "sample.png"
        Image.new("RGB", (80, 60), "white").save(sample)
        self.pic = archive(sample, self.root, 2, "1", "sample")
        self.template = self.root / "template.docx"
        d = Document()
        row = d.add_table(rows=1, cols=3).rows[0]
        row.cells[0].merge(row.cells[1]).text = "Date"
        row.cells[2].text = "pending"
        d.add_paragraph("Section 1")
        d.save(self.template)
        self.plan = self.root / "plan.json"
        self.output = self.root / "report.docx"
        self.cfg = {
            "archive": str(self.pic.parent),
            "fields": [
                {
                    "table": 1,
                    "row": 1,
                    "label_col": 1,
                    "label": "Date",
                    "before": "pending",
                    "value": "today",
                }
            ],
            "sections": [
                {
                    "anchor": "Section 1",
                    "blocks": [
                        {
                            "text": "Test result",
                            "file": self.pic.name,
                            "caption": "sample",
                        }
                    ],
                }
            ],
        }

    def generate(self):
        self.plan.write_text(json.dumps(self.cfg), encoding="utf8")
        build(self.template, self.plan, self.output)

    def test_report_keeps_template_and_label(self):
        before = self.template.read_bytes()
        self.generate()
        self.assertEqual(before, self.template.read_bytes())
        doc = Document(self.output)
        self.assertEqual(len(doc.inline_shapes), 1)
        self.assertEqual(doc.tables[0].cell(0, 0).text, "Date")
        self.assertEqual(doc.tables[0].cell(0, 2).text, "today")
        with self.assertRaises(FileExistsError):
            self.generate()

    def test_missing_anchor(self):
        self.cfg["sections"][0]["anchor"] = "Absent"
        with self.assertRaisesRegex(ValueError, "anchor"):
            self.generate()
        self.assertFalse(self.output.exists())

    def test_archive_refuses_replacement(self):
        with self.assertRaises(FileExistsError):
            archive(self.root / "sample.png", self.root, 2, "01", "sample")
        self.pic.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "hash"):
            self.generate()

    def test_batch_reports_guest_failure(self):
        job = self.root / "case.cmd"
        job.write_bytes(b"@exit /b 3\r\n")

        def simulate(op, *args):
            if op == "copyFileFromGuestToHost":
                args[-1].write_bytes(b"3" if args[-1].name == "rc.txt" else b"error")

        vm = Mock()
        vm.call.side_effect = simulate
        with self.assertRaisesRegex(ValueError, "guest returned failure"):
            batch(vm, job, self.root, r"C:\Temp", [])
        self.assertEqual(
            sum(c.args[0] == "runProgramInGuest" for c in vm.call.call_args_list), 1
        )

    def test_http_checks_stay_local(self):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(500)
                self.end_headers()
                self.wfile.write(b"test error")

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Handler) as srv:
            worker = threading.Thread(target=srv.serve_forever, daemon=True)
            worker.start()
            try:

                def case(**kwargs):
                    self.plan.write_text(
                        json.dumps([{"label": "example", "path": "/", **kwargs}]),
                        encoding="utf8",
                    )
                    return subprocess.run(
                        [
                            sys.executable,
                            SCRIPTS / "http_check.py",
                            f"http://127.0.0.1:{srv.server_port}",
                            self.plan,
                        ],
                        capture_output=True,
                        check=False,
                        timeout=10,
                    )

                self.assertEqual(
                    case(status=500, contains=["test error"]).returncode, 0
                )
                self.assertNotEqual(case(status=200).returncode, 0)
                self.assertIn(
                    b"cross-origin", case(path="https://example.invalid/").stderr
                )
                self.assertIn(b"--post", case(form={"n": 1}).stderr)
            finally:
                srv.shutdown()
                worker.join()


if __name__ == "__main__":
    unittest.main()
