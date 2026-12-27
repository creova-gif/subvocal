"""Vendor-side CLI to mint license tokens (M2->M3 pilot ops).

    python -m srv.mint_license \
        --licensee "Acme Mobility" --tier enterprise \
        --issued-at 2026-01-01T00:00:00+00:00 \
        --expires-at 2026-07-01T00:00:00+00:00 \
        --secret "$SUBVOCAL_API_SECRET"

The secret must match the API's ``SUBVOCAL_API_SECRET`` for the token to
verify. Secrets come from the environment, never the repo.
"""
import argparse
import os

from ee.license import Tier, issue_license


def main() -> None:
    parser = argparse.ArgumentParser(description="mint a subvocal license")
    parser.add_argument("--licensee", required=True)
    parser.add_argument(
        "--tier", choices=[t.value for t in Tier], required=True
    )
    parser.add_argument("--issued-at", required=True)
    parser.add_argument("--expires-at", required=True)
    parser.add_argument(
        "--secret",
        default=os.environ.get("SUBVOCAL_API_SECRET"),
        help="signing secret (env: SUBVOCAL_API_SECRET)",
    )
    args = parser.parse_args()
    if not args.secret:
        parser.error("no secret: pass --secret or set SUBVOCAL_API_SECRET")
    print(
        issue_license(
            licensee=args.licensee,
            tier=Tier(args.tier),
            issued_at=args.issued_at,
            expires_at=args.expires_at,
            secret=args.secret,
        )
    )


if __name__ == "__main__":
    main()
