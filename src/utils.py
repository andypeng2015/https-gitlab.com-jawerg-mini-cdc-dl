import os
import textwrap
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from duckdb import DuckDBPyConnection
import re

from src.models import QueryContainer

QueryDict = dict[str, dict[str, str] | str]


def queries_as_dict(base_path: Path, queries: dict | None = None) -> QueryDict:
    queries = queries or {}
    for item in base_path.iterdir():
        if item.is_dir() and item.rglob("*.sql"):
            queries[item.stem] = queries_as_dict(base_path=item, queries=queries)
        elif item.is_file() and item.suffix == ".sql":
            with open(item, "r") as file:
                queries[item.stem] = file.read()
    return queries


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
    qc = QueryContainer()
    with attach_postgres(conn):
        conn.execute(
            query="CALL postgres_execute('pg', ?)",
            parameters=(qc.pg.cdc_table_switch,),
        )
        with attach_ducklake(conn):
            conn.execute(query=qc.ddb.fetch_cdc_mini_batch)
        conn.execute("DROP TABLE pg.audit.cdc_old")


def create_pg_schema_infos(conn: DuckDBPyConnection) -> None:
    with attach_postgres(conn), attach_ducklake(conn):
        qc = QueryContainer()
        conn.execute(query=qc.ddb.create_pg_columns_info)


def update_pg_schema_infos(conn: DuckDBPyConnection) -> None:
    with attach_postgres(conn), attach_ducklake(conn):
        qc = QueryContainer()
        conn.execute(query=qc.ddb.update_pg_columns_info)
