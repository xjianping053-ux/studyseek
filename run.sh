#!/usr/bin/env bash
# StudySeek 一键启动（Linux / WSL2）
# 用法：bash run.sh；可用 PORT=8000 bash run.sh 换端口
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-5000}"

python3 -m pip install -q -r requirements.txt
exec python3 -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
