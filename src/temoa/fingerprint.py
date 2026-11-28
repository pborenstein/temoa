"""Fingerprint of the code a process is running (DEC-105).

The CLI only uses the warm server when both run the same code; otherwise a
server started before a change would quietly answer differently. Any change
to a .py file in the package changes the fingerprint.

Computed once per process and cached, so a server reports the code it
loaded at startup, not whatever is on disk later.
"""
import hashlib
from functools import lru_cache
from pathlib import Path

PACKAGE_DIR = Path(__file__).parent
HEADER = "X-Temoa-Fingerprint"


@lru_cache(maxsize=1)
def code_fingerprint() -> str:
    h = hashlib.sha256()
    for path in sorted(PACKAGE_DIR.rglob("*.py")):
        h.update(str(path.relative_to(PACKAGE_DIR)).encode())
        h.update(path.read_bytes())
    return h.hexdigest()[:16]
