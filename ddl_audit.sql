CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE SCHEMA IF NOT EXISTS audit;

CREATE UNLOGGED TABLE IF NOT EXISTS audit.cdc (
    cdc_uuid     UUID      PRIMARY KEY DEFAULT uuid_generate_v4(),
    cdc_ts       TIMESTAMP NOT NULL DEFAULT (now() AT TIME ZONE 'UTC'),
    cdc_op       CHAR(1)   NOT NULL,
    table_schema TEXT      NOT NULL,
    table_name   TEXT      NOT NULL,
    data         JSONB     NOT NULL
);

CREATE OR REPLACE FUNCTION audit.record_change()
  RETURNS trigger
  LANGUAGE plpgsql
AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    INSERT INTO audit.cdc(table_schema, table_name, cdc_op, data)
    VALUES (TG_TABLE_SCHEMA, TG_TABLE_NAME, 'D', to_jsonb(OLD));
  ELSE
    INSERT INTO audit.cdc(table_schema, table_name, cdc_op, data)
    VALUES (TG_TABLE_SCHEMA, TG_TABLE_NAME, substr(TG_OP,1,1), to_jsonb(NEW));
  END IF;
  RETURN NULL;
END;
$$;

DO $$
DECLARE
  tbl RECORD;
BEGIN
  FOR tbl IN
    SELECT table_schema, table_name
      FROM information_schema.tables
     WHERE table_schema = 'public'  -- restrict to schema of choice.
       AND table_name   = 'dummy'   -- restrict to tables of choice.
       AND table_type   = 'BASE TABLE'
  LOOP
    BEGIN
      EXECUTE format(
        -- 1) %1$I is the full trigger name (including prefix), fully quoted
        -- 2) %2$I is the schema
        -- 3) %3$I is the table name
        'CREATE TRIGGER %1$I
           AFTER INSERT OR UPDATE OR DELETE ON %2$I.%3$I
           FOR EACH ROW
           EXECUTE FUNCTION audit.record_change();',
        concat('trg_audit_', tbl.table_name),
        tbl.table_schema,
        tbl.table_name
      );
    EXCEPTION
      WHEN duplicate_object THEN
        -- trigger already exists, skip
        NULL;
    END;
  END LOOP;
END;
$$;
