import { refreshIcons } from "../utils.js";

const palettes = {
  success: {
    icon: "check-circle-2",
    border: "border-mint/25",
    background: "bg-[#0c1b18]/95",
    iconColor: "text-mint"
  },
  error: {
    icon: "circle-alert",
    border: "border-rose-400/25",
    background: "bg-[#201012]/95",
    iconColor: "text-rose-300"
  },
  info: {
    icon: "info",
    border: "border-cyan/25",
    background: "bg-[#0b1720]/95",
    iconColor: "text-cyan"
  }
};

export function toast(message, type = "success") {
  const palette = palettes[type] || palettes.success;
  const item = document.createElement("div");
  item.className = `toast-enter pointer-events-auto flex items-start gap-3 rounded-xl border ${palette.border} ${palette.background} p-3.5 shadow-2xl backdrop-blur-xl`;

  const iconWrap = document.createElement("div");
  iconWrap.className = `mt-0.5 shrink-0 ${palette.iconColor}`;
  iconWrap.innerHTML = `<i data-lucide="${palette.icon}" class="h-4 w-4"></i>`;

  const textWrap = document.createElement("p");
  textWrap.className = "min-w-0 flex-1 whitespace-pre-wrap break-words text-xs leading-5 text-slate-300";
  textWrap.textContent = message;

  const closeButton = document.createElement("button");
  closeButton.type = "button";
  closeButton.className = "mt-0.5 shrink-0 text-slate-600 hover:text-slate-300";
  closeButton.setAttribute("aria-label", "关闭提示");
  closeButton.innerHTML = '<i data-lucide="x" class="h-3.5 w-3.5"></i>';

  item.append(iconWrap, textWrap, closeButton);
  document.getElementById("toastRegion").appendChild(item);
  refreshIcons();

  let removed = false;
  const remove = () => {
    if (removed) return;
    removed = true;
    item.classList.remove("toast-enter");
    item.classList.add("toast-leave");
    window.setTimeout(() => item.remove(), 190);
  };

  closeButton.addEventListener("click", remove);
  window.setTimeout(remove, type === "error" ? 7200 : 4200);
}
