import { api } from "./api.js";
import { showConfirm, showToast, setButtonBusy } from "./ui.js";

let available = false;
let hasExistingKeyFiles = false;

export async function loadKeyStatus() {
  try {
    const result = await api.get("/api/keys/status");
    available = result.pair_valid;
    hasExistingKeyFiles = result.private_key_available || result.public_key_available;
    document.getElementById("keys-title").textContent = available ? "RSA key pair ready" : "No key pair found";
    document.getElementById("keys-description").textContent = available ? "Your active RSA-2048 key pair is stored in local files." : "Generate a local RSA-2048 key pair before signing documents.";
    document.getElementById("private-status").textContent = available ? "Available" : (result.private_key_available ? "File found · pair invalid" : "Not available");
    document.getElementById("public-status").textContent = result.public_key_available ? "Available" : "Not available";
    document.getElementById("private-dot").className = `status-dot ${available ? "available" : "unavailable"}`;
    document.getElementById("public-dot").className = `status-dot ${result.public_key_available ? "available" : "unavailable"}`;
    document.getElementById("key-pair-badge").innerHTML = `<span class="pulse-dot" style="${available ? "" : "background:var(--red)"}"></span>${available ? "PAIR ACTIVE" : "NOT GENERATED"}`;
    const fingerprint = document.getElementById("key-fingerprint");
    fingerprint.classList.toggle("hidden", !result.fingerprint);
    document.getElementById("key-fingerprint-value").textContent = result.fingerprint || "";
    document.getElementById("export-public").disabled = !result.public_key_available;
  } catch (error) {
    available = false;
    hasExistingKeyFiles = false;
    document.getElementById("keys-description").textContent = error.message;
    document.getElementById("keys-title").textContent = "Key status unavailable";
    document.getElementById("private-status").textContent = "Unavailable";
    document.getElementById("public-status").textContent = "Unavailable";
    document.getElementById("export-public").disabled = true;
  }
}

async function generateKeys() {
  if (hasExistingKeyFiles) {
    const confirmed = await showConfirm({
      title: "Replace the RSA key pair?",
      message: "Generating a new pair replaces the current local key files. Existing signatures made with the old private key cannot be verified using the new public key. Keep a backup if you need those signatures.",
      confirmLabel: "Generate new pair", danger: true,
    });
    if (!confirmed) return;
  }
  const button = document.getElementById("generate-keys");
  setButtonBusy(button, true, "Generating keys…");
  try {
    const result = await api.post("/api/keys/generate", { confirm: hasExistingKeyFiles });
    showToast("Key pair generated", `RSA-2048 fingerprint ${result.fingerprint.slice(0, 16)}…`);
    await loadKeyStatus(); window.dispatchEvent(new Event("signsecure:datachange"));
  } catch (error) { showToast("Key generation failed", error.message, "error"); }
  finally { setButtonBusy(button, false); }
}

export function initKeys() {
  document.getElementById("generate-keys").addEventListener("click", generateKeys);
  document.getElementById("export-public").addEventListener("click", () => { window.location.href = "/api/keys/public/download"; });
  window.addEventListener("signsecure:pagechange", (event) => { if (event.detail.page === "keys") loadKeyStatus(); });
  loadKeyStatus();
}
