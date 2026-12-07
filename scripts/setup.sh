#!/bin/sh
# Install on Linux as a normal user. Author: Ryuto.
set -eu
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python -m cardcord key
printf '\nTry: .venv/bin/python -m cardcord serve --mode demo\n'
