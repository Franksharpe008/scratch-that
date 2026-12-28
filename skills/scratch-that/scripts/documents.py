"""Read only explicitly selected, local fields."""

import csv
import io
import re
import unicodedata
from pathlib import Path
from zipfile import ZipFile

from formulas import CELL, Unknown, calculate


def normalize(s):
    return " ".join(unicodedata.normalize("NFC", s).split())


def load(path):
    ext = path.suffix.lower()
    if not path.is_file():
        raise Unknown("file not found")
    if path.stat().st_size > 16 * 1024**2:
        raise Unknown("file larger than 16 MiB")
    data = path.read_bytes()
    if ext in (".xlsx", ".docx"):
        with ZipFile(io.BytesIO(data)) as z:
            if (
                len(z.infolist()) > 4000
                or sum(f.file_size for f in z.infolist()) > 64 * 1024**2
            ):
                raise Unknown("archive exceeds inspection limit")
            if ext == ".docx":
                from defusedxml import ElementTree

                root = ElementTree.fromstring(z.read("word/document.xml"))
                ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
                if any(
                    next(root.iter(ns + t), None) is not None
                    for t in ("del", "ins", "fldSimple", "fldChar")
                ):
                    raise Unknown("resolve tracked changes and fields first")
                return [
                    (
                        "paragraph " + str(i),
                        "".join(t.text or "" for t in p.iter(ns + "t")),
                    )
                    for i, p in enumerate(root.iter(ns + "p"), 1)
                ]
        import defusedxml
        import openpyxl
        from openpyxl.xml import DEFUSEDXML

        if not DEFUSEDXML or not defusedxml:
            raise Unknown("enable defusedxml for Excel")
        return tuple(
            openpyxl.load_workbook(io.BytesIO(data), data_only=flag, keep_links=False)
            for flag in (False, True)
        )
    if ext == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(io.BytesIO(data))
        if pdf.is_encrypted or len(pdf.pages) > 100:
            raise Unknown("encrypted PDF or over 100 pages")
        lines = []
        for i, p in enumerate(pdf.pages, 1):
            text = p.extract_text()
            if not text.strip():
                raise Unknown(f"no extractable text on page {i}")
            lines.extend(
                (f"page {i}, line {j}", line)
                for j, line in enumerate(text.splitlines(), 1)
            )
        return lines
    if ext in (".txt", ".md", ".csv", ".tsv"):
        s = data.decode("utf-8-sig")
        if ext in (".csv", ".tsv"):
            rows = csv.reader(
                io.StringIO(s, newline=""),
                delimiter="," if ext == ".csv" else "\t",
                strict=True,
            )
            fields = next(rows, [])
            if not fields or len(set(fields)) != len(fields) or not all(fields):
                raise Unknown("missing or duplicate table headers")
            table = []
            for i, row in enumerate(rows, 2):
                if not row:
                    continue
                if i > 100001 or len(row) != len(fields):
                    raise Unknown("table too large or row width differs from headers")
                table.append((i, dict(zip(fields, row))))
            return table
        return [(f"line {i}", line) for i, line in enumerate(s.splitlines(), 1)]
    raise Unknown("unsupported format")


def one(matches):
    if len(matches) != 1:
        raise Unknown(f"selector matched {len(matches)} fields, expected one")
    return matches[0]


def read(doc, spec, text):
    ext = Path(spec["file"]).suffix.lower()
    if ext == ".xlsx":
        book, cache = doc
        tab = spec["sheet"]
        addr = spec["cell"].upper()
        if not CELL.fullmatch(addr) or tab not in book.sheetnames:
            raise Unknown("sheet or cell not found")
        sheet = book[tab]
        if "guard" in spec:
            for k, v in spec["guard"].items():
                if not CELL.fullmatch(k.upper()) or sheet[k.upper()].value != v:
                    raise Unknown("row or header guard changed at " + k)
        location = f"{tab}!{addr}"
        if text:
            cell = sheet[addr]
            if cell.data_type in ("f", "e") or not isinstance(cell.value, str):
                raise Unknown("expected a plain text cell")
            return cell.value, location, [], None
        n, conflicts = calculate(sheet, cache[tab], addr)
        source = sheet[addr]
        return n, location, conflicts, source.value if source.data_type == "f" else None
    if ext in (".csv", ".tsv"):
        row, record = one(
            [
                (i, r)
                for i, r in doc
                if all(r.get(k) == v for k, v in spec["where"].items())
            ]
        )
        if spec["column"] not in record:
            raise Unknown("missing column")
        value = record[spec["column"]]
        if value.lstrip().startswith("="):
            raise Unknown("formula in a delimited file")
        return value, f"row {row}, {spec['column']}", [], None
    label = normalize(spec["label"])
    pattern = re.compile(re.escape(label) + r"\s*[:=]\s*(.*)")
    matches = []
    for location, line in doc:
        if m := pattern.fullmatch(normalize(line)):
            matches.append((m[1], location))
    value, location = one(matches)
    if not value:
        raise Unknown("empty labeled field")
    return value, location, [], None
