#!/usr/bin/env sh
cd "$(dirname "$0")" || exit 1
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
python -c "import critiguard, streamlit, uvicorn" >/dev/null 2>&1 || pip install -q -e ".[dev]"
python launcher.py
