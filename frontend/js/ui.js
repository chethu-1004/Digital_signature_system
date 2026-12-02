export function showToast(title, message, kind = "success") {
  const region = document.getElementById("toast-region");
  if (!region) return;
  const toast = document.createElement("div");
  toast.className = `toast ${kind === "error" ? "error" : ""}`;
  const icon = document.createElement("span"); icon.className = "toast-icon"; icon.textContent = kind === "error" ? "!" : "✓";
  const copy = document.createElement("div");
  const heading = document.createElement("strong"); heading.textContent = title;
  const detail = document.createElement("small"); detail.textContent = message;
  copy.append(heading, detail); toast.append(icon, copy); region.append(toast);
  window.setTimeout(() => toast.remove(), 5200);
}

export function showConfirm({ title, message, confirmLabel = "Continue", cancelLabel = "Cancel", danger = true, printLabel = null, singleClose = false }) {
  const dialog = document.getElementById("app-modal");
  const cancel = document.getElementById("modal-cancel");
  const confirm = document.getElementById("modal-confirm");
  const print = document.getElementById("modal-print");
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-message").textContent = message;
  document.getElementById("modal-symbol").textContent = danger ? "!" : "?";
  confirm.textContent = confirmLabel;
  cancel.textContent = cancelLabel;
  print.textContent = printLabel || "Print";
  cancel.classList.toggle("hidden", singleClose);
  print.classList.toggle("hidden", !printLabel);
  confirm.className = `button ${danger ? "button-danger" : "button-primary"}`;
  return new Promise((resolve) => {
    let completed = false;
    const finish = (value) => {
      if (completed) return;
      completed = true;
      dialog.close();
      confirm.removeEventListener("click", onConfirm);
      cancel.removeEventListener("click", onCancel);
      print.removeEventListener("click", onPrint);
      dialog.removeEventListener("cancel", onEscape);
      dialog.querySelector("form").removeEventListener("submit", onSubmit);
      resolve(value);
    };
    const onConfirm = (event) => { event.preventDefault(); finish(true); };
    const onCancel = (event) => { event.preventDefault(); finish(false); };
    const onPrint = (event) => { event.preventDefault(); finish("print"); };
    const onEscape = (event) => { event.preventDefault(); finish(false); };
    const onSubmit = (event) => { event.preventDefault(); finish(false); };
    confirm.addEventListener("click", onConfirm);
    cancel.addEventListener("click", onCancel);
    if (printLabel) print.addEventListener("click", onPrint);
    dialog.addEventListener("cancel", onEscape);
    dialog.querySelector("form").addEventListener("submit", onSubmit);
    dialog.showModal();
  });
}

export function setButtonBusy(button, busy, label = "Working…") {
  const text = button.querySelector(".button-label");
  const spinner = button.querySelector(".button-spinner");
  if (busy) {
    button.dataset.originalLabel = text?.textContent || "";
    if (text) text.textContent = label;
    spinner?.classList.remove("hidden");
    button.disabled = true;
  } else {
    if (text) text.textContent = button.dataset.originalLabel || text.textContent;
    spinner?.classList.add("hidden");
    button.disabled = false;
  }
}

export function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes < 0) return "Unknown size";
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let amount = bytes / 1024; let index = 0;
  while (amount >= 1024 && index < units.length - 1) { amount /= 1024; index += 1; }
  return `${amount.toFixed(amount < 10 ? 1 : 0)} ${units[index]}`;
}

const titles = { dashboard: "Dashboard", sign: "Sign Document", verify: "Verify Signature", history: "Signature History", keys: "Key Management", reports: "Reports", about: "About" };
export function navigateTo(page) {
  if (!titles[page]) return;
  document.querySelectorAll(".page").forEach((element) => element.classList.toggle("active", element.id === `page-${page}`));
  document.querySelectorAll(".nav-item").forEach((element) => element.classList.toggle("active", element.dataset.page === page));
  document.getElementById("page-title").textContent = titles[page];
  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("mobile-menu").setAttribute("aria-expanded", "false");
  window.dispatchEvent(new CustomEvent("signsecure:pagechange", { detail: { page } }));
}

export function showInfo(title, message) {
  return showConfirm({ title, message, confirmLabel: "Close", cancelLabel: "Close", danger: false });
}
