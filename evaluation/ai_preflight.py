"""Separate local workbook preservation checks from the network execution context."""

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from src.actucheck.ai_contracts import digest


def verify_preservation(root, baseline, *, local_receipt=None):
    """Unreadable workbooks/local deterministic artifacts may use a fresh receipt.

    Request JSON, ledgers, authorizations and schemas are always read directly.
    Old deterministic/run artifacts never feed the SDK directly. A readable hash
    mismatch is never replaced with receipt evidence.
    """
    root = Path(root)
    reused = []
    if local_receipt is not None:
        checked = datetime.fromisoformat(local_receipt["checked_at"])
        age = (datetime.now(timezone.utc) - checked).total_seconds()
        if (checked.tzinfo is None or not 0 <= age <= 300 or
                local_receipt.get("full_local_preservation_verified") is not True or
                local_receipt.get("preservation_baseline_sha256") != digest(baseline) or
                local_receipt.get("protected_file_sha256") != baseline["protected_files"]):
            raise ValueError("Local preservation receipt is stale, incomplete or bound to different evidence.")
    for name, expected in baseline["protected_files"].items():
        path = root / name
        try:
            actual = sha256(path.read_bytes()).hexdigest()
        except PermissionError:
            historical_audit = path.parent.name == "run" and path.parent.parent.name == "deterministic"
            if local_receipt is None or not (path.suffix.lower() == ".xlsx" or historical_audit):
                raise
            reused.append(name)
            continue
        if actual != expected:
            raise ValueError("Protected evidence changed; never bypass a hash mismatch.")
    return reused
