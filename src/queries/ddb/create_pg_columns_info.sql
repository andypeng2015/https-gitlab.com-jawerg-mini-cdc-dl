CREATE TABLE dl.pg_columns_info AS
FROM pg.information_schema.columns
WHERE table_schema = 'app'
ORDER BY table_catalog, table_schema, table_name, ordinal_position
