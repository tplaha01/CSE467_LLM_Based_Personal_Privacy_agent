"""Convert the project's annotated XLSX workbook to inference/evaluation CSVs.

Uses only the Python standard library so the annotation workbook remains the
source of truth without adding an Excel dependency to inference.
"""
import argparse
import csv
import re
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import HARMS
from src.dataset import validate_rows

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def read_sheet(path: Path, sheet: str = "xl/worksheets/sheet1.xml"):
    with zipfile.ZipFile(path) as archive:
        strings = ["".join(t.text or "" for t in item.findall(".//m:t", NS))
                   for item in ET.fromstring(archive.read("xl/sharedStrings.xml")).findall("m:si", NS)]
        root = ET.fromstring(archive.read(sheet))
    rows = []
    for row in root.findall(".//m:sheetData/m:row", NS):
        cells = {}
        for cell in row.findall("m:c", NS):
            value = cell.find("m:v", NS)
            value = value.text if value is not None else ""
            if cell.attrib.get("t") == "s" and value:
                value = strings[int(value)]
            column = re.match(r"[A-Z]+", cell.attrib["r"]).group()
            cells[column] = value
        if cells.get("A"):
            rows.append(cells)
    if not rows:
        raise ValueError("workbook sheet is empty")
    headers = [rows[0].get(chr(ord("A") + i), "") for i in range(11)]
    required = ["statement_id", "statement", *HARMS]
    if not all(name in headers for name in required):
        raise ValueError(f"workbook is missing required columns: {required}")
    result = []
    for cells in rows[1:]:
        row = {header: cells.get(chr(ord("A") + i), "") for i, header in enumerate(headers) if header}
        for harm in HARMS:
            value = row[harm]
            if value not in {"0", "1", "0.0", "1.0"}:
                raise ValueError(f"invalid label for {row.get('statement_id')}/{harm}: {value!r}")
            row[harm] = str(int(float(value)))
        if "#_disagreements" in row:
            disagreement = float(row["#_disagreements"] or 0)
            if disagreement < 0 or not disagreement.is_integer():
                raise ValueError(f"invalid disagreement count for {row.get('statement_id')}")
            row["annotator_disagreement_count"] = str(int(disagreement))
        result.append(row)
    validate_rows(result, require_labels=True)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook", nargs="?", default="data/final_ground_truth_100.xlsx")
    parser.add_argument("--ground-truth", default="data/ground_truth.csv")
    parser.add_argument("--statements", default="data/statements.csv")
    args = parser.parse_args()
    rows = read_sheet(Path(args.workbook))
    for path, fields, project in (
        (args.ground_truth, ["statement_id", "statement", "opp115_category", "annotator_disagreement_count", *HARMS], rows),
        (args.statements, ["statement_id", "statement"], rows),
    ):
        with Path(path).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows({field: row[field] for field in fields} for row in project)
    print(f"Imported {len(rows)} validated rows from {args.workbook}")


if __name__ == "__main__":
    main()
