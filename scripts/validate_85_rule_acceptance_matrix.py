#!/usr/bin/env python3
"""CLI wrapper for the shared 85-rule acceptance matrix validator."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canonical_architecture.legal_acceptance import (
    MATRIX,
    REGISTER,
    _load,
    validate,
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--register", type=Path, default=REGISTER)
    parser.add_argument("--matrix", type=Path, default=MATRIX)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--require-complete", action="store_true")
    args = parser.parse_args()
    try:
        errors, report = validate(_load(args.register), _load(args.matrix))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"VALIDATION ERROR: {exc}", file=sys.stderr)
        return 2
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    if errors:
        return 2
    if args.require_complete and not report["strict_release_ready"]:
        print(
            "BLOCKED: all 1,275 requirement records need authenticated evidence and reviewer acceptance.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
