import { state } from "./state.js";
import { formatLocation } from "./location.js";
import { navigateTo, showToast } from "./ui.js";

const labels = {
  application: "Application",
  file_name: "Uploaded file",
  signed_file_name: "Signed file name",
  file_size_bytes: "File size (bytes)",
  signed_sha256: "Signed SHA-256",
  current_sha256: "Current SHA-256",
  hash_match: "Hash match",
  key_size: "RSA key size",
  signature_algorithm: "Signature algorithm",
  hash_algorithm: "Hash algorithm",
  signature_timestamp: "Signature timestamp",
  verification_timestamp: "Verification timestamp",
  signing_location: "Signing location (browser reported)",
  verification_location: "Verification location (browser reported)",
  signature_recorded_locally: "Matched local signature record",
  explanation: "Explanation",
};

function renderReport(result) {
  const report = result.report;
  if (!report) return;
  state.lastGeneratedReport = result;
  document.getElementById("report-viewer").classList.remove("hidden");
  document.getElementById("empty-report-state").classList.add("hidden");
  document.getElementById("report-view-title").textContent = report.file_name || "Verification report";
  document.getElementById("report-preview-subtitle").textContent = `Verified ${new Date(report.verification_timestamp).toLocaleString()}`;
  const badge = document.getElementById("report-result-badge");
  badge.className = `status-badge ${String(report.verification_result).toLowerCase()}`;
  badge.textContent = report.verification_result;

  const grid = document.getElementById("report-preview-grid");
  grid.replaceChildren();
  for (const [key, label] of Object.entries(labels)) {
    if (!(key in report)) continue;
    const field = document.createElement("div");
    const name = document.createElement("span"); name.textContent = label;
    const value = document.createElement("strong");
    if (key === "signing_location" || key === "verification_location") value.textContent = formatLocation(report[key]);
    else value.textContent = typeof report[key] === "boolean" ? (report[key] ? "Yes" : "No") : String(report[key]);
    field.append(name, value); grid.append(field);
  }

  document.getElementById("report-json-output").textContent = JSON.stringify(report, null, 2);
  const downloads = document.getElementById("report-downloads");
  downloads.replaceChildren();
  for (const [label, url] of [["Download JSON", result.json_url], ["Download text", result.text_url]]) {
    const link = document.createElement("a");
    link.className = "button button-secondary"; link.href = url; link.textContent = label;
    downloads.append(link);
  }
}

export function initReports() {
  if (state.lastGeneratedReport) renderReport(state.lastGeneratedReport);
  window.addEventListener("signsecure:reportgenerated", (event) => {
    renderReport(event.detail);
    navigateTo("reports");
    document.getElementById("report-viewer").scrollIntoView({
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
      block: "start",
    });
    showToast("Report opened", "The verification report is displayed on the Reports page.");
  });
}