"""Tests for hevi.db.migration_gate (go-live P0-1 / P0-4).

No live database is needed: CLI tests use the --override-* flags, and the
one end-to-end apply test runs against a throwaway alembic tree + SQLite
file DB built under tmp_path.  Tests follow the repo's existing style
(plain pytest functions, `from hevi... import ...`).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from types import SimpleNamespace

from hevi.db import migration_gate as mg

ENV_PY = '''\
"""Minimal alembic env for tests (online mode only)."""

from alembic import context
from sqlalchemy import MetaData, create_engine, pool

config = context.config
target_metadata = MetaData()


def run_migrations_online():
    connectable = create_engine(
        config.get_main_option("sqlalchemy.url"), poolclass=pool.NullPool
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if not context.is_offline_mode():
    run_migrations_online()
'''


def _revision_file(rev: str, down: str | None, body: str = "") -> str:
    down_repr = f'"{down}"' if down else "None"
    return (
        f'"""{rev} (test fixture)."""\n\n'
        f"import sqlalchemy as sa\nfrom alembic import op\n\n\n"
        f'revision = "{rev}"\n'
        f"down_revision = {down_repr}\n"
        f"branch_labels = None\ndepends_on = None\n\n\n"
        f"def upgrade() -> None:\n"
        f"{body or '    pass'}\n\n\n"
        f"def downgrade() -> None:\n"
        f"    pass\n"
    )


def make_tree(
    tmp_path: Path,
    chain: dict[str, str | None],
    bodies: dict[str, str] | None = None,
    db_url: str = "sqlite:///:memory:",
) -> Path:
    """Build a throwaway repo-root layout: alembic.ini + hevi/db/alembic.

    chain maps revision -> down_revision (None for the base).
    """
    root = tmp_path / "root"
    versions = root / "hevi" / "db" / "alembic" / "versions"
    versions.mkdir(parents=True)
    (root / "hevi" / "db" / "alembic" / "env.py").write_text(ENV_PY)
    (root / "alembic.ini").write_text(
        f"[alembic]\nscript_location = hevi/db/alembic\nsqlalchemy.url = {db_url}\n"
    )
    for rev, down in chain.items():
        body = (bodies or {}).get(rev, "")
        (versions / f"{rev}.py").write_text(_revision_file(rev, down, body))
    return root


def _ns(rev: str, down: str | tuple[str, ...] | None) -> SimpleNamespace:
    return SimpleNamespace(revision=rev, down_revision=down)


# --- pure graph logic ---------------------------------------------------------


def test_classify_equal_behind_inverted_diverged():
    revs = {
        "r1": _ns("r1", None),
        "r2": _ns("r2", "r1"),
        "r3": _ns("r3", "r2"),
        "r2b": _ns("r2b", "r1"),
    }
    assert mg.classify(revs, {"r3"}, {"r3"}) == "equal"
    assert mg.classify(revs, {"r3"}, {"r1"}) == "behind"
    assert mg.classify(revs, {"r3"}, {"r2"}) == "behind"
    assert mg.classify(revs, {"r3"}, set()) == "behind"  # fresh DB
    assert mg.classify(revs, {"r3"}, {"rX"}) == "inverted"
    assert mg.classify(revs, {"r3"}, {"r2b"}) == "diverged"


def test_pending_revisions_lists_unapplied_only():
    revs = {
        "r1": _ns("r1", None),
        "r2": _ns("r2", "r1"),
        "r3": _ns("r3", "r2"),
    }
    assert mg.pending_revisions(revs, {"r3"}, {"r1"}) == ["r2", "r3"]
    assert mg.pending_revisions(revs, {"r3"}, {"r3"}) == []


def test_normalise_db_url_adds_psycopg2():
    assert mg.normalise_db_url("postgresql://u:p@h:5432/db") == (
        "postgresql+psycopg2://u:p@h:5432/db"
    )
    assert mg.normalise_db_url("sqlite:///x.db") == "sqlite:///x.db"


# --- destructive scan ---------------------------------------------------------


def test_scan_blocks_drop_table_and_column_and_type_change(tmp_path):
    path = tmp_path / "rev.py"
    path.write_text(
        "from alembic import op\n\n"
        "def upgrade():\n"
        "    op.drop_table('old')\n"
        "    op.drop_column('t', 'c')\n"
        "    op.alter_column('t', 'c', type_=None)\n"
    )
    ops = {f["op"] for f in mg.scan_revision_file(path)}
    assert {"drop_table", "drop_column", "alter_column(type_)"} <= ops
    assert all(f["level"] == "BLOCK" for f in mg.scan_revision_file(path))


def test_scan_warns_but_allows_constraint_rewrite(tmp_path):
    # s16-shaped revision: drop + recreate a check constraint.  WARN, not BLOCK.
    path = tmp_path / "rev.py"
    path.write_text(
        "from alembic import op\n\n"
        "def upgrade():\n"
        "    op.drop_constraint('ck', 'video_tasks', type_='check')\n"
        "    op.create_check_constraint('ck', 'video_tasks', 'x IN (1, 2)')\n"
    )
    findings = mg.scan_revision_file(path)
    assert findings and all(f["level"] == "WARN" for f in findings)


def test_scan_allows_safe_revision(tmp_path):
    path = tmp_path / "rev.py"
    path.write_text(
        "from alembic import op\n\n"
        "def upgrade():\n"
        "    op.create_table('t', op.column('id'))\n"
        "    op.add_column('t', op.column('c'))\n"
    )
    assert mg.scan_revision_file(path) == []


def test_scan_ignores_downgrade(tmp_path):
    path = tmp_path / "rev.py"
    path.write_text(
        "from alembic import op\n\n"
        "def upgrade():\n"
        "    op.create_table('t', op.column('id'))\n\n"
        "def downgrade():\n"
        "    op.drop_table('t')\n"
    )
    assert mg.scan_revision_file(path) == []


# --- CLI: check / sync-check ---------------------------------------------------


def _cli(root: Path, *args: str) -> int:
    return mg.main(["--root", str(root), *args])


def test_check_equal_passes(tmp_path):
    root = make_tree(tmp_path, {"r1": None, "r2": "r1"})
    assert (
        _cli(root, "--override-code-heads", "r2", "--override-db-heads", "r2", "check")
        == mg.EXIT_OK
    )


def test_check_behind_refuses_startup_but_sync_check_passes(tmp_path):
    root = make_tree(tmp_path, {"r1": None, "r2": "r1"})
    assert (
        _cli(root, "--override-code-heads", "r2", "--override-db-heads", "r1", "check")
        == mg.EXIT_PENDING
    )
    assert (
        _cli(root, "--override-code-heads", "r2", "--override-db-heads", "r1", "sync-check")
        == mg.EXIT_OK
    )


def test_check_inverted_refuses_both(tmp_path):
    root = make_tree(tmp_path, {"r1": None, "r2": "r1"})
    for cmd in ("check", "sync-check"):
        assert (
            _cli(root, "--override-code-heads", "r2", "--override-db-heads", "s16c1d2e3f4a5", cmd)
            == mg.EXIT_REFUSED
        )


def test_check_diverged_refuses(tmp_path):
    root = make_tree(tmp_path, {"r1": None, "r2": "r1", "r2b": "r1"})
    assert (
        _cli(root, "--override-code-heads", "r2", "--override-db-heads", "r2b", "check")
        == mg.EXIT_REFUSED
    )


def test_check_without_database_url_is_unknown(tmp_path, monkeypatch):
    root = make_tree(tmp_path, {"r1": None})
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert _cli(root, "check") == mg.EXIT_UNKNOWN


# --- CLI: precheck / apply ------------------------------------------------------


def test_precheck_blocks_destructive_pending(tmp_path):
    root = make_tree(
        tmp_path,
        {"r1": None, "r2": "r1"},
        bodies={"r2": "    op.drop_table('old')"},
    )
    assert (
        _cli(root, "--override-code-heads", "r2", "--override-db-heads", "r1", "precheck")
        == mg.EXIT_REFUSED
    )


def test_precheck_allows_safe_pending(tmp_path):
    root = make_tree(
        tmp_path,
        {"r1": None, "r2": "r1"},
        bodies={"r2": "    op.create_table('t2', sa.Column('id', sa.Integer))"},
    )
    assert (
        _cli(root, "--override-code-heads", "r2", "--override-db-heads", "r1", "precheck")
        == mg.EXIT_OK
    )


def test_apply_requires_confirm(tmp_path):
    root = make_tree(tmp_path, {"r1": None, "r2": "r1"})
    assert (
        _cli(root, "--override-code-heads", "r2", "--override-db-heads", "r1", "apply")
        == mg.EXIT_USAGE
    )


def test_apply_refuses_destructive_without_force(tmp_path):
    root = make_tree(
        tmp_path,
        {"r1": None, "r2": "r1"},
        bodies={"r2": "    op.drop_column('t', 'c')"},
    )
    assert (
        _cli(root, "--override-code-heads", "r2", "--override-db-heads", "r1", "apply", "--confirm")
        == mg.EXIT_REFUSED
    )


def test_apply_end_to_end_sqlite(tmp_path):
    db_file = tmp_path / "test.db"
    url = f"sqlite:///{db_file}"
    root = make_tree(
        tmp_path,
        {"r1": None, "r2": "r1"},
        bodies={"r2": "    op.create_table('t2', sa.Column('id', sa.Integer))"},
        db_url=url,
    )
    # Fresh DB: no alembic_version table yet -> behind, then apply, then equal.
    assert _cli(root, "--database-url", url, "sync-check") == mg.EXIT_OK
    assert _cli(root, "--database-url", url, "apply", "--confirm") == mg.EXIT_OK
    assert mg.db_heads(url) == {"r2"}
    assert _cli(root, "--database-url", url, "check") == mg.EXIT_OK
    # Idempotent: second apply is a no-op.
    assert _cli(root, "--database-url", url, "apply", "--confirm") == mg.EXIT_OK


def test_db_heads_reads_sqlite_version_table(tmp_path):
    db_file = tmp_path / "v.db"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
    conn.execute("INSERT INTO alembic_version VALUES ('r2')")
    conn.commit()
    conn.close()
    assert mg.db_heads(f"sqlite:///{db_file}") == {"r2"}


def test_db_heads_empty_on_fresh_sqlite(tmp_path):
    db_file = tmp_path / "fresh.db"
    sqlite3.connect(db_file).close()
    assert mg.db_heads(f"sqlite:///{db_file}") == set()


# --- P0-4 regression: the compose file must not auto-upgrade -------------------


def test_compose_api_command_uses_gate_not_auto_upgrade():
    compose = mg.repo_root() / "deploy" / "docker-compose-cftunnel.yml"
    text = compose.read_text(encoding="utf-8")
    assert "alembic upgrade heads" not in text
    assert "python -m hevi.db.migration_gate check" in text
