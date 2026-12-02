"""The database described from its own catalogs: tables, columns, keys, checks, indexes, sizes."""

from __future__ import annotations

from psycopg import sql

from app.db import connect

TABLES = """
SELECT c.relname AS name, c.oid::int AS oid,
       pg_relation_size(c.oid) AS heap_bytes, pg_indexes_size(c.oid) AS index_bytes
  FROM pg_class c
 WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
   AND c.relname <> 'telemetry_shuffled'      -- scratch copy that `make bench` creates and drops
 ORDER BY c.relname"""

COLUMNS = """
SELECT attrelid::int AS oid, attname AS name, format_type(atttypid, atttypmod) AS type,
       attnotnull AS not_null
  FROM pg_attribute
 WHERE attrelid = ANY(%s::oid[]) AND attnum > 0 AND NOT attisdropped
 ORDER BY attrelid, attnum"""

CONSTRAINTS = """
SELECT conrelid::int AS oid, conname AS name, contype::text AS type,
       pg_get_constraintdef(oid) AS definition, confrelid::regclass::text AS target,
       ARRAY(SELECT attname::text FROM unnest(conkey) WITH ORDINALITY k(num, ord)
               JOIN pg_attribute a ON a.attrelid = conrelid AND a.attnum = k.num
              ORDER BY k.ord) AS columns
  FROM pg_constraint
 WHERE conrelid = ANY(%s::oid[])
 ORDER BY conrelid, contype, conname"""

INDEXES = """
SELECT i.indrelid::int AS oid, c.relname AS name, am.amname AS method,
       pg_relation_size(c.oid) AS bytes, pg_get_indexdef(c.oid) AS definition
  FROM pg_index i
  JOIN pg_class c ON c.oid = i.indexrelid
  JOIN pg_am am ON am.oid = c.relam
 WHERE i.indrelid = ANY(%s::oid[])
 ORDER BY i.indrelid, c.relname"""


def describe() -> dict:
    with connect() as conn:
        tables = conn.execute(TABLES).fetchall()
        oids = [t["oid"] for t in tables]
        parts = {key: conn.execute(q, (oids,)).fetchall()
                 for key, q in (("columns", COLUMNS), ("constraints", CONSTRAINTS), ("indexes", INDEXES))}
        for t in tables:
            count = sql.SQL("SELECT count(*) AS n FROM {}").format(sql.Identifier(t["name"]))
            t["rows"] = conn.execute(count).fetchone()["n"]
            for key, rows in parts.items():
                t[key] = [{k: v for k, v in r.items() if k != "oid"} for r in rows if r["oid"] == t["oid"]]
            del t["oid"]
        info = conn.execute("SELECT split_part(version(), ' ', 2) AS version, "
                            "pg_database_size('f1') AS bytes").fetchone()
    return {"tables": tables, "version": info["version"], "database_bytes": info["bytes"]}
