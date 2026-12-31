"""Thin local interface for ActuCheck.

Start it from the repository root:  streamlit run ui/app.py --server.address localhost

Every result shown here is read from the reports that the existing commands
published. The page performs no calculation or inference of its own and makes
no network or model call. Review screens only collect what the reviewer enters
and hand it to the existing approval commands, which decide whether to accept it.
"""

from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from ui import demo_ai, service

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
VIEW_HELP = ("**Results**: what the checks found. **Approve corrections**: fix a wrong cell, with a recorded reason. "
             "**Column mapping**: tell the tool what unfamiliar column headers mean. "
             "**Explanation review**: check a plain-language summary of a run before anyone relies on it.")
STATUS_BOX = {"clean": st.success, "review": st.warning, "blocked": st.error, "failed": st.error}
VIEWS = ["Results", "Approve corrections", "Column mapping", "Explanation review"]
UNRESOLVED, UNMAPPED = "", "(leave unmapped)"

st.set_page_config(page_title="ActuCheck", page_icon=":material/fact_check:", layout="wide")
state = st.session_state
state.setdefault("pending", [])
state.setdefault("approved", {})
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


# --- Sidebar: run inputs ------------------------------------------------------

def reviewer_documents(reconcile):
    documents = {}
    with st.sidebar.expander("Reviewer documents (optional)"):
        st.caption("Advanced. Decision files a reviewer prepared earlier, as described in the CLI guide. Most people can skip this.")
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


def sidebar():
    st.sidebar.title("ActuCheck")
    st.sidebar.caption("Checks insurance policy and claim spreadsheets and confirms the totals add up. Synthetic data only.")
    source = st.sidebar.radio("Workbooks", ["Sample case", "Upload"], horizontal=True,
                              help="Sample case: ready-made test spreadsheets, good for a first try. Upload: your own three files.")
    cases = service.samples()
    overrides = reviewed_overrides()
    request = None
    if source == "Sample case":
        keys = list(cases)
        key = st.sidebar.selectbox("Sample case", keys, index=keys.index("golden") if "golden" in keys else 0,
                                   help="Ready-made test spreadsheets. 'golden' is a clean set. Cases like development/B02 or B04 contain deliberate errors.")
        portfolio = st.sidebar.text_input("Portfolio", cases[key]["portfolio"], key="portfolio-" + key,
                                          help="The name of the book of business. It must match the name inside the Controls spreadsheet.")
        month = st.sidebar.text_input("Reporting month (YYYY-MM)", cases[key]["month"], key="month-" + key,
                                      help="The month being closed, for example 2025-01.")
        reconcile = st.sidebar.toggle("Reconcile totals and counts", True,
                                      help="On: also add up premiums, claims and counts and compare them with the control totals. Off: only check the rows and the links between claims and policies.")
        documents = reviewer_documents(reconcile)
        if st.sidebar.button("Run", type="primary", width="stretch", help="Run the checks on this computer. Takes a few seconds."):
            request = service.sample_request(key, reconcile)
            request.portfolio, request.month, request.documents = portfolio, month, documents
    else:
        uploads, sheets = {}, {}
        for role, label in ROLE_LABELS.items():
            if role in overrides:
                continue
            uploads[role] = st.sidebar.file_uploader(label + " workbook", type=["xlsx"], key="upload-" + role,
                                                     help="An Excel .xlsx file. It is copied unchanged; the original is never edited.")
            sheets[role] = st.sidebar.text_input(label + " worksheet", label, key="sheet-" + role,
                                                 help="The name of the tab inside the file that holds the data.")
        portfolio = st.sidebar.text_input("Portfolio", "", help="The name of the book of business. It must match the name inside the Controls spreadsheet.")
        month = st.sidebar.text_input("Reporting month (YYYY-MM)", "", help="The month being closed, for example 2025-01.")
        reconcile = st.sidebar.toggle("Reconcile totals and counts", True,
                                      help="On: also add up premiums, claims and counts and compare them with the control totals. Off: only check the rows and the links between claims and policies.")
        documents = reviewer_documents(reconcile)
        ready = all(uploads.values()) and portfolio.strip() and month.strip()
        if st.sidebar.button("Run", type="primary", width="stretch", disabled=not ready,
                             help="Run the checks on this computer. Takes a few seconds."):
            request = service.RunRequest(
                {role: (item.name, item.getvalue()) for role, item in uploads.items()},
                portfolio, month, sheets, reconcile, documents)
        if not ready:
            st.sidebar.caption("Add the workbooks, a portfolio and a month to run.")
    return apply_overrides(request, overrides) if request is not None else None


# --- Results ---------------------------------------------------------------------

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

    names = ["Findings", "Claim links"]
    reconciliation = result.output_dir / "Reconciliation_Report.xlsx"
    audit = result.output_dir / "Audit_Trail.xlsx"
    if reconciliation.is_file():
        names += ["Reconciliation", "Audit trail"]
    names += ["Run details", "Downloads"]
    st.caption("Findings: each problem and where it is. Claim links: which policy each claim matched. Reconciliation: "
               "totals compared with the control figures. Audit trail: every approved change. Downloads: the report files."
               if reconciliation.is_file() else
               "Findings: each problem and where it is. Claim links: which policy each claim matched.")
    tabs = dict(zip(names, st.tabs(names)))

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

def model_panel(session, current, kind):
    """Optional free-tier model draft (decision D50). Every guardrail lives in ui/demo_ai.py."""
    with st.expander("Ask an AI model for a draft (optional demo)"):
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
        body = json.loads(demo_ai.outbound(provider, model, session.request))
        st.code(body["messages"][0]["content"] + "\n\n" + body["messages"][1]["content"], language=None, wrap_lines=True)
        agreed = st.checkbox(f"This data is synthetic, and I agree to send the text above to {demo_ai.host(provider)}.",
                             key=kind + "-agree-" + session.directory.name)
        if st.button(f"Send to {config['label']}", disabled=not agreed, key=kind + "-send"):
            try:
                reply = demo_ai.ask(provider, model, session.request)
            except demo_ai.LimitReached as error:
                st.warning(str(error))
                return
            except demo_ai.DemoError as error:
                st.error(str(error))
                return
            current["draft"], current["decision"] = service.model_draft(session, reply), None


# --- Approve corrections ----------------------------------------------------------

def corrections_view():
    st.subheader("Approve corrections")
    st.write("Change a source cell value only from independent evidence. The original workbooks are never edited: "
             "the command applies approved changes to a derived copy and records before and after values in the audit trail.")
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
    st.caption(f"Bound to the run in {base.run_dir.name}. Duplicate dispositions and exclusions are prepared as files; see the CLI guide.")

    roles = sorted({record["role"] for record in records})
    left, middle, right = st.columns(3)
    role = left.selectbox("Workbook", roles, help="Which spreadsheet holds the wrong value.")
    rows = [record for record in records if record["role"] == role]
    record = middle.selectbox("Excel row", rows, format_func=lambda item: f"{item['row']}: " + " / ".join(
        str(value) for value in list(item["raw"].values())[:2]),
        help="The row number as Excel shows it. Row 1 is the header.")
    field = right.selectbox("Field", list(record["raw"]), help="The column to correct.")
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
    if not state["pending"]:
        st.caption("Nothing added yet.")
        return
    st.dataframe(pd.DataFrame(state["pending"]).astype(str), hide_index=True, width="stretch")
    if st.button("Clear batch"):
        state["pending"] = []
        st.rerun()
    reviewer = st.text_input("Reviewer identity", key="correction-reviewer",
                             help="Recorded as entered. The page does not authenticate the reviewer.")
    confirmed = st.checkbox("I checked each replacement against the cited source evidence and approve these changes.")
    if st.button("Approve and rerun", type="primary", disabled=not (confirmed and reviewer.strip())):
        try:
            document = service.build_corrections(base, state["pending"], reviewer)
            state["result"] = service.rerun_with_corrections(base, document)
        except (OSError, ValueError) as error:
            st.error(str(error))
            return
        state["pending"] = []
        state["goto"] = "Results"
        st.rerun()


# --- Column mapping -----------------------------------------------------------------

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
    st.markdown(f"**1. Source headers** ({session.role}, worksheet {session.sheet}, file {session.workbook_name})")
    columns = session.request["source_schema"]["columns"]
    st.dataframe(pd.DataFrame(columns).astype(str), hide_index=True, width="stretch")

    st.markdown("**2. Suggestion file**")
    if current["double"] is not None:
        st.caption("This layout ships with a fixed test-double response. It is hand-written test material, not model output.")
        if st.button("Use the demonstration test double",
                     help="Loads a ready-made suggestion written by hand for this sample layout. No model is involved."):
            current["draft"], current["decision"] = service.mapping_draft(session, ("response.json", current["double"])), None
    model_panel(session, current, "mapping")
    response = st.file_uploader("Mapping response (JSON) for exactly this request", type=["json"], key="mapping-response",
                                help="Advanced: a suggestion file prepared outside this page for this exact request.")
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

    st.markdown("**3. Reviewer choices**")
    choices = None
    if body["response_valid"]:
        suggestions = {item["source_column"]: item for item in body["response"]["suggestions"]}
        rows, evidence_rows = [], []
        for column in columns:
            item = suggestions[column["column"]]
            clear = item["canonical_field"] is not None and not item["ambiguous"]
            rows.append({"column": column["column"], "source header": column["name"],
                         "your choice": item["canonical_field"] if clear else UNRESOLVED, "your rationale": "",
                         "suggested": item["canonical_field"] or "", "ambiguous": item["ambiguous"],
                         "alternatives": ", ".join(item["alternatives"]),
                         "confidence": "" if item["confidence"] is None else str(item["confidence"])})
            evidence_rows.append({"column": str(column["column"]), "source header": column["name"],
                                  "evidence given with the suggestion": " ".join(item["evidence"])})
        st.caption("Set **your choice** and **your rationale** for every column. Ambiguous or unmapped suggestions start blank "
                   "and must be resolved from source evidence. Every canonical field must be chosen exactly once.")
        edited = st.data_editor(
            pd.DataFrame(rows), hide_index=True, width="stretch", key="choices-" + draft["draft_dir"].name,
            disabled=["column", "source header", "suggested", "ambiguous", "alternatives", "confidence"],
            column_config={"your choice": st.column_config.SelectboxColumn(
                options=[UNRESOLVED, UNMAPPED, *service.canonical_fields(session)], required=False)})
        choices = edited.to_dict("records")
        with st.expander("Evidence given with each suggestion"):
            st.dataframe(pd.DataFrame(evidence_rows), hide_index=True, width="stretch")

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
            blank = [str(row["column"]) for row in choices if not str(row["your rationale"] or "").strip()]
            if unresolved or blank:
                st.error("Not recorded. " + ("Choose a field or leave unmapped for column " + ", ".join(unresolved) + ". " if unresolved else "")
                         + ("Enter a rationale for column " + ", ".join(blank) + "." if blank else ""))
                return
            submitted = [{"source_column": int(row["column"]), "source_name": row["source header"],
                          "canonical_field": None if row["your choice"] == UNMAPPED else row["your choice"],
                          "rationale": str(row["your rationale"]).strip()} for row in choices]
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
    if current is None:
        if st.button("Read the facts of this run"):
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
    with st.expander(f"{len(facts)} fact fields", expanded=current["draft"] is None):
        st.dataframe(pd.DataFrame(facts).astype(str), hide_index=True, width="stretch")
    st.download_button("Download the explanation request", json.dumps(session.request, indent=2).encode("utf-8"),
                       file_name="explanation_request.json")

    st.markdown("**2. Draft explanation file**")
    st.caption("The demonstration test double is fixed hand-written text for the golden sample, not model output. "
               "On another run the checks may flag it.")
    if st.button("Use the demonstration test double", key="explanation-double",
                 help="Loads a ready-made draft written by hand for the golden sample. No model is involved."):
        current["draft"], current["decision"] = service.explanation_draft(
            session, ("response.json", service.demonstration_explanation(session))), None
    model_panel(session, current, "explanation")
    response = st.file_uploader("Explanation response (JSON) for exactly this request", type=["json"], key="explanation-response",
                                help="Advanced: a draft file prepared outside this page for this exact request.")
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
                   "It changes no values and is not a dataset release approval.")
    if outcome["decision_file"] is not None:
        st.download_button("Download explanation_decision.json", outcome["decision_file"].read_bytes(),
                           file_name="explanation_decision.json")
    st.caption(f"Review folder: {outcome['decision_dir']}")


# --- Page ---------------------------------------------------------------------------

request = sidebar()
if request is not None:
    with st.spinner("Running ActuCheck"):
        try:
            state["result"] = service.execute(request)
            state["base_result"] = state["result"]
            state["pending"] = []
            state["view"] = "Results"
        except (OSError, ValueError) as error:
            state.pop("result", None)
            st.error(f"The run could not start: {error}")

st.title("ActuCheck")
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

**Try it in three steps**
1. In the sidebar on the left, keep **Sample case** set to `golden` and select **Run**. Everything should pass.
2. Pick `development/B04` and run again. One claim amount is wrong, so the run is blocked.
3. Open **Approve corrections**, fix that amount with a reason, and watch the run pass.

Hover over the small **?** next to any control to see what it means.
""")
        st.caption("The checks run on this computer with the same engine as the command line. Nothing is sent anywhere "
                   "unless you choose the optional AI demo.")
elif view == "Approve corrections":
    corrections_view()
elif view == "Column mapping":
    mapping_view()
else:
    explanation_view()
