import logging

import pytest


def _catalog():
    from app.schema_guard import RevisionCatalog

    return RevisionCatalog(
        ordered_revisions=("0001", "0002", "0003"),
        down_revisions={
            "0001": (),
            "0002": ("0001",),
            "0003": ("0002",),
        },
        heads=frozenset({"0003"}),
    )


def test_guard_starts_when_database_matches_build_head(caplog):
    from app.schema_guard import SchemaAction, check_schema_state

    with caplog.at_level(logging.INFO, logger="app.schema_guard"):
        result = check_schema_state({"0003"}, _catalog())

    assert result.action is SchemaAction.START
    assert result.pending_revisions == ()
    assert "database revision == build head (0003); starting application" in caplog.text


def test_guard_warns_and_starts_when_database_revision_is_unknown(caplog):
    from app.schema_guard import SchemaAction, check_schema_state

    with caplog.at_level(logging.WARNING, logger="app.schema_guard"):
        result = check_schema_state({"0004"}, _catalog())

    assert result.action is SchemaAction.START
    assert result.unknown_revisions == ("0004",)
    assert "UNKNOWN TO THIS BUILD" in caplog.text
    assert "starting application under the N-1 compatibility guarantee" in caplog.text


def test_guard_refuses_when_database_is_behind_and_names_pending_revisions(caplog):
    from app.schema_guard import SchemaBehindError, check_schema_state

    with (
        caplog.at_level(logging.ERROR, logger="app.schema_guard"),
        pytest.raises(SchemaBehindError, match=r"pending revisions: 0002, 0003"),
    ):
        check_schema_state({"0001"}, _catalog())

    assert "REFUSING TO START" in caplog.text
    assert "0002, 0003" in caplog.text


# ---------------------------------------------------------------------------
# sync_database_url: the one rule Alembic and the boot guard share
# ---------------------------------------------------------------------------


def test_sync_url_rewrites_the_apps_async_url_to_psycopg2():
    from app.schema_guard import sync_database_url

    assert (
        sync_database_url("postgresql+asyncpg://u:pw@db:5432/rental")
        == "postgresql+psycopg2://u:pw@db:5432/rental"
    )


def test_sync_url_names_psycopg2_when_the_url_names_no_driver():
    """SQLAlchemy 2.1 defaults a bare postgresql:// URL to psycopg (version 3),
    which this project does not install. Naming psycopg2 keeps 2.0's behaviour,
    and covers Alembic's built-in fallback URL when DATABASE_URL is unset."""
    from app.schema_guard import sync_database_url

    assert (
        sync_database_url("postgresql://u:pw@localhost:5432/rental")
        == "postgresql+psycopg2://u:pw@localhost:5432/rental"
    )


def test_sync_url_leaves_an_already_sync_url_alone():
    from app.schema_guard import sync_database_url

    url = "postgresql+psycopg2://u:pw@db:5432/rental"
    assert sync_database_url(url) == url


def test_sync_url_leaves_a_non_postgres_url_alone():
    from app.schema_guard import sync_database_url

    assert sync_database_url("sqlite:///tmp/rental.db") == "sqlite:///tmp/rental.db"


def test_sync_url_result_makes_create_engine_import_psycopg2():
    """create_engine imports the DBAPI eagerly, so a URL that names no driver
    raises ModuleNotFoundError: psycopg here rather than at the first query."""
    from sqlalchemy import create_engine

    from app.schema_guard import sync_database_url

    engine = create_engine(sync_database_url("postgresql://u:pw@db:5432/rental"))
    try:
        assert engine.dialect.driver == "psycopg2"
    finally:
        engine.dispose()
