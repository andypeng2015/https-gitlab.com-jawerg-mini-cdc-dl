import os
import re
import textwrap
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from duckdb import DuckDBPyConnection
from testcontainers.postgres import PostgresContainer


def derive_pg_credentials(pg: PostgresContainer) -> str:
    pattern = re.compile(
        r"postgresql\+psycopg2://(?P<user>[^:]+):(?P<password>[^@]+)@(?P<host>[^:]+):(?P<port>\d+)/(?P<dbname>[^/]+)"
    )
    match = pattern.match(pg.get_connection_url())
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


def derive_pg_port(pg: PostgresContainer) -> str:
    pattern = re.compile(r"@[^:]+:(?P<port>\d+)/")
    match = pattern.search(pg.get_connection_url())
    if match:
        return match.group(1)
    else:
        raise ValueError("Port not found in DATABASE_URL.")


@contextmanager
def attach_postgres(conn: DuckDBPyConnection, pg: PostgresContainer) -> Generator[None]:
    conn.execute("INSTALL postgres")
    conn.execute(f"ATTACH '{derive_pg_credentials(pg=pg)}' AS pg (TYPE postgres)")
    yield
    conn.execute("DETACH pg")


@contextmanager
def attach_ducklake(conn: DuckDBPyConnection, pg: PostgresContainer) -> Generator[None]:
    directory = Path(os.getenv("DDB_DL_DATA_PATH", "/tmp/dl"))
    conn.execute(
        ";".join(
            [
                "INSTALL ducklake",
                "INSTALL postgres",
                textwrap.dedent(
                    f"""
                    ATTACH 'ducklake:postgres:{derive_pg_credentials(pg=pg)}' AS dl (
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
