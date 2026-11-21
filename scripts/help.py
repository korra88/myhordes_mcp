"""The Discord bot's /help: prompts/discord-help.md and the version line.

Run by the listener as an argv command (discord-listener.toml, [[commands]] name = "help").
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from myhordes_mcp.version import version_line  # noqa: E402

print((ROOT / "prompts" / "discord-help.md").read_text(encoding="utf-8").rstrip() + "\n\n-# " + version_line())
