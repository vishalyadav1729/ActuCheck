"""Copy the golden workbooks and apply the fixed Phase 1B fixture edits."""

import argparse
import json
from contextlib import closing
from copy import copy
from hashlib import sha256
from pathlib import Path
from shutil import copyfile

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "golden"
MANIFEST = ROOT / "tests" / "fixtures" / "development" / "manifest.json"


def apply_fixture_edit(sheet, change):
    headers = [cell.value for cell in sheet[1]]
    row = change["row"]
    operation = change["operation"]

    if operation == "set_cell":
        cell = sheet.cell(row, headers.index(change["field"]) + 1)
        if cell.value != change["original_value"]:
            raise ValueError(f"Original cell value differs from the manifest: {change}")
        cell.value = change["replacement_value"]
    elif operation == "append_row":
        source_cells = sheet[change["source_row"]]
        original = dict(zip(headers, (cell.value for cell in source_cells), strict=True))
        if original != change["replacement_value"] or row != sheet.max_row + 1:
            raise ValueError(f"Append source differs from the manifest: {change}")
        sheet.append([cell.value for cell in source_cells])
        for source, target in zip(source_cells, sheet[row], strict=True):
            target._style = copy(source._style)
    elif operation == "remove_row":
        original = dict(zip(headers, (cell.value for cell in sheet[row]), strict=True))
        if original != change["original_value"]:
            raise ValueError(f"Removed row differs from the manifest: {change}")
        sheet.delete_rows(row)
    else:
        raise ValueError(f"Unknown fixture operation: {operation}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output_directory", type=Path, help="Parent directory for the case IDs")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    for filename, expected_hash in manifest["source_workbook_sha256"].items():
        if sha256((GOLDEN / filename).read_bytes()).hexdigest() != expected_hash:
            parser.error(f"Golden workbook hash differs from the fixed reference: {filename}")

    for case in manifest["cases"]:
        target = args.output_directory / case["case_id"]
        if target.exists():
            parser.error(f"{target} already exists. Choose a fresh output directory.")

    for case in manifest["cases"]:
        case_directory = args.output_directory / case["case_id"]
        case_directory.mkdir(parents=True)
        for filename in manifest["source_workbook_sha256"]:
            target = case_directory / filename
            copyfile(GOLDEN / filename, target)
            changes = [edit for edit in case["changes"] if edit["workbook"] == filename]
            if changes:
                with closing(load_workbook(target, data_only=False, keep_links=False)) as workbook:
                    for change in changes:
                        apply_fixture_edit(workbook[change["sheet"]], change)
                    workbook.save(target)
        print(case_directory)


if __name__ == "__main__":
    main()
