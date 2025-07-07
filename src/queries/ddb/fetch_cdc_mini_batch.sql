INSERT INTO dl.cdc (
    cdc_uuid, cdc_ts, cdc_op, dl_ts, table_schema, table_name, data
)
SELECT
    cdc_uuid, cdc_ts, cdc_op, now(), table_schema, table_name, data
FROM pg.audit.cdc_old
