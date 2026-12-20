#!/bin/bash
set -eu
cd "$(dirname "$0")"
umask 077
exec 9>.run.lock
flock -n 9 || exit 0
if [[ -s .feishu ]]; then
    FEISHU_WEBHOOK_URL=$(cat .feishu)
    export FEISHU_WEBHOOK_URL
fi
exec .venv/bin/python -m trendradar "$@"
