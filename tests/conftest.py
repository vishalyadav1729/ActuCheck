"""Shared test configuration.

Retained Phase 5 evidence lives under runs/, which is excluded from Git, and the
provider SDK is an optional, separately authorized dependency. On a checkout that
has neither, tests needing them are reported as skipped with a stated reason
instead of failing. A skip means the check was not run; it is never a pass.

When the retained evidence is present, a missing file inside runs/ is a real failure
and is not skipped.
"""

from pathlib import Path

import pytest

RUNS = Path(__file__).resolve().parents[1] / "runs"
# Marker for retained Phase 5 evidence. Ordinary local run output under runs/ does not count.
RETAINED = RUNS / "phase5-shared-budget"
OPTIONAL_MODULES = {"openai", "tiktoken"}


def _skip_if_local_only(error):
    if isinstance(error, ModuleNotFoundError):
        if error.name in OPTIONAL_MODULES:
            pytest.skip(f"Optional provider dependency '{error.name}' is not installed.")
        return
    if isinstance(error, FileNotFoundError) and error.filename and not RETAINED.exists():
        try:
            Path(error.filename).resolve().relative_to(RUNS)
        except ValueError:
            return
        pytest.skip("Retained Phase 5 evidence under runs/ is local-only and absent from this checkout.")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item):
    try:
        return (yield)
    except (FileNotFoundError, ModuleNotFoundError) as error:
        _skip_if_local_only(error)
        raise


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    try:
        return (yield)
    except (FileNotFoundError, ModuleNotFoundError) as error:
        _skip_if_local_only(error)
        raise


@pytest.fixture(autouse=True)
def no_demo_network(monkeypatch, tmp_path):
    """No test may reach a model provider, read a real key or touch the real demo rate-limit record."""
    try:
        from ui import demo_ai
    except ImportError:
        return
    def refuse(*args, **kwargs):
        raise AssertionError("A test tried to reach a model provider.")
    monkeypatch.setattr(demo_ai, "send", refuse)
    monkeypatch.setattr(demo_ai, "STATE", tmp_path / "demo-ai-state")
    monkeypatch.setattr(demo_ai, "ENV_FILE", tmp_path / "absent.env")
    for config in demo_ai.PROVIDERS.values():
        monkeypatch.delenv(config["key"], raising=False)
        monkeypatch.delenv(config["model"], raising=False)
