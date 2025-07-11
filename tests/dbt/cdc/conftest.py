import os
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
