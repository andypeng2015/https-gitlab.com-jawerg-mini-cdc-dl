from abc import ABC
from pathlib import Path
from typing import Self

from duckdb import DuckDBPyConnection

from src.attachments import attach_postgres, attach_ducklake


class BaseQueryContainer(ABC):
    instance: Self | None = None
    base_path: Path = Path(__file__).parent / "queries"

    def __new__(cls, *args, **kwargs):
        if cls.instance is None:
            cls.instance = super(BaseQueryContainer, cls).__new__(cls)
        return cls.instance

    def __init__(self, ddb: DuckDBPyConnection):
        self.ddb = ddb


class DuckDBQueryContainer(BaseQueryContainer):
    def create_dl_cdc_table(self) -> None:
        query_path = self.base_path / "ddb" / "create_dl_cdc_table.sql"
        with attach_ducklake(conn=self.ddb):
            self.ddb.execute(query=query_path.read_text())

    def create_pg_columns_info(self) -> None:
        query_path = self.base_path / "ddb" / "create_pg_columns_info.sql"
        with attach_postgres(conn=self.ddb), attach_ducklake(conn=self.ddb):
            self.ddb.execute(query=query_path.read_text())

    def fetch_cdc_mini_batch(self) -> None:
        query_path = self.base_path / "ddb" / "fetch_cdc_mini_batch.sql"
        with attach_postgres(conn=self.ddb), attach_ducklake(conn=self.ddb):
            self.ddb.execute(query=query_path.read_text())

    def update_pg_columns_info(self) -> None:
        query_path = self.base_path / "ddb" / "update_pg_columns_info.sql"
        with attach_postgres(conn=self.ddb), attach_ducklake(conn=self.ddb):
            self.ddb.execute(query=query_path.read_text())

    def drop_cdc_old_table(self) -> None:
        with attach_postgres(conn=self.ddb):
            self.ddb.execute(query="DROP TABLE pg.audit.cdc_old")


class PostgresQueryContainer(BaseQueryContainer):
    def _pg_call(self, query: str) -> None:
        with attach_postgres(conn=self.ddb):
            self.ddb.execute(
                query="CALL postgres_execute('pg', ?)",
                parameters=(query,),
            )

    def cdc_table_switch(self) -> None:
        query_path = self.base_path / "pg" / "cdc_table_switch.sql"
        self._pg_call(query=query_path.read_text())

    def create_audit_schema(self) -> None:
        query_path = self.base_path / "pg" / "create_audit_schema.sql"
        self._pg_call(query=query_path.read_text())

    def create_cdc_triggers(self) -> None:
        query_path = self.base_path / "pg" / "create_cdc_triggers.sql"
        self._pg_call(query=query_path.read_text())


class QueryExecution:
    def __init__(self, ddb: DuckDBPyConnection):
        self.ddb = DuckDBQueryContainer(ddb=ddb)
        self.pg = PostgresQueryContainer(ddb=ddb)
