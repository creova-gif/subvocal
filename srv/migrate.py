"""Ordered SQL migrations for the Postgres store (M3 provisioning).

``db/schema.sql`` remains the authoritative current-state snapshot that
``tests/test_db_schema.py`` pins to the dataclasses. ``db/migrations/``
is how deployments reach it incrementally: each ``NNNN_name.sql`` file
applies exactly once, in version order, recorded in a
``schema_migrations`` ledger with a SHA-256 checksum of the file
content. Re-editing an already-applied migration is schema drift and
fails loudly — same posture as ``Engine.hydrate``: drifted state is
never served.

    python -m srv.migrate --dsn "postgresql://..." [--status|--check]
"""
import argparse
import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MIGRATIONS_DIR = (
    Path(__file__).resolve().parent.parent / "db" / "migrations"
)

_NAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")


class MigrationError(Exception):
    """Raised on invalid migration files or schema drift."""


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    path: Path
    sha256: str


def list_migrations(
    migrations_dir: Path = MIGRATIONS_DIR,
) -> tuple[Migration, ...]:
    """All migration files on disk, in apply order."""
    if not migrations_dir.is_dir():
        return ()
    out: list[Migration] = []
    for p in sorted(migrations_dir.iterdir()):
        m = _NAME.match(p.name)
        if m is None:
            raise MigrationError(
                f"invalid migration filename {p.name!r} "
                "(expected NNNN_name.sql)"
            )
        out.append(
            Migration(
                version=m.group(1),
                name=m.group(2),
                path=p,
                sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
            )
        )
    versions = [m.version for m in out]
    if len(set(versions)) != len(versions):
        raise MigrationError("duplicate migration versions")
    return tuple(out)


_ENSURE_LEDGER = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    text PRIMARY KEY,
    name       text NOT NULL,
    sha256     text NOT NULL,
    applied_at text NOT NULL
);
"""


def _execute(conn: Any, sql: str, params: tuple = ()) -> Any:
    with conn.cursor() as cur:
        cur.execute(sql, params)


def _applied(conn: Any) -> dict[str, str]:
    with conn.cursor() as cur:
        cur.execute("SELECT version, sha256 FROM schema_migrations")
        rows = cur.fetchall()
    return {str(r[0]): str(r[1]) for r in rows}


def pending(
    conn: Any, migrations_dir: Path = MIGRATIONS_DIR
) -> tuple[Migration, ...]:
    """Migrations not yet recorded in the ledger. Fails on drift."""
    _execute(conn, _ENSURE_LEDGER)
    applied = _applied(conn)
    out: list[Migration] = []
    for mig in list_migrations(migrations_dir):
        if mig.version in applied:
            if applied[mig.version] != mig.sha256:
                raise MigrationError(
                    f"migration {mig.version}_{mig.name} drifted: "
                    "applied file content differs from the ledger "
                    "checksum — never edit an applied migration"
                )
            continue
        out.append(mig)
    return tuple(out)


def apply_pending(
    conn: Any, migrations_dir: Path = MIGRATIONS_DIR
) -> tuple[Migration, ...]:
    """Apply every pending migration in order, each in its own
    transaction, then record it in the ledger. Returns the applied set."""
    done: list[Migration] = []
    for mig in pending(conn, migrations_dir):
        with conn.transaction():
            _execute(conn, mig.path.read_text())
            _execute(
                conn,
                "INSERT INTO schema_migrations "
                "(version, name, sha256, applied_at) "
                "VALUES (%s, %s, %s, %s)",
                (
                    mig.version,
                    mig.name,
                    mig.sha256,
                    datetime.now(UTC).isoformat(),
                ),
            )
        done.append(mig)
    return tuple(done)


def status(
    conn: Any, migrations_dir: Path = MIGRATIONS_DIR
) -> tuple[list[Migration], list[Migration]]:
    """(applied, pending) for reporting."""
    _execute(conn, _ENSURE_LEDGER)
    applied = _applied(conn)
    migrations = list_migrations(migrations_dir)
    # pending() re-checks drift; reuse it for correctness
    todo = list(pending(conn, migrations_dir))
    done = [m for m in migrations if m.version in applied]
    return done, todo


def main() -> None:
    parser = argparse.ArgumentParser(description="subvocal db migrations")
    parser.add_argument("--dsn", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--status",
        action="store_true",
        help="list applied/pending migrations",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="exit nonzero if any migration is pending",
    )
    args = parser.parse_args()
    import psycopg

    conn = psycopg.connect(args.dsn, autocommit=True)
    if args.status:
        done, todo = status(conn)
        for m in done:
            print(f"applied  {m.version}_{m.name}")
        for m in todo:
            print(f"pending  {m.version}_{m.name}")
        return
    if args.check:
        behind = pending(conn)
        if behind:
            names = ", ".join(f"{m.version}_{m.name}" for m in behind)
            parser.exit(1, f"pending migrations: {names}\n")
        print("schema up to date")
        return
    applied_now = apply_pending(conn)
    for m in applied_now:
        print(f"applied {m.version}_{m.name}")
    if not applied_now:
        print("schema up to date")


if __name__ == "__main__":
    main()
