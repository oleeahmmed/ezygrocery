#!/usr/bin/env bash
# Run on the cPanel server from the app folder after uploading new code (D3).
# Needs DJANGO_SECRET_KEY set in cPanel > Setup Python App > Environment variables.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PY:-python}"   # in cPanel: run `source <virtualenv>/bin/activate` first

cp db.sqlite3 "db.sqlite3.bak-$(date +%Y%m%d-%H%M%S)"   # SQLite backup before migrating
"$PY" -m pip install -q -r requirements.txt
"$PY" manage.py migrate --noinput
"$PY" manage.py collectstatic --noinput
"$PY" manage.py check --deploy
mkdir -p tmp && touch tmp/restart.txt                     # Passenger restart
echo "Deployed."
