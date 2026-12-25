"""API tests.  Run:  python -m pytest tests

The PostgreSQL tests need a server they may create tables on; without these variables they are skipped:
STUDIO_TEST_HOST (host:port), STUDIO_TEST_DB, STUDIO_TEST_USER, STUDIO_TEST_PASSWORD
"""
import base64
import gzip
import math
import os
import sys
from array import array
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from api.app import create_app  # noqa: E402
from api.assistant import Assistant  # noqa: E402

HEAD = {"X-Studio": "1", "Host": "127.0.0.1:5050"}


@pytest.fixture
def client(tmp_path):
    return create_app(tmp_path).test_client()


def test_store_round_trip(client):
    url = "/api/store/models/m1"
    assert client.get(url, headers=HEAD).status_code == 404
    assert client.put(url, headers=HEAD, data='{"id":"m1","t":"é"}').status_code == 204
    assert client.get(url, headers=HEAD).get_json() == {"id": "m1", "t": "é"}
    assert client.get("/api/store/models", headers=HEAD).get_json() == [{"id": "m1", "t": "é"}]
    client.put("/api/store/tables/t1", headers=HEAD, data="{}")
    assert client.get("/api/store/tables", headers=HEAD).get_json() == ["t1"]
    assert client.delete(url, headers=HEAD).status_code == 204
    assert client.get("/api/store/models", headers=HEAD).get_json() == []


def test_store_refuses_bad_input(client):
    assert client.put("/api/store/models/m1", headers=HEAD, data="not json").status_code == 400
    assert client.put("/api/store/users/m1", headers=HEAD, data="{}").status_code == 404


def test_other_websites_are_refused(client):
    assert client.get("/api/health", headers={"Host": "127.0.0.1:5050"}).status_code == 403
    assert client.get("/api/health", headers={**HEAD, "Host": "evil.example"}).status_code == 403
    assert "Access-Control-Allow-Origin" not in client.get("/api/health", headers=HEAD).headers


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
