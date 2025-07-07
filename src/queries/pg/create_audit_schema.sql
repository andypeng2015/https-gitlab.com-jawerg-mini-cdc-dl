CREATE EXTENSION "uuid-ossp";

CREATE SCHEMA audit;

CREATE UNLOGGED TABLE audit.cdc (
    cdc_uuid     UUID      PRIMARY KEY DEFAULT uuid_generate_v4(),
    cdc_ts       TIMESTAMP NOT NULL    DEFAULT (now() AT TIME ZONE 'UTC'),
    cdc_op       CHAR(1)   NOT NULL,
    table_schema TEXT      NOT NULL,
    table_name   TEXT      NOT NULL,
    data         JSONB     NOT NULL
);

CREATE FUNCTION audit.record_change()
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
