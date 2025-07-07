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
