"""Run ActuCheck for the local interface by calling the existing command entry point.

This module holds no validation, reconciliation or approval logic. It stages the
submitted files unchanged, builds the same arguments a person would type, calls
src.actucheck.cli.main and reads back the reports that command published. The
interface therefore cannot produce a result the command line would not.
"""

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from io import StringIO
from pathlib import Path
import json
import re
import time
import uuid

from openpyxl import load_workbook

from src.actucheck.ai_cli import main as ai_main
from src.actucheck.cli import main as cli_main

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs" / "ui"
FIXTURES = ROOT / "tests" / "fixtures"
ROLES = ("policies", "claims", "controls")
DOCUMENTS = {
    "expected_inventory": "--expected-inventory",
    "corrections": "--corrections",
    "release_approval": "--release-approval",
}
EXIT_MEANING = {
    0: ("clean", "Completed with no blocking or review findings."),
    1: ("review", "Completed with review findings and no blocking findings."),
    2: ("blocked", "Completed with blocking findings, variances, indeterminate results or rejected reviewer documents."),
    3: ("failed", "The run could not complete. Read the message below."),
}
REPORTS = (
    "Exception_Report.xlsx", "Reconciliation_Report.xlsx", "Audit_Trail.xlsx",
    "Cleaned_Policies.xlsx", "Cleaned_Claims.xlsx", "evidence.json", "run_receipt.json",
)


@dataclass
class RunRequest:
    """Files are (original file name, exact bytes). Nothing is parsed here."""
    workbooks: dict
    portfolio: str
    month: str
    sheets: dict = field(default_factory=dict)
    reconcile: bool = True
    documents: dict = field(default_factory=dict)
    # Approved schema mappings by role, exactly as the mapping review published them.
    mappings: dict = field(default_factory=dict)


@dataclass
class RunResult:
    exit_code: int
    status: str
    meaning: str
    stdout: str
    stderr: str
    run_dir: Path
    output_dir: Path
    argv: list
    inputs: dict
    request: RunRequest = None
    seconds: float = None
    label: str = ""

    @property
    def artifacts(self):
        return [self.output_dir / name for name in REPORTS if (self.output_dir / name).is_file()]

    def receipt(self):
        path = self.output_dir / "run_receipt.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def safe_name(name, fallback):
    """Keep the submitted file name for provenance, without any directory part."""
    base = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(str(name).replace("\\", "/")).name).strip(" .")
    return base[:120] or fallback


def samples():
    """Synthetic fixture cases shipped with the repository, labelled for selection."""
    found = {}
    for policies in sorted(FIXTURES.rglob("Policies.xlsx")):
        folder = policies.parent
        if not all((folder / (role.title() + ".xlsx")).is_file() for role in ROLES):
            continue
        relative = folder.relative_to(FIXTURES).as_posix()
        if relative.startswith("phase1c/acceptance"):
            portfolio = "ACCEPT_AUTO_1C"
        elif relative.startswith("phase1c"):
            portfolio = "DEV_AUTO_1C"
        else:
            portfolio = "DEMO_AUTO"
        found[relative] = {"folder": folder, "portfolio": portfolio, "month": "2025-01"}
    return found


def sample_request(key, reconcile=True):
    case = samples()[key]
    workbooks = {role: (role.title() + ".xlsx", (case["folder"] / (role.title() + ".xlsx")).read_bytes())
                 for role in ROLES}
    return RunRequest(workbooks, case["portfolio"], case["month"], reconcile=reconcile)


def execute(request, base_dir=None):
    """Stage inputs under a new run folder, call the command and return its outcome."""
    missing = [role for role in ROLES if role not in request.workbooks]
    if missing:
        raise ValueError("Missing workbook for: " + ", ".join(missing))
    unknown = set(request.documents) - set(DOCUMENTS)
    if unknown:
        raise ValueError("Unsupported reviewer document: " + ", ".join(sorted(unknown)))
    if set(request.mappings) - set(ROLES):
        raise ValueError("Unsupported mapping role.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    run_dir = Path(base_dir or RUNS) / f"{stamp}-{uuid.uuid4().hex[:8]}"
    output_dir = run_dir / "output"
    inputs = {}
    argv = []
    for role in ROLES:
        name, content = request.workbooks[role]
        path = run_dir / "inputs" / role / safe_name(name, role.title() + ".xlsx")
        path.parent.mkdir(parents=True, exist_ok=False)
        path.write_bytes(content)
        inputs[role] = {"file": path.name, "sha256": sha256(content).hexdigest(), "bytes": len(content)}
        argv += [f"--{role}", str(path)]
        sheet = (request.sheets.get(role) or "").strip()
        if sheet:
            argv += [f"--{role}-sheet", sheet]
        if role in request.mappings:
            name, content = request.mappings[role]
            path = run_dir / "inputs" / "mappings" / role / safe_name(name, "approved_mapping.json")
            path.parent.mkdir(parents=True, exist_ok=False)
            path.write_bytes(content)
            inputs[role + "_mapping"] = {"file": path.name, "sha256": sha256(content).hexdigest(), "bytes": len(content)}
            argv += [f"--{role}-mapping", str(path)]
    argv += ["--portfolio", request.portfolio, "--month", request.month]
    if request.reconcile:
        argv.append("--reconcile")
    for kind, flag in DOCUMENTS.items():
        if kind in request.documents:
            name, content = request.documents[kind]
            path = run_dir / "inputs" / "documents" / kind / safe_name(name, kind + ".json")
            path.parent.mkdir(parents=True, exist_ok=False)
            path.write_bytes(content)
            inputs[kind] = {"file": path.name, "sha256": sha256(content).hexdigest(), "bytes": len(content)}
            argv += [flag, str(path)]
    argv += ["--output-dir", str(output_dir)]
    started = time.perf_counter()
    code, out, err = call(cli_main, argv)
    seconds = time.perf_counter() - started
    status, meaning = EXIT_MEANING.get(code, EXIT_MEANING[3])
    return RunResult(code, status, meaning, out, err, run_dir, output_dir, argv, inputs, request, seconds)


def call(entry_point, argv):
    """Call an existing command entry point in-process and capture what it printed."""
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        try:
            code = entry_point([str(item) for item in argv])
        except SystemExit as stop:  # argparse reports invalid arguments this way
            code = stop.code if isinstance(stop.code, int) else 3
    return code, out.getvalue(), err.getvalue()


def read_sheet(path, sheet):
    """Return (headers, rows) from a report this application wrote. Values stay as stored."""
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet not in book.sheetnames:
            return [], []
        rows = list(book[sheet].iter_rows(values_only=True))
    finally:
        book.close()
    if not rows:
        return [], []
    headers = ["" if cell is None else str(cell) for cell in rows[0]]
    return headers, [list(row) for row in rows[1:]]


def sheet_names(path):
    book = load_workbook(path, read_only=True)
    try:
        return list(book.sheetnames)
    finally:
        book.close()


def finding_counts(result):
    headers, rows = read_sheet(result.output_dir / "Exception_Report.xlsx", "Findings")
    counts = {"blocking": 0, "review": 0, "informational": 0}
    if "severity" in headers:
        index = headers.index("severity")
        for row in rows:
            counts[row[index]] = counts.get(row[index], 0) + 1
    return counts


# --- Approved corrections ---------------------------------------------------
#
# The page only assembles the reviewer's own entries into the correction document
# described in the CLI guide. The command decides whether to accept it.

NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def source_records(result):
    """Original source rows of a run that applied no reviewer corrections."""
    if result.request is not None and "corrections" in result.request.documents:
        raise ValueError("Start from a run without corrections so original cell values are shown.")
    path = result.output_dir / "evidence.json"
    if not path.is_file():
        raise ValueError("This run published no evidence.")
    evidence = json.loads(path.read_text(encoding="utf-8"))
    return [{"role": record["source"]["role"], "worksheet": record["source"]["worksheet"],
             "row": record["source"]["row"], "sha256": record["source"]["sha256"],
             "raw": record["raw"], "cell_types": record["cell_types"], "duplicate": bool(record.get("duplicate"))}
            for record in evidence["records"]]


def json_literal(value, cell_type, what):
    """Encode a cell value as the JSON literal the command compares exactly."""
    if value is None:
        return "null"
    if cell_type == "n":
        text = str(value).strip()
        if not NUMBER.fullmatch(text):
            raise ValueError(f"{what} must be a plain number such as 250 or -25.00.")
        return text
    if cell_type in ("s", "d", "text"):
        return json.dumps(str(value), ensure_ascii=True)
    raise ValueError(f"{what} has a cell type the page cannot bind. Prepare the correction file by hand.")


def build_corrections(result, changes, reviewer, approved_at=None, dispositions=()):
    """Return correction-document bytes from explicit reviewer entries. Nothing is defaulted."""
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("Enter the reviewer identity.")
    if not changes and not dispositions:
        raise ValueError("Add at least one correction.")
    records = {(item["role"], item["row"]): item for item in source_records(result)}
    approved_at = approved_at or now_utc()
    actions, seen = [], set()
    for change in changes:
        key = (change["role"], change["row"])
        if key not in records:
            raise ValueError(f"{change['role']} row {change['row']} is not a source row of this run.")
        record, name = records[key], change["field"]
        if name not in record["raw"]:
            raise ValueError(f"Unknown field '{name}' for {change['role']}.")
        if (*key, name) in seen:
            raise ValueError(f"Two corrections target {change['role']} row {change['row']} {name}.")
        seen.add((*key, name))
        for label in ("rationale", "evidence_ref"):
            if not str(change.get(label) or "").strip():
                raise ValueError(f"Each correction needs a {label.replace('_', ' ')}.")
        kind = change.get("replacement_type")
        if kind not in ("number", "text"):
            raise ValueError("Choose whether the replacement is a number or text.")
        replacement = str(change["replacement"])
        if kind == "text" and not replacement:
            raise ValueError("Enter the replacement value.")
        what = f"{change['role']} row {change['row']} {name}"
        fields = [
            ("action_id", json.dumps(f"ui-{change['role']}-r{change['row']}-{name}")),
            ("workbook_role", json.dumps(change["role"])),
            ("input_sha256", json.dumps(record["sha256"])),
            ("worksheet", json.dumps(record["worksheet"], ensure_ascii=True)),
            ("row", str(int(change["row"]))),
            ("field", json.dumps(name)),
            ("original_value", json_literal(record["raw"][name], record["cell_types"].get(name), "The original value of " + what)),
            ("replacement_value", json_literal(replacement, "n" if kind == "number" else "text", "The replacement for " + what)),
            ("reviewer", json.dumps(reviewer.strip(), ensure_ascii=True)),
            ("approved_at", json.dumps(approved_at)),
            ("rationale", json.dumps(change["rationale"].strip(), ensure_ascii=True)),
            ("evidence_ref", json.dumps(change["evidence_ref"].strip(), ensure_ascii=True)),
        ]
        actions.append("    {\n" + ",\n".join(f"      {json.dumps(k)}: {v}" for k, v in fields) + "\n    }")
    sections = []
    if actions:
        sections.append('  "corrections": [\n' + ",\n".join(actions) + "\n  ]")
    decided = _dispositions(result, dispositions, reviewer.strip(), approved_at)
    if decided:
        sections.append('  "duplicate_dispositions": [\n' + ",\n".join(decided) + "\n  ]")
    text = '{\n  "version": 1,\n' + ",\n".join(sections) + "\n}\n"
    json.loads(text)  # the assembled document must be valid JSON
    return text.encode("utf-8")


def duplicate_groups(result):
    """Source rows the run flagged as duplicates, grouped by workbook and business key."""
    from src.actucheck.schema import KEYS
    groups = {}
    for record in source_records(result):
        if record["duplicate"]:
            key = tuple(str(record["raw"].get(name)) for name in KEYS[record["role"]])
            groups.setdefault((record["role"], key), []).append(record)
    return [{"role": role, "key": " / ".join(key), "rows": sorted(rows, key=lambda item: item["row"])}
            for (role, key), rows in groups.items() if len(rows) > 1]


def _dispositions(result, dispositions, reviewer, approved_at):
    """Duplicate decisions in the documented format: the whole group, one retained row chosen by the reviewer."""
    groups = {(group["role"], group["key"]): group for group in duplicate_groups(result)} if dispositions else {}
    actions = []
    for item in dispositions:
        group = groups.get((item["role"], item["key"]))
        if group is None:
            raise ValueError("That duplicate group is not part of this run.")
        numbers = [record["row"] for record in group["rows"]]
        if type(item.get("retained_row")) is not int or item["retained_row"] not in numbers:
            raise ValueError("Choose which one row of the duplicate group to keep.")
        for label in ("rationale", "evidence_ref"):
            if not str(item.get(label) or "").strip():
                raise ValueError(f"Each duplicate decision needs a {label.replace('_', ' ')}.")
        rows = []
        for record in group["rows"]:
            values = ", ".join(f"{json.dumps(name)}: " + json_literal(value, record["cell_types"].get(name),
                               f"{item['role']} row {record['row']} {name}") for name, value in record["raw"].items())
            rows.append(f'        {{"row": {int(record["row"])}, "original_values": {{{values}}}}}')
        first = group["rows"][0]
        fields = [
            ("action_id", json.dumps(f"ui-{item['role']}-duplicate-r{'-'.join(map(str, numbers))}")),
            ("workbook_role", json.dumps(item["role"])),
            ("input_sha256", json.dumps(first["sha256"])),
            ("worksheet", json.dumps(first["worksheet"], ensure_ascii=True)),
            ("rows", "[\n" + ",\n".join(rows) + "\n      ]"),
            ("retained_row", str(item["retained_row"])),
            ("reviewer", json.dumps(reviewer, ensure_ascii=True)),
            ("approved_at", json.dumps(approved_at)),
            ("rationale", json.dumps(item["rationale"].strip(), ensure_ascii=True)),
            ("evidence_ref", json.dumps(item["evidence_ref"].strip(), ensure_ascii=True)),
        ]
        actions.append("    {\n" + ",\n".join(f"      {json.dumps(k)}: {v}" for k, v in fields) + "\n    }")
    return actions


# --- Reading a run for display --------------------------------------------------

def evidence(result):
    path = result.output_dir / "evidence.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def findings(result):
    """Findings exactly as the run published them, with their source location."""
    data = evidence(result)
    return [] if data is None else [
        {"rule_id": item["rule_id"], "severity": item["severity"], "explanation": item["explanation"],
         "role": item["source"]["role"], "worksheet": item["source"]["worksheet"], "row": item["source"]["row"],
         "field": item["source"]["field"], "value": item.get("source_value"),
         "related": [{"role": ref["role"], "row": ref["row"], "field": ref["field"]} for ref in item["related_sources"]]}
        for item in data["findings"]]


def source_row(result, role, row):
    """One source row as read, for showing a finding in context."""
    data = evidence(result)
    for record in ([] if data is None else data["records"]):
        if record["source"]["role"] == role and record["source"]["row"] == row:
            return record["raw"]
    return None


def totals(result):
    """Published financial comparisons. Cents are the run's own exact integers; blank stays blank."""
    data = evidence(result)
    if data is None or "phase3" not in data:
        return []
    return [{"metric": item["metric"], "status": item["status"], "control_cents": item["control_cents"],
             "verified_cents": item["verified_cents"], "variance_cents": item["variance_cents"],
             "subtotal_cents": item.get("diagnostic_subtotal_cents")} for item in data["phase3"]["financial"]]


def money(cents):
    """Display text for exact integer cents. Formatting only; no arithmetic on the amount."""
    if cents is None:
        return ""
    sign, digits = ("-" if cents < 0 else ""), f"{abs(cents):03d}"
    return f"{sign}{int(digits[:-2]):,}.{digits[-2:]}"


def rerun_with_corrections(result, corrections, base_dir=None):
    """Run the same submitted files again with the reviewer's correction document."""
    request = result.request
    again = RunRequest(dict(request.workbooks), request.portfolio, request.month, dict(request.sheets), True,
                       {**request.documents, "corrections": ("corrections.json", corrections)}, dict(request.mappings))
    return execute(again, base_dir)


# --- Column mapping review ---------------------------------------------------
#
# Every step calls the existing offline review command (src.actucheck.ai_cli).
# A suggestion is a file the person supplies; this page performs no inference
# and cannot reach a model.

@dataclass
class MappingSession:
    directory: Path
    role: str
    sheet: str
    workbook: Path
    workbook_name: str
    request: dict
    attempts: int = 0


def canonical_fields(session):
    return list(session.request["canonical_fields"])


def mapping_start(role, sheet, workbook, base_dir=None):
    """Save the workbook unchanged and build its mapping request with the existing command."""
    if role not in ("Policies", "Claims", "Controls"):
        raise ValueError("Choose the workbook role.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    directory = Path(base_dir or RUNS) / f"{stamp}-{uuid.uuid4().hex[:8]}-mapping"
    name, content = workbook
    path = directory / "workbook" / safe_name(name, role + ".xlsx")
    path.parent.mkdir(parents=True, exist_ok=False)
    path.write_bytes(content)
    output = directory / "request.json"
    code, _, err = call(ai_main, ["mapping-request", "--workbook", path, "--role", role, "--sheet", sheet, "--output", output])
    if code != 0:
        raise ValueError(err.strip() or "The mapping request could not be created.")
    return MappingSession(directory, role, sheet, path, path.name, json.loads(output.read_text(encoding="utf-8")))


def mapping_draft(session, response):
    """Register a supplied suggestion file as a draft awaiting review."""
    session.attempts += 1
    name, content = response
    path = session.directory / f"response-{session.attempts}" / safe_name(name, "response.json")
    path.parent.mkdir(parents=True, exist_ok=False)
    path.write_bytes(content)
    draft_dir = session.directory / f"draft-{session.attempts}"
    code, out, err = call(ai_main, ["mapping-draft", "--request", session.directory / "request.json",
                                    "--response-file", path, "--output-dir", draft_dir])
    result = {"exit_code": code, "stdout": out, "stderr": err, "draft_dir": draft_dir, "draft": None, "template": None}
    if (draft_dir / "draft.json").is_file():
        result["draft"] = json.loads((draft_dir / "draft.json").read_text(encoding="utf-8"))
        result["template"] = json.loads((draft_dir / "review_template.json").read_text(encoding="utf-8"))
    return result


def mapping_decide(session, draft, decision, choices, reviewer, rationale, evidence_ref, approved_at=None):
    """Record the reviewer's explicit decision through the existing review command."""
    if decision not in ("approve", "reject"):
        raise ValueError("Choose approve or reject.")
    if draft["template"] is None:
        raise ValueError("There is no draft to review.")
    review = dict(draft["template"])
    review.update(decision=decision, reviewer=reviewer.strip(), approved_at=approved_at or now_utc(),
                  rationale=rationale.strip(), evidence_ref=evidence_ref.strip())
    if choices is not None:
        review["choices"] = choices
    number = draft["draft_dir"].name.split("-")[-1]
    review_path = session.directory / f"review-{number}-{uuid.uuid4().hex[:6]}.json"
    review_path.write_text(json.dumps(review, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    decision_dir = review_path.with_suffix("")
    code, out, err = call(ai_main, ["mapping-review", "--draft-dir", draft["draft_dir"], "--review-file", review_path,
                                    "--workbook", session.workbook, "--sheet", session.sheet, "--output-dir", decision_dir])
    approved = decision_dir / "approved_mapping.json"
    outcome = decision_dir / "review_outcome.json"
    return {"exit_code": code, "stdout": out, "stderr": err, "decision_dir": decision_dir,
            "approved_mapping": approved if approved.is_file() else None,
            "outcome": json.loads(outcome.read_text(encoding="utf-8")) if outcome.is_file() else None}


def demonstration_cases():
    """Offline demonstration layouts shipped as fixtures. They are test doubles, not model output."""
    reference = json.loads((FIXTURES / "ai_offline" / "reference_v1.json").read_text(encoding="utf-8"))
    return {case["case_id"]: case for case in reference["cases"]}


def demonstration_workbook(case_id, directory):
    """Golden workbook with the demonstration's unfamiliar headers, built by the demo script's own helper."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("actucheck_demo_ai_workflow", ROOT / "scripts" / "demo_ai_workflow.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    case = demonstration_cases()[case_id]
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = module.renamed_workbook(case, directory)
    return case, path, module.fixed_mapping_response


# --- Explanation review ---------------------------------------------------------
#
# Same boundary as mapping review: a draft explanation is a response file the
# person supplies, registered and checked by the existing offline command. The
# command's factual checks flag recognisable problems; they never certify prose.

@dataclass
class ExplanationSession:
    directory: Path
    run_dir: Path
    output_dir: Path
    request: dict
    attempts: int = 0


def explanation_start(result, base_dir=None):
    """Build the evidence-bound explanation request for a completed reconciliation run."""
    if not (result.output_dir / "run_receipt.json").is_file():
        raise ValueError("Explanations need a completed run with reconciliation on.")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    directory = Path(base_dir or RUNS) / f"{stamp}-{uuid.uuid4().hex[:8]}-explanation"
    directory.mkdir(parents=True, exist_ok=False)
    output = directory / "request.json"
    code, _, err = call(ai_main, ["explanation-request", "--run-dir", result.output_dir, "--output", output])
    if code != 0:
        raise ValueError(err.strip() or "The explanation request could not be created.")
    return ExplanationSession(directory, result.run_dir, result.output_dir, json.loads(output.read_text(encoding="utf-8")))


def explanation_facts(session):
    """One row per deterministic fact field the request offers for citation."""
    return [{"evidence_id": fact["evidence_id"], "kind": fact["kind"], "field": name, "value": value}
            for fact in session.request["facts"] for name, value in fact["values"].items()]


def explanation_draft(session, response):
    """Register a supplied explanation response as a draft awaiting review."""
    session.attempts += 1
    name, content = response
    path = session.directory / f"response-{session.attempts}" / safe_name(name, "response.json")
    path.parent.mkdir(parents=True, exist_ok=False)
    path.write_bytes(content)
    draft_dir = session.directory / f"draft-{session.attempts}"
    code, out, err = call(ai_main, ["explanation-draft", "--request", session.directory / "request.json",
                                    "--response-file", path, "--output-dir", draft_dir])
    result = {"exit_code": code, "stdout": out, "stderr": err, "draft_dir": draft_dir, "draft": None, "template": None}
    if (draft_dir / "draft.json").is_file():
        result["draft"] = json.loads((draft_dir / "draft.json").read_text(encoding="utf-8"))
        result["template"] = json.loads((draft_dir / "review_template.json").read_text(encoding="utf-8"))
    return result


def explanation_decide(session, draft, decision, text_reviewed, facts_reviewed, reviewer, rationale, evidence_ref,
                       approved_at=None):
    """Record the reviewer's explicit decision through the existing review command."""
    if decision not in ("approve", "reject"):
        raise ValueError("Choose approve or reject.")
    if draft["template"] is None:
        raise ValueError("There is no draft to review.")
    review = dict(draft["template"])
    review.update(decision=decision, text_reviewed=text_reviewed is True, facts_reviewed=facts_reviewed is True,
                  reviewer=reviewer.strip(), approved_at=approved_at or now_utc(),
                  rationale=rationale.strip(), evidence_ref=evidence_ref.strip())
    number = draft["draft_dir"].name.split("-")[-1]
    review_path = session.directory / f"review-{number}-{uuid.uuid4().hex[:6]}.json"
    review_path.write_text(json.dumps(review, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    decision_dir = review_path.with_suffix("")
    code, out, err = call(ai_main, ["explanation-review", "--draft-dir", draft["draft_dir"], "--review-file", review_path,
                                    "--run-dir", session.output_dir, "--output-dir", decision_dir])
    recorded = decision_dir / "explanation_decision.json"
    outcome = decision_dir / "review_outcome.json"
    return {"exit_code": code, "stdout": out, "stderr": err, "decision_dir": decision_dir,
            "decision_file": recorded if recorded.is_file() else None,
            "status": json.loads(recorded.read_text(encoding="utf-8"))["status"] if recorded.is_file() else None,
            "outcome": json.loads(outcome.read_text(encoding="utf-8")) if outcome.is_file() else None}


def demonstration_explanation(session):
    """The fixed test-double response from scripts/demo_ai_workflow.py, bound to this request.

    Its wording and claims were hand-written for the golden case. On any other run
    the command's checks are expected to flag it. It is not model output.
    """
    request = session.request
    return json.dumps({
        "version": 1, "kind": "explanation_response", "request_id": request["request_id"],
        "evidence_sha256": request["evidence_sha256"],
        "draft_text": "Earned premium is CAD 450.00 and matched its independent control. The dataset is provisional.",
        "evidence_refs": ["financial:earned_premium", "run"],
        "claims": [{"evidence_id": "financial:earned_premium", "field": field, "value": value}
                   for field, value in (("verified_cents", 45000), ("currency", "CAD"), ("status", "matched"))]
                  + [{"evidence_id": "run", "field": "dataset_status", "value": "provisional"}],
    }).encode("utf-8")


# --- Demonstration model drafts (decision D50) -----------------------------------
#
# A reply from the demo client is registered through the same draft function the
# offline command uses, with metadata that says truthfully where it came from.
# From there it is an ordinary unapproved draft: same validators, same review.

class _ReplyProvider:
    def __init__(self, response, metadata):
        self.response, self.metadata = response, metadata

    def respond(self, request):
        return self.response, self.metadata


def model_draft(session, reply):
    """Retain the raw model reply and register it as a draft awaiting review."""
    from src.actucheck.ai_workflow import save_draft
    from ui import demo_ai
    session.attempts += 1
    folder = session.directory / f"response-{session.attempts}"
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "model_reply.txt").write_text(reply["text"], encoding="utf-8")
    (folder / "outbound_request.json").write_bytes(reply["outbound"])
    draft_dir = session.directory / f"draft-{session.attempts}"
    result = {"exit_code": 3, "stdout": "", "stderr": "", "draft_dir": draft_dir, "draft": None, "template": None}
    try:
        draft = save_draft(draft_dir, session.request, _ReplyProvider(demo_ai.response_document(session.request, reply),
                                                                      reply["metadata"]))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        result["stderr"] = "The reply could not be registered as a draft: " + str(error)
        return result
    result.update(exit_code=1 if draft["response_valid"] else 2, draft=draft,
                  template=json.loads((draft_dir / "review_template.json").read_text(encoding="utf-8")))
    return result
