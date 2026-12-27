"""Postgres-backed API entrypoint (M2->M3).

Kept separate from srv.api so the optional ``psycopg`` dependency only
loads on this path — ``python -m srv.api`` stays stdlib-pure.

    python -m srv.run_pg --dsn "postgresql://..." [--init-db] [--port 8321]
"""
import argparse
import os
from pathlib import Path

from srv.api import create_server
from srv.pgstore import connect

_SCHEMA = Path(__file__).resolve().parent.parent / "db" / "schema.sql"


def main() -> None:
    parser = argparse.ArgumentParser(description="subvocal API (postgres)")
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8321)
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="apply db/schema.sql (idempotent) before serving",
    )
    parser.add_argument(
        "--secret",
        default=os.environ.get("SUBVOCAL_API_SECRET"),
        help="signing secret for license tokens (env: SUBVOCAL_API_SECRET)",
    )
    args = parser.parse_args()
    store = connect(args.dsn)
    if args.init_db:
        store.apply_schema(_SCHEMA.read_text())
    httpd = create_server(
        store, host=args.host, port=args.port, secret=args.secret
    )
    print(f"subvocal api (postgres) listening on http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
