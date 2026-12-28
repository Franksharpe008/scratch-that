"""Black-box tests exercise the same CLI people install."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import openpyxl

SKILL = Path(__file__).resolve().parents[1] / "skills" / "scratch-that"
CLI = SKILL / "scripts" / "check.py"
DEMO = SKILL / "assets" / "demo"


class Audit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plan = self.root / "check.json"

    def cli(self, code, *args):
        r = subprocess.run(
            [sys.executable, str(CLI), *args, "--json"],
            check=False,
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(r.returncode, code, r.stderr + r.stdout)
        data = json.loads(r.stdout)
        self.assertEqual(data["exit_code"], code)
        return data

    def check(self, code, facts, checks):
        self.plan.write_text(
            json.dumps(
                {
                    "version": 1,
                    "source": "approval 01",
                    "facts": facts,
                    "checks": checks,
                }
            )
        )
        return self.cli(code, str(self.plan))

    def field(self, code, fact, filename="note.txt", **selector):
        data = self.check(
            code,
            {"x": fact},
            [dict(file=filename, fact="x", **(selector or {"label": "Rate"}))],
        )
        return data["checks"][0]

    def note(self, body):
        (self.root / "note.txt").write_text(body, encoding="utf-8")

    def sheet(self, formula, expected=85, code=0):
        book = openpyxl.Workbook()
        sheet = book.active
        sheet["A1"] = 20
        sheet["B1"] = 85
        sheet["C1"] = formula
        book.save(self.root / "test.xlsx")
        return self.field(
            code, {"value": expected}, "test.xlsx", sheet=sheet.title, cell="C1"
        )

    def test_charge_and_exception(self):
        d = self.cli(1, "--demo", "stale")
        self.assertEqual(d["counts"], {"pass": 7, "fail": 3, "unverified": 0})
        fails = [
            (x["location"], x["difference"])
            for x in d["checks"]
            if x["status"] == "fail"
        ]
        self.assertEqual(
            fails, [("Invoice!B3", "15"), ("Invoice!B4", "300"), ("Invoice!B6", "300")]
        )
        self.assertTrue(
            all(x["status"] == "pass" for x in d["checks"] if x["fact"] == "rush")
        )
        self.assertIn("previous", d["checks"][6]["reason"])

    def test_customer_example(self):
        report = self.cli(1, str(SKILL / "assets" / "two-customers" / "plan.json"))
        self.assertEqual(report["counts"]["pass"], 6)
        self.assertEqual(
            [r["difference"] for r in report["checks"] if r["status"] == "fail"],
            ["36.00"],
        )

    def test_purchase_order(self):
        d = self.cli(1, str(SKILL / "assets" / "purchase-order" / "plan.json"))
        self.assertEqual(d["counts"], {"pass": 8, "fail": 2, "unverified": 0})
        self.assertEqual(
            [
                (r["fact"], r["difference"])
                for r in d["checks"]
                if r["status"] == "fail"
            ],
            [("price", "0.75"), ("total", "9.00")],
        )

    def test_fixed(self):
        self.assertEqual(self.cli(0, "--demo", "fixed")["counts"]["pass"], 10)

    def test_missing(self):
        self.assertEqual(self.cli(2, "--demo", "missing")["counts"]["unverified"], 5)

    def test_same_plan_across_revisions_and_no_writes(self):
        docs = self.root / "docs"
        docs.mkdir()
        shutil.copyfile(DEMO / "quote.pdf", docs / "quote.pdf")
        for name, status in [("stale", 1), ("fixed", 0), ("stale", 1)]:
            shutil.copyfile(DEMO / (name + ".xlsx"), docs / "stale.xlsx")
            before = {p.name: p.read_bytes() for p in docs.iterdir()}
            self.cli(status, str(DEMO / "stale.json"), "--root", str(docs))
            self.assertEqual(before, {p.name: p.read_bytes() for p in docs.iterdir()})

    def test_scoped_csv(self):
        (self.root / "export.csv").write_text("id,price\n01,90\n02,100\n")
        self.check(
            0,
            {"a": {"was": 100, "value": 90}, "b": {"keep": 100}},
            [
                {"file": "export.csv", "fact": k, "where": {"id": v}, "column": "price"}
                for k, v in [("a", "01"), ("b", "02")]
            ],
        )

    def test_duplicate_row(self):
        (self.root / "export.tsv").write_text("id\tprice\n01\t90\n01\t100\n")
        self.field(2, {"value": 90}, "export.tsv", where={"id": "01"}, column="price")

    def test_duplicate_headers(self):
        (self.root / "export.csv").write_text("id,price,price\n01,90,100\n")
        self.field(2, {"value": 100}, "export.csv", where={"id": "01"}, column="price")

    def test_csv_formula_never_executed(self):
        (self.root / "export.csv").write_text("id,price\n01,=50+50\n")
        self.field(2, {"value": 100}, "export.csv", where={"id": "01"}, column="price")

    def test_protected_text(self):
        self.note("Rate: Net   30\n")
        self.field(0, {"keep_text": "Net 30"})
        self.assertIn("protected", self.field(1, {"keep_text": "Net 15"})["reason"])

    def test_word_body(self):
        with ZipFile(self.root / "order.docx", "w") as doc:
            doc.writestr(
                "word/document.xml",
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Rate: </w:t></w:r><w:r><w:t>June 3</w:t></w:r></w:p></w:body></w:document>',
            )
        self.field(0, {"text": "June 3", "was": "May 3"}, "order.docx")

    def test_duplicate_label(self):
        self.note("Rate: 50\nRate: 80")
        self.assertIn("2 fields", self.field(2, {"value": 50})["reason"])

    def test_absent_label(self):
        self.note("Rate before tax: 50\n")
        self.field(2, {"value": 50})

    def test_literal_punctuation(self):
        self.note("Rate [12] + fee: $2,001.25")
        self.field(0, {"value": "2001.250"}, label="Rate [12] + fee")

    def test_bad_money(self):
        for s in ("8,5", "85 EUR", "85 or 95", "NaN", "1e4", "", "85%"):
            self.note("Rate: " + s)
            self.field(2, {"value": 85})

    def test_markdown(self):
        (self.root / "note.md").write_text("Rate = -$25.04")
        self.field(0, {"value": "-25.04"}, "note.md")

    def test_unchecked_change(self):
        d = self.check(
            2,
            {"x": {"keep": 100}, "y": {"value": 50}},
            [{"file": "note.txt", "fact": "y", "label": "Rate"}],
        )
        self.assertIn("missing checks", d["error"])

    def test_invalid_amount(self):
        self.assertIn(
            "error",
            self.check(
                2,
                {"x": {"value": True}},
                [{"file": "note.txt", "fact": "x", "label": "Rate"}],
            ),
        )

    def test_invalid_plan(self):
        for s in [
            "{}",
            '{"source":1,"source":2}',
            "bad",
            '{"version":1,"source":"ref","checks":[],"facts":{}}',
        ]:
            self.plan.write_text(s)
            self.assertIn("error", self.cli(2, str(self.plan)))

    def test_directory_escape(self):
        for f in ("../foreign.txt", "/tmp/example.txt", "C:/example.txt"):
            result = self.check(
                2, {"x": {"value": 1}}, [{"file": f, "fact": "x", "label": "Rate"}]
            )
            self.assertIn("error", result)

    def test_outside_symlink(self):
        folder = self.root / "nested"
        folder.mkdir()
        self.note("Rate: 3")
        (folder / "note.txt").symlink_to(self.root / "note.txt")
        self.plan = folder / "local.json"
        self.assertIn("outside", self.field(2, {"value": 3})["reason"])

    def test_formula_computation_without_cache(self):
        self.sheet("=ROUND(($A$1*B1)/3,2)", "566.67")
        self.sheet("=SUM(A1:B1)-A1")
        self.sheet("=ROUND(-1.005,2)", "-1.01")
        self.sheet("=(B1+0.1+0.2)-0.3")

    def test_bad_formula_stays_unverified(self):
        for f in (
            "=B1/0",
            "=C1",
            "=SUM(C1:C1)",
            "=Other!A1",
            "=1+2 foo",
            "=NOW()",
            "=D1*2",
            "=2^3",
            "=1 2",
            "=SUM(B1:A1)",
        ):
            self.sheet(f, code=2)

    def test_guard_changed(self):
        shutil.copyfile(DEMO / "fixed.xlsx", self.root / "test.xlsx")
        r = self.field(
            2,
            {"value": 85},
            "test.xlsx",
            sheet="Invoice",
            cell="B3",
            guard={"A3": "Different"},
        )
        self.assertIn("guard", r["reason"])

    def test_contradictory_cache(self):
        with (
            ZipFile(DEMO / "fixed.xlsx") as original,
            ZipFile(self.root / "test.xlsx", "w") as changed,
        ):
            for p in original.namelist():
                data = original.read(p)
                if p == "xl/worksheets/sheet1.xml":
                    self.assertIn(b"<v>1700</v>", data)
                    data = data.replace(b"<v>1700</v>", b"<v>2000</v>")
                changed.writestr(p, data)
        r = self.field(1, {"value": 1800}, "test.xlsx", sheet="Invoice", cell="B6")
        self.assertIn("cache conflict", r["reason"])
        self.assertEqual(r["actual"], "1800")

    def test_mismatch_and_missing(self):
        self.note("Rate: 100")
        result = self.check(
            2,
            {"x": {"value": 85}},
            [
                {"file": n, "fact": "x", "label": "Rate"}
                for n in ("note.txt", "other.txt")
            ],
        )
        self.assertEqual(result["counts"], {"pass": 0, "fail": 1, "unverified": 1})

    def test_watch_rechecks_files_but_never_silently_switches_plan(self):
        import os
        import selectors

        self.note("Rate: 85")
        initial = self.field(0, {"was": 100, "value": 85})
        command = [sys.executable, str(CLI), str(self.plan), "--watch", "--json"]
        with subprocess.Popen(
            command, cwd=self.root, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        ) as proc:
            try:
                with selectors.DefaultSelector() as events:
                    events.register(proc.stdout, selectors.EVENT_READ)

                    def take():
                        self.assertTrue(events.select(10), "missing watch result")
                        return json.loads(proc.stdout.readline())

                    self.assertEqual(take()["checks"][0], initial)
                    note = self.root / "note.txt"
                    then = note.stat().st_mtime_ns
                    replacement = self.root / "new.txt"
                    replacement.write_text("Rate: 95")
                    os.utime(replacement, ns=(then, then))
                    replacement.replace(note)
                    self.assertEqual(take()["checks"][0]["difference"], "10")
                    note.unlink()
                    self.assertEqual(take()["counts"]["unverified"], 1)
                    self.note("Rate: 85")
                    self.assertEqual(take()["checks"][0], initial)
                    self.plan.write_text("{}")
                    self.assertIn("plan changed", take()["error"])
                    self.assertEqual(proc.wait(timeout=5), 2)
            finally:
                if proc.poll() is None:
                    proc.terminate()

    def test_corrupt_files(self):
        for ext in ("pdf", "docx", "xlsx"):
            (self.root / ("bad." + ext)).write_bytes(b"bad file")
            kwargs = {"sheet": "Test", "cell": "B1"} if ext == "xlsx" else {}
            self.field(2, {"value": 5}, "bad." + ext, **kwargs)


if __name__ == "__main__":
    unittest.main()
