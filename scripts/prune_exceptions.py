"""Delete each exception line of pyproject.toml's exclude-newer-package table whose date the wait has passed:
uv would otherwise hold that package back at the line's date.

With --check, change nothing: fail unless the wait is at least 7 days, there is no uv.toml (uv would read it in place
of [tool.uv]), no other table under [tool.uv] sets a wait, and every exception is a line this script deletes, dated no
later than tomorrow."""

import re
import sys
import tomllib
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

# A whole line: a quoted package name and a date at 00:00 UTC, with an optional comment
EXCEPTION = re.compile(r"""\s*["'][^"']+["']\s*=\s*["'](\d{4}-\d\d-\d\dT00:00:00Z)["']\s*(#.*)?""")


def without_exceptions(text: str, until: datetime) -> str:
    """The text without its exception lines dated no later than `until`."""
    last = f"{until:%Y-%m-%dT%H:%M:%SZ}"
    lines = text.splitlines(keepends=True)
    return "".join(line for line in lines if not ((found := EXCEPTION.fullmatch(line.rstrip())) and found[1] <= last))


def waits(value: object, at: str = "") -> Iterator[str]:
    """The dotted path of each wait setting in `value`."""
    items = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
    for key, child in items:
        below = f"{at}.{key}" if at else str(key)
        if key in ("exclude-newer", "exclude-newer-package"):
            yield below
        yield from waits(child, below)


path = Path("pyproject.toml")
text = path.read_text()
config = tomllib.loads(text)
days, unit = config["tool"]["uv"]["exclude-newer"].split()
now = datetime.now(UTC)
if sys.argv[1:] == ["--check"]:
    assert int(days) >= 7 and unit in ("day", "days"), "exclude-newer must be at least 7 days"
    assert not Path("uv.toml").exists(), "Delete uv.toml and set uv options under [tool.uv] in pyproject.toml"
    top = ("exclude-newer", "exclude-newer-package")
    extra = [at for at in waits(config["tool"]["uv"]) if at not in top]
    assert not extra, f"Set the wait only directly under [tool.uv], not also at: {extra}"
    left = tomllib.loads(without_exceptions(text, now + timedelta(1)))["tool"]["uv"].get("exclude-newer-package")
    assert not left, f'Write each as "<package>" = "YYYY-MM-DDT00:00:00Z", dated no later than tomorrow: {left}'
else:
    path.write_text(without_exceptions(text, now - timedelta(int(days))))
