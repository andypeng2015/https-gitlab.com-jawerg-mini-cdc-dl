from duckdb import DuckDBPyConnection

from src.executives import QueryExecution


def load_audit_data_to_duckdb(conn: DuckDBPyConnection) -> None:
    qc = QueryExecution(ddb=conn)
    qc.pg.cdc_table_switch()
    qc.ddb.fetch_cdc_mini_batch()
    qc.ddb.drop_cdc_old_table()


def create_pg_schema_infos(conn: DuckDBPyConnection) -> None:
    qc = QueryExecution(ddb=conn)
    qc.ddb.create_pg_columns_info()


def update_pg_schema_infos(conn: DuckDBPyConnection) -> None:
    qc = QueryExecution(ddb=conn)
    qc.ddb.update_pg_columns_info()
