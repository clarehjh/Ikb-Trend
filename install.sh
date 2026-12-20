#!/bin/bash
set -eu
cd "$(dirname "$0")"
umask 077
if [[ ! -x .venv/bin/python ]]; then
    "${PYTHON:-python3.12}" -m venv .venv
fi
.venv/bin/python -m pip install -r requirements-push.txt
if [[ ! -e config/config.yaml ]]; then
    cp config/config.example.yaml config/config.yaml
fi
if [[ ! -s .feishu ]]; then
    read -rsp "Feishu Webhook: " hook
    echo
    [[ "$hook" =~ ^https://open\.feishu\.cn/open-apis/bot/v2/hook/[a-zA-Z0-9-]+$ ]] || exit 1
    printf '%s\n' "$hook" > .feishu
fi
chmod 600 .feishu config/config.yaml
bash run.sh --show-schedule
