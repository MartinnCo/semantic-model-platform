"""Start Semantic Studio on this computer.

Install once:  pip install -r requirements.txt
Run:  python run.py
"""
import argparse
import threading
import webbrowser
from pathlib import Path

from dotenv import load_dotenv
from waitress import serve

from api.app import create_app, data_folder

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--port", type=int, default=5050)
parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
args = parser.parse_args()

load_dotenv(Path(__file__).resolve().parent / ".env")
url = f"http://127.0.0.1:{args.port}"
app = create_app()
print(f"Semantic Studio: {url}\nModels and tables: {data_folder()}\nPress Ctrl+C to stop.")
if not args.no_browser:
    threading.Timer(1, webbrowser.open, [url]).start()
serve(app, host="127.0.0.1", port=args.port, threads=8, max_request_body_size=512 * 1024 * 1024)
