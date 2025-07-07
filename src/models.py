from abc import ABC
from functools import cached_property
from pathlib import Path
from typing import Self


class BaseQueryContainer(ABC):
    instance: Self | None = None
    base_path: Path = Path(__file__).parent / "queries"

    def __new__(cls, *args, **kwargs):
        if cls.instance is None:
            cls.instance = super(BaseQueryContainer, cls).__new__(cls)
        return cls.instance


class DuckDBQueryContainer(BaseQueryContainer):
    @cached_property
    def create_dl_cdc_table(self) -> str:
        return (self.base_path / "ddb" / "create_dl_cdc_table.sql").read_text()

    @cached_property
    def create_pg_columns_info(self) -> str:
        return (self.base_path / "ddb" / "create_pg_columns_info.sql").read_text()

    @cached_property
    def fetch_cdc_mini_batch(self) -> str:
        return (self.base_path / "ddb" / "fetch_cdc_mini_batch.sql").read_text()

    @cached_property
    def update_pg_columns_info(self) -> str:
        return (self.base_path / "ddb" / "update_pg_columns_info.sql").read_text()


class PostgresQueryContainer(BaseQueryContainer):
    @cached_property
    def cdc_table_switch(self) -> str:
        return (self.base_path / "pg" / "cdc_table_switch.sql").read_text()

    @cached_property
    def create_audit_schema(self) -> str:
        return (self.base_path / "pg" / "create_audit_schema.sql").read_text()

    @cached_property
    def create_cdc_triggers(self) -> str:
        return (self.base_path / "pg" / "create_cdc_triggers.sql").read_text()


class QueryContainer:
    ddb = DuckDBQueryContainer()
    pg = PostgresQueryContainer()
