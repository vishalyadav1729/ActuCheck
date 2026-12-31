# ActuCheck

AI-assisted insurance data validation, reconciliation and audit engine with independent software verification, automated quality controls and human oversight.

**Live demo: [actucheck.streamlit.app](https://actucheck.streamlit.app/)** (synthetic sample data only; please do not upload real data)

## Business problem

Personal auto policy, claims and finance teams often work from separate Excel extracts. A repeated row, mismatched reporting period or omitted claim can change a total that appears plausible. Manual checks take time and can be difficult for a second reviewer to reproduce. ActuCheck aims to make those checks repeatable and show how each exception, correction and reconciliation result was produced.

```mermaid
flowchart LR
    P[Policies file] --> M{{Month-end totals}}
    C[Claims file] --> M
    F[Finance control totals] --> M
    E1([Claim pasted twice]) -.-> C
    E2([350 typed for 250]) -.-> C
    E3([Row dated in the wrong month]) -.-> P
    M --> Q[/"Looks plausible. Is it right?"/]
    Q --> H[Slow manual checks nobody can reproduce]
```

## Objectives

- Automate routine workbook validation, preparation and cross-file reconciliation.
- Detect missing, inconsistent, duplicate and logically invalid records while allowing legitimate insurance exceptions to be reviewed.
- Preserve source workbooks and record the evidence behind every approved correction.
- Recalculate and reconcile financial totals using deterministic Python, then verify the implementation independently.
- Use AI to assist with interpretation, documentation and reporting. Consequential decisions remain with a human reviewer.

## What ActuCheck does

1. **Reads the three files safely.** Values only. Formulas, macros and links are never run, and the original files are never edited.
2. **Checks every row.** Missing amounts, bad dates, duplicates and unknown identifiers are each reported with the exact file, sheet, row and column.
3. **Links every claim to its policy.** A claim must fall inside a real policy's coverage dates. Claims that match nothing, or match more than one policy, are flagged.
4. **Reconciles to the cent.** Premium, paid losses, reserves, incurred losses and record counts are compared with finance's control totals. Either they match exactly or the difference is shown.
5. **Lets a person fix things, on the record.** A correction needs a named reviewer, a reason and a source. It is applied to a copy, and the before and after values go into an audit trail.
6. **Uses AI for the two jobs it is good at.** It suggests what unfamiliar column headers mean, and it drafts a plain-language summary of a run. Both are only drafts until a person approves them.

```mermaid
flowchart TD
    A[Three spreadsheets] --> B[Read safely: values only, originals untouched]
    B --> K{Column headers recognised?}
    K -- No --> AI1[AI suggests what each column means]
    AI1 --> R1[Person confirms every column]
    R1 --> C
    K -- Yes --> C[Check every row]
    C --> D[Link each claim to its policy]
    D --> E[Reconcile totals to the cent]
    E --> G{Anything wrong?}
    G -- Yes --> H[Finding with the exact cell]
    H --> I[Person approves a correction: who, why, source]
    I --> C
    G -- No --> J[Reports and audit trail]
    J --> AI2[AI drafts a plain-language summary]
    AI2 --> V[Every stated fact checked against the results]
    V --> R2[Person reads and approves or rejects]
```

The two AI steps sit at the edges. Everything between them is ordinary, repeatable code.

## See it in two minutes

The quickest way is the [live demo](https://actucheck.streamlit.app/), which needs no install. To run it on your own computer:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[test,ui]"
streamlit run ui/app.py --server.address localhost
```

On Windows PowerShell, activate with `.venv\Scripts\Activate.ps1` instead. Python 3.13 is required.

Open http://localhost:8501. The fastest start is **Take the two-minute guided tour** on the first screen: it runs a clean month, then a month with one wrong number, and takes you to the fix. Or step through it yourself:

1. Leave the sample case on `golden` and select **Run**. Everything passes: premium CAD 450.00, paid CAD 550.00, reserves CAD 300.00, incurred CAD 850.00, zero variance.
2. Switch the sample case to `development/B04` and run again. One claim amount is wrong, so the run is blocked. The chart shows which totals are off, and the finding shows the source row with the cell highlighted.
3. Open **Approve corrections**, change that amount from 350 to 250 with a reason and your name, and approve. The run passes, and the audit trail shows the change.
4. Open **Column mapping** and pick a demonstration layout to see how headers the tool has never seen get mapped and approved.
5. Open **Explanation review** to see a draft summary checked fact by fact against the calculated results.
6. Run `development/B02` to see a duplicated claim, choose which copy counts, then compare before and after under **History** and download the one-page summary.

Hover over the **?** beside any control to see what it means. The [interface guide](docs/UI_GUIDE.md) has the full walkthrough.

## How I approached it, and why

**The numbers are plain code, not AI.**
Every check and every total is ordinary Python working in whole cents. The same input always gives the same answer, and anyone can rerun it. A language model can sound right while being wrong, and that is not acceptable for a financial total.

**AI suggests. A person decides.**
A model is useful for reading messy column headers and for writing a readable summary. So that is all it does. Its output arrives as a draft, passes strict format checks, and waits for a named reviewer. An unclear suggestion starts blank, so the reviewer has to make the call.

**Every claim in a summary is checked against the results.**
A draft summary must list each fact it states. The tool compares each one with the calculated value. If the draft says CAD 540.00 where the result is CAD 450.00, it is flagged and cannot be approved.

**Nothing is fixed quietly.**
A missing amount stays a finding. The tool never fills a gap or adds a balancing figure to make totals agree. Every correction carries who, why, when and from what source.

**The original files are evidence.**
Inputs are copied byte for byte and fingerprinted. Corrections go to a derived copy. You can always show what was received and what was changed.

**I tested the software separately from the data.**
Checking the data is the product. Checking the product is a separate job. The expected answers for the reference cases were worked out independently, and the test suite also plants deliberate bugs to confirm the tests catch them.

**The interface adds no logic.**
The web page calls the same engine as the command line and shows the reports it wrote. Tests confirm both give identical results, so the page cannot show a number the engine did not produce.

## The optional AI demo, and its guardrails

By default nothing leaves your computer. If you want to see a real model at work, the review screens have an optional panel that asks a free-tier model (Groq or Google Gemini) for a draft.

To turn it on, copy `.env.example` to `.env` and add your own key. Keys are never typed into the page.

| Guardrail | What it means |
| --- | --- |
| Synthetic data only | The panel is for the sample data. You confirm this before each send. |
| You see what is sent | The exact text is shown first. For mappings it is the column headers; for summaries it is the calculated facts. No file is uploaded. |
| Request limits | At most one request every 10 seconds, 10 an hour and 30 a day. When a limit is reached, the page says when to come back. Failed attempts count, and nothing retries by itself. |
| Fixed destinations | Only two provider addresses can be contacted. No address can be typed in. |
| Key safety | The key is read from a local file Git ignores. It is never shown, logged or saved. |
| Replies are data | A reply is never run as code. It must pass the same checks, and a person still approves or rejects it. |

This is a demonstration set-up. Free services may keep what they receive, which is why only synthetic data is used. For real company data the same design points at a model hosted inside the company, with its own access controls and logging.

## What you get from a run

| File | What it holds |
| --- | --- |
| `Exception_Report.xlsx` | Every finding, and which policy each claim matched. |
| `Reconciliation_Report.xlsx` | Totals and counts beside the control figures, with any differences. |
| `Audit_Trail.xlsx` | Every approved change, with before and after values. |
| `Cleaned_Policies.xlsx`, `Cleaned_Claims.xlsx` | The checked data, each row traced back to its source. |
| `evidence.json`, `run_receipt.json` | Full cell-level evidence and fingerprints of every output. |

A run ends in one of four ways: **clean** (code 0), **needs review** (1), **blocked** (2) or **could not run** (3).

## Prefer the command line?

```bash
actucheck \
  --policies tests/fixtures/golden/Policies.xlsx \
  --claims   tests/fixtures/golden/Claims.xlsx \
  --controls tests/fixtures/golden/Controls.xlsx \
  --portfolio DEMO_AUTO --month 2025-01 \
  --reconcile --output-dir runs/golden-demo
```

The [CLI guide](docs/CLI_GUIDE.md) covers corrections, duplicate handling and release approval.

## Run the tests

```bash
python -m pytest -q
```

This takes a few minutes. Some tests check evidence files that are kept only on the original development machine, and some need an optional package. Those are reported as skipped, which means not run, not passed.

## Scope and limits

- All data is synthetic. No real customer data has been used.
- It covers one portfolio, one calendar month and Canadian dollars.
- Checked data stays marked `provisional` until a reviewer signs a release approval.
- The request limits in the AI demo protect one local user. A shared deployment would need sign-in and per-user limits.

## Where things live

```text
src/actucheck/   The engine: intake, checks, claim linking, reconciliation, approvals, reports
ui/              The web page, and the optional AI demo client
tests/           Test suite and synthetic sample files
evaluation/      Independent evaluation of the engine and of AI output
docs/            Specification, guides and the full decision history
```

## Learn more

- [Interface guide](docs/UI_GUIDE.md): using the web page step by step.
- [CLI guide](docs/CLI_GUIDE.md): commands and reviewer files.
- [Data dictionary](docs/DATA_DICTIONARY.md): every field and rule.
- [Project specification](docs/PROJECT_SPECIFICATION.md): requirements and design.
- [Validation plan](docs/VALIDATION_PLAN.md): how the software itself was verified.
- [Decision log](docs/DECISION_LOG.md), [roadmap](docs/ROADMAP.md) and [status history](docs/STATUS_HISTORY.md): how the project got here, step by step.
- [Development instructions](AGENTS.md): the rules for anyone, human or AI, changing this code.
