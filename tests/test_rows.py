"""Row rules and small groups.  Run:  python -m pytest tests   (needs Node.js)"""
import shutil

import pytest
from test_access import EMPLOYEE, answer, close, fields, group, studio  # noqa: F401
from test_api import HEAD, app, client, join  # noqa: F401
from test_mcp import BASELINE, ask

from api.mcp_server import create_mcp
from api.packing import Column, pack
from api.storage import Storage

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node.js is not installed")
UNIT = "sample:hr:dim_org_unit"
DATA_CENTER = [{"dim": "center", "values": ["Data Center"]}]


def limit(c, rows, scope=UNIT, item="center_name", status=204):
    r = c.put("/api/rows", headers=HEAD, json={"scopes": [scope], "item": item, "rows": rows})
    assert r.status_code == status, r.get_json()


def view(c, key="hr"):
    return c.get(f"/api/models/{key}/view", headers=HEAD).get_json()


def test_a_person_gets_the_numbers_of_their_rows(app, studio):  # noqa: F811
    vic = join(app, studio, "Vic", "viewer")
    names = list(BASELINE["kpis"])
    filtered = {(n, by): answer(vic, n, filters=DATA_CENTER, by=by) for n in names for by in (None, "org_unit", "gender", "quarter")}
    units = set(answer(vic, by="org_unit", filters=DATA_CENTER))
    limit(studio, {"user:Vic": ["Data Center"]})
    # every KPI, ratios and averages included, is what a filter would give
    assert {(n, by): answer(vic, n, by=by) for n, by in filtered} == filtered
    assert answer(vic)[""] == 202 and answer(studio)[""] == BASELINE["kpis"]["headcount"]
    # no way to other rows, and no trace of them
    assert set(answer(vic, by="center")) == {"Data Center"} and answer(vic, filters=[{"dim": "center", "values": ["Software Center"]}]) == {"": 0}
    seen = view(vic)
    assert seen["values"]["center"] == ["Data Center"] and units <= set(seen["values"]["org_unit"]) < set(view(studio)["values"]["org_unit"])
    assert seen["scope"] == [{"label": "Center", "values": ["Data Center"]}] and view(studio)["scope"] == []
    sql = vic.post("/api/models/hr/query", headers=HEAD, json={"queries": [{"metric": "headcount", "period": "2026"}]}).get_json()[0]["sql"]
    assert "'Data Center'" in sql


def test_lists_add_up_and_everyone_else_sees_nothing(app, studio):  # noqa: F811
    vic, wes, dan = join(app, studio, "Vic", "viewer"), join(app, studio, "Wes", "viewer"), join(app, studio, "Dan", "designer")
    a, b = group(studio, "A", "Vic", "Wes"), group(studio, "B", "Vic")
    centers = answer(vic, by="center")
    limit(studio, {f"group:{a}": ["Data Center"], f"group:{b}": ["Software Center"], "user:Dan": None})
    assert answer(vic)[""] == centers["Data Center"] + centers["Software Center"] and answer(wes)[""] == centers["Data Center"]
    eve = join(app, studio, "Eve", "viewer")
    assert "do not have access to any rows" in answer(eve) and view(eve)["values"]["center"] == []
    limit(studio, {f"group:{a}": ["Data Center"], "": None})
    assert answer(eve) == answer(studio) and answer(wes)[""] == centers["Data Center"]
    # nobody is signed in to the MCP server, so it refuses even when everyone else sees all rows
    total, about = ask(create_mcp(Storage(app.config["TEST_FOLDER"])), ("query_metric", {"model": "hr", "metric": "headcount"}), ("describe_metric", {"model": "hr", "metric": "headcount"}))
    assert "any rows" in total and "any rows" in about
    # leaving the group leaves its list; a removed group opens nothing
    limit(studio, {f"group:{a}": ["Data Center"]})
    assert studio.delete(f"/api/groups/{a}", headers=HEAD).status_code == 204
    assert "any rows" in answer(wes) and studio.get("/api/rows", headers=HEAD).get_json() == [{"scope": UNIT, "item": "center_name", "rows": {"": []}}]
    limit(studio, None)
    assert answer(wes) == answer(studio)
    for bad in ({"user:Nobody": None}, {"user:Vic": "Data Center"}, {"": ["Data Center"]}, {"user:Vic": [1]}, []):
        limit(studio, bad, status=400)
    assert dan.put("/api/rows", headers=HEAD, json={}).status_code == dan.get("/api/rows", headers=HEAD).status_code == 403


def test_who_builds_models_only_views_while_limited(app, studio):  # noqa: F811
    dan = join(app, studio, "Dan", "designer")
    model = studio.get("/api/store/models/hr", headers=HEAD).get_json()
    assert fields(dan, UNIT) != 403
    limit(studio, {"user:Dan": ["Data Center"]})
    assert fields(dan, UNIT) == fields(dan, EMPLOYEE) == 403 and answer(dan)[""] == 202
    me = dan.get("/api/session", headers=HEAD).get_json()["user"]
    assert me["can"] == ["view"] and me["limited"] and "questions" not in dan.get("/api/store/models/hr", headers=HEAD).get_json()["model"]
    for r in (dan.put("/api/store/models/hr", headers=HEAD, json=model), dan.post("/api/sources/read", headers=HEAD, json={}), dan.put("/api/store/tables/t9", headers=HEAD, json={})):
        assert r.status_code == 403 and "part of the rows" in r.get_json()["error"]
    limit(studio, {"user:Dan": None})
    assert fields(dan, UNIT) != 403


def test_no_number_when_the_rule_cannot_be_applied(app, studio):  # noqa: F811
    vic = join(app, studio, "Vic", "viewer")
    doc = studio.get("/api/store/models/hr", headers=HEAD).get_json()
    limit(studio, {"user:Vic": ["Data Center"]})
    model = doc["model"]
    model["metrics"].append({"name": "people_rows", "label": "Rows", "type": "simple", "dataset": "dim_employee", "agg": "count", "status": "draft"})
    studio.put("/api/store/models/hr", headers=HEAD, json=doc)
    assert "chosen by Center" in answer(vic, "people_rows") and answer(vic)[""] == 202
    # the same tables without the one the rule is about
    model["datasets"] = [d for d in model["datasets"] if d["name"] != "dim_org_unit"]
    studio.put("/api/store/models/hr2", headers=HEAD, json={"id": "hr2", "model": model, "versions": []})
    assert "error" in vic.post("/api/models/hr2/query", headers=HEAD, json={"queries": [{"metric": "headcount", "period": "2026"}]}).get_json()
    assert answer(studio, key="hr2")[""] == BASELINE["kpis"]["headcount"]
    # a closed field can still choose rows
    close(studio, "field", UNIT, "center_name")
    assert answer(vic)[""] == 202 and "do not have access" in answer(vic, by="center")


def save_staff(c, key, people, data="t1"):
    """people: (code, team, sex, pay)"""
    cols = {"code": Column("string"), "team": Column("string"), "sex": Column("string"), "pay": Column("decimal")}
    for row in people:
        for col, v in zip(cols.values(), row):
            col.add(v)
    assert c.put(f"/api/store/tables/{data}", headers=HEAD, json=pack("table", len(people), cols)).status_code == 204
    columns = [{"name": n, "label": n.title(), "type": "decimal" if n == "pay" else "string"} for n in cols]
    kpi = {"type": "simple", "dataset": "staff", "status": "reviewed"}
    metrics = [{**kpi, "name": "heads", "label": "Heads", "agg": "count_distinct", "column": "code"}, {**kpi, "name": "pay", "label": "Pay", "agg": "avg", "column": "pay"},
               {**kpi, "name": "men", "label": "Men", "agg": "count_distinct", "column": "code", "filter": "staff.sex = 'M'"},
               {"type": "ratio", "name": "male", "label": "Male", "numerator": "men", "denominator": "heads", "status": "reviewed"}, {"type": "derived", "name": "women", "label": "Women", "expression": "heads - men", "status": "reviewed"}]
    model = {"label": "Staff", "datasets": [{"name": "staff", "label": "Staff", "data": data, "role": "fact", "columns": columns}], "relationships": [], "metrics": metrics, "dimensions": [{"name": n, "label": n.title(), "column": f"staff.{n}"} for n in ("team", "sex")]}
    assert c.put(f"/api/store/models/{key}", headers=HEAD, json={"id": key, "model": model, "versions": [{"v": "1.0.0", "at": "now", "note": "", "model": model}]}).status_code == 204


def staff(**teams):
    """staff(A=(6, 1)): team A has 6 women and 1 man"""
    return [(f"{t}{s}{i}", t, s, 10.0) for t, sizes in teams.items() for s, n in zip("FM", sizes) for i in range(n)]


def test_small_groups_are_hidden(app, client):  # noqa: F811
    vic, wes = join(app, client, "Vic", "viewer"), join(app, client, "Wes", "viewer")
    save_staff(client, "s", staff(A=(20, 0), B=(1, 0), C=(8, 0), D=(30, 1)))

    def get(c, metric="heads", **q):
        return answer(c, metric, "s", period="all", **q)

    def only(dim, *values):
        return {"filters": [{"dim": dim, "values": list(values)}]}

    assert get(vic, by="team") == {"A": 20, "B": 1, "C": 8, "D": 31}
    close(client, "people", "t1", "code", ["user:Wes"])
    # B alone would follow from the total, so the next smallest team is hidden too. Averages as well
    assert get(vic, by="team") == {"A": 20, "B": "hidden", "C": "hidden", "D": 31}
    assert get(vic, "pay", by="team") == {"A": 10, "B": "hidden", "C": "hidden", "D": 10}
    assert get(vic)[""] == 60 and get(wes, by="team")["B"] == 1 and view(vic, "s")["few"] == 5 and view(wes, "s")["few"] == 0
    # filters say no more than splits do
    assert get(vic, **only("team", "B"))[""] == get(vic, **only("team", "C"))[""] == get(vic, **only("team", "A", "B"))[""] == "hidden"
    assert get(vic, **only("team", "B", "C"))[""] == 9 and get(vic, **only("team", "A"))[""] == 20 and get(vic, **only("team", "none"))[""] == 0
    # D has one man: neither the women of D nor, through them, their share in all teams may give him away
    assert get(vic, by="sex") == {"F": "hidden", "M": "hidden"} and get(vic, **only("sex", "F"))[""] == "hidden"
    assert get(vic, by="team", **only("sex", "F"))["D"] == "hidden"
    # what is built on a hidden figure is hidden
    assert get(vic, "men")[""] == get(vic, "male")[""] == get(vic, "women")[""] == "hidden" and get(vic, "men", by="team") == {"D": "hidden"}
    # MCP, and new contents of the table
    save_staff(client, "s", staff(A=(3, 0), B=(9, 0), C=(2, 0)), "t2")
    split, one = ask(create_mcp(Storage(app.config["TEST_FOLDER"])), ("query_metric", {"model": "s", "metric": "pay", "by": "team"}), ("query_metric", {"model": "s", "metric": "pay", "filters": {"team": ["C"]}}))
    assert {r["key"]: (r["value"], r.get("hidden")) for r in split["rows"]} == {"A": (None, True), "B": (10, None), "C": (None, True)}
    assert one["value"] is None and one["hidden"]
    close(client, "people", "t2", "code", None)
    assert get(vic, by="team") == {"A": 3, "B": 9, "C": 2}


def test_small_groups_in_the_hr_sample(app, studio):  # noqa: F811
    vic = join(app, studio, "Vic", "viewer")
    before = {n: answer(vic, n) for n in BASELINE["kpis"]}
    q = {"metric": "average_age", "by": "job_title", "filters": [{"dim": "org_unit", "values": ["Software Center"]}, {"dim": "gender", "values": ["FEMALE"]}]}
    heads, ages = answer(vic, **{**q, "metric": "headcount"}), answer(vic, **q)
    assert 1 in heads.values()
    for d in studio.get("/api/store/models/hr", headers=HEAD).get_json()["model"]["datasets"]:
        if any(c["name"] == "employee_code" for c in d["columns"]):
            close(studio, "people", d["data"], "employee_code")
    assert {n: answer(vic, n) for n in BASELINE["kpis"]} == before
    after = answer(vic, **q)
    assert all(after[k] == "hidden" for k, n in heads.items() if n < 5) and all(v in ("hidden", ages[k]) for k, v in after.items())
    limit(studio, {"user:Vic": ["Data Center"]})
    assert answer(vic)[""] == 202


@pytest.fixture(autouse=True)
def folder(app, tmp_path):  # noqa: F811
    app.config["TEST_FOLDER"] = tmp_path
