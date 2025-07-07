import os
from collections.abc import Generator
from pathlib import Path

import duckdb
import pytest
from duckdb import DuckDBPyConnection
from testcontainers.postgres import PostgresContainer

from tests.executives import QueryExecution


@pytest.fixture(scope="function")
def ddb(tmpdir: str) -> Generator[DuckDBPyConnection]:
    os.environ["DUCKLAKE_DATA_DIR"] = str(Path(tmpdir) / "dl")
    with PostgresContainer("postgres:17") as pg:
        os.environ["DATABASE_URL"] = pg.get_connection_url()
        with duckdb.connect(":memory:") as conn:
            qe = QueryExecution(ddb=conn)
            qe.pg.create_audit_schema()
            qe.pg.create_app_schema()
            qe.pg.create_cdc_triggers()
            qe.ddb.create_dl_cdc_table()
            yield conn
