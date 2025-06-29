import os
from collections.abc import Generator
from pathlib import Path

import duckdb
import pytest
from duckdb import DuckDBPyConnection
from testcontainers.postgres import PostgresContainer

from src.utils import attach_postgres, attach_ducklake


@pytest.fixture(scope="function")
def ddb(tmpdir: str) -> Generator[DuckDBPyConnection]:
    os.environ["DUCKLAKE_DATA_DIR"] = str(Path(tmpdir) / "dl")
    with PostgresContainer("postgres:17") as pg:
        os.environ["DATABASE_URL"] = pg.get_connection_url()
        with duckdb.connect(":memory:") as conn:
            with open("tests/queries/postgres.sql") as pg_queries:
                with attach_postgres(conn=conn):
                    conn.execute(
                        query="CALL postgres_execute('pg', ?)",
                        parameters=(pg_queries.read(),),
                    )
            with open("tests/queries/ducklake.sql") as dl_queries:
                with attach_ducklake(conn=conn):
                    conn.execute(query=dl_queries.read())

            yield conn
