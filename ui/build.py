"""Combine ui/src/ and the two sample models into one page, ui/index.html.

Install once:  pip install pyyaml
Run:  python ui/build.py
The page computes every figure itself; this script only packs the sample tables and the code.
"""
import base64
import csv
import gzip
import json
import re
import zlib
from array import array
from datetime import date
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "ui/src"
SAMPLES = {"hr": ("models/hr.yaml", "data"), "sales": ("models/sales.yaml", "samples/sales")}
EPOCH = date(1970, 1, 1)


def integers(values):
    """Smallest integer type that fits, the lowest value of the type marks an empty cell."""
    present = [v for v in values if v is not None] or [0]
    code, width, low = next(x for x in (("b", "i1", -2**7), ("h", "i2", -2**15), ("i", "i4", -2**31)) if x[2] < min(present) and max(present) < -x[2])
    return array(code, [low if v is None else v for v in values]), width


def pack(model, folder):
    blob, tables = bytearray(), {}
    for d in model["datasets"]:
        with open(folder / f"{d['source']}.csv", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        cols = {}
        for c in d["columns"]:
            if c.get("expression"):
                continue
            raw, info = [r[c["name"]] for r in rows], {"type": c["type"]}
            if c["type"] == "string":
                words = {w: i for i, w in enumerate(dict.fromkeys(v for v in raw if v))}
                values, info = [words.get(v, -1) for v in raw], {"dict": list(words)}
            elif c["type"] == "date":
                values = [(date.fromisoformat(v) - EPOCH).days if v else None for v in raw]
            else:
                scale = 1 if c["type"] == "integer" else 100
                values = [None if v == "" else round(float(v) * scale) for v in raw]
                assert all(v is None or abs(x / scale - float(y)) < 1e-9 for v, x, y in zip(values, values, raw) if v is not None), c
                if scale > 1:
                    info["scale"] = scale
            data, info["w"] = integers(values)
            steps = array(data.typecode, [data[0]] + [((b - a + 2**(8 * data.itemsize - 1)) % 2**(8 * data.itemsize)) - 2**(8 * data.itemsize - 1) for a, b in zip(data, data[1:])]) if data else data
            if len(zlib.compress(steps.tobytes())) < len(zlib.compress(data.tobytes())):
                data, info["delta"] = steps, True
            info["at"] = len(blob)
            blob += data.tobytes()
            cols[c["name"]] = info
        tables[d["source"]] = {"rows": len(rows), "cols": cols}
    return {"bin": base64.b64encode(gzip.compress(bytes(blob), 9, mtime=0)).decode(), "tables": tables}


def logo(name):
    """Logo as an SVG symbol. Gradient fills become classes, so CSS can switch them with the theme."""
    svg = re.sub(r"<metadata>.*?</metadata>|<defs>.*?</defs>|<title>.*?</title>", "", (SRC / f"logo/{name}-dark.svg").read_text(encoding="utf-8"), flags=re.S)
    body = re.search(r"<svg[^>]*>(.*)</svg>", svg, re.S)[1].replace('fill="url(#g)"', 'class="logo-fill"').replace('stroke="url(#g)"', 'class="logo-line"')
    body = re.sub(r"\d+\.\d{3,}", lambda m: f"{float(m[0]):.2f}", body)
    box = re.search(r'viewBox=.([^"]+)', svg)[1]
    return f'<symbol id="{name}" viewBox="{box}">{body}</symbol>'


def gradient(theme):
    return re.search(r"<linearGradient.*?</linearGradient>", (SRC / f"logo/monogram-{theme}.svg").read_text(encoding="utf-8"), re.S)[0].replace('id="g"', f'id="logo-{theme}"')


def sales_expected(folder):
    """The sales answers worked out straight from the CSV files, without the engine or the model."""
    def rows(name):
        with open(folder / f"{name}.csv", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    done = [r for r in rows("sales_lines") if r["order_date"][:4] == "2026" and r["order_status"] == "Completed"]
    revenue = sum(int(r["quantity"]) * float(r["unit_price"]) * (1 - float(r["discount_rate"])) for r in done)
    target = sum(float(r["target_amount"]) for r in rows("store_targets") if r["target_month"][:4] == "2026")
    return {"revenue": revenue, "orders": len({r["order_id"] for r in done}), "target_attainment": revenue / target}


samples = {}
for key, (spec, folder) in SAMPLES.items():
    model = yaml.safe_load((ROOT / spec).read_text(encoding="utf-8"))
    expected = json.loads((ROOT / "kpi_baseline.json").read_text(encoding="utf-8"))["kpis"] if key == "hr" else sales_expected(ROOT / folder)
    for q in model["questions"]:
        q["expected"] = expected[q["metric"]]
    samples[key] = {"model": model, "data": pack(model, ROOT / folder)}
    print(f"{key}: {len(samples[key]['data']['bin']) // 1024} KB")
favicon = re.sub(r"<metadata>.*?</metadata>", "", (SRC / "logo/favicon.svg").read_text(encoding="utf-8"), flags=re.S)
html = (SRC / "shell.html").read_text(encoding="utf-8")
for mark, name in {"/*STYLE*/": "style.css", "/*ENGINE*/": "engine.js", "/*DATA_LAYER*/": "data.js", "/*CORE*/": "core.js", "/*VISUALS*/": "visuals.js",
                   "/*SCREENS*/": "screens.js", "/*ASSISTANT*/": "assistant.js", "/*DIALOGS*/": "dialogs.js", "/*DATABASE*/": "database.js", "/*ACCOUNT*/": "account.js", "/*ACCESS*/": "access.js", "/*APP*/": "app.js"}.items():
    html = html.replace(mark, (SRC / name).read_text(encoding="utf-8"))
html = html.replace("/*LOGO*/", gradient("dark") + gradient("light") + logo("monogram") + logo("seal"))
html = html.replace("/*FAVICON*/", "data:image/svg+xml;base64," + base64.b64encode(favicon.encode()).decode())
html = html.replace("/*DATA*/", json.dumps({"samples": samples}, ensure_ascii=False, default=str, separators=(",", ":")).replace("</", "<\\/"))
(ROOT / "ui/index.html").write_text(html, encoding="utf-8")
print(f"ui/index.html: {(ROOT / 'ui/index.html').stat().st_size // 1024} KB")
