"""Kiểm tra máy và thư mục hiện tại đã đủ để dùng bộ skill nền chưa.

Chạy:  python check_env.py   (macOS: python3 check_env.py)
Chỉ đọc, không cài và không sửa gì. Thoát mã 1 nếu thiếu phần bắt buộc.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLAUDE_HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")

# (lệnh, phiên bản tối thiểu, bắt buộc, dùng cho, cách cài)
TOOLS = [
    ("git", (2, 0), True, "tải và lưu phiên bản", "https://git-scm.com/downloads"),
    ("node", (22, 12), True, "ponytail, claude-mem, design-taste-frontend, playwright-cli", "https://nodejs.org (bản LTS)"),
    ("npx", None, True, "cài hoặc cập nhật skill", "đi kèm Node.js"),
    ("claude", None, False, "cài plugin bằng lệnh", "https://code.claude.com/docs/en/setup"),
    ("uv", None, False, "cài graphify", "https://docs.astral.sh/uv/getting-started/installation/"),
    ("graphify", None, False, "skill graphify (hiểu repo lạ)", "uv tool install graphifyy"),
    ("playwright-cli", None, False, "chụp và kiểm tra giao diện", "npm install -g @playwright/cli@0.1.27"),
]


def parse_version(text):
    match = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text)
    return tuple(int(n or 0) for n in match.groups()) if match else None


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def run(args):
    try:
        done = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (done.stdout + done.stderr).strip() if done.returncode == 0 else None


def check_tools():
    yield (sys.version_info >= (3, 10), True, f"Python {sys.version.split()[0]}",
           "cần 3.10 trở lên: https://www.python.org/downloads/")
    for name, minimum, required, purpose, install in TOOLS:
        path = shutil.which(name)
        output = run([path, "--version"]) if path else None
        version = parse_version(output or "")
        good = output is not None and (minimum is None or (version is not None and version >= minimum))
        shown = ".".join(map(str, version)) if version else ("có" if output is not None else "không chạy được")
        need = f", cần {'.'.join(map(str, minimum))} trở lên" if minimum else ""
        yield good, required, f"{name} {shown} ({purpose}{need})", f"cài: {install}"


def check_git_identity():
    git = shutil.which("git")
    for key in ("user.name", "user.email") if git else ():
        yield bool(run([git, "config", key])), False, f"git {key}", f'git config --global {key} "..."'


def check_plugins():
    settings = read_json(ROOT / ".claude" / "settings.json")
    yield settings is not None, True, ".claude/settings.json", "thiếu hoặc sai JSON"
    installed = (read_json(CLAUDE_HOME / "plugins" / "installed_plugins.json") or {}).get("plugins", {})
    for name, enabled in ((settings or {}).get("enabledPlugins") or {}).items():
        if enabled:
            yield name in installed, False, f"plugin {name}", f"claude plugin install {name} (xem huong-dan/CAI-DAT.md)"


def check_skills():
    folders = sorted(p for p in (ROOT / ".claude" / "skills").glob("*") if p.is_dir())
    yield bool(folders), True, f"{len(folders)} skill trong .claude/skills", "chạy apply.py từ bộ nền"
    for folder in folders:
        try:
            head = (folder / "SKILL.md").read_text(encoding="utf-8")[:4000]
        except OSError:
            head = ""
        good = head.startswith("---") and "\nname:" in head and "\ndescription:" in head
        yield good, True, f"skill {folder.name}", "SKILL.md thiếu hoặc hỏng, chép lại từ bộ nền"


def check_mcp():
    config = read_json(ROOT / ".mcp.json")
    if config is None:
        yield not (ROOT / ".mcp.json").exists(), True, ".mcp.json", "sai JSON"
        return
    names = set(re.findall(r"\$\{(\w+)", json.dumps(config)))
    for name in sorted(names):
        yield bool(os.environ.get(name)), False, f"biến {name} (chỉ cần khi dùng 21st)", "đặt biến môi trường, không ghi vào file"


def check_project():
    try:
        left = sorted(set(re.findall(r"\{\{(\w+)\}\}", (ROOT / "CLAUDE.md").read_text(encoding="utf-8"))))
    except OSError:
        yield False, False, "CLAUDE.md", "chưa có"
        return
    yield not left, False, "CLAUDE.md đã điền", f"còn {len(left)} chỗ trống: mở Claude Code, gõ /khoi-dong-du-an"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    failed = 0
    for title, check in [("Công cụ", check_tools), ("Git", check_git_identity), ("Plugin", check_plugins),
                         ("Skill", check_skills), ("MCP", check_mcp), ("Dự án", check_project)]:
        print(f"\n{title}")
        for good, required, label, hint in check():
            failed += required and not good
            mark = "ĐẠT  " if good else ("THIẾU" if required else "NÊN CÓ")
            print(f"  [{mark}] {label}" + ("" if good else f"\n          -> {hint}"))
    print(f"\n{'Đủ phần bắt buộc.' if not failed else f'Thiếu {failed} phần bắt buộc.'}"
          " Không kiểm tra: đăng nhập Claude, trình duyệt của playwright-cli, kết nối MCP.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
