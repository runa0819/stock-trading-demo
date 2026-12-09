#!/bin/bash
# ダブルクリックでダミーAPIサーバーを起動（macOS）
cd "$(dirname "$0")"
echo "株や姫 ダミーAPIサーバーを起動します。"
echo "このウィンドウを開いたままにしてください（閉じると停止します）。"
echo "停止するには Ctrl+C を押してください。"
echo
exec python3 server.py
