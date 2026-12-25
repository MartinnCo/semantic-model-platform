"""Compare the Studio engine's answers with DuckDB running the SQL that the engine writes.

Install once:  pip install duckdb pyyaml   (Node.js is also needed)
Run:  python tests/engine_check.py models/hr.yaml data
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import duckdb
import yaml

HERE = Path(__file__).resolve().parent
model_file, data = Path(sys.argv[1]), Path(sys.argv[2])
with tempfile.TemporaryDirectory() as tmp:
    model, answers = Path(tmp) / "model.json", Path(tmp) / "answers.json"
    model.write_text(json.dumps(yaml.safe_load(model_file.read_text(encoding="utf-8")), default=str), encoding="utf-8")
    baseline = [str(HERE.parent / "kpi_baseline.json")] if model_file.stem == "hr" else []
    subprocess.run(["node", str(HERE / "engine_queries.js"), str(model), str(data), str(answers), *baseline], check=True)
    results = json.loads(answers.read_text(encoding="utf-8"))

db = duckdb.connect()
for f in data.glob("*.csv"):
    db.execute(f"CREATE TABLE {f.stem} AS SELECT * FROM read_csv('{f.as_posix()}', header = true)")

wrong = 0
for r in results:
    try:
        rows = {("" if k == "All" and not r["q"]["by"] else k): v for k, v in db.execute(r["sql"]).fetchall()}
    except duckdb.Error as e:
        wrong += 1
        print("SQL error:", r["m"], r["q"], str(e)[:300])
        continue
    ours = dict(r["v"])
    for key in ours.keys() | rows.keys():
        a, b = ours.get(key), rows.get(key)
        if (a is None) != (b is None) or a is not None and abs(a - float(b)) > 1e-6 * max(1, abs(a)):
            wrong += 1
            print("Different:", r["m"], r["q"], key, a, b)
            break
print(f"{len(results)} queries checked, {wrong} different")
sys.exit(wrong > 0)
