#!/bin/zsh
# Daily e-GP scrape, started by launchd (deploy/macos/com.tenderiq.egp-scrape.plist).
# Writes a log to storage/private/logs/egp_scrape.log (not in Git).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p storage/private/logs
{
  echo "===== $(date '+%Y-%m-%d %H:%M:%S %Z') ====="
  ./.venv/bin/python -m app.cli scrape-egp
} >> storage/private/logs/egp_scrape.log 2>&1
