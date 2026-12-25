"""The packed table format shared with the browser, see unpack() in ui/src/data.js.

Numbers and dates are 8-byte floats with NaN for empty (dates are days since 1970-01-01).
Text is a 4-byte position in a list of distinct values, -1 for empty.
"""
import base64
import gzip
import sys
from array import array

NAN = float("nan")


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
