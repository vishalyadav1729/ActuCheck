"""Drive the Streamlit page in-process: what a reviewer sees and can and cannot do."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit", reason="Optional interface dependency is not installed.")
from streamlit.testing.v1 import AppTest

from ui import service

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def page(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "RUNS", tmp_path)
    app = AppTest.from_file(str(ROOT / "ui/app.py"), default_timeout=120).run()
    assert not app.exception
    return app


def widget(items, label):
    return next(item for item in items if item.label == label)


def run_sample(app, case):
    widget(app.sidebar.selectbox, "Sample case").select(case).run()
    widget(app.sidebar.button, "Run").click().run()
    assert not app.exception
    return app


def texts(app, kind):
    return [item.value for item in getattr(app, kind)]


def test_golden_run_shows_clean_provisional_result(page):
    app = run_sample(page, "golden")
    assert any("Exit code 0: clean" in text for text in texts(app, "success"))
    assert any("provisional" in item.value for item in app.markdown)
    assert [metric.value for metric in app.metric] == ["0", "0", "0"]


def test_blocked_run_is_shown_as_blocked(page):
    app = run_sample(page, "development/B02")
    assert any("Exit code 2: blocked" in text for text in texts(app, "error"))
    # The page shows the count published in this run's exception report, not its own tally.
    published = service.finding_counts(app.session_state["result"])
    assert app.metric[0].value == str(published["blocking"]) and published["blocking"] >= 2


def test_corrections_need_a_run_first(page):
    page.radio(key="view").set_value("Approve corrections").run()
    assert any("Run a case first" in text for text in texts(page, "info"))


def add_b04_change(app):
    app.radio(key="view").set_value("Approve corrections").run()
    widget(app.selectbox, "Workbook").select("Claims").run()
    widget(app.selectbox, "Excel row").select_index(2).run()  # Excel row 4, claim C003
    widget(app.selectbox, "Field").select("paid_loss_to_date").run()
    assert "350" in [code.value for code in app.code]
    widget(app.text_input, "Replacement value").set_value("250")
    widget(app.text_area, "Rationale").set_value("Synthetic interface test rationale.")
    widget(app.text_input, "Independent source evidence reference").set_value("Test only; no owner approval.")
    app.run()
    widget(app.button, "Add to batch").click().run()
    assert not app.exception
    return app


def test_correction_requires_reviewer_identity_and_confirmation(page):
    app = add_b04_change(run_sample(page, "development/B04"))
    approve = widget(app.button, "Approve and rerun")
    assert approve.disabled
    assert widget(app.text_input, "Reviewer identity").value == ""
    assert app.checkbox[-1].value is False
    widget(app.text_input, "Reviewer identity").set_value("Synthetic interface test reviewer").run()
    assert widget(app.button, "Approve and rerun").disabled  # still unconfirmed
    app.checkbox[-1].check().run()
    assert not widget(app.button, "Approve and rerun").disabled


def test_approved_correction_reruns_to_matched_provisional_result(page):
    app = add_b04_change(run_sample(page, "development/B04"))
    widget(app.text_input, "Reviewer identity").set_value("Synthetic interface test reviewer").run()
    app.checkbox[-1].check().run()
    widget(app.button, "Approve and rerun").click().run()
    assert not app.exception
    assert app.radio(key="view").value == "Results"
    assert any("Exit code 0: clean" in text for text in texts(app, "success"))
    assert any("provisional" in item.value for item in app.markdown)


def start_s02(app):
    app.radio(key="view").set_value("Column mapping").run()
    widget(app.selectbox, "Demonstration layout").select("S02").run()
    widget(app.button, "Read headers").click().run()
    widget(app.button, "Use the demonstration test double").click().run()
    assert not app.exception
    return app


def decide(app, decision):
    widget(app.text_input, "Reviewer identity").set_value("Synthetic interface test reviewer")
    widget(app.text_area, "Overall rationale").set_value("Synthetic interface test.")
    widget(app.text_input, "Independent source evidence reference").set_value("Test only; no owner approval.")
    widget(app.radio, "Decision").set_value(decision).run()
    widget(app.button, "Record decision").click().run()
    assert not app.exception
    return app


def test_mapping_draft_is_labelled_as_offline_and_awaits_review(page):
    app = start_s02(page)
    assert any("Draft awaiting human review" in text for text in texts(app, "warning"))
    assert any("offline_test_double" in item.value for item in app.caption)
    assert widget(app.radio, "Decision").value is None
    assert widget(app.button, "Record decision").disabled
    assert app.session_state["approved"] == {}


def test_mapping_cannot_be_approved_with_unresolved_columns(page):
    app = decide(start_s02(page), "approve")
    errors = texts(app, "error")
    assert any("Not recorded" in text and "9" in text and "10" in text for text in errors)
    assert app.session_state["approved"] == {}
    assert app.session_state["mapping"]["decision"] is None


def test_mapping_rejection_is_recorded_without_a_mapping(page):
    app = decide(start_s02(page), "reject")
    assert any("Rejection recorded" in text for text in texts(app, "info"))
    assert app.session_state["approved"] == {}
    assert app.session_state["mapping"]["decision"]["approved_mapping"] is None


def start_explanation(app):
    app.radio(key="view").set_value("Explanation review").run()
    widget(app.button, "Read the facts of this run").click().run()
    widget(app.button, "Use the demonstration test double").click().run()
    assert not app.exception
    return app


def decide_explanation(app, decision):
    widget(app.text_input, "Reviewer identity").set_value("Synthetic interface test reviewer")
    widget(app.text_area, "Rationale").set_value("Synthetic interface test.")
    widget(app.text_input, "Evidence reference").set_value("Test only; no owner approval.")
    widget(app.radio, "Decision").set_value(decision).run()
    widget(app.button, "Record decision").click().run()
    assert not app.exception
    return app


def test_explanation_needs_a_reconciled_run(page):
    page.radio(key="view").set_value("Explanation review").run()
    assert any("Run a case first" in text for text in texts(page, "info"))
    widget(page.sidebar.toggle, "Reconcile totals and counts").set_value(False).run()
    app = run_sample(page, "golden")
    app.radio(key="view").set_value("Explanation review").run()
    assert any("reconciliation on" in text for text in texts(app, "info"))


def test_explanation_draft_is_labelled_offline_with_nothing_prefilled(page):
    app = start_explanation(run_sample(page, "golden"))
    assert any("Draft awaiting human review" in text for text in texts(app, "warning"))
    assert any("offline_test_double" in item.value for item in app.caption)
    assert any("CAD 450.00" in code.value for code in app.code)
    assert [box.value for box in app.checkbox if "draft" in box.label or "fact" in box.label] == [False, False]
    assert widget(app.text_input, "Reviewer identity").value == ""
    assert widget(app.radio, "Decision").value is None
    assert widget(app.button, "Record decision").disabled


def test_explanation_approval_without_confirmations_is_refused_by_the_command(page):
    app = decide_explanation(start_explanation(run_sample(page, "golden")), "approve")
    assert any("did not accept" in text and "full-text human review" in text for text in texts(app, "error"))
    assert app.session_state["explanation"]["decision"]["decision_file"] is None


def test_explanation_approval_is_recorded_and_releases_nothing(page):
    app = start_explanation(run_sample(page, "golden"))
    for box in app.checkbox:
        if "draft" in box.label or "fact" in box.label:
            box.check()
    app = decide_explanation(app, "approve")
    assert any("not a dataset release approval" in text for text in texts(app, "success"))
    outcome = app.session_state["explanation"]["decision"]
    assert outcome["status"] == "human_approved_draft" and outcome["outcome"]["dataset_release_approval"] is False


def test_explanation_rejection_is_recorded(page):
    app = decide_explanation(start_explanation(run_sample(page, "golden")), "reject")
    assert any("Rejection recorded" in text for text in texts(app, "info"))
    assert app.session_state["explanation"]["decision"]["status"] == "rejected"


def test_explanation_session_is_dropped_when_another_run_replaces_it(page):
    app = start_explanation(run_sample(page, "golden"))
    app = run_sample(app, "development/B04")
    app.radio(key="view").set_value("Explanation review").run()
    assert "explanation" not in app.session_state
    assert not any("Draft awaiting human review" in text for text in texts(app, "warning"))


def test_model_demo_is_unavailable_without_a_local_key_and_has_no_key_field(page):
    app = start_s02(page)
    assert any("No key found" in text and "GROQ_API_KEY" in text for text in texts(app, "info"))
    assert not any("Send to" in button.label for button in app.button)
    assert not any("key" in item.label.lower() for item in app.text_input)


def test_model_demo_needs_consent_and_its_reply_is_only_a_labelled_draft(page, monkeypatch):
    import json
    from ui import demo_ai
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")
    calls = []
    def send(method, url, headers, body=None):
        calls.append(url)
        return 200, json.dumps({"choices": [{"message": {"content": "not the requested format"}}]}).encode()
    monkeypatch.setattr(demo_ai, "send", send)
    app = start_s02(page)
    widget(app.text_input, "Model").set_value("some-model").run()
    send_button = widget(app.button, "Send to Groq")
    assert send_button.disabled and calls == []
    next(box for box in app.checkbox if "synthetic" in box.label).check().run()
    widget(app.button, "Send to Groq").click().run()
    assert not app.exception and len(calls) == 1
    assert any("malformed" in text for text in texts(app, "error"))
    assert any("demo_groq" in item.value and "demo_free_tier_live_call" in item.value for item in app.caption)
    assert app.session_state["approved"] == {}
    assert widget(app.radio, "Decision").options == ["reject"]


def test_guided_tour_runs_the_samples_and_leaves_the_approval_to_the_person(page):
    widget(page.button, "Take the two-minute guided tour").click().run()
    widget(page.button, "Run the clean sample").click().run()
    assert any("Exit code 0: clean" in text for text in texts(page, "success"))
    widget(page.button, "Run the sample with an error").click().run()
    assert any("Exit code 2: blocked" in text for text in texts(page, "error"))
    widget(page.button, "Take me to the fix").click().run()
    assert not page.exception and page.radio(key="view").value == "Approve corrections"
    assert widget(page.selectbox, "Workbook").value == "Claims"
    assert widget(page.selectbox, "Field").value == "paid_loss_to_date"
    assert "350" in [code.value for code in page.code]
    # Nothing is typed or approved for the person.
    assert widget(page.text_input, "Replacement value").value == "" and page.session_state["pending"] == []


def test_fix_shortcut_from_a_finding_opens_the_cell_without_prefilling_a_value(page):
    app = run_sample(page, "development/B04")
    widget(app.selectbox, "Cell involved").select(("Claims", 4, "paid_loss_to_date")).run()
    widget(app.button, "Fix this cell").click().run()
    assert not app.exception and app.radio(key="view").value == "Approve corrections"
    assert widget(app.selectbox, "Excel row").value["row"] == 4
    assert widget(app.text_input, "Replacement value").value == ""


def test_duplicate_is_resolved_on_screen_only_after_an_explicit_choice(page):
    app = run_sample(page, "development/B02")
    app.radio(key="view").set_value("Approve corrections").run()
    keep = widget(app.radio, "Row to keep")
    assert keep.value is None and widget(app.button, "Add duplicate decision to batch").disabled
    keep.set_value(2)
    widget(app.text_input, "Why this row").set_value("Synthetic interface test.")
    widget(app.text_input, "Source evidence for the duplicate decision").set_value("Test only; no owner approval.")
    app.run()
    widget(app.button, "Add duplicate decision to batch").click().run()
    assert len(app.session_state["dispositions"]) == 1 and widget(app.button, "Approve and rerun").disabled
    widget(app.text_input, "Reviewer identity").set_value("Synthetic interface test reviewer").run()
    app.checkbox[-1].check().run()
    widget(app.button, "Approve and rerun").click().run()
    assert not app.exception and any("Exit code 0: clean" in text for text in texts(app, "success"))
    assert [run.status for run in app.session_state["history"]] == ["blocked", "clean"]


def test_history_keeps_every_run_and_offers_the_summary_download(page):
    app = run_sample(run_sample(page, "golden"), "development/B04")
    history = app.session_state["history"]
    assert [run.label for run in history] == ["golden", "development/B04"]
    assert history[0].run_dir != history[1].run_dir and all(run.seconds > 0 for run in history)
    assert widget(app.selectbox, "Compare with").value == 1
    assert any("Checked in" in item.value for item in app.caption)


def test_full_mapping_approval_through_the_column_cards(page):
    app = start_s02(page)
    assert widget(app.selectbox, "Field for column 9").value == "" and widget(app.selectbox, "Field for column 1").value == "claim_id"
    widget(app.selectbox, "Field for column 9").select("paid_loss_to_date")
    widget(app.selectbox, "Field for column 10").select("case_reserve")
    widget(app.text_input, "Reason for column 9").set_value("Synthetic test: layout note names paid.")
    widget(app.text_input, "Reason for column 10").set_value("Synthetic test: layout note names reserve.")
    app.run()
    app = decide(app, "approve")  # the shared reason is still empty
    assert any("Not recorded" in text and "Enter a reason for column 1" in text for text in texts(app, "error"))
    widget(app.text_input, "One reason for every clear suggestion you keep").set_value("Synthetic test: header matches the layout.").run()
    widget(app.button, "Record decision").click().run()
    assert not app.exception and any("Approval recorded" in text for text in texts(app, "success"))
    assert "claims" in app.session_state["approved"]


def test_explaining_one_finding_opens_explanation_review_focused_on_it(page):
    app = run_sample(page, "development/B04")
    widget(app.button, "Explain this finding").click().run()
    assert not app.exception and app.radio(key="view").value == "Explanation review"
    assert widget(app.selectbox, "What the AI draft should cover").value == "finding:0001"
    assert app.session_state["explanation"]["draft"] is None
