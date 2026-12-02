import { api } from "./api.js";
import { state } from "./state.js";
import { formatBytes, showToast, navigateTo } from "./ui.js";

function addTextCell(row, value, className = "") {
  const cell = document.createElement("td");
  if (className) cell.className = className;
  cell.textContent = value;
  row.append(cell);
  return cell;
}

export async function loadDashboard() {
  try {
    const [stats, history] = await Promise.all([api.get("/api/dashboard/stats"), api.get("/api/history")]);
    document.querySelector('[data-stat="total"]').textContent = stats.total_signatures;
    document.querySelector('[data-stat="valid"]').textContent = stats.valid_signatures;
    document.querySelector('[data-stat="invalid"]').textContent = stats.invalid_signatures;
    document.querySelector('[data-stat="checks"]').textContent = stats.verification_checks;
    renderRecent(history.items.slice(0, 5));
  } catch (error) {
    document.querySelectorAll(".stat-value").forEach((element) => element.textContent = "—");
    document.getElementById("recent-table").innerHTML = "<tr><td colspan=\"5\" class=\"empty-row\">Local statistics are unavailable. Start the application and refresh.</td></tr>";
    showToast("Dashboard unavailable", error.message, "error");
  }
}

function renderRecent(items) {
  const body = document.getElementById("recent-table");
  body.replaceChildren();
  if (!items.length) {
    body.innerHTML = "<tr><td colspan=\"5\" class=\"empty-row\">No signatures yet. Select a document above to get started.</td></tr>";
    return;
  }
  for (const item of items) {
    const row = document.createElement("tr");
    addTextCell(row, item.file_name);
    const hashCell = addTextCell(row, item.sha256, "table-hash");
    hashCell.title = item.sha256;
    addTextCell(row, new Date(item.created_at).toLocaleString());
    addTextCell(row, item.last_verified_at ? new Date(item.last_verified_at).toLocaleString() : "Not verified");
    const status = document.createElement("td");
    const badge = document.createElement("span");
    const value = item.last_verification_status || "pending";
    badge.className = `status-badge ${value}`;
    badge.textContent = value === "pending" ? "NOT CHECKED" : value.toUpperCase();
    status.append(badge); row.append(status); body.append(row);
  }
}

async function inspectFile(file) {
  if (!file) return;
  state.dashboardFile = file;
  const preview = document.getElementById("dashboard-preview");
  preview.classList.remove("hidden");
  document.getElementById("dash-file-name").textContent = file.name;
  const modified = file.lastModified ? new Date(file.lastModified).toLocaleString() : "Unknown";
  document.getElementById("dash-file-meta").textContent = `${(file.name.split(".").pop() || "FILE").toUpperCase()} · ${formatBytes(file.size)} · Modified ${modified}`;
  document.getElementById("dash-file-hash").textContent = "Calculating…";
  document.getElementById("dash-hash-state").textContent = "Calculating…";
  document.getElementById("dashboard-sign").disabled = true;
  try {
    const result = await api.upload("/api/hash", { file });
    document.getElementById("dash-file-hash").textContent = result.sha256;
    document.getElementById("dash-hash-state").textContent = "✓ Hash ready";
    document.getElementById("dashboard-sign").disabled = false;
  } catch (error) {
    document.getElementById("dash-file-hash").textContent = "Hash unavailable";
    document.getElementById("dash-hash-state").textContent = "Could not read";
    showToast("Could not inspect file", error.message, "error");
  }
}

export function initDashboard() {
  const input = document.getElementById("dashboard-file");
  input.addEventListener("change", () => inspectFile(input.files?.[0]));
  const dropzone = document.getElementById("dashboard-dropzone");
  for (const eventName of ["dragenter", "dragover"]) dropzone.addEventListener(eventName, (event) => { event.preventDefault(); dropzone.classList.add("drag-over"); });
  for (const eventName of ["dragleave", "drop"]) dropzone.addEventListener(eventName, (event) => { event.preventDefault(); dropzone.classList.remove("drag-over"); });
  dropzone.addEventListener("drop", (event) => inspectFile(event.dataTransfer?.files?.[0]));
  document.getElementById("dashboard-sign").addEventListener("click", () => {
    state.pendingFile = state.dashboardFile;
    navigateTo("sign");
  });
  document.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-copy]");
    if (!button) return;
    const target = document.getElementById(button.dataset.copy);
    if (!target || target.textContent === "—" || target.textContent === "Calculating…") return;
    try { await navigator.clipboard.writeText(target.textContent); showToast("Copied", "The value is on your clipboard."); }
    catch (_error) { showToast("Copy unavailable", "Select and copy the value manually.", "error"); }
  });
  loadDashboard();
  window.addEventListener("signsecure:datachange", loadDashboard);
}
