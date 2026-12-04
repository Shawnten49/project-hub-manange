import { formatTime } from "../utils.js";

function setText(id, value) {
  const element = document.getElementById(id);
  if (element && element.textContent !== value) {
    element.textContent = value;
  }
}

export function renderSummary(summary) {
  setText("totalCount", String(summary.total));
  setText("runningCount", String(summary.running));
  setText("stoppedCount", String(summary.stopped));

  setText("totalHint", summary.total
    ? `${summary.running} 运行 · ${summary.stopped} 停止`
    : "等待添加本地项目");
  setText("runningHint", summary.starting
    ? `另有 ${summary.starting} 个项目正在启动`
    : summary.running
      ? "进程与端口校验正常"
      : "所有服务均已停止");
  setText("stoppedHint", summary.stopped
    ? "可随时重新启动"
    : "暂无离线项目");

  const stopAllButton = document.getElementById("stopAllButton");
  if (stopAllButton) {
    stopAllButton.disabled = summary.running + summary.starting === 0;
  }
  setText("lastUpdated", formatTime(new Date().toISOString()));
}
