#!/usr/bin/env bash
# One-shot installer for faceit-tg-bot on a fresh Debian/Ubuntu VPS.
# Usage:
#   curl -sSL <this-file-url> | BOT_TOKEN="123:abc" bash
# or, if the repo is already on the server:
#   BOT_TOKEN="123:abc" ./install.sh
set -euo pipefail

APP_DIR=/opt/faceit-tg-bot
REPO_RAW="https://raw.githubusercontent.com/REPLACE_ME/faceit-tg-bot/main"  # not used yet; local copy preferred

: "${BOT_TOKEN:?Set BOT_TOKEN env var (token from @BotFather)}"

echo "==> Installing system packages"
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip

echo "==> Deploying app to $APP_DIR"
mkdir -p "$APP_DIR"

# If the script runs next to the sources (cloned/uploaded repo), copy them.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"
if [[ -n "${SCRIPT_DIR:-}" && -f "$SCRIPT_DIR/bot.py" ]]; then
  cp "$SCRIPT_DIR"/bot.py "$SCRIPT_DIR"/clip_resolver.py "$SCRIPT_DIR"/requirements.txt "$APP_DIR/"
elif [[ ! -f "$APP_DIR/bot.py" ]]; then
  echo "ERROR: bot.py not found. Upload bot.py, clip_resolver.py and requirements.txt to $APP_DIR first," >&2
  echo "or run this script from the directory containing them." >&2
  exit 1
fi

echo "==> Creating venv and installing deps"
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install -q --upgrade pip
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"

echo "==> Creating systemd unit"
cat > /etc/systemd/system/faceit-tg-bot.service <<EOF
[Unit]
Description=faceit-tg-bot (FACEIT video links -> inline Telegram video)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$APP_DIR
Environment=BOT_TOKEN=$BOT_TOKEN
Environment=DELETE_ORIGINAL=${DELETE_ORIGINAL:-0}
ExecStart=$APP_DIR/.venv/bin/python $APP_DIR/bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now faceit-tg-bot

sleep 3
systemctl --no-pager --full status faceit-tg-bot | head -15
echo
echo "==> Done. Logs: journalctl -u faceit-tg-bot -f"
echo "==> Don't forget: disable Group Privacy in @BotFather and re-add the bot to the group!"
