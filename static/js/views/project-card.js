import {
  escapeHtml,
  formatUptime,
  projectInitial,
  refreshIcons,
  safeHttpUrl
} from "../utils.js";

export const ICONS = {
  play: '<i data-lucide="play" class="h-3.5 w-3.5"></i>',
  stop: '<i data-lucide="square" class="h-3.5 w-3.5"></i>',
  external: '<i data-lucide="arrow-up-right" class="h-3.5 w-3.5"></i>',
  logs: '<i data-lucide="terminal" class="h-3.5 w-3.5"></i>',
  edit: '<i data-lucide="pencil" class="h-3.5 w-3.5"></i>',
  trash: '<i data-lucide="trash-2" class="h-3.5 w-3.5"></i>',
  github: '<i data-lucide="github" class="h-3.5 w-3.5"></i>',
  folder: '<i data-lucide="folder" class="h-3.5 w-3.5"></i>',
  force: '<i data-lucide="shield-x" class="h-3.5 w-3.5"></i>',
  loader: '<i data-lucide="loader-circle" class="h-3.5 w-3.5 spin"></i>'
};

const STATUS = {
  running: {
    label: "运行中",
    cardClass: "is-running",
    pillClass: "status-running border-mint/20 bg-mint/[0.07] text-mint",
    dotClass: "text-mint"
  },
  starting: {
    label: "启动中",
    cardClass: "is-starting",
    pillClass: "status-starting border-amber-400/20 bg-amber-400/[0.07] text-amber-300",
    dotClass: "text-amber-300"
  },
  stopped: {
    label: "已停止",
    cardClass: "is-stopped",
    pillClass: "border-slate-600/25 bg-slate-700/[0.09] text-slate-500",
    dotClass: "text-slate-500"
  }
};

const STATUS_CARD_CLASSES = ["is-running", "is-starting", "is-stopped"];
const STATUS_BADGE_CLASSES = [
  "status-running",
  "status-starting",
  "border-mint/20",
  "bg-mint/[0.07]",
  "text-mint",
  "border-amber-400/20",
  "bg-amber-400/[0.07]",
  "text-amber-300",
  "border-slate-600/25",
  "bg-slate-700/[0.09]",
  "text-slate-500"
];
const STATUS_DOT_CLASSES = ["text-mint", "text-amber-300", "text-slate-500"];
const OPEN_ACTIVE_CLASSES = [
  "border",
  "border-cyan/25",
  "bg-cyan/[0.08]",
  "text-cyan",
  "shadow-[0_0_22px_rgba(85,200,255,0.06)]",
  "hover:border-cyan/40",
  "hover:bg-cyan/[0.13]"
];
const OPEN_DISABLED_CLASSES = [
  "border",
  "border-slate-800",
  "bg-slate-900/20",
  "text-slate-600"
];

const PORT_STATES = {
  conflict: {
    label: "端口冲突",
    classes: ["border-rose-400/20", "bg-rose-400/[0.06]", "text-rose-300/80"]
  },
  listening: {
    label: "端口监听",
    classes: ["border-mint/15", "bg-mint/[0.04]", "text-mint/70"]
  },
  idle: {
    label: "端口空闲",
    classes: ["border-slate-800", "bg-slate-900/20", "text-slate-600"]
  }
};
const PORT_STATE_CLASSES = Object.values(PORT_STATES).flatMap((state) => state.classes);

function getPortState(project) {
  if (project.port_occupied && !project.pid_alive) return PORT_STATES.conflict;
  if (project.port_listening) return PORT_STATES.listening;
  return PORT_STATES.idle;
}

function getUptimeText(project) {
  if (project.status === "running" && project.uptime_seconds !== null) {
    return `已运行 ${formatUptime(project.uptime_seconds)}`;
  }
  if (project.status === "starting") return "等待端口开始监听";
  return "当前无运行进程";
}

function setText(element, value) {
  if (element && element.textContent !== value) {
    element.textContent = value;
  }
}

function replaceClasses(element, allClasses, nextClasses) {
  if (!element) return;
  element.classList.remove(...allClasses);
  element.classList.add(...nextClasses);
}

function emptyState(title, description, showAddButton) {
  return `
    <div class="col-span-full flex min-h-[310px] flex-col items-center justify-center rounded-3xl border border-dashed border-slate-700/45 bg-[#0b1019]/35 px-6 py-12 text-center">
      <div class="grid h-14 w-14 place-items-center rounded-2xl border border-slate-700/45 bg-slate-800/20 text-slate-500">
        <i data-lucide="${showAddButton ? "folder-plus" : "search-x"}" class="h-6 w-6"></i>
      </div>
      <h3 class="mt-4 text-base font-bold text-slate-300">${escapeHtml(title)}</h3>
      <p class="mt-2 max-w-md text-sm leading-6 text-slate-600">${escapeHtml(description)}</p>
      ${showAddButton ? `
        <button type="button" class="mt-5 inline-flex h-9 items-center gap-2 rounded-xl border border-mint/20 bg-mint/[0.07] px-4 text-xs font-semibold text-mint transition hover:bg-mint/[0.11]" data-empty-add>
          <i data-lucide="plus" class="h-3.5 w-3.5"></i>
          添加第一个项目
        </button>
      ` : ""}
    </div>
  `;
}

export function renderProjectCard(project, busy = false) {
  const meta = STATUS[project.status] || STATUS.stopped;
  const isRunning = project.status === "running";
  const startActive = !project.pid_alive;
  const stopActive = project.pid_alive;
  const startBusy = busy && startActive;
  const stopBusy = busy && stopActive;
  const projectUrl = safeHttpUrl(project.url);
  const githubUrl = safeHttpUrl(project.github_url);
  const displayName = project.name_zh
    ? `${escapeHtml(project.name_zh)} <span class="text-slate-500/80">/ ${escapeHtml(project.name)}</span>`
    : escapeHtml(project.name);
  const description = project.description || "暂无项目描述";
  const uptime = getUptimeText(project);
  const portState = getPortState(project);
  const openEnabled = isRunning && Boolean(projectUrl);
  const forceStopActive = (
    project.status === "stopped"
    && project.port_occupied
    && !project.pid_alive
  );

  return `
    <article class="project-card glass-panel rounded-2xl ${meta.cardClass}" data-project-id="${project.id}" data-runtime-status="${project.status}" data-action-busy="${busy}">
      <div class="flex h-full flex-col p-4 sm:p-5">
        <div class="flex items-start justify-between gap-3">
          <div class="flex min-w-0 items-center gap-3">
            <div class="grid h-11 w-11 shrink-0 place-items-center rounded-xl border border-slate-600/25 bg-slate-800/30 text-base font-black text-slate-300">
              ${escapeHtml(projectInitial(project))}
            </div>
            <div class="min-w-0">
              <h3 class="truncate text-[15px] font-bold tracking-[-0.01em] text-slate-100" title="${escapeHtml(project.name_zh || project.name)}">${displayName}</h3>
              <p class="mt-1 flex items-center gap-1.5 text-[10px] text-slate-600">
                <span>#${project.id}</span>
                <span class="h-0.5 w-0.5 rounded-full bg-slate-700"></span>
                <span class="project-uptime" data-project-uptime>${escapeHtml(uptime)}</span>
              </p>
            </div>
          </div>
          <span class="status-badge inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-1 text-[10px] font-semibold ${meta.pillClass}" data-status-badge aria-live="polite">
            <span class="status-dot h-[6px] w-[6px] ${meta.dotClass}" data-status-dot></span>
            <span data-status-label>${meta.label}</span>
          </span>
        </div>

        <p class="mt-4 line-clamp-2 min-h-[40px] text-[12.5px] leading-5 text-slate-500" title="${escapeHtml(description)}">${escapeHtml(description)}</p>

        <div class="mt-4 space-y-2 rounded-xl border border-slate-800/75 bg-[#05090f]/65 p-3">
          <div class="flex min-w-0 items-center gap-2 font-mono text-[10px] text-slate-500">
            <span class="shrink-0 text-slate-600">${ICONS.folder}</span>
            <span class="truncate" title="${escapeHtml(project.work_dir)}">${escapeHtml(project.work_dir)}</span>
          </div>
          <div class="flex flex-wrap items-center gap-1.5 font-mono text-[9.5px]">
            <span class="rounded border border-slate-700/55 bg-slate-800/30 px-1.5 py-1 text-slate-500">:${project.port}</span>
            <span class="rounded border border-slate-700/55 bg-slate-800/30 px-1.5 py-1 text-slate-500" data-project-pid>PID ${project.pid ?? "—"}</span>
            <span class="project-port-state rounded border px-1.5 py-1 ${portState.classes.join(" ")}" data-port-state>
              ${portState.label}
            </span>
          </div>
        </div>

        <div class="mt-auto flex flex-wrap items-center gap-2 pt-4">
          <button type="button" data-action="start" data-id="${project.id}" class="action-button project-action-button btn-start bg-mint text-[#06110c] hover:bg-[#7bfac6] ${startActive ? "" : "hidden"}" ${startBusy ? "disabled" : ""} aria-busy="${startBusy}">
            <span class="action-spinner ${startBusy ? "" : "hidden"}" aria-hidden="true"></span>
            <span class="btn-glyph ${startBusy ? "hidden" : ""}">${ICONS.play}</span>
            <span class="btn-label">${startBusy ? "正在启动" : "启动"}</span>
          </button>
          <button type="button" data-action="stop" data-id="${project.id}" class="action-button project-action-button btn-stop border border-rose-400/20 bg-rose-400/[0.06] text-rose-300 hover:border-rose-400/35 hover:bg-rose-400/10 ${stopActive ? "" : "hidden"}" ${stopBusy ? "disabled" : ""} aria-busy="${stopBusy}">
            <span class="action-spinner ${stopBusy ? "" : "hidden"}" aria-hidden="true"></span>
            <span class="btn-glyph ${stopBusy ? "hidden" : ""}">${ICONS.stop}</span>
            <span class="btn-label">${stopBusy ? "正在停止" : "停止"}</span>
          </button>
          <button type="button" data-action="force-stop" data-id="${project.id}" class="action-button project-force-button btn-force-stop border border-rose-400/25 bg-rose-500/[0.1] text-rose-200 hover:border-rose-400/40 hover:bg-rose-500/[0.16] ${forceStopActive ? "" : "hidden"}" ${busy ? "disabled" : ""}>
            ${ICONS.force}
            强制关闭
          </button>
          <button type="button" data-action="open" data-id="${project.id}" data-url="${escapeHtml(projectUrl)}" class="action-button project-open-button ${openEnabled ? OPEN_ACTIVE_CLASSES.join(" ") : OPEN_DISABLED_CLASSES.join(" ")}" ${openEnabled ? "" : "disabled"}>
            ${ICONS.external}
            打开网页
          </button>
          <button type="button" data-action="logs" data-id="${project.id}" class="action-button btn-logs border border-slate-700/45 bg-slate-800/20 text-slate-400 hover:border-slate-600 hover:text-slate-200" ${busy ? "disabled" : ""}>
            ${ICONS.logs}
            查看日志
          </button>
          <div class="ml-auto flex items-center gap-0.5">
            ${githubUrl ? `
              <a href="${escapeHtml(githubUrl)}" target="_blank" rel="noopener noreferrer" class="grid h-8 w-8 place-items-center rounded-lg text-slate-600 transition hover:bg-slate-800 hover:text-slate-300" title="打开 GitHub 仓库" aria-label="打开 GitHub 仓库">
                ${ICONS.github}
              </a>
            ` : ""}
            <button type="button" data-action="edit" data-id="${project.id}" class="btn-edit grid h-8 w-8 place-items-center rounded-lg text-slate-600 transition hover:bg-slate-800 hover:text-slate-300" title="编辑项目" aria-label="编辑项目" ${busy ? "disabled" : ""}>
              ${ICONS.edit}
            </button>
            <button type="button" data-action="delete" data-id="${project.id}" class="btn-delete grid h-8 w-8 place-items-center rounded-lg text-slate-600 transition hover:bg-rose-500/10 hover:text-rose-300" title="删除项目" aria-label="删除项目" ${busy ? "disabled" : ""}>
              ${ICONS.trash}
            </button>
          </div>
        </div>
      </div>
    </article>
  `;
}

function updateActionButton(button, { active, busy, label, busyLabel }) {
  if (!button) return;
  button.classList.toggle("hidden", !active);
  button.disabled = busy;
  button.setAttribute("aria-busy", String(busy));

  const spinner = button.querySelector(".action-spinner");
  const glyph = button.querySelector(".btn-glyph");
  const labelElement = button.querySelector(".btn-label");
  spinner?.classList.toggle("hidden", !busy);
  glyph?.classList.toggle("hidden", busy);
  setText(labelElement, busy ? busyLabel : label);
}

export function updateProjectCard(card, project, previousProject = null, busy = false) {
  if (!card) return;

  const meta = STATUS[project.status] || STATUS.stopped;
  const previousStatus = previousProject?.status ?? card.dataset.runtimeStatus;
  if (previousStatus !== project.status) {
    card.classList.remove(...STATUS_CARD_CLASSES);
    card.classList.add(meta.cardClass);

    const badge = card.querySelector("[data-status-badge]");
    const dot = card.querySelector("[data-status-dot]");
    const label = card.querySelector("[data-status-label]");
    replaceClasses(badge, STATUS_BADGE_CLASSES, meta.pillClass.split(/\s+/));
    replaceClasses(dot, STATUS_DOT_CLASSES, meta.dotClass.split(/\s+/));
    setText(label, meta.label);
    badge?.setAttribute("aria-label", `项目状态：${meta.label}`);
    card.dataset.runtimeStatus = project.status;
  }

  setText(card.querySelector("[data-project-uptime]"), getUptimeText(project));
  setText(card.querySelector("[data-project-pid]"), `PID ${project.pid ?? "—"}`);

  const portState = getPortState(project);
  const previousPortState = previousProject ? getPortState(previousProject) : null;
  const portStateChanged = !previousProject
    || previousPortState.label !== portState.label
    || previousProject.port_listening !== project.port_listening
    || previousProject.port_occupied !== project.port_occupied
    || previousProject.port !== project.port;
  if (portStateChanged) {
    const portElement = card.querySelector("[data-port-state]");
    replaceClasses(portElement, PORT_STATE_CLASSES, portState.classes);
    setText(portElement, portState.label);
    if (portElement) portElement.dataset.portState = portState.label;
  }

  const previousBusy = card.dataset.actionBusy === "true";
  const actionStateChanged = !previousProject
    || previousProject.pid_alive !== project.pid_alive
    || previousProject.port_occupied !== project.port_occupied
    || previousBusy !== busy;
  if (actionStateChanged) {
    const startActive = !project.pid_alive;
    const stopActive = project.pid_alive;
    updateActionButton(card.querySelector(".btn-start"), {
      active: startActive,
      busy: busy && startActive,
      label: "启动",
      busyLabel: "正在启动"
    });
    updateActionButton(card.querySelector(".btn-stop"), {
      active: stopActive,
      busy: busy && stopActive,
      label: "停止",
      busyLabel: "正在停止"
    });
    const forceButton = card.querySelector(".btn-force-stop");
    if (forceButton) {
      forceButton.classList.toggle(
        "hidden",
        !(
          project.status === "stopped"
          && project.port_occupied
          && !project.pid_alive
        )
      );
      forceButton.disabled = busy;
    }
    const logsButton = card.querySelector(".btn-logs");
    const editButton = card.querySelector(".btn-edit");
    const deleteButton = card.querySelector(".btn-delete");
    if (logsButton) logsButton.disabled = busy;
    if (editButton) editButton.disabled = busy;
    if (deleteButton) deleteButton.disabled = busy;
    card.dataset.actionBusy = String(busy);
  }

  const openButton = card.querySelector(".project-open-button");
  const projectUrl = safeHttpUrl(project.url);
  const openEnabled = project.status === "running" && Boolean(projectUrl);
  const openStateChanged = !previousProject
    || previousProject.status !== project.status
    || previousProject.url !== project.url;
  if (openButton && openStateChanged) {
    openButton.disabled = !openEnabled;
    openButton.dataset.url = openEnabled ? projectUrl : "";
    openButton.setAttribute("aria-disabled", String(!openEnabled));
    openButton.title = openEnabled ? "在新标签页打开项目" : "项目运行后可打开";
    replaceClasses(
      openButton,
      [...OPEN_ACTIVE_CLASSES, ...OPEN_DISABLED_CLASSES],
      openEnabled ? OPEN_ACTIVE_CLASSES : OPEN_DISABLED_CLASSES
    );
  }
}

export function renderProjectsGrid(container, projects, query, busyIds) {
  const normalizedQuery = query.trim().toLocaleLowerCase("zh-CN");
  const visible = normalizedQuery
    ? projects.filter(project => [
        project.name,
        project.name_zh,
        project.description,
        project.work_dir,
        project.start_cmd,
        String(project.port)
      ].some(value => String(value || "").toLocaleLowerCase("zh-CN").includes(normalizedQuery)))
    : projects;

  if (!projects.length) {
    container.innerHTML = emptyState(
      "还没有本地项目",
      "添加一个 FastAPI、Flask、Streamlit 或其他本地 Web 项目，从今天开始用同一个控制台管理。",
      true
    );
  } else if (!visible.length) {
    container.innerHTML = emptyState(
      "没有匹配的项目",
      `没有找到与“${query.trim()}”相关的本地项目，请尝试其他关键词。`,
      false
    );
  } else {
    container.innerHTML = visible
      .map(project => renderProjectCard(project, busyIds.has(project.id)))
      .join("");
  }
  refreshIcons();
}
