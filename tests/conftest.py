import os
from collections.abc import Generator
from pathlib import Path

import duckdb
import pytest
from duckdb import DuckDBPyConnection
from testcontainers.postgres import PostgresContainer

from src.utils import attach_postgres, attach_ducklake
from src.models import QueryContainer as SrcQueryContainer
from tests.models import QueryContainer as TstQueryContainer


@pytest.fixture(scope="function")
def ddb(tmpdir: str) -> Generator[DuckDBPyConnection]:
    os.environ["DUCKLAKE_DATA_DIR"] = str(Path(tmpdir) / "dl")
    with PostgresContainer("postgres:17") as pg:
        os.environ["DATABASE_URL"] = pg.get_connection_url()
        with duckdb.connect(":memory:") as conn:
            with attach_postgres(conn=conn):
                # assemble queries for test base via QueryContainers
                src_qc = SrcQueryContainer()
                tgt_qc = TstQueryContainer()
                pg_queries = ";\n\n".join(
                    [
                        src_qc.pg.create_audit_schema,
                        tgt_qc.pg.create_app_schema,
                        src_qc.pg.create_cdc_triggers,
                    ]
                )
                conn.execute(
                    query="CALL postgres_execute('pg', ?)", parameters=(pg_queries,)
                )
            with attach_ducklake(conn=conn):
                conn.execute(query=src_qc.ddb.create_dl_cdc_table)

            yield conn
