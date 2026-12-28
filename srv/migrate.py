"""Ordered SQL migrations for the Postgres store (M3 provisioning).

``db/schema.sql`` remains the authoritative current-state snapshot that
``tests/test_db_schema.py`` pins to the dataclasses. ``db/migrations/``
is how deployments reach it incrementally: each ``NNNN_name.sql`` file
applies exactly once, in version order, recorded in a
``schema_migrations`` ledger with a SHA-256 checksum of the file
content. Re-editing an already-applied migration is schema drift and
fails loudly — same posture as ``Engine.hydrate``: drifted state is
never served.

    python -m srv.migrate --dsn "postgresql://..." [--status|--check|--down [N]]

Rollback (ADR-015): a ``NNNN_name.down.sql`` companion ships with each
migration. ``--down`` rolls back the N most recently applied
migrations, newest first, each inside its own transaction — the down
SQL and the ledger delete commit or fail together. A missing down file
is a hard error: the runner never guesses at an inverse.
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
_DOWN_NAME = re.compile(r"^(\d{4})_([a-z0-9_]+)\.down\.sql$")

# Session-level advisory lock so two runners can't apply/rollback
# concurrently — DDL race would corrupt the ledger (ADR-012/015).
_LOCK_SQL = "SELECT pg_advisory_lock(hashtext('subvocal.migrations'))"
_UNLOCK_SQL = (
    "SELECT pg_advisory_unlock(hashtext('subvocal.migrations'))"
)


class MigrationError(Exception):
    """Raised on invalid migration files or schema drift."""


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    path: Path
    sha256: str
    down_path: Path | None = None


def list_migrations(
    migrations_dir: Path = MIGRATIONS_DIR,
) -> tuple[Migration, ...]:
    """All migration files on disk, in apply order, with each
    migration's optional ``.down.sql`` companion paired on."""
    if not migrations_dir.is_dir():
        return ()
    downs: dict[str, Path] = {}
    ups: list[Path] = []
    for p in sorted(migrations_dir.iterdir()):
        d = _DOWN_NAME.match(p.name)
        if d is not None:
            downs[f"{d.group(1)}_{d.group(2)}"] = p
            continue
        if _NAME.match(p.name) is None:
            raise MigrationError(
                f"invalid migration filename {p.name!r} "
                "(expected NNNN_name.sql or NNNN_name.down.sql)"
            )
        ups.append(p)
    out: list[Migration] = []
    for p in ups:
        m = _NAME.match(p.name)
        assert m is not None
        down = downs.pop(f"{m.group(1)}_{m.group(2)}", None)
        out.append(
            Migration(
                version=m.group(1),
                name=m.group(2),
                path=p,
                sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                down_path=down,
            )
        )
    for stem, p in downs.items():
        raise MigrationError(
            f"down migration {p.name!r} has no matching {stem}.sql"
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
    _execute(conn, _LOCK_SQL)
    try:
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
    finally:
        _execute(conn, _UNLOCK_SQL)


def rollback(
    conn: Any,
    migrations_dir: Path = MIGRATIONS_DIR,
    steps: int = 1,
) -> tuple[Migration, ...]:
    """Roll back the ``steps`` most recently applied migrations,
    newest first. Each migration's ``.down.sql`` and its ledger-row
    delete commit in one transaction. A migration without a down file
    is a hard error — the runner never guesses at an inverse, and
    applied-file drift is re-checked before any down SQL runs."""
    if steps < 1:
        raise MigrationError("--down steps must be >= 1")
    _execute(conn, _LOCK_SQL)
    try:
        _execute(conn, _ENSURE_LEDGER)
        applied = _applied(conn)
        migrations = {
            m.version: m for m in list_migrations(migrations_dir)
        }
        # drift check covers every applied migration, not just the
        # ones being rolled back — a tampered file elsewhere still
        # fails loud.
        for version, sha in applied.items():
            mig = migrations.get(version)
            if mig is None:
                raise MigrationError(
                    f"applied migration {version} is missing from "
                    f"{migrations_dir}"
                )
            if mig.sha256 != sha:
                raise MigrationError(
                    f"migration {version}_{mig.name} drifted: applied "
                    "file content differs from the ledger checksum"
                )
        todo = sorted(applied.keys(), reverse=True)[:steps]
        if not todo:
            return ()
        done: list[Migration] = []
        for version in todo:
            mig = migrations[version]
            if mig.down_path is None:
                raise MigrationError(
                    f"migration {version}_{mig.name} has no .down.sql — "
                    "cannot roll it back"
                )
            with conn.transaction():
                # ledger delete first — a down file may drop
                # schema_migrations itself (full teardown)
                _execute(
                    conn,
                    "DELETE FROM schema_migrations WHERE version = %s",
                    (version,),
                )
                _execute(conn, mig.down_path.read_text())
            done.append(mig)
        return tuple(done)
    finally:
        _execute(conn, _UNLOCK_SQL)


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
    mode.add_argument(
        "--down",
        nargs="?",
        const=1,
        type=int,
        metavar="N",
        help="roll back the N most recently applied migrations "
        "(default: 1)",
    )
    args = parser.parse_args()
    import psycopg

    conn = psycopg.connect(args.dsn, autocommit=True)
    if args.down is not None:
        rolled = rollback(conn, steps=args.down)
        for m in rolled:
            print(f"rolled back {m.version}_{m.name}")
        if not rolled:
            print("nothing applied — nothing to roll back")
        return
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
