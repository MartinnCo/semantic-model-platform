"""MCP server tests with a real MCP client; Node.js is needed.  Run:  python -m pytest tests"""
import asyncio
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from mcp import Client  # noqa: E402
from mcp.client.stdio import StdioServerParameters  # noqa: E402

from api.mcp_server import create_mcp  # noqa: E402
from api.packing import Column, pack  # noqa: E402
from api.storage import Storage  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node.js is not installed")
BASELINE = json.loads((ROOT / "kpi_baseline.json").read_text(encoding="utf-8"))


def hr():
    page = (ROOT / "ui/index.html").read_text(encoding="utf-8")
    model = json.loads(re.search(r'<script[^>]*id="?data"?[^>]*>([\s\S]*?)</script>', page)[1])["samples"]["hr"]["model"]
    for d in model["datasets"]:
        d["data"] = f"sample:hr:{d['source']}"
    return model


def save(store, key, model, versions=1):
    store.put("models", key, json.dumps({"id": key, "model": model, "versions": [{"v": "0.1.0", "at": "today", "note": "", "model": model}] * versions}))


@pytest.fixture
def store(tmp_path):
    return Storage(tmp_path)


def ask(server, *calls, **options):
    """Results of tool calls; a refusal comes back as its text."""
    async def run():
        async with Client(server, **options) as client:
            answers = [await client.call_tool(name, args) for name, args in calls]
            return [a.content[0].text if a.is_error else json.loads(a.content[0].text) for a in answers]
    return asyncio.run(run())


@pytest.mark.parametrize("mode", ["auto", "legacy"])
def test_all_hr_kpis_match_the_baseline(store, mode):
    save(store, "hr", hr())
    names = list(BASELINE["kpis"])
    for name, r in zip(names, ask(create_mcp(store), *[("query_metric", {"model": "hr", "metric": n, "period": "2026"}) for n in names], mode=mode)):
        assert r["value"] / (100 if r["unit"] == "%" else 1) == pytest.approx(BASELINE["kpis"][name], abs=1e-3), name
        assert r["model_version"] == "0.1.0" and r["status"] in ("reviewed", "certified") and r["sql"].startswith("SELECT")


def test_split_filter_and_refusals(store):
    model = hr()
    model["dimensions"].append({"name": "person", "label": "Person", "column": "dim_employee.full_name"})
    next(m for m in model["metrics"] if m["name"] == "headcount").pop("dimensions")
    next(m for m in model["metrics"] if m["name"] == "departures")["status"] = "draft"
    save(store, "hr", model)
    q = {"model": "hr", "metric": "headcount", "period": "2026"}
    total, split, women, trend, person, value, period, draft, helper, timed, meta, other = ask(
        create_mcp(store), ("query_metric", q), ("query_metric", {**q, "by": "gender"}), ("query_metric", {**q, "filters": {"gender": ["female"]}}),
        ("query_metric", {**q, "by": "year_month"}), ("query_metric", {**q, "by": "person"}), ("query_metric", {**q, "filters": {"gender": ["cat"]}}),
        ("query_metric", {**q, "period": "2026-13"}), ("query_metric", {**q, "metric": "departures"}), ("query_metric", {**q, "metric": "nothing"}),
        ("query_metric", {**q, "filters": {"year": ["2025"]}}), ("describe_metric", {"model": "hr", "metric": "headcount"}), ("query_metric", {**q, "model": "x"}))
    assert sum(r["value"] for r in split["rows"]) == total["value"]
    assert women["value"] == next(r["value"] for r in split["rows"] if r["key"] == "FEMALE") and women["filters"] == {"gender": ["FEMALE"]}
    assert [r["key"] for r in trend["rows"]] == [f"2026-{m:02}" for m in range(1, 13)]
    assert "cannot be split" in person and "FEMALE" in value and "not a period" in period and "draft" in draft and "no KPI" in helper and "Use period" in timed
    assert "gender" in [d["name"] for d in meta["dimensions"]] and "person" not in [d["name"] for d in meta["dimensions"]]
    assert "no published model" in other


def test_only_the_latest_published_version_is_served(store):
    a, b = Column("decimal"), Column("decimal")
    a.add(1.5), a.add(2), b.add(10)
    store.put("tables", "t1", json.dumps(pack("table", 2, {"amount": a})))
    store.put("tables", "t2", json.dumps(pack("table", 1, {"amount": b})))

    def model(data, status="reviewed"):
        kpi = {"name": "total", "label": "Total", "type": "simple", "dataset": "s", "agg": "sum", "column": "amount", "status": status, "synonyms": ["Doanh thu"]}
        return {"label": "Shop", "datasets": [{"name": "s", "label": "S", "data": data, "columns": [{"name": "amount", "label": "Amount", "type": "decimal"}]}], "metrics": [kpi]}

    server = create_mcp(store)
    save(store, "draft", model("t1"), versions=0)
    assert ask(server, ("search_metrics", {})) == [{"metrics": [], "note": "No reviewed or certified KPI is published yet."}]
    save(store, "shop", model("t1"))
    query = ("query_metric", {"model": "shop", "metric": "total"})
    [found], [none] = [r["metrics"] for r in ask(server, ("search_metrics", {"query": "doanh thu"}), ("search_metrics", {"query": "weather"}))]
    assert found["model"] == none["model"] == "shop"
    assert ask(server, query)[0]["value"] == 3.5
    doc = json.loads(store.get("models", "shop"))
    doc["versions"].insert(0, {"v": "0.2.0", "at": "later", "model": model("t2")})
    store.put("models", "shop", json.dumps(doc))
    r = ask(server, query)[0]
    assert (r["value"], r["model_version"]) == (10, "0.2.0")


def test_stdio(store, monkeypatch):
    save(store, "hr", hr())
    server = StdioServerParameters(command=sys.executable, args=[str(ROOT / "run.py"), "--mcp-stdio"], env={"STUDIO_DATA": str(store.file.parent)})
    assert ask(server, ("query_metric", {"model": "hr", "metric": "headcount", "period": "2026"}))[0]["value"] == BASELINE["kpis"]["headcount"]
