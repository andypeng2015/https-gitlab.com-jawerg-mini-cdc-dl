import os
import textwrap
from pathlib import Path

from duckdb.duckdb import DuckDBPyConnection
import re


def derive_pg_credentials() -> str:
    pattern = re.compile(
        r"postgresql\+psycopg2://(?P<user>[^:]+):(?P<password>[^@]+)@(?P<host>[^:]+):(?P<port>\d+)/(?P<dbname>[^/]+)"
    )
    match = pattern.match(os.getenv("DATABASE_URL", ""))
    if match:
        components = match.groupdict()
        result = (
            f"host={components['host']} "
            f"port={components['port']} "
            f"dbname={components['dbname']} "
            f"user={components['user']} "
            f"password={components['password']}"
        )
        return result
    else:
        raise ValueError("DATABASE_URL does not match expected format.")


def attach_postgres(conn: DuckDBPyConnection) -> None:
    conn.execute("INSTALL postgres")
    conn.execute(f"ATTACH '{derive_pg_credentials()}' AS pg (TYPE postgres)")


def attach_ducklake(conn: DuckDBPyConnection, directory: Path = Path("dl")):
    conn.execute(
        ";".join(
            [
                "INSTALL ducklake",
                "INSTALL postgres",
                textwrap.dedent(
                    f"""
                    ATTACH 'ducklake:postgres:{derive_pg_credentials()}' AS dl (
                        DATA_PATH '{directory.absolute()}',
                        METADATA_SCHEMA 'dl'
                    )
                """
                ).strip(),
            ]
        )
    )
