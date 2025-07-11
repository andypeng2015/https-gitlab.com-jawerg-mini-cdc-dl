# Minimal Change Data Capture into DuckLake

This is merely the companion code to my Blog Post:
[Homemade Change Data Capture into DuckLake](http://blog.wergstatt.eu/homemade-cdc/)

It's meant as a minimal example of how we could use DuckLake to create code that is
testable in our CI pipelines. At the same time, it's meant as a template for how to
outline your Change Data related ideas around DuckLake.

The important take-away here is basically that with some effort we can set up our PostgreSQL
schema such that trigger-based Change Data Capture is configured and at the same time fully
testable during CI runs. I've chosen dbt to use something that is familiar to most people
although being completely new to me. Hopefully, I didn't get this too wrong. The important
pieces here are probably the definition of the
[audit.cdc table](tests/queries/pg/create_audit_schema.sql),
the [definition of the triggers](tests/queries/pg/create_cdc_triggers.sql),
and the [dbt profile.yml](tests/dbt/profiles.yml).
