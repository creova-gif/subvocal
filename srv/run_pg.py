"""Postgres-backed API entrypoint (M2->M3).

Kept separate from srv.api so the optional ``psycopg`` dependency only
loads on this path — ``python -m srv.api`` stays stdlib-pure.

    python -m srv.run_pg --dsn "postgresql://..." [--init-db] [--seed] [--port 8321]
"""
import argparse
import os
from pathlib import Path

from srv.api import create_server, guard_bind_safety
from srv.pgstore import connect

_SEED = Path(__file__).resolve().parent.parent / "db" / "seed_demo.sql"


def main() -> None:
    parser = argparse.ArgumentParser(description="subvocal API (postgres)")
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8321)
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="apply pending db/migrations/ before serving",
    )
    parser.add_argument(
        "--seed",
        action="store_true",
        help="apply db/seed_demo.sql after migrations (idempotent)",
    )
    parser.add_argument(
        "--secret",
        default=os.environ.get("SUBVOCAL_API_SECRET"),
        help="signing secret for license + caller tokens "
        "(env: SUBVOCAL_API_SECRET)",
    )
    parser.add_argument(
        "--require-auth",
        action="store_true",
        default=os.environ.get("SUBVOCAL_API_AUTH") == "required",
        help="require Authorization: Bearer caller tokens "
        "(env: SUBVOCAL_API_AUTH=required)",
    )
    parser.add_argument(
        "--allow-open",
        action="store_true",
        default=os.environ.get("SUBVOCAL_ALLOW_OPEN") == "1",
        help="permit a non-loopback bind with auth disabled "
        "(env: SUBVOCAL_ALLOW_OPEN=1)",
    )
    args = parser.parse_args()
    guard_bind_safety(
        args.host,
        auth_required=args.require_auth,
        allow_open=args.allow_open,
    )
    store = connect(args.dsn)
    if args.init_db:
        done = store.migrate()
        print(f"init-db: applied {len(done)} migration(s)")
    if args.seed:
        store.apply_schema(_SEED.read_text())
    httpd = create_server(
        store,
        host=args.host,
        port=args.port,
        secret=args.secret,
        auth_required=args.require_auth,
    )
    print(f"subvocal api (postgres) listening on http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
