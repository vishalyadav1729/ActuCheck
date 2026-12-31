# Interface guide

A web page over the ActuCheck engine. It runs the checks, shows the reports, and has screens for approving corrections, mapping unfamiliar columns and reviewing draft summaries. Recorded under [D49 and D50](DECISION_LOG.md).

**Live demo:** https://actucheck.streamlit.app/ — nothing to install. It uses the synthetic sample files. Please do not upload real data there.

## The hosted demo and the local copy

| | Hosted demo | On your own computer |
| --- | --- | --- |
| Set-up | None | Python 3.13 and the two commands below |
| Who can reach it | Anyone with the link | Only you |
| Files you submit | Sent to the hosting service and discarded when the app restarts | Stay on your computer under `runs/ui` |
| AI demo panel | Off unless a key is added in the app's Secrets | On when a key is in your `.env` file |
| First load | May take a minute if the app has been asleep | Immediate |

The hosted copy is deployed from the `main` branch with `ui/app.py` as the main file and the packages in `ui/requirements.txt`. It updates itself shortly after each push.

## Start it locally

From the repository root, with the virtual environment active:

```bash
pip install -e ".[test,ui]"
streamlit run ui/app.py --server.address localhost
```

Open http://localhost:8501. Stop it with Ctrl+C in the terminal.

## Use it

1. In the sidebar choose **Sample case** to run a synthetic fixture, or **Upload** to supply Policies, Claims and Controls workbooks with their worksheet names, a portfolio label and a month in `YYYY-MM` form.
2. Select **Run**.

Rarely needed settings sit under **Advanced options** in the sidebar: the portfolio and month of a sample case, the **Reconcile totals and counts** switch (off means validation and claim linkage only), and signed reviewer documents (expected inventory, approved corrections, release approval) whose formats are in the [CLI guide](CLI_GUIDE.md#phase-3-optional-documents).

New here? Select **Take the two-minute guided tour** on the start screen. It runs the clean sample, then the sample with one wrong amount, and takes you to the correction screen with that cell selected. It types nothing and approves nothing for you.

The page shows the exit code and its meaning, finding counts, the dataset status and version, how long the run took, and these tabs:

- **Overview**: a chart and table of each total against finance's control figure, then a closer look at any finding: its source row with the cell highlighted, and buttons to **Fix this cell**, **Resolve this duplicate** or **Explain this finding**. The chart is drawn from the published cents; the table beside it shows the exact figures. A total the run could not establish has no bar and is labelled as such.
- **Findings**, **Claim links**, **Reconciliation**, **Audit trail**, **Run details** and **Downloads**: the published reports as they are.
- **History**: every run of this session, with **Show run** to go back to one and **Compare with** to put two runs' totals side by side, for example before and after a correction.

**Download one-page summary** gives a single HTML page with the result, totals, findings and approved changes, built only from the published reports. Print it to PDF from a browser if needed. An explanation appears on it only after you approved it for that same run.

The line under the title (Check, Fix, Summarise) shows where the session stands.

## What it does and does not do

- It calls the same entry point as `python -m src.actucheck` and shows the reports that command wrote. It calculates nothing itself. `tests/test_ui_service.py` compares both paths cell by cell.
- Submitted files are saved unchanged under `runs/ui/<timestamp>-<id>/inputs`, and reports under `output` beside them. `runs/` is excluded from Git. Each run gets a new folder; nothing is overwritten. On the hosted demo this storage is temporary and is cleared when the app restarts.
- Started as shown above it is reachable only from this computer, and it sends no usage statistics. It makes no network or model call unless you use the optional AI demo described below. The audited Phase 5 provider adapter is not reachable from it.
- Table cells are shown as inert text. Downloads are the published files, byte for byte.
- Exit codes keep their command-line meaning: 0 clean, 1 review findings, 2 blocked, 3 could not complete.
- The page does not authenticate reviewers. Identity is recorded as typed, exactly as on the command line.

## Approve corrections

Use this after a run, when independent evidence shows a source cell is wrong.

1. Run a case, then open **Approve corrections**.
2. Choose the workbook, Excel row and field. The page shows the original value from that run's evidence.
3. Enter the replacement, say whether it is a number or text, and give a rationale and an evidence reference. Select **Add to batch**. Repeat for other cells.
4. Enter your reviewer identity, tick the confirmation and select **Approve and rerun**.

The page writes the correction file described in the [CLI guide](CLI_GUIDE.md#phase-3-approved-correction) and reruns the same submitted files with it. The command checks the file against the source hash, row and original value and rejects anything stale or incomplete. Original workbooks are never edited. Before and after values appear under **Audit trail**, and the correction file is under **Downloads**. A correction does not release the dataset and cannot force a reconciliation to match.

**Duplicates.** When the same record appears more than once, the screen shows the copies side by side under **Duplicate rows**. Choose the **Row to keep**, give a reason and an evidence reference, and select **Add duplicate decision to batch**. No row is preselected. Every copy stays in the audit trail.

**Fix this cell** on the Results view opens this screen with the workbook, row and field already selected. It never suggests a replacement value.

Nothing is filled in for you: reviewer, rationale and evidence reference start empty. Exclusions are not built in the page; prepare that file as the CLI guide describes and upload it under Advanced options.

## Column mapping

Use this for a workbook whose headers differ from the canonical ones.

1. Open **Column mapping**. Choose an offline demonstration layout, or upload a workbook and give its role and worksheet. Select **Read headers**.
2. Supply a suggestion. For a demonstration layout, select **Use the demonstration test double**; that is hand-written test material, not model output. Otherwise download the mapping request and upload a response file written for exactly that request.
3. Each column has its own card. Columns the suggestion could not settle are listed first under **Needs your decision** and start blank. Clear suggestions are grouped below; check them and change any that are wrong. Every column needs a reason: write one per column, or type one shared reason for the clear suggestions you keep. Choose `(leave unmapped)` for a column that maps to nothing. Every canonical field must be chosen exactly once.
4. Enter your reviewer identity, an overall rationale and an evidence reference, pick **approve** or **reject**, and select **Record decision**.

The page runs the existing `mapping-request`, `mapping-draft` and `mapping-review` commands from the [AI workflow guide](AI_WORKFLOW_GUIDE.md). It runs no model and has no access to one. After an approval, the sidebar offers the reviewed workbook with its approved mapping for the next run. Approving a mapping changes no values and releases no dataset.

## Explanation review

For a plain-language explanation of one run. The explanation is only a draft until a reviewer reads it and the review command accepts the decision.

1. Run a case with reconciliation on, then open **Explanation review** and select **Read the facts of this run**. The page lists every deterministic fact an explanation may cite. Money is shown in integer cents.
2. Supply a draft. **Use the demonstration test double** registers fixed hand-written text made for the golden sample; it is not model output, and on another run the checks may flag it. Otherwise download the explanation request and upload a response file written for exactly that request.
3. Read the draft text. The table beside it shows each structured claim next to the deterministic value. Any flag from the checks is listed and is never edited or waived in the page.
4. Tick both confirmations (full text read, facts checked), enter your reviewer identity, a rationale and an evidence reference, pick **approve** or **reject**, and select **Record decision**.

The page runs the existing `explanation-request`, `explanation-draft` and `explanation-review` commands. The review command refuses an approval when either confirmation is missing, when the reviewer is blank, when any check flagged the draft, or when the run's reports changed after the draft was made. A flagged draft can only be rejected. The checks catch recognisable problems in the structured claims and some figures in the text; they do not verify the wording. Approving an explanation changes no values and is not a dataset release approval. A new run or a corrected rerun starts a new review, because a draft is bound to one run's reports.

This screen reviews drafts made in this session from a local run. The thirteen retained Phase 5 responses awaiting review are bound to evidence under `runs/` and are not loaded here.

## Optional AI demo (free-tier model)

Recorded under [D50](DECISION_LOG.md). Off until you add a key. It is separate from the audited Phase 5 provider code and its budget ledger, and its drafts are demonstration output, not evaluation evidence.

**Set it up once**

1. Get a free key from one provider: Groq at https://console.groq.com/keys, or Google AI Studio at https://aistudio.google.com/apikey.
2. In the project folder, copy `.env.example` to `.env` and paste the key after `GROQ_API_KEY=` or `GEMINI_API_KEY=`. Git ignores `.env`. Do not paste a key into a chat or into the page.
3. Restart the page.

**Use it**

1. In **Column mapping** or **Explanation review**, reach step 2 and open **Ask an AI model for a draft (optional demo)**.
2. Pick the provider, select **List models** and choose a model.
3. Read **Exactly what will be sent**, tick the confirmation, and select **Send**.
4. The reply appears as a draft labelled `demo_groq` or `demo_gemini`. Review it like any other draft.

In Explanation review, **What the AI draft should cover** chooses between the whole run and one finding. For one finding, only that finding's facts and the run's identifying facts are sent. **Explain this finding** on the Results view opens the screen with that finding chosen; it sends nothing by itself.

**Guardrails**

- Only the text shown is sent: column headers and field names for a mapping, calculated facts for an explanation. No workbook file, file path or cell data row is sent.
- One request every 10 seconds, 10 an hour and 30 a day, kept in `runs/demo-ai/rate_limit.json` so restarting does not reset it. When a limit is reached the page says when to come back. Failed attempts count. Nothing retries automatically, including when the provider answers "too many requests".
- **List models** has the same limits, counted separately in `runs/demo-ai/rate_limit_model_list.json`, so looking up the list does not delay the send that follows.
- Only the two fixed provider addresses can be contacted, over HTTPS, with no redirects, a 30-second timeout and size caps on what is sent and received.
- The key is read from the environment or `.env`, sent only in the request header, and never displayed, logged or saved. `runs/demo-ai/calls.jsonl` records the time, provider, model, sizes, fingerprints and outcome of each attempt.
- A reply is parsed as data and never executed. The page fills in the request identity and exact header text from the request, so a reply cannot attach itself to a different request. The model's judgments are passed through unchanged, and the raw reply is kept beside the draft.
- Malformed, unclear or factually wrong drafts are flagged by the existing checks and cannot be approved. A person still makes every decision.

**Limits to be aware of**

- Free services may keep what they receive. Use synthetic data only; the page asks you to confirm this each time.
- The request limits protect one local user. The page has no sign-in. If a key is added to the hosted demo, every visitor shares the same daily allowance, and the counter starts again whenever the app restarts.
- The automated tests use stand-in replies and never reach a provider.
- A live model does not reliably produce a summary that passes the checks. In ten trial summaries on the synthetic samples, about half were flagged for stating a figure or status word without citing it, and a flagged draft can only be rejected. For a dependable demonstration use the test double; a flagged live draft shows the checks working.

## Engine timing

`python scripts/benchmark_engine.py --repeats 5 --output runs/benchmark/engine_timing.md` times the engine on every sample case and writes a table. It measures the tool only. The manual-time column is left empty: fill it in from a timed manual check of the same files before quoting any time saved.

## Test it yourself

1. Start the page and run the `golden` sample: all checks pass.
2. Run `development/B04`: blocked. In **Approve corrections** pick Claims, Excel row 4, `paid_loss_to_date`, replace 350 with 250, add a reason, evidence and your name, and approve: the run passes.
3. In **Column mapping** pick layout S02, read the headers, use the test double, choose a field for the two blank columns, type one shared reason for the clear suggestions, and approve. Then run with the reviewed workbook ticked in the sidebar.
4. In **Explanation review**, after a `golden` run, read the facts, use the test double, tick both confirmations and approve.
5. Run `development/B02`: blocked by a duplicate claim. In **Approve corrections** choose the row to keep, add a reason and evidence, and approve: the run passes. Open **History** to compare before and after.
6. With a key in `.env`, repeat steps 3 and 4 using the AI demo panel instead of the test double.
