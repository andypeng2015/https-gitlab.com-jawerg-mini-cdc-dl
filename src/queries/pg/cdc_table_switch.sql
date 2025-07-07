BEGIN;
CREATE TABLE audit.cdc_new (LIKE audit.cdc INCLUDING ALL);
ALTER TABLE audit.cdc RENAME TO cdc_old;
ALTER TABLE audit.cdc_new RENAME TO cdc;
COMMIT;
