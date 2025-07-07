from abc import ABC
from functools import cached_property
from pathlib import Path

from src.models import BaseQueryContainer


class TstBaseQueryContainer(BaseQueryContainer, ABC):
    base_path: Path = Path(__file__).parent / "queries"


class PostgresQueryContainer(TstBaseQueryContainer):
    @cached_property
    def create_app_schema(self) -> str:
        return (self.base_path / "pg" / "create_app_schema.sql").read_text()


class QueryContainer:
    pg = PostgresQueryContainer()
