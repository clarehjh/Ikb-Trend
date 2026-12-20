#!/bin/bash
set -euo pipefail
cd /opt/Ikb-Trend
umask 077
test -f trendradar/digest.py && test -f feishu_bot.py && test -x .venv/bin/python || { echo "请先检查解压目录和精选版文件"; exit 1; }
.venv/bin/python -m pip install 'lark-oapi>=1.4,<2' -i https://pypi.tuna.tsinghua.edu.cn/simple
.venv/bin/python - <<'PY'
from pathlib import Path
import getpass,json,secrets
import lark_oapi as lark
import feishu_bot
from trendradar.__main__ import NewsAnalyzer
lark.EventDispatcherHandler.builder("","").register_p2_im_message_receive_v1(feishu_bot.receive).build()
with open("/dev/tty") as tty:
    print("App ID: ",end="",flush=True)
    app=tty.readline().strip()
secret=getpass.getpass("App Secret (hidden): ").strip()
if not app.startswith("cli_") or not secret:
    raise SystemExit("请检查 App ID 和 Secret")
cfg=Path(".bot-config")
if Path(".bot-owner").exists() and cfg.exists() and json.loads(cfg.read_text())["app_id"]!=app:
    raise SystemExit("已绑定其他应用，请先核对 App ID")
cfg.write_text(json.dumps(dict(app_id=app,app_secret=secret)))
cfg.chmod(0o600)
if not Path(".bot-owner").exists():
    code=secrets.token_hex(8)
    Path(".bot-pair").write_text(code)
    print("发布后，私聊机器人发送以下一行（不要发到群里）")
    print("绑定 "+code)
PY
cat >/etc/systemd/system/ikb-trend-bot.service <<'UNIT'
[Unit]
Description=Ikb-Trend Feishu command listener
After=network-online.target

[Service]
WorkingDirectory=/opt/Ikb-Trend
ExecStart=/opt/Ikb-Trend/.venv/bin/python -u /opt/Ikb-Trend/feishu_bot.py
Restart=always
RestartSec=10
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable ikb-trend-bot
systemctl restart ikb-trend-bot
sleep 4
systemctl is-active ikb-trend-bot
