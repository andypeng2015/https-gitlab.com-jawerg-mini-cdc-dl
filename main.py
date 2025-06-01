import os
import textwrap
from functools import partial

import duckdb
from duckdb.duckdb import DuckDBPyConnection
from testcontainers.postgres import PostgresContainer

import time

import queries
from utils import attach_postgres, attach_ducklake


def timed_execution(
    conn_: DuckDBPyConnection, query: queries.PgQuery | queries.DlQuery
) -> None:
    start = time.perf_counter()
    if isinstance(query, queries.PgQuery):
        conn_.execute(query="CALL postgres_execute('pg', ?)", parameters=(query.query,))
    elif isinstance(query, queries.DlQuery):
        conn_.execute(query=query.query)
    else:
        raise ValueError("Query must be of type PgQuery or DlQuery")
    duration = time.perf_counter() - start

    print(f"{duration:.2f}s - {query.label}")


def load_audit_data_to_duckdb(conn_: DuckDBPyConnection) -> None:
    start = time.perf_counter()
    switch_statement = textwrap.dedent(
        """
        BEGIN;
        CREATE TABLE audit.cdc_new (LIKE audit.cdc INCLUDING ALL);
        ALTER TABLE audit.cdc RENAME TO cdc_old;
        ALTER TABLE audit.cdc_new RENAME TO cdc;
        COMMIT;
        """
    ).strip()
    conn_.execute(
        query="CALL postgres_execute('pg', ?)", parameters=(switch_statement,)
    )
    conn_.execute(
        textwrap.dedent(
            """
            INSERT INTO dl.cdc (
                cdc_uuid, cdc_ts, cdc_op, dl_ts, table_schema, table_name, data
            )
            SELECT 
                cdc_uuid, cdc_ts, cdc_op, now(), table_schema, table_name, data
            FROM pg.audit.cdc_old
            """
        ).strip()
    )
    conn_.execute("DROP TABLE pg.audit.cdc_old")

    n_rows = conn_.execute("SELECT count(*) FROM dl.cdc").fetchone()[0]
    print(
        f"{time.perf_counter() - start:.2f}s - Loaded audit data to DuckDB. "
        f"Total rows in dl.cdc: {n_rows}"
    )


if __name__ == "__main__":
    with PostgresContainer("postgres:17") as pg:
        # store the connection URL in order to be parsed by utils.
        os.environ["DATABASE_URL"] = pg.get_connection_url()

        with duckdb.connect(":memory:") as conn:
            attach_postgres(conn=conn)

            timed_exec = partial(timed_execution, conn_=conn)
            timed_exec(query=queries.pg_create_table)

            with open("ddl_audit.sql", "r") as f:
                timed_exec(
                    query=queries.PgQuery(label="Prepare audit schema", query=f.read())
                )

            attach_ducklake(conn=conn)
            timed_exec(query=queries.dl_create_table)

            timed_exec(query=queries.pg_insert)
            load_audit_data_to_duckdb(conn_=conn)

            timed_exec(query=queries.pg_update)
            load_audit_data_to_duckdb(conn_=conn)

            timed_exec(query=queries.pg_delete)
            load_audit_data_to_duckdb(conn_=conn)
