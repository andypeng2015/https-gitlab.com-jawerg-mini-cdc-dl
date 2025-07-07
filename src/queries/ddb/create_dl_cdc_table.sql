CREATE TABLE dl.cdc (
    cdc_uuid     UUID      NOT NULL,
    cdc_ts       DATETIME  NOT NULL,
    cdc_op       CHAR(1)   NOT NULL,
    dl_ts        DATETIME  NOT NULL,
    table_schema TEXT      NOT NULL,
    table_name   TEXT      NOT NULL,
    data         JSON      NOT NULL
);
