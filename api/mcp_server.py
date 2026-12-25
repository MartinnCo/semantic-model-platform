"""MCP server: other AI tools and chatbots read the KPIs of published models here.

A model is served once it has a published version, and always in its latest published version; drafts are never read.
It only reads, returns totals and never rows of people, and answers this computer only.
It does not ask for the Studio's login: any program on this computer can read these totals, so never put this port online as it is.

run.py starts it over HTTP next to the Studio. For AI tools that start servers themselves:  python run.py --mcp-stdio
"""
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path
from threading import Lock

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

WORKER = Path(__file__).with_name("kpi_worker.js")
USABLE = ("reviewed", "certified")
INSTRUCTIONS = """Semantic Studio serves KPIs that people have defined and reviewed. Never compute a KPI yourself and never guess a number.
1. search_metrics finds the model and KPI a question means, in any language. If several fit, or none does, ask the user which one they mean.
2. describe_metric shows the definition, the dimensions and their values.
3. query_metric returns the numbers.
In the answer, name the KPI, its unit, the period, and its status (reviewed or certified). KPIs of different models are separate: never mix them."""


class Engine:
    """The Studio's own KPI engine, running in Node.js, so an AI gets the same numbers as the screens."""

    def __init__(self, store):
        self.store, self.lock, self.process = store, Lock(), None

    def _send(self, message):
        if self.process is None or self.process.poll() is not None:
            node = shutil.which("node")
            if not node:
                raise ToolError("Node.js is not installed on the computer that runs Semantic Studio. Install it from nodejs.org, then restart the Studio")
            self.process = subprocess.Popen([node, str(WORKER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
        try:
            self.process.stdin.write(json.dumps(message) + "\n")
            self.process.stdin.flush()
            line = self.process.stdout.readline()
        except OSError:
            line = ""
        if not line:
            self.process.kill()
            self.process = None
            raise ToolError("The KPI engine stopped. Try again")
        return json.loads(line)

    def run(self, job, doc, args):
        model, version = doc["versions"][0]["model"], doc["versions"][0]
        message = {"job": job, "id": doc["id"], "key": f"{version['v']}|{version['at']}", "args": args}
        with self.lock:
            answer = self._send(message)
            if answer.get("load"):
                tables = {k: json.loads(body) for k in {d.get("data") for d in model["datasets"]} if k and (body := self.store.get("tables", k))}
                loaded = self._send({"job": "load", "id": doc["id"], "key": message["key"], "model": model, "tables": tables})
                answer = self._send(message) if "result" in loaded else loaded
        if "refused" in answer:
            raise ToolError(answer["refused"])
        if "result" not in answer:
            raise ToolError("The KPI engine could not answer. The Studio window shows the reason")
        return answer["result"]


def words(text):
    """Lower case words without accents."""
    plain = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return set(re.findall(r"\w+", "".join(c for c in plain if not unicodedata.combining(c))))


def create_mcp(store):
    server = MCPServer("semantic-studio", title="Semantic Studio", instructions=INSTRUCTIONS)
    engine = Engine(store)
    read_only = ToolAnnotations(read_only_hint=True, open_world_hint=False)

    def published():
        return {d["id"]: d for d in map(json.loads, store.all("models")) if d.get("versions")}

    def find(model):
        docs = published()
        if model not in docs:
            raise ToolError(f'There is no published model "{model}". Published models: {", ".join(docs) or "none yet"}')
        return docs[model]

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
        return {**about(doc), "metric": metric, **engine.run("describe", doc, {"metric": metric})}

    @server.tool(annotations=read_only)
    def query_metric(model: str, metric: str, period: str | None = None, by: str | None = None, filters: dict[str, list[str]] | None = None) -> dict:
        """Compute one KPI. Values in % are already multiplied by 100.

        period: 2026, 2026-Q3, 2026-04 or all. Without it, the latest year in the data.
        by: one dimension to split by. A time dimension gives a trend. describe_metric lists the names.
        filters: dimension name to the values to keep, for example {"gender": ["FEMALE"]}.
        """
        doc = find(model)
        return {**about(doc), **engine.run("query", doc, {"metric": metric, "period": period, "by": by, "filters": filters})}

    return server
