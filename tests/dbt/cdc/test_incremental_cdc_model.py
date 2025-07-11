import os
import subprocess
import textwrap
from collections.abc import Generator

import duckdb
import pytest
from _pytest.tmpdir import TempPathFactory
from duckdb import DuckDBPyConnection
from testcontainers.postgres import PostgresContainer

from tests.attachments import (
    derive_pg_port,
    derive_pg_credentials,
    attach_postgres,
    attach_ducklake,
)
from tests.executives import PostgresQueryExecution


@pytest.fixture(scope="module")
def pg(tmp_path_factory: TempPathFactory) -> Generator[PostgresContainer]:
    tmp_dl_path = tmp_path_factory.mktemp("dl")
    with PostgresContainer("postgres:17") as pg:
        os.environ["DATABASE_URL"] = pg.get_connection_url()

        # set environment variables that will be used to create the postgres
        # secret in DuckDB.
        os.environ["DDB_PG_HOST"] = pg.get_container_host_ip()
        os.environ["DDB_PG_PORT"] = derive_pg_port(pg=pg)
        os.environ["DDB_PG_USERNAME"] = pg.POSTGRES_USER
        os.environ["DDB_PG_PASSWORD"] = pg.POSTGRES_PASSWORD
        os.environ["DDB_PG_DATABASE"] = pg.POSTGRES_DB

        os.environ["DDB_DL_DATA_PATH"] = str(tmp_dl_path)

        # generate the relevant table in Postgres via DuckDB.
        with duckdb.connect(":memory:") as conn:
            pg_creds = derive_pg_credentials(pg=pg)
            conn.execute(f"ATTACH '{pg_creds}' AS pg (TYPE postgres)")
            pqe = PostgresQueryExecution(ddb=conn)
            pqe.create_audit_schema()
            pqe.create_app_schema()
            pqe.create_cdc_triggers()

        yield pg


@pytest.fixture(scope="module")
def ddb(pg: PostgresContainer) -> Generator[DuckDBPyConnection]:
    with duckdb.connect(":memory:") as conn:
        with attach_postgres(conn=conn, pg=pg):
            with attach_ducklake(conn=conn, pg=pg):
                yield conn


def prep_insert_statements(ddb: DuckDBPyConnection) -> None:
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
    ddb.execute(query="CALL postgres_execute('pg', ?)", parameters=(statements,))


def prep_update_statements(ddb: DuckDBPyConnection) -> None:
    statements = textwrap.dedent(
        """
        UPDATE app.book SET title = 'первая книга' WHERE title = 'The First Book';
        UPDATE app.author SET name = 'Джон Доу' WHERE name = 'John Doe';
        """
    ).strip()
    ddb.execute(query="CALL postgres_execute('pg', ?)", parameters=(statements,))


def prep_delete_statements(ddb: DuckDBPyConnection) -> None:
    statements = textwrap.dedent(
        """
        DELETE FROM app.book WHERE title = 'первая книга';
        DELETE FROM app.author WHERE name = 'Джон Доу';
        DELETE FROM app.book_author WHERE book_id IS NULL OR author_id IS NULL;
        """
    ).strip()
    ddb.execute(query="CALL postgres_execute('pg', ?)", parameters=(statements,))


def dbt_run() -> subprocess.CompletedProcess:
    cmd = (
        "dbt run "
        "--project-dir dbt "
        "--profiles-dir tests/dbt "
        "--select fetch_pg_cdc_batch "
    )
    return subprocess.run(cmd.split(" "), check=False, capture_output=True, text=True)


def validate_insert_cdc_rows(ddb: DuckDBPyConnection) -> None:
    insert_cdc_rows = ddb.execute(
        "SELECT table_name, data FROM dl.cdc WHERE cdc_op = 'I' ORDER BY table_name, data"
    ).fetchall()
    assert insert_cdc_rows == [
        ("author", '{"id": 1, "name": "John Doe"}'),
        ("author", '{"id": 2, "name": "Jane Smith"}'),
        ("book", '{"id": 1, "title": "The First Book", "published_at": "2023-01-01"}'),
        ("book", '{"id": 2, "title": "The Second Book", "published_at": "2023-02-01"}'),
        ("book_author", '{"id": 1, "book_id": 1, "author_id": 1}'),
        ("book_author", '{"id": 2, "book_id": 2, "author_id": 1}'),
        ("book_author", '{"id": 3, "book_id": 1, "author_id": 2}'),
        ("book_author", '{"id": 4, "book_id": 2, "author_id": 2}'),
    ]


def validate_update_cdc_rows(ddb: DuckDBPyConnection) -> None:
    update_cdc_rows = ddb.execute(
        "SELECT table_name, data FROM dl.cdc WHERE cdc_op = 'U' ORDER BY table_name, data"
    ).fetchall()
    assert update_cdc_rows == [
        ("author", '{"id": 1, "name": "Джон Доу"}'),
        ("book", '{"id": 1, "title": "первая книга", "published_at": "2023-01-01"}'),
    ]


def validate_delete_cdc_rows(ddb: DuckDBPyConnection) -> None:
    delete_cdc_rows = ddb.execute(
        "SELECT table_name, data FROM dl.cdc WHERE cdc_op = 'D' ORDER BY table_name, data"
    ).fetchall()
    assert delete_cdc_rows == [
        ("author", '{"id": 1, "name": "Джон Доу"}'),
        ("book", '{"id": 1, "title": "первая книга", "published_at": "2023-01-01"}'),
        ("book_author", '{"id": 1, "book_id": 1, "author_id": 1}'),
        ("book_author", '{"id": 2, "book_id": 2, "author_id": 1}'),
        ("book_author", '{"id": 3, "book_id": 1, "author_id": 2}'),
    ]


@pytest.mark.usefixtures("pg", "ddb")
class TestIncrementalChangeDataCaptureModel:
    def test_010_insert_batch_dbt_run(self, ddb):
        prep_insert_statements(ddb)
        result = dbt_run()
        assert result.returncode == 0, result.stdout + "\n\n" + result.stderr

    def test_011_new_insert_batch_rows(self, ddb):
        validate_insert_cdc_rows(ddb)

    def test_020_update_batch_dbt_run(self, ddb):
        prep_update_statements(ddb)
        result = dbt_run()
        assert result.returncode == 0, result.stdout + "\n\n" + result.stderr

    def test_021_new_update_batch_rows(self, ddb):
        validate_update_cdc_rows(ddb)

    def test_022_unchanged_insert_batch_rows(self, ddb):
        validate_insert_cdc_rows(ddb)  # must remain unchanged

    def test_030_delete_batch_dbt_run(self, ddb):
        prep_delete_statements(ddb)
        result = dbt_run()
        assert result.returncode == 0, result.stdout + "\n\n" + result.stderr

    def test_031_new_delete_batch_rows(self, ddb):
        validate_delete_cdc_rows(ddb)

    def test_032_unchanged_insert_batch_rows(self, ddb):
        validate_insert_cdc_rows(ddb)  # must remain unchanged

    def test_033_unchanged_update_batch_rows(self, ddb):
        validate_update_cdc_rows(ddb)  # must remain unchanged

    def test_040_validate_table_file_counts(self, ddb):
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

    def test_050_validate_snapshots(self, ddb):
        # Note, the audit.cdc is an append-only table, thus it's correct that we
        # only see insertions, although we performed updates and deletes.
        snapshots = ddb.execute(
            "FROM dl.snapshots() SELECT snapshot_id, schema_version, changes ORDER BY snapshot_id"
        ).fetchall()
        assert snapshots == [
            (0, 0, {"schemas_created": ["main"]}),
            (1, 1, {"tables_created": ["main.cdc"], "tables_inserted_into": ["1"]}),
            (2, 1, {"tables_inserted_into": ["1"]}),
            (3, 1, {"tables_inserted_into": ["1"]}),
        ]

    def test_060_validate_encryption_key(self, ddb: DuckDBPyConnection) -> None:
        results = ddb.execute(
            "SELECT encryption_key FROM __ducklake_metadata_dl.dl.ducklake_data_file"
        ).fetchall()
        for row in results:
            assert row[0] is not None, "Encryption key should be set for all files."

    def test_070_validate_file_is_encrypted(self, ddb: DuckDBPyConnection) -> None:
        results = ddb.execute(
            textwrap.dedent(
                """
                SELECT dm.value || 'main/' || 'cdc/' || path AS pq_path
                FROM __ducklake_metadata_dl.dl.ducklake_data_file as ddf,
                     __ducklake_metadata_dl.dl.ducklake_metadata as dm
                WHERE dm.key = 'data_path'
                """
            ).strip()
        ).fetchall()

        # Now try to read the parquet file with another DuckDB instance, to
        # check that the encryption key is required.
        with duckdb.connect(":memory:") as dbb_read:
            for row in results:
                try:
                    dbb_read.execute(f"DESCRIBE SELECT * FROM '{row[0]}'")
                except duckdb.InvalidInputException as e:
                    assert str(e).endswith(
                        "is encrypted, but 'encryption_config' was not set"
                    )
