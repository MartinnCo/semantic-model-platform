# Semantic Studio

A no-code and low-code studio for semantic models, between your data and BI or AI tools. Bring any CSV or Excel files, join them, define KPIs, and get dashboards, checks, impact analysis and answers. The HR and retail sales models are only samples: both can be deleted.

Language rule: everything in this project is in English (screens, documents, code, data, labels). Only the chat with the owner is in Vietnamese.

## Run it on your computer

Needs Python 3.10 or later.

```
python -m venv .venv
.venv\Scripts\activate          (macOS, Linux: source .venv/bin/activate)
pip install -r requirements.txt
python run.py
```

The browser opens at `http://127.0.0.1:5050`. The first time, create your account: it becomes the admin. Models and tables are kept in one SQLite file, by default in `%LOCALAPPDATA%\SemanticStudio`. To move a model from the web version, export it there and import it here.

**Accounts and roles:** everyone signs in with a name and a password. An admin adds people with the account button at the top right, then People.

| Role | May do |
|---|---|
| Viewer | See dashboards, KPIs and answers. Never rows of data |
| Designer | Also change drafts and read databases |
| Approver | Also review and certify KPIs, publish versions, delete published models |
| Admin | Also manage people, groups and access. Sees everything |

- The server checks every right, not only the screen. When a designer changes the calculation of a reviewed KPI, that KPI and those built on it go back to draft until an approver reviews them. Changing a join or a calculated field does not do this yet.
- If two people change the same model, the second save is refused with a message, so nobody overwrites the other.
- A session lasts 7 days. A new password signs the person out everywhere. After 5 wrong passwords, that name has to wait 15 minutes.
- Forgot a password: an admin sets a new one. If no admin can sign in, run `python run.py --set-password NAME` on the computer that runs the Studio.
- For viewers, the server computes every number (Node.js 18 or later is needed). Designers and approvers get the tables they may read, because their browser computes the draft while they edit it.

**Groups and access:** an admin opens Governance > Access to make groups of people and to choose who has access to a dashboard, a chart, a table, a field or some rows. Everything is open to all people with an account until it is limited.

| Limited | Effect |
|---|---|
| Dashboard or chart | Left out for viewers without access. People who can edit models see all of them. The numbers stay available through the KPI and Ask, so limit the table or field to protect those |
| Table or field | Closed to everyone else but admins, on dashboards, in KPIs, Ask and MCP. A KPI, dimension or filter that reads it is refused, never computed without it. Designers get the table without the field, and cannot replace the contents of that table |
| Rows | Each group or person gets the numbers of the values chosen for them, for example Center = Data Center. The server adds this filter to every part of a KPI, and lists of values show only what those rows contain. People on several lists see the rows of all of them. Everyone else but admins sees no rows, unless the admin opens them |
| Small groups | Figures about 1 to 4 people show as Hidden for viewers and MCP, and so does everything computed from them. The next smallest groups are hidden too when a hidden one would follow from the total |

- A rule belongs to the data. It also holds in every other model that uses the same data, and for new contents of the table. A dashboard rule is copied along with its model.
- The same field is often stored in several tables. The Studio offers to limit them together.
- Joins may still use a closed key for viewers and MCP. Designers without access to a key lose the KPIs that need that join.
- A KPI that cannot be limited to someone's rows, because its table is not joined to the field, is refused. A KPI follows its own join: departures count for the unit people left.
- People who see part of the rows only can view models but not change them, whatever their role, because building needs whole tables.
- To hide small groups, choose the field that tells people apart, such as the employee code. It works in every table that has this field. The limit of 5 is `FEW` in `ui/src/engine.js`.
- **Not covered yet:** someone who compares periods or two different KPIs can sometimes still work out a small figure, a highest or lowest value can belong to one person, and there is no log of who changed access. Rules do not follow a file that someone imports again as a new table. A designer who may read a database can also reach a closed table there through another view or name, so give the database user of the Studio only what designers may see.

To add a role, add a line to `ROLES` in `api/accounts.py` and in `ui/src/account.js`.

**Connect PostgreSQL:** copy `.env.example` to `.env`, write the password after `STUDIO_DB_PASSWORD=` and restart. In the Studio open Data, choose PostgreSQL, and enter server, database and user. Use a database user that may only read. The Studio copies the chosen tables (up to 2,000,000 rows each); "Update data" reads them again and warns before anything breaks.

**Try it with the HR sample:** the first command copies the HR files into the empty database `semantic_model_platform`. With the Studio running, the second one reads them back, compares the 20 KPIs with `kpi_baseline.json` and adds the model "HR management (PostgreSQL)" (Node.js is needed). It signs in with the account named in `STUDIO_USER` and `STUDIO_PASSWORD`, an approver or admin; set both in the terminal first. To run the second command again without replacing that model, leave out `--save`.

```
python scripts/load_postgres.py
node tests/postgres_check.js --save
```

Tables that already exist stop the load. `python scripts/load_postgres.py --replace` drops the tables of this model, and only those, then loads them again.

**Chatbot (optional):** install the language model once, then restart the Studio. It takes about 0.2 GB of disk, runs on the processor and needs no graphics card.

```
pip install -r requirements-assistant.txt
python -m api.assistant
python tests/assistant_eval.py
```

Measured on a Windows laptop on 2026-12-25 with 80 English and Vietnamese questions: 43 answered with the right KPI, 32 asked back with the right KPI among the choices, 5 asked back without it (3 of those have no matching KPI), 0 wrong. The margin and some synonyms were set on these questions, so expect some wrong picks on new ones.

The model only finds which KPI and dimension a question means, in English or Vietnamese. When it is not sure, the Studio asks. The engine computes every number. Without the model, questions are matched by words.

If drive C is almost full, set `STUDIO_DATA` and `STUDIO_MODELS` in `.env` to a folder on another drive.

**Connect another AI (MCP):** publishing a model also serves it through an MCP server, so other AI tools on this computer can ask for its KPIs. It starts with `run.py` at `http://127.0.0.1:5051/mcp` (one above the Studio's port) and needs Node.js 18 or later. In the Studio, Governance > Versions > "Connect an AI" shows the settings to copy:

- **Tools that take a server address (Streamable HTTP):** `http://127.0.0.1:5051/mcp`, no key. The Studio must be running. For Claude Code: `claude mcp add --transport http semantic-studio http://127.0.0.1:5051/mcp`
- **Tools that start servers themselves, such as Claude Desktop:** the command `python run.py --mcp-stdio`, with full paths. The Studio does not have to be open.

| Tool | What the AI gets |
|---|---|
| `search_metrics` | KPIs that match a few words, or all of them, over every published model |
| `describe_metric` | Definition, unit, status, SQL, dates covered, dimensions and their values |
| `query_metric` | The number for a period, split by one dimension and filtered, with status, version and SQL |

The AI always reads the latest published version, never the draft, and only reviewed or certified KPIs. It gets totals, not rows. It cannot split or filter by a personal field with more than 20 values, such as names. Small groups are not hidden yet. AI services in the cloud, such as ChatGPT or Claude on the web, cannot reach this address until the Studio is online with a login.

Nobody signs in to the MCP server, so tables, fields and rows that are limited to some people are refused there for everyone.

**Safety:** both servers answer this computer only. The Studio asks for a login, the MCP server does not: any program on this computer can read the totals of published models. Do not put them online as they are.

| Folder or file | Job |
|---|---|
| `run.py` | Starts the server and opens the browser |
| `api/app.py` | Flask routes: storage, sources, and the page itself |
| `api/accounts.py` | People, roles, groups, access rules, passwords (stored as scrypt hashes) and sessions |
| `api/gate.py` | What one person may get: the KPI engine for viewers and MCP, and models without closed parts |
| `api/storage.py` | SQLite file with models and tables, and which KPIs an approver confirmed |
| `api/postgres.py` | Lists and reads PostgreSQL tables, read-only |
| `api/assistant.py` | Finds the KPI a question means, with a Hugging Face model |
| `api/mcp_server.py` | MCP server: serves published models to other AI tools |
| `api/kpi_worker.js` | Runs the Studio's engine in Node.js for viewers and the MCP server |
| `api/packing.py` | Table format shared with the browser |

## Open it without a server

Open `ui/index.html` in a browser. To rebuild it after a change:

```
pip install pyyaml
python ui/build.py
```

- **Models:** create, copy, export with data, import, delete. Models and data are stored in the browser (IndexedDB), not uploaded.
- **Data:** add several CSV or Excel files at once or paste cells, then replace or append rows later. Database connections need the local server. Passwords are never stored in a model, only the name of the variable that holds them.
- **KPIs:** from a table, a ratio, a formula over KPIs, or a monthly average. Every change is recalculated at once and can be undone.
- **Shared lists:** Governance > Shared lists holds the KPI groups, units and dimensions of a model. Add, rename or remove one there and every KPI follows. Groups and units can also be added while editing a KPI.
- **Ask:** the round button at the bottom right of every screen. Each model has its own conversation and answers only from its own KPIs. When a question is not clear it offers KPIs to choose from, and it can remember your word as another name for that KPI. Common Vietnamese words are understood; answers are in English. Without the local server, questions are matched by words.

| File in `ui/src/` | Job |
|---|---|
| `engine.js` | Computes KPIs from any model, writes DuckDB SQL, refuses joins that double count |
| `data.js` | Reads CSV and Excel, detects types, stores tables |
| `database.js` | PostgreSQL screens, used with the local server |
| `account.js` | Sign in, rights on screen, people |
| `access.js` | Groups, and who has access to what |
| `core.js` | Open model, undo, checks, suggestions, impact, import and export |
| `visuals.js`, `screens.js`, `dialogs.js`, `app.js` | Charts, screens, forms, events |
| `assistant.js` | Ask: understands a question, one conversation per model |

## Next

An online trial (GitHub Pages for the front end, PythonAnywhere for the API). [docs/production-spec.md](docs/production-spec.md) holds the proposed requirements, an MCP test checklist and the roadmap. Before that: a login for the MCP server, and a log of who did what. Create the first account with `--set-password` before the address is public, because the setup page is open to the first visitor.

## Third-party software and services

KPIs are computed in the browser of people who build models. The backend stores models and reads databases. For viewers and the MCP server, it runs the same engine in Node.js.

**In use now**

| Name | Used for | Runs where | Data it receives |
|---|---|---|---|
| Flask 3 (BSD), with Werkzeug | The API, password hashes | Your computer | None sent out |
| Waitress 3 (ZPL) | Web server that runs Flask | Your computer | None sent out |
| MCP Python SDK 2 (MIT), with Uvicorn and Starlette (BSD) | MCP server for other AI tools | Your computer | None sent out. An AI tool you connect may send the KPI figures it reads to its own provider |
| psycopg 3 (LGPL) | PostgreSQL driver | Your computer | Connects only to the database you enter |
| PostgreSQL | Data source | Where your database runs | Read-only queries |
| python-dotenv 1 (BSD) | Reads `.env` | Your computer | None sent out |
| SQLite (public domain, part of Python) | Stores models and tables | Your computer | None sent out |
| simple-icons 16 (CC0) | Marks of PostgreSQL, MySQL, Databricks, Snowflake and BigQuery on the connector buttons | Copied into `ui/src/visuals.js` | None sent out |
| paraphrase-multilingual-MiniLM-L12-v2 (Apache 2.0) | Language model of the chatbot, optional | Your computer; downloaded once from huggingface.co | Questions stay on your computer |
| fastembed and ONNX Runtime (Apache 2.0, MIT) | Run the language model, optional | Your computer | None sent out |
| Google Fonts | Loads Inter, Noto Serif Display and JetBrains Mono. System fonts take over when offline | External call from the browser | A normal web request (IP address, browser), no model data |
| Python 3.10+ | Scripts that make the sample data and build the page | Your computer | None sent out |
| PyYAML 6 (MIT) | Reads the model files in `scripts/check_model.py`, `scripts/load_postgres.py` and `ui/build.py` | Your computer | None sent out |
| DuckDB 2 (MIT) | Checks the engine's answers, in tests only | Your computer | None sent out |
| Node.js 22 (MIT) | Runs the engine outside the browser, for the MCP server and in tests | Your computer | None sent out |

The page has no JavaScript libraries: the engine, charts and Excel reader are our own code.

**Planned for the backend, not in use yet**

| Name | Planned for | Status |
|---|---|---|
| DuckDB (MIT) | Runs KPI queries on the server | Proposed |
| GitHub Pages | Hosts the front end for the online trial | Decided, after the local version is stable |
| PythonAnywhere | Hosts the API and its storage for the online trial | Decided, after the local version is stable |

Update this section whenever a package or service is added or removed.

## Sample data


HR (`data/`): 11 CSV tables covering 36 months, January 2024 to December 2026. All people and organizations are fictional. Python 3.10 or later, no packages needed.

```
python scripts/generate_data.py
python scripts/validate_data.py --json kpi_baseline.json
```

`generate_data.py` accepts `--seed`, `--employees` (headcount at the start) and `--out`. `validate_data.py` exits with code 1 if the data has errors.

Retail sales (`samples/sales/`): 5 tables, January 2025 to December 2026, made by `python scripts/generate_sales.py`. To try an import, add these five files to a new model.

## Model format

`models/hr.yaml` declares 11 tables, 20 relationships, 11 dimensions and 20 KPIs, plus 7 hidden helper KPIs. To change a calculation, edit `metrics`, then run:

```
pip install pyyaml
python scripts/check_model.py
```

Beyond the usual parts, a model can hold calculated fields (`expression` on a column), time dimensions (`time_grain`), `dashboards` and `questions`. A dashboard is `{id, label, widgets}`; each chart in it has an `id`, a `type`, its KPIs, and a size: `w` columns out of 12 and `h` rows. The ids never change, because other parts point to them. Models that still have the older single `dashboard` list are converted when they are opened.

`validate_data.py` computes `kpi_baseline.json` on its own, without reading the YAML. A changed calculation must be changed in both places.

## Test the API

```
pip install pytest
python -m pytest tests
```

The MCP tests need Node.js. The PostgreSQL tests are skipped unless the variables named at the top of `tests/test_api.py` are set.

## Test the engine

Needs Node.js and `pip install duckdb pyyaml`. Compares the engine's answers with DuckDB running the SQL that the engine writes.

```
node tests/ui_logic.js
python tests/engine_check.py models/hr.yaml data
python tests/engine_check.py models/sales.yaml samples/sales
```

Last run, 2026-12-24: 1,904 HR and 978 sales queries, no differences.

## HR KPI definitions (approved 2026-12-24)

"In the period" means from 1 January to the report date. "Average headcount" is the mean of the month-end headcounts in the period.

| KPI | Calculation |
|---|---|
| headcount, female_headcount, female_ratio | Distinct employees on the report date |
| average_age, average_tenure_years | Average on the report date |
| postgraduate_ratio | Employees with a master's degree or doctorate / headcount |
| new_hires, departures, transfers | Movements in the period |
| net_growth | New hires - departures, transfers excluded |
| turnover_rate | Departures in the period / average headcount |
| first_year_departure_ratio | Departures before 12 months of service / all departures |
| days_worked, leave_days | Total in the period |
| average_monthly_overtime_hours | Overtime hours per employee per month |
| absence_rate | Absence days / standard workdays |
| training_enrollments, employees_trained | Enrollments; distinct employees |
| average_training_hours | Hours attended / average headcount |
| training_completion_rate | Completed enrollments / all enrollments |

**Org unit rule (owner's decision, 2026-12-24):** past months count for the org unit each employee is in now, or was in last if they left. The facts carry this unit in `current_org_unit_id`, so per-unit history changes when someone moves. Transfers are the exception: they count for the unit the person left. Company totals are not affected.

**Status:** the chatbot answers only with reviewed or certified KPIs and shows the status.

## Limits of the HR sample

- Public holidays are approximate.
- Attendance only covers people still employed at month end, so the last month of people who left is missing.
- The org structure does not change during the 36 months.
