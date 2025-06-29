import textwrap
from typing import Generator

import pytest
from duckdb.duckdb import DuckDBPyConnection

from src.utils import load_audit_data_to_duckdb, attach_postgres, attach_ducklake


@pytest.fixture()
def prep_insert_statements(ddb: DuckDBPyConnection) -> Generator[DuckDBPyConnection]:
    statements = textwrap.dedent(
        """
        WITH
        insert_book AS (
            INSERT INTO app.book (title, published_at) 
            VALUES ('Book One', '2023-01-01'), ('Book Two', '2023-02-01')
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
    yield ddb


def test_transfer_from_postgres_to_duckdb(
    prep_insert_statements: DuckDBPyConnection,
) -> None:
    ddb = prep_insert_statements
    load_audit_data_to_duckdb(conn=ddb)

    with attach_ducklake(conn=ddb):
        cdc_rows = ddb.execute("SELECT table_name, data FROM dl.cdc").fetchall()
    assert set(cdc_rows) == {
        ("book", '{"id": 1, "title": "Book One", "published_at": "2023-01-01"}'),
        ("book", '{"id": 2, "title": "Book Two", "published_at": "2023-02-01"}'),
        ("author", '{"id": 1, "name": "John Doe"}'),
        ("author", '{"id": 2, "name": "Jane Smith"}'),
        ("book_author", '{"id": 1, "book_id": 1, "author_id": 1}'),
        ("book_author", '{"id": 2, "book_id": 2, "author_id": 1}'),
        ("book_author", '{"id": 3, "book_id": 1, "author_id": 2}'),
        ("book_author", '{"id": 4, "book_id": 2, "author_id": 2}'),
    }
