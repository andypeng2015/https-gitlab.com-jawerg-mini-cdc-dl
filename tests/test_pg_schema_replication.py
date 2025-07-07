import textwrap

import pytest
from duckdb import DuckDBPyConnection

from src.utils import (
    create_pg_schema_infos,
    update_pg_schema_infos,
)
from src.attachments import attach_postgres, attach_ducklake


@pytest.fixture()
def alter_pg_schema(ddb: DuckDBPyConnection) -> DuckDBPyConnection:
    # fetch an initial version of the schema.
    create_pg_schema_infos(conn=ddb)

    alter_statement = textwrap.dedent(
        """
        ALTER TABLE app.book
            ALTER COLUMN published_at SET DATA TYPE timestamp,
            ADD COLUMN summary TEXT,
            DROP COLUMN title
        """
    ).strip()
    with attach_postgres(conn=ddb):
        ddb.execute(
            query="CALL postgres_execute('pg', ?)",
            parameters=(alter_statement,),
        )
    return ddb


def test_pg_schema_replication(ddb: DuckDBPyConnection) -> None:
    create_pg_schema_infos(conn=ddb)
    with attach_ducklake(conn=ddb):
        data = ddb.execute(
            textwrap.dedent(
                """
                FROM dl.pg_columns_info
                SELECT table_schema, table_name, column_name, data_type
                WHERE table_schema = 'app'
                """
            ).strip()
        ).fetchall()

    assert set(data) == {
        ("app", "author", "id", "bigint"),
        ("app", "author", "name", "text"),
        ("app", "book", "id", "bigint"),
        ("app", "book", "title", "text"),
        ("app", "book", "published_at", "date"),
        ("app", "book_author", "id", "bigint"),
        ("app", "book_author", "book_id", "bigint"),
        ("app", "book_author", "author_id", "bigint"),
    }


def test_pg_schema_alteration(
    ddb: DuckDBPyConnection, alter_pg_schema: DuckDBPyConnection
) -> None:
    update_pg_schema_infos(conn=ddb)
    with attach_ducklake(conn=ddb):
        data = ddb.execute(
            textwrap.dedent(
                """
                FROM ducklake_table_changes('dl', 'main', 'pg_columns_info', 3, 3)
                SELECT change_type, table_name, column_name, data_type
                """
            ).strip()
        ).fetchall()
    assert set(data) == {
        ("delete", "book", "title", "text"),
        ("delete", "book", "published_at", "date"),
        ("insert", "book", "summary", "text"),
        ("insert", "book", "published_at", "timestamp without time zone"),
    }
