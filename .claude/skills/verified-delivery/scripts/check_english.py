"""Report Vietnamese text in repository files. Exit code 1 if any is found.

Add the comment "allow-vietnamese" to a line that must keep original names.
Vietnamese written without diacritics is not detected.
"""
import re
import subprocess
import sys
from pathlib import Path

VIETNAMESE = re.compile(
    "[\u00c0-\u00c3\u00c8-\u00ca\u00cc\u00cd\u00d2-\u00d5\u00d9\u00da\u00dd"
    "\u00e0-\u00e3\u00e8-\u00ea\u00ec\u00ed\u00f2-\u00f5\u00f9\u00fa\u00fd"
    "\u0102\u0103\u0110\u0111\u0128\u0129\u0168\u0169\u01a0\u01a1\u01af\u01b0"
    "\u0300\u0301\u0303\u0309\u0323\u1ea0-\u1ef9]"
)


def main() -> int:
    listing = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True, check=True,
    ).stdout.decode("utf-8")
    found = 0
    for name in sorted(set(filter(None, listing.split("\0")))):
        try:
            text = Path(name).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if VIETNAMESE.search(line) and "allow-vietnamese" not in line:
                found += 1
                print(ascii(f"{name}:{number}: {line.strip()}")[1:-1])
    print(f"{found} line(s) with Vietnamese text.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
