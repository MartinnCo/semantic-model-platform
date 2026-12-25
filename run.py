"""Start Semantic Studio on this computer.

Install once:  pip install -r requirements.txt
Run:  python run.py
Forgot a password:  python run.py --set-password NAME
"""
import argparse
import getpass
import sys
import threading
import webbrowser
from pathlib import Path

from dotenv import load_dotenv
from waitress import serve

from api.accounts import AccountError, Accounts
from api.app import create_app
from api.gate import Engine
from api.mcp_server import create_mcp
from api.storage import Storage, data_folder

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--port", type=int, default=5050)
parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
parser.add_argument("--mcp-stdio", action="store_true", help="only serve published models to the AI tool that started this program")
parser.add_argument("--set-password", metavar="NAME", help="set a new password and stop; creates an admin when the name is new")
args = parser.parse_args()

load_dotenv(Path(__file__).resolve().parent / ".env")
if args.set_password:
    accounts = Accounts(Storage(data_folder()).file)
    password = getpass.getpass(f"New password for {args.set_password}: ")
    if password != getpass.getpass("Again: "):
        sys.exit("The two passwords differ. Nothing was changed.")
    try:
        if any(p["name"].lower() == args.set_password.lower() for p in accounts.all()):
            accounts.set_password(args.set_password, password)
        else:
            accounts.add(args.set_password, password, "admin")
    except AccountError as e:
        sys.exit(f"{e}. Nothing was changed.")
    sys.exit(print("Password saved."))
store = Storage(data_folder())
engine = Engine(store)  # one for the Studio and the MCP server, so tables are in memory once
mcp = create_mcp(store, engine)
if args.mcp_stdio:
    mcp.run()
    sys.exit()
url = f"http://127.0.0.1:{args.port}"
mcp_port = args.port + 1
app = create_app(mcp={"url": f"http://127.0.0.1:{mcp_port}/mcp", "command": sys.executable, "args": [str(Path(__file__).resolve()), "--mcp-stdio"]}, engine=engine)
threading.Thread(target=mcp.run, args=["streamable-http"], kwargs={"port": mcp_port, "stateless_http": True, "json_response": True}, daemon=True).start()
print(f"Semantic Studio: {url}\nModels and tables: {data_folder()}\nMCP server for AI tools: http://127.0.0.1:{mcp_port}/mcp\nPress Ctrl+C to stop.")
if not args.no_browser:
    threading.Timer(1, webbrowser.open, [url]).start()
serve(app, host="127.0.0.1", port=args.port, threads=8, max_request_body_size=512 * 1024 * 1024)
