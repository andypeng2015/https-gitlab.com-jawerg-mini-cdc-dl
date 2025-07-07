from pathlib import Path

from duckdb import DuckDBPyConnection

from src.executives import PostgresQueryContainer, DuckDBQueryContainer


class TstPostgresQueryContainer(PostgresQueryContainer):
    test_path: Path = Path(__file__).parent / "queries"

    def create_app_schema(self) -> None:
        query_path = self.test_path / "pg" / "create_app_schema.sql"
        self._pg_call(query=query_path.read_text())


class QueryExecution:
    def __init__(self, ddb: DuckDBPyConnection):
        self.ddb = DuckDBQueryContainer(ddb=ddb)
        self.pg = TstPostgresQueryContainer(ddb=ddb)
