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
