"""API tests.  Run:  python -m pytest tests

The PostgreSQL tests need a server they may create tables on; without these variables they are skipped:
STUDIO_TEST_HOST (host:port), STUDIO_TEST_DB, STUDIO_TEST_USER, STUDIO_TEST_PASSWORD
"""
import base64
import gzip
import math
import os
import sqlite3
import sys
from array import array
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api.app import create_app  # noqa: E402
from api.assistant import Assistant  # noqa: E402

HEAD = {"X-Studio": "1", "Host": "127.0.0.1:5050"}


PASSWORD = "correct horse"


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path)


@pytest.fixture
def client(app):
    c = app.test_client()
    assert c.post("/api/setup", headers=HEAD, json={"name": "Ada", "password": PASSWORD}).status_code == 200
    return c


def join(app, client, name, role):
    """Add a person with this role and sign in as them."""
    assert client.post("/api/people", headers=HEAD, json={"name": name, "role": role, "password": PASSWORD}).status_code == 204
    c = app.test_client()
    assert c.post("/api/session", headers=HEAD, json={"name": name, "password": PASSWORD}).status_code == 200
    return c


def kpi(name="total", status="draft", **more):
    return {"name": name, "label": name, "type": "simple", "dataset": "s", "agg": "sum", "column": "a", "status": status, **more}


def doc(*metrics, versions=(), **more):
    return {"id": "m1", "model": {"datasets": [], "metrics": list(metrics)}, "versions": list(versions), **more}


def statuses(client):
    return {m["name"]: m["status"] for m in client.get("/api/store/models/m1", headers=HEAD).get_json()["model"]["metrics"]}


def test_store_round_trip(client):
    url, body = "/api/store/models/m1", {"id": "m1", "t": "é", "model": {}, "versions": []}
    assert client.get(url, headers=HEAD).status_code == 404
    assert client.put(url, headers=HEAD, json=body).status_code == 204
    assert client.get(url, headers=HEAD).get_json() == body
    assert client.get("/api/store/models", headers=HEAD).get_json() == [body]
    client.put("/api/store/tables/t1", headers=HEAD, data="{}")
    assert client.get("/api/store/tables", headers=HEAD).get_json() == ["t1"]
    assert client.delete(url, headers=HEAD).status_code == 204
    assert client.get("/api/store/models", headers=HEAD).get_json() == []


def test_store_refuses_bad_input(client):
    assert client.put("/api/store/models/m1", headers=HEAD, data="not json").status_code == 400
    assert client.put("/api/store/models/m1", headers=HEAD, data="{}").status_code == 400
    assert client.put("/api/store/users/m1", headers=HEAD, data="{}").status_code == 404


def test_other_websites_are_refused(client):
    assert client.get("/api/session", headers={"Host": "127.0.0.1:5050"}).status_code == 403
    assert client.get("/api/session", headers={**HEAD, "Host": "evil.example"}).status_code == 403
    assert "Access-Control-Allow-Origin" not in client.get("/api/health", headers=HEAD).headers


def test_nothing_is_open_without_signing_in(app, client):
    """Every route, also ones added later, refuses strangers unless it is listed here."""
    open_to_all = {("GET", "/"), ("GET", "/api/session"), ("POST", "/api/session"), ("DELETE", "/api/session"), ("POST", "/api/setup")}
    stranger, seen = app.test_client(), 0
    for rule in app.url_map.iter_rules():
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            if (method, rule.rule) not in open_to_all:
                url = rule.rule.replace("<kind>", "models").replace("<key>", "m1").replace("<name>", "Ada")
                assert stranger.open(url, method=method, headers=HEAD, json={}).status_code == 401, (method, url)
                seen += 1
    assert seen >= 12
    assert stranger.post("/api/setup", headers=HEAD, json={"name": "Eve", "password": PASSWORD}).status_code == 409  # only once
    assert stranger.get("/api/session", headers=HEAD).get_json() == {"user": None, "setup": False}


def test_what_each_role_may_do(app, client):
    client.put("/api/store/models/m1", headers=HEAD, json=doc())
    allowed = {"viewer": (200, 403, 403), "designer": (200, 204, 403), "approver": (200, 204, 403), "admin": (200, 204, 200)}
    for role, expected in allowed.items():
        c = join(app, client, role, role)
        got = (c.get("/api/store/models", headers=HEAD).status_code, c.put("/api/store/models/m1", headers=HEAD, json=doc()).status_code, c.get("/api/people", headers=HEAD).status_code)
        assert got == expected, role
    viewer = join(app, client, "v2", "viewer")
    for method, url in [("DELETE", "/api/store/models/m1"), ("POST", "/api/sources/tables"), ("POST", "/api/sources/read"), ("POST", "/api/people"), ("PUT", "/api/people/v2"), ("DELETE", "/api/people/v2")]:
        assert viewer.open(url, method=method, headers=HEAD, json={"role": "admin"}).status_code == 403, url


def test_only_approvers_confirm_kpis_and_publish(app, client):
    url, designer = "/api/store/models/m1", join(app, client, "Dan", "designer")
    ratio = {"name": "share", "type": "ratio", "numerator": "total", "denominator": "other", "status": "certified"}
    assert designer.put(url, headers=HEAD, json=doc(kpi(status="certified"), kpi("other"))).get_json() == {"draft": ["total"]}
    assert statuses(client) == {"total": "draft", "other": "draft"}
    published = [{"v": "0.1.0", "at": "now", "model": {"metrics": []}}]
    client.put(url, headers=HEAD, json=doc(kpi(status="certified"), kpi("other", "reviewed"), ratio, versions=published))
    # a new name or dimension keeps the status, a new calculation does not, also for KPIs built on it
    assert designer.put(url, headers=HEAD, json=doc(kpi(status="certified", label="Sum", dimensions=["x"]), kpi("other", "reviewed"), ratio)).status_code == 204
    assert client.get(url, headers=HEAD).get_json()["versions"] == published
    r = designer.put(url, headers=HEAD, json=doc(kpi(status="certified", column="b"), kpi("other", "reviewed"), ratio, versions=[]))
    assert sorted(r.get_json()["draft"]) == ["share", "total"]
    # undoing the change brings the confirmed status back, but reviewed cannot become certified
    assert designer.put(url, headers=HEAD, json=doc(kpi(status="certified"), kpi("other", "reviewed"), ratio)).status_code == 204
    assert designer.put(url, headers=HEAD, json=doc(kpi(status="certified"), kpi("other", "certified"), ratio)).get_json() == {"draft": ["other"]}
    assert designer.delete(url, headers=HEAD).status_code == 409 and client.delete(url, headers=HEAD).status_code == 204


def test_nobody_overwrites_someone_else(client):
    def save(rev, replaces):
        return client.put("/api/store/models/m1", headers={**HEAD, "X-Replaces": replaces}, json=doc(rev=rev)).status_code

    assert save("r1", "") == 204 and save("r2", "r1") == 204
    assert save("r3", "r1") == 409 and save("r3", "") == 409
    assert save("r4", "r1,r2") == 204  # the answer to the save of r2 got lost
    client.delete("/api/store/models/m1", headers=HEAD)
    assert save("r5", "r4") == 409


def test_tables_in_use_are_kept(app, client, tmp_path):
    designer = join(app, client, "Dan", "designer")
    for t in ("used", "new", "old"):
        assert designer.put(f"/api/store/tables/{t}", headers=HEAD, json={}).status_code == 204
    assert designer.put("/api/store/tables/used", headers=HEAD, json={"x": 1}).status_code == 409
    client.put("/api/store/models/m1", headers=HEAD, json=doc(versions=[{"v": "1", "model": {"datasets": [{"data": "used"}]}}]))
    with sqlite3.connect(tmp_path / "studio.sqlite3") as db:
        db.execute("UPDATE tables SET updated = datetime('now', '-2 days') WHERE id <> 'new'")
    assert [designer.delete(f"/api/store/tables/{t}", headers=HEAD).status_code for t in ("used", "new", "old")] == [409, 409, 204]


def test_sessions_end(app, client):
    dan = join(app, client, "Dan", "designer")
    cookie = client.post("/api/session", headers=HEAD, json={"name": " ada ", "password": PASSWORD}).headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie
    assert client.put("/api/people/Dan", headers=HEAD, json={"role": "viewer"}).status_code == 204
    assert dan.get("/api/session", headers=HEAD).get_json()["user"]["role"] == "viewer"  # at once, without signing in again
    assert client.put("/api/people/Dan", headers=HEAD, json={"password": "another password"}).status_code == 204
    assert dan.get("/api/store/models", headers=HEAD).status_code == 401
    other = app.test_client()
    other.post("/api/session", headers=HEAD, json={"name": "Ada", "password": PASSWORD})
    assert client.put("/api/password", headers=HEAD, json={"old": "wrong", "new": "x" * 10}).status_code == 403
    assert client.put("/api/password", headers=HEAD, json={"old": PASSWORD, "new": "short"}).status_code == 400
    assert client.put("/api/password", headers=HEAD, json={"old": PASSWORD, "new": "x" * 10}).status_code == 200
    assert client.get("/api/health", headers=HEAD).status_code == 200 and other.get("/api/health", headers=HEAD).status_code == 401
    token = client.get_cookie("studio_session", domain="127.0.0.1").value
    client.delete("/api/session", headers=HEAD)
    other.set_cookie("studio_session", token, domain="127.0.0.1")
    assert other.get("/api/health", headers=HEAD).status_code == 401  # signing out ends the session itself, not only the cookie


def test_there_is_always_an_admin(client):
    assert client.put("/api/people/ada", headers=HEAD, json={"role": "viewer"}).status_code == 409
    assert client.delete("/api/people/ada", headers=HEAD).status_code == 409
    client.post("/api/people", headers=HEAD, json={"name": "Bea", "role": "admin", "password": PASSWORD})
    assert client.post("/api/people", headers=HEAD, json={"name": "BEA", "role": "admin", "password": PASSWORD}).status_code == 409
    assert client.delete("/api/people/Ada", headers=HEAD).status_code == 204
    assert client.get("/api/people", headers=HEAD).status_code == 401


def test_guessing_passwords_is_slowed_down(app, client):
    def tries(name, password):
        return app.test_client().post("/api/session", headers=HEAD, json={"name": name, "password": password}).status_code

    assert [tries("Ada", "wrong") for _ in range(6)] == [403] * 5 + [429]
    assert tries("Ada", PASSWORD) == 429 and tries("nobody", "wrong") == 403


def test_page_knows_the_api(client):
    assert '<meta name="studio-api" content="/api">' in client.get("/", headers=HEAD).get_data(as_text=True)


@pytest.mark.parametrize("change, words", [
    ({"secret": "PATH"}, "STUDIO_"), ({"secret": "STUDIO_NOT_SET"}, "is empty"),
    ({"host": "127.0.0.1:1", "secret": ""}, "No PostgreSQL server"), ({"user": ""}, "are needed"), ({"type": "oracle"}, "Only PostgreSQL")])
def test_connection_problems_are_explained(client, change, words):
    c = {"type": "postgresql", "host": "127.0.0.1", "database": "d", "user": "u", "secret": ""} | change
    r = client.post("/api/sources/tables", headers=HEAD, json={"connection": c})
    assert r.status_code == 422 and words in r.get_json()["error"]


def test_assistant_needs_its_model(client):
    assert client.get("/api/health", headers=HEAD).get_json()["assistant"] is False
    assert client.post("/api/assistant/match", headers=HEAD, json={"question": "x", "items": {"a": ["b"]}}).status_code == 503


def test_assistant_picks_or_asks(tmp_path):
    a, seen = Assistant(tmp_path), []
    points = {"revenue": [1, 0, 0], "sales target": [0.95, 0.31, 0], "staff": [0, 0, 1], "how much did we earn": [1, 0.17, 0], "who works here": [0, 0, 2], "weather": [0, -1, 0], "what share of staff": [0, 0, 1], "staff share": [0, 0.3, 1]}
    a.embed = lambda text: seen.append(text) or points[text.lower()]
    items = {"revenue": ["Revenue"], "target": ["Sales target"], "staff": ["Staff"]}
    assert a.match("who works here in 2026", items)["pick"] == "staff" and seen[0] == "who works here"
    unsure = a.match("how much did we earn", items)
    assert unsure["pick"] is None and set(unsure["choices"]) == {"revenue", "target"}
    assert a.match("weather", items) == {"pick": None, "choices": [], "score": 0.0}
    assert a.match("what share of staff", {"n": ["Staff"], "r": ["Staff share"]}, {"r"})["pick"] == "r"
    assert len(seen) == 8  # every text is turned into a vector once


@pytest.fixture
def source():
    if not os.environ.get("STUDIO_TEST_HOST"):
        pytest.skip("no test server")
    import psycopg
    c = {"type": "postgresql", "host": os.environ["STUDIO_TEST_HOST"], "database": os.environ["STUDIO_TEST_DB"], "user": os.environ["STUDIO_TEST_USER"], "secret": "STUDIO_TEST_PASSWORD"}
    host, port = c["host"].split(":")
    with psycopg.connect(host=host, port=port, dbname=c["database"], user=c["user"], password=os.environ[c["secret"]]) as db:
        db.execute("""
DROP SCHEMA IF EXISTS studio_test CASCADE; CREATE SCHEMA studio_test;
CREATE TYPE studio_test.mood AS ENUM ('ok', 'bad'); CREATE DOMAIN studio_test.money2 AS numeric(12, 2);
CREATE TABLE studio_test."Order Items" (id bigint PRIMARY KEY, "Unit Price" studio_test.money2, day date, at timestamptz, note text, mood studio_test.mood, paid boolean, extra jsonb, huge bigint);
INSERT INTO studio_test."Order Items" VALUES
 (1, 10.25, '2026-01-31', '2026-01-31 10:00+00', 'Hà Nội', 'ok', true, '{}', 9007199254740993),
 (2, NULL, 'infinity', NULL, '', NULL, NULL, NULL, NULL), (3, 'NaN', '1969-12-31', NULL, 'Hà Nội', 'bad', false, NULL, 1);
CREATE TABLE studio_test.child (a int, item bigint REFERENCES studio_test."Order Items" (id), PRIMARY KEY (a, item));""")
    return c


def test_postgres_tables_and_values(client, source):
    r = client.post("/api/sources/tables", headers=HEAD, json={"connection": source})
    tables = {t["name"]: t for t in r.get_json() if t["schema"] == "studio_test"}
    assert tables["child"]["primary_key"] == ["a", "item"]
    assert tables["child"]["foreign_keys"] == [{"columns": ["item"], "schema": "studio_test", "table": "Order Items", "to_columns": ["id"]}]
    assert tables["Order Items"]["skipped"] == ["extra"] and tables["Order Items"]["view"] is False
    t = client.post("/api/sources/read", headers=HEAD, json={"connection": source, "schema": "studio_test", "table": "Order Items"}).get_json()
    packed, blob = t["data"]["tables"]["table"], gzip.decompress(base64.b64decode(t["data"]["bin"]))
    assert packed["rows"] == 3

    def column(name):
        c = packed["cols"][name]
        size = 3 * (4 if c["w"] == "i4" else 8)
        v = array("i" if c["w"] == "i4" else "d", blob[c["at"]:c["at"] + size])
        return [None if x == -1 else c["dict"][x] for x in v] if "dict" in c else [None if math.isnan(x) else x for x in v]

    assert column("id") == [1, 2, 3] and column("Unit Price") == [10.25, None, None]
    assert column("day") == [20484, None, -1] and column("at") == [20484, None, None]
    assert column("note") == ["Hà Nội", None, "Hà Nội"] and column("mood") == ["ok", None, "bad"] and column("paid") == ["true", None, "false"]
    assert column("huge") == ["9007199254740993", None, "1"]


def test_postgres_missing_table(client, source):
    r = client.post("/api/sources/read", headers=HEAD, json={"connection": source, "schema": "studio_test", "table": 'x"; DROP SCHEMA studio_test; --'})
    assert r.status_code == 422


def test_postgres_wrong_password(client, source, monkeypatch):
    monkeypatch.setenv("STUDIO_WRONG", "nope")
    r = client.post("/api/sources/tables", headers=HEAD, json={"connection": {**source, "secret": "STUDIO_WRONG"}})
    assert "refused the user or the password" in r.get_json()["error"]
