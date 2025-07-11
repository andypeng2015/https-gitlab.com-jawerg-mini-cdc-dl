from pathlib import Path
from typing import Self

from duckdb import DuckDBPyConnection


class PostgresQueryExecution:
    instance: Self | None = None
    base_path: Path = Path(__file__).parent / "queries"

    def __new__(cls, *args, **kwargs):
        if cls.instance is None:
            cls.instance = super(PostgresQueryExecution, cls).__new__(cls)
        return cls.instance

    def __init__(self, ddb: DuckDBPyConnection) -> None:
        self.ddb = ddb

    def _pg_call(self, query: str) -> None:
        self.ddb.execute(
            query="CALL postgres_execute('pg', ?)",
            parameters=(query,),
        )

    def create_audit_schema(self) -> None:
        query_path = self.base_path / "pg" / "create_audit_schema.sql"
        self._pg_call(query=query_path.read_text())

    def create_cdc_triggers(self) -> None:
        query_path = self.base_path / "pg" / "create_cdc_triggers.sql"
        self._pg_call(query=query_path.read_text())

    def create_app_schema(self) -> None:
        query_path = self.base_path / "pg" / "create_app_schema.sql"
        self._pg_call(query=query_path.read_text())
