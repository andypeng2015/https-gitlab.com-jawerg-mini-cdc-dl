{{ config(
    alias = 'cdc',
    materialized="incremental",
    incremental_strategy="append",
    pre_hook = [
    """
      CALL postgres_execute(
        'pg',
        'BEGIN;' || '\n'
        || 'CREATE TABLE audit.cdc_new (LIKE audit.cdc INCLUDING ALL);' || '\n'
        || ' ALTER TABLE audit.cdc RENAME TO cdc_old;' || '\n'
        || ' ALTER TABLE audit.cdc_new RENAME TO cdc;' || '\n'
        || 'COMMIT;' || '\n'
      )
      """
    ],
    post_hook = [
      "CALL postgres_execute('pg', 'DROP TABLE audit.cdc_old')"
    ]
) }}


FROM {{ source('pg_audit', 'cdc_old') }}
SELECT
  cdc_uuid,
  cdc_ts,
  cdc_op,
  now(),
  table_schema,
  table_name,
  data
