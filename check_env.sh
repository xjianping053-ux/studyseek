#!/usr/bin/env bash
# StudySeek 环境自检
# 用法：bash check_env.sh
# 逐项检查：seekdb / PowerContext / 应用依赖 / PowerContext SDK 解释器

set -u
FAIL=0

ok()   { printf '  \033[32m✅\033[0m %s\n' "$1"; }
bad()  { printf '  \033[31m❌\033[0m %s\n' "$1"; FAIL=$((FAIL + 1)); }

echo "== 1/4 seekdb (127.0.0.1:2881) =="
if command -v mysql >/dev/null 2>&1; then
  if mysql -h127.0.0.1 -P2881 -uroot --connect-timeout=3 -e "SELECT 1" >/dev/null 2>&1; then
    ok "连接正常"
  else
    bad "连不上；启动方式见 README「环境准备 → 1. seekdb」"
  fi
else
  if python3 -c "import socket;socket.create_connection(('127.0.0.1',2881),3)" >/dev/null 2>&1; then
    ok "端口 2881 可连接（未装 mysql 客户端，跳过 SQL 验证）"
  else
    bad "端口 2881 不通；启动方式见 README「环境准备 → 1. seekdb」"
  fi
fi

echo "== 2/4 PowerContext (http://127.0.0.1:8000) =="
if curl -fsS -m 3 "${POWERCONTEXT_URL:-http://127.0.0.1:8000}/v1/scopes" >/dev/null 2>&1; then
  ok "HTTP 可用"
else
  bad "连不上；启动：powercontext server run --env-file .env"
fi

echo "== 3/4 应用依赖 =="
if python3 -c "import fastapi, uvicorn, mysql.connector, pypdf" >/dev/null 2>&1; then
  ok "fastapi / uvicorn / mysql-connector-python / pypdf 均已安装"
else
  bad "缺少依赖；执行：python3 -m pip install -r requirements.txt"
fi

echo "== 4/4 PowerContext SDK（app/memory.py 要靠它读写记忆）=="
found=""
for p in "${POWERCONTEXT_PY:-}" "$HOME/powercontext/.venv/bin/python" "$HOME/.local/share/uv/tools/powercontext/bin/python" "$(command -v python3)"; do
  [ -n "$p" ] || continue
  [ -x "$p" ] || continue
  if "$p" -c "import powercontext" >/dev/null 2>&1; then
    found="$p"
    break
  fi
done
if [ -n "$found" ]; then
  ok "SDK 可用：$found"
else
  bad "没找到能 import powercontext 的解释器；设置 export POWERCONTEXT_PY=<那个 python>"
fi

echo
if [ "$FAIL" -eq 0 ]; then
  echo "全部通过 ✅  启动应用：python3 -m uvicorn app.main:app --host 0.0.0.0 --port 5000"
else
  echo "有 $FAIL 项未通过 ❌  按上面的提示逐项修，全绿再启动。"
fi
exit "$FAIL"
