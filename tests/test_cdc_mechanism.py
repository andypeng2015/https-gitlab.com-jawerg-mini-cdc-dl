import textwrap
from pathlib import Path
from typing import Generator

import duckdb
import pytest
from duckdb import DuckDBPyConnection
from duckdb import InvalidInputException

from src.utils import load_audit_data_to_duckdb
from src.attachments import attach_postgres, attach_ducklake


@pytest.fixture()
def prep_insert_statements(ddb: DuckDBPyConnection) -> Generator[DuckDBPyConnection]:
    statements = textwrap.dedent(
        """
        WITH
        insert_book AS (
            INSERT INTO app.book (title, published_at) 
            VALUES ('The First Book', '2023-01-01'), 
                   ('The Second Book', '2023-02-01')
            RETURNING id
        ),
        insert_author AS (
            INSERT INTO app.author (name)
            VALUES ('John Doe'), ('Jane Smith')
            RETURNING id
        )
        INSERT INTO app.book_author (author_id, book_id)
        SELECT book.id, author.id 
        FROM insert_book AS book, insert_author AS author
        """
    ).strip()
    with attach_postgres(conn=ddb):
        ddb.execute(query="CALL postgres_execute('pg', ?)", parameters=(statements,))
    load_audit_data_to_duckdb(conn=ddb)
    yield ddb


@pytest.fixture()
def prep_update_statements(
    prep_insert_statements: DuckDBPyConnection,
) -> Generator[DuckDBPyConnection]:
    ddb = prep_insert_statements
    statements = textwrap.dedent(
        """
        UPDATE app.book SET title = 'первая книга' WHERE title = 'The First Book';
        UPDATE app.author SET name = 'Джон Доу' WHERE name = 'John Doe';
        """
    ).strip()
    with attach_postgres(conn=ddb):
        ddb.execute(query="CALL postgres_execute('pg', ?)", parameters=(statements,))
    load_audit_data_to_duckdb(conn=ddb)
    yield ddb


@pytest.fixture()
def prep_delete_statements(
    prep_update_statements: DuckDBPyConnection,
) -> Generator[DuckDBPyConnection]:
    ddb = prep_update_statements
    statements = textwrap.dedent(
        """
        DELETE FROM app.book WHERE title = 'первая книга';
        DELETE FROM app.author WHERE name = 'Джон Доу';
        DELETE FROM app.book_author WHERE book_id IS NULL OR author_id IS NULL;
        """
    ).strip()
    with attach_postgres(conn=ddb):
        ddb.execute(query="CALL postgres_execute('pg', ?)", parameters=(statements,))
    load_audit_data_to_duckdb(conn=ddb)
    yield ddb


def test_transfer_inserts_from_postgres_to_duckdb(
    prep_insert_statements: DuckDBPyConnection,
) -> None:
    ddb = prep_insert_statements

    with attach_ducklake(conn=ddb):
        cdc_rows = ddb.execute("SELECT table_name, data FROM dl.cdc").fetchall()
    assert set(cdc_rows) == {
        ("book", '{"id": 1, "title": "The First Book", "published_at": "2023-01-01"}'),
        ("book", '{"id": 2, "title": "The Second Book", "published_at": "2023-02-01"}'),
        ("author", '{"id": 1, "name": "John Doe"}'),
        ("author", '{"id": 2, "name": "Jane Smith"}'),
        ("book_author", '{"id": 1, "book_id": 1, "author_id": 1}'),
        ("book_author", '{"id": 2, "book_id": 2, "author_id": 1}'),
        ("book_author", '{"id": 3, "book_id": 1, "author_id": 2}'),
        ("book_author", '{"id": 4, "book_id": 2, "author_id": 2}'),
    }


def test_transfer_updates_from_postgres_to_duckdb(
    prep_update_statements: DuckDBPyConnection,
) -> None:
    ddb = prep_update_statements

    with attach_ducklake(conn=ddb):
        cdc_rows = ddb.execute(
            "SELECT table_name, data FROM dl.cdc WHERE cdc_op = 'U'"
        ).fetchall()
    assert set(cdc_rows) == {
        ("book", '{"id": 1, "title": "первая книга", "published_at": "2023-01-01"}'),
        ("author", '{"id": 1, "name": "Джон Доу"}'),
    }


def test_transfer_deletes_from_postgres_to_duckdb(
    prep_delete_statements: DuckDBPyConnection,
) -> None:
    ddb = prep_delete_statements

    with attach_ducklake(conn=ddb):
        cdc_rows = ddb.execute(
            "SELECT table_name, data FROM dl.cdc WHERE cdc_op = 'D'"
        ).fetchall()
    assert set(cdc_rows) == {
        ("book", '{"id": 1, "title": "первая книга", "published_at": "2023-01-01"}'),
        ("author", '{"id": 1, "name": "Джон Доу"}'),
        ("book_author", '{"id": 1, "book_id": 1, "author_id": 1}'),
        ("book_author", '{"id": 2, "book_id": 2, "author_id": 1}'),
        ("book_author", '{"id": 3, "book_id": 1, "author_id": 2}'),
    }


def test_ducklake_snapshots(prep_delete_statements: DuckDBPyConnection) -> None:
    ddb = prep_delete_statements

    with attach_ducklake(conn=ddb):
        dl_table_file_counts = ddb.execute(
            textwrap.dedent(
                """
                SELECT data_file_id, record_count
                FROM __ducklake_metadata_dl.dl.ducklake_data_file AS ddf
                JOIN __ducklake_metadata_dl.dl.ducklake_table AS dt USING (table_id)
                WHERE dt.table_name = 'cdc'
                """
            ).strip()
        ).fetchall()
        assert set(dl_table_file_counts) == {(0, 8), (1, 2), (2, 5)}

        # Note: The audit.cdc is an append-only table, thus it's correct that we
        # only see insertions, although we performed updates and deletes.
        snapshots = ddb.execute(
            "FROM dl.snapshots() SELECT snapshot_id, schema_version, changes"
        ).fetchall()
        assert snapshots == [
            (0, 0, {"schemas_created": ["main"]}),
            (1, 1, {"tables_created": ["main.cdc"]}),
            (2, 1, {"tables_inserted_into": ["1"]}),
            (3, 1, {"tables_inserted_into": ["1"]}),
            (4, 1, {"tables_inserted_into": ["1"]}),
        ]


def test_encryption(tmpdir: str, prep_insert_statements: DuckDBPyConnection) -> None:
    ddb = prep_insert_statements

    with attach_ducklake(conn=ddb):
        results = (
            ddb.execute(
                textwrap.dedent(
                    """
                SELECT path, encryption_key
                FROM __ducklake_metadata_dl.dl.ducklake_data_file
                WHERE data_file_id = 0 
                """
                ).strip()
            )
            .arrow()
            .to_pylist()
        )
        assert len(results) == 1
        result = results[0]
        assert result.get("encryption_key") is not None

    # Now try to read the parquet file with another DuckDB instance, in order to
    # check that the encryption key is required.
    with duckdb.connect(":memory:") as dbb_read:
        try:
            file_path = Path(tmpdir) / "dl" / "main" / "cdc" / result["path"]
            dbb_read.execute(f"DESCRIBE SELECT * FROM '{file_path}'")
        except InvalidInputException as e:
            assert str(e).endswith("is encrypted, but 'encryption_config' was not set")
