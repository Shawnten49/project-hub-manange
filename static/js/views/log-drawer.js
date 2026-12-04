import { api } from "../api.js";
import { formatTime, refreshIcons, syncBodyLock } from "../utils.js";
import { toast } from "./toast.js";

const DRAWER_MARKUP = `
  <div class="absolute inset-0 bg-black/60 backdrop-blur-[2px]" data-close-drawer></div>
  <aside class="drawer-shell absolute inset-y-0 right-0 flex w-full max-w-2xl flex-col border-l border-slate-700/50 bg-[#05080d]">
    <div class="flex items-center justify-between border-b border-slate-800 bg-[#090e16] px-4 py-3.5 sm:px-5">
      <div class="flex min-w-0 items-center gap-3">
        <div class="flex gap-1.5">
          <span class="h-2.5 w-2.5 rounded-full bg-rose-400/75"></span>
          <span class="h-2.5 w-2.5 rounded-full bg-amber-300/75"></span>
          <span class="h-2.5 w-2.5 rounded-full bg-mint/75"></span>
        </div>
        <div class="min-w-0">
          <p class="font-mono text-[9px] uppercase tracking-[0.18em] text-slate-600">Live runtime log</p>
          <h3 id="logProjectTitle" class="truncate text-sm font-bold text-slate-200">项目日志</h3>
        </div>
      </div>
      <div class="flex items-center gap-1.5">
        <button id="refreshLogButton" type="button" class="grid h-8 w-8 place-items-center rounded-lg text-slate-500 transition hover:bg-slate-800 hover:text-slate-200" title="刷新日志" aria-label="刷新日志">
          <i data-lucide="refresh-cw" class="h-4 w-4"></i>
        </button>
        <button id="clearLogButton" type="button" class="grid h-8 w-8 place-items-center rounded-lg text-slate-500 transition hover:bg-rose-500/10 hover:text-rose-300" title="清空日志" aria-label="清空日志">
          <i data-lucide="trash-2" class="h-4 w-4"></i>
        </button>
        <button type="button" class="grid h-8 w-8 place-items-center rounded-lg text-slate-500 transition hover:bg-slate-800 hover:text-slate-200" data-close-drawer aria-label="关闭日志">
          <i data-lucide="x" class="h-4 w-4"></i>
        </button>
      </div>
    </div>
    <div class="flex items-center justify-between gap-3 border-b border-slate-800/80 bg-[#070b11] px-4 py-2.5 sm:px-5">
      <div class="flex min-w-0 items-center gap-2 text-[10px] text-slate-600">
        <span class="status-dot is-live h-1.5 w-1.5 text-mint"></span>
        <span id="logStreamState">自动刷新中</span>
        <span class="text-slate-800">/</span>
        <span id="logLineCount" class="font-mono">0 lines</span>
      </div>
      <span id="logUpdatedAt" class="shrink-0 font-mono text-[9px] text-slate-600">--:--:--</span>
    </div>
    <div id="logViewport" class="min-h-0 flex-1 overflow-auto bg-[#030609] p-4 sm:p-5">
      <pre id="logContent" class="terminal-log whitespace-pre-wrap break-words font-mono text-[11.5px] leading-[1.75]"></pre>
    </div>
    <div class="flex items-center justify-between gap-3 border-t border-slate-800 bg-[#070b11] px-4 py-2.5 text-[9px] text-slate-600 sm:px-5">
      <span id="logFilePath" class="truncate font-mono"></span>
      <span class="shrink-0">最多显示最新 100 行</span>
    </div>
  </aside>
`;

export function initLogDrawer() {
  const drawer = document.getElementById("logDrawer");
  drawer.innerHTML = DRAWER_MARKUP;

  const viewport = document.getElementById("logViewport");
  const content = document.getElementById("logContent");
  const refreshButton = document.getElementById("refreshLogButton");
  const clearButton = document.getElementById("clearLogButton");

  let projectId = null;
  let pollTimer = null;
  let requestBusy = false;

  async function load({ forceScroll = false } = {}) {
    if (!projectId || requestBusy) return;
    requestBusy = true;
    const nearBottom = viewport.scrollHeight - viewport.scrollTop - viewport.clientHeight < 80;
    const refreshIcon = refreshButton.querySelector("svg, i");
    if (refreshIcon) refreshIcon.classList.add("spin");

    try {
      const data = await api(`/api/projects/${projectId}/logs?lines=100`);
      if (!projectId) return;
      content.textContent = data.content
        || "暂无日志。启动项目后，stdout 和 stderr 会实时显示在这里。";
      document.getElementById("logLineCount").textContent = `${data.lines || 0} lines`;
      document.getElementById("logUpdatedAt").textContent =
        formatTime(data.updated_at || new Date().toISOString());
      document.getElementById("logFilePath").textContent = data.path || "";
      document.getElementById("logStreamState").textContent =
        data.status === "running"
          ? "实时刷新中"
          : data.status === "starting"
            ? "等待服务就绪"
            : "项目当前已停止";
      if (forceScroll || nearBottom) {
        requestAnimationFrame(() => {
          viewport.scrollTop = viewport.scrollHeight;
        });
      }
    } catch (error) {
      content.textContent = `读取日志失败：${error.message}`;
    } finally {
      requestBusy = false;
      if (refreshIcon) refreshIcon.classList.remove("spin");
    }
  }

  function open(project) {
    projectId = project.id;
    document.getElementById("logProjectTitle").textContent = project.name_zh
      ? `${project.name_zh} / ${project.name}`
      : project.name;
    content.textContent = "正在读取日志…";
    document.getElementById("logLineCount").textContent = "0 lines";
    document.getElementById("logFilePath").textContent = "";
    drawer.classList.remove("hidden");
    drawer.setAttribute("aria-hidden", "false");
    syncBodyLock();
    refreshIcons();
    void load({ forceScroll: true });
    window.clearInterval(pollTimer);
    pollTimer = window.setInterval(() => load(), 1800);
  }

  function close() {
    window.clearInterval(pollTimer);
    pollTimer = null;
    projectId = null;
    drawer.classList.add("hidden");
    drawer.setAttribute("aria-hidden", "true");
    syncBodyLock();
  }

  async function clear() {
    if (!projectId) return;
    if (!window.confirm("确定清空当前项目的全部运行日志吗？")) return;
    try {
      await api(`/api/projects/${projectId}/logs`, { method: "DELETE" });
      toast("项目日志已清空");
      await load({ forceScroll: true });
    } catch (error) {
      toast(error.message, "error");
    }
  }

  refreshButton.addEventListener("click", () => load({ forceScroll: true }));
  clearButton.addEventListener("click", clear);
  drawer.querySelectorAll("[data-close-drawer]").forEach(element => {
    element.addEventListener("click", close);
  });

  return {
    open,
    close,
    isOpen: () => !drawer.classList.contains("hidden"),
    currentProjectId: () => projectId
  };
}
