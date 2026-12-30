const API_BASE = "";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  const text = await res.text();
  let data;
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    throw new Error(data.detail || `HTTP ${res.status}`);
  }
  return data;
}

export const api = {
  health: () => request("/api/health"),
  catalog: () => request("/api/catalog"),
  getSettings: () => request("/api/settings"),
  saveSettings: (body) =>
    request("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  aiStatus: () => request("/api/ai/status"),
  aiGenerate: (body) =>
    request("/api/ai/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  ports: () => request("/api/device/ports"),
  connect: (body = {}) =>
    request("/api/device/connect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  disconnect: () => request("/api/device/disconnect", { method: "POST" }),
  state: () => request("/api/device/state"),
  names: () => request("/api/device/names"),

  setModuleEnabled: (mod, enabled) =>
    request(`/api/device/module/${encodeURIComponent(mod)}/enabled`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled }),
    }),
  setModuleEffect: (mod, effect) =>
    request(`/api/device/module/${encodeURIComponent(mod)}/effect`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ effect }),
    }),
  setModuleParam: (mod, param, value, fxId = null) =>
    request(`/api/device/module/${encodeURIComponent(mod)}/param`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ param, value, fxId }),
    }),
  setAmpMode: (cloneMode) =>
    request("/api/device/amp-mode", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cloneMode }),
    }),
  setDropTune: (semitones) =>
    request("/api/device/drop-tune", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ semitones }),
    }),
  setVolume: (value) =>
    request("/api/device/volume", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ value }),
    }),
  setBpm: (value) =>
    request("/api/device/bpm", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ value }),
    }),
  selectPreset: (label) =>
    request("/api/device/preset/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ label }),
    }),
  savePreset: (slot, name) =>
    request("/api/device/preset/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slot, name }),
    }),

  recipes: () => request("/api/recipes"),
  saveRecipe: (recipe) =>
    request("/api/recipes/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(recipe),
    }),
  updateRecipe: (filename, recipe) =>
    request("/api/recipes/update", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename, recipe }),
    }),
  deleteRecipe: (filename) =>
    request(`/api/recipes/${encodeURIComponent(filename)}`, { method: "DELETE" }),
  applyRecipe: (recipe) =>
    request("/api/recipes/apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(recipe),
    }),
  normalizeVolumes: (targetVolume = 72) =>
    request("/api/recipes/normalize-volumes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ targetVolume }),
    }),

  freeNamCatalog: (query = "") =>
    request(`/api/nam/free-catalog?query=${encodeURIComponent(query)}`),
  freeNamDownload: (id) =>
    request("/api/nam/free-download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id }),
    }),
  uploadNamFile: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/api/nam/upload-file", { method: "POST", body: fd });
  },
  convertNam: (body) =>
    request("/api/nam/convert", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  jobStatus: (jobId) => request(`/api/jobs/${encodeURIComponent(jobId)}`),

  t3kStatus: () => request("/api/tone3000/status"),
  t3kAuthStart: (body = {}) =>
    request("/api/tone3000/auth/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  t3kLogout: () => request("/api/tone3000/logout", { method: "POST" }),
  t3kSearch: (query, gear = "") => {
    const p = new URLSearchParams({ query });
    if (gear) p.set("gear", gear);
    return request(`/api/tone3000/search?${p.toString()}`);
  },
  t3kToneDetail: (toneId) => request(`/api/tone3000/tones/${encodeURIComponent(toneId)}`),
  t3kModels: (toneId) => request(`/api/tone3000/tones/${encodeURIComponent(toneId)}/models`),
  t3kDownload: (modelUrl, filename) =>
    request("/api/tone3000/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ modelUrl, filename }),
    }),

  audioWaveform: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/api/audio/waveform", { method: "POST", body: fd });
  },
  analyzeAudioPath: (body) =>
    request("/api/audio/analyze-path", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  buildMatchEq: (body) =>
    request("/api/audio/match-eq", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
};
