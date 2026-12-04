import { api } from "../api.js";
import { refreshIcons, syncBodyLock } from "../utils.js";
import { toast } from "./toast.js";

const MODAL_MARKUP = `
  <div class="absolute inset-0 bg-black/70 backdrop-blur-sm" data-close-modal></div>
  <div class="absolute inset-x-0 bottom-0 max-h-[94vh] overflow-y-auto rounded-t-3xl border border-slate-700/40 bg-[#0c121d] shadow-2xl sm:inset-0 sm:m-auto sm:h-fit sm:max-h-[90vh] sm:max-w-3xl sm:rounded-3xl">
    <div class="sticky top-0 z-10 flex items-center justify-between border-b border-slate-800/80 bg-[#0c121d]/95 px-5 py-4 backdrop-blur-xl sm:px-6">
      <div>
        <p class="font-mono text-[9px] uppercase tracking-[0.2em] text-mint/60">Project Config</p>
        <h3 id="projectModalTitle" class="mt-1 text-lg font-bold text-slate-100">添加本地项目</h3>
      </div>
      <button type="button" class="grid h-9 w-9 place-items-center rounded-lg text-slate-500 transition hover:bg-slate-800 hover:text-slate-200" data-close-modal aria-label="关闭弹窗">
        <i data-lucide="x" class="h-5 w-5"></i>
      </button>
    </div>

    <form id="projectForm" class="space-y-4 p-5 sm:p-6">
      <input id="projectId" name="id" type="hidden">
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <label>
          <span class="field-label">项目名称 <span class="text-rose-400">*</span></span>
          <input class="form-field" name="name" required maxlength="100" placeholder="SparkDesk" autocomplete="off">
        </label>
        <label>
          <span class="field-label">中文名称</span>
          <input class="form-field" name="name_zh" maxlength="100" placeholder="灵感库" autocomplete="off">
        </label>
      </div>
      <label class="block">
        <span class="field-label">一句话描述</span>
        <input class="form-field" name="description" maxlength="600" placeholder="用一句话说明这个项目做什么" autocomplete="off">
      </label>
      <label class="block">
        <span class="field-label">项目绝对路径 <span class="text-rose-400">*</span></span>
        <input class="form-field font-mono text-xs" name="work_dir" required placeholder="例如 /Users/me/projects/app 或 D:\\projects\\app" autocomplete="off" spellcheck="false">
        <span class="mt-1.5 block text-[10px] leading-4 text-slate-600">启动命令会在此目录下执行。</span>
      </label>
      <label class="block">
        <span class="field-label">启动命令 <span class="text-rose-400">*</span></span>
        <input class="form-field font-mono text-xs" name="start_cmd" required placeholder="例如 venv/bin/python main.py 或 .\\venv\\Scripts\\python.exe app.py" autocomplete="off" spellcheck="false">
        <span class="mt-1.5 block text-[10px] leading-4 text-slate-600">可直接使用虚拟环境内的 Python，也可执行 Flask / FastAPI / Streamlit 等命令。</span>
      </label>
      <div class="grid grid-cols-1 gap-4 sm:grid-cols-[145px_1fr]">
        <label>
          <span class="field-label">端口 <span class="text-rose-400">*</span></span>
          <input id="portInput" class="form-field font-mono" name="port" type="number" min="1" max="65535" required value="8000">
        </label>
        <label>
          <span class="field-label">访问地址</span>
          <input id="urlInput" class="form-field font-mono text-xs" name="url" type="url" maxlength="4096" placeholder="http://127.0.0.1:8000" autocomplete="off" spellcheck="false">
          <span class="mt-1.5 block text-[10px] leading-4 text-slate-600">修改端口时会自动生成，也可以手动覆盖。</span>
        </label>
      </div>
      <label class="block">
        <span class="field-label">GitHub 地址</span>
        <input class="form-field font-mono text-xs" name="github_url" type="url" maxlength="4096" placeholder="https://github.com/user/repo" autocomplete="off" spellcheck="false">
      </label>
      <div class="flex items-center justify-between gap-4 rounded-xl border border-slate-700/35 bg-slate-900/25 px-4 py-3.5">
        <div>
          <p class="text-sm font-semibold text-slate-200">随控制台自动启动</p>
          <p class="mt-1 text-[11px] leading-5 text-slate-500">下次运行 hub_manager.py 时，若项目未运行会自动拉起。</p>
        </div>
        <label class="relative inline-flex shrink-0 cursor-pointer items-center">
          <input id="autoStartInput" name="auto_start" type="checkbox" class="toggle-input sr-only">
          <span class="toggle-track"></span>
        </label>
      </div>
      <div class="flex items-center justify-end gap-2 border-t border-slate-800/70 pt-4">
        <button type="button" class="h-10 rounded-xl border border-slate-700/45 px-4 text-sm font-semibold text-slate-400 transition hover:border-slate-600 hover:text-slate-200" data-close-modal>取消</button>
        <button id="submitProjectButton" type="submit" class="inline-flex h-10 items-center gap-2 rounded-xl bg-mint px-5 text-sm font-bold text-[#06110c] transition hover:bg-[#7bfac6] disabled:cursor-not-allowed disabled:opacity-50">
          <i data-lucide="save" class="h-4 w-4"></i>
          <span id="submitProjectText">保存项目</span>
        </button>
      </div>
    </form>
  </div>
`;

export function initProjectForm({ onSaved }) {
  const modal = document.getElementById("projectModal");
  modal.innerHTML = MODAL_MARKUP;

  const form = document.getElementById("projectForm");
  const portInput = document.getElementById("portInput");
  const urlInput = document.getElementById("urlInput");
  const autoStartInput = document.getElementById("autoStartInput");
  const submitButton = document.getElementById("submitProjectButton");
  const submitText = document.getElementById("submitProjectText");

  let editingId = null;
  let urlDirty = false;

  function setDefaultUrl() {
    const port = portInput.value || "8000";
    urlInput.value = `http://127.0.0.1:${port}`;
  }

  function open(project = null) {
    editingId = project ? project.id : null;
    const defaultUrl = project ? `http://127.0.0.1:${project.port}` : "";
    urlDirty = project
      ? String(project.url || "").replace(/\/+$/, "") !== defaultUrl
      : false;

    form.reset();
    document.getElementById("projectModalTitle").textContent = project
      ? "编辑项目配置"
      : "添加本地项目";
    submitText.textContent = project ? "保存修改" : "保存项目";

    if (project) {
      document.getElementById("projectId").value = project.id;
      form.elements.name.value = project.name || "";
      form.elements.name_zh.value = project.name_zh || "";
      form.elements.description.value = project.description || "";
      form.elements.work_dir.value = project.work_dir || "";
      form.elements.start_cmd.value = project.start_cmd || "";
      portInput.value = project.port || 8000;
      urlInput.value = project.url || `http://127.0.0.1:${project.port}`;
      form.elements.github_url.value = project.github_url || "";
      autoStartInput.checked = Boolean(project.auto_start);
    } else {
      document.getElementById("projectId").value = "";
      portInput.value = 8000;
      urlInput.value = "http://127.0.0.1:8000";
      autoStartInput.checked = false;
    }

    modal.classList.remove("hidden");
    modal.setAttribute("aria-hidden", "false");
    syncBodyLock();
    refreshIcons();
    window.setTimeout(() => form.elements.name.focus(), 40);
  }

  function close() {
    modal.classList.add("hidden");
    modal.setAttribute("aria-hidden", "true");
    syncBodyLock();
  }

  async function submit(event) {
    event.preventDefault();
    if (!form.reportValidity()) return;

    const formData = new FormData(form);
    const port = Number(formData.get("port"));
    if (!Number.isInteger(port) || port < 1 || port > 65535) {
      toast("端口必须是 1 到 65535 之间的整数", "error");
      return;
    }

    const payload = {
      name: String(formData.get("name") || "").trim(),
      name_zh: String(formData.get("name_zh") || "").trim(),
      description: String(formData.get("description") || "").trim(),
      work_dir: String(formData.get("work_dir") || "").trim(),
      start_cmd: String(formData.get("start_cmd") || "").trim(),
      port,
      url: String(formData.get("url") || "").trim() || `http://127.0.0.1:${port}`,
      github_url: String(formData.get("github_url") || "").trim(),
      auto_start: autoStartInput.checked
    };

    const originalText = submitText.textContent;
    submitButton.disabled = true;
    submitText.textContent = editingId ? "保存中…" : "创建中…";

    try {
      if (editingId) {
        await api(`/api/projects/${editingId}`, {
          method: "PUT",
          body: JSON.stringify(payload)
        });
        toast("项目配置已更新");
      } else {
        await api("/api/projects", {
          method: "POST",
          body: JSON.stringify(payload)
        });
        toast("项目已添加");
      }
      close();
      await onSaved();
    } catch (error) {
      toast(error.message, "error");
    } finally {
      submitButton.disabled = false;
      submitText.textContent = originalText;
    }
  }

  portInput.addEventListener("input", () => {
    if (!urlDirty) setDefaultUrl();
  });
  urlInput.addEventListener("input", () => {
    urlDirty = true;
  });
  form.addEventListener("submit", submit);
  modal.querySelectorAll("[data-close-modal]").forEach(element => {
    element.addEventListener("click", close);
  });

  return {
    open,
    close,
    isOpen: () => !modal.classList.contains("hidden")
  };
}
