"""What one person may get. Every number for people who only view, and every number for AI tools, is computed here on the server."""
import json
import shutil
import subprocess
from pathlib import Path
from threading import Lock

WORKER = Path(__file__).with_name("kpi_worker.js")


class EngineError(Exception):
    """A question that gets no number; the message is shown to the person or the AI."""


def closed_fields(model, closed):
    """Names of the tables ("t") and fields ("t.c") of a model that are closed. A closed table closes all its fields, calculated ones too."""
    out = set()
    for d in model.get("datasets", []):
        whole = ("table", d.get("data"), "") in closed
        out |= {d["name"]} if whole else set()
        out |= {f"{d['name']}.{c['name']}" for c in d.get("columns", []) if whole or ("field", d.get("data"), c["name"]) in closed}
    return out


def row_filters(model, rows, stored):
    """{"t.c": values} the KPIs of a model are filtered by, for a person whose rows are limited to {(data, field): values}. stored gives every model."""
    sets, out = model.get("datasets", []), {}
    for (data, field), values in rows.items():
        found = [d["name"] for d in sets if d.get("data") == data]
        out |= {f"{name}.{field}": values for name in found}
    # A model that leaves out the table a rule needs must not show the other tables without the rule
    here, applied = {d.get("data") for d in sets}, {k.split(".")[1] for k in out}
    lacking = {data for data, field in rows if field not in applied}
    if lacking:
        for doc in stored():
            for m in [doc["model"], *(v["model"] for v in doc["versions"])]:
                together = {d.get("data") for d in m.get("datasets", [])}
                if together & lacking and together & here:
                    raise EngineError("You see part of the rows of this data only, and this model does not say which. Ask an admin")
    return out


def dashboards(model):
    """Also for models saved before there were several dashboards; fit() in ui/src/core.js gives the same ids."""
    if model.get("dashboards"):
        return model["dashboards"]
    return [{"id": "main", "label": "Main dashboard", "widgets": [{"id": f"w{i}", **w} for i, w in enumerate(model.get("dashboard", []), 1)]}]


def for_viewer(doc, closed):
    """A model as people who only view get it: no closed dashboards or charts, no connections, no expected numbers, no older versions."""
    model = {k: v for k, v in doc["model"].items() if k not in ("dashboard", "connections", "questions")}
    model["dashboards"] = [{**d, "widgets": [w for w in d.get("widgets", []) if ("chart", doc["id"], w.get("id")) not in closed]}
                           for d in dashboards(doc["model"]) if ("dashboard", doc["id"], d.get("id")) not in closed]
    versions = [{k: v.get(k) for k in ("v", "at", "note", "by")} for v in doc["versions"]]
    return {**{k: doc[k] for k in ("id", "sample", "dirty", "updated", "rev") if k in doc}, "model": model, "versions": versions}


class Engine:
    """The Studio's own KPI engine, running in Node.js, so everyone gets the same numbers as the people who build the model."""

    def __init__(self, store):
        self.store, self.lock, self.process = store, Lock(), None

    def _send(self, message):
        if self.process is None or self.process.poll() is not None:
            node = shutil.which("node")
            if not node:
                raise EngineError("Node.js is not installed on the computer that runs Semantic Studio. Install it from nodejs.org, then restart the Studio")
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
            raise EngineError("The KPI engine stopped. Try again")
        return json.loads(line)

    def run(self, job, key, state, model, args, closed, rows):
        """key names the model, state changes whenever its contents do. closed and rows: see Accounts.sight."""
        rights = {"closed": sorted(closed_fields(model, closed)), "rows": row_filters(model, rows, lambda: map(json.loads, self.store.all("models"))),
                  "people": {d["name"]: field for kind, data, field in closed if kind == "people" for d in model["datasets"] if d.get("data") == data}}
        message = {"job": job, "id": key, "key": state, "rights": rights, "args": args}
        with self.lock:
            answer = self._send(message)
            if answer.get("load"):
                tables = {k: json.loads(body) for k in {d.get("data") for d in model["datasets"]} if k and (body := self.store.get("tables", k))}
                loaded = self._send({"job": "load", "id": key, "key": state, "model": model, "tables": tables})
                answer = self._send(message) if "result" in loaded else loaded
        if "refused" in answer:
            raise EngineError(answer["refused"])
        if "result" not in answer:
            raise EngineError("The KPI engine could not answer. The Studio window shows the reason")
        return answer["result"]
