"""Check a file that holds a copy of the rules and the delegation ledger (ADR-021 S-3b).

    python -m app.commands.dfi_policy_copy check FILE

It reads the file, checks it with the same models the API uses, and prints the version, the dates
and the counts. It changes nothing: it has no database, and it cannot make the API use the file.
To use a checked file, set NETWORK_COMPASS_DFI_POLICY_FILE and restart the API. A refused file is
reported by where it is wrong, never by what it says.
"""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from app.dfi.application.policy_copy_loader import PolicyCopyError, load_policy_copy

EXIT_OK, EXIT_REFUSED = 0, 2


def run(argv: Sequence[str], *, out: TextIO) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.commands.dfi_policy_copy",
        description="Check a copy of the rules and the delegation ledger. Changes nothing.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="check FILE and print what it holds")
    check.add_argument("file", type=Path)
    args = parser.parse_args(list(argv))
    try:
        copy = load_policy_copy(args.file)
    except PolicyCopyError as error:
        print(f"refused: {error}", file=out)
        return EXIT_REFUSED
    s = copy.source
    print(f"ok: {s.source_label} / version {s.source_version}", file=out)
    print(f"source updated on {s.source_updated_on}, copied on {s.copied_on}", file=out)
    print(
        f"policy {copy.policy.version}: {len(copy.policy.rules)} rules, "
        f"{len(copy.delegations)} delegations. Nothing was changed.",
        file=out,
    )
    return EXIT_OK


def main() -> None:
    raise SystemExit(run(sys.argv[1:], out=sys.stdout))


if __name__ == "__main__":
    main()
