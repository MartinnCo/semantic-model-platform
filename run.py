"""Start Semantic Studio on this computer.

Install once:  pip install -r requirements.txt
Run:  python run.py
"""
import argparse
import sys
import threading
import webbrowser
from pathlib import Path

from dotenv import load_dotenv
from waitress import serve

from api.app import create_app, data_folder
from api.mcp_server import create_mcp
from api.storage import Storage

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--port", type=int, default=5050)
parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
parser.add_argument("--mcp-stdio", action="store_true", help="only serve published models to the AI tool that started this program")
args = parser.parse_args()

load_dotenv(Path(__file__).resolve().parent / ".env")
mcp = create_mcp(Storage(data_folder()))
if args.mcp_stdio:
    mcp.run()
    sys.exit()
url = f"http://127.0.0.1:{args.port}"
mcp_port = args.port + 1
app = create_app(mcp={"url": f"http://127.0.0.1:{mcp_port}/mcp", "command": sys.executable, "args": [str(Path(__file__).resolve()), "--mcp-stdio"]})
threading.Thread(target=mcp.run, args=["streamable-http"], kwargs={"port": mcp_port, "stateless_http": True, "json_response": True}, daemon=True).start()
print(f"Semantic Studio: {url}\nModels and tables: {data_folder()}\nMCP server for AI tools: http://127.0.0.1:{mcp_port}/mcp\nPress Ctrl+C to stop.")
if not args.no_browser:
    threading.Timer(1, webbrowser.open, [url]).start()
serve(app, host="127.0.0.1", port=args.port, threads=8, max_request_body_size=512 * 1024 * 1024)
