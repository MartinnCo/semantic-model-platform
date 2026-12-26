"""Models and table contents in one SQLite file. The browser decides what is inside both, except what needs an approver."""
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

KINDS = ("models", "tables")
# Changing these does not change how a KPI is computed. toDraft() in ui/src/core.js follows the same rule
LOOKS = ("status", "label", "group", "unit", "synonyms", "hidden", "dimensions")


class Refused(Exception):
    """A change that would destroy or skip someone's work; the message is shown in the Studio."""


def data_folder():
    if os.environ.get("STUDIO_DATA"):
        return Path(os.environ["STUDIO_DATA"])
    # Not in the project folder: OneDrive would lock and copy the database while it is in use
    base = os.environ.get("LOCALAPPDATA")
    return Path(base) / "SemanticStudio" if base else Path.home() / ".local/share/semantic-studio"


def confirmed(model):
    """{KPI name: fingerprint of its full definition, with the KPIs it is built on} for every KPI that is not a draft."""
    metrics = {m["name"]: m for m in model.get("metrics", [])}

    def definition(name, above=()):
        m = metrics[name]
        used = [m.get(k) for k in ("numerator", "denominator", "metric")] + re.findall(r"\w+", str(m.get("expression") or ""))
        parts = sorted({n for n in used if n in metrics and n not in (*above, name)})
        return [{k: v for k, v in m.items() if k not in LOOKS and v not in (None, "", [])}, *(definition(n, (*above, name)) for n in parts)]

    return {n: hashlib.sha256(f"{m['status']}{json.dumps(definition(n), sort_keys=True)}".encode()).hexdigest() for n, m in metrics.items() if m.get("status", "draft") != "draft"}


class Storage:
    def __init__(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.file = folder / "studio.sqlite3"
        with closing(self._open()) as db, db:
            db.execute("PRAGMA journal_mode = WAL")
            for kind in KINDS:
                db.execute(f"CREATE TABLE IF NOT EXISTS {kind} (id TEXT PRIMARY KEY, body BLOB NOT NULL, updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            db.execute("CREATE TABLE IF NOT EXISTS approvals (model TEXT, definition TEXT, PRIMARY KEY (model, definition))")
            # What is not open to everyone, see Accounts.closed. scope is the id of the model for dashboards and charts, and of the data for tables and fields
            db.execute("CREATE TABLE IF NOT EXISTS access (kind TEXT, scope TEXT, item TEXT, who TEXT COLLATE NOCASE, PRIMARY KEY (kind, scope, item, who))")
            # Which rows people see, see Accounts.set_rows. scope is the id of the data, item a field of it, allowed a JSON list of its values, or null for all
            db.execute("CREATE TABLE IF NOT EXISTS row_rules (scope TEXT, item TEXT, who TEXT COLLATE NOCASE, allowed TEXT, PRIMARY KEY (scope, item, who))")

    def _open(self):
        return sqlite3.connect(self.file, timeout=10)

    def _run(self, kind, sql, values=()):
        assert kind in KINDS
        with closing(self._open()) as db, db:
            return db.execute(sql.format(kind), values).fetchall()

    def keys(self, kind):
        return [r[0] for r in self._run(kind, "SELECT id FROM {} ORDER BY id")]

    def all(self, kind):
        return [r[0] for r in self._run(kind, "SELECT body FROM {} ORDER BY id")]

    def get(self, kind, key):
        rows = self._run(kind, "SELECT body FROM {} WHERE id = ?", (key,))
        return rows[0][0] if rows else None

    def put(self, kind, key, body):
        self._run(kind, "INSERT INTO {} (id, body) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET body = excluded.body, updated = CURRENT_TIMESTAMP", (key, body))

    def add_table(self, key, body):
        """For people who cannot approve: other contents under the same id would change published KPIs."""
        if not self._run("tables", "INSERT INTO {} (id, body) VALUES (?, ?) ON CONFLICT DO NOTHING RETURNING id", (key, body)):
            raise Refused("This table is already stored")

    def put_model(self, key, doc, replaces=None, approver=True, closed=()):
        """Save a model. Returns the KPIs that went back to draft, because their definition was never confirmed by an approver.

        replaces: the "rev" values the browser last saw or tried to save. Anything else stored means that someone else saved in between.
        closed: what the person saving has no access to. They got the table without it, so new contents from them would destroy it.
        """
        with closing(self._open()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT body FROM models WHERE id = ?", (key,)).fetchone()
            old = json.loads(row[0]) if row else {}
            if replaces is not None and old.get("rev", "") not in replaces:
                raise Refused("Someone else changed this model after you opened it, so your last changes are not saved" if row else "Someone else deleted this model, so your last changes are not saved")
            before = {d.get("name"): d.get("data") for d in old.get("model", {}).get("datasets", [])}
            renewed = [(d["data"], was) for d in doc["model"].get("datasets", []) if d.get("data") and (was := before.get(d.get("name"))) and was != d["data"]]
            if any(scope == was for _, was in renewed for kind, scope, _ in closed if kind in ("table", "field")):
                raise Refused("You do not have access to all of this table, so you cannot replace its data. Your last changes are not saved")
            inherit = "INSERT INTO access SELECT kind, ?1, item, who FROM access a WHERE scope = ?2 AND kind IN ({}) AND NOT EXISTS (SELECT 1 FROM access b WHERE b.kind = a.kind AND b.scope = ?1 AND b.item = a.item)"
            db.executemany(inherit.format("'table', 'field', 'people'"), renewed)
            db.executemany("INSERT INTO row_rules SELECT ?1, item, who, allowed FROM row_rules a WHERE scope = ?2 AND NOT EXISTS (SELECT 1 FROM row_rules b WHERE b.scope = ?1 AND b.item = a.item)", renewed)
            if not row and doc.get("copyOf"):
                db.execute(inherit.format("'dashboard', 'chart'"), (key, str(doc["copyOf"])))
            drafted = []
            if not approver:
                doc["versions"] = old.get("versions", [])
                known = {h for m in [old.get("model", {}), *(v["model"] for v in doc["versions"])] for h in confirmed(m).values()}
                db.executemany("INSERT OR IGNORE INTO approvals VALUES (?, ?)", [(key, h) for h in known])
                known |= {h for h, in db.execute("SELECT definition FROM approvals WHERE model = ?", (key,))}
                drafted = [n for n, h in confirmed(doc["model"]).items() if h not in known]
                for m in doc["model"].get("metrics", []):
                    if m["name"] in drafted:
                        m["status"] = "draft"
            db.execute("INSERT INTO models (id, body) VALUES (?, ?) ON CONFLICT (id) DO UPDATE SET body = excluded.body, updated = CURRENT_TIMESTAMP", (key, json.dumps(doc, ensure_ascii=False).encode()))
        return drafted

    def drop_model(self, key, approver=True):
        with closing(self._open()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT body FROM models WHERE id = ?", (key,)).fetchone()
            if row and not approver and json.loads(row[0]).get("versions"):
                raise Refused("This model is published, so only an approver can delete it")
            db.execute("DELETE FROM models WHERE id = ?", (key,))
            db.execute("DELETE FROM approvals WHERE model = ?", (key,))
            db.execute("DELETE FROM access WHERE scope = ? AND kind IN ('dashboard', 'chart')", (key,))

    def drop_table(self, key):
        """Only a table no model uses. A new one stays for a day, because the model that uses it may not be saved yet."""
        if not self._run("tables", "DELETE FROM {} WHERE id = ? AND updated < datetime('now', '-1 day') AND NOT EXISTS (SELECT 1 FROM models WHERE instr(CAST(body AS TEXT), ?)) RETURNING id", (key, json.dumps(key, ensure_ascii=False))):
            raise Refused("This table is still in use, or it was added less than a day ago")
