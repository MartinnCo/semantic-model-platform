"""Check the semantic model specification against the actual data.

Install once:  pip install pyyaml
Run:  python scripts/check_model.py [--model models/hr.yaml] [--data data]
Covers structure and references; full business rule checks belong to stage 3. Exits with code 1 on any error.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

import yaml

REQUIRED = {
    "simple": ["dataset", "agg", "column", "time_behavior"], "ratio": ["numerator", "denominator"],
    "derived": ["expression"], "average_over_periods": ["metric", "period"],
}
ALLOWED = {"agg": {"sum", "count", "count_distinct", "avg", "min", "max"}, "time_behavior": {"end_of_period", "within_period"},
           "period": {"month"}}


def dependencies(m):
    if m.get("type") == "derived":
        return re.findall(r"[a-z_]\w*", m.get("expression", ""))
    return [m[k] for k in ("numerator", "denominator", "metric") if m.get(k)]


def duplicates(items):
    return {x for x in items if items.count(x) > 1}


def check(model, folder):
    errors = [f"missing section {s}" for s in ("name", "version", "datasets", "relationships", "dimensions", "metrics") if not model.get(s)]
    if errors:
        return errors
    for section in ("datasets", "relationships", "dimensions", "metrics"):
        errors += [f"{section}: duplicate name {n}" for n in duplicates([x.get("name") for x in model[section]])]

    tables, rows = {}, {}
    for d in model["datasets"]:
        name, columns = d["name"], [c["name"] for c in d["columns"]]
        tables[name] = d | {"column_names": set(columns)}
        errors += [f"{name}: missing {k}" for k in ("grain", "primary_key", "role") if not d.get(k)]
        try:
            with open(folder / f"{d['source']}.csv", encoding="utf-8-sig", newline="") as f:
                rows[name] = list(csv.DictReader(f))
        except OSError:
            errors.append(f"{name}: source table {d['source']} not found")
            continue
        actual = set(rows[name][0]) if rows[name] else set()
        errors += [f"{name}.{c}: no longer in the source" for c in columns if c not in actual]
        errors += [f"{name}.{c}: in the source but not declared" for c in sorted(actual - set(columns))]
        key = list(d.get("primary_key", []))
        if set(key) <= actual and len({tuple(r[k] for k in key) for r in rows[name]}) != len(rows[name]):
            errors.append(f"{name}: primary key {key} is not unique, wrong grain")
        if d.get("role") == "fact" and d.get("time_column") not in tables[name]["column_names"]:
            errors.append(f"{name}: fact table has no valid time_column")

    def has_column(reference):
        t, _, c = reference.partition(".")
        return t in tables and c in tables[t]["column_names"]

    relationships = {}
    for q in model["relationships"]:
        relationships[q["name"]] = q
        missing = [f"{t}.{c}" for t, cs in ((q["from"], q["from_columns"]), (q["to"], q["to_columns"])) for c in cs if not has_column(f"{t}.{c}")]
        if missing:
            errors.append(f"relationship {q['name']}: {', '.join(missing)} not found")
            continue
        if q["to"] in rows and set(q["to_columns"]) <= set(rows[q["to"]][0]):
            target = [tuple(r[c] for c in q["to_columns"]) for r in rows[q["to"]]]
            if q["cardinality"] in ("many_to_one", "one_to_one") and len(set(target)) != len(target):
                errors.append(f"relationship {q['name']}: declared {q['cardinality']} but the key on {q['to']} is not unique")
        if tables[q["to"]].get("scd", {}).get("type") == 2 and not q.get("scd_rule"):
            errors.append(f"relationship {q['name']}: {q['to']} keeps history (SCD2) but scd_rule is missing")

    dimensions = {}
    for c in model["dimensions"]:
        dimensions[c["name"]] = c
        if not has_column(c["column"]):
            errors.append(f"dimension {c['name']}: column {c['column']} not found")
    for h in model.get("hierarchies", []):
        errors += [f"hierarchy {h['name']}: dimension {x} not found" for x in h["levels"] if x not in dimensions]

    def paths(m, target):
        """Relationships this KPI may use to go from its fact table to the target table."""
        return [q for q in relationships.values() if q["from"] == m["dataset"] and q["to"] == target
                and (q.get("default") or q["name"] in m.get("use_relationships", []))]

    metrics = {m["name"]: m for m in model["metrics"]}
    for name, m in metrics.items():
        kind = m.get("type")
        if kind not in REQUIRED:
            errors.append(f"KPI {name}: invalid type {kind}")
            continue
        missing = [k for k in ("label", "description", "unit", "dimensions", *REQUIRED[kind]) if not m.get(k)]
        if missing:
            errors.append(f"KPI {name}: missing {', '.join(missing)}")
            continue
        errors += [f"KPI {name}: invalid {k} {m[k]}" for k, v in ALLOWED.items() if k in m and m[k] not in v]
        errors += [f"KPI {name}: depends on unknown KPI {p}" for p in dependencies(m) if p not in metrics]
        errors += [f"KPI {name}: dimension {c} not found" for c in m["dimensions"] if c not in dimensions]
        errors += [f"KPI {name}: relationship {q} not found" for q in m.get("use_relationships", []) if q not in relationships]
        for p in dependencies(m):
            if p in metrics:
                extra = [c for c in m["dimensions"] if c not in metrics[p].get("dimensions", [])]
                if extra:
                    errors.append(f"KPI {name}: dimension {', '.join(extra)} is not available for {p}")
        if kind != "simple":
            continue
        if not has_column(f"{m['dataset']}.{m['column']}"):
            errors.append(f"KPI {name}: column {m['dataset']}.{m['column']} not found")
            continue
        column = next(c for c in tables[m["dataset"]]["columns"] if c["name"] == m["column"])
        if m["agg"] == "sum" and column.get("additive") is not True:
            errors.append(f"KPI {name}: SUM on {m['column']}, which is not additive")
        if tables[m["dataset"]].get("fact_type") == "snapshot" and m["time_behavior"] != "end_of_period":
            errors.append(f"KPI {name}: snapshot tables must use end_of_period")
        used = re.findall(r"\b([a-z_]+\.[a-z_]+)\b", re.sub(r"'[^']*'", "", m.get("filter", "")))
        errors += [f"KPI {name}: filter uses unknown column {c}" for c in used if not has_column(c)]
        targets = {c.partition(".")[0] for c in used + [dimensions[c]["column"] for c in m["dimensions"] if c in dimensions]} - {m["dataset"]}
        for t in sorted(targets & set(tables)):
            n = len(paths(m, t))
            if n != 1:
                errors.append(f"KPI {name}: {n} paths to {t}, exactly 1 is needed")

    def is_cyclic(name, visiting):
        return name in visiting or any(is_cyclic(p, visiting | {name}) for p in dependencies(metrics[name]) if p in metrics)
    errors += [f"KPI {n}: circular dependency" for n in metrics if is_cyclic(n, frozenset())]
    for s in model.get("security", []):
        errors += [f"role {s['role']}: column {c} not found" for c in s.get("allow_columns", []) if not has_column(c)]
    return errors


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Check the model specification")
    p.add_argument("--model", type=Path, default=Path("models/hr.yaml"))
    p.add_argument("--data", type=Path, default=Path("data"))
    a = p.parse_args()
    try:
        model = yaml.safe_load(a.model.read_text(encoding="utf-8"))
        errors = check(model, a.data)
    except (OSError, yaml.YAMLError) as e:
        print(f"Cannot read the specification: {e}")
        return 1
    except (KeyError, TypeError, AttributeError) as e:
        print(f"Malformed specification, missing or wrong type: {e}")
        return 1
    for x in errors:
        print(f"ERROR  {x}")
    if errors:
        print(f"{len(errors)} errors")
        return 1
    visible = [m for m in model["metrics"] if not m.get("hidden")]
    print(f"Passed: {len(model['datasets'])} tables, {len(model['relationships'])} relationships, {len(model['dimensions'])} dimensions, "
          f"{len(visible)} visible KPIs, {len(model['metrics']) - len(visible)} helper KPIs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
