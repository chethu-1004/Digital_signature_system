import { api } from "./api.js";
import { captureLocation, formatLocation } from "./location.js";
import { state } from "./state.js";
import { formatBytes, setButtonBusy, showToast } from "./ui.js";

let currentFile = null;
let keyAvailable = false;
let pdfCertificateAvailable = false;
let latestHash = null;
let signatureCreated = false;
let documentDownloadUrl = null;

const workflowStates = {
  choose: { completed: 0, active: 1 },
  hashing: { completed: 1, active: 2 },
  ready: { completed: 2, active: 3 },
  signing: { completed: 2, active: 3 },
  signed: { completed: 3, active: null },
  "hash-error": { completed: 1, active: 2, error: 2 },
  "sign-error": { completed: 2, active: 3, error: 3 },
};

function updateWorkflow(stateName) {
  const progress = workflowStates[stateName];
  document.querySelectorAll(".workflow-step[data-step]").forEach((step) => {
    const number = Number(step.dataset.step);
    const complete = number <= progress.completed;
    step.classList.toggle("complete", complete);
    step.classList.toggle("active", number === progress.active);
    step.classList.toggle("error", number === progress.error);
    const marker = step.querySelector("span");
    marker.textContent = progress.error === number ? "!" : complete ? "✓" : String(number);
    if (number === progress.active) step.setAttribute("aria-current", "step");
    else step.removeAttribute("aria-current");
  });
  document.querySelectorAll(".workflow-steps [data-link]").forEach((link) => {
    link.classList.toggle("complete", Number(link.dataset.link) <= progress.completed);
  });
}

function updatePdfOption() {
  const embedOption = document.getElementById("sign-embed-pdf");
  const signerName = document.getElementById("signer-name");
  const isPdf = Boolean(currentFile?.name.toLowerCase().endsWith(".pdf"));
  const useConfiguredCertificate = pdfCertificateAvailable;
  embedOption.disabled = !isPdf;
  document.getElementById("signer-name-wrap").classList.toggle("hidden", !isPdf || !embedOption.checked || useConfiguredCertificate);
  signerName.required = isPdf && embedOption.checked && !useConfiguredCertificate;
  refreshButton();
}

function clearDownloads() {
  if (documentDownloadUrl) URL.revokeObjectURL(documentDownloadUrl);
  documentDownloadUrl = null;
  for (const id of ["bundle-download", "document-download", "signature-download"]) {
    const link = document.getElementById(id);
    link.removeAttribute("href");
    link.removeAttribute("download");
  }
  document.getElementById("bundle-download").classList.add("hidden");
  document.getElementById("document-download").innerHTML = 'Download signed document <span>↓</span>';
  document.getElementById("sign-pdf-detail").textContent = "";
  document.getElementById("sign-pdf-detail").classList.add("hidden");
  document.getElementById("sign-download-note").textContent = "The document is unchanged. Keep both files together to verify it later. Location is not covered by the RSA signature.";
}

function refreshButton() {
  const needsName = currentFile?.name.toLowerCase().endsWith(".pdf") && document.getElementById("sign-embed-pdf").checked && !pdfCertificateAvailable;
  const hasName = document.getElementById("signer-name").value.trim().length > 0;
  document.getElementById("sign-submit").disabled = !(currentFile && latestHash && keyAvailable && !signatureCreated && (!needsName || hasName));
}

async function refreshKeyStatus() {
  const notice = document.getElementById("sign-key-notice");
  try {
    const status = await api.get("/api/keys/status");
    keyAvailable = status.pair_valid;
    pdfCertificateAvailable = status.pdf_signing_certificate_available;
    const certificateNote = document.getElementById("signer-certificate-note");
    if (status.pdf_signing_certificate_available) {
      certificateNote.textContent = "The configured certificate's name will appear in the PDF. Third-party trust depends on that app trusting its issuing certificate authority.";
    } else if (status.pdf_signing_certificate_configured) {
      certificateNote.textContent = "A PDF signing certificate path is configured but the file is missing. Restore it before signing.";
    } else {
      certificateNote.textContent = "The default certificate is self-signed, so third-party PDF readers may show it as unknown.";
    }
    notice.textContent = keyAvailable ? "✓ RSA-2048 key pair available in local storage" : "⚿ No valid key pair. Open Key Management to generate one before signing.";
    notice.classList.toggle("missing", !keyAvailable);
    updatePdfOption();
  } catch (error) {
    keyAvailable = false;
    notice.textContent = error.message;
  }
  refreshButton();
}

async function selectFile(file) {
  currentFile = file || null;
  latestHash = null;
  signatureCreated = false;
  clearDownloads();
  document.getElementById("sign-success").classList.add("hidden");
  const embedOption = document.getElementById("sign-embed-pdf");
  embedOption.checked = Boolean(file?.name.toLowerCase().endsWith(".pdf"));
  updatePdfOption();
  document.getElementById("sign-file-hash-label").textContent = "SHA-256";
  const drop = document.querySelector(".compact-drop");
  const card = document.getElementById("sign-document-card");
  if (!file) {
    updateWorkflow("choose");
    drop.classList.remove("hidden"); card.classList.add("hidden"); refreshButton(); return;
  }
  updateWorkflow("hashing");
  drop.classList.add("hidden"); card.classList.remove("hidden");
  document.getElementById("sign-file-name").textContent = file.name;
  document.getElementById("sign-file-meta").textContent = `${(file.name.split(".").pop() || "FILE").toUpperCase()} · ${formatBytes(file.size)}`;
  document.getElementById("sign-file-hash").textContent = "Calculating SHA-256…";
  refreshButton();
  try {
    const result = await api.upload("/api/hash", { file });
    if (currentFile !== file) return;
    latestHash = result.sha256;
    document.getElementById("sign-file-hash").textContent = result.sha256;
    updateWorkflow("ready");
  } catch (error) {
    if (currentFile !== file) return;
    document.getElementById("sign-file-hash").textContent = "Hash unavailable";
    updateWorkflow("hash-error");
    showToast("Could not hash document", error.message, "error");
  }
  refreshButton();
}

async function signCurrentFile() {
  if (!currentFile) return;
  const file = currentFile;
  const expectedHash = latestHash;
  const embedPdfSignature = document.getElementById("sign-embed-pdf").checked;
  const signerName = pdfCertificateAvailable ? "" : document.getElementById("signer-name").value.trim();
  const button = document.getElementById("sign-submit");
  updateWorkflow("signing");
  setButtonBusy(button, true, "Getting location…");
  try {
    const { location, error: locationError } = await captureLocation();
    if (currentFile !== file) return;
    if (locationError) showToast("Location not captured", `${locationError} Signing will continue without it.`);
    button.querySelector(".button-label").textContent = "Signing document…";
    const result = await api.upload("/api/sign", {
      file,
      location: JSON.stringify(location),
      embed_pdf_signature: String(embedPdfSignature),
      signer_name: signerName,
      expected_sha256: expectedHash,
    });
    if (currentFile !== file) return;
    if (result.source_sha256 !== expectedHash) throw new Error("The document hash changed during signing. Select the file again and retry.");

    const signatureDownload = document.getElementById("signature-download");
    signatureDownload.href = result.download_url;
    signatureDownload.download = result.signature_file;
    const bundleDownload = document.getElementById("bundle-download");
    if (result.bundle_download_url) {
      bundleDownload.href = result.bundle_download_url;
      bundleDownload.download = result.bundle_file;
      bundleDownload.innerHTML = `${result.bundle_includes_original ? "Download original + signed PDF + .sig" : "Download document + .sig"} together (.zip) <span>↓</span>`;
      bundleDownload.classList.remove("hidden");
    }
    const documentDownload = document.getElementById("document-download");
    if (result.pdf_signed) {
      documentDownload.href = result.document_download_url;
      documentDownload.download = result.file_name;
      documentDownload.innerHTML = 'Download digitally signed PDF <span>↓</span>';
      const trustMessage = result.pdf_certificate_type === "self-signed"
        ? "Self-signed certificate; PDF readers may mark it unknown."
        : "Configured certificate; reader trust depends on its CA trust store.";
      document.getElementById("sign-pdf-detail").textContent = `Embedded PDF signer: ${result.signer_name} · Certificate SHA-256: ${result.certificate_fingerprint.slice(0, 20)}… · ${trustMessage}`;
      document.getElementById("sign-pdf-detail").classList.remove("hidden");
      document.getElementById("sign-download-note").textContent = "The transparent barcode above the signature encodes the signer name and certificate fingerprint. The ZIP contains the original PDF, this digitally signed PDF, and its matching SignSecure .sig file.";
      document.getElementById("sign-file-name").textContent = result.file_name;
      document.getElementById("sign-file-meta").textContent = `PDF · ${formatBytes(result.file_size)} · visible signature and barcode embedded`;
      document.getElementById("sign-file-hash-label").textContent = "Signed PDF SHA-256";
    } else {
      documentDownloadUrl = URL.createObjectURL(file);
      documentDownload.href = documentDownloadUrl;
      documentDownload.download = file.name;
      documentDownload.innerHTML = 'Download original document <span>↓</span>';
    }
    document.getElementById("sign-file-hash").textContent = result.sha256;
    document.getElementById("sign-success-detail").textContent = `${result.signature_file} · SHA-256 ${result.sha256.slice(0, 18)}…`;
    document.getElementById("sign-location-detail").textContent = `Signing location (browser-reported): ${formatLocation(result.signing_location)}`;
    signatureCreated = true;
    updateWorkflow("signed");
    document.getElementById("sign-success").classList.remove("hidden");
    showToast("Document signed", "Download the document and its matching .sig together as a ZIP, or use the separate links.");
    window.dispatchEvent(new Event("signsecure:datachange"));
  } catch (error) {
    if (currentFile === file) {
      updateWorkflow("sign-error");
      showToast("Signing failed", error.message, "error");
    }
  } finally {
    setButtonBusy(button, false);
    refreshButton();
  }
}

export function initSigning() {
  const input = document.getElementById("sign-file");
  input.addEventListener("change", () => selectFile(input.files?.[0]));
  document.getElementById("sign-remove").addEventListener("click", () => { input.value = ""; selectFile(null); });
  document.getElementById("sign-submit").addEventListener("click", signCurrentFile);
  document.getElementById("sign-embed-pdf").addEventListener("change", updatePdfOption);
  document.getElementById("signer-name").addEventListener("input", refreshButton);
  updateWorkflow("choose");
  window.addEventListener("beforeunload", clearDownloads, { once: true });
  window.addEventListener("signsecure:pagechange", (event) => {
    if (event.detail.page === "sign") {
      if (state.pendingFile) {
        const file = state.pendingFile; state.pendingFile = null;
        selectFile(file);
      }
      refreshKeyStatus();
    }
  });
  window.addEventListener("signsecure:datachange", refreshKeyStatus);
  refreshKeyStatus();
}
