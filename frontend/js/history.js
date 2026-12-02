import { api } from "./api.js";
import { formatLocation } from "./location.js";
import { state } from "./state.js";
import { showToast, showConfirm, formatBytes } from "./ui.js";

let allRecords = [];
let allAttempts = [];
let activeFilter = "all";
let searchTerm = "";

function cell(row, value, className = "") {
  const td = document.createElement("td"); td.textContent = value;
  if (className) td.className = className;
  row.append(td); return td;
}

function addPrintField(container, label, value) {
  const field = document.createElement("div");
  field.className = "history-print-field";
  const name = document.createElement("strong"); name.textContent = label;
  const content = document.createElement("span"); content.textContent = value || "Not available";
  field.append(name, content);
  container.append(field);
}

function printHistoryRecord(item, verifications) {
  const printArea = document.getElementById("history-record-print");
  printArea.replaceChildren();
  const title = document.createElement("h1"); title.textContent = "SignSecure — Signature Record";
  const documentName = document.createElement("h2"); documentName.textContent = item.file_name;
  const details = document.createElement("div"); details.className = "history-print-grid";
  [
    ["Record ID", item.id],
    ["Status", (item.last_verification_status || "not checked").toUpperCase()],
    ["Signed at", new Date(item.created_at).toLocaleString()],
    ["SHA-256", item.sha256],
    ["File size", formatBytes(item.file_size)],
    ["Algorithm", `${item.algorithm} / ${item.hash_algorithm}`],
    ["Signing location", formatLocation(item.signing_location)],
    ["Key fingerprint", item.key_fingerprint],
    ["Signature file", item.signature_file],
  ].forEach(([label, value]) => addPrintField(details, label, String(value ?? "Not available")));
  const checksTitle = document.createElement("h2"); checksTitle.textContent = "Verification checks";
  const checks = document.createElement("div"); checks.className = "history-print-checks";
  if (!verifications.length) {
    const empty = document.createElement("p"); empty.textContent = "No verification checks are recorded for this signature.";
    checks.append(empty);
  } else {
    for (const entry of verifications) {
      const check = document.createElement("article"); check.className = "history-print-check";
      const heading = document.createElement("h3");
      heading.textContent = `${entry.result.toUpperCase()} · ${new Date(entry.verified_at).toLocaleString()}`;
      check.append(heading);
      addPrintField(check, "Hash match", entry.current_hash === entry.signed_hash ? "YES" : "NO");
      addPrintField(check, "Current SHA-256", entry.current_hash);
      addPrintField(check, "Signed SHA-256", entry.signed_hash);
      addPrintField(check, "Verification location", formatLocation(entry.verification_location));
      checks.append(check);
    }
  }
  const note = document.createElement("p");
  note.className = "history-print-note";
  note.textContent = "Locations are browser-reported metadata and are not covered by the RSA signature.";
  printArea.append(title, documentName, details, checksTitle, checks, note);
  printArea.classList.remove("hidden");
  printArea.setAttribute("aria-hidden", "false");
  document.body.classList.add("printing-history-record");
  try {
    window.print();
  } finally {
    document.body.classList.remove("printing-history-record");
    printArea.classList.add("hidden");
    printArea.setAttribute("aria-hidden", "true");
    printArea.replaceChildren();
  }
}

function render() {
  const entries = [
    ...allRecords.map((item) => ({ ...item, _kind: "signature", _status: item.last_verification_status || "pending", _sortAt: item.created_at })),
    ...allAttempts.map((item) => ({ ...item, _kind: "attempt", _status: item.result, _sortAt: item.verified_at })),
  ];
  const counts = {
    all: entries.length,
    valid: entries.filter((item) => item._status === "valid").length,
    invalid: entries.filter((item) => item._status === "invalid").length,
  };
  for (const [name, count] of Object.entries(counts)) document.getElementById(`count-${name}`).textContent = count;
  document.getElementById("history-clear").disabled = entries.length === 0;
  const term = searchTerm.toLowerCase();
  const records = entries.filter((item) => (activeFilter === "all" || item._status === activeFilter) &&
    (!term || String(item.file_name || "").toLowerCase().includes(term) || String(item.sha256 || item.current_hash || "").toLowerCase().includes(term)));
  records.sort((a, b) => new Date(b._sortAt) - new Date(a._sortAt));
  document.getElementById("history-count-label").textContent = `Showing ${records.length} of ${entries.length} records and checks`;
  const body = document.getElementById("history-table"); body.replaceChildren();
  if (!records.length) {
  const row = document.createElement("tr"); const empty = cell(row, entries.length ? "No records match this filter." : "No signatures or verification checks yet.", "empty-row"); empty.colSpan = 7; body.append(row); return;
  }
  for (const item of records) {
    const row = document.createElement("tr");
    cell(row, item.file_name);
    const rowHash = item._kind === "attempt" ? item.current_hash : item.sha256;
    const hash = cell(row, rowHash, "table-hash"); hash.title = rowHash;
    cell(row, item._kind === "attempt" ? "RSA-PSS / SHA-256" : `${item.algorithm} / ${item.hash_algorithm}`);
    cell(row, item._kind === "attempt" ? "Verification attempt" : new Date(item.created_at).toLocaleString());
    cell(row, item._kind === "attempt" ? new Date(item.verified_at).toLocaleString() : item.last_verified_at ? new Date(item.last_verified_at).toLocaleString() : "Not verified");
    const statusCell = document.createElement("td"); const badge = document.createElement("span");
    const status = item._status; badge.className = `status-badge ${status}`;
    badge.textContent = status === "pending" ? "NOT CHECKED" : status.toUpperCase(); statusCell.append(badge); row.append(statusCell);
    const actions = document.createElement("td"); const group = document.createElement("div"); group.className = "row-actions";
    const rowActions = item._kind === "attempt" ? [["attempt-report", "Report"]] : [["view", "View"], ["verify", "Verify"], ["report", "Report"]];
    for (const [action, label] of rowActions) {
    const button = document.createElement("button"); button.className = "row-action"; button.textContent = label;
      button.dataset.action = action; button.dataset.id = item.id; group.append(button);
    }
    actions.append(group); row.append(actions); body.append(row);
  }
}

export async function loadHistory() {
  const body = document.getElementById("history-table");
  try {
  const result = await api.get("/api/history"); allRecords = result.items; allAttempts = result.attempts || []; render();
  } catch (error) {
    body.innerHTML = "<tr><td colspan=\"7\" class=\"empty-row\">Could not load local history. Refresh and try again.</td></tr>";
    showToast("History unavailable", error.message, "error");
  }
}

async function viewRecord(id) {
  try {
    const result = await api.get(`/api/history/${encodeURIComponent(id)}`);
    const item = result.item;
    const checks = result.verifications.map((entry) => `\n• ${entry.result.toUpperCase()} · ${new Date(entry.verified_at).toLocaleString()} · Hash match: ${entry.current_hash === entry.signed_hash ? "YES" : "NO"}`).join("");
    const latestCheckLocation = result.verifications[0]?.verification_location;
    const action = await showConfirm({ title: item.file_name, message: `SHA-256\n${item.sha256}\n\nSigned ${new Date(item.created_at).toLocaleString()}\nSigning location: ${formatLocation(item.signing_location)}\nFile size ${formatBytes(item.file_size)}\nKey fingerprint ${item.key_fingerprint}\nSignature file ${item.signature_file}\n\nLatest check location: ${formatLocation(latestCheckLocation)}\nVerification checks${checks || "\nNone recorded yet."}\n\nLocations are browser-reported metadata and are not covered by the RSA signature.`, confirmLabel: "Close", cancelLabel: "Close", danger: false, printLabel: "Print record", singleClose: true });
    if (action === "print") printHistoryRecord(item, result.verifications);
  } catch (error) { showToast("Could not open record", error.message, "error"); }
}

async function prepareVerify(id) {
  const record = allRecords.find((item) => item.id === id);
  if (!record) return;
  try {
    state.pendingSignature = await api.signatureFile(record.signature_file);
    document.querySelector('[data-page="verify"]').click();
    showToast("Signature loaded", "Choose the corresponding local document to complete verification.");
  } catch (error) { showToast("Could not load signature", error.message, "error"); }
}

async function createReport(id) {
  try {
    const result = await api.get(`/api/history/${encodeURIComponent(id)}`);
    if (!result.verifications.length) { showToast("No verification report yet", "Verify this signature first, then generate its report.", "error"); return; }
    const report = await api.post("/api/reports/generate", { verification_id: result.verifications[0].id });
    window.dispatchEvent(new CustomEvent("signsecure:reportgenerated", { detail: report }));
  } catch (error) { showToast("Report failed", error.message, "error"); }
}

async function createAttemptReport(id) {
  try {
    const report = await api.post("/api/reports/generate", { verification_id: Number(id) });
    window.dispatchEvent(new CustomEvent("signsecure:reportgenerated", { detail: report }));
  } catch (error) { showToast("Report failed", error.message, "error"); }
}

async function clearHistory() {
  if (!allRecords.length && !allAttempts.length) return;
  const confirmed = await showConfirm({
    title: "Delete all history?",
    message: "This removes signature records and verification checks from local history. Saved PDFs, .sig files, keys, and generated reports will remain on this device.",
    confirmLabel: "Delete history",
    cancelLabel: "Cancel",
    danger: true,
  });
  if (!confirmed) return;

  const button = document.getElementById("history-clear");
  button.disabled = true;
  try {
    const result = await api.delete("/api/history");
    allRecords = [];
    allAttempts = [];
    render();
    showToast(
      "History deleted",
      `Removed ${result.deleted.signatures} signature records and ${result.deleted.verification_checks} verification checks.`,
    );
    window.dispatchEvent(new Event("signsecure:datachange"));
  } catch (error) {
    showToast("Could not delete history", error.message, "error");
  } finally {
    button.disabled = allRecords.length + allAttempts.length === 0;
  }
}

export function initHistory() {
  document.querySelectorAll("[data-filter]").forEach((button) => button.addEventListener("click", () => {
    activeFilter = button.dataset.filter;
    document.querySelectorAll("[data-filter]").forEach((item) => item.classList.toggle("active", item === button));
    render();
  }));
  document.getElementById("history-search").addEventListener("input", (event) => { searchTerm = event.target.value; render(); });
  document.getElementById("history-refresh").addEventListener("click", loadHistory);
  document.getElementById("history-clear").addEventListener("click", clearHistory);
  document.getElementById("history-print").addEventListener("click", () => window.print());
  document.getElementById("history-table").addEventListener("click", (event) => {
    const button = event.target.closest("[data-action]"); if (!button) return;
    const { action, id } = button.dataset;
    if (action === "attempt-report") createAttemptReport(id);
    if (action === "view") viewRecord(id);
    if (action === "verify") prepareVerify(id);
    if (action === "report") createReport(id);
  });
  window.addEventListener("signsecure:pagechange", (event) => { if (event.detail.page === "history") loadHistory(); });
  window.addEventListener("signsecure:datachange", loadHistory);
}
