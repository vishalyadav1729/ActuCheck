"""One-page summary of a run, as a self-contained HTML file that prints to a single PDF page.

Everything shown is read from the reports the run published. Nothing is
recalculated. Every value is escaped, so workbook text cannot become markup.
"""

from html import escape

from ui import service

STYLE = """
body{font:14px/1.45 -apple-system,Segoe UI,Helvetica,Arial,sans-serif;color:#1c2430;max-width:820px;margin:28px auto;padding:0 20px}
h1{font-size:22px;margin:0 0 2px} h2{font-size:15px;margin:22px 0 6px;border-bottom:1px solid #d5dbe3;padding-bottom:3px}
.sub{color:#5b6675;font-size:12px} .status{padding:10px 14px;border-radius:6px;margin:14px 0;font-weight:600}
.clean{background:#e3f4e8;color:#14532d} .review{background:#fdf3d7;color:#6b4a00} .blocked,.failed{background:#fde4e4;color:#7f1d1d}
table{border-collapse:collapse;width:100%;font-size:13px} th,td{text-align:left;padding:5px 8px;border-bottom:1px solid #e6eaf0;vertical-align:top}
th{color:#5b6675;font-weight:600} td.n{text-align:right;font-variant-numeric:tabular-nums}
.ok{color:#14532d} .bad{color:#b42318;font-weight:600} .note{color:#5b6675;font-size:12px;margin-top:4px}
.box{border:1px solid #d5dbe3;border-radius:6px;padding:10px 14px} @media print{body{margin:0 auto}}
"""
HEADLINE = {"clean": "All checks passed", "review": "Finished, with items to review",
            "blocked": "Blocked: problems must be resolved", "failed": "The run could not finish"}
LABEL = {"earned_premium": "Earned premium", "paid_loss_to_date": "Paid losses", "case_reserve": "Case reserves",
         "reported_incurred_loss": "Incurred losses"}


def cell(value, kind=""):
    return f"<td class='{kind}'>{escape('' if value is None else str(value))}</td>"


def table(headers, rows):
    head = "".join(f"<th>{escape(name)}</th>" for name in headers)
    return f"<table><tr>{head}</tr>" + "".join("<tr>" + "".join(row) + "</tr>" for row in rows) + "</table>"


def build(result, explanation=None):
    """Return the summary as HTML bytes. `explanation` is an approved explanation decision for this run, if any."""
    data = service.evidence(result) or {}
    run = data.get("run", {})
    receipt = result.receipt() or {}
    parts = [f"<!doctype html><html lang='en'><meta charset='utf-8'><title>ActuCheck run summary</title><style>{STYLE}</style>",
             "<h1>ActuCheck run summary</h1>",
             f"<div class='sub'>Portfolio {escape(str(run.get('portfolio', '')))} &middot; period "
             f"{escape(str(run.get('period_start', '')))} to {escape(str(run.get('period_end', '')))} &middot; "
             f"run folder {escape(result.run_dir.name)}</div>",
             f"<div class='status {escape(result.status)}'>{escape(HEADLINE[result.status])} "
             f"(exit code {result.exit_code})</div>"]
    if receipt:
        parts.append(f"<div class='sub'>Dataset status: <b>{escape(str(receipt['dataset_status']))}</b> &middot; "
                     f"version {escape(str(receipt['dataset_version']))}</div>")

    totals = service.totals(result)
    if totals:
        rows = []
        for item in totals:
            good = item["status"] == "matched"
            rows.append([cell(LABEL.get(item["metric"], item["metric"])),
                         cell(service.money(item["control_cents"]), "n"),
                         cell(service.money(item["verified_cents"]) or "not established", "n"),
                         cell(service.money(item["variance_cents"]), "n"),
                         cell(item["status"], "ok" if good else "bad")])
        parts += ["<h2>Totals against finance's control figures (CAD)</h2>",
                  table(["Measure", "Control", "Verified", "Difference", "Result"], rows),
                  "<div class='note'>A blank verified amount means the total could not be established, "
                  "for example because of a duplicate or missing record.</div>"]

    found = service.findings(result)
    parts.append(f"<h2>Findings ({len(found)})</h2>")
    if found:
        parts.append(table(["Severity", "Rule", "Where", "What"], [
            [cell(item["severity"], "bad" if item["severity"] == "blocking" else ""), cell(item["rule_id"]),
             cell(f"{item['role']} row {item['row']}, {item['field']}"), cell(item["explanation"])]
            for item in found[:25]]))
        if len(found) > 25:
            parts.append(f"<div class='note'>Showing 25 of {len(found)}. The full list is in Exception_Report.xlsx.</div>")
    else:
        parts.append("<div class='note'>None.</div>")

    audit = result.output_dir / "Audit_Trail.xlsx"
    if audit.is_file():
        headers, rows = service.read_sheet(audit, "Actions")
        parts.append(f"<h2>Approved changes ({len(rows)})</h2>")
        if rows:
            wanted = ["action", "workbook_role", "source_row", "before", "after", "reviewer", "rationale"]
            index = [headers.index(name) for name in wanted]
            parts.append(table(["Action", "Workbook", "Row", "Before", "After", "Reviewer", "Reason"],
                               [[cell(row[i]) for i in index] for row in rows]))
        else:
            parts.append("<div class='note'>None. The source data was used as received.</div>")

    if explanation is not None:
        review = explanation["review"]
        parts += ["<h2>Reviewed summary</h2>",
                  f"<div class='box'>{escape(explanation['draft']['response']['draft_text'])}</div>",
                  f"<div class='note'>Draft source: {escape(str(explanation['draft']['model_metadata'].get('provider')))}. "
                  f"Approved by {escape(str(review['reviewer']))} at {escape(str(review['approved_at']))}. "
                  "This approves the wording for this run only and is not a dataset release approval.</div>"]

    parts.append("<h2>How to read this</h2><div class='note'>Produced from the reports this run published; nothing here "
                 "is recalculated. Amounts are exact cents. The original workbooks are unchanged. Full evidence is in "
                 "Exception_Report.xlsx, Reconciliation_Report.xlsx, Audit_Trail.xlsx and evidence.json.</div></html>")
    return "\n".join(parts).encode("utf-8")
