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

-- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
-- Some hypothetical application tables.
CREATE SCHEMA app;

CREATE TABLE app.author (
    id   BIGINT PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    name TEXT   NOT NULL
);

CREATE TABLE app.book (
    id           BIGINT PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    title        TEXT   NOT NULL,
    published_at DATE   NOT NULL
);

CREATE TABLE app.book_author (
    id        BIGINT PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    book_id   BIGINT NOT NULL    REFERENCES app.book(id) ON DELETE CASCADE,
    author_id BIGINT NOT NULL    REFERENCES app.author(id) ON DELETE CASCADE,
    CONSTRAINT uq_book_author UNIQUE (book_id, author_id)
);

-- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- -- --
-- Create the actual CDC Triggers
DO $$
DECLARE
  tbl RECORD;
BEGIN
  FOR tbl IN
    SELECT table_schema, table_name
      FROM information_schema.tables
     WHERE table_schema = 'app'  -- restrict to schema of choice.
       AND table_type   = 'BASE TABLE'
    -- Avoid putting triggers on tables that are already equipped.
    EXCEPT
    SELECT DISTINCT trigger_schema, event_object_table
    FROM information_schema.triggers
    WHERE action_statement = 'EXECUTE FUNCTION audit.record_change()'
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
