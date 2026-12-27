"""Offline permission-boundary verification, without sockets or API clients."""

from datetime import datetime, timezone, timedelta
from hashlib import sha256
from pathlib import Path

import pytest

from evaluation.ai_preflight import verify_preservation
from src.actucheck.ai_contracts import digest


def fixture(tmp_path):
    (tmp_path / "audit.xlsx").write_bytes(b"offline workbook evidence")
    (tmp_path / "outbound.json").write_bytes(b"{}")
    baseline = {"protected_files": {name: sha256((tmp_path / name).read_bytes()).hexdigest() for name in ("audit.xlsx", "outbound.json")}}
    receipt = {"checked_at": datetime.now(timezone.utc).isoformat(), "full_local_preservation_verified": True,
               "preservation_baseline_sha256": digest(baseline), "protected_file_sha256": baseline["protected_files"]}
    return baseline, receipt


def test_recent_complete_local_receipt_covers_only_inaccessible_workbook(tmp_path, monkeypatch):
    baseline, receipt = fixture(tmp_path)
    assert verify_preservation(tmp_path, baseline) == []
    original = Path.read_bytes
    def read(path):
        if path.suffix == ".xlsx": raise PermissionError("Simulated network-context workbook denial")
        return original(path)
    monkeypatch.setattr(Path, "read_bytes", read)
    assert verify_preservation(tmp_path, baseline, local_receipt=receipt) == ["audit.xlsx"]
    with pytest.raises(PermissionError): verify_preservation(tmp_path, baseline)


def test_locally_verified_deterministic_audit_can_stay_outside_network_process(tmp_path, monkeypatch):
    baseline, receipt = fixture(tmp_path)
    audit = tmp_path / "deterministic/run/evidence.json"
    audit.parent.mkdir(parents=True)
    audit.write_bytes(b'{"classification":"local historical audit"}')
    baseline["protected_files"]["deterministic/run/evidence.json"] = sha256(audit.read_bytes()).hexdigest()
    receipt["preservation_baseline_sha256"] = digest(baseline)
    original = Path.read_bytes
    def read(path):
        if path == audit: raise PermissionError("Simulated historical audit access denial")
        return original(path)
    monkeypatch.setattr(Path, "read_bytes", read)
    assert verify_preservation(tmp_path, baseline, local_receipt=receipt) == ["deterministic/run/evidence.json"]


@pytest.mark.parametrize("defect", ["stale", "wrong_baseline", "json_denied", "hash_mismatch"])
def test_receipt_never_excuses_changed_or_unverified_request_evidence(tmp_path, monkeypatch, defect):
    baseline, receipt = fixture(tmp_path)
    if defect == "stale": receipt["checked_at"] = (datetime.now(timezone.utc)-timedelta(minutes=6)).isoformat()
    elif defect == "wrong_baseline": receipt["preservation_baseline_sha256"] = "wrong"
    elif defect == "json_denied":
        original = Path.read_bytes
        def read(path):
            if path.suffix == ".json": raise PermissionError("Simulated JSON denial")
            return original(path)
        monkeypatch.setattr(Path, "read_bytes", read)
    else: (tmp_path / "audit.xlsx").write_bytes(b"changed workbook")
    with pytest.raises((ValueError, PermissionError)):
        verify_preservation(tmp_path, baseline, local_receipt=receipt)
