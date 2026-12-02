"""Fail-closed migration gate for hevi api startup, plus the manual migration step.

Background (2026-11-21 go-live review, P0-4): the api container used to start
with ``alembic upgrade heads && uvicorn ...``, so *every* container start
applied whatever migrations the image carried, with no human review.  This
module replaces that with a fail-closed gate:

* ``python -m hevi.db.migration_gate check`` -- startup gate.  Exits 0 only
  when the database head equals the code head.  Any pending migration, any
  inverted/diverged state, a missing ``DATABASE_URL`` or an unreachable
  database all refuse startup with a non-zero exit and a message that says
  exactly what to run next.  There is deliberately NO environment-variable
  opt-in that re-enables auto-upgrade at startup: an env flag would silently
  reintroduce the risk this gate exists to remove.  Migrations are applied
  only by the explicit manual ``apply`` subcommand below.

* ``python -m hevi.db.migration_gate sync-check`` -- pre-deploy / pre-rollback
  check (P0-1).  Refuses (exit 2) when the database is *ahead* of the code
  (inverted: the DB holds revisions the code does not know) or diverged.
  A database that is merely *behind* the code passes with a pending list:
  that is the normal deploy case, handled by the manual ``apply`` step.

* ``python -m hevi.db.migration_gate precheck`` -- lists pending revisions
  and scans them for destructive DDL.  BLOCK findings exit 2.

* ``python -m hevi.db.migration_gate apply --confirm`` -- the one manual
  migration step.  Requires ``--confirm``; refuses inverted/diverged state;
  refuses BLOCK findings unless ``--force-destructive`` is also passed;
  then runs ``alembic upgrade heads`` and re-checks that code and DB heads
  are equal afterwards.

Exit codes: 0 ok / pass-with-notice (sync-check behind), 1 usage error,
2 refused (inverted, diverged, or BLOCK destructive finding), 3 pending
migrations at startup, 4 cannot determine state (no DATABASE_URL, DB
unreachable, alembic tree unreadable).

Reads only: ``check`` / ``sync-check`` / ``precheck`` issue a single
``SELECT version_num FROM alembic_version`` (plus a connection test).
``apply`` is the only subcommand that writes, and only after ``--confirm``.

Placement note: this module lives under ``hevi/db/`` (not ``scripts/``)
because ``deploy/Dockerfile.api`` copies ``hevi/`` and ``alembic.ini`` into
the image but does NOT copy ``scripts/`` -- a gate under ``scripts/`` would
not exist inside the api container at startup.  ``hevi/db/__init__.py`` is
empty, so adding this module needs no ``__init__`` change.
"""

from __future__ import annotations

import argparse
import ast
import os
import subprocess
import sys
from pathlib import Path

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_REFUSED = 2
EXIT_PENDING = 3
EXIT_UNKNOWN = 4

# --- destructive DDL taxonomy -------------------------------------------------
# BLOCK: operations that destroy schema or data.  Refused by `apply` unless
# --force-destructive is passed, and reported by `precheck`.
# WARN: operations that change data or constraints and need a human look, but
# do not by themselves destroy anything (e.g. the s16 revision drops a check
# constraint and recreates it wider; the s10b2 seed insert is idempotent).
BLOCK_CALLS = {"drop_table", "drop_column"}
WARN_CALLS = {"drop_constraint", "create_check_constraint"}


def repo_root() -> Path:
    """Repo root: two levels above this file (hevi/db/migration_gate.py)."""
    return Path(__file__).resolve().parents[2]


def script_location(root: Path | None = None) -> Path:
    return (root or repo_root()) / "hevi" / "db" / "alembic"


def alembic_ini(root: Path | None = None) -> Path:
    return (root or repo_root()) / "alembic.ini"


def normalise_db_url(url: str) -> str:
    """Mirror hevi/db/alembic/env.py: bare postgresql:// needs +psycopg2."""
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


# --- revision graph -----------------------------------------------------------


def code_heads(root: Path | None = None) -> set[str]:
    """Heads of the alembic tree in this checkout (usually a single head)."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(alembic_ini(root)))
    cfg.set_main_option("script_location", str(script_location(root)))
    return set(ScriptDirectory.from_config(cfg).get_heads())


def all_code_revisions(root: Path | None = None) -> dict[str, object]:
    """Map revision id -> alembic Revision object for every file in the tree."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(alembic_ini(root)))
    cfg.set_main_option("script_location", str(script_location(root)))
    script = ScriptDirectory.from_config(cfg)
    return {rev.revision: rev for rev in script.walk_revisions()}


def _down_revisions(rev: object) -> tuple[str, ...]:
    down = getattr(rev, "down_revision", None)
    if down is None:
        return ()
    if isinstance(down, str):
        return (down,)
    return tuple(down)


def ancestors(revisions: dict[str, object], heads: set[str]) -> set[str]:
    """All revision ids reachable by walking down_revision from heads."""
    seen: set[str] = set()
    stack = list(heads)
    while stack:
        rev_id = stack.pop()
        if rev_id in seen:
            continue
        seen.add(rev_id)
        rev = revisions.get(rev_id)
        if rev is not None:
            stack.extend(_down_revisions(rev))
    return seen


def pending_revisions(revisions: dict[str, object], code: set[str], db: set[str]) -> list[str]:
    """Code revisions not yet applied to the DB, sorted for stable display.

    Display order only; alembic itself decides the apply order.
    """
    applied = ancestors(revisions, db)
    return sorted(set(revisions) - applied)


# --- database state -----------------------------------------------------------


def db_heads(database_url: str | None = None) -> set[str]:
    """Current alembic_version rows.  Empty set = no version table (fresh DB).

    Raises RuntimeError (caller maps to EXIT_UNKNOWN) when the database
    cannot be reached or the query fails for any reason other than a
    missing alembic_version table.
    """
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import DBAPIError

    url = database_url or os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    engine = create_engine(normalise_db_url(url))
    try:
        with engine.connect() as conn:
            rows = conn.execute(text("SELECT version_num FROM alembic_version"))
            return {str(r[0]) for r in rows}
    except DBAPIError as exc:
        # A fresh database has no alembic_version table yet.
        # (Postgres: "does not exist"; SQLite: "no such table".)
        msg = str(exc)
        if "alembic_version" in msg and ("does not exist" in msg or "no such table" in msg):
            return set()
        raise RuntimeError(f"cannot read alembic_version: {exc}") from exc
    finally:
        engine.dispose()


# --- classification -----------------------------------------------------------


def classify(revisions: dict[str, object], code: set[str], db: set[str]) -> str:
    """One of: equal | behind | inverted | diverged.

    equal:    db heads == code heads.
    behind:   every db revision is known to the code and is an ancestor of
              the code heads -- the normal deploy case (migrations pending).
    inverted: the DB holds at least one revision the code does not know
              (e.g. rolling back to pubfix code while the DB is at s16).
    diverged: all db revisions are known, but the db heads are not ancestors
              of the code heads (DB sits on a side branch the code left).
    """
    if db == code:
        return "equal"
    unknown = db - set(revisions)
    if unknown:
        return "inverted"
    if not db:
        # Fresh database: no alembic_version table yet, everything pending.
        return "behind"
    if db <= ancestors(revisions, code):
        return "behind"
    return "diverged"


# --- destructive-migration scan ----------------------------------------------


def scan_revision_file(path: Path) -> list[dict[str, str]]:
    """AST-scan one revision file for destructive / risky operations.

    Returns findings: {"level": "BLOCK"|"WARN", "op": ..., "detail": ...}.
    Only the ``upgrade()`` function is scanned; ``downgrade()`` is a
    rollback path and is reported separately by the rollback doc.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    findings: list[dict[str, str]] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.FunctionDef) and node.name == "upgrade"):
            continue
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Call):
                continue
            func = sub.func
            name = ""
            if isinstance(func, ast.Attribute):
                name = func.attr
            elif isinstance(func, ast.Name):
                name = func.id
            if name in BLOCK_CALLS:
                findings.append(
                    {
                        "level": "BLOCK",
                        "op": name,
                        "detail": f"{path.name}:{sub.lineno} op.{name}(...)",
                    }
                )
            elif name == "alter_column" and any(kw.arg == "type_" for kw in sub.keywords):
                findings.append(
                    {
                        "level": "BLOCK",
                        "op": "alter_column(type_)",
                        "detail": f"{path.name}:{sub.lineno} type change",
                    }
                )
            elif name in WARN_CALLS:
                findings.append(
                    {
                        "level": "WARN",
                        "op": name,
                        "detail": f"{path.name}:{sub.lineno} op.{name}(...)",
                    }
                )
            elif name == "execute":
                sql = ""
                if sub.args and isinstance(sub.args[0], ast.Constant):
                    sql = str(sub.args[0].value)
                upper = sql.upper()
                if any(k in upper for k in ("DROP TABLE", "DROP COLUMN", "TRUNCATE")):
                    findings.append(
                        {
                            "level": "BLOCK",
                            "op": "execute(DDL)",
                            "detail": f"{path.name}:{sub.lineno} {sql[:80]}",
                        }
                    )
                elif any(k in upper for k in ("DELETE FROM", "UPDATE ", "INSERT INTO")):
                    findings.append(
                        {
                            "level": "WARN",
                            "op": "execute(DML)",
                            "detail": f"{path.name}:{sub.lineno} {sql[:80]}",
                        }
                    )
    return findings


def scan_pending(
    revisions: dict[str, object], pending: list[str], root: Path | None = None
) -> dict[str, list[dict[str, str]]]:
    """Scan every pending revision file.  Returns {revision: findings}."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(alembic_ini(root)))
    cfg.set_main_option("script_location", str(script_location(root)))
    script = ScriptDirectory.from_config(cfg)
    out: dict[str, list[dict[str, str]]] = {}
    for rev_id in pending:
        rev = script.get_revision(rev_id)
        path = Path(rev.path) if rev is not None else None
        if path is not None and path.exists():
            out[rev_id] = scan_revision_file(path)
        else:
            out[rev_id] = [
                {
                    "level": "WARN",
                    "op": "missing-file",
                    "detail": f"no file found for revision {rev_id}",
                }
            ]
    return out


# --- subcommands --------------------------------------------------------------


def _load_state(args: argparse.Namespace) -> tuple[dict[str, object], set[str], set[str]]:
    root = Path(args.root) if getattr(args, "root", None) else None
    revisions = all_code_revisions(root)
    code = (
        set(args.override_code_heads.split(","))
        if getattr(args, "override_code_heads", None)
        else code_heads(root)
    )
    if getattr(args, "override_db_heads", None):
        raw = args.override_db_heads.strip()
        db = set() if raw in ("", "-") else set(raw.split(","))
    else:
        db = db_heads(getattr(args, "database_url", None))
    return revisions, code, db


def _print_state(code: set[str], db: set[str], status: str) -> None:
    print(f"code heads: {', '.join(sorted(code)) or '(none)'}")
    print(f"db heads:   {', '.join(sorted(db)) or '(none)'}")
    print(f"status:     {status}")


def cmd_check(args: argparse.Namespace) -> int:
    """Startup gate: only `equal` starts the api."""
    try:
        revisions, code, db = _load_state(args)
    except Exception as exc:
        print(f"REFUSE: cannot determine migration state: {exc}", file=sys.stderr)
        print("REFUSE: api will not start; fix DATABASE_URL / alembic tree first.", file=sys.stderr)
        return EXIT_UNKNOWN
    status = classify(revisions, code, db)
    _print_state(code, db, status)
    if status == "equal":
        print("OK: database head matches code head; starting api.")
        return EXIT_OK
    if status == "behind":
        pending = pending_revisions(revisions, code, db)
        print(f"REFUSE: {len(pending)} pending migration(s): {', '.join(pending)}", file=sys.stderr)
        print("REFUSE: run the manual migration step first:", file=sys.stderr)
        print(
            "  docker compose -f deploy/docker-compose-cftunnel.yml run --rm "
            "hevi-api python -m hevi.db.migration_gate apply --confirm",
            file=sys.stderr,
        )
        return EXIT_PENDING
    print(
        f"REFUSE: database is {status} relative to this code -- "
        "do NOT start this image against this database.",
        file=sys.stderr,
    )
    print(
        "REFUSE: see deploy/RELEASE_AND_ROLLBACK.md (rollback source must "
        "be hevi-release / a rollback image tag, never pubfix).",
        file=sys.stderr,
    )
    return EXIT_REFUSED


def cmd_sync_check(args: argparse.Namespace) -> int:
    """Pre-deploy / pre-rollback check: inverted/diverged refuse, behind passes."""
    try:
        revisions, code, db = _load_state(args)
    except Exception as exc:
        print(f"REFUSE: cannot determine migration state: {exc}", file=sys.stderr)
        return EXIT_UNKNOWN
    status = classify(revisions, code, db)
    _print_state(code, db, status)
    if status == "equal":
        print("OK: code and database heads match; nothing to migrate.")
        return EXIT_OK
    if status == "behind":
        pending = pending_revisions(revisions, code, db)
        print(f"NOTICE: database is behind by {len(pending)} migration(s): {', '.join(pending)}")
        print("NOTICE: apply them with the manual step before recreating api:")
        print("  python -m hevi.db.migration_gate apply --confirm")
        return EXIT_OK
    print(f"REFUSE: database is {status} relative to this code.", file=sys.stderr)
    if status == "inverted":
        print("REFUSE: the database holds revisions this code does not know.", file=sys.stderr)
        print(
            "REFUSE: this usually means the rollback source is wrong "
            "(e.g. pubfix code against an s16 database).",
            file=sys.stderr,
        )
        print(
            "REFUSE: rollback source must be hevi-release or a rollback "
            "image tag; see deploy/RELEASE_AND_ROLLBACK.md.",
            file=sys.stderr,
        )
    return EXIT_REFUSED


def cmd_precheck(args: argparse.Namespace) -> int:
    """List pending revisions and scan them for destructive DDL."""
    try:
        revisions, code, db = _load_state(args)
    except Exception as exc:
        print(f"REFUSE: cannot determine migration state: {exc}", file=sys.stderr)
        return EXIT_UNKNOWN
    status = classify(revisions, code, db)
    _print_state(code, db, status)
    if status in ("inverted", "diverged"):
        print(f"REFUSE: database is {status}; resolve the source first.", file=sys.stderr)
        return EXIT_REFUSED
    pending = pending_revisions(revisions, code, db)
    if not pending:
        print("OK: no pending migrations.")
        return EXIT_OK
    print(f"pending ({len(pending)}): {', '.join(pending)}")
    scanned = scan_pending(
        revisions, pending, Path(args.root) if getattr(args, "root", None) else None
    )
    blocked = 0
    for rev_id in pending:
        for finding in scanned.get(rev_id, []):
            print(f"  {finding['level']}: {rev_id} {finding['detail']}")
            if finding["level"] == "BLOCK":
                blocked += 1
    if blocked:
        print(
            f"REFUSE: {blocked} BLOCK finding(s); apply needs "
            "--force-destructive and a human decision.",
            file=sys.stderr,
        )
        return EXIT_REFUSED
    print("OK: no BLOCK findings (WARN findings, if any, need a human look).")
    return EXIT_OK


def cmd_apply(args: argparse.Namespace) -> int:
    """Manual migration step.  Requires --confirm; BLOCK needs --force-destructive."""
    if not args.confirm:
        print("REFUSE: refusing to apply migrations without --confirm.", file=sys.stderr)
        print("Usage: python -m hevi.db.migration_gate apply --confirm", file=sys.stderr)
        return EXIT_USAGE
    try:
        revisions, code, db = _load_state(args)
    except Exception as exc:
        print(f"REFUSE: cannot determine migration state: {exc}", file=sys.stderr)
        return EXIT_UNKNOWN
    status = classify(revisions, code, db)
    _print_state(code, db, status)
    if status == "equal":
        print("OK: nothing to apply; database already at code head.")
        return EXIT_OK
    if status in ("inverted", "diverged"):
        print(f"REFUSE: database is {status}; will not migrate.", file=sys.stderr)
        return EXIT_REFUSED
    pending = pending_revisions(revisions, code, db)
    scanned = scan_pending(
        revisions, pending, Path(args.root) if getattr(args, "root", None) else None
    )
    blocked = sum(1 for rev_id in pending for f in scanned.get(rev_id, []) if f["level"] == "BLOCK")
    for rev_id in pending:
        for finding in scanned.get(rev_id, []):
            print(f"  {finding['level']}: {rev_id} {finding['detail']}")
    if blocked and not args.force_destructive:
        print(
            f"REFUSE: {blocked} BLOCK finding(s); re-run with "
            "--force-destructive only after a human decision.",
            file=sys.stderr,
        )
        return EXIT_REFUSED
    if blocked:
        print(f"WARNING: proceeding with {blocked} BLOCK finding(s) under --force-destructive.")
    print(f"applying {len(pending)} migration(s): {', '.join(pending)}")
    # Run from the repo root so a relative script_location in alembic.ini
    # resolves to that root's hevi/db/alembic (not the caller's cwd).
    # Without this, `alembic -c <root>/alembic.ini` loads the env.py of
    # wherever the caller happens to run from, and the real env.py's
    # fileConfig() then fails against the other root's minimal ini.
    apply_root = Path(args.root) if getattr(args, "root", None) else repo_root()
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(alembic_ini(apply_root)), "upgrade", "heads"],
        check=False,
        capture_output=True,
        text=True,
        cwd=str(apply_root),
    )
    print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, end="", file=sys.stderr)
    if proc.returncode != 0:
        print(f"REFUSE: alembic upgrade failed (exit {proc.returncode}).", file=sys.stderr)
        return EXIT_REFUSED
    try:
        _, _, db_after = _load_state(args)
    except Exception as exc:
        print(f"WARNING: upgrade ran but post-check failed: {exc}", file=sys.stderr)
        return EXIT_UNKNOWN
    if db_after == code:
        print("OK: database now at code head.")
        return EXIT_OK
    print(
        f"REFUSE: post-upgrade db heads {sorted(db_after)} != code heads {sorted(code)}.",
        file=sys.stderr,
    )
    return EXIT_REFUSED


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hevi.db.migration_gate",
        description="Fail-closed migration gate + manual migration step (P0-4).",
    )
    parser.add_argument("--root", default=None, help="repo root (default: derived from this file)")
    parser.add_argument("--database-url", default=None, help="DB URL (default: $DATABASE_URL)")
    # Test / dry-run only: never used by the container or deploy docs.
    parser.add_argument(
        "--override-code-heads", default=None, help="TEST ONLY: comma list replacing code heads"
    )
    parser.add_argument(
        "--override-db-heads",
        default=None,
        help="TEST ONLY: comma list replacing db heads ('-' or '' = no db revisions)",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="startup gate: only equal passes")
    sub.add_parser("sync-check", help="pre-deploy/rollback check")
    sub.add_parser("precheck", help="list pending + destructive scan")
    apply_p = sub.add_parser("apply", help="manual migration step")
    apply_p.add_argument(
        "--confirm", action="store_true", help="required: explicit human confirmation"
    )
    apply_p.add_argument(
        "--force-destructive",
        action="store_true",
        help="required additionally when BLOCK findings exist",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handler = {
        "check": cmd_check,
        "sync-check": cmd_sync_check,
        "precheck": cmd_precheck,
        "apply": cmd_apply,
    }[args.command]
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
