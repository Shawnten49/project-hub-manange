export function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

export function safeHttpUrl(value) {
  try {
    const parsed = new URL(String(value || ""));
    return parsed.protocol === "http:" || parsed.protocol === "https:" ? parsed.href : "";
  } catch {
    return "";
  }
}

export function refreshIcons() {
  if (window.lucide && typeof window.lucide.createIcons === "function") {
    window.lucide.createIcons({
      attrs: { "stroke-width": 1.8 }
    });
  }
}

export function formatUptime(seconds) {
  if (seconds === null || seconds === undefined) return "";
  const total = Math.max(0, Number(seconds));
  if (total < 60) return `${Math.round(total)} 秒`;
  if (total < 3600) return `${Math.floor(total / 60)} 分钟`;
  if (total < 86400) {
    const hours = Math.floor(total / 3600);
    const minutes = Math.floor((total % 3600) / 60);
    return `${hours} 小时 ${minutes} 分`;
  }
  return `${Math.floor(total / 86400)} 天`;
}

export function formatTime(value) {
  if (!value) return "--:--:--";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "--:--:--";
  return new Intl.DateTimeFormat("zh-CN", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false
  }).format(date);
}

export function projectInitial(project) {
  const source = (project.name_zh || project.name || "P").trim();
  return Array.from(source)[0] || "P";
}

export function syncBodyLock() {
  const modalOpen = !document.getElementById("projectModal").classList.contains("hidden");
  const drawerOpen = !document.getElementById("logDrawer").classList.contains("hidden");
  const forceStopModal = document.getElementById("forceStopModal");
  const forceStopOpen = forceStopModal
    ? !forceStopModal.classList.contains("hidden")
    : false;
  document.body.classList.toggle("overflow-hidden", modalOpen || drawerOpen || forceStopOpen);
}
