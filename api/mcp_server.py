"""MCP server: other AI tools and chatbots read the KPIs of published models here.

A model is served once it has a published version, and always in its latest published version; drafts are never read.
It only reads, returns totals and never rows of people, and answers this computer only.
It does not ask for the Studio's login: any program on this computer can read these totals, so never put this port online as it is.
As nobody is signed in, tables and fields that are closed to some people are closed here to everyone, and so is data of which some people see part of the rows.

run.py starts it over HTTP next to the Studio. For AI tools that start servers themselves:  python run.py --mcp-stdio
"""
import json
import re
import unicodedata

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .accounts import Accounts
from .gate import Engine, EngineError

USABLE = ("reviewed", "certified")
INSTRUCTIONS = """Semantic Studio serves KPIs that people have defined and reviewed. Never compute a KPI yourself and never guess a number.
1. search_metrics finds the model and KPI a question means, in any language. If several fit, or none does, ask the user which one they mean.
2. describe_metric shows the definition, the dimensions and their values.
3. query_metric returns the numbers. "hidden": true means the figure is about very few people: say that it is hidden, and never estimate it or work it out from other numbers.
In the answer, name the KPI, its unit, the period, and its status (reviewed or certified). KPIs of different models are separate: never mix them."""


def words(text):
    """Lower case words without accents."""
    plain = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return set(re.findall(r"\w+", "".join(c for c in plain if not unicodedata.combining(c))))


def create_mcp(store, engine=None):
    server = MCPServer("semantic-studio", title="Semantic Studio", instructions=INSTRUCTIONS)
    engine, accounts = engine or Engine(store), Accounts(store.file)
    read_only = ToolAnnotations(read_only_hint=True, open_world_hint=False)

    def published():
        return {d["id"]: d for d in map(json.loads, store.all("models")) if d.get("versions")}

    def find(model):
        docs = published()
        if model not in docs:
            raise ToolError(f'There is no published model "{model}". Published models: {", ".join(docs) or "none yet"}')
        return docs[model]

    def run(job, doc, args):
        version = doc["versions"][0]
        try:
            return engine.run(job, f"{doc['id']}|published", f"{version['v']}|{version['at']}", version["model"], args, **accounts.sight(None))
        except EngineError as e:
            raise ToolError(str(e)) from e

    def about(doc):
        version = doc["versions"][0]
        return {"model": doc["id"], "model_label": version["model"]["label"], "model_version": version["v"]}

    @server.tool(annotations=read_only)
    def search_metrics(query: str = "", model: str = "") -> dict:
        """Find KPIs by name, synonym or description. Leave query empty to list every KPI.

        query: a few words, for example "headcount". Names and synonyms are mostly in English, so translate other languages.
        model: only search this model id. The "model" of each result is the id the other tools need.
        """
        docs = [find(model)] if model else published().values()
        found = [{**about(d), "metric": m["name"], "label": m["label"], "synonyms": m.get("synonyms", []), "description": m.get("description", ""), "unit": m.get("unit", ""), "status": m["status"]}
                 for d in docs for m in d["versions"][0]["model"]["metrics"] if not m.get("hidden") and m.get("status") in USABLE]
        asked = words(query)
        scores = [len(asked & words(" ".join([m["metric"].replace("_", " "), m["label"], *m["synonyms"], m["description"]]))) for m in found]
        if not asked or not any(scores):
            note = "No KPI has these words. These are all KPIs: pick one only if its definition fits, otherwise ask the user." if found and asked else "" if found else "No reviewed or certified KPI is published yet."
            return {"metrics": found, "note": note}
        ranked = sorted(zip(scores, found), key=lambda x: -x[0])
        return {"metrics": [m for score, m in ranked if score], "note": ""}

    @server.tool(annotations=read_only)
    def describe_metric(model: str, metric: str) -> dict:
        """Definition of one KPI: unit, status, SQL, dates covered, and the dimensions with the values to filter by."""
        doc = find(model)
        return {**about(doc), "metric": metric, **run("describe", doc, {"metric": metric})}

    @server.tool(annotations=read_only)
    def query_metric(model: str, metric: str, period: str | None = None, by: str | None = None, filters: dict[str, list[str]] | None = None) -> dict:
        """Compute one KPI. Values in % are already multiplied by 100.

        period: 2026, 2026-Q3, 2026-04 or all. Without it, the latest year in the data.
        by: one dimension to split by. A time dimension gives a trend. describe_metric lists the names.
        filters: dimension name to the values to keep, for example {"gender": ["FEMALE"]}.
        """
        doc = find(model)
        return {**about(doc), **run("query", doc, {"metric": metric, "period": period, "by": by, "filters": filters})}

    return server
