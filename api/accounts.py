"""People who can sign in, their roles and their sessions, in the same SQLite file as the models."""
import hashlib
import secrets
import sqlite3
import time
from contextlib import closing

from werkzeug.security import check_password_hash, generate_password_hash

# What each role may do. To add a role, add a line here.
# view: read every model.  edit: change drafts and read databases.  approve: review KPIs, publish, delete published models.  people: manage accounts.
ROLES = {"viewer": ("view",), "designer": ("view", "edit"), "approver": ("view", "edit", "approve"), "admin": ("view", "edit", "approve", "people")}
SESSION_SECONDS = 7 * 24 * 3600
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


class Accounts:
    def __init__(self, file):
        self.file = file
        self.failed = {}  # shortcut: counted per process and lost on restart, move to SQLite when several processes serve the Studio
        self._run("CREATE TABLE IF NOT EXISTS people (name TEXT PRIMARY KEY COLLATE NOCASE, password TEXT NOT NULL, role TEXT NOT NULL)")
        self._run("CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE, expires REAL NOT NULL)")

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
        name = name.strip() if isinstance(name, str) else ""
        if not 1 <= len(name) <= 60 or not name.isprintable() or "/" in name:
            raise AccountError("The name needs 1 to 60 characters, without a slash")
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
        self._run(("DELETE FROM sessions WHERE name = ?", name))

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
        return {"name": rows[0][0], "role": rows[0][1], "can": ROLES.get(rows[0][1], ())} if rows else None
