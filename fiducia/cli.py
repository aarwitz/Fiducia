from __future__ import annotations

import argparse
from pathlib import Path

from . import __version__
from .audit import verify_audit_manifest
from .pipeline import run_pipeline
from .trust_pipeline import TrustBuildError, build_trust_matter


def main() -> None:
    parser = argparse.ArgumentParser(description="Build auditable fiduciary-accounting drafts")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    build = commands.add_parser("build", help="Build a structured fiduciary matter")
    build.add_argument("matter", type=Path, help="Matter folder containing matter.json and source data")
    build.add_argument("--output", type=Path, default=None, help="Output folder (default: <matter>/Output)")

    verify = commands.add_parser("verify", help="Independently verify a generated matter audit manifest")
    verify.add_argument("matter", type=Path, help="Matter folder containing source facts and Output")
    verify.add_argument("--output", type=Path, default=None, help="Output folder (default: <matter>/Output)")

    legacy = commands.add_parser(
        "legacy-statement-extract",
        help="Run the contained research-only probate statement extractor",
    )
    legacy.add_argument("estate", type=Path, help="Folder containing BankStatements/BrokerageStatements")
    legacy.add_argument("--output", type=Path, default=None, help="Output folder")
    args = parser.parse_args()

    if args.command == "build":
        try:
            result = build_trust_matter(args.matter, args.output)
        except TrustBuildError as exc:
            parser.error(str(exc))
        print(f"Built {result['event_count']} canonical events in {result['output']}")
        print(f"Validation: {result['status'].upper()}")
        print(f"Allocation review flags: {result['review_required_count']}")
        print(f"Computational fixture validated: {'YES' if result['computationally_validated'] else 'NO'}")
        print("Professional work product ready: NO — synthetic fixture and draft rules")
        print("Legal release: BLOCKED pending qualified Florida-counsel approval")
        return

    if args.command == "verify":
        result = verify_audit_manifest(args.matter, args.output)
        for check in result.checks:
            print(f"{'PASS' if check.passed else 'FAIL'} {check.check_id}: {check.detail}")
        if not result.passed:
            parser.exit(1, "Audit verification: FAILED\n")
        print("Audit verification: PASS")
        return

    output = args.output or args.estate / "Output"
    result = run_pipeline(args.estate, output)
    print(f"Generated {result['ledger_count']} research entries in {output}")
    print(f"Reconciliation: {result['reconciliation_status']}")
    print(f"Review flags: {result['review_flag_count']}")
    print("Legal reliance: NO - contained legacy extractor")


if __name__ == "__main__":
    main()
