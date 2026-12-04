import { api } from "../api.js";
import {
  escapeHtml,
  refreshIcons,
  syncBodyLock
} from "../utils.js";
import { toast } from "./toast.js";

export function initForceStopDialog({ onStopped }) {
  const host = document.createElement("div");
  host.id = "forceStopModal";
  host.className = "fixed inset-0 z-[60] hidden";
  host.setAttribute("role", "dialog");
  host.setAttribute("aria-modal", "true");
  host.setAttribute("aria-labelledby", "forceStopTitle");
  document.body.appendChild(host);

  let projectId = null;
  let forceToken = null;
  let expectedPids = [];
  let requestSequence = 0;
  let executing = false;

  function close() {
    requestSequence += 1;
    projectId = null;
    forceToken = null;
    expectedPids = [];
    executing = false;
    host.classList.add("hidden");
    host.setAttribute("aria-hidden", "true");
    syncBodyLock();
  }

  function renderShell(project) {
    host.innerHTML = `
      <div class="absolute inset-0 bg-black/75 backdrop-blur-sm" data-close-force></div>
      <div class="absolute inset-x-0 bottom-0 max-h-[94vh] overflow-y-auto rounded-t-3xl border border-rose-500/20 bg-[#0c1119] shadow-2xl sm:inset-0 sm:m-auto sm:h-fit sm:max-h-[90vh] sm:max-w-2xl sm:rounded-3xl">
        <div class="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-slate-800 bg-[#0c1119]/95 px-5 py-4 backdrop-blur-xl sm:px-6">
          <div class="flex min-w-0 items-start gap-3">
            <span class="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-rose-400/20 bg-rose-400/[0.08] text-rose-300">
              <i data-lucide="shield-alert" class="h-5 w-5"></i>
            </span>
            <div class="min-w-0">
              <p class="font-mono text-[9px] uppercase tracking-[0.2em] text-rose-300/70">Force stop</p>
              <h3 id="forceStopTitle" class="mt-1 truncate text-lg font-bold text-slate-100">强制关闭端口占用</h3>
              <p class="mt-1 truncate text-xs text-slate-500">${escapeHtml(project.name_zh || project.name)} · 端口 ${project.port}</p>
            </div>
          </div>
          <button type="button" class="grid h-9 w-9 shrink-0 place-items-center rounded-lg text-slate-500 transition hover:bg-slate-800 hover:text-slate-200" data-close-force aria-label="关闭弹窗">
            <i data-lucide="x" class="h-5 w-5"></i>
          </button>
        </div>

        <div id="forceStopBody" class="space-y-4 p-5 sm:p-6">
          <div class="flex items-center gap-3 rounded-xl border border-slate-800 bg-slate-900/25 px-4 py-3.5 text-sm text-slate-400">
            <i data-lucide="loader-circle" class="h-4 w-4 spin text-slate-500"></i>
            正在检查端口监听进程和项目归属…
          </div>
        </div>

        <div class="flex items-center justify-end gap-2 border-t border-slate-800 px-5 py-4 sm:px-6">
          <button type="button" class="h-10 rounded-xl border border-slate-700/50 px-4 text-sm font-semibold text-slate-400 transition hover:border-slate-600 hover:text-slate-200" data-close-force>取消</button>
          <button id="confirmForceStop" type="button" class="hidden h-10 items-center gap-2 rounded-xl border border-rose-400/25 bg-rose-500/[0.12] px-4 text-sm font-bold text-rose-200 transition hover:bg-rose-500/[0.18] disabled:cursor-not-allowed disabled:opacity-45">
            <i data-lucide="shield-x" class="h-4 w-4"></i>
            <span id="confirmForceStopLabel">强制关闭</span>
          </button>
        </div>
      </div>
    `;
    host.querySelectorAll("[data-close-force]").forEach(element => {
      element.addEventListener("click", close);
    });
    document.getElementById("confirmForceStop")
      .addEventListener("click", executeForceStop);
    refreshIcons();
  }

  function ownerMarkup(owner) {
    return `
      <div class="rounded-xl border border-slate-800 bg-[#060a10] p-3.5">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="font-mono text-[10px] text-slate-400">PID ${owner.pid}</span>
            <span class="rounded border border-slate-700/60 bg-slate-800/40 px-1.5 py-0.5 font-mono text-[9px] text-slate-500">${escapeHtml(owner.name)}</span>
          </div>
          <span class="rounded-full border px-2 py-0.5 text-[9px] font-semibold ${
            owner.verified
              ? "border-mint/20 bg-mint/[0.06] text-mint"
              : "border-rose-400/20 bg-rose-400/[0.06] text-rose-300"
          }">
            ${owner.verified ? "归属已验证" : "归属未验证"}
          </span>
        </div>
        <p class="mt-2 break-all font-mono text-[10px] leading-5 text-slate-500">${escapeHtml(owner.cwd || "工作目录不可读取")}</p>
        <p class="mt-1 break-all font-mono text-[10px] leading-5 text-slate-600">${escapeHtml(owner.cmdline || "命令行不可读取")}</p>
        <p class="mt-2 text-[10px] ${owner.verified ? "text-slate-600" : "text-rose-300/80"}">${escapeHtml(owner.reason)}</p>
      </div>
    `;
  }

  function renderPreview(preview) {
    const body = document.getElementById("forceStopBody");
    const confirmButton = document.getElementById("confirmForceStop");
    expectedPids = Array.isArray(preview.tree_pids) ? preview.tree_pids : [];
    forceToken = preview.force_token || null;

    body.innerHTML = `
      <div class="grid grid-cols-2 gap-3">
        <div class="rounded-xl border border-slate-800 bg-slate-900/25 p-3.5">
          <p class="text-[10px] text-slate-600">目标端口</p>
          <p class="mt-1 font-mono text-xl font-semibold text-slate-200">${preview.port}</p>
        </div>
        <div class="rounded-xl border border-slate-800 bg-slate-900/25 p-3.5">
          <p class="text-[10px] text-slate-600">进程树</p>
          <p class="mt-1 font-mono text-xl font-semibold text-slate-200">${expectedPids.length} <span class="text-xs text-slate-600">procs</span></p>
        </div>
      </div>

      <div>
        <div class="mb-2 flex items-center justify-between gap-3">
          <p class="text-xs font-semibold text-slate-300">端口监听者</p>
          <span class="text-[10px] text-slate-600">确认将在 60 秒后失效</span>
        </div>
        <div class="space-y-2">
          ${preview.listeners.map(ownerMarkup).join("") || `
            <p class="rounded-xl border border-dashed border-slate-700/60 p-4 text-center text-xs text-slate-500">未能识别监听进程</p>
          `}
        </div>
      </div>

      <div class="rounded-xl border border-amber-400/15 bg-amber-400/[0.05] px-4 py-3 text-xs leading-5 text-amber-200/80">
        ${escapeHtml(preview.warning)}
      </div>

      ${!preview.can_force ? `
        <div class="rounded-xl border border-rose-400/20 bg-rose-400/[0.06] px-4 py-3 text-xs leading-5 text-rose-200">
          <span class="font-semibold">已拒绝强制关闭：</span>
          ${escapeHtml(preview.reason)}
        </div>
      ` : ""}
    `;

    confirmButton.classList.toggle("hidden", !preview.can_force);
    confirmButton.classList.toggle("inline-flex", preview.can_force);
    confirmButton.disabled = !preview.can_force || !forceToken;
    refreshIcons();
  }

  function renderError(message) {
    const body = document.getElementById("forceStopBody");
    if (!body) return;
    body.innerHTML = `
      <div class="rounded-xl border border-rose-400/20 bg-rose-400/[0.06] px-4 py-4 text-sm leading-6 text-rose-200">
        <p class="font-semibold">无法预览端口占用</p>
        <p class="mt-1 text-xs text-rose-200/75">${escapeHtml(message)}</p>
      </div>
    `;
    const confirmButton = document.getElementById("confirmForceStop");
    if (confirmButton) confirmButton.classList.add("hidden");
  }

  async function preview(project) {
    const sequence = requestSequence;
    try {
      const data = await api(
        `/api/projects/${project.id}/force-stop/preview`,
        { method: "POST" }
      );
      if (sequence !== requestSequence || projectId !== project.id) return;
      renderPreview(data);
    } catch (error) {
      if (sequence !== requestSequence || projectId !== project.id) return;
      renderError(error.message);
    }
  }

  async function executeForceStop() {
    if (!projectId || !forceToken || executing || !expectedPids.length) return;
    const currentProjectId = projectId;
    const button = document.getElementById("confirmForceStop");
    const label = document.getElementById("confirmForceStopLabel");
    executing = true;
    button.disabled = true;
    label.textContent = "正在强制关闭…";

    try {
      const result = await api(`/api/projects/${currentProjectId}/force-stop`, {
        method: "POST",
        body: JSON.stringify({
          force_token: forceToken,
          expected_pids: expectedPids
        })
      });
      if (result.warning) {
        toast(result.warning, "error");
      } else {
        toast(`端口 ${result.port} 已释放，监听进程树已关闭`);
      }
      close();
      await onStopped();
    } catch (error) {
      toast(error.message, "error");
      executing = false;
      button.disabled = false;
      label.textContent = "强制关闭";
    }
  }

  function open(project) {
    projectId = project.id;
    forceToken = null;
    expectedPids = [];
    executing = false;
    requestSequence += 1;
    renderShell(project);
    host.classList.remove("hidden");
    host.setAttribute("aria-hidden", "false");
    syncBodyLock();
    void preview(project);
  }

  return {
    open,
    close,
    isOpen: () => !host.classList.contains("hidden"),
    currentProjectId: () => projectId
  };
}
