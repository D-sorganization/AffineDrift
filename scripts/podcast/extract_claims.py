"""Extract passage-level claim candidates from the allowlisted articles (#6275)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from src.tools.podcast.allowlist import load_allowlist
from src.tools.podcast.claim_extraction import ExtractionLimits, claims_mapping, extract_claims

ROOT = Path(__file__).resolve().parents[2]
ALLOWLIST = ROOT / "podcast" / "allowlist.yaml"


def main(argv: list[str] | None = None) -> int:
    """Print the claim candidates as a ``claims:`` list, failing closed on any refusal."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--allowlist", type=Path, default=ALLOWLIST, help="public source allowlist")
    parser.add_argument("--min-words", type=int, default=8, help="shortest quotable sentence")
    parser.add_argument("--max-claims", type=int, default=10, help="total claim budget")
    args = parser.parse_args(argv)
    try:
        limits = ExtractionLimits(min_words=args.min_words, max_claims=args.max_claims)
        claims = extract_claims(ROOT, load_allowlist(args.allowlist), limits)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    print(yaml.safe_dump(claims_mapping(claims), sort_keys=False, allow_unicode=True), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
