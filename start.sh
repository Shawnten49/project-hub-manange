#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_FILE="$SCRIPT_DIR/hub_manager.py"
VENV_DIR="$SCRIPT_DIR/.venv"
PID_FILE="$SCRIPT_DIR/runtime/run/hub_manager.pid"
LOG_DIR="$SCRIPT_DIR/runtime/logs"
LOG_FILE="$LOG_DIR/hub_manager.out"

HUB_HOST="${HUB_HOST:-127.0.0.1}"
HUB_PORT="${HUB_PORT:-9000}"
HUB_START_TIMEOUT="${HUB_START_TIMEOUT:-30}"

case "$HUB_HOST" in
  0.0.0.0|"::") BROWSER_HOST="127.0.0.1" ;;
  *) BROWSER_HOST="$HUB_HOST" ;;
esac

if [[ "$BROWSER_HOST" == *:* ]]; then
  URL_HOST="[$BROWSER_HOST]"
else
  URL_HOST="$BROWSER_HOST"
fi

DASHBOARD_URL="http://$URL_HOST:$HUB_PORT"

if [[ ! -f "$APP_FILE" ]]; then
  echo "错误：找不到 $APP_FILE" >&2
  exit 1
fi

has_dependencies() {
  "$1" -c "import fastapi, uvicorn, psutil" >/dev/null 2>&1
}

install_dependencies() {
  echo "正在安装依赖：fastapi uvicorn psutil"
  "$1" -m pip install --quiet --upgrade pip
  "$1" -m pip install --quiet "fastapi>=0.110,<1.0" "uvicorn>=0.27,<1.0" "psutil>=5.9,<8.0"
}

if [[ -n "${HUB_PYTHON:-}" ]]; then
  PYTHON_BIN="$HUB_PYTHON"
elif [[ -x "$VENV_DIR/bin/python" ]]; then
  PYTHON_BIN="$VENV_DIR/bin/python"
elif command -v python3 >/dev/null 2>&1 && has_dependencies "$(command -v python3)"; then
  PYTHON_BIN="$(command -v python3)"
else
  PYTHON_BIN="$VENV_DIR/bin/python"
fi

if [[ ! -x "$PYTHON_BIN" ]]; then
  if ! command -v python3 >/dev/null 2>&1; then
    echo "错误：未找到 Python 3，请先安装 Python 3.9 或更高版本。" >&2
    exit 1
  fi
  echo "首次运行，正在创建 Python 虚拟环境…"
  if ! python3 -m venv "$VENV_DIR"; then
    echo "错误：创建虚拟环境失败。请确认 Python 已安装 venv/ensurepip 组件。" >&2
    exit 1
  fi
  PYTHON_BIN="$VENV_DIR/bin/python"
fi

if ! has_dependencies "$PYTHON_BIN"; then
  if [[ -n "${HUB_PYTHON:-}" ]]; then
    echo "错误：HUB_PYTHON 指定的解释器缺少 fastapi、uvicorn 或 psutil。" >&2
    exit 1
  elif [[ "$PYTHON_BIN" == "$VENV_DIR/bin/python" ]] || ! command -v python3 >/dev/null 2>&1; then
    install_dependencies "$PYTHON_BIN"
  else
    echo "系统 Python 缺少依赖，正在创建项目虚拟环境…"
    python3 -m venv "$VENV_DIR"
    PYTHON_BIN="$VENV_DIR/bin/python"
    install_dependencies "$PYTHON_BIN"
  fi
fi

health_check() {
  "$PYTHON_BIN" - "$DASHBOARD_URL/api/health" <<'PY' >/dev/null 2>&1
import json
import sys
import urllib.request

try:
    with urllib.request.urlopen(sys.argv[1], timeout=1.2) as response:
        data = json.loads(response.read().decode("utf-8"))
    raise SystemExit(0 if data.get("service") == "local-project-hub" else 1)
except Exception:
    raise SystemExit(1)
PY
}

if [[ -f "$PID_FILE" ]]; then
  existing_pid="$(tr -d '[:space:]' < "$PID_FILE")"
  if [[ "$existing_pid" =~ ^[0-9]+$ ]] && kill -0 "$existing_pid" 2>/dev/null; then
    existing_command="$(ps -p "$existing_pid" -o command= 2>/dev/null || true)"
    if [[ "$existing_command" == *"$APP_FILE"* ]]; then
      echo "Local Project Hub 已在运行，PID：$existing_pid"
      echo "控制台地址：$DASHBOARD_URL"
      exit 0
    fi
  fi
  echo "检测到失效的 PID 文件，正在清理…"
  rm -f "$PID_FILE"
fi

if health_check; then
  echo "Local Project Hub 已在运行：$DASHBOARD_URL"
  exit 0
fi

mkdir -p "$LOG_DIR" "$(dirname "$PID_FILE")"
printf '\n[%s] Starting Local Project Hub on %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$DASHBOARD_URL" >> "$LOG_FILE"

export HUB_HOST HUB_PORT
if [[ "${HUB_NO_BROWSER:-0}" == "1" ]]; then
  nohup "$PYTHON_BIN" "$APP_FILE" --no-browser >> "$LOG_FILE" 2>&1 &
else
  nohup "$PYTHON_BIN" "$APP_FILE" >> "$LOG_FILE" 2>&1 &
fi

HUB_PID=$!
printf '%s\n' "$HUB_PID" > "$PID_FILE"

echo "正在启动 Local Project Hub…"
deadline=$((SECONDS + HUB_START_TIMEOUT))
while (( SECONDS < deadline )); do
  if health_check; then
    echo "启动成功，PID：$HUB_PID"
    echo "控制台地址：$DASHBOARD_URL"
    echo "运行日志：$LOG_FILE"
    exit 0
  fi
  if ! kill -0 "$HUB_PID" 2>/dev/null; then
    rm -f "$PID_FILE"
    echo "启动失败，Hub 进程已退出。最近日志：" >&2
    tail -n 30 "$LOG_FILE" >&2 || true
    exit 1
  fi
  sleep 0.25
done

echo "Hub 进程已创建，但健康检查在 ${HUB_START_TIMEOUT} 秒内未通过。" >&2
echo "PID：${HUB_PID}，请查看日志：${LOG_FILE}" >&2
exit 1
