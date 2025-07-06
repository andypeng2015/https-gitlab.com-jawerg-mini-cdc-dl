import os
import textwrap
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from duckdb import DuckDBPyConnection
import re


def derive_pg_credentials() -> str:
    pattern = re.compile(
        r"postgresql\+psycopg2://(?P<user>[^:]+):(?P<password>[^@]+)@(?P<host>[^:]+):(?P<port>\d+)/(?P<dbname>[^/]+)"
    )
    match = pattern.match(os.getenv("DATABASE_URL", ""))
    if match:
        components = match.groupdict()
        return (
            f"host={components['host']} "
            f"port={components['port']} "
            f"dbname={components['dbname']} "
            f"user={components['user']} "
            f"password={components['password']}"
        )
    else:
        raise ValueError("DATABASE_URL does not match expected format.")


@contextmanager
def attach_postgres(conn: DuckDBPyConnection) -> Generator[None]:
    conn.execute("INSTALL postgres")
    conn.execute(f"ATTACH '{derive_pg_credentials()}' AS pg (TYPE postgres)")
    yield
    conn.execute("DETACH pg")


@contextmanager
def attach_ducklake(conn: DuckDBPyConnection) -> Generator[None]:
    directory = Path(os.getenv("DUCKLAKE_DATA_DIR", "/tmp/dl"))
    conn.execute(
        ";".join(
            [
                "INSTALL ducklake",
                "INSTALL postgres",
                textwrap.dedent(
                    f"""
                    ATTACH 'ducklake:postgres:{derive_pg_credentials()}' AS dl (
                        DATA_PATH '{directory.absolute()}',
                        METADATA_SCHEMA 'dl',
                        ENCRYPTED
                    )
                """
                ).strip(),
            ]
        )
    )
    yield
    conn.execute("DETACH dl")


def load_audit_data_to_duckdb(conn: DuckDBPyConnection) -> None:
    switch_statement = textwrap.dedent(
        """
        BEGIN;
        CREATE TABLE audit.cdc_new (LIKE audit.cdc INCLUDING ALL);
        ALTER TABLE audit.cdc RENAME TO cdc_old;
        ALTER TABLE audit.cdc_new RENAME TO cdc;
        COMMIT;
        """
    ).strip()
    with attach_postgres(conn):
        conn.execute(
            query="CALL postgres_execute('pg', ?)", parameters=(switch_statement,)
        )
        with attach_ducklake(conn):
            conn.execute(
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
        conn.execute("DROP TABLE pg.audit.cdc_old")


def create_pg_schema_infos(conn: DuckDBPyConnection) -> None:
    with attach_postgres(conn), attach_ducklake(conn):
        conn.execute(
            textwrap.dedent(
                """
                CREATE TABLE dl.pg_columns_info AS 
                FROM pg.information_schema.columns
                WHERE table_schema = 'app'
                ORDER BY table_catalog, table_schema, table_name, ordinal_position
                """
            ).strip()
        )


def update_pg_schema_infos(conn: DuckDBPyConnection) -> None:
    with attach_postgres(conn), attach_ducklake(conn):
        conn.execute(
            textwrap.dedent(
                """
                BEGIN TRANSACTION;
                
                -- D/ remove columns that are no longer in the postgres schemas.
                DELETE FROM dl.pg_columns_info 
                WHERE (table_schema, table_name, column_name) NOT IN (
                    SELECT table_schema, table_name, column_name
                    FROM pg.information_schema.columns
                    WHERE table_schema = 'app'
                );
                
                -- U/ remove columns that have been altered in postgres.
                WITH altered_columns AS (
                    SELECT * 
                    FROM pg.information_schema.columns
                    WHERE table_schema = 'app'
                    EXCEPT 
                    SELECT * 
                    FROM dl.pg_columns_info
                )
                DELETE FROM dl.pg_columns_info 
                WHERE (table_schema, table_name, column_name) IN (
                    SELECT table_schema, table_name, column_name
                    FROM altered_columns
                );
                
                -- I/ now insert everything that is not present.
                INSERT INTO dl.pg_columns_info
                SELECT * 
                FROM pg.information_schema.columns
                WHERE table_schema = 'app'
                EXCEPT 
                SELECT * FROM dl.pg_columns_info
                ORDER BY table_catalog, table_schema, table_name, ordinal_position;
                
                
                COMMIT TRANSACTION;
                """
            ).strip()
        )
