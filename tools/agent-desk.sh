#!/bin/sh
# Nexuus Bot: run me from a terminal. The dashboard opens in your browser.
# No elevation, ever: nothing here asks for a password.
DIR="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$DIR/../src:$PYTHONPATH"

# The server stays in this terminal so it prints the one-time start link;
# Ctrl+C stops the desk.
if command -v python3 >/dev/null 2>&1; then
  if python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >/dev/null 2>&1; then
    exec python3 -m nexuusbot.server
  fi
fi

# Last rung: uv bootstraps its own Python. Native TLS reads the system trust
# store, so a Linux mirror with its own root keeps working.
if command -v uv >/dev/null 2>&1; then
  export UV_NATIVE_TLS=1
  exec uv run --no-project python -m nexuusbot.server
fi

echo "python3 not found on PATH or older than 3.10, and no uv. Install Python 3.10+ for your user, or install uv."
exit 1
