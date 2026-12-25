"""The packed table format shared with the browser, see unpack() in ui/src/data.js.

Numbers and dates are 8-byte floats with NaN for empty (dates are days since 1970-01-01).
Text is a 4-byte position in a list of distinct values, -1 for empty.
"""
import base64
import gzip
import json
import re
import sys
from array import array
from functools import cache
from pathlib import Path

NAN = float("nan")
PAGE = Path(__file__).resolve().parent.parent / "ui/index.html"
SAMPLES = re.compile(r'(<script[^>]*id="?data"?[^>]*>)([\s\S]*?)(</script>)')
WIDTH = {"i1": 1, "i2": 2, "i4": 4, "f8": 8}


class Column:
    def __init__(self, kind):
        self.kind = kind
        self.values = array("i" if kind == "string" else "d")
        self.words = {}

    def add(self, value):
        if self.kind != "string":
            self.values.append(NAN if value is None else value)
        elif value is None or value == "":
            self.values.append(-1)
        else:
            self.values.append(self.words.setdefault(value, len(self.words)))


def pack(name, rows, columns):
    """columns: {field name: Column}"""
    blob, cols = bytearray(), {}
    for field, c in columns.items():
        if sys.byteorder == "big":
            c.values.byteswap()
        info = {"w": "i4", "dict": list(c.words)} if c.kind == "string" else {"w": "f8", "type": c.kind}
        cols[field] = {**info, "at": len(blob)}
        blob += c.values.tobytes()
    return {"bin": base64.b64encode(gzip.compress(bytes(blob), 1)).decode(), "tables": {name: {"rows": rows, "cols": cols}}}


def without(packed, hidden, name="table"):
    """The same table without these fields; "*" hides all of it. "closed" tells the Studio what is missing."""
    table, blob, cols = packed["tables"][name], bytearray(), {}
    if "*" in hidden:
        table = {"rows": 0, "cols": {}}
    source = gzip.decompress(base64.b64decode(packed["bin"])) if table["cols"] else b""
    for field, c in table["cols"].items():
        if field not in hidden:
            cols[field] = {**c, "at": len(blob)}
            blob += source[c["at"]:c["at"] + table["rows"] * WIDTH[c["w"]]]
    return {"bin": base64.b64encode(gzip.compress(bytes(blob), 1)).decode(), "tables": {"table": {"rows": table["rows"], "cols": cols}}, "closed": sorted(hidden)}


@cache
def samples():
    return json.loads(SAMPLES.search(PAGE.read_text(encoding="utf-8"))[2])["samples"]


def sample_table(key):
    """A table of a sample model, "sample:hr:dim_employee", or None."""
    _, sample, name = (key.split(":") + ["", ""])[:3]
    packed = samples().get(sample, {}).get("data", {"tables": {}})
    return without(packed, (), name) if name in packed["tables"] else None


def page():
    """The page without the rows of the samples: they are tables like any other, so people get them only through the API."""
    def models_only(m):
        kept = {k: {"model": v["model"]} for k, v in json.loads(m[2])["samples"].items()}
        return m[1] + json.dumps({"samples": kept}, ensure_ascii=False).replace("</", "<\\/") + m[3]
    return SAMPLES.sub(models_only, PAGE.read_text(encoding="utf-8"), count=1)
