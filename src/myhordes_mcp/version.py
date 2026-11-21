"""The version of this MCP server: the git tag (`v0.1.0`), with the commits since and the
short hash when the checkout is past it (`0.1.0+3.gabc1234`). Without git (a copy of the
files), RELEASE. Reported to every MCP client in `serverInfo` and shown by the Discord
bot's /help. Versioning rules and upgrade notes: CHANGELOG.md.
"""

import subprocess
from pathlib import Path

# Standard library only: scripts/help.py runs it with the system python3 (no .venv, no .env).
PROJECT_ROOT = Path(__file__).resolve().parents[2]

RELEASE = "0.1.0"   # the latest tag; bump it in the release commit (CHANGELOG.md, "Releasing")


def _git(*args: str) -> str:
    try:
        out = subprocess.run(["git", "-C", str(PROJECT_ROOT), *args], capture_output=True, text=True,
                             timeout=5, check=True)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def version() -> str:
    """'0.1.0' on the tag, '0.1.0+3.gabc1234' three commits later, '+dirty' with local edits."""
    desc = _git("describe", "--tags", "--match", "v[0-9]*", "--dirty")
    if not desc:
        return RELEASE
    desc = desc.removeprefix("v")
    dirty = desc.endswith("-dirty")
    desc = desc.removesuffix("-dirty")
    parts = desc.rsplit("-", 2)
    if len(parts) == 3 and parts[1].isdigit() and parts[2].startswith("g"):
        desc = f"{parts[0]}+{parts[1]}.{parts[2]}"
    return desc + ("+dirty" if dirty and "+" not in desc else ".dirty" if dirty else "")


def version_line() -> str:
    """'Version 0.1.0 (a1b2c3d, 2026-11-21)' for /help."""
    commit = _git("log", "-1", "--format=%h, %cs")
    return f"Version {version()}" + (f" ({commit})" if commit else "")
