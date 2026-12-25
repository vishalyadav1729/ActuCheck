"""Inject an export failure into a real CLI invocation for recovery verification."""

import os
import sys
from pathlib import Path

from src.actucheck.cli import main


replace = os.replace


def fail_publication(source, destination):
    if Path(destination).name == "Reconciliation_Report.xlsx":
        raise OSError("Injected publication failure for verification.")
    return replace(source, destination)


if __name__ == "__main__":
    os.replace = fail_publication
    raise SystemExit(main(sys.argv[1:]))
