"""Vendor-side CLI to mint caller auth tokens (M2->M3 pilot ops).

    python -m srv.mint_caller \
        --actor "ops:amina" --role operator --tenant t-acme \
        --issued-at 2026-01-01T00:00:00+00:00 \
        --expires-at 2026-07-01T00:00:00+00:00 \
        --secret "$SUBVOCAL_API_SECRET"

    python -m srv.mint_caller \
        --actor "ops:root" --role admin \
        --issued-at ... --expires-at ... --secret "$SUBVOCAL_API_SECRET"

The token authorizes API requests when the deployment runs with
``SUBVOCAL_API_AUTH=required``. The secret must match the API's
``SUBVOCAL_API_SECRET`` for the token to verify. Secrets come from the
environment, never the repo.
"""
import argparse
import os

from srv.auth import AuthError, mint_caller_token


def main() -> None:
    parser = argparse.ArgumentParser(description="mint a caller token")
    parser.add_argument(
        "--actor", required=True,
        help="identity written into the audit chain (e.g. ops:amina)",
    )
    parser.add_argument(
        "--role", choices=["admin", "operator"], required=True,
    )
    parser.add_argument(
        "--tenant",
        help="tenant scope (required for operator, forbidden for admin)",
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
    try:
        print(
            mint_caller_token(
                actor=args.actor,
                tenant_id=args.tenant,
                role=args.role,
                issued_at=args.issued_at,
                expires_at=args.expires_at,
                secret=args.secret,
            )
        )
    except AuthError as e:
        parser.error(str(e))


if __name__ == "__main__":
    main()
