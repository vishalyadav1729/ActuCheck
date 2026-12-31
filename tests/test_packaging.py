"""Packaging metadata stays consistent with the declared requirement pins."""

from pathlib import Path
import tomllib

from src.actucheck import ai_cli, cli

ROOT = Path(__file__).resolve().parents[1]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]


def pins(path):
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    return {line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")}


def test_pyproject_pins_match_requirements_file():
    declared = set(PROJECT["dependencies"]) | set(PROJECT["optional-dependencies"]["test"])
    assert declared == pins("requirements.txt")


def test_interface_pin_matches_requirements_file():
    assert set(PROJECT["optional-dependencies"]["ui"]) == pins("requirements-ui.txt")


def test_provider_sdk_is_not_installable_through_package_metadata():
    declared = set(PROJECT["dependencies"])
    for group in PROJECT["optional-dependencies"].values():
        declared |= set(group)
    names = {pin.split("==")[0].lower() for pin in declared}
    optional = {pin.split("==")[0].lower() for pin in pins("requirements-ai.txt")}
    assert optional and not names & optional


def test_console_commands_use_existing_entry_points():
    scripts = PROJECT["scripts"]
    assert scripts == {"actucheck": "src.actucheck.cli:main", "actucheck-ai": "src.actucheck.ai_cli:main"}
    assert callable(cli.main) and callable(ai_cli.main)
