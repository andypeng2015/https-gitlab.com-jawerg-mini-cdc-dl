import os
import re
import textwrap
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from duckdb import DuckDBPyConnection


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
