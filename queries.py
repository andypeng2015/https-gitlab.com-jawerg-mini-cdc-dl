from dataclasses import dataclass

# Steering parameter
N = 1_000  # Number of records to generate


@dataclass
class PgQuery:
    label: str
    query: str


@dataclass
class DlQuery:
    label: str
    query: str


pg_create_table = PgQuery(
    label="Create dummy table",
    query="""
        CREATE TABLE dummy (
            id      INT  PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
            name    TEXT NOT NULL,
            counter INT  DEFAULT 0
        )
    """,
)

pg_insert = PgQuery(
    label="Insert dummy data",
    query=f"""
        INSERT INTO dummy (name)
        SELECT uuid_generate_v4()
        FROM generate_series(1, {N}) AS s(i)
    """,
)

pg_update = PgQuery(
    label="Update dummy data",
    query="UPDATE dummy SET counter = counter + 1",
)

pg_delete = PgQuery(
    label="Delete dummy data",
    query="DELETE FROM dummy",
)

dl_create_table = DlQuery(
    label="Create dl.cdc table",
    query="""
        CREATE TABLE dl.cdc (
            cdc_uuid     UUID      NOT NULL,
            cdc_ts       DATETIME  NOT NULL,
            cdc_op       CHAR(1)   NOT NULL,
            dl_ts        DATETIME  NOT NULL,
            table_schema TEXT      NOT NULL,
            table_name   TEXT      NOT NULL,
            data         JSON      NOT NULL
        )
        """,
)
