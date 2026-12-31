"""Web page for ActuCheck.

Start it from the repository root:  streamlit run ui/app.py --server.address localhost

Every result shown here is read from the reports that the existing commands
published. The page performs no calculation or inference of its own. Review
screens only collect what the reviewer enters and hand it to the existing
approval commands, which decide whether to accept it. The only network use is
the optional demo model panel, whose guardrails live in ui/demo_ai.py.
"""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from ui import demo_ai, report, service

ROLE_LABELS = {"policies": "Policies", "claims": "Claims", "controls": "Controls"}
DOCUMENT_LABELS = {
    "expected_inventory": "Expected inventory",
    "corrections": "Approved corrections",
    "release_approval": "Release approval",
}
HEADLINE = {
    "clean": "All checks passed.",
    "review": "Finished, with items a person should look at.",
    "blocked": "Problems were found that must be resolved before these numbers can be relied on.",
    "failed": "The run could not finish.",
}
VIEW_HELP = ("**Results**: what the checks found. **Approve corrections**: fix a wrong cell or a duplicate, with a recorded "
             "reason. **Column mapping**: tell the tool what unfamiliar column headers mean. "
             "**Explanation review**: check a plain-language summary before anyone relies on it.")
SAMPLE_NOTES = {
    "golden": "Clean data. Everything should pass.",
    "development/B01": "One premium amount is blank.",
    "development/B02": "One claim is pasted twice.",
    "development/B03": "One claim points to a policy that does not exist.",
    "development/B04": "One paid amount is typed as 350 instead of 250.",
    "development/B05": "One claim is missing.",
    "development/B06": "One claim's loss date falls outside its policy's cover.",
    "development/I01": "Two errors that cancel out, so the totals still match. Shows what totals alone cannot catch.",
}
MEASURES = {"earned_premium": "Earned premium", "paid_loss_to_date": "Paid losses", "case_reserve": "Case reserves",
            "reported_incurred_loss": "Incurred losses"}
STATUS_BOX = {"clean": st.success, "review": st.warning, "blocked": st.error, "failed": st.error}
VIEWS = ["Results", "Approve corrections", "Column mapping", "Explanation review"]
UNRESOLVED, UNMAPPED = "", "(leave unmapped)"
TOUR_CASE, TOUR_FIX = "development/B04", ("Claims", 4, "paid_loss_to_date")

st.set_page_config(page_title="ActuCheck", page_icon=":material/fact_check:", layout="wide")
state = st.session_state
state.setdefault("pending", [])
state.setdefault("dispositions", [])
state.setdefault("approved", {})
state.setdefault("history", [])
if "goto" in state:
    state["view"] = state.pop("goto")


def text_frame(headers, rows):
    return pd.DataFrame([["" if cell is None else str(cell) for cell in row] for row in rows], columns=headers)


def table(path, sheet, empty):
    """Show one report sheet exactly as stored, as inert text."""
    headers, rows = service.read_sheet(path, sheet)
    if not rows:
        st.info(empty)
        return
    st.dataframe(text_frame(headers, rows), hide_index=True, width="stretch")


def remember(result, label, base=True):
    """Make a run the one on screen and add it to this session's history."""
    result.label = label
    state["result"] = result
    state["history"].append(result)
    if base:
        state["base_result"] = result
        state["pending"], state["dispositions"] = [], []


def run_sample(key):
    remember(service.execute(service.sample_request(key)), key)


# --- Sidebar: run inputs ------------------------------------------------------

def reviewer_documents(reconcile):
    documents = {}
    st.caption("Decision files a reviewer prepared earlier, as described in the CLI guide. Most people can skip these.")
    for kind, label in DOCUMENT_LABELS.items():
        item = st.file_uploader(label, type=["json"], key="document-" + kind, disabled=not reconcile)
        if item is not None and reconcile:
            documents[kind] = (item.name, item.getvalue())
    return documents


def reviewed_overrides():
    """Roles for which this session holds a reviewed workbook and its approved mapping."""
    chosen = {}
    for role, item in state["approved"].items():
        if st.sidebar.checkbox(f"Use reviewed {ROLE_LABELS[role]} workbook with its approved mapping", True,
                               key="use-approved-" + role, help=f"{item['workbook'][0]}, worksheet {item['sheet']}"):
            chosen[role] = item
    return chosen


def apply_overrides(request, overrides):
    for role, item in overrides.items():
        request.workbooks[role] = item["workbook"]
        request.sheets[role] = item["sheet"]
        request.mappings[role] = ("approved_mapping.json", item["mapping"])
    return request


def advanced(reconcile_key):
    """Options most people never change."""
    reconcile = st.toggle("Reconcile totals and counts", True, key=reconcile_key,
                          help="On: also add up premiums, claims and counts and compare them with the control totals. "
                               "Off: only check the rows and the links between claims and policies.")
    return reconcile, reviewer_documents(reconcile)


def sidebar():
    st.sidebar.title("ActuCheck")
    st.sidebar.caption("Checks insurance policy and claim spreadsheets and confirms the totals add up. Synthetic data only.")
    source = st.sidebar.radio("Workbooks", ["Sample case", "Upload"], horizontal=True,
                              help="Sample case: ready-made test spreadsheets, good for a first try. Upload: your own three files.")
    cases = service.samples()
    overrides = reviewed_overrides()
    request, label = None, ""
    if source == "Sample case":
        keys = list(cases)
        key = st.sidebar.selectbox("Sample case", keys, index=keys.index("golden") if "golden" in keys else 0,
                                   help="Ready-made test spreadsheets. 'golden' is a clean set. The others each contain one deliberate error.")
        if key in SAMPLE_NOTES:
            st.sidebar.caption(SAMPLE_NOTES[key])
        with st.sidebar.expander("Advanced options"):
            portfolio = st.text_input("Portfolio", cases[key]["portfolio"], key="portfolio-" + key,
                                      help="The name of the book of business. It must match the name inside the Controls spreadsheet.")
            month = st.text_input("Reporting month (YYYY-MM)", cases[key]["month"], key="month-" + key,
                                  help="The month being closed, for example 2025-01.")
            reconcile, documents = advanced("reconcile-sample")
        if st.sidebar.button("Run", type="primary", width="stretch", help="Run the checks. Takes a few seconds."):
            request, label = service.sample_request(key, reconcile), key
            request.portfolio, request.month, request.documents = portfolio, month, documents
    else:
        uploads, sheets = {}, {}
        for role, name in ROLE_LABELS.items():
            if role in overrides:
                continue
            uploads[role] = st.sidebar.file_uploader(name + " workbook", type=["xlsx"], key="upload-" + role,
                                                     help="An Excel .xlsx file. It is copied unchanged; the original is never edited.")
            sheets[role] = st.sidebar.text_input(name + " worksheet", name, key="sheet-" + role,
                                                 help="The name of the tab inside the file that holds the data.")
        portfolio = st.sidebar.text_input("Portfolio", "", help="The name of the book of business. It must match the name inside the Controls spreadsheet.")
        month = st.sidebar.text_input("Reporting month (YYYY-MM)", "", help="The month being closed, for example 2025-01.")
        with st.sidebar.expander("Advanced options"):
            reconcile, documents = advanced("reconcile-upload")
        ready = all(uploads.values()) and portfolio.strip() and month.strip()
        if st.sidebar.button("Run", type="primary", width="stretch", disabled=not ready,
                             help="Run the checks. Takes a few seconds."):
            request, label = service.RunRequest(
                {role: (item.name, item.getvalue()) for role, item in uploads.items()},
                portfolio, month, sheets, reconcile, documents), "uploaded files"
        if not ready:
            st.sidebar.caption("Add the workbooks, a portfolio and a month to run.")
    return (apply_overrides(request, overrides), label) if request is not None else (None, "")


# --- Guided tour ----------------------------------------------------------------

def tour():
    """A five-step walk through a clean month, an error and its fix. Buttons only run the shipped samples."""
    step = state.get("tour")
    if step is None:
        return
    result = state.get("result")
    if step == 3 and result is not None and result.status == "clean" and "corrections" in result.request.documents:
        step = state["tour"] = 4
    box = st.container(border=True)
    box.markdown(f"**Guided tour, step {step + 1} of 5**")
    if step == 0:
        box.write("First, a clean month: five policies, four claims, and finance's control totals.")
        if box.button("Run the clean sample", type="primary", key="tour-next"):
            run_sample("golden")
            state["tour"], state["goto"] = 1, "Results"
            st.rerun()
    elif step == 1:
        box.write("Every total matched to the cent. Now the same month with one wrong number hidden in the claims file.")
        if box.button("Run the sample with an error", type="primary", key="tour-next"):
            run_sample(TOUR_CASE)
            state["tour"], state["goto"] = 2, "Results"
            st.rerun()
    elif step == 2:
        box.write("Blocked. Paid losses are CAD 100.00 above finance's figure, so the run stops instead of guessing. "
                  "The wrong cell is in the Claims file, row 4.")
        if box.button("Take me to the fix", type="primary", key="tour-next"):
            state["fix"], state["tour"], state["goto"] = TOUR_FIX, 3, "Approve corrections"
            st.rerun()
    elif step == 3:
        box.write("The cell is selected below and shows 350. Type **250** as the replacement, add a reason and where the "
                  "right value comes from, and select **Add to batch**. Then enter your name, tick the box and select "
                  "**Approve and rerun**.")
    else:
        box.write("Fixed. The run passes, the original file is untouched, and the **Audit trail** tab records who changed "
                  "what and why. That is the whole idea: find it, fix it on the record, prove the totals.")
    if box.button("End tour", key="tour-end"):
        state.pop("tour", None)
        st.rerun()


# --- Results ---------------------------------------------------------------------

def totals_chart(result):
    totals = service.totals(result)
    if not totals:
        return
    st.markdown("**Totals against finance's control figures**",
                help="Control is the figure finance supplied. Verified is what the checked records add up to.")
    # Dollars as numbers are used only to draw the bars. The table beside it shows the exact published cents.
    chart = pd.DataFrame([{"Measure": MEASURES.get(item["metric"], item["metric"]),
                           "Control": item["control_cents"] / 100 if item["control_cents"] is not None else None,
                           "Verified": item["verified_cents"] / 100 if item["verified_cents"] is not None else None}
                          for item in totals])
    left, right = st.columns([3, 2])
    left.bar_chart(chart, x="Measure", y=["Control", "Verified"], stack=False, horizontal=True, x_label="", y_label="CAD", height=280)
    right.dataframe(pd.DataFrame([{
        "Measure": MEASURES.get(item["metric"], item["metric"]),
        "Control": service.money(item["control_cents"]),
        "Verified": service.money(item["verified_cents"]) or "not established",
        "Difference": service.money(item["variance_cents"]),
        "Result": item["status"]} for item in totals]), hide_index=True, width="stretch")
    if any(item["verified_cents"] is None for item in totals):
        right.caption("\"Not established\" means the total cannot be trusted yet, for example because a record is "
                      "duplicated or missing. No bar is drawn for it.")


def finding_detail(result):
    found = service.findings(result)
    if not found:
        st.caption("No findings. Nothing needs attention.")
        return
    st.markdown("**Look closer at a finding**", help="Pick a finding to see the spreadsheet row it points at.")
    index = st.selectbox("Finding", range(len(found)), key="finding-" + result.run_dir.name, label_visibility="collapsed",
                         format_func=lambda i: f"{found[i]['severity']} · {found[i]['rule_id']} · {found[i]['role']} "
                                               f"row {found[i]['row']} · {found[i]['field']}")
    item = found[index]
    st.text(item["explanation"])
    cells = [(item["role"], item["row"], item["field"])]
    cells += [cell for cell in ((ref["role"], ref["row"], ref["field"]) for ref in item["related"]) if cell not in cells]
    cells.sort(key=lambda cell: cell[0] == "Controls")  # source records first; the control figure is the yardstick
    role, row, field = st.selectbox("Cell involved", cells, key=f"cell-{result.run_dir.name}-{index}",
                                    format_func=lambda cell: f"{cell[0]} row {cell[1]}, {cell[2]}",
                                    help="The cell the finding points at, and any other cells that feed into it.")
    raw = service.source_row(result, role, row)
    if raw is not None:
        frame = pd.DataFrame([{name: "" if value is None else str(value) for name, value in raw.items()}])
        styled = frame.style.apply(lambda column: ["background-color: #ffd6d6; color: #7f1d1d; font-weight: 600"
                                                   if column.name == field else ""], axis=0)
        st.dataframe(styled, hide_index=True, width="stretch")
    if role == "Controls":
        st.caption("This is finance's control figure, the yardstick the records are measured against. Change it only if "
                   "independent evidence shows the control itself is wrong, never to make the totals agree.")
    base = state.get("base_result")
    fixable = base is not None and base.run_dir == result.run_dir and "corrections" not in result.request.documents
    left, middle, _ = st.columns(3)
    if item["rule_id"] == "VAL008":
        if left.button("Resolve this duplicate", disabled=not fixable, key="fix-duplicate",
                       help="Open the screen where you choose which copy of the row counts."):
            state["goto"] = "Approve corrections"
            st.rerun()
    elif left.button("Fix this cell", disabled=not (fixable and raw is not None and field in raw), key="fix-cell",
                     help="Open the correction screen with this workbook, row and field already selected."):
        state["fix"], state["goto"] = (role, row, field), "Approve corrections"
        st.rerun()
    if result.receipt() is not None and middle.button("Explain this finding", key="explain-finding",
                                                      help="Open Explanation review to draft a plain-language "
                                                           "explanation of this one finding."):
        state["explain_focus"], state["goto"] = f"finding:{index + 1:04d}", "Explanation review"
        st.rerun()
    if not fixable:
        st.caption("Fixes start from a run that has no corrections applied yet. Run the case again to make another change.")


def history_tab(result):
    runs = state["history"]
    st.caption("Runs made in this session, newest last. Nothing is overwritten: each run keeps its own folder and reports.")
    st.dataframe(pd.DataFrame([{
        "Run": number, "Case": run.label, "Result": run.status,
        "Blocking findings": service.finding_counts(run).get("blocking", 0) if (run.output_dir / "Exception_Report.xlsx").is_file() else "",
        "Seconds": "" if run.seconds is None else f"{run.seconds:.2f}", "Folder": run.run_dir.name,
    } for number, run in enumerate(runs, start=1)]).astype(str), hide_index=True, width="stretch")
    if len(runs) < 2:
        st.caption("Run another case, or approve a correction, to compare two runs here.")
        return
    labels = {number: f"Run {number}: {run.label} ({run.status})" for number, run in enumerate(runs, start=1)}
    current = next((number for number, run in enumerate(runs, start=1) if run.run_dir == result.run_dir), len(runs))
    left, right = st.columns(2)
    shown = left.selectbox("Show run", list(labels), index=current - 1, format_func=labels.get,
                           key=f"show-run-{current}-{len(runs)}",
                           help="Switch the whole Results view to another run from this session.")
    if shown != current:
        state["result"] = runs[shown - 1]
        st.rerun()
    others = [number for number in labels if number != current]
    other = right.selectbox("Compare with", others, index=len(others) - 1, format_func=labels.get,
                            key=f"compare-run-{current}-{len(runs)}",
                            help="Put another run's totals beside this one, for example before and after a correction.")
    mine, theirs = service.totals(result), {item["metric"]: item for item in service.totals(runs[other - 1])}
    if not mine or not theirs:
        st.caption("Both runs need reconciliation on to compare totals.")
        return
    st.dataframe(pd.DataFrame([{
        "Measure": MEASURES.get(item["metric"], item["metric"]), "Control": service.money(item["control_cents"]),
        f"Run {current} verified": service.money(item["verified_cents"]) or "not established",
        f"Run {current} result": item["status"],
        f"Run {other} verified": service.money(theirs.get(item["metric"], {}).get("verified_cents")) or "not established",
        f"Run {other} result": theirs.get(item["metric"], {}).get("status", ""),
    } for item in mine]), hide_index=True, width="stretch")


def approved_explanation(result):
    """The explanation approved in this session for exactly this run, if there is one."""
    current = state.get("explanation")
    if current is None or current["session"].run_dir != result.run_dir or current["decision"] is None:
        return None
    outcome = current["decision"]
    if outcome["status"] != "human_approved_draft" or outcome["decision_file"] is None:
        return None
    return json.loads(outcome["decision_file"].read_text(encoding="utf-8"))


def show(result):
    STATUS_BOX[result.status](f"**{HEADLINE[result.status]}** Exit code {result.exit_code}: {result.status}. {result.meaning}")
    if result.stderr.strip():
        st.code(result.stderr.strip(), language=None)
    exception = result.output_dir / "Exception_Report.xlsx"
    if not exception.is_file():
        st.info("No reports were published for this run.")
        with st.expander("Command"):
            st.code("python -m src.actucheck " + " ".join(result.argv), language=None)
        return

    counts = service.finding_counts(result)
    receipt = result.receipt()
    columns = st.columns(3)
    columns[0].metric("Blocking findings", counts.get("blocking", 0),
                      help="Problems that must be resolved, such as a missing amount or a claim with no matching policy.")
    columns[1].metric("Review findings", counts.get("review", 0),
                      help="Unusual items a person should look at. They do not stop the run.")
    columns[2].metric("Informational", counts.get("informational", 0), help="Notes only. No action needed.")
    if receipt:
        st.markdown(f"Dataset status: **{receipt['dataset_status']}**",
                    help="Provisional means the numbers passed the checks but no reviewer has signed them off for release yet.")
        st.caption("Dataset version " + receipt["dataset_version"])
    else:
        st.caption("Validation and linkage only. No dataset was processed.")
    left, right = st.columns([1, 3])
    left.download_button("Download one-page summary", report.build(result, approved_explanation(result)),
                         file_name="ActuCheck_Summary.html", mime="text/html", key="summary-" + result.run_dir.name,
                         help="A single page with the result, totals, findings and approved changes. Open it in a "
                              "browser and print to PDF if you need one.")
    if result.seconds is not None:
        right.caption(f"Checked in {result.seconds:.2f} seconds on this machine. Case: {result.label or 'not recorded'}.")

    names = ["Overview", "Findings", "Claim links"]
    reconciliation = result.output_dir / "Reconciliation_Report.xlsx"
    audit = result.output_dir / "Audit_Trail.xlsx"
    if reconciliation.is_file():
        names += ["Reconciliation", "Audit trail"]
    names += ["History", "Run details", "Downloads"]
    tabs = dict(zip(names, st.tabs(names)))

    with tabs["Overview"]:
        totals_chart(result)
        finding_detail(result)
    with tabs["Findings"]:
        table(exception, "Findings", "No findings.")
    with tabs["Claim links"]:
        table(exception, "Claim_Links", "No claim rows were read.")
    if reconciliation.is_file():
        with tabs["Reconciliation"]:
            st.subheader("Financial")
            table(reconciliation, "Financial", "No financial comparisons.")
            st.subheader("Population")
            table(reconciliation, "Population", "No population comparisons.")
            st.subheader("Limitations")
            table(reconciliation, "Limitations", "No limitations recorded.")
        with tabs["Audit trail"]:
            st.subheader("Applied actions")
            table(audit, "Actions", "No corrections, dispositions or exclusions were applied.")
            st.subheader("Schema mappings")
            table(audit, "Mappings", "No schema mapping was used.")
            st.subheader("Reviewer documents")
            table(audit, "Review_Inputs", "No reviewer documents were supplied.")
            st.subheader("Original findings")
            table(audit, "Original_Findings", "No findings before corrections.")
    with tabs["History"]:
        history_tab(result)
    with tabs["Run details"]:
        st.subheader("Inputs")
        table(exception, "Inputs", "No inputs recorded.")
        st.subheader("Settings")
        table(exception, "Run", "No settings recorded.")
        st.subheader("Equivalent command")
        st.code("python -m src.actucheck " + " ".join(result.argv), language=None)
        st.caption(f"Run folder: {result.run_dir}")
    with tabs["Downloads"]:
        st.caption("Files exactly as published. Hashes are listed in run_receipt.json when reconciliation ran.")
        submitted = sorted((result.run_dir / "inputs").glob("documents/*/*")) + sorted((result.run_dir / "inputs").glob("mappings/*/*"))
        for path in [*result.artifacts, *submitted]:
            st.download_button(path.name, path.read_bytes(), file_name=path.name, key="download-" + str(path))


# --- Optional demo model ---------------------------------------------------------------

def model_panel(session, current, kind, focus=None):
    """Optional free-tier model draft (decision D50). Every guardrail lives in ui/demo_ai.py."""
    with st.expander("Ask an AI model for a draft (optional demo)", expanded=focus is not None):
        st.caption("Sends the text shown below over the internet to an outside free-tier service. Use synthetic data only. "
                   "The reply is only a draft: it gets the same checks and the same human review as any other.")
        provider = st.selectbox("Provider", list(demo_ai.PROVIDERS), format_func=lambda key: demo_ai.PROVIDERS[key]["label"],
                                key=kind + "-provider", help="The outside service that will receive the text.")
        config = demo_ai.PROVIDERS[provider]
        if not demo_ai.key_configured(provider):
            st.info(f"No key found for {config['label']}. Add a line `{config['key']}=your key` to the file `.env` in the "
                    "project folder and reload this page. Never type a key into this page.")
            return
        listed = state.setdefault("models", {}).get(provider)
        if listed:
            preferred = demo_ai.default_model(provider)
            model = st.selectbox("Model", listed, index=listed.index(preferred) if preferred in listed else None,
                                 key=kind + "-model-pick-" + provider, help="The model that will write the draft.")
        else:
            model = st.text_input("Model", demo_ai.default_model(provider), key=kind + "-model-" + provider,
                                  help="The model name as the provider spells it. Select List models to see the choices.")
        if st.button("List models", key=kind + "-list-" + provider,
                     help="Asks the provider which models your key can use. Sends no spreadsheet data."):
            try:
                state["models"][provider] = demo_ai.list_models(provider)
                st.rerun()
            except demo_ai.DemoError as error:
                st.error(str(error))
        try:
            status = demo_ai.limit_status()
        except demo_ai.DemoError as error:
            st.error(str(error))
            return
        st.caption(f"Requests left: {status['left_this_hour']} this hour, {status['left_today']} today, "
                   f"at most one every {demo_ai.MIN_INTERVAL_SECONDS} seconds. Failed attempts count too.")
        model = (model or "").strip()
        if not model:
            return
        st.markdown("Exactly what will be sent", help="Nothing else leaves this computer. The key travels in a header and is never shown.")
        try:
            body = json.loads(demo_ai.outbound(provider, model, session.request, focus))
        except demo_ai.DemoError as error:
            st.error(str(error))
            return
        st.code(body["messages"][0]["content"] + "\n\n" + body["messages"][1]["content"], language=None, wrap_lines=True)
        agreed = st.checkbox(f"This data is synthetic, and I agree to send the text above to {demo_ai.host(provider)}.",
                             key=f"{kind}-agree-{session.directory.name}-{focus}")
        if st.button(f"Send to {config['label']}", disabled=not agreed, key=kind + "-send"):
            try:
                reply = demo_ai.ask(provider, model, session.request, focus)
            except demo_ai.LimitReached as error:
                st.warning(str(error))
                return
            except demo_ai.DemoError as error:
                st.error(str(error))
                return
            current["draft"], current["decision"] = service.model_draft(session, reply), None


# --- Approve corrections ----------------------------------------------------------

def duplicates_section(base):
    groups = service.duplicate_groups(base)
    if not groups:
        return
    st.markdown("**Duplicate rows**", help="The same record appears more than once. Choose the one row that counts. "
                                           "Every copy stays in the audit trail.")
    for group in groups:
        box = st.container(border=True)
        numbers = [record["row"] for record in group["rows"]]
        box.text(f"{group['role']} rows {', '.join(map(str, numbers))} share the key {group['key']}.")
        box.dataframe(pd.DataFrame([{"Excel row": record["row"], **{name: "" if value is None else str(value)
                                                                    for name, value in record["raw"].items()}}
                                    for record in group["rows"]]).astype(str), hide_index=True, width="stretch")
        key = f"duplicate-{group['role']}-{group['key']}"
        keep = box.radio("Row to keep", numbers, index=None, horizontal=True, key=key + "-keep",
                         help="The one row that should count. Nothing is preselected.")
        rationale = box.text_input("Why this row", key=key + "-why", help="Why this copy is the one that counts.")
        evidence = box.text_input("Source evidence for the duplicate decision", key=key + "-evidence",
                                  help="What confirms it, for example the claims system record.")
        if box.button("Add duplicate decision to batch", key=key + "-add",
                      disabled=keep is None or not (rationale.strip() and evidence.strip())):
            state["dispositions"] = [item for item in state["dispositions"]
                                     if (item["role"], item["key"]) != (group["role"], group["key"])]
            state["dispositions"].append({"role": group["role"], "key": group["key"], "retained_row": keep,
                                          "rationale": rationale, "evidence_ref": evidence})
            st.rerun()


def corrections_view():
    st.subheader("Approve corrections")
    st.write("Change a source cell value, or settle a duplicate, only from independent evidence. The original workbooks "
             "are never edited: approved changes go to a copy, and the before and after values are kept in the audit trail.")
    base = state.get("base_result")
    if base is None:
        st.info("Run a case first. Corrections are bound to the exact files of that run.")
        return
    try:
        records = service.source_records(base)
    except ValueError as error:
        st.info(str(error))
        return
    if not records:
        st.info("This run read no source rows.")
        return
    st.caption(f"Bound to the run in {base.run_dir.name}.")
    duplicates_section(base)

    st.markdown("**Correct a cell**")
    roles = sorted({record["role"] for record in records})
    fix = state.pop("fix", None)
    if fix is not None and fix[0] in roles:
        state["correct-role"] = fix[0]
    left, middle, right = st.columns(3)
    role = left.selectbox("Workbook", roles, key="correct-role", help="Which spreadsheet holds the wrong value.")
    rows = [record for record in records if record["role"] == role]
    if fix is not None and fix[0] == role:
        chosen = next((record for record in rows if record["row"] == fix[1]), None)
        if chosen is not None:
            state["correct-row-" + role] = chosen
            if fix[2] in chosen["raw"]:
                state[f"correct-field-{role}-{chosen['row']}"] = fix[2]
    record = middle.selectbox("Excel row", rows, key="correct-row-" + role, format_func=lambda item: f"{item['row']}: " + " / ".join(
        str(value) for value in list(item["raw"].values())[:2]),
        help="The row number as Excel shows it. Row 1 is the header.")
    field = right.selectbox("Field", list(record["raw"]), key=f"correct-field-{role}-{record['row']}", help="The column to correct.")
    original, cell_type = record["raw"][field], record["cell_types"].get(field)
    st.markdown("Original value in the source workbook")
    st.code("(blank)" if original is None else str(original), language=None)
    key = f"{role}-{record['row']}-{field}"
    kind = st.radio("Replacement is", ["number", "text"], index=0 if cell_type == "n" else 1, horizontal=True, key="kind-" + key)
    replacement = st.text_input("Replacement value", key="replacement-" + key,
                                help="Numbers as plain digits, for example 250 or -25.00. Dates as YYYY-MM-DD text.")
    rationale = st.text_area("Rationale", key="rationale-" + key, height=80, help="Why the original value is wrong.")
    evidence = st.text_input("Independent source evidence reference", key="evidence-" + key,
                             help="Where the correct value comes from, for example a policy document or a system record. "
                                  "It must be something other than the spreadsheet itself.")
    if st.button("Add to batch", disabled=not (replacement.strip() and rationale.strip() and evidence.strip())):
        state["pending"] = [item for item in state["pending"]
                            if (item["role"], item["row"], item["field"]) != (role, record["row"], field)]
        state["pending"].append({"role": role, "row": record["row"], "field": field,
                                 "original": "(blank)" if original is None else str(original),
                                 "replacement": replacement.strip(), "replacement_type": kind,
                                 "rationale": rationale, "evidence_ref": evidence})
        st.rerun()

    st.divider()
    st.markdown("**Batch awaiting approval**")
    if not state["pending"] and not state["dispositions"]:
        st.caption("Nothing added yet.")
        return
    if state["pending"]:
        st.dataframe(pd.DataFrame(state["pending"]).astype(str), hide_index=True, width="stretch")
    if state["dispositions"]:
        st.dataframe(pd.DataFrame([{"workbook": item["role"], "duplicate key": item["key"], "row kept": item["retained_row"],
                                    "rationale": item["rationale"], "evidence_ref": item["evidence_ref"]}
                                   for item in state["dispositions"]]).astype(str), hide_index=True, width="stretch")
    if st.button("Clear batch"):
        state["pending"], state["dispositions"] = [], []
        st.rerun()
    reviewer = st.text_input("Reviewer identity", key="correction-reviewer",
                             help="Recorded as entered. The page does not authenticate the reviewer.")
    confirmed = st.checkbox("I checked each change against the cited source evidence and approve these changes.")
    if st.button("Approve and rerun", type="primary", disabled=not (confirmed and reviewer.strip())):
        try:
            document = service.build_corrections(base, state["pending"], reviewer, dispositions=state["dispositions"])
            remember(service.rerun_with_corrections(base, document), (base.label or "run") + " + approved changes", base=False)
        except (OSError, ValueError) as error:
            st.error(str(error))
            return
        state["pending"], state["dispositions"] = [], []
        state["goto"] = "Results"
        st.rerun()


# --- Column mapping -----------------------------------------------------------------

def column_card(column, item, fields, name, clear):
    """One source column: what was suggested, and the reviewer's own choice and reason."""
    box = st.container(border=True)
    # Header text and suggestion text come from the workbook or a model reply: shown as plain text, never as markup.
    box.markdown(f"**Column {column['column']}**")
    box.code(column["name"], language=None)
    if clear:
        note = f"Suggested: {item['canonical_field']}"
    elif item["canonical_field"] is None and not item["ambiguous"]:
        note = "No suggestion. Choose a field, or leave it unmapped."
    else:
        note = "Unclear. Possible fields: " + (", ".join(map(str, item["alternatives"])) or "none offered")
    if item["confidence"] is not None:
        note += f" · confidence {item['confidence']} (uncalibrated)"
    box.text(note + "\n" + " ".join(map(str, item["evidence"])))
    options = [UNRESOLVED, UNMAPPED, *fields]
    left, right = box.columns(2)
    choice = left.selectbox(f"Field for column {column['column']}", options,
                            index=options.index(item["canonical_field"]) if clear else 0,
                            key=f"choice-{name}-{column['column']}",
                            format_func=lambda value: "(choose)" if value == UNRESOLVED else value,
                            help="What this column means. Each field can be used by only one column.")
    reason = right.text_input(f"Reason for column {column['column']}", key=f"reason-{name}-{column['column']}",
                              help="Why this choice is right, in your own words.")
    return choice, reason


def mapping_view():
    st.subheader("Column mapping")
    st.write("Use this when a spreadsheet's column headers are not the standard names. You get a suggestion for what each "
             "column means, then you confirm or change every one. Nothing is processed until you approve.")
    source = st.radio("Workbook", ["Offline demonstration layout", "Upload"], horizontal=True, key="mapping-source")
    if source == "Offline demonstration layout":
        cases = service.demonstration_cases()
        case_id = st.selectbox("Demonstration layout", list(cases), format_func=lambda key: f"{key}: {cases[key]['role']}, "
                               f"worksheet {cases[key]['worksheet']}")
        st.caption("A golden workbook with renamed headers, from tests/fixtures/ai_offline. Synthetic test material.")
        if st.button("Read headers"):
            try:
                case, path, fixed = service.demonstration_workbook(case_id, service.RUNS / "demonstration" / case_id)
                session = service.mapping_start(case["role"], case["worksheet"], (path.name, path.read_bytes()))
                state["mapping"] = {"session": session, "draft": None, "decision": None,
                                    "double": json.dumps(fixed(case, session.request)).encode("utf-8")}
            except (OSError, ValueError) as error:
                st.error(str(error))
    else:
        left, right = st.columns(2)
        role = left.selectbox("Workbook role", ["Policies", "Claims", "Controls"])
        sheet = right.text_input("Worksheet name", role)
        upload = st.file_uploader("Workbook", type=["xlsx"], key="mapping-workbook")
        if st.button("Read headers", disabled=upload is None or not sheet.strip()):
            try:
                session = service.mapping_start(role, sheet.strip(), (upload.name, upload.getvalue()))
                state["mapping"] = {"session": session, "draft": None, "decision": None, "double": None}
            except (OSError, ValueError, KeyError) as error:
                st.error(f"The headers could not be read: {error}")

    current = state.get("mapping")
    if current is None:
        return
    session = current["session"]
    st.divider()
    st.markdown("**1. Source headers**")
    st.text(f"{session.role}, worksheet {session.sheet}, file {session.workbook_name}")
    columns = session.request["source_schema"]["columns"]
    st.dataframe(pd.DataFrame([{"column": str(column["column"]), "source header": str(column["name"])} for column in columns]),
                 hide_index=True, width="stretch")

    st.markdown("**2. Get a suggestion**")
    if current["double"] is not None:
        st.caption("This layout ships with a fixed test-double response. It is hand-written test material, not model output.")
        if st.button("Use the demonstration test double",
                     help="Loads a ready-made suggestion written by hand for this sample layout. No model is involved."):
            current["draft"], current["decision"] = service.mapping_draft(session, ("response.json", current["double"])), None
    model_panel(session, current, "mapping")
    with st.expander("Use a suggestion file prepared elsewhere"):
        response = st.file_uploader("Mapping response (JSON) for exactly this request", type=["json"], key="mapping-response",
                                    help="A suggestion file prepared outside this page for this exact request.")
        st.download_button("Download the mapping request", json.dumps(session.request, indent=2).encode("utf-8"),
                           file_name="mapping_request.json")
        if response is not None and st.button("Register as draft"):
            current["draft"], current["decision"] = service.mapping_draft(session, (response.name, response.getvalue())), None
    draft = current["draft"]
    if draft is None:
        return
    if draft["draft"] is None:
        st.error("No draft was created. " + draft["stderr"].strip())
        return
    body = draft["draft"]
    if not body["response_valid"]:
        st.error("The response is malformed and is retained as an unapproved draft. It cannot be approved.")
        st.dataframe(pd.DataFrame(body["issues"]).astype(str), hide_index=True, width="stretch")
    else:
        st.warning("Draft awaiting human review. Confidence values are uncalibrated suggestions, not evidence.")
    metadata = body["model_metadata"]
    st.caption(f"Source of this suggestion: {metadata.get('provider')} / {metadata.get('model')} / {metadata.get('execution_mode')}")

    st.markdown("**3. Your choices**")
    choices = None
    if body["response_valid"]:
        name = draft["draft_dir"].name
        suggestions = {item["source_column"]: item for item in body["response"]["suggestions"]}
        fields = service.canonical_fields(session)
        is_clear = {column["column"]: suggestions[column["column"]]["canonical_field"] is not None
                    and not suggestions[column["column"]]["ambiguous"] for column in columns}
        open_columns = [column for column in columns if not is_clear[column["column"]]]
        clear_columns = [column for column in columns if is_clear[column["column"]]]
        picked = {}
        if open_columns:
            st.markdown(f"Needs your decision ({len(open_columns)})",
                        help="The suggestion could not settle these. Decide from source evidence, not from the suggestion.")
            for column in open_columns:
                picked[column["column"]] = column_card(column, suggestions[column["column"]], fields, name, False)
        shared = ""
        if clear_columns:
            with st.expander(f"Clear suggestions ({len(clear_columns)}): check them, change any that are wrong",
                             expanded=not open_columns):
                shared = st.text_input("One reason for every clear suggestion you keep", key="shared-reason-" + name,
                                       help="Used for any column below whose own reason is left empty. Write it yourself; "
                                            "nothing is filled in for you.")
                for column in clear_columns:
                    picked[column["column"]] = column_card(column, suggestions[column["column"]], fields, name, True)
        choices = [{"column": column["column"], "source header": column["name"],
                    "your choice": picked[column["column"]][0],
                    "your rationale": picked[column["column"]][1].strip()
                    or (shared.strip() if is_clear[column["column"]] else "")} for column in columns]

    st.markdown("**4. Your decision**")
    reviewer = st.text_input("Reviewer identity", key="mapping-reviewer",
                             help="Recorded as entered. The page does not authenticate the reviewer.")
    rationale = st.text_area("Overall rationale", key="mapping-rationale", height=80, help="Why you accept or reject this mapping.")
    evidence = st.text_input("Independent source evidence reference", key="mapping-evidence",
                             help="What you checked the headers against, for example the data provider's file layout.")
    options = ["approve", "reject"] if body["response_valid"] else ["reject"]
    decision = st.radio("Decision", options, index=None, horizontal=True, key="mapping-decision-" + draft["draft_dir"].name,
                        help="Approve: use your choices for the next run. Reject: discard this suggestion. Nothing is preselected.")
    if st.button("Record decision", type="primary", disabled=decision is None or not (reviewer.strip() and rationale.strip() and evidence.strip())):
        submitted = None
        if decision == "approve":
            unresolved = [str(row["column"]) for row in choices if row["your choice"] in (UNRESOLVED, None)]
            blank = [str(row["column"]) for row in choices if not row["your rationale"]]
            if unresolved or blank:
                st.error("Not recorded. " + ("Choose a field or leave unmapped for column " + ", ".join(unresolved) + ". " if unresolved else "")
                         + ("Enter a reason for column " + ", ".join(blank) + "." if blank else ""))
                return
            submitted = [{"source_column": int(row["column"]), "source_name": row["source header"],
                          "canonical_field": None if row["your choice"] == UNMAPPED else row["your choice"],
                          "rationale": row["your rationale"]} for row in choices]
        current["decision"] = service.mapping_decide(session, draft, decision, submitted, reviewer, rationale, evidence)
        outcome = current["decision"]
        if outcome["approved_mapping"] is not None:
            state["approved"][session.role.lower()] = {
                "workbook": (session.workbook_name, session.workbook.read_bytes()), "sheet": session.sheet,
                "mapping": outcome["approved_mapping"].read_bytes()}

    outcome = current["decision"]
    if outcome is None:
        return
    st.divider()
    if outcome["exit_code"] != 0:
        detail = (outcome["outcome"] or {}).get("error") or outcome["stderr"].strip()
        st.error(f"The review command did not accept this decision (exit {outcome['exit_code']}). {detail}")
    elif outcome["approved_mapping"] is None:
        st.info("Rejection recorded. No mapping is available for processing.")
    else:
        st.success(f"Approval recorded. In the sidebar, tick the reviewed {session.role} workbook and select Run. "
                   "Schema approval changes no values and releases no dataset.")
        st.download_button("Download approved_mapping.json", outcome["approved_mapping"].read_bytes(),
                           file_name="approved_mapping.json")
    st.caption(f"Review folder: {outcome['decision_dir']}")


# --- Explanation review --------------------------------------------------------------

def explanation_view():
    st.subheader("Explanation review")
    st.write("A short plain-language summary of a run, for people who will not read the reports. It starts as a draft. "
             "Every fact it states is compared with the calculated results, and you read the wording before approving it.")
    result = state.get("result")
    if result is None:
        st.info("Run a case first. An explanation is bound to the exact reports of one run.")
        return
    if result.receipt() is None:
        st.info("Explanations need a completed run with reconciliation on.")
        return
    current = state.get("explanation")
    if current is not None and current["session"].run_dir != result.run_dir:
        current = None
        state.pop("explanation", None)
    st.caption(f"Bound to the run in {result.run_dir.name}, dataset version {result.receipt()['dataset_version']}.")
    wanted = state.pop("explain_focus", None)
    if current is None:
        if st.button("Read the facts of this run") or wanted is not None:
            try:
                state["explanation"] = current = {"session": service.explanation_start(result), "draft": None, "decision": None}
            except (OSError, ValueError) as error:
                st.error(str(error))
        if current is None:
            return
    session = current["session"]

    st.markdown("**1. Deterministic facts available for citation**")
    st.caption("Money is integer cents. An explanation may state only what these facts support.")
    facts = service.explanation_facts(session)
    with st.expander(f"{len(facts)} fact fields", expanded=current["draft"] is None and wanted is None):
        st.dataframe(pd.DataFrame(facts).astype(str), hide_index=True, width="stretch")

    st.markdown("**2. Get a draft**")
    subjects = [None, *[fact["evidence_id"] for fact in session.request["facts"] if fact["kind"] == "finding"]]
    explanations = {fact["evidence_id"]: fact["values"] for fact in session.request["facts"]}
    subject_key = "explain-subject-" + session.directory.name
    if wanted in subjects and wanted is not None:
        state[subject_key] = wanted
    focus = st.selectbox("What the AI draft should cover", subjects, key=subject_key,
                         format_func=lambda item: "The whole run" if item is None else
                         f"{item}: {explanations[item]['rule_id']} ({explanations[item]['severity']})",
                         help="The whole run, or one finding explained in plain language. Applies to the AI demo below.")
    st.caption("The demonstration test double is fixed hand-written text for the golden sample, not model output. "
               "On another run the checks may flag it.")
    if st.button("Use the demonstration test double", key="explanation-double",
                 help="Loads a ready-made draft written by hand for the golden sample. No model is involved."):
        current["draft"], current["decision"] = service.explanation_draft(
            session, ("response.json", service.demonstration_explanation(session))), None
    model_panel(session, current, "explanation", focus)
    with st.expander("Use a draft file prepared elsewhere"):
        response = st.file_uploader("Explanation response (JSON) for exactly this request", type=["json"], key="explanation-response",
                                    help="A draft file prepared outside this page for this exact request.")
        st.download_button("Download the explanation request", json.dumps(session.request, indent=2).encode("utf-8"),
                           file_name="explanation_request.json")
        if response is not None and st.button("Register as draft"):
            current["draft"], current["decision"] = service.explanation_draft(session, (response.name, response.getvalue())), None
    draft = current["draft"]
    if draft is None:
        return
    if draft["draft"] is None:
        st.error("No draft was created. " + draft["stderr"].strip())
        return
    body = draft["draft"]
    metadata = body["model_metadata"]
    st.caption(f"Source of this draft: {metadata.get('provider')} / {metadata.get('model')} / {metadata.get('execution_mode')}")
    if not body["response_valid"]:
        st.error("The response is malformed and is retained as an unapproved draft. It cannot be approved.")
        st.dataframe(pd.DataFrame(body["issues"]).astype(str), hide_index=True, width="stretch")
    else:
        st.markdown("**3. Draft text and claims**")
        st.warning("Draft awaiting human review. The checks below flag recognisable problems only; they do not verify the wording.")
        st.code(body["response"]["draft_text"], language=None, wrap_lines=True)
        values = {(fact["evidence_id"], fact["field"]): fact["value"] for fact in facts}
        claims = [{"evidence_id": claim["evidence_id"], "field": claim["field"], "claimed value": claim["value"],
                   "deterministic value": values.get((claim["evidence_id"], claim["field"]), "(no such fact)")}
                  for claim in body["response"]["claims"]]
        st.dataframe(pd.DataFrame(claims).astype(str), hide_index=True, width="stretch")
        st.caption("Evidence cited: " + ", ".join(str(ref) for ref in body["response"]["evidence_refs"]))
        if body["issues"]:
            st.error("The checks flagged this draft. The review command refuses approval while any flag remains; "
                     "the draft can only be rejected. Flags are never edited or waived here.")
            st.dataframe(pd.DataFrame(body["issues"]).astype(str), hide_index=True, width="stretch")
        else:
            st.caption("No flags from the structured checks. That is not a statement that the wording is correct.")

    st.markdown("**4. Reviewer decision**")
    name = draft["draft_dir"].name
    text_reviewed = st.checkbox("I read the full draft text.", key="explanation-text-" + name)
    facts_reviewed = st.checkbox("I checked every stated fact against the deterministic results.", key="explanation-facts-" + name)
    reviewer = st.text_input("Reviewer identity", key="explanation-reviewer",
                             help="Recorded as entered. The page does not authenticate the reviewer.")
    rationale = st.text_area("Rationale", key="explanation-rationale", height=80, help="Why you accept or reject this draft.")
    evidence = st.text_input("Evidence reference", key="explanation-evidence",
                             help="What you compared the draft with, for example the reconciliation report of this run.")
    options = ["approve", "reject"] if body["response_valid"] else ["reject"]
    decision = st.radio("Decision", options, index=None, horizontal=True, key="explanation-decision-" + name,
                        help="Approve: this text may be used for this run. Reject: it may not. Nothing is preselected.")
    if st.button("Record decision", type="primary", disabled=decision is None or not (reviewer.strip() and rationale.strip() and evidence.strip())):
        current["decision"] = service.explanation_decide(session, draft, decision, text_reviewed, facts_reviewed,
                                                         reviewer, rationale, evidence)
    outcome = current["decision"]
    if outcome is None:
        return
    st.divider()
    if outcome["exit_code"] != 0:
        detail = (outcome["outcome"] or {}).get("error") or outcome["stderr"].strip()
        st.error(f"The review command did not accept this decision (exit {outcome['exit_code']}). {detail}")
    elif outcome["status"] == "rejected":
        st.info("Rejection recorded. The draft is retained unchanged and is not approved for use.")
    else:
        st.success("Approval of this draft recorded. It approves this text for this run only. "
                   "It changes no values and is not a dataset release approval. The one-page summary on the Results "
                   "view now includes it.")
    if outcome["decision_file"] is not None:
        st.download_button("Download explanation_decision.json", outcome["decision_file"].read_bytes(),
                           file_name="explanation_decision.json")
    st.caption(f"Review folder: {outcome['decision_dir']}")


# --- Page ---------------------------------------------------------------------------

def progress():
    """Where this session stands, in the order a month-end check runs."""
    result = state.get("result")
    if result is None:
        return "**1 Check** → 2 Fix → 3 Summarise"
    fixed = result.request is not None and "corrections" in result.request.documents
    if result.status in ("blocked", "failed"):
        return "1 Check: done → **2 Fix: problems to resolve** → 3 Summarise"
    if approved_explanation(result) is not None:
        return f"1 Check: done → 2 Fix: {'done' if fixed else 'not needed'} → 3 Summarise: done"
    return f"1 Check: done → 2 Fix: {'done' if fixed else 'not needed'} → **3 Summarise: optional, not done**"


request, label = sidebar()
if request is not None:
    with st.spinner("Running ActuCheck"):
        try:
            remember(service.execute(request), label)
            state["view"] = "Results"
        except (OSError, ValueError) as error:
            state.pop("result", None)
            st.error(f"The run could not start: {error}")

st.title("ActuCheck")
st.caption(progress())
tour()
view = st.radio("View", VIEWS, horizontal=True, label_visibility="collapsed", key="view")
st.caption(VIEW_HELP)
if view == "Results":
    if "result" in state:
        show(state["result"])
    else:
        st.markdown("""
**What this does.** An insurer's month-end numbers come from three spreadsheets: policies, claims and control totals.
ActuCheck checks every row, links each claim to its policy, and confirms that the totals add up to the cent.
Anything wrong is listed with the exact cell, and nothing is changed without a named person approving it.
""")
        if state.get("tour") is None and st.button("Take the two-minute guided tour", type="primary", key="tour-start",
                                                   help="Walks through a clean month, a hidden error and its fix."):
            state["tour"] = 0
            st.rerun()
        st.markdown("""
**Or explore on your own**
1. In the sidebar on the left, keep **Sample case** set to `golden` and select **Run**. Everything should pass.
2. Pick `development/B04` and run again. One claim amount is wrong, so the run is blocked.
3. Open **Approve corrections**, fix that amount with a reason, and watch the run pass.

Hover over the small **?** next to any control to see what it means.
""")
        st.caption("The checks use the same engine as the command line. Nothing is sent anywhere "
                   "unless you choose the optional AI demo.")
elif view == "Approve corrections":
    corrections_view()
elif view == "Column mapping":
    mapping_view()
else:
    explanation_view()
