const BASE = "/api";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch (_) {}
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

// Télécharge le fichier Excel généré par le backend et déclenche le
// téléchargement dans le navigateur (la réponse est binaire, pas du JSON).
async function downloadRecordsExport(params) {
  const res = await fetch(`${BASE}/records/export?${new URLSearchParams(params).toString()}`);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch (_) {}
    throw new Error(detail);
  }
  const blob = await res.blob();
  const disposition = res.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/);
  const filename = match ? match[1] : "export.xlsx";

  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export const api = {
  listActivityTypes: () => request("/activity-types"),
  listJobs: () => request("/jobs"),
  getJob: (id) => request(`/jobs/${id}`),
  createJob: (payload) =>
    request("/jobs", { method: "POST", body: JSON.stringify(payload) }),
  startJob: (id) => request(`/jobs/${id}/start`, { method: "POST" }),
  pauseJob: (id) => request(`/jobs/${id}/pause`, { method: "POST" }),
  deleteJob: (id) => request(`/jobs/${id}`, { method: "DELETE" }),
  listRecords: (params) =>
    request(`/records?${new URLSearchParams(params).toString()}`),
  getRecord: (id) => request(`/records/${id}`),
  deleteRecord: (id) => request(`/records/${id}`, { method: "DELETE" }),
  deleteAllRecords: () => request("/records", { method: "DELETE" }),
  recordCounts: () => request("/records/counts"),
  exportRecords: (params) => downloadRecordsExport(params),
};

// WebSocket removed — jobs are refreshed by polling only.
