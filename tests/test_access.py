"""Groups and access rules.  Run:  python -m pytest tests   (needs Node.js)"""
import base64
import gzip
import json
import shutil

import pytest
from test_api import HEAD, app, client, join  # noqa: F401
from test_mcp import BASELINE, ask, hr

from api.mcp_server import create_mcp
from api.packing import Column, pack
from api.storage import Storage

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node.js is not installed")
EMPLOYEE = "sample:hr:dim_employee"


def close(client, kind, scope, item="", who=()):
    r = client.put("/api/access", headers=HEAD, json={"kind": kind, "scopes": [scope], "item": item, "who": None if who is None else list(who)})
    assert r.status_code == 204, r.get_json()


def group(client, name, *people):
    assert client.post("/api/groups", headers=HEAD, json={"name": name, "people": people}).status_code == 204
    return next(g["id"] for g in client.get("/api/groups", headers=HEAD).get_json() if g["name"] == name)


def answer(c, metric="headcount", key="hr", **q):
    r = c.post(f"/api/models/{key}/query", headers=HEAD, json={"queries": [{"metric": metric, "period": "2026", **q}]}).get_json()[0]
    return r["error"] if "error" in r else dict(map(tuple, r["rows"]))


@pytest.fixture
def studio(client):  # noqa: F811
    model = hr()
    model.pop("dashboard", None)
    model["dashboards"] = [{"id": "main", "label": "Main", "widgets": [{"id": "w1", "type": "kpi", "metric": "headcount"}, {"id": "w2", "type": "kpi", "metric": "turnover_rate"}]}, {"id": "d2", "label": "Second", "widgets": []}]
    model["connections"] = [{"id": "c1", "host": "db.internal", "user": "reader"}]
    model["dimensions"].append({"name": "person", "label": "Person", "column": "dim_employee.full_name"})
    next(m for m in model["metrics"] if m["name"] == "headcount").pop("dimensions")
    assert client.put("/api/store/models/hr", headers=HEAD, json={"id": "hr", "model": model, "versions": [{"v": "1.0.0", "at": "now", "note": "", "model": model}]}).status_code == 204
    return client


def fields(c, key=EMPLOYEE):
    r = c.get(f"/api/store/tables/{key}", headers=HEAD)
    return set(r.get_json()["tables"]["table"]["cols"]) if r.status_code == 200 else r.status_code


def test_viewers_get_numbers_and_no_rows(app, studio):  # noqa: F811
    vic = join(app, studio, "Vic", "viewer")
    assert fields(vic) == 403 and vic.get("/api/store/tables", headers=HEAD).status_code == 403
    for name, value in BASELINE["kpis"].items():
        assert answer(vic, name)[""] == pytest.approx(value, abs=1e-3), name
    text = "".join(vic.get(u, headers=HEAD).get_data(as_text=True) for u in ("/api/store/models", "/api/store/models/hr"))
    assert "db.internal" not in text and "expected" not in text
    view = vic.get("/api/models/hr/view", headers=HEAD).get_json()
    assert view["values"]["person"] is None and "single people" in view["reach"]["headcount"]["person"] and view["values"]["gender"] == ["FEMALE", "MALE"]
    assert "single people" in answer(vic, by="person") and "single people" in answer(vic, filters=[{"dim": "person", "values": ["x"]}])
    # the page itself is open to strangers, so it carries no rows either
    assert '"bin"' not in app.test_client().get("/", headers=HEAD).get_data(as_text=True)


def test_closed_dashboards_and_charts(app, studio):  # noqa: F811
    vic, wes, dan = join(app, studio, "Vic", "viewer"), join(app, studio, "Wes", "viewer"), join(app, studio, "Dan", "designer")

    def seen(c):
        doc = next(d for d in c.get("/api/store/models", headers=HEAD).get_json() if d["id"] == "hr")
        assert doc["model"]["dashboards"] == c.get("/api/store/models/hr", headers=HEAD).get_json()["model"]["dashboards"]
        return {d["id"]: [w["id"] for w in d["widgets"]] for d in doc["model"]["dashboards"]}

    everything = {"main": ["w1", "w2"], "d2": []}
    assert seen(vic) == everything
    close(studio, "dashboard", "hr", "d2", [f"group:{group(studio, 'Finance', 'Vic')}"])
    close(studio, "chart", "hr", "w2", ["user:Wes"])
    assert seen(vic) == {"main": ["w1"], "d2": []} and seen(wes) == {"main": ["w1", "w2"]}
    assert seen(dan) == seen(studio) == everything  # people who build see what they edit
    copy = studio.get("/api/store/models/hr", headers=HEAD).get_json() | {"id": "hr2", "copyOf": "hr"}
    assert dan.put("/api/store/models/hr2", headers=HEAD, json=copy).status_code == 200  # saved, with its KPIs back to draft
    copied = vic.get("/api/store/models/hr2", headers=HEAD).get_json()
    assert [w["id"] for d in copied["model"]["dashboards"] for w in d["widgets"]] == ["w1"]
    close(studio, "chart", "hr", "w2", None)
    assert seen(vic) == everything
    old = {"id": "old", "model": {"datasets": [], "metrics": [], "dashboard": [{"type": "kpi", "metric": "a"}, {"type": "kpi", "metric": "b"}]}, "versions": []}
    studio.put("/api/store/models/old", headers=HEAD, json=old)
    close(studio, "chart", "old", "w1")
    assert vic.get("/api/store/models/old", headers=HEAD).get_json()["model"]["dashboards"] == [{"id": "main", "label": "Main dashboard", "widgets": [{"id": "w2", "type": "kpi", "metric": "b"}]}]


def test_a_closed_field_is_closed_everywhere(app, studio):  # noqa: F811
    vic, wes, dan = join(app, studio, "Vic", "viewer"), join(app, studio, "Wes", "viewer"), join(app, studio, "Dan", "designer")
    server = create_mcp(Storage(app_folder(app)))
    female = BASELINE["kpis"]["female_ratio"]
    assert "gender" in fields(dan) and sum(answer(vic, by="gender").values()) == answer(vic)[""]
    for table in (EMPLOYEE, "sample:hr:fact_headcount"):  # the snapshot holds its own copy of the field
        close(studio, "field", table, "gender", ["user:Wes"])
    for q in ({"by": "gender"}, {"filters": [{"dim": "gender", "values": ["FEMALE"]}]}, {"metric": "female_ratio"}):
        assert "You do not have access to" in answer(vic, **q), q
    assert answer(vic)[""] == BASELINE["kpis"]["headcount"]  # what does not need the field still works, joins included
    assert answer(wes, "female_ratio")[""] == pytest.approx(female, abs=1e-3) and answer(studio, "female_ratio")[""] == pytest.approx(female, abs=1e-3)
    assert "gender" not in fields(dan) and "gender" in fields(studio)
    view = vic.get("/api/models/hr/view", headers=HEAD).get_json()
    assert view["values"]["gender"] is None and "gender" in view["reach"]["headcount"]
    # nobody is signed in to the MCP server
    base = {"model": "hr", "period": "2026"}
    total, ratio, split, about = ask(server, ("query_metric", {**base, "metric": "headcount"}), ("query_metric", {**base, "metric": "female_ratio"}), ("query_metric", {**base, "metric": "headcount", "by": "gender"}), ("describe_metric", {"model": "hr", "metric": "headcount"}))
    assert total["value"] == BASELINE["kpis"]["headcount"] and "do not have access" in ratio and "cannot be split" in split
    assert "gender" not in [d["name"] for d in about["dimensions"]]


def app_folder(app):  # noqa: F811
    return app.config["TEST_FOLDER"]


@pytest.fixture(autouse=True)
def folder(app, tmp_path):  # noqa: F811
    app.config["TEST_FOLDER"] = tmp_path


def test_a_closed_table_closes_rows_counts_and_calculated_fields(app, studio):  # noqa: F811
    vic, dan = join(app, studio, "Vic", "viewer"), join(app, studio, "Dan", "designer")
    model = studio.get("/api/store/models/hr", headers=HEAD).get_json()["model"]
    model["metrics"].append({"name": "people_rows", "label": "Rows", "type": "simple", "dataset": "dim_employee", "agg": "count", "status": "draft"})
    model["datasets"][[d["name"] for d in model["datasets"]].index("dim_employee")]["columns"].append({"name": "x_calc", "label": "X", "type": "string", "expression": "UPPER(dim_employee.gender)"})
    model["dimensions"].append({"name": "x", "label": "X", "column": "dim_employee.x_calc"})
    studio.put("/api/store/models/hr", headers=HEAD, json={"id": "hr", "model": model, "versions": []})
    assert answer(vic, "people_rows")[""] > 0 and set(answer(vic, by="x")) == {"FEMALE", "MALE"}
    close(studio, "table", EMPLOYEE)
    assert "do not have access" in answer(vic, "people_rows") and "do not have access" in answer(vic, by="x")
    assert answer(vic)[""] == BASELINE["kpis"]["headcount"]
    assert fields(dan) == set() and "full_name" in fields(studio)
    assert vic.post("/api/models/none/query", headers=HEAD, json={"queries": []}).status_code == 404 and vic.post("/api/models/hr/query", headers=HEAD, json=[]).status_code == 400


def test_rules_follow_the_data(app, client):  # noqa: F811
    """New contents, copies and other names of a table do not open what is closed."""
    dan, eve = join(app, client, "Dan", "designer"), join(app, client, "Eve", "designer")

    def upload(c, key, *values):
        a, b = Column("decimal"), Column("string")
        for v in values:
            a.add(v), b.add(f"n{v}")
        assert c.put(f"/api/store/tables/{key}", headers=HEAD, json=pack("table", len(values), {"pay": a, "name": b})).status_code == 204

    def save(c, key, data, name="s"):
        columns = [{"name": "pay", "label": "Pay", "type": "decimal"}, {"name": "name", "label": "Name", "type": "string"}]
        source = {"schema": "public", "table": "staff"}
        model = {"datasets": [{"name": name, "label": "S", "data": data, "columns": columns, "source": source}], "metrics": [], "relationships": [], "dimensions": []}
        return c.put(f"/api/store/models/{key}", headers=HEAD, json={"id": key, "model": model, "versions": []}).status_code

    upload(client, "t1", 1, 2)
    assert save(client, "m1", "t1") == 204
    close(client, "field", "t1", "pay", ["user:Eve"])
    assert fields(dan, "t1") == {"name"} and fields(eve, "t1") == {"pay", "name"}
    r = dan.get("/api/store/tables/t1", headers=HEAD).get_json()
    assert r["closed"] == ["pay"] and len(gzip.decompress(base64.b64decode(r["bin"]))) == 8  # the bytes are gone too, not only the name
    assert save(dan, "m2", "t1", name="other") == 204 and fields(dan, "t1") == {"name"}
    # Dan got the table without the field, so his version may not replace it
    upload(dan, "t2", 3)
    assert save(dan, "m1", "t2") == 409
    upload(eve, "t3", 4)
    assert save(eve, "m1", "t3") == 204 and fields(dan, "t3") == {"name"}
    source = {"connection": {"type": "postgresql", "host": "h", "database": "d", "user": "u"}, "schema": "public", "table": "staff"}
    assert dan.post("/api/sources/read", headers=HEAD, json=source).status_code == 403


def test_groups(app, client):  # noqa: F811
    join(app, client, "Vic", "viewer")
    a = group(client, "Finance", "Vic")
    close(client, "table", "t1", who=[f"group:{a}", "user:Vic"])
    assert client.post("/api/groups", headers=HEAD, json={"name": "finance", "people": []}).status_code == 409
    assert client.post("/api/groups", headers=HEAD, json={"name": "HR", "people": ["Nobody"]}).status_code == 400
    assert client.put("/api/groups/99", headers=HEAD, json={"name": "HR", "people": ["Vic"]}).status_code == 404
    assert client.put(f"/api/groups/{a}", headers=HEAD, json={"name": "Money", "people": ["Ada"]}).status_code == 204
    assert client.get("/api/groups", headers=HEAD).get_json() == [{"id": a, "name": "Money", "people": ["Ada"]}]
    # a new person with an old name, or a new group, inherits nothing, and what was closed stays closed
    assert client.delete("/api/people/Vic", headers=HEAD).status_code == client.delete(f"/api/groups/{a}", headers=HEAD).status_code == 204
    assert client.get("/api/access", headers=HEAD).get_json() == [{"kind": "table", "scope": "t1", "item": "", "who": []}]
    assert group(client, "Finance") != a
    assert client.put("/api/access", headers=HEAD, json={"kind": "table", "scopes": ["t1"], "item": "", "who": ["user:Vic"]}).status_code == 400
    boss = join(app, client, "Bo", "approver")
    for method, url in [("GET", "/api/groups"), ("POST", "/api/groups"), ("PUT", "/api/groups/1"), ("DELETE", "/api/groups/1"), ("GET", "/api/access"), ("PUT", "/api/access")]:
        assert boss.open(url, method=method, headers=HEAD, json={}).status_code == 403, url
