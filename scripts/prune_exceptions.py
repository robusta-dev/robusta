"""Delete each exception line of pyproject.toml's exclude-newer-package table whose date the wait has passed:
uv would otherwise hold that package back at the line's date.

With --check, change nothing: fail unless the wait is at least 7 days and every exception is a line this script
deletes, dated no later than tomorrow."""

import re
import sys
import tomllib
from datetime import UTC, datetime, timedelta
from pathlib import Path

# A whole line: a quoted package name and a date at 00:00 UTC, with an optional comment
EXCEPTION = re.compile(r"""\s*["'][^"']+["']\s*=\s*["'](\d{4}-\d\d-\d\dT00:00:00Z)["']\s*(#.*)?""")


def without_exceptions(text: str, until: datetime) -> str:
    """The text without its exception lines dated no later than `until`."""
    last = f"{until:%Y-%m-%dT%H:%M:%SZ}"
    lines = text.splitlines(keepends=True)
    return "".join(line for line in lines if not ((found := EXCEPTION.fullmatch(line.rstrip())) and found[1] <= last))


path = Path("pyproject.toml")
text = path.read_text()
days, unit = tomllib.loads(text)["tool"]["uv"]["exclude-newer"].split()
now = datetime.now(UTC)
if sys.argv[1:] == ["--check"]:
    assert int(days) >= 7 and unit in ("day", "days"), "exclude-newer must be at least 7 days"
    left = tomllib.loads(without_exceptions(text, now + timedelta(1)))["tool"]["uv"].get("exclude-newer-package")
    assert not left, f'Write each as "<package>" = "YYYY-MM-DDT00:00:00Z", dated no later than tomorrow: {left}'
else:
    path.write_text(without_exceptions(text, now - timedelta(int(days))))
