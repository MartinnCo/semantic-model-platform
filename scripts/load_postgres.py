"""Copy the CSV files of a sample model into an empty PostgreSQL database.

Run:  python scripts/load_postgres.py [--model models/hr.yaml] [--data data] [--host localhost:5433] [--database semantic_model_platform] [--user postgres]
The password comes from STUDIO_DB_PASSWORD in .env. Everything loads or nothing does. A table that already exists stops the load;
with --replace the tables of this model, and only those, are dropped and loaded again.
"""
import argparse
import csv
import os
from pathlib import Path

import psycopg
import yaml
from dotenv import load_dotenv
from psycopg.sql import SQL, Identifier

TYPES = {"integer": SQL("bigint"), "decimal": SQL("numeric"), "date": SQL("date"), "string": SQL("text")}


def names(columns):
    return SQL(", ").join(map(Identifier, columns))


def load(db, model, folder):
    counts, keys = {}, {}
    for d in model["datasets"]:
        table, types = Identifier(d["source"]), {c["name"]: c["type"] for c in d["columns"]}
        keys[d["name"]] = d["source"], d["primary_key"]
        with open(folder / f"{d['source']}.csv", encoding="utf-8-sig", newline="") as f:
            header = next(csv.reader([f.readline()]))
            fields = SQL(", ").join(SQL("{} {}").format(Identifier(c), TYPES[types.get(c, "string")]) for c in header)
            db.execute(SQL("CREATE TABLE {} ({}, PRIMARY KEY ({}))").format(table, fields, names(d["primary_key"])))
            with db.cursor().copy(SQL("COPY {} ({}) FROM STDIN (FORMAT csv)").format(table, names(header))) as copy:
                while block := f.read(1 << 20):
                    copy.write(block)
        counts[d["source"]] = db.execute(SQL("SELECT count(*) FROM {}").format(table)).fetchone()[0]
    for r in model["relationships"]:
        source, (target, key) = keys[r["from"]][0], keys[r["to"]]
        if r["to_columns"] == key:
            db.execute(SQL("ALTER TABLE {} ADD CONSTRAINT {} FOREIGN KEY ({}) REFERENCES {} ({})").format(
                Identifier(source), Identifier(r["name"]), names(r["from_columns"]), Identifier(target), names(key)))
    return counts


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, default=root / "models/hr.yaml")
    p.add_argument("--data", type=Path, default=root / "data")
    p.add_argument("--host", default="localhost:5433")
    p.add_argument("--database", default="semantic_model_platform")
    p.add_argument("--user", default="postgres")
    p.add_argument("--replace", action="store_true")
    a = p.parse_args()
    load_dotenv(root / ".env")
    host, _, port = a.host.partition(":")
    model = yaml.safe_load(a.model.read_text(encoding="utf-8"))
    with psycopg.connect(host=host, port=port or 5432, dbname=a.database, user=a.user, password=os.environ.get("STUDIO_DB_PASSWORD")) as db:
        if a.replace:
            db.execute(SQL("DROP TABLE IF EXISTS {}").format(names(d["source"] for d in model["datasets"])))
        for table, rows in load(db, model, a.data).items():
            print(f"{table}: {rows:,} rows")
