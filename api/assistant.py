"""Understands questions: finds which KPI or dimension a question is about, by meaning.

A small open model from Hugging Face turns texts into vectors on this computer; close vectors mean
the same thing, across about 50 languages. It never writes SQL and never produces a number.

Install once:  pip install -r requirements-assistant.txt
Then:  python -m api.assistant     downloads the model (about 0.2 GB) and tries it
"""
import os
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
SURE, CLOSE, MARGIN, CHOICES = 0.55, 0.30, 0.10, 3
NOT_A_SHARE = 0.20  # taken off a KPI that is no percentage when the question asks for one
TIME = re.compile(r"\b(in|for|during|of|trong|vào)?\s*(năm|quý|tháng|year|quarter|month|q)?\s*\b(?:(?:19|20)\d\d|q[1-4])\b", re.I)
SHARE = re.compile(r"%|\b(percent|percentage|share|ratio|rate|proportion|tỷ lệ|tỉ lệ|phần trăm)\b", re.I)


class NotReady(Exception):
    """The model is not installed; the Studio falls back to matching words."""


class Assistant:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.lock = Lock()
        self.embed = None
        self.vector = lru_cache(maxsize=20_000)(self._vector)

    def installed(self):
        return self.embed is not None or any(self.folder.rglob("*.onnx"))

    def load(self, download=False):
        with self.lock:
            if self.embed:
                return
            if not download and not self.installed():
                raise NotReady
            os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
            os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
            try:
                from fastembed import TextEmbedding
            except ImportError as e:
                raise NotReady from e
            self.folder.mkdir(parents=True, exist_ok=True)
            model = TextEmbedding(MODEL, cache_dir=str(self.folder), threads=4, local_files_only=not download)
            self.embed = lambda text: next(iter(model.embed([text])))

    def _vector(self, text):
        v = [float(x) for x in self.embed(text)]
        size = sum(x * x for x in v) ** 0.5 or 1
        return tuple(x / size for x in v)

    def match(self, question, items, percent=()):
        """items: {id: [name, other names, description]}; percent: ids measured in %. Returns the item that is clearly meant, or the likely ones."""
        self.load()
        asked = self.vector(" ".join(TIME.sub(" ", question).split()) or question)
        scores = {k: max(sum(a * b for a, b in zip(asked, self.vector(t))) for t in texts) for k, texts in items.items() if texts}
        if percent and SHARE.search(question):
            scores = {k: s if k in percent else s - NOT_A_SHARE for k, s in scores.items()}
        ranked = sorted(scores, key=scores.get, reverse=True)
        if not ranked:
            return {"pick": None, "choices": []}
        first, second = scores[ranked[0]], scores[ranked[1]] if len(ranked) > 1 else 0
        return {"pick": ranked[0] if first >= SURE and first - second >= MARGIN else None,
                "choices": [k for k in ranked[:CHOICES] if scores[k] >= CLOSE], "score": round(first, 3)}


def model_folder(data):
    return Path(os.environ.get("STUDIO_MODELS") or Path(data) / "models")


if __name__ == "__main__":
    from dotenv import load_dotenv

    from .storage import data_folder
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    a = Assistant(model_folder(data_folder()))
    a.load(download=True)
    print("Model folder:", a.folder)
    print(a.match("Có bao nhiêu người nghỉ việc?", {"departures": ["Departures", "Employees who left"], "revenue": ["Revenue"]}))
