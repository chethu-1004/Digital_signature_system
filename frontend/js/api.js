// REST helpers for the local SignSecure Flask API.

async function request(url, options = {}) {
  let response;
  try {
    response = await fetch(url, { ...options, headers: { Accept: "application/json", ...(options.headers || {}) } });
  } catch (_error) {
    throw new Error("Cannot reach the local SignSecure service. Make sure python run.py is still running.");
  }
  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json") ? await response.json() : null;
  if (!response.ok || payload?.success === false) {
    const error = new Error(payload?.error || `Request failed (${response.status}).`);
    error.status = response.status;
    throw error;
  }
  return payload;
}

export const api = {
  get(url) { return request(url); },
  delete(url) { return request(url, { method: "DELETE" }); },
  post(url, body = {}) {
    return request(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  },
  async upload(url, fields) {
    const form = new FormData();
    for (const [name, value] of Object.entries(fields)) form.append(name, value);
    return request(url, { method: "POST", body: form });
  },
  async signatureFile(filename) {
    let response;
    try { response = await fetch(`/api/signatures/${encodeURIComponent(filename)}`); }
    catch (_error) { throw new Error("Could not load this local signature file."); }
    if (!response.ok) throw new Error("The signature file could not be found in local storage.");
    return new File([await response.blob()], filename, { type: "application/json" });
  },
};
