import { api } from "./api.js";
import { captureLocation, formatLocation } from "./location.js";
import { state } from "./state.js";
import { setButtonBusy, showToast } from "./ui.js";

let documentFile = null;
let signatureFile = null;
let publicKeyAvailable = false;

function refreshButton() {
  document.getElementById("verify-submit").disabled = !(documentFile && signatureFile && publicKeyAvailable);
}

async function refreshKey() {
  const statusNode = document.getElementById("verify-key-status");
  try {
    const status = await api.get("/api/keys/status");
    publicKeyAvailable = status.public_key_available;
    statusNode.classList.toggle("missing", !publicKeyAvailable);
    statusNode.textContent = publicKeyAvailable ? "✓ Matching local RSA public key is available" : "! No valid public key. Generate or restore the signing key first.";
    const dot = document.createElement("span"); dot.className = "pulse-dot"; statusNode.prepend(dot);
  } catch (error) {
    publicKeyAvailable = false;
    statusNode.classList.add("missing"); statusNode.textContent = error.message;
  }
  refreshButton();
}

function showSelectedFiles() {
  document.getElementById("verify-document-name").textContent = documentFile ? `${documentFile.name} · ${documentFile.size.toLocaleString()} bytes` : "Choose the original or current document";
  document.getElementById("verify-signature-name").textContent = signatureFile ? signatureFile.name : "Choose the matching signature file";
  refreshButton();
}

function appendHash(parent, label, value) {
  const wrapper = document.createElement("div"); wrapper.className = "result-hash";
  const title = document.createElement("span"); title.textContent = label;
  const hash = document.createElement("code"); hash.textContent = value;
  wrapper.append(title, hash); parent.append(wrapper);
}

function addFact(parent, label, value) {
  const pill = document.createElement("span"); pill.className = "fact-pill";
  const strong = document.createElement("strong"); strong.textContent = `${label}: `;
  pill.append(strong, document.createTextNode(value)); parent.append(pill);
}

function renderResult(result) {
  const container = document.getElementById("verify-results");
  const card = document.createElement("article"); card.className = `result-card ${result.valid ? "valid" : "invalid"}`;
  const banner = document.createElement("div"); banner.className = "result-banner";
  const mark = document.createElement("span"); mark.className = "result-mark"; mark.textContent = result.valid ? "✓" : "×";
  const heading = document.createElement("div");
  const title = document.createElement("h2"); title.textContent = result.valid ? "SIGNATURE VALID" : "SIGNATURE INVALID";
  const summary = document.createElement("p"); summary.textContent = result.valid ? "The document has not been modified since it was signed." : "The document may have changed, or this signature may not belong to this document.";
  heading.append(title, summary); banner.append(mark, heading);
  const body = document.createElement("div"); body.className = "result-body";
  const hashes = document.createElement("div"); hashes.className = "result-hashes";
  appendHash(hashes, "CURRENT SHA-256", result.current_hash);
  appendHash(hashes, "SIGNED SHA-256", result.signed_hash);
  body.append(hashes);
  const facts = document.createElement("div"); facts.className = "result-facts";
  addFact(facts, "Hash match", result.hash_match ? "YES" : "NO");
  addFact(facts, "RSA-PSS signature", result.signature_valid ? "VALID" : "INVALID");
  addFact(facts, "Key match", result.key_match ? "YES" : "NO");
  addFact(facts, "RSA", `${result.key_size}-bit`);
  addFact(facts, "Signing location", formatLocation(result.signing_location));
  addFact(facts, "Checked here", formatLocation(result.verification_location));
  body.append(facts);
  const explanation = document.createElement("p"); explanation.className = "result-explanation"; explanation.textContent = result.explanation;
  body.append(explanation);
  const actions = document.createElement("div"); actions.className = "result-actions";
   const report = document.createElement("button"); report.className = "button button-primary"; report.textContent = "Open report"; report.addEventListener("click", () => generateReport(result.verification_id));
  const history = document.createElement("button"); history.className = "button button-secondary"; history.textContent = "View history"; history.addEventListener("click", () => window.dispatchEvent(new CustomEvent("signsecure:navigate", { detail: { page: "history" } })));
  actions.append(report, history); body.append(actions);
  card.append(banner, body); container.replaceChildren(card);
}

async function generateReport(verificationId) {
  try {
    const result = await api.post("/api/reports/generate", { verification_id: verificationId });
     window.dispatchEvent(new CustomEvent("signsecure:reportgenerated", { detail: result }));
    } catch (error) { showToast("Report failed", error.message, "error"); }
}

async function verify() {
  if (!documentFile || !signatureFile) return;
  const file = documentFile;
  const signature = signatureFile;
  const button = document.getElementById("verify-submit");
  setButtonBusy(button, true, "Getting location…");
  try {
     const { location, error: locationError } = await captureLocation();
    if (documentFile !== file || signatureFile !== signature) return;
    button.querySelector(".button-label").textContent = "Verifying…";
    const result = await api.upload("/api/verify", {
      file,
      signature,
      location: JSON.stringify(location),
    });
    if (documentFile !== file || signatureFile !== signature) return;
    state.lastVerification = result;
    renderResult(result);
    window.dispatchEvent(new Event("signsecure:datachange"));
    if (locationError) showToast("Location not captured", `${locationError} Verification completed without it.`);
    showToast(result.valid ? "Signature valid" : "Signature invalid", result.valid ? "The document matches its signed digest." : "Review the hash comparison and explanation.", result.valid ? "success" : "error");
  } catch (error) {
    showToast("Verification failed", error.message, "error");
  } finally {
    button.disabled = !(documentFile && signatureFile && publicKeyAvailable);
    setButtonBusy(button, false);
    button.disabled = !(documentFile && signatureFile && publicKeyAvailable);
  }
}

export function initVerification() {
  document.getElementById("verify-document").addEventListener("change", (event) => { documentFile = event.target.files?.[0] || null; showSelectedFiles(); });
  document.getElementById("verify-signature").addEventListener("change", (event) => {
    signatureFile = event.target.files?.[0] || null;
    if (signatureFile && !signatureFile.name.toLowerCase().endsWith(".sig")) {
      signatureFile = null; event.target.value = ""; showToast("Choose a .sig file", "The selected signature file must use the .sig extension.", "error");
    }
    showSelectedFiles();
  });
  document.getElementById("verify-submit").addEventListener("click", verify);
  window.addEventListener("signsecure:pagechange", (event) => {
    if (event.detail.page === "verify") {
      if (state.pendingSignature) { signatureFile = state.pendingSignature; state.pendingSignature = null; }
      showSelectedFiles(); refreshKey();
    }
  });
  window.addEventListener("signsecure:datachange", refreshKey);
  refreshKey();
  window.addEventListener("signsecure:navigate", (event) => {
    if (event.detail.page === "history") document.querySelector('[data-page="history"]')?.click();
  });
}
