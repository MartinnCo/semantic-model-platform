"""Read-only access to PostgreSQL: list the tables of a database and copy one of them."""
import os
import re

import psycopg
from psycopg import sql

from .packing import Column, pack

MAX_ROWS = 2_000_000
SECRET = re.compile(r"STUDIO_[A-Z0-9_]+")
INTEGERS, DECIMALS = {"int2", "int4", "int8"}, {"numeric", "float4", "float8"}
DATES, TEXTS = {"date", "timestamp", "timestamptz"}, {"text", "varchar", "bpchar", "bool", "uuid", "citext", "name"}


class SourceError(Exception):
    """A problem the person can fix; the message is shown in the Studio."""


def studio_type(name, category):
    if name in INTEGERS:
        return "integer"
    if name in DECIMALS:
        return "decimal"
    if name in DATES:
        return "date"
    return "string" if name in TEXTS or category == "E" else None


def connect(c):
    host, _, port = str(c.get("host", "")).strip().partition(":")
    secret = c.get("secret") or ""
    if secret and not SECRET.fullmatch(secret):
        raise SourceError("The password variable must start with STUDIO_ and use capital letters, digits and underscores")
    if secret and not os.environ.get(secret):
        raise SourceError(f"{secret} is empty. Set it in the .env file next to requirements.txt, then restart the Studio")
    if not host or not c.get("database") or not c.get("user"):
        raise SourceError("Server, database and user are needed")
    if port and not port.isdigit():
        raise SourceError("The port after the server name must be a number")
    try:
        # require_auth: whoever enters the server name must not receive the password itself, only proof that the Studio knows it
        db = psycopg.connect(require_auth="scram-sha-256,md5,none", host=host, port=port or 5432, dbname=c["database"], user=c["user"], password=os.environ.get(secret) if secret else None,
                             connect_timeout=8, application_name="Semantic Studio", options="-c default_transaction_read_only=on -c statement_timeout=120000")
    except psycopg.OperationalError as e:
        text = str(e).lower()
        if "password" in text or "authentication" in text:
            raise SourceError("The server refused the user or the password") from e
        if "does not exist" in text:
            raise SourceError(f"The server has no database named {c['database']}, or no user named {c['user']}") from e
        raise SourceError(f"No PostgreSQL server answers at {host}:{port or 5432}") from e
    db.read_only = True
    return db


COLUMNS = """
SELECT n.nspname, c.relname, c.relkind, greatest(c.reltuples, 0)::bigint, a.attname, t.typname, t.typcategory
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
JOIN pg_type t0 ON t0.oid = a.atttypid
JOIN pg_type t ON t.oid = CASE WHEN t0.typtype = 'd' THEN t0.typbasetype ELSE t0.oid END
WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f') AND NOT c.relispartition
  AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg_t%%'
  AND has_schema_privilege(n.oid, 'USAGE') AND has_table_privilege(c.oid, 'SELECT')
ORDER BY 1, 2, a.attnum"""
KEYS = """
SELECT n.nspname, c.relname, k.contype,
  ARRAY(SELECT a.attname::text FROM unnest(k.conkey) WITH ORDINALITY x(num, pos) JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = x.num ORDER BY x.pos),
  fn.nspname, fc.relname,
  ARRAY(SELECT a.attname::text FROM unnest(k.confkey) WITH ORDINALITY x(num, pos) JOIN pg_attribute a ON a.attrelid = k.confrelid AND a.attnum = x.num ORDER BY x.pos)
FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid JOIN pg_namespace n ON n.oid = c.relnamespace
LEFT JOIN pg_class fc ON fc.oid = k.confrelid LEFT JOIN pg_namespace fn ON fn.oid = fc.relnamespace
WHERE k.contype IN ('p', 'f') ORDER BY k.conname"""


def describe(db):
    tables = {}
    for schema, name, kind, rows, column, type_name, category in db.execute(COLUMNS):
        t = tables.setdefault((schema, name), {"schema": schema, "name": name, "view": kind in "vm", "rows": rows, "columns": [], "skipped": [], "primary_key": [], "foreign_keys": []})
        kind = studio_type(type_name, category)
        if kind:
            t["columns"].append({"name": column, "type": kind})
        else:
            t["skipped"].append(column)
    for schema, name, kind, columns, to_schema, to_name, to_columns in db.execute(KEYS):
        t = tables.get((schema, name))
        if t and kind == "p":
            t["primary_key"] = columns
        elif t:
            t["foreign_keys"].append({"columns": columns, "schema": to_schema, "table": to_name, "to_columns": to_columns})
    return tables


def list_tables(connection):
    with connect(connection) as db:
        return list(describe(db).values())


def read_table(connection, schema, name):
    with connect(connection) as db:
        table = describe(db).get((schema, name))
        if not table:
            raise SourceError(f"{schema}.{name} is not in the database any more, or this user may not read it")
        if not table["columns"]:
            raise SourceError(f"{schema}.{name} has no fields that the Studio can read")
        source, picks = sql.Identifier(schema, name), []
        for c in table["columns"]:
            field = sql.Identifier(c["name"])
            if c["type"] == "integer":
                # Identifiers beyond 2^53 lose digits as numbers, so such a field is read as text
                wide = db.execute(sql.SQL("SELECT max(abs({}::numeric)) > 9007199254740991 FROM {}").format(field, source)).fetchone()[0]
                c["type"] = "string" if wide else "integer"
            if c["type"] == "string":
                picks.append(sql.SQL("{}::text").format(field))
            elif c["type"] == "date":
                picks.append(sql.SQL("CASE WHEN isfinite({0}) THEN ({0}::date - DATE '1970-01-01')::float8 END").format(field))
            else:
                picks.append(sql.SQL("{}::float8").format(field))
        columns, rows = [Column(c["type"]) for c in table["columns"]], 0
        with db.cursor(name="studio") as cursor:
            cursor.itersize = 20_000
            cursor.execute(sql.SQL("SELECT {} FROM {} LIMIT {}").format(sql.SQL(", ").join(picks), source, sql.Literal(MAX_ROWS + 1)))
            for row in cursor:
                rows += 1
                for column, value in zip(columns, row):
                    column.add(value)
        if rows > MAX_ROWS:
            raise SourceError(f"{schema}.{name} has more than {MAX_ROWS:,} rows. Create a smaller view and import that")
        packed = pack("table", rows, {c["name"]: column for c, column in zip(table["columns"], columns)})
        return {**table, "rows": rows, "data": packed}
