BEGIN TRANSACTION;

-- D/ remove columns that are no longer in the postgres schemas.
DELETE FROM dl.pg_columns_info
WHERE (table_schema, table_name, column_name) NOT IN (
    SELECT table_schema, table_name, column_name
    FROM pg.information_schema.columns
    WHERE table_schema = 'app'
);

-- U/ remove columns that have been altered in postgres.
WITH altered_columns AS (
    SELECT *
    FROM pg.information_schema.columns
    WHERE table_schema = 'app'
    EXCEPT
    SELECT *
    FROM dl.pg_columns_info
)
DELETE FROM dl.pg_columns_info
WHERE (table_schema, table_name, column_name) IN (
    SELECT table_schema, table_name, column_name
    FROM altered_columns
);

-- I/ now insert everything that is not present.
INSERT INTO dl.pg_columns_info
SELECT *
FROM pg.information_schema.columns
WHERE table_schema = 'app'
EXCEPT
SELECT * FROM dl.pg_columns_info
ORDER BY table_catalog, table_schema, table_name, ordinal_position;


COMMIT TRANSACTION;
