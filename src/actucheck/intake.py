"""Read only designated XLSX sheets from the exact bytes being hashed."""

from collections import Counter
from contextlib import closing
from dataclasses import replace
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from xml.etree.ElementTree import iterparse
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.utils.cell import coordinate_to_tuple

from .models import Finding, InputSheet, Record, Source
from .schema import FIELDS


def is_blank(value):
    return value is None or isinstance(value, str) and not value.strip()


def exact_numeric_cells(contents, worksheet_path, columns):
    """Retain stored decimals before openpyxl converts numeric cells to floats."""
    namespace = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    numbers = {}
    with ZipFile(BytesIO(contents)) as archive:
        with archive.open(worksheet_path) as xml:
            for _, element in iterparse(xml, events=("end",)):
                if element.tag == namespace + "c":
                    row, column = coordinate_to_tuple(element.attrib["r"])
                    value = element.find(namespace + "v")
                    if (
                        row > 1 and column in columns
                        and element.attrib.get("t", "n") == "n"
                        and element.find(namespace + "f") is None
                        and value is not None and value.text is not None
                    ):
                        numbers[row, column] = Decimal(value.text)
                    element.clear()
                elif element.tag == namespace + "row":
                    element.clear()
    return numbers


def read_input(role, path, worksheet, findings, approved_mapping=None):
    path = Path(path)
    sheet_input = InputSheet(Source(role, str(path.resolve()), "", worksheet))
    try:
        contents = path.read_bytes()
    except OSError as error:
        findings.append(Finding(
            "INT001", "blocking", sheet_input.source,
            f"The workbook could not be read ({type(error).__name__}). Check its path and access.",
        ))
        return sheet_input
    sheet_input.source = replace(sheet_input.source, sha256=sha256(contents).hexdigest())
    if path.suffix.lower() != ".xlsx":
        findings.append(Finding(
            "INT002", "blocking", sheet_input.source, "Select a workbook with the .xlsx extension.",
        ))
        return sheet_input

    try:
        with closing(load_workbook(
            BytesIO(contents), read_only=True, data_only=False, keep_links=False,
        )) as workbook:
            if worksheet not in workbook.sheetnames:
                findings.append(Finding(
                    "INT003", "blocking", sheet_input.source,
                    "The selected worksheet is missing. Check the worksheet argument.",
                ))
                return sheet_input
            sheet = workbook[worksheet]
            sheet.reset_dimensions()
            rows = sheet.iter_rows()
            header_cells = next(rows, ())
            headers = [cell.value for cell in header_cells]
            if approved_mapping is not None:
                from .ai_mapping import load_approved, source_schema
                try:
                    schema = source_schema(role, worksheet, [(cell.value, cell.data_type) for cell in header_cells])
                    columns, sheet_input.mapping_audit = load_approved(approved_mapping, schema)
                except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
                    sheet_input.mapping_audit = getattr(error, "audit", {
                        "path": str(Path(approved_mapping).resolve()), "status": "rejected", "error": str(error)})
                    findings.append(Finding("MAP001", "blocking", replace(sheet_input.source, row=1, field="mapping"),
                                            "The submitted schema mapping was rejected: " + str(error)))
                    return sheet_input
                for column, name in enumerate(headers, start=1):
                    if not is_blank(name) and column not in columns.values():
                        findings.append(Finding("INT007", "informational", replace(sheet_input.source, row=1, column=column, field=name),
                                                "The reviewed source column is unmapped and excluded.", name))
            else:
                columns = None
            text_headers = [value for value in headers if isinstance(value, str) and value.strip()]
            duplicates = {name for name, count in Counter(text_headers).items() if count > 1}
            missing = set(FIELDS[role]) - set(text_headers) if columns is None else set()
            for name in sorted(missing):
                findings.append(Finding(
                    "INT004", "blocking", replace(sheet_input.source, row=1, field=name),
                    f"The required header '{name}' is missing.",
                ))
            invalid_header = False
            for column, cell in enumerate(header_cells, start=1):
                name = cell.value
                source = replace(sheet_input.source, row=1, column=column, field=str(name or ""))
                if is_blank(name):
                    continue
                if not isinstance(name, str) or cell.data_type == "f":
                    invalid_header = True
                    findings.append(Finding(
                        "INT006", "blocking", source, "Headers must be literal text.", name,
                    ))
                elif name in duplicates:
                    findings.append(Finding(
                        "INT005", "blocking", source,
                        f"The header '{name}' occurs more than once. Resolve the column ambiguity.", name,
                    ))
                elif name not in FIELDS[role] and columns is None:
                    findings.append(Finding(
                        "INT007", "informational", source,
                        "This extra column is outside the canonical schema and is excluded.", name,
                    ))
            if missing or duplicates or invalid_header:
                return sheet_input
            if columns is None:
                columns = {name: headers.index(name) + 1 for name in FIELDS[role]}
            numeric_columns = {
                columns[name] for name, kind in FIELDS[role].items()
                if kind in ("money", "exposure", "count")
            }
            numbers = exact_numeric_cells(contents, sheet._worksheet_path, numeric_columns)
            for excel_row, cells in enumerate(rows, start=2):
                raw = {}
                types = {}
                for name, column in columns.items():
                    cell = cells[column - 1] if column <= len(cells) else None
                    value = getattr(cell, "value", None)
                    types[name] = getattr(cell, "data_type", "n")
                    # Preserve genuine Excel dates as dates so numeric fields reject them.
                    raw[name] = numbers.get((excel_row, column), value) if types[name] == "n" else value
                if all(is_blank(value) for value in raw.values()):
                    continue
                sheet_input.records.append(Record(
                    replace(sheet_input.source, row=excel_row), raw, types, columns,
                ))
            sheet_input.available = True
    except Exception as error:
        # Workbook parsing is an untrusted-input boundary. Retain evidence for other roles.
        sheet_input.records.clear()
        findings.append(Finding(
            "INT001", "blocking", sheet_input.source,
            f"The XLSX contents could not be read ({type(error).__name__}). Check the source workbook.",
        ))
    return sheet_input
