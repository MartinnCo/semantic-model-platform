"""People who can sign in, their roles, groups and sessions, and what is closed to whom, in the same SQLite file as the models."""
import hashlib
import json
import secrets
import sqlite3
import time
from contextlib import closing

from werkzeug.security import check_password_hash, generate_password_hash

# What each role may do. To add a role, add a line here.
# view: read every model.  edit: change drafts and read databases.  approve: review KPIs, publish, delete published models.  people: manage accounts.
ROLES = {"viewer": ("view",), "designer": ("view", "edit"), "approver": ("view", "edit", "approve"), "admin": ("view", "edit", "approve", "people")}
SESSION_SECONDS = 7 * 24 * 3600
# people: figures of a table about few people, where the item is the field that tells people apart
KINDS = ("dashboard", "chart", "table", "field", "people")
MIN_PASSWORD, MAX_PASSWORD = 10, 200
TRIES, WAIT_SECONDS = 5, 15 * 60
NOBODY = generate_password_hash(secrets.token_hex())  # checked for unknown names, so both answers take the same time


class AccountError(Exception):
    """A problem the person can fix; the message is shown in the Studio."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def hashed(password):
    if not isinstance(password, str) or not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        raise AccountError(f"The password needs {MIN_PASSWORD} to {MAX_PASSWORD} characters")
    return generate_password_hash(password)


def role_name(role):
    if role not in ROLES:
        raise AccountError("Choose a role")
    return role


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def clean_name(name):
    name = name.strip() if isinstance(name, str) else ""
    if not 1 <= len(name) <= 60 or not name.isprintable() or "/" in name:
        raise AccountError("The name needs 1 to 60 characters, without a slash")
    return name


class Accounts:
    def __init__(self, file):
        self.file = file
        self.failed = {}  # shortcut: counted per process and lost on restart, move to SQLite when several processes serve the Studio
        self._run("CREATE TABLE IF NOT EXISTS people (name TEXT PRIMARY KEY COLLATE NOCASE, password TEXT NOT NULL, role TEXT NOT NULL)")
        self._run("CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE, expires REAL NOT NULL)")
        # AUTOINCREMENT: the number of a removed group is never used again, so a new group cannot inherit its access
        self._run("CREATE TABLE IF NOT EXISTS groups (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE COLLATE NOCASE)")
        self._run("CREATE TABLE IF NOT EXISTS members (grp INTEGER NOT NULL, name TEXT NOT NULL COLLATE NOCASE, PRIMARY KEY (grp, name))")

    def _run(self, *steps):
        """Run statements in one transaction. Returns the rows of the last one, or how many it changed."""
        with closing(sqlite3.connect(self.file, timeout=10)) as db, db:
            for step in steps:
                sql, *values = (step,) if isinstance(step, str) else step
                done = db.execute(sql, values)
            return done.fetchall() if done.description else done.rowcount

    def empty(self):
        return not self._run("SELECT 1 FROM people LIMIT 1")

    def all(self):
        return [{"name": n, "role": r} for n, r in self._run("SELECT name, role FROM people ORDER BY name")]

    def add(self, name, password, role, first=False):
        """With first, only works while nobody has an account."""
        name = clean_name(name)
        rule = " WHERE NOT EXISTS (SELECT 1 FROM people)" if first else " WHERE true"
        if not self._run((f"INSERT INTO people (name, password, role) SELECT ?, ?, ?{rule} ON CONFLICT DO NOTHING", name, hashed(password), role_name(role))):
            raise AccountError("The first account already exists. Reload the page and sign in" if first else f"{name} already has an account", 409)

    def set_password(self, name, password):
        """Also signs the person out everywhere."""
        changed = self._run(("DELETE FROM sessions WHERE name = ?", name), ("UPDATE people SET password = ? WHERE name = ?", hashed(password), name))
        if not changed:
            raise AccountError("This account does not exist", 404)

    def _keep_an_admin(self, sql, *values):
        if not self._run((f"{sql} AND (role <> 'admin' OR (SELECT count(*) FROM people WHERE role = 'admin') > 1)", *values)):
            raise AccountError("This is the only admin, or the account no longer exists. Make someone else an admin first", 409)

    def set_role(self, name, role):
        if role_name(role) != "admin":
            self._keep_an_admin("UPDATE people SET role = ? WHERE name = ?", role, name)
        elif not self._run(("UPDATE people SET role = ? WHERE name = ?", role, name)):
            raise AccountError("This account does not exist", 404)

    def remove(self, name):
        self._keep_an_admin("DELETE FROM people WHERE name = ?", name)
        self._run(("DELETE FROM sessions WHERE name = ?", name), ("DELETE FROM members WHERE name = ?", name), *[(f"DELETE FROM {t} WHERE who = 'user:' || ?", name) for t in ("access", "row_rules")])

    def groups(self):
        found = {i: {"id": i, "name": n, "people": []} for i, n in self._run("SELECT id, name FROM groups ORDER BY name")}
        for i, name in self._run("SELECT grp, name FROM members ORDER BY name"):
            if i in found:
                found[i]["people"].append(name)
        return list(found.values())

    def save_group(self, group, name, people):
        """group None makes a new one."""
        name, known = clean_name(name), {p["name"] for p in self.all()}
        if not isinstance(people, list) or not all(isinstance(p, str) and p in known for p in people):
            raise AccountError("Someone in this group has no account any more. Open it again")
        try:
            if group is None:
                self._run(("INSERT INTO groups (name) VALUES (?)", name), *[("INSERT INTO members SELECT max(id), ? FROM groups", p) for p in set(people)])
            else:
                found = self._run(("DELETE FROM members WHERE grp = ?", group), *[("INSERT INTO members VALUES (?, ?)", group, p) for p in set(people)], ("UPDATE groups SET name = ? WHERE id = ?", name, group))
                if not found:
                    self.remove_group(group)
                    raise AccountError("This group does not exist", 404)
        except sqlite3.IntegrityError:
            raise AccountError(f"There is already a group called {name}", 409) from None

    def remove_group(self, group):
        """What was open to this group only is then closed to everyone but admins."""
        self._run(("DELETE FROM members WHERE grp = ?", group), *[(f"DELETE FROM {t} WHERE who = 'group:' || ?", group) for t in ("access", "row_rules")], ("DELETE FROM groups WHERE id = ?", group))

    def access(self):
        """Everything that is not open to everyone, with who has access: "user:Ada" or "group:3"."""
        found = {}
        for kind, scope, item, who in self._run("SELECT kind, scope, item, who FROM access"):
            found.setdefault((kind, scope, item), []).extend([who] if who else [])
        return [{"kind": k, "scope": s, "item": i, "who": sorted(w)} for (k, s, i), w in found.items()]

    def set_access(self, kind, scopes, item, who):
        """who: the only people and groups with access, besides admins. None opens it to everyone."""
        if kind not in KINDS or not isinstance(item, str) or not isinstance(scopes, list) or not scopes or not all(isinstance(s, str) and s for s in scopes):
            raise AccountError("Choose a dashboard, chart, table or field")
        if who is not None:
            self._all_known(who, list)
        # The empty row keeps it closed, even after everyone on the list is removed
        rows = [] if who is None else ["", *set(who)]
        self._run(*[("DELETE FROM access WHERE kind = ? AND scope = ? AND item = ?", kind, s, item) for s in scopes], *[("INSERT INTO access VALUES (?, ?, ?, ?)", kind, s, item, w) for s in set(scopes) for w in rows])

    def _all_known(self, who, kind):
        known = {f"user:{p['name']}" for p in self.all()} | {f"group:{g['id']}" for g in self.groups()}
        if not isinstance(who, kind) or not all(isinstance(w, str) and w in known for w in who):
            raise AccountError("Someone on this list no longer exists. Open it again")

    def _row_rules(self):
        found = {}
        for scope, item, who, allowed in self._run("SELECT scope, item, who, allowed FROM row_rules"):
            found.setdefault((scope, item), {})[who] = json.loads(allowed)
        return found

    def row_rules(self):
        return [{"scope": s, "item": i, "rows": rows} for (s, i), rows in self._row_rules().items()]

    def set_rows(self, scopes, item, rows):
        """rows: {who: the values of this field whose rows they see, or None for all}. "" is everyone else but admins, who see no rows unless it is None. rows None opens all rows to everyone."""
        if not isinstance(item, str) or not item or not isinstance(scopes, list) or not scopes or not all(isinstance(s, str) and s for s in scopes):
            raise AccountError("Choose a field")
        if rows is not None:
            self._all_known({w: v for w, v in rows.items() if w} if isinstance(rows, dict) else rows, dict)
            rows = {"": [], **rows}
            if rows[""] or not all(v is None or isinstance(v, list) and all(isinstance(x, str) for x in v) for v in rows.values()):
                raise AccountError("Choose the values whose rows they see")
        self._run(*[("DELETE FROM row_rules WHERE scope = ? AND item = ?", s, item) for s in scopes], *[("INSERT INTO row_rules VALUES (?, ?, ?, ?)", s, item, w, json.dumps(v)) for s in set(scopes) for w, v in (rows or {}).items()])

    def _limits(self, name):
        """{(data, field): values} when this person sees only some rows. Several lists for one field add up, several fields narrow each other down. Nobody (None) sees no rows of limited data."""
        mine = {f"user:{name}", *(f"group:{g}" for g, in self._run(("SELECT grp FROM members WHERE name = ?", name)))} if name else set()
        out = {}
        for key, rows in self._row_rules().items():
            lists = [v for who, v in rows.items() if who in mine] or [rows[""] if name else []]
            if None not in lists:
                out[key] = sorted({v for l in lists for v in l})
        return out

    def sight(self, person):
        """What the numbers for this person are made from: what is closed to them, and the only rows they see."""
        everything = person and "people" in person["can"]
        return {"closed": self.closed(person), "rows": {} if everything else self._limits(person and person["name"])}

    def closed(self, person):
        """{(kind, scope, item)} this person has no access to. Admins have access to everything, nobody (None) only to what is open to everyone."""
        if person and "people" in person["can"]:
            return set()
        name = person["name"] if person else ""
        return set(self._run(("SELECT kind, scope, item FROM access EXCEPT SELECT kind, scope, item FROM access WHERE who = 'user:' || ? OR who IN (SELECT 'group:' || grp FROM members WHERE name = ?)", name, name)))

    def check(self, name, password, address):
        """The stored name when the password is right."""
        name, password, now = str(name).strip()[:60], str(password)[:MAX_PASSWORD + 1], time.time()
        self.failed = {k: recent for k, v in list(self.failed.items()) if (recent := [t for t in v if t > now - WAIT_SECONDS])}
        key = (name.lower(), address)
        if len(self.failed.get(key, ())) >= TRIES:
            raise AccountError("Too many wrong passwords. Wait 15 minutes, then try again", 429)
        rows = self._run(("SELECT name, password FROM people WHERE name = ?", name))
        if not check_password_hash(rows[0][1] if rows else NOBODY, password) or not rows:
            self.failed.setdefault(key, []).append(now)
            raise AccountError("The name or the password is wrong", 403)
        self.failed.pop(key, None)
        return rows[0][0]

    def open_session(self, name):
        token, now = secrets.token_urlsafe(32), time.time()
        self._run(("DELETE FROM sessions WHERE expires < ?", now), ("INSERT INTO sessions VALUES (?, ?, ?)", digest(token), name, now + SESSION_SECONDS))
        return token

    def close_session(self, token):
        self._run(("DELETE FROM sessions WHERE token = ?", digest(token)))

    def person(self, token):
        """Who a session belongs to, read again on every request so a new role counts at once."""
        rows = self._run(("SELECT p.name, p.role FROM sessions s JOIN people p ON p.name = s.name WHERE s.token = ? AND s.expires > ?", digest(token), time.time())) if token else []
        if not rows:
            return None
        (name, role), = rows
        can = ROLES.get(role, ())
        # Building needs whole tables, so whoever may see some rows only gets numbers from the server, like a viewer
        limited = "edit" in can and "people" not in can and bool(self._limits(name))
        return {"name": name, "role": role, "can": ("view",) if limited else can, "limited": limited}
