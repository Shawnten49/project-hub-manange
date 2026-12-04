import { api } from "./api.js";
import { state } from "./store.js";
import { refreshIcons, safeHttpUrl } from "./utils.js";
import { initLogDrawer } from "./views/log-drawer.js";
import { renderSummary } from "./views/overview.js";
import {
  ICONS,
  renderProjectsGrid,
  updateProjectCard
} from "./views/project-card.js?v=20261202-force-stop";
import { initForceStopDialog } from "./views/force-stop-dialog.js";
import { initProjectForm } from "./views/project-form.js";
import { toast } from "./views/toast.js";

const grid = document.getElementById("projectsGrid");
const form = initProjectForm({ onSaved: refreshProjects });
const logDrawer = initLogDrawer();
const forceStopDialog = initForceStopDialog({ onStopped: refreshProjects });
const POLL_DELAY_MS = 3000;
let pollTimer = null;
let refreshPromise = null;

function getProjectStructureSignature(projects) {
  return JSON.stringify(projects.map(project => [
    project.id,
    project.name,
    project.name_zh,
    project.description,
    project.work_dir,
    project.start_cmd,
    project.port,
    project.url,
    project.github_url,
    project.auto_start,
    project.created_at
  ]));
}

function renderProjectCollection() {
  renderSummary(state.summary);
  renderProjectsGrid(grid, state.projects, state.search, state.actionInFlight);
  state.projectStructureSignature = getProjectStructureSignature(state.projects);
  state.hasRenderedProjects = true;
}

function updateVisibleProjectCards(previousProjects) {
  const previousById = new Map(previousProjects.map(project => [project.id, project]));
  state.projects.forEach(project => {
    const card = grid.querySelector(`[data-project-id="${project.id}"]`);
    if (!card) return;
    updateProjectCard(
      card,
      project,
      previousById.get(project.id) || null,
      state.actionInFlight.has(project.id)
    );
  });
}

function updateProjectCardById(projectId) {
  const project = state.projects.find(item => item.id === projectId);
  const card = grid.querySelector(`[data-project-id="${projectId}"]`);
  if (!project || !card) return;
  updateProjectCard(
    card,
    project,
    project,
    state.actionInFlight.has(projectId)
  );
}

async function performRefresh({ silent = false } = {}) {
  const refreshIcon = document.querySelector("#refreshButton svg, #refreshButton i");
  if (!silent && refreshIcon) refreshIcon.classList.add("spin");

  try {
    const data = await api("/api/projects");
    const previousProjects = state.projects;
    const nextProjects = Array.isArray(data.projects) ? data.projects : [];
    const nextStructureSignature = getProjectStructureSignature(nextProjects);
    const structureChanged = !state.hasRenderedProjects
      || nextStructureSignature !== state.projectStructureSignature;

    state.projects = nextProjects;
    state.summary = data.summary || {
      total: state.projects.length,
      running: state.projects.filter(project => project.status === "running").length,
      starting: state.projects.filter(project => project.status === "starting").length,
      stopped: state.projects.filter(project => project.status === "stopped").length
    };
    document.getElementById("loadError").classList.add("hidden");
    document.getElementById("hubConnection").classList.remove("hidden");
    const connectionDot = document.querySelector("#hubConnection .status-dot");
    connectionDot.classList.remove("bg-rose-400", "text-rose-400");
    connectionDot.classList.add("is-live");
    document.getElementById("connectionText").textContent = "控制台在线";
    if (structureChanged) {
      renderProjectCollection();
    } else {
      renderSummary(state.summary);
      updateVisibleProjectCards(previousProjects);
    }

    if (
      logDrawer.currentProjectId()
      && !state.projects.some(project => project.id === logDrawer.currentProjectId())
    ) {
      logDrawer.close();
    }
    if (
      forceStopDialog.currentProjectId()
      && !state.projects.some(
        project => project.id === forceStopDialog.currentProjectId()
      )
    ) {
      forceStopDialog.close();
    }
  } catch (error) {
    document.getElementById("loadError").textContent = `无法获取项目状态：${error.message}`;
    document.getElementById("loadError").classList.remove("hidden");
    document.getElementById("hubConnection").classList.remove("hidden");
    const connectionDot = document.querySelector("#hubConnection .status-dot");
    connectionDot.classList.remove("is-live");
    connectionDot.classList.add("bg-rose-400", "text-rose-400");
    document.getElementById("connectionText").textContent = "控制台离线";
    if (!silent || !state.initialized) {
      toast(`无法连接控制台：${error.message}`, "error");
    }
  } finally {
    state.initialized = true;
    if (refreshIcon) refreshIcon.classList.remove("spin");
  }
}

function refreshProjects(options = {}) {
  if (refreshPromise) return refreshPromise;
  state.refreshing = true;
  refreshPromise = performRefresh(options).finally(() => {
    state.refreshing = false;
    refreshPromise = null;
  });
  return refreshPromise;
}

async function startProject(project) {
  state.actionInFlight.add(project.id);
  updateProjectCardById(project.id);
  try {
    const result = await api(`/api/projects/${project.id}/start`, { method: "POST" });
    if (result.status === "running") {
      toast(`${result.name} 已启动，端口 ${result.port} 正在监听`);
    } else {
      toast(`${result.name} 进程已创建，正在等待服务就绪`, "info");
    }
  } catch (error) {
    toast(error.message, "error");
  } finally {
    await refreshProjects();
    state.actionInFlight.delete(project.id);
    updateProjectCardById(project.id);
  }
}

async function stopProject(project) {
  state.actionInFlight.add(project.id);
  updateProjectCardById(project.id);
  try {
    const result = await api(`/api/projects/${project.id}/stop`, { method: "POST" });
    if (result.port_occupied) {
      toast(`${result.name} 的进程树已停止，但端口 ${result.port} 仍被其他程序占用`, "error");
    } else {
      toast(`${result.name} 已停止，进程树与端口已释放`);
    }
  } catch (error) {
    toast(error.message, "error");
  } finally {
    await refreshProjects();
    state.actionInFlight.delete(project.id);
    updateProjectCardById(project.id);
  }
}

async function deleteProject(project) {
  const name = project.name_zh || project.name;
  if (!window.confirm(`确定删除“${name}”吗？\n\n如果项目正在运行，会先停止整个进程树。项目日志也会一并删除。`)) {
    return;
  }

  state.actionInFlight.add(project.id);
  updateProjectCardById(project.id);
  try {
    await api(`/api/projects/${project.id}`, { method: "DELETE" });
    if (logDrawer.currentProjectId() === project.id) logDrawer.close();
    toast(`“${name}”已删除`);
    await refreshProjects();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    state.actionInFlight.delete(project.id);
    updateProjectCardById(project.id);
  }
}

async function stopAllProjects() {
  if (!window.confirm("确定停止所有正在运行和正在启动的项目吗？\n\n这会终止所有受控进程树。")) {
    return;
  }

  const button = document.getElementById("stopAllButton");
  const original = button.innerHTML;
  button.disabled = true;
  button.innerHTML = `${ICONS.loader}<span>正在停止…</span>`;
  refreshIcons();

  try {
    const result = await api("/api/projects/stop-all", { method: "POST" });
    if (result.failed && result.failed.length) {
      const details = result.failed.map(item => `#${item.id}: ${item.error}`).join("\n");
      toast(`部分项目停止失败：\n${details}`, "error");
    } else {
      toast("所有受控项目均已停止");
    }
    await refreshProjects();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.innerHTML = original;
    refreshIcons();
    renderSummary(state.summary);
  }
}

grid.addEventListener("click", event => {
  const emptyAdd = event.target.closest("[data-empty-add]");
  if (emptyAdd) {
    form.open();
    return;
  }

  const button = event.target.closest("[data-action]");
  if (!button || button.disabled) return;
  const project = state.projects.find(item => item.id === Number(button.dataset.id));
  if (!project) return;

  if (button.dataset.action === "start") startProject(project);
  if (button.dataset.action === "stop") stopProject(project);
  if (button.dataset.action === "force-stop") forceStopDialog.open(project);
  if (button.dataset.action === "open") {
    const url = safeHttpUrl(button.dataset.url);
    if (url) window.open(url, "_blank", "noopener,noreferrer");
  }
  if (button.dataset.action === "logs") logDrawer.open(project);
  if (button.dataset.action === "edit") form.open(project);
  if (button.dataset.action === "delete") deleteProject(project);
});

document.getElementById("addProjectButton").addEventListener("click", () => form.open());
document.getElementById("refreshButton").addEventListener("click", async () => {
  await refreshProjects();
  scheduleNextPoll();
});
document.getElementById("stopAllButton").addEventListener("click", stopAllProjects);
document.getElementById("searchInput").addEventListener("input", event => {
  state.search = event.target.value;
  renderProjectsGrid(grid, state.projects, state.search, state.actionInFlight);
});

document.addEventListener("keydown", event => {
  if (event.key !== "Escape") return;
  if (form.isOpen()) {
    form.close();
  } else if (forceStopDialog.isOpen()) {
    forceStopDialog.close();
  } else if (logDrawer.isOpen()) {
    logDrawer.close();
  }
});

document.addEventListener("visibilitychange", () => {
  window.clearTimeout(pollTimer);
  pollTimer = null;
  if (!document.hidden) {
    void refreshProjects({ silent: true }).finally(() => scheduleNextPoll());
  }
});

function scheduleNextPoll(delay = POLL_DELAY_MS) {
  window.clearTimeout(pollTimer);
  pollTimer = null;
  if (document.hidden) return;
  pollTimer = window.setTimeout(async () => {
    pollTimer = null;
    try {
      await refreshProjects({ silent: true });
    } finally {
      scheduleNextPoll();
    }
  }, delay);
}

refreshIcons();
void refreshProjects().finally(() => scheduleNextPoll());
