#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_FILE="$SCRIPT_DIR/hub_manager.py"
PID_FILE="$SCRIPT_DIR/runtime/run/hub_manager.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "Local Project Hub 未运行（未找到 PID 文件）。"
  exit 0
fi

hub_pid="$(tr -d '[:space:]' < "$PID_FILE")"

if [[ ! "$hub_pid" =~ ^[0-9]+$ ]]; then
  echo "PID 文件内容无效，已清理：$PID_FILE" >&2
  rm -f "$PID_FILE"
  exit 1
fi

if ! kill -0 "$hub_pid" 2>/dev/null; then
  echo "Local Project Hub 未运行，已清理失效 PID 文件。"
  rm -f "$PID_FILE"
  exit 0
fi

process_command="$(ps -p "$hub_pid" -o command= 2>/dev/null || true)"
if [[ "$process_command" != *"$APP_FILE"* ]]; then
  echo "拒绝停止 PID ${hub_pid}：该进程不是当前目录下的 Local Project Hub。" >&2
  echo "进程命令：$process_command" >&2
  rm -f "$PID_FILE"
  exit 1
fi

echo "正在关闭 Local Project Hub（PID：${hub_pid}）…"
kill -TERM "$hub_pid"

for _ in {1..100}; do
  if ! kill -0 "$hub_pid" 2>/dev/null; then
    rm -f "$PID_FILE"
    echo "Local Project Hub 已关闭。"
    echo "由 Hub 管理的项目进程保持运行。"
    exit 0
  fi
  sleep 0.1
done

echo "Hub 未在 10 秒内退出，正在强制结束…" >&2
kill -KILL "$hub_pid" 2>/dev/null || true

for _ in {1..30}; do
  if ! kill -0 "$hub_pid" 2>/dev/null; then
    break
  fi
  sleep 0.1
done

if kill -0 "$hub_pid" 2>/dev/null; then
  echo "无法关闭 PID ${hub_pid}，请手动检查。" >&2
  exit 1
fi

rm -f "$PID_FILE"
echo "Local Project Hub 已关闭。"
echo "由 Hub 管理的项目进程保持运行。"
