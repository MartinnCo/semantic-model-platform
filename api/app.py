"""Flask application. It answers this computer only, and only people who signed in."""
import hashlib
import json

import psycopg
from flask import Flask, Response, abort, g, jsonify, request

from . import postgres
from .accounts import SESSION_SECONDS, AccountError, Accounts
from .assistant import Assistant, NotReady, model_folder
from .gate import Engine, EngineError, for_viewer
from .packing import page as studio_page
from .packing import sample_table, without
from .storage import KINDS, Refused, Storage, data_folder

COOKIE = "studio_session"


def needs(right):
    """What a person must be allowed to do to call a route. Without this mark, any signed-in person can. None: open to everyone."""
    def mark(view):
        view.needs = right
        return view
    return mark


def create_app(folder=None, hosts=("127.0.0.1", "localhost"), mcp=None, engine=None):
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 512 * 1024 * 1024
    folder = folder or data_folder()
    store, assistant = Storage(folder), Assistant(model_folder(folder))
    accounts, engine = Accounts(store.file), engine or Engine(store)

    @app.before_request
    def only_this_computer():
        """Other websites open in the same browser must not reach the API."""
        if request.host.rsplit(":", 1)[0] not in hosts:
            abort(403, "Unknown host")
        if request.path.startswith("/api/") and request.headers.get("X-Studio") != "1":
            abort(403, "Missing X-Studio header")

    @app.before_request
    def only_people_with_the_right():
        g.person = accounts.person(request.cookies.get(COOKIE))
        right = getattr(app.view_functions.get(request.endpoint), "needs", "view")
        if right is None:
            return
        if not g.person:
            abort(401, "Sign in first")
        if right not in g.person["can"]:
            abort(403, "You see part of the rows only, so you can view models but not change them" if g.person["limited"] else f"Your role ({g.person['role']}) does not allow this")

    @app.after_request
    def never_cached(response):
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.errorhandler(AccountError)
    def account_error(e):
        return jsonify(error=str(e)), e.status

    @app.errorhandler(Refused)
    def refused(e):
        return jsonify(error=str(e)), 409

    @app.errorhandler(EngineError)
    def engine_error(e):
        return jsonify(error=str(e)), 422

    @app.errorhandler(postgres.SourceError)
    def source_error(e):
        return jsonify(error=str(e)), 422

    @app.errorhandler(psycopg.Error)
    def database_error(e):
        app.logger.warning("Database error: %s", e)
        return jsonify(error=f"The database reported: {str(e).splitlines()[0]}"), 422

    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(415)
    @app.errorhandler(400)
    @app.errorhandler(500)
    def failed(e):
        return jsonify(error=getattr(e, "description", "Unexpected error")), getattr(e, "code", 500)

    @app.get("/")
    @needs(None)
    def page():
        """The front end, told by a meta tag where the API is. It can also be hosted elsewhere."""
        html = studio_page().replace("<head>", '<head>\n<meta name="studio-api" content="/api">', 1)
        return Response(html, mimetype="text/html", headers={"X-Frame-Options": "DENY"})

    def signed_in(name):
        """Answer with who signed in, and give the browser a new session."""
        token = accounts.open_session(name)
        response = jsonify(user=accounts.person(token))
        response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True, samesite="Strict", secure=request.is_secure)
        return response

    def fields(*names):
        body = request.get_json()
        if not isinstance(body, dict) or not all(isinstance(body.get(n), str) for n in names):
            abort(400, f"{' and '.join(names)} must be text")
        return [body[n] for n in names]

    @app.get("/api/session")
    @needs(None)
    def session():
        return jsonify(user=g.person, setup=accounts.empty())

    @app.post("/api/session")
    @needs(None)
    def sign_in():
        name, password = fields("name", "password")
        return signed_in(accounts.check(name, password, request.remote_addr))

    @app.delete("/api/session")
    @needs(None)
    def sign_out():
        accounts.close_session(request.cookies.get(COOKIE, ""))
        response = app.response_class(status=204)
        response.delete_cookie(COOKIE, httponly=True, samesite="Strict")
        return response

    @app.post("/api/setup")
    @needs(None)
    def first_account():
        """Open to anyone who can reach the server until it is used once. Before going online, create the account with run.py --set-password."""
        name, password = fields("name", "password")
        accounts.add(name, password, "admin", first=True)
        return signed_in(name.strip())

    @app.put("/api/password")
    def own_password():
        old, new = fields("old", "new")
        name = accounts.check(g.person["name"], old, request.remote_addr)
        accounts.set_password(name, new)
        return signed_in(name)

    @app.get("/api/people")
    @needs("people")
    def people():
        return jsonify(accounts.all())

    @app.post("/api/people")
    @needs("people")
    def add_person():
        accounts.add(*fields("name", "password", "role"))
        return "", 204

    @app.put("/api/people/<name>")
    @needs("people")
    def change_person(name):
        body = request.get_json()
        if not isinstance(body, dict) or not body.keys() <= {"role", "password"}:
            abort(400, "Only role and password can be changed")
        if "role" in body:
            accounts.set_role(name, body["role"])
        if "password" in body:
            accounts.set_password(name, body["password"])
        return "", 204

    @app.delete("/api/people/<name>")
    @needs("people")
    def remove_person(name):
        accounts.remove(name)
        return "", 204

    def group_body():
        body = request.get_json()
        if not isinstance(body, dict):
            abort(400, "name and people are needed")
        return body.get("name"), body.get("people")

    @app.get("/api/groups")
    @needs("people")
    def groups():
        return jsonify(accounts.groups())

    @app.post("/api/groups")
    @needs("people")
    def add_group():
        accounts.save_group(None, *group_body())
        return "", 204

    @app.put("/api/groups/<int:group>")
    @needs("people")
    def change_group(group):
        accounts.save_group(group, *group_body())
        return "", 204

    @app.delete("/api/groups/<int:group>")
    @needs("people")
    def remove_group(group):
        accounts.remove_group(group)
        return "", 204

    @app.get("/api/access")
    @needs("people")
    def access():
        return jsonify(accounts.access())

    @app.put("/api/access")
    @needs("people")
    def set_access():
        body = request.get_json()
        if not isinstance(body, dict) or "who" not in body:
            abort(400, "kind, scopes, item and who are needed")
        accounts.set_access(body.get("kind"), body.get("scopes"), body.get("item"), body["who"])
        return "", 204

    @app.get("/api/rows")
    @needs("people")
    def row_rules():
        return jsonify(accounts.row_rules())

    @app.put("/api/rows")
    @needs("people")
    def set_rows():
        body = request.get_json()
        if not isinstance(body, dict) or "rows" not in body:
            abort(400, "scopes, item and rows are needed")
        accounts.set_rows(body.get("scopes"), body.get("item"), body["rows"])
        return "", 204

    @app.get("/api/health")
    def health():
        return jsonify(ok=True, connectors=["postgresql"], assistant=assistant.installed(), mcp=mcp)

    def check(kind):
        if kind not in KINDS:
            abort(404, "Unknown kind")

    def builds():
        """People who only view get numbers from /query, never rows, and only the dashboards and charts open to them."""
        return "edit" in g.person["can"]

    @app.get("/api/store/<kind>")
    def listing(kind):
        check(kind)
        if kind == "tables":
            return jsonify(store.keys(kind)) if builds() else abort(403, "Your role does not see the rows of tables")
        if not builds():
            closed = accounts.closed(g.person)
            return jsonify([for_viewer(json.loads(body), closed) for body in store.all(kind)])
        return Response(b"[" + b",".join(store.all(kind)) + b"]", mimetype="application/json")

    @app.get("/api/store/<kind>/<key>")
    def read(kind, key):
        check(kind)
        if kind == "tables":
            if not builds():
                abort(403, "Your role does not see the rows of tables")
            hidden = {item or "*" for kind, scope, item in accounts.closed(g.person) if kind in ("table", "field") and scope == key}
            packed = sample_table(key) if key.startswith("sample:") else None
            if hidden or packed:
                packed = packed or json.loads(store.get(kind, key) or "null")
                return jsonify(without(packed, hidden) if hidden else packed) if packed else abort(404, "Not stored")
        body = store.get(kind, key)
        if not body:
            abort(404, "Not stored")
        return Response(body, mimetype="application/json") if builds() else jsonify(for_viewer(json.loads(body), accounts.closed(g.person)))

    def compute(job, key, args):
        body = store.get("models", key)
        if not body:
            abort(404, "This model does not exist")
        return jsonify(engine.run(job, f"{key}|draft", hashlib.sha256(body).hexdigest(), json.loads(body)["model"], args, **accounts.sight(g.person)))

    @app.get("/api/models/<key>/view")
    def view(key):
        """What the screens need besides the definitions: dates covered, values of dimensions, and which KPI can be split by what."""
        return compute("view", key, {})

    @app.post("/api/models/<key>/query")
    def query(key):
        body = request.get_json()
        queries = body.get("queries") if isinstance(body, dict) else None
        if not isinstance(queries, list) or len(queries) > 500 or not all(isinstance(q, dict) for q in queries):
            abort(400, "queries must be a list of up to 500 questions")
        return compute("answer", key, {"queries": queries})

    @app.put("/api/store/<kind>/<key>")
    @needs("edit")
    def write(kind, key):
        check(kind)
        body = request.get_data()
        try:
            doc = json.loads(body)
        except ValueError:
            doc = None
        if not isinstance(doc, dict):
            abort(400, "The body must be a JSON object")
        approver = "approve" in g.person["can"]
        if kind == "tables":
            store.put(kind, key, body) if approver else store.add_table(key, body)
            return "", 204
        if not isinstance(doc.get("model"), dict) or not isinstance(doc.get("versions"), list):
            abort(400, "A model needs model and versions")
        replaces = request.headers.get("X-Replaces")
        drafted = store.put_model(key, doc, None if replaces is None else replaces.split(","), approver, accounts.closed(g.person))
        return jsonify(draft=drafted) if drafted else ("", 204)

    @app.delete("/api/store/<kind>/<key>")
    @needs("edit")
    def drop(kind, key):
        check(kind)
        if kind == "tables":
            store.drop_table(key)
        else:
            store.drop_model(key, "approve" in g.person["can"])
        return "", 204

    def connection(body):
        c = body.get("connection")
        if not isinstance(c, dict):
            abort(400, "connection is missing")
        if c.get("type") != "postgresql":
            raise postgres.SourceError("Only PostgreSQL can be read so far")
        return c

    @app.post("/api/sources/tables")
    @needs("edit")
    def source_tables():
        return jsonify(postgres.list_tables(connection(request.get_json())))

    @app.post("/api/sources/read")
    @needs("edit")
    def source_read():
        body = request.get_json()
        c, schema, table = connection(body), str(body.get("schema")), str(body.get("table"))
        closed = {scope for kind, scope, _ in accounts.closed(g.person) if kind in ("table", "field")}
        if closed and any(d.get("data") in closed and (s := d.get("source") or {}).get("schema") == schema and s.get("table") == table for d in all_datasets()):
            abort(403, f"You do not have access to all of {table}, so you cannot read it from the database")
        return jsonify(postgres.read_table(c, schema, table))

    def all_datasets():
        for doc in map(json.loads, store.all("models")):
            for m in [doc["model"], *(v["model"] for v in doc["versions"])]:
                yield from m.get("datasets", [])

    @app.post("/api/assistant/match")
    def assistant_match():
        body = request.get_json()
        items = body.get("items")
        percent = body.get("percent") or []
        if not isinstance(percent, list) or not isinstance(items, dict) or not isinstance(body.get("question"), str):
            abort(400, "question and items are needed")
        try:
            return jsonify(assistant.match(body["question"][:500], {str(k): [str(t)[:300] for t in v if t] for k, v in items.items()}, set(map(str, percent))))
        except NotReady:
            return jsonify(error="The language model is not installed"), 503

    return app
