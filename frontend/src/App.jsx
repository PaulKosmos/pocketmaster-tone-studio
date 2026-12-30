import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  Bot,
  Check,
  ChevronDown,
  Compass,
  Copy,
  Cpu,
  Download,
  ExternalLink,
  FolderOpen,
  Guitar,
  KeyRound,
  Lightbulb,
  LogOut,
  Moon,
  Music,
  Pencil,
  Plug,
  Plus,
  Power,
  RefreshCw,
  Save,
  Search,
  Sliders,
  Sparkles,
  Sun,
  Terminal,
  Trash2,
  Upload,
  Volume2,
  Waves,
} from "lucide-react";
import { api } from "./api";
import { tr } from "./i18n";
import RotaryKnob from "./components/RotaryKnob";
import GraphicEqFaders from "./components/GraphicEqFaders";
import WaveformPicker from "./components/WaveformPicker";

const DEFAULT_CHAIN = ["NR", "FX1", "DRV", "AMP", "IR", "EQ", "FX2", "DLY", "RVB"];

const MODULE_COLORS = {
  NR: "#64748b",
  FX1: "#eab308",
  DRV: "#22c55e",
  AMP: "#ff5500",
  Clone: "#ff5500",
  IR: "#38bdf8",
  EQ: "#a855f7",
  FX2: "#ec4899",
  DLY: "#14b8a6",
  RVB: "#6366f1",
};

const DROP_OPTIONS = [
  { st: 0, label: "E Std" },
  { st: -1, label: "Eb (-1)" },
  { st: -2, label: "D (-2)" },
  { st: -3, label: "C# (-3)" },
  { st: -4, label: "C (-4)" },
];

function getMcpConfigSnippet(client, origin) {
  const mcpUrl = `${origin}/mcp`;
  if (client === "claude") {
    return `claude mcp add --transport http pocketmaster ${mcpUrl}`;
  }
  if (client === "codex") {
    return `[mcp_servers.pocketmaster]\nurl = "${mcpUrl}"`;
  }
  return JSON.stringify(
    {
      mcpServers: {
        pocketmaster: {
          serverUrl: mcpUrl,
          url: mcpUrl,
        },
      },
    },
    null,
    2
  );
}

export default function App() {
  const urlParams = typeof window !== "undefined" ? new URLSearchParams(window.location.search) : null;
  const [tab, setTab] = useState(() => urlParams?.get("tab") || "board");
  const [theme, setTheme] = useState(() => urlParams?.get("theme") || localStorage.getItem("pm_theme") || "dark");
  const [lang, setLang] = useState(() => urlParams?.get("lang") || localStorage.getItem("pm_lang") || "ru");
  const t = (k) => tr(lang, k);

  // Device
  const [connected, setConnected] = useState(false);
  const [connInfo, setConnInfo] = useState(null);
  const [catalog, setCatalog] = useState(null);
  const [liveState, setLiveState] = useState(null);
  const [presetNames, setPresetNames] = useState({});
  const [userClones, setUserClones] = useState([]);
  const [userIRs, setUserIRs] = useState([]);
  const [selectedPresetLabel, setSelectedPresetLabel] = useState("P01");
  const [selectedMod, setSelectedMod] = useState("AMP");
  const [dropSemitones, setDropSemitones] = useState(0);

  // Save slot modal
  const [saveModalOpen, setSaveModalOpen] = useState(false);
  const [saveSlot, setSaveSlot] = useState(45);
  const [saveName, setSaveName] = useState("MyTone");

  // Song Tone Match & Guitars
  const [songQuery, setSongQuery] = useState("");
  const [guitars, setGuitars] = useState([
    { id: "ibanez-gio-170-bridge", name: "Ibanez GIO 170", pickup: "Бридж хамбакер (поз. 1)", tuning: "E Standard" },
    { id: "ibanez-gio-170-neck", name: "Ibanez GIO 170", pickup: "Нэк / поз. 4 (Clean)", tuning: "E Standard" },
  ]);
  const [activeGuitarId, setActiveGuitarId] = useState("ibanez-gio-170-bridge");
  const [guitarModalOpen, setGuitarModalOpen] = useState(false);
  const [newGuitarName, setNewGuitarName] = useState("");
  const [newGuitarPickup, setNewGuitarPickup] = useState("Бридж хамбакер");
  const [newGuitarTuning, setNewGuitarTuning] = useState("E Standard");
  const [guitarPickup, setGuitarPickup] = useState("Ibanez GIO 170 (Бридж хамбакер)");
  const [guitarTuning, setGuitarTuning] = useState("E Standard");
  const [aiGenerating, setAiGenerating] = useState(false);
  const [generatedResult, setGeneratedResult] = useState(null);

  const [waveLoading, setWaveLoading] = useState(false);
  const [waveData, setWaveData] = useState(null);
  const [startSec, setStartSec] = useState(3.0);
  const [durationSec, setDurationSec] = useState(8.0);
  const [isolateGuitar, setIsolateGuitar] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [audioAnalysis, setAudioAnalysis] = useState(null);
  const [matchStrength, setMatchStrength] = useState(0.7);
  const [irSlot, setIrSlot] = useState(0);
  const [irName, setIrName] = useState("CabMatch");
  const [matchResult, setMatchResult] = useState(null);

  // Browser
  const [browserSub, setBrowserSub] = useState(() => urlParams?.get("sub") || "free");
  const [browserSearch, setBrowserSearch] = useState("");
  const [pmModFilter, setPmModFilter] = useState("ALL");
  const [freeNams, setFreeNams] = useState([]);
  const [namInfo, setNamInfo] = useState(null);
  const [cloneSlot, setCloneSlot] = useState(0);
  const [cloneName, setCloneName] = useState("NAM Amp");
  const [namJob, setNamJob] = useState(null);
  const [t3kQuery, setT3kQuery] = useState("Soldano");
  const [t3kUrlInput, setT3kUrlInput] = useState("");
  const [t3kResults, setT3kResults] = useState([]);
  const [t3kSelectedTone, setT3kSelectedTone] = useState(null);
  const [t3kBusy, setT3kBusy] = useState(false);
  const [t3kStatus, setT3kStatus] = useState({ hasPublishableKey: false, signedIn: false });
  const lastSeenToneAt = useRef(0);

  // Recipes & Preset Editor
  const [recipes, setRecipes] = useState([]);
  const [recipeSearch, setRecipeSearch] = useState("");
  const [recipeFilter, setRecipeFilter] = useState("all");
  const [applyingRecipe, setApplyingRecipe] = useState(false);
  const [editingPreset, setEditingPreset] = useState(null);

  // Settings & MCP
  const [mcpClient, setMcpClient] = useState("antigravity");
  const [copiedMcp, setCopiedMcp] = useState(false);
  const [settings, setSettings] = useState({
    aiProvider: "offline",
    ollamaUrl: "http://localhost:11434",
    ollamaModel: "qwen2.5",
    openaiBaseUrl: "http://localhost:1234/v1",
    openaiModel: "local-model",
    geminiModel: "gemini-2.5-flash",
    defaultGuitarPickup: "Ibanez GIO 170 (Bridge Humbucker)",
    tone3000PublishableKey: "",
    tone3000SignedIn: false,
    hasGeminiKey: false,
    hasOpenaiKey: false,
  });
  const [geminiKeyInput, setGeminiKeyInput] = useState("");
  const [openaiKeyInput, setOpenaiKeyInput] = useState("");
  const [ollamaInfo, setOllamaInfo] = useState(null);

  // Toast
  const [toast, setToast] = useState(null);
  const toastTimer = useRef(null);

  function showToast(msg, isError = false) {
    setToast({ msg, isError });
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 4200);
  }

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("pm_theme", theme);
  }, [theme]);

  useEffect(() => {
    localStorage.setItem("pm_lang", lang);
  }, [lang]);

  useEffect(() => {
    api.catalog().then(setCatalog).catch(() => {});
    api.recipes().then((d) => setRecipes(d.recipes || [])).catch(() => {});
    api.freeNamCatalog().then((d) => setFreeNams(d.items || [])).catch(() => {});
    api.aiStatus().then((d) => setOllamaInfo(d.ollama)).catch(() => {});
    api.t3kStatus().then((st) => {
      setT3kStatus(st);
      if (st.lastSelectedToneAt) lastSeenToneAt.current = st.lastSelectedToneAt;
    }).catch(() => {});
    api
      .getSettings()
      .then((s) => {
        setSettings(s);
        if (Array.isArray(s.guitars) && s.guitars.length) {
          setGuitars(s.guitars);
          const aid = s.activeGuitarId || s.guitars[0].id;
          setActiveGuitarId(aid);
          const ag = s.guitars.find((g) => g.id === aid) || s.guitars[0];
          setGuitarPickup(`${ag.name} (${ag.pickup})`);
          if (ag.tuning) setGuitarTuning(ag.tuning);
        } else if (s.defaultGuitarPickup) {
          setGuitarPickup(s.defaultGuitarPickup);
        }
      })
      .catch(() => {});
    api
      .health()
      .then((h) => {
        if (h.connected) {
          setConnected(true);
          setConnInfo(h);
          refreshDeviceState();
        }
      })
      .catch(() => {});
  }, []);

  async function refreshDeviceState() {
    try {
      const [st, nm] = await Promise.all([api.state(), api.names()]);
      setLiveState(st);
      setPresetNames(nm.presets || {});
      setUserClones(nm.userClones || []);
      setUserIRs(nm.userIRs || []);
      const fx2 = st?.modules?.FX2;
      setDropSemitones(fx2?.enabled && fx2?.effectId === 117 ? fx2.params?.["Low Pitch"]?.value ?? 0 : 0);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleConnect() {
    try {
      const res = await api.connect({});
      setConnected(true);
      setConnInfo(res);
      setLiveState(res.liveState || null);
      setUserClones(res.userClones || []);
      setUserIRs(res.userIRs || []);
      const nm = await api.names();
      setPresetNames(nm.presets || {});
      showToast(`Pocket Master: ${res.inputPort}`);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleDisconnect() {
    await api.disconnect();
    setConnected(false);
    setConnInfo(null);
    showToast(t("disconnected"));
  }

  async function toggleModule(modName, nextVal) {
    if (!connected) return;
    try {
      await api.setModuleEnabled(modName, nextVal);
      setLiveState((prev) =>
        prev
          ? {
              ...prev,
              moduleStates: { ...prev.moduleStates, [modName]: nextVal },
              modules: { ...prev.modules, [modName]: { ...prev.modules[modName], enabled: nextVal } },
            }
          : prev
      );
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function changeEffect(modName, fxId) {
    if (!connected) return;
    try {
      await api.setModuleEffect(modName, Number(fxId));
      await refreshDeviceState();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function updateLocalParam(modKey, paramName, value) {
    setLiveState((prev) => {
      if (!prev?.modules?.[modKey]) return prev;
      return {
        ...prev,
        modules: {
          ...prev.modules,
          [modKey]: {
            ...prev.modules[modKey],
            params: {
              ...prev.modules[modKey].params,
              [paramName]: { ...prev.modules[modKey].params[paramName], value },
            },
          },
        },
      };
    });
  }

  async function commitParam(modKey, paramName, value, fxId) {
    if (!connected) return;
    try {
      await api.setModuleParam(modKey, paramName, value, fxId);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function toggleAmpMode(isClone) {
    if (!connected) return;
    try {
      await api.setAmpMode(isClone);
      await refreshDeviceState();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleDropTune(st) {
    if (!connected) return showToast(t("connectPrompt"), true);
    try {
      const res = await api.setDropTune(st);
      setDropSemitones(st);
      if (res.liveState) setLiveState(res.liveState);
      showToast(st === 0 ? "E Standard (Pitch OFF)" : `Drop Tune ${st} semitones`);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleSelectPreset(label) {
    setSelectedPresetLabel(label);
    if (!connected) return;
    try {
      const res = await api.selectPreset(label);
      if (res.liveState) setLiveState(res.liveState);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleSavePresetSlot() {
    if (!connected) return;
    try {
      const res = await api.savePreset(Number(saveSlot), saveName);
      setSaveModalOpen(false);
      showToast(`Saved -> P${String(res.slot).padStart(2, "0")} "${res.name}"`);
      refreshDeviceState();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  // ---- Song Match ----
  async function handleAiGenerate() {
    if (!songQuery.trim()) return;
    setAiGenerating(true);
    try {
      const res = await api.aiGenerate({
        query: songQuery.trim(),
        guitarPickup,
        tuning: guitarTuning,
        lang,
        audioAnalysis: audioAnalysis?.analysis || null,
        saveRecipe: true,
      });
      setGeneratedResult(res);
      const rlist = await api.recipes();
      setRecipes(rlist.recipes || []);
      showToast(`Preset ready (${res.engine}): ${res.recipe.name}`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setAiGenerating(false);
    }
  }

  async function handleAudioFileSelect(file) {
    if (!file) return;
    setWaveLoading(true);
    setAudioAnalysis(null);
    setMatchResult(null);
    try {
      const w = await api.audioWaveform(file);
      setWaveData(w);
      setStartSec(Math.min(3.0, Math.max(0, w.durationSec * 0.05)));
      setDurationSec(Math.min(10.0, Math.max(3.0, w.durationSec)));
      setIrName(file.name.replace(/\.[^.]+$/, "").slice(0, 10) || "CabMatch");
      showToast(`${w.filename} (${w.durationSec}s)`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setWaveLoading(false);
    }
  }

  async function handleAnalyzeAudio() {
    if (!waveData?.sourcePath) return;
    setAnalyzing(true);
    try {
      const res = await api.analyzeAudioPath({
        sourcePath: waveData.sourcePath,
        startSec,
        durationSec,
        isolateGuitar,
      });
      setAudioAnalysis(res);
      showToast(`BPM: ${res.analysis.estimatedBpm} • ${res.analysis.estimatedGainStyle}`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleBuildCabMatch(alsoUpload) {
    if (!audioAnalysis?.clipWavPath) return;
    try {
      const res = await api.buildMatchEq({
        targetClipPath: audioAnalysis.clipWavPath,
        cloPath: namJob?.cloPath || null,
        strength: Number(matchStrength),
        irName,
        uploadToSlot: alsoUpload ? Number(irSlot) : null,
      });
      setMatchResult(res);
      showToast(alsoUpload ? `User IR ${irSlot + 1}: ${res.uploadResult || "OK"}` : "Studio Cab Match IR exported");
      if (alsoUpload && connected) refreshDeviceState();
    } catch (err) {
      showToast(err.message, true);
    }
  }

  // ---- NAM & TONE3000 ----
  function pollNamJob(jobId) {
    const timer = setInterval(async () => {
      try {
        const st = await api.jobStatus(jobId);
        setNamJob(st);
        if (st.status === "done" || st.status === "error") {
          clearInterval(timer);
          if (st.status === "done") {
            showToast(st.uploadResult ? `Clone uploaded: ${st.uploadResult}` : "NAM converted to .clo");
            if (st.uploadResult && connected) refreshDeviceState();
          } else {
            showToast(st.error || "Conversion failed", true);
          }
        }
      } catch {
        clearInterval(timer);
      }
    }, 650);
  }

  async function handleConvertNam(namPath, nameStr, alsoUpload) {
    try {
      const { jobId } = await api.convertNam({
        namPath,
        uploadToSlot: alsoUpload ? Number(cloneSlot) : null,
        cloneName: (nameStr || cloneName).slice(0, 10),
      });
      setNamJob({ status: "running", stage: "Starting...", progress: 0.05 });
      pollNamJob(jobId);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleFreeNamAction(item, alsoUpload) {
    try {
      showToast(`Downloading ${item.name}...`);
      const dl = await api.freeNamDownload(item.id);
      setNamInfo(dl);
      const shortName = item.brand.slice(0, 10);
      setCloneName(shortName);
      api.freeNamCatalog(browserSearch).then((d) => setFreeNams(d.items || []));
      await handleConvertNam(dl.path, shortName, alsoUpload);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleLocalNamUpload(file) {
    if (!file) return;
    try {
      const res = await api.uploadNamFile(file);
      setNamInfo(res);
      setCloneName(res.filename.replace(/\.nam$/i, "").slice(0, 10));
      showToast(`Loaded ${res.filename}`);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleSelectGuitar(guitar) {
    setActiveGuitarId(guitar.id);
    const label = `${guitar.name} (${guitar.pickup})`;
    setGuitarPickup(label);
    if (guitar.tuning) setGuitarTuning(guitar.tuning);
    try {
      await api.saveSettings({ activeGuitarId: guitar.id, guitars, defaultGuitarPickup: label });
      showToast(`${guitar.name} — ${guitar.pickup}`);
    } catch {}
    setGuitarModalOpen(false);
  }

  async function handleAddGuitar() {
    if (!newGuitarName.trim()) return;
    const item = {
      id: `g_${Date.now()}`,
      name: newGuitarName.trim(),
      pickup: newGuitarPickup.trim() || "Хамбакер",
      tuning: newGuitarTuning,
    };
    const next = [...guitars, item];
    setGuitars(next);
    setNewGuitarName("");
    await handleSelectGuitar(item);
    await api.saveSettings({ guitars: next, activeGuitarId: item.id, defaultGuitarPickup: `${item.name} (${item.pickup})` }).catch(() => {});
  }

  async function handleDeleteGuitar(id) {
    if (guitars.length <= 1) return;
    const next = guitars.filter((g) => g.id !== id);
    setGuitars(next);
    const nextActive = id === activeGuitarId ? next[0] : next.find((g) => g.id === activeGuitarId) || next[0];
    setActiveGuitarId(nextActive.id);
    const label = `${nextActive.name} (${nextActive.pickup})`;
    setGuitarPickup(label);
    await api.saveSettings({ guitars: next, activeGuitarId: nextActive.id, defaultGuitarPickup: label }).catch(() => {});
  }

  async function handleLoadT3kToneById(rawInput) {
    const cleaned = String(rawInput || "").trim();
    if (!cleaned) return;
    const match = cleaned.match(/tones\/(\d+)/i) || cleaned.match(/(\d+)/);
    const toneId = match ? match[1] : cleaned;
    setT3kBusy(true);
    try {
      const detail = await api.t3kToneDetail(toneId);
      setT3kSelectedTone(detail);
      showToast(`TONE3000: ${detail.tone?.title || detail.tone?.name || toneId} (${(detail.models || []).length} models)`);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setT3kBusy(false);
    }
  }

  async function handleT3kOAuth(prompt = null) {
    try {
      await api.saveSettings({ tone3000PublishableKey: settings.tone3000PublishableKey });
      await api.t3kAuthStart({ prompt, gears: prompt ? "amp_amp-cab_full-rig" : null });
      showToast(prompt === "select_tone" ? "Выбери нужный тон на tone3000.com — он сразу появится здесь" : "Откроется браузер для входа в TONE3000");
      const startAt = lastSeenToneAt.current;
      const poll = setInterval(async () => {
        try {
          const st = await api.t3kStatus();
          setT3kStatus(st);
          if (st.signedIn) {
            setSettings((p) => ({ ...p, tone3000SignedIn: true }));
          }
          if (prompt === "select_tone" && st.lastSelectedToneId && st.lastSelectedToneAt > startAt) {
            lastSeenToneAt.current = st.lastSelectedToneAt;
            clearInterval(poll);
            await handleLoadT3kToneById(st.lastSelectedToneId);
          } else if (!prompt && st.signedIn) {
            clearInterval(poll);
            showToast(t("t3kSignedIn"));
          }
        } catch {
          clearInterval(poll);
        }
      }, 1500);
      setTimeout(() => clearInterval(poll), 180000);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleT3kSearch() {
    setT3kBusy(true);
    try {
      const res = await api.t3kSearch(t3kQuery);
      setT3kResults(res.items || []);
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setT3kBusy(false);
    }
  }

  async function handleT3kImportModel(toneTitle, model, alsoUpload) {
    try {
      const url = model.model_url || model.url;
      if (!url) return showToast("У этой модели нет прямой ссылки .nam", true);
      const modelLabel = model.name || toneTitle || "T3K";
      showToast(`Скачиваем ${modelLabel}...`);
      const dl = await api.t3kDownload(url, `${modelLabel}.nam`);
      setNamInfo(dl);
      const shortName = modelLabel.replace(/[^A-Za-z0-9 ]/g, "").slice(0, 10).trim() || "T3K Amp";
      setCloneName(shortName);
      await handleConvertNam(dl.path, shortName, alsoUpload);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleSaveEditedPreset() {
    if (!editingPreset) return;
    try {
      const { _file, ...cleanRecipe } = editingPreset;
      const res = await api.updateRecipe(_file || null, cleanRecipe);
      setRecipes(res.recipes || []);
      setEditingPreset(null);
      showToast(`Пресет «${cleanRecipe.name}» сохранён`);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  // ---- Recipes ----
  async function handleApplyRecipe(rec) {
    if (!connected) return showToast(t("connectPrompt"), true);
    setApplyingRecipe(true);
    try {
      const res = await api.applyRecipe(rec);
      if (res.liveState) setLiveState(res.liveState);
      showToast(`Loaded "${rec.name}" -> Pocket Master`);
      refreshDeviceState();
    } catch (err) {
      showToast(err.message, true);
    } finally {
      setApplyingRecipe(false);
    }
  }

  async function handleNormalizeVolumes() {
    try {
      const res = await api.normalizeVolumes(72);
      setRecipes(res.recipes || []);
      showToast(t("volumesNormalized"));
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleDeleteRecipe(filename) {
    if (!filename) return;
    try {
      await api.deleteRecipe(filename);
      const rlist = await api.recipes();
      setRecipes(rlist.recipes || []);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleImportRecipeJson(file) {
    if (!file) return;
    try {
      const parsed = JSON.parse(await file.text());
      await api.saveRecipe(parsed);
      const rlist = await api.recipes();
      setRecipes(rlist.recipes || []);
      showToast(`Imported ${parsed.name || file.name}`);
    } catch (err) {
      showToast(err.message, true);
    }
  }

  // ---- Settings ----
  async function handleSaveSettings() {
    try {
      const payload = {
        ...settings,
        theme,
        lang,
        defaultGuitarPickup: guitarPickup,
      };
      if (geminiKeyInput.trim()) payload.geminiApiKey = geminiKeyInput.trim();
      if (openaiKeyInput.trim()) payload.openaiApiKey = openaiKeyInput.trim();
      const updated = await api.saveSettings(payload);
      setSettings(updated);
      setGeminiKeyInput("");
      setOpenaiKeyInput("");
      api.t3kStatus().then(setT3kStatus).catch(() => {});
      showToast(t("settingsSaved"));
    } catch (err) {
      showToast(err.message, true);
    }
  }

  async function handleCheckOllama() {
    try {
      await api.saveSettings({ ollamaUrl: settings.ollamaUrl });
      const st = await api.aiStatus();
      setOllamaInfo(st.ollama);
      if (st.ollama?.available && st.ollama.models?.length) {
        setSettings((prev) => ({ ...prev, ollamaModel: st.ollama.models[0] }));
        showToast(`${t("ollamaFound")}: ${st.ollama.models.join(", ")}`);
      } else {
        showToast(t("ollamaNotFound"), true);
      }
    } catch (err) {
      showToast(err.message, true);
    }
  }

  const origin = typeof window !== "undefined" && window.location.origin.startsWith("http")
    ? window.location.origin
    : "http://127.0.0.1:8742";
  const mcpSnippet = getMcpConfigSnippet(mcpClient, origin);

  function copyMcpConfig() {
    navigator.clipboard?.writeText(mcpSnippet);
    setCopiedMcp(true);
    showToast(t("mcpCopied"));
    setTimeout(() => setCopiedMcp(false), 2000);
  }

  // Derived board
  const chainList = liveState?.chainOrder || DEFAULT_CHAIN;
  const activeModKey = selectedMod === "AMP" && liveState?.isCloneMode ? "Clone" : selectedMod;
  const modState = liveState?.modules?.[activeModKey];
  const modCatalog = catalog?.[activeModKey];
  const selectedFxMeta = useMemo(
    () => modCatalog?.effects?.find((e) => e.id === modState?.effectId) || null,
    [modCatalog, modState]
  );

  const filteredRecipes = useMemo(() => {
    const q = recipeSearch.trim().toLowerCase();
    return recipes.filter((r) => {
      if (recipeFilter === "nam" && r.ampMode !== "clone") return false;
      if (recipeFilter === "factory" && r.ampMode !== "factory") return false;
      if (recipeFilter === "clean" && !`${r.name} ${r.song} ${r.notes}`.toLowerCase().match(/clean|чист|jazz 120/)) return false;
      if (!q) return true;
      return `${r.artist} ${r.song} ${r.name} ${r.notes}`.toLowerCase().includes(q);
    });
  }, [recipes, recipeSearch, recipeFilter]);

  const pmAllEffects = useMemo(() => {
    if (!catalog) return [];
    const q = browserSearch.trim().toLowerCase();
    const rows = [];
    for (const modName of ["NR", "FX1", "DRV", "AMP", "IR", "EQ", "FX2", "DLY", "RVB"]) {
      if (pmModFilter !== "ALL" && pmModFilter !== modName) continue;
      for (const fx of catalog[modName]?.effects || []) {
        const hay = `${modName} ${fx.name} ${fx.prototype || ""} ${fx.guide?.[lang] || ""}`.toLowerCase();
        if (q && !hay.includes(q)) continue;
        rows.push({ modName, ...fx });
      }
    }
    return rows;
  }, [catalog, browserSearch, pmModFilter, lang]);

  const pageMeta = {
    board: [t("boardTitle"), t("boardSubtitle")],
    song: [t("songTitle"), t("songSubtitle")],
    browser: [t("browserTitle"), t("browserSubtitle")],
    recipes: [t("recipesTitle"), t("recipesSubtitle")],
    settings: [t("settingsTitle"), t("settingsSubtitle")],
  }[tab];

  return (
    <div className="v3-shell">
      {/* ================= SIDEBAR ================= */}
      <aside className="v3-sidebar">
        <div>
          <div className="brand-header">
            <div className="brand-mark">PM</div>
            <div>
              <div className="brand-title">TONE STUDIO</div>
              <div className="brand-sub">{t("appSub")}</div>
            </div>
          </div>

          <div className="hw-card">
            <div className="hw-head">
              <div className="hw-state">
                <span className={`status-dot ${connected ? "on" : ""}`} />
                <span>{connected ? t("connected") : t("disconnected")}</span>
              </div>
              {connected && <span className="badge badge-success">USB</span>}
            </div>
            <div className="hw-device-name">
              {connected ? connInfo?.inputPort || "Pocket Master" : "Sonicake Pocket Master"}
            </div>
            <div className="hw-btn-row">
              {!connected ? (
                <button className="btn btn-primary btn-sm" style={{ flex: 1 }} onClick={handleConnect}>
                  <Plug size={13} strokeWidth={2} /> {t("connectUsb")}
                </button>
              ) : (
                <>
                  <button className="btn btn-sm" style={{ flex: 1 }} onClick={refreshDeviceState}>
                    <RefreshCw size={12} /> {t("sync")}
                  </button>
                  <button className="btn btn-sm" onClick={handleDisconnect} title={t("disconnect")}>
                    <Power size={12} />
                  </button>
                </>
              )}
            </div>
          </div>

          <nav className="nav-stack">
            <button className={`nav-btn ${tab === "board" ? "active" : ""}`} onClick={() => setTab("board")}>
              <span className="nav-btn-left"><Sliders size={15} strokeWidth={1.8} /> {t("navBoard")}</span>
            </button>
            <button className={`nav-btn ${tab === "song" ? "active" : ""}`} onClick={() => setTab("song")}>
              <span className="nav-btn-left"><Music size={15} strokeWidth={1.8} /> {t("navSong")}</span>
            </button>
            <button className={`nav-btn ${tab === "browser" ? "active" : ""}`} onClick={() => setTab("browser")}>
              <span className="nav-btn-left"><Compass size={15} strokeWidth={1.8} /> {t("navBrowser")}</span>
            </button>
            <button className={`nav-btn ${tab === "recipes" ? "active" : ""}`} onClick={() => setTab("recipes")}>
              <span className="nav-btn-left"><FolderOpen size={15} strokeWidth={1.8} /> {t("navRecipes")}</span>
              <span className="nav-count">{recipes.length}</span>
            </button>
            <button className={`nav-btn ${tab === "settings" ? "active" : ""}`} onClick={() => setTab("settings")}>
              <span className="nav-btn-left"><Bot size={15} strokeWidth={1.8} /> {t("navSettings")}</span>
            </button>
          </nav>
        </div>

        <div className="sidebar-foot">
          <div>
            <div className="micro-lbl">{t("themeLabel")}</div>
            <div className="seg-group">
              <button className={`seg-item ${theme === "dark" ? "active" : ""}`} onClick={() => setTheme("dark")}>
                <Moon size={12} /> {t("themeDark")}
              </button>
              <button className={`seg-item ${theme === "light" ? "active" : ""}`} onClick={() => setTheme("light")}>
                <Sun size={12} /> {t("themeLight")}
              </button>
            </div>
          </div>

          <div>
            <div className="micro-lbl">{t("langLabel")}</div>
            <div className="seg-group">
              {["ru", "de", "en"].map((code) => (
                <button
                  key={code}
                  className={`seg-item ${lang === code ? "active" : ""}`}
                  onClick={() => setLang(code)}
                >
                  {code.toUpperCase()}
                </button>
              ))}
            </div>
          </div>
        </div>
      </aside>

      {/* ================= MAIN WORKSPACE ================= */}
      <div className="v3-main">
        <header className="v3-topbar">
          <div>
            <h1 className="page-h1">{pageMeta[0]}</h1>
            <p className="page-sub">{pageMeta[1]}</p>
          </div>
          <div className="row">
            <button className="guitar-btn" onClick={() => setGuitarModalOpen(true)} title={t("myGuitarsTitle")}>
              <Guitar size={14} color="var(--accent)" />
              <span>{guitarPickup}</span>
              <ChevronDown size={13} color="var(--muted)" />
            </button>
            {connected && (
              <button className="btn btn-primary" onClick={() => setSaveModalOpen(true)}>
                <Save size={13} /> {t("saveToPedal")}
              </button>
            )}
          </div>
        </header>

        <div className="v3-content">
          {/* ================= TAB 1: SIGNAL CHAIN RACK ================= */}
          {tab === "board" && (
            <>
              <div className="card" style={{ padding: "12px 16px" }}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div className="row">
                    <span className="micro-lbl" style={{ margin: 0 }}>{t("presetLabel")}</span>
                    <select
                      className="select"
                      style={{ minWidth: 190 }}
                      value={selectedPresetLabel}
                      onChange={(e) => handleSelectPreset(e.target.value)}
                      disabled={!connected}
                    >
                      {Array.from({ length: 50 }, (_, i) => {
                        const lbl = `P${String(i + 1).padStart(2, "0")}`;
                        return <option key={lbl} value={lbl}>{lbl} {presetNames[lbl] ? `— ${presetNames[lbl]}` : ""}</option>;
                      })}
                      {Array.from({ length: 50 }, (_, i) => {
                        const lbl = `F${String(i + 1).padStart(2, "0")}`;
                        return <option key={lbl} value={lbl}>{lbl} {presetNames[lbl] ? `— ${presetNames[lbl]}` : ""}</option>;
                      })}
                    </select>

                    <div className="seg-group" style={{ width: 200 }}>
                      <button
                        className={`seg-item ${!liveState?.isCloneMode ? "active" : ""}`}
                        onClick={() => toggleAmpMode(false)}
                        disabled={!connected}
                      >
                        Factory AMP
                      </button>
                      <button
                        className={`seg-item ${liveState?.isCloneMode ? "active" : ""}`}
                        onClick={() => toggleAmpMode(true)}
                        disabled={!connected}
                      >
                        NAM Clone
                      </button>
                    </div>
                  </div>

                  <div className="row">
                    <span className="micro-lbl" style={{ margin: 0 }}>{t("dropTune")}</span>
                    <div className="row" style={{ gap: 4 }}>
                      {DROP_OPTIONS.map((opt) => (
                        <button
                          key={opt.st}
                          className={`btn btn-sm ${dropSemitones === opt.st ? "btn-primary" : ""}`}
                          disabled={!connected}
                          onClick={() => handleDropTune(opt.st)}
                        >
                          {opt.label}
                        </button>
                      ))}
                    </div>

                    <div className="row" style={{ gap: 6, marginLeft: 8 }}>
                      <span className="micro-lbl" style={{ margin: 0 }}>VOL</span>
                      <input
                        type="number"
                        className="input"
                        style={{ width: 58, padding: "5px 7px" }}
                        min={0}
                        max={100}
                        disabled={!connected}
                        value={liveState?.presetVolume ?? 72}
                        onChange={(e) => {
                          const v = Number(e.target.value);
                          setLiveState((p) => (p ? { ...p, presetVolume: v } : p));
                          api.setVolume(v).catch(() => {});
                        }}
                      />
                      <span className="micro-lbl" style={{ margin: 0 }}>BPM</span>
                      <input
                        type="number"
                        className="input"
                        style={{ width: 62, padding: "5px 7px" }}
                        min={40}
                        max={260}
                        disabled={!connected}
                        value={liveState?.presetBpm ?? 120}
                        onChange={(e) => {
                          const v = Number(e.target.value);
                          setLiveState((p) => (p ? { ...p, presetBpm: v } : p));
                          api.setBpm(v).catch(() => {});
                        }}
                      />
                    </div>
                  </div>
                </div>
              </div>

              {/* PRECISION STUDIO SIGNAL BUS & 9 MACHINED MODULES */}
              <div className="signal-rack">
                <div className="rack-header">
                  <div className="row" style={{ gap: 8 }}>
                    <span className="badge badge-success">INPUT</span>
                    <span style={{ fontSize: 11.5, color: "var(--muted)" }}>{t("boardHint")}</span>
                  </div>
                  <span className="badge badge-accent">OUTPUT STEREO</span>
                </div>

                <div className="rack-stage">
                  {/* Continuous illuminated hardware conduit rail */}
                  <span className="signal-bus-rail">
                    <span className="signal-bus-glow" />
                  </span>

                  {chainList.map((modName, idx) => {
                    const effectiveKey = modName === "AMP" && liveState?.isCloneMode ? "Clone" : modName;
                    const st = liveState?.modules?.[effectiveKey];
                    const isOn = modName === "AMP" && liveState?.isCloneMode ? true : Boolean(st?.enabled);
                    const isSel = selectedMod === modName;
                    const color = MODULE_COLORS[effectiveKey] || "#ff5500";
                    let fxLabel = st?.effectName || "—";
                    if (effectiveKey === "Clone" && st?.effectId) {
                      const slotIdx = st.effectId - 901;
                      if (userClones[slotIdx] && userClones[slotIdx] !== "Empty") fxLabel = userClones[slotIdx];
                    }
                    if (modName === "IR" && st?.effectId >= 416) {
                      const slotIdx = st.effectId - 416;
                      if (userIRs[slotIdx]) fxLabel = userIRs[slotIdx];
                    }
                    const firstParam = Object.entries(st?.params || {})[0];
                    const metaText = firstParam ? `${firstParam[0]} ${firstParam[1].value}` : `SLOT 0${idx + 1}`;

                    return (
                      <div
                        key={modName}
                        className={`fx-module ${isSel ? "selected" : ""} ${!isOn ? "bypassed" : ""}`}
                        onClick={() => setSelectedMod(modName)}
                      >
                        <div>
                          <div
                            className="fx-led-bar"
                            style={{
                              background: isOn ? color : "var(--border-strong)",
                              boxShadow: isOn ? `0 0 12px ${color}` : "none",
                            }}
                          />
                          <div className="fx-mod-top">
                            <span className="fx-mod-code" style={{ color: isOn ? color : "var(--muted)" }}>
                              {effectiveKey === "Clone" ? "CLONE" : modName}
                            </span>
                            {effectiveKey !== "Clone" && (
                              <button
                                className={`fx-power-btn ${isOn ? "on" : ""}`}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  toggleModule(modName, !isOn);
                                }}
                                title={isOn ? t("enabled") : t("bypassed")}
                              >
                                <span
                                  className="fx-power-knob"
                                  style={isOn ? { background: color, boxShadow: `0 0 6px ${color}` } : undefined}
                                />
                              </button>
                            )}
                          </div>
                          <div className="fx-mod-name" title={fxLabel}>{fxLabel}</div>
                          <div className="fx-mod-meta">{metaText}</div>
                        </div>

                        <div className="fx-mod-foot">
                          <span>0{idx + 1}</span>
                          <span>{isOn ? "ON" : "OFF"}</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* HARDWARE FACEPLATE INSPECTOR + GUIDE */}
              {!connected ? (
                <div className="card" style={{ textAlign: "center", padding: "38px 20px" }}>
                  <Plug size={28} color="var(--accent)" style={{ marginBottom: 10 }} />
                  <div style={{ fontSize: 14, fontWeight: 800, marginBottom: 6 }}>{t("disconnected")}</div>
                  <p className="section-sub" style={{ maxWidth: 500, margin: "0 auto 16px" }}>
                    {t("connectPrompt")}
                  </p>
                  <button className="btn btn-primary" onClick={handleConnect}>
                    <Plug size={14} /> {t("connectUsb")}
                  </button>
                </div>
              ) : (
                <div className="grid-inspector">
                  <div className="faceplate-card">
                    <div className="section-head" style={{ borderBottom: "1px solid var(--border)", paddingBottom: 14 }}>
                      <div className="row">
                        <span
                          className="badge"
                          style={{ color: MODULE_COLORS[activeModKey], borderColor: MODULE_COLORS[activeModKey] }}
                        >
                          {activeModKey}
                        </span>
                        <div>
                          <h2 className="section-title">{modState?.effectName || activeModKey}</h2>
                          <p className="section-sub">
                            {t("prototypeLabel")}: <strong>{selectedFxMeta?.prototype || modState?.effectName || "—"}</strong>
                          </p>
                        </div>
                      </div>

                      <div className="row">
                        {modCatalog?.effects?.length > 1 && (
                          <select
                            className="select"
                            value={modState?.effectId || ""}
                            onChange={(e) => changeEffect(activeModKey, e.target.value)}
                          >
                            {modCatalog.effects.map((fx) => {
                              let lbl = fx.name;
                              if (activeModKey === "Clone") lbl = `${fx.name} (${userClones[fx.id - 901] || "Empty"})`;
                              else if (activeModKey === "IR" && fx.id >= 416) lbl = `${fx.name} (${userIRs[fx.id - 416] || ""})`;
                              return <option key={fx.id} value={fx.id}>{lbl}</option>;
                            })}
                          </select>
                        )}
                        {activeModKey !== "Clone" && (
                          <button
                            className={`btn btn-sm ${modState?.enabled ? "btn-success" : ""}`}
                            onClick={() => toggleModule(activeModKey, !modState?.enabled)}
                          >
                            {modState?.enabled ? t("enabled") : t("bypassed")}
                          </button>
                        )}
                      </div>
                    </div>

                    {activeModKey === "EQ" ? (
                      <GraphicEqFaders
                        params={modState?.params || {}}
                        color={MODULE_COLORS.EQ}
                        onChange={(pName, val) => updateLocalParam(activeModKey, pName, val)}
                        onCommit={(pName, val) => commitParam(activeModKey, pName, val, modState.effectId)}
                      />
                    ) : (
                      <div className="knobs-row">
                        {Object.entries(modState?.params || {}).map(([pName, pSpec]) => (
                          <RotaryKnob
                            key={pName}
                            label={pName}
                            value={pSpec.value}
                            min={pSpec.min}
                            max={pSpec.max}
                            step={pSpec.step}
                            color={MODULE_COLORS[activeModKey] || "var(--accent)"}
                            onChange={(val) => updateLocalParam(activeModKey, pName, val)}
                            onCommit={(val) => commitParam(activeModKey, pName, val, modState.effectId)}
                          />
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="card" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 14 }}>
                    <div style={{ display: "flex", flexDirection: "column", gap: 11 }}>
                      <div className="section-title" style={{ color: "var(--accent)" }}>
                        <Lightbulb size={15} /> {t("whatDoesItDo")}
                      </div>
                      <div style={{ fontSize: 13, fontWeight: 700 }}>
                        {modCatalog?.guide?.[lang]?.role || activeModKey}
                      </div>
                      <p style={{ margin: 0, fontSize: 12.5, lineHeight: 1.55, color: "var(--text-soft)" }}>
                        {selectedFxMeta?.guide?.[lang] || modCatalog?.guide?.[lang]?.desc || ""}
                      </p>
                      <div className="info-box">
                        <div className="micro-lbl" style={{ color: "var(--text)" }}>{t("studioTip")}</div>
                        <div>{modCatalog?.guide?.[lang]?.tip || ""}</div>
                      </div>
                    </div>

                    <button
                      className="btn"
                      onClick={() => {
                        setBrowserSub("pm");
                        setPmModFilter(activeModKey === "Clone" ? "AMP" : activeModKey);
                        setTab("browser");
                      }}
                    >
                      <Compass size={13} /> {t("browseCategory")}
                    </button>
                  </div>
                </div>
              )}
            </>
          )}

          {/* ================= TAB 2: SONG TONE MATCH ================= */}
          {tab === "song" && (
            <div className="grid-2">
              <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                <div className="section-head" style={{ marginBottom: 0 }}>
                  <div>
                    <h2 className="section-title"><Sparkles size={15} color="var(--accent)" /> {t("byNameTitle")}</h2>
                    <p className="section-sub">{t("byNameSub")}</p>
                  </div>
                  <span className="badge badge-accent">{settings.aiProvider}</span>
                </div>

                <input
                  className="input"
                  value={songQuery}
                  onChange={(e) => setSongQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleAiGenerate()}
                  placeholder={t("songPlaceholder")}
                />

                <div className="grid-2" style={{ gap: 10 }}>
                  <div>
                    <div className="micro-lbl">{t("pickupLabel")}</div>
                    <input
                      className="input"
                      style={{ width: "100%" }}
                      value={guitarPickup}
                      onChange={(e) => setGuitarPickup(e.target.value)}
                    />
                  </div>
                  <div>
                    <div className="micro-lbl">{t("tuningLabel")}</div>
                    <select
                      className="select"
                      style={{ width: "100%" }}
                      value={guitarTuning}
                      onChange={(e) => setGuitarTuning(e.target.value)}
                    >
                      <option>E Standard</option>
                      <option>Drop D</option>
                      <option>D Standard</option>
                      <option>Drop C#</option>
                      <option>Drop C</option>
                      <option>C Standard</option>
                    </select>
                  </div>
                </div>

                <button
                  className="btn btn-primary"
                  disabled={!songQuery.trim() || aiGenerating}
                  onClick={handleAiGenerate}
                >
                  <Sparkles size={14} /> {aiGenerating ? t("generating") : t("generatePreset")}
                </button>

                {generatedResult?.recipe && (
                  <div className="info-box" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <strong>{generatedResult.recipe.artist} — {generatedResult.recipe.song}</strong>
                      <span className="badge badge-info">{generatedResult.engine}</span>
                    </div>
                    <div>{generatedResult.recipe.notes}</div>
                    <div className="row">
                      {Object.entries(generatedResult.recipe.modules || {})
                        .filter(([, cfg]) => cfg.enabled)
                        .map(([m, cfg]) => (
                          <span key={m} className="badge">{m}: {cfg.effect || "ON"}</span>
                        ))}
                    </div>
                    <button
                      className="btn btn-primary"
                      disabled={!connected || applyingRecipe}
                      onClick={() => handleApplyRecipe(generatedResult.recipe)}
                    >
                      <Upload size={13} /> {t("applyGenerated")}
                    </button>
                  </div>
                )}
              </div>

              <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                <div className="section-head" style={{ marginBottom: 0 }}>
                  <div>
                    <h2 className="section-title"><Waves size={15} color="var(--info)" /> {t("byAudioTitle")}</h2>
                    <p className="section-sub">{t("byAudioSub")}</p>
                  </div>
                </div>

                <label className="btn" style={{ justifyContent: "center", padding: "12px 16px", borderStyle: "dashed" }}>
                  <Upload size={14} />
                  <span>{waveLoading ? t("loadingWave") : waveData ? `${waveData.filename} (${waveData.durationSec}s)` : t("dropAudio")}</span>
                  <input
                    type="file"
                    accept=".wav,.mp3,.m4a,.flac,.ogg,.mp4"
                    style={{ display: "none" }}
                    onChange={(e) => handleAudioFileSelect(e.target.files?.[0])}
                  />
                </label>

                {waveData && (
                  <>
                    <div className="section-sub" style={{ margin: 0 }}>{t("waveHint")}</div>
                    <WaveformPicker
                      peaks={waveData.peaks}
                      durationSec={waveData.durationSec}
                      startSec={startSec}
                      windowSec={durationSec}
                      theme={theme}
                      onChangeSelection={(s, d) => {
                        setStartSec(s);
                        setDurationSec(d);
                      }}
                    />

                    <div className="row" style={{ justifyContent: "space-between" }}>
                      <div className="row">
                        <span className="micro-lbl" style={{ margin: 0 }}>{t("startSec")}</span>
                        <input type="number" className="input" style={{ width: 66 }} step={0.5} value={startSec} onChange={(e) => setStartSec(Number(e.target.value))} />
                        <span className="micro-lbl" style={{ margin: 0 }}>{t("durationSec")}</span>
                        <input type="number" className="input" style={{ width: 62 }} min={2} max={30} step={0.5} value={durationSec} onChange={(e) => setDurationSec(Number(e.target.value))} />
                      </div>
                      <label className="row" style={{ fontSize: 12, cursor: "pointer" }}>
                        <input type="checkbox" checked={isolateGuitar} onChange={(e) => setIsolateGuitar(e.target.checked)} />
                        <span>{t("isolateGuitar")}</span>
                      </label>
                    </div>

                    <button className="btn btn-primary" disabled={analyzing} onClick={handleAnalyzeAudio}>
                      <Activity size={14} /> {analyzing ? t("analyzing") : t("analyzeSlice")}
                    </button>
                  </>
                )}

                {audioAnalysis && (
                  <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    <audio controls src={audioAnalysis.clipPreviewUrl} style={{ width: "100%", height: 34 }} />
                    <div className="row">
                      <span className="badge badge-accent">BPM: {audioAnalysis.analysis.estimatedBpm}</span>
                      <span className="badge badge-info">{audioAnalysis.analysis.estimatedGainStyle}</span>
                      <span className="badge">Centroid: {audioAnalysis.analysis.spectralCentroidHz} Hz</span>
                    </div>
                    <div className="bands-grid">
                      {Object.entries(audioAnalysis.analysis.bandsRelativeDb || {}).map(([band, db]) => (
                        <div key={band} className="band-cell">
                          <div className="band-val" style={{ color: db > 2 ? "var(--accent)" : "var(--text)" }}>
                            {db > 0 ? `+${db}` : db}
                          </div>
                          <div className="band-name">{band}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="info-box">
                  <div className="micro-lbl" style={{ color: "var(--text)" }}>{t("cabMatchTitle")}</div>
                  <div>{t("cabMatchExplain")}</div>
                </div>

                {audioAnalysis && (
                  <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    <div className="row">
                      <div style={{ flex: 1 }}>
                        <div className="micro-lbl">{t("matchStrength")}: {Math.round(matchStrength * 100)}%</div>
                        <input type="range" className="range-thin" min={0.2} max={1} step={0.05} value={matchStrength} onChange={(e) => setMatchStrength(Number(e.target.value))} />
                      </div>
                      <div>
                        <div className="micro-lbl">{t("targetIrSlot")}</div>
                        <select className="select" value={irSlot} onChange={(e) => setIrSlot(Number(e.target.value))}>
                          {[0, 1, 2, 3, 4].map((i) => <option key={i} value={i}>User IR {i + 1}</option>)}
                        </select>
                      </div>
                      <div>
                        <div className="micro-lbl">{t("irNameLabel")}</div>
                        <input className="input" style={{ width: 108 }} maxLength={10} value={irName} onChange={(e) => setIrName(e.target.value)} />
                      </div>
                    </div>
                    <div className="row">
                      <button className="btn" onClick={() => handleBuildCabMatch(false)}>{t("buildOnly")}</button>
                      <button className="btn btn-info" style={{ flex: 1 }} disabled={!connected} onClick={() => handleBuildCabMatch(true)}>
                        <Upload size={13} /> {t("buildAndUpload")}
                      </button>
                    </div>
                    {matchResult && <span className="badge badge-success">512 taps • 44.1 kHz • {matchResult.uploadResult || "Saved"}</span>}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ================= TAB 3: NAM & FX BROWSER ================= */}
          {tab === "browser" && (
            <>
              <div className="card" style={{ padding: "12px 16px" }}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div className="seg-group" style={{ width: 640, maxWidth: "100%" }}>
                    <button className={`seg-item ${browserSub === "free" ? "active" : ""}`} onClick={() => setBrowserSub("free")}>{t("subFreeNam")}</button>
                    <button className={`seg-item ${browserSub === "t3k" ? "active" : ""}`} onClick={() => setBrowserSub("t3k")}>{t("subTone3000")}</button>
                    <button className={`seg-item ${browserSub === "pm" ? "active" : ""}`} onClick={() => setBrowserSub("pm")}>{t("subPmFx")}</button>
                  </div>

                  <div style={{ position: "relative" }}>
                    <input
                      className="input"
                      style={{ paddingLeft: 30, width: 240 }}
                      value={browserSearch}
                      onChange={(e) => {
                        setBrowserSearch(e.target.value);
                        if (browserSub === "free") api.freeNamCatalog(e.target.value).then((d) => setFreeNams(d.items || []));
                      }}
                      placeholder={t("searchPlaceholder")}
                    />
                    <Search size={13} style={{ position: "absolute", left: 10, top: 10, color: "var(--muted)" }} />
                  </div>
                </div>
              </div>

              {(namJob || namInfo) && browserSub !== "pm" && (
                <div className="card">
                  <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                    <div className="row">
                      <Cpu size={15} color="var(--accent)" />
                      <strong>{namInfo?.filename || "NAM Converter"}</strong>
                      {namJob?.status === "running" && <span className="badge badge-accent">{namJob.stage}</span>}
                      {namJob?.status === "done" && <span className="badge badge-success">READY</span>}
                    </div>
                    <div className="row">
                      <span className="micro-lbl" style={{ margin: 0 }}>{t("cloneSlotLabel")}</span>
                      <select className="select" value={cloneSlot} onChange={(e) => setCloneSlot(Number(e.target.value))}>
                        {[0, 1, 2, 3, 4].map((i) => <option key={i} value={i}>Clone {i + 1} ({userClones[i] || "Empty"})</option>)}
                      </select>
                      <input className="input" style={{ width: 108 }} maxLength={10} value={cloneName} onChange={(e) => setCloneName(e.target.value)} />
                      {namInfo && (
                        <button
                          className="btn btn-primary btn-sm"
                          disabled={!connected || namJob?.status === "running"}
                          onClick={() => handleConvertNam(namInfo.path, cloneName, true)}
                        >
                          <Upload size={12} /> {t("convertAndUpload")}
                        </button>
                      )}
                    </div>
                  </div>
                  {namJob?.status === "running" && (
                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: `${Math.round((namJob.progress || 0.1) * 100)}%` }} />
                    </div>
                  )}
                  {namJob?.previewUrl && <audio controls src={namJob.previewUrl} style={{ width: "100%", height: 34, marginTop: 8 }} />}
                </div>
              )}

              {browserSub === "free" && (
                <div className="grid-3">
                  {freeNams.map((item) => (
                    <div key={item.id} className="recipe-card">
                      <div>
                        <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
                          <span className="recipe-artist">{item.brand}</span>
                          <span className={`badge ${item.isFullRig ? "badge-accent" : "badge-info"}`}>
                            {item.isFullRig ? "Full Rig" : "Amp Only (IR ON)"}
                          </span>
                        </div>
                        <div className="recipe-song" style={{ fontSize: 14 }}>{item.name}</div>
                        <div style={{ margin: "7px 0 8px" }}><span className="badge">{item.style}</span></div>
                        <p className="recipe-notes">{item.description?.[lang] || item.description?.en}</p>
                      </div>
                      <div className="row" style={{ borderTop: "1px solid var(--border)", paddingTop: 10 }}>
                        <button
                          className="btn btn-sm"
                          style={{ flex: 1 }}
                          disabled={namJob?.status === "running"}
                          onClick={() => handleFreeNamAction(item, false)}
                        >
                          <Download size={12} /> {t("downloadAndConvert")}
                        </button>
                        <button
                          className="btn btn-primary btn-sm"
                          disabled={!connected || namJob?.status === "running"}
                          onClick={() => handleFreeNamAction(item, true)}
                        >
                          <Upload size={12} /> Clone {cloneSlot + 1}
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {browserSub === "t3k" && (
                <div className="grid-2">
                  <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                    <h2 className="section-title"><Upload size={15} color="var(--accent)" /> {t("uploadLocalNam")}</h2>
                    <label className="btn" style={{ justifyContent: "center", padding: "18px", borderStyle: "dashed" }}>
                      <Upload size={14} /> .nam (WaveNet / Slimmable v0.7)
                      <input type="file" accept=".nam,.json" style={{ display: "none" }} onChange={(e) => handleLocalNamUpload(e.target.files?.[0])} />
                    </label>
                    {namInfo && (
                      <div className="info-box">
                        <strong>{namInfo.filename}</strong> • {namInfo.info?.architecture} • {namInfo.info?.sampleRate} Hz
                      </div>
                    )}
                  </div>

                  <div className="card" style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                    <div className="section-head" style={{ marginBottom: 0 }}>
                      <h2 className="section-title"><Search size={15} color="var(--accent)" /> TONE3000</h2>
                      {t3kStatus.signedIn && <span className="badge badge-success">{t("t3kSignedIn")}</span>}
                    </div>

                    {!t3kStatus.signedIn && (
                      <div className="info-box" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                        <div>{t("t3kAuthHint")}</div>
                        <div className="row">
                          <input
                            className="input"
                            style={{ flex: 1 }}
                            value={settings.tone3000PublishableKey || ""}
                            onChange={(e) => setSettings((p) => ({ ...p, tone3000PublishableKey: e.target.value }))}
                            placeholder="t3k_pub_..."
                          />
                          <button
                            className="btn btn-primary"
                            disabled={!settings.tone3000PublishableKey?.trim()}
                            onClick={() => handleT3kOAuth(null)}
                          >
                            <ExternalLink size={13} /> {t("t3kSignIn")}
                          </button>
                        </div>
                        <div style={{ fontSize: 11, color: "var(--muted)" }}>
                          {t("t3kRedirectHint")}{" "}
                          <code style={{ color: "var(--text)" }}>{origin}/api/tone3000/callback</code>
                        </div>
                      </div>
                    )}

                    <div className="row">
                      <input
                        className="input"
                        style={{ flex: 1 }}
                        value={t3kQuery}
                        onChange={(e) => setT3kQuery(e.target.value)}
                        onKeyDown={(e) => e.key === "Enter" && handleT3kSearch()}
                        placeholder="Soldano, Mesa Mark IIC+, Metallica..."
                      />
                      <button className="btn btn-primary" disabled={t3kBusy || !t3kStatus.signedIn} onClick={handleT3kSearch}>
                        <Search size={13} /> Search
                      </button>
                    </div>

                    {t3kStatus.hasPublishableKey && (
                      <div className="row">
                        <button className="btn btn-primary btn-sm" onClick={() => handleT3kOAuth("select_tone")}>
                          <ExternalLink size={12} /> {t("t3kPickTone")}
                        </button>
                        <input
                          className="input"
                          style={{ flex: 1 }}
                          value={t3kUrlInput}
                          onChange={(e) => setT3kUrlInput(e.target.value)}
                          onKeyDown={(e) => e.key === "Enter" && handleLoadT3kToneById(t3kUrlInput)}
                          placeholder={t("t3kUrlPlaceholder")}
                        />
                        <button className="btn btn-sm" disabled={t3kBusy || !t3kUrlInput.trim()} onClick={() => handleLoadT3kToneById(t3kUrlInput)}>
                          {t("t3kFetchUrl")}
                        </button>
                      </div>
                    )}

                    {/* Selected tone with downloadable NAM models */}
                    {t3kSelectedTone && (
                      <div className="info-box" style={{ display: "flex", flexDirection: "column", gap: 8, borderColor: "var(--accent)" }}>
                        <div className="row" style={{ justifyContent: "space-between" }}>
                          <div>
                            <div className="micro-lbl" style={{ color: "var(--accent)" }}>{t("t3kSelectedTitle")}</div>
                            <strong>{t3kSelectedTone.tone?.title || t3kSelectedTone.tone?.name}</strong>
                          </div>
                          <span className={`badge ${t3kSelectedTone.tone?.isFullRig ? "badge-accent" : "badge-info"}`}>
                            {t3kSelectedTone.tone?.isFullRig ? "Full Rig (IR OFF)" : "Amp Only (IR ON)"}
                          </span>
                        </div>
                        {(t3kSelectedTone.models || []).slice(0, 8).map((m, mi) => (
                          <div key={m.id || mi} className="row" style={{ justifyContent: "space-between", paddingTop: 6, borderTop: "1px solid var(--border)" }}>
                            <span style={{ fontSize: 12, fontWeight: 600 }}>{m.name || `Model #${mi + 1}`}</span>
                            <div className="row" style={{ gap: 6 }}>
                              <button
                                className="btn btn-sm"
                                disabled={namJob?.status === "running"}
                                onClick={() => handleT3kImportModel(t3kSelectedTone.tone?.title, m, false)}
                              >
                                <Download size={12} /> {t("t3kImportAndConvert")}
                              </button>
                              <button
                                className="btn btn-sm btn-primary"
                                disabled={!connected || namJob?.status === "running"}
                                onClick={() => handleT3kImportModel(t3kSelectedTone.tone?.title, m, true)}
                              >
                                <Upload size={12} /> {t("t3kImportAndUpload")} {cloneSlot + 1}
                              </button>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    <div style={{ display: "flex", flexDirection: "column", gap: 8, maxHeight: 320, overflowY: "auto" }}>
                      {t3kResults.map((tone, idx) => (
                        <div key={tone.id || idx} className="info-box row" style={{ justifyContent: "space-between" }}>
                          <div>
                            <strong>{tone.title || tone.name}</strong>
                            <div style={{ fontSize: 11, color: "var(--muted)" }}>
                              {tone.isFullRig ? "Full Rig (IR OFF)" : "Amp Only (IR ON)"}
                            </div>
                          </div>
                          <button className="btn btn-sm btn-primary" onClick={() => handleLoadT3kToneById(tone.id || tone.tone_id)}>
                            <Download size={12} /> {t("t3kFetchUrl")}
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {browserSub === "pm" && (
                <>
                  <div className="row" style={{ gap: 6 }}>
                    {["ALL", "NR", "FX1", "DRV", "AMP", "IR", "EQ", "FX2", "DLY", "RVB"].map((m) => (
                      <button key={m} className={`btn btn-sm ${pmModFilter === m ? "btn-primary" : ""}`} onClick={() => setPmModFilter(m)}>
                        {m}
                      </button>
                    ))}
                  </div>

                  <div className="grid-3">
                    {pmAllEffects.map((fx) => (
                      <div key={`${fx.modName}-${fx.id}`} className="recipe-card">
                        <div>
                          <div className="row" style={{ justifyContent: "space-between", marginBottom: 5 }}>
                            <span className="badge" style={{ color: MODULE_COLORS[fx.modName], borderColor: MODULE_COLORS[fx.modName] }}>
                              {fx.modName} • {fx.id}
                            </span>
                            <span style={{ fontSize: 11, color: "var(--muted)" }}>{fx.prototype}</span>
                          </div>
                          <div className="recipe-song" style={{ fontSize: 14 }}>{fx.name}</div>
                          <p className="recipe-notes" style={{ marginTop: 6 }}>{fx.guide?.[lang] || fx.description}</p>
                        </div>
                        <button
                          className="btn btn-sm"
                          disabled={!connected}
                          onClick={async () => {
                            await changeEffect(fx.modName, fx.id);
                            await toggleModule(fx.modName, true);
                            setSelectedMod(fx.modName);
                            setTab("board");
                          }}
                        >
                          {t("loadToBoard")}
                        </button>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </>
          )}

          {/* ================= TAB 4: PRESET LIBRARY ================= */}
          {tab === "recipes" && (
            <>
              <div className="card" style={{ padding: "12px 16px" }}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div className="row">
                    <div style={{ position: "relative" }}>
                      <input
                        className="input"
                        style={{ paddingLeft: 30, width: 230 }}
                        value={recipeSearch}
                        onChange={(e) => setRecipeSearch(e.target.value)}
                        placeholder={t("searchPlaceholder")}
                      />
                      <Search size={13} style={{ position: "absolute", left: 10, top: 10, color: "var(--muted)" }} />
                    </div>
                    {[
                      ["all", t("filterAll")],
                      ["nam", t("filterNam")],
                      ["factory", t("filterFactory")],
                      ["clean", t("filterClean")],
                    ].map(([k, lbl]) => (
                      <button key={k} className={`btn btn-sm ${recipeFilter === k ? "btn-primary" : ""}`} onClick={() => setRecipeFilter(k)}>
                        {lbl}
                      </button>
                    ))}
                  </div>

                  <div className="row">
                    <button className="btn btn-sm" onClick={handleNormalizeVolumes}>
                      <Volume2 size={13} /> {t("normalizeVols")}
                    </button>
                    <label className="btn btn-sm">
                      <Upload size={12} /> {t("importJson")}
                      <input type="file" accept=".json" style={{ display: "none" }} onChange={(e) => handleImportRecipeJson(e.target.files?.[0])} />
                    </label>
                    <button className="btn btn-sm" onClick={() => api.recipes().then((d) => setRecipes(d.recipes || []))}>
                      <RefreshCw size={12} /> {t("refresh")}
                    </button>
                  </div>
                </div>
              </div>

              {filteredRecipes.length === 0 ? (
                <div className="card" style={{ textAlign: "center", padding: 36 }}>
                  <p className="section-sub">{t("noRecipes")}</p>
                </div>
              ) : (
                <div className="grid-3">
                  {filteredRecipes.map((rec, idx) => (
                    <div key={rec._file || idx} className="recipe-card">
                      <div>
                        <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start" }}>
                          <div>
                            <div className="recipe-artist">{rec.artist || "Custom Rig"}</div>
                            <h3 className="recipe-song">{rec.song || rec.name}</h3>
                          </div>
                          {rec.saveToSlot && <span className="badge badge-accent">P{String(rec.saveToSlot).padStart(2, "0")}</span>}
                        </div>

                        <div className="row" style={{ margin: "10px 0", gap: 6 }}>
                          <span className={`badge ${rec.ampMode === "clone" ? "badge-accent" : "badge-success"}`}>
                            {rec.ampMode === "clone" ? `NAM: ${rec.nam?.cloneName || "Clone"}` : "Factory AMP"}
                          </span>
                          {rec.customIr && <span className="badge badge-info">IR: {rec.customIr.irName}</span>}
                          <span className="badge">VOL {rec.presetVolume ?? 72}</span>
                          {rec.presetBpm && <span className="badge">{rec.presetBpm} BPM</span>}
                        </div>

                        {rec.guitarPickup && (
                          <div className="row" style={{ gap: 5, fontSize: 11, color: "var(--muted)", marginBottom: 6 }}>
                            <Guitar size={12} /> <span>{rec.guitarPickup}</span>
                          </div>
                        )}
                        <p className="recipe-notes">{rec.notes}</p>
                      </div>

                      <div className="row" style={{ borderTop: "1px solid var(--border)", paddingTop: 10 }}>
                        <button
                          className="btn btn-primary"
                          style={{ flex: 1 }}
                          disabled={!connected || applyingRecipe}
                          onClick={() => handleApplyRecipe(rec)}
                        >
                          <Upload size={13} /> {applyingRecipe ? t("applying") : t("loadToPedal")}
                        </button>
                        <button
                          className="btn btn-sm"
                          title={t("editPreset")}
                          onClick={() => setEditingPreset(JSON.parse(JSON.stringify(rec)))}
                        >
                          <Pencil size={13} />
                        </button>
                        {rec._file && (
                          <button className="btn btn-ghost-danger btn-sm" title="Delete" onClick={() => handleDeleteRecipe(rec._file)}>
                            <Trash2 size={13} />
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}

          {/* ================= TAB 5: AI AGENTS (MCP), TONE3000 & SETTINGS ================= */}
          {tab === "settings" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
              {/* Dedicated MCP Card for Antigravity / Claude Code / Codex / Cursor */}
              <div className="card" style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                <div className="section-head" style={{ marginBottom: 0 }}>
                  <div>
                    <h2 className="section-title"><Terminal size={15} color="var(--accent)" /> {t("mcpTitle")}</h2>
                    <p className="section-sub">{t("mcpSub")}</p>
                  </div>
                  <span className="badge badge-success">LIVE: {origin}/mcp</span>
                </div>

                <div className="row" style={{ justifyContent: "space-between" }}>
                  <div className="seg-group" style={{ width: 420, maxWidth: "100%" }}>
                    {[
                      ["antigravity", "Antigravity"],
                      ["claude", "Claude Code"],
                      ["codex", "Codex"],
                      ["cursor", "Cursor"],
                    ].map(([k, lbl]) => (
                      <button key={k} className={`seg-item ${mcpClient === k ? "active" : ""}`} onClick={() => setMcpClient(k)}>
                        {lbl}
                      </button>
                    ))}
                  </div>
                  <button className="btn btn-primary btn-sm" onClick={copyMcpConfig}>
                    {copiedMcp ? <Check size={13} /> : <Copy size={13} />} {t("mcpCopy")}
                  </button>
                </div>

                <pre className="code-block">{mcpSnippet}</pre>
              </div>

              <div className="grid-2">
                {/* TONE3000 Publishable Key + OAuth PKCE */}
                <div className="card" style={{ display: "flex", flexDirection: "column", gap: 13 }}>
                  <div className="section-head" style={{ marginBottom: 0 }}>
                    <div>
                      <h2 className="section-title"><KeyRound size={15} color="var(--accent)" /> {t("t3kKeyTitle")}</h2>
                      <p className="section-sub">{t("t3kKeySub")}</p>
                    </div>
                    {t3kStatus.signedIn && <span className="badge badge-success">{t("t3kSignedIn")}</span>}
                  </div>

                  <input
                    className="input"
                    value={settings.tone3000PublishableKey || ""}
                    onChange={(e) => setSettings((p) => ({ ...p, tone3000PublishableKey: e.target.value }))}
                    placeholder="t3k_pub_..."
                  />
                  <div style={{ fontSize: 11, color: "var(--muted)" }}>
                    {t("t3kRedirectHint")}{" "}
                    <code style={{ color: "var(--text)" }}>{origin}/api/tone3000/callback</code>
                  </div>

                  <div className="row">
                    <button className="btn btn-primary" onClick={handleSaveSettings}>
                      <Save size={13} /> {t("saveSettings")}
                    </button>
                    {!t3kStatus.signedIn ? (
                      <button
                        className="btn"
                        disabled={!settings.tone3000PublishableKey?.trim()}
                        onClick={() => handleT3kOAuth(null)}
                      >
                        <ExternalLink size={13} /> {t("t3kSignIn")}
                      </button>
                    ) : (
                      <button
                        className="btn btn-ghost-danger"
                        onClick={async () => {
                          await api.t3kLogout();
                          setT3kStatus((p) => ({ ...p, signedIn: false }));
                        }}
                      >
                        <LogOut size={13} /> {t("t3kLogout")}
                      </button>
                    )}
                  </div>

                  <div style={{ borderTop: "1px solid var(--border)", paddingTop: 14 }}>
                    <h2 className="section-title" style={{ marginBottom: 8 }}>
                      <Guitar size={15} color="var(--accent)" /> {t("defaultGuitarTitle")}
                    </h2>
                    <input
                      className="input"
                      style={{ width: "100%" }}
                      value={guitarPickup}
                      onChange={(e) => setGuitarPickup(e.target.value)}
                    />
                  </div>
                </div>

                {/* Built-in AI Provider */}
                <div className="card" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                  <div>
                    <h2 className="section-title"><Bot size={15} color="var(--accent)" /> {t("aiEngineTitle")}</h2>
                    <p className="section-sub">{t("aiEngineSub")}</p>
                  </div>

                  {[
                    ["offline", t("aiOffline")],
                    ["ollama", t("aiOllama")],
                    ["lmstudio", t("aiLmStudio")],
                    ["gemini", t("aiGemini")],
                    ["openai", t("aiOpenai")],
                  ].map(([val, lbl]) => (
                    <label key={val} className={`radio-row ${settings.aiProvider === val ? "selected" : ""}`}>
                      <input
                        type="radio"
                        name="aiProvider"
                        checked={settings.aiProvider === val}
                        onChange={() => setSettings((p) => ({ ...p, aiProvider: val }))}
                      />
                      <span>{lbl}</span>
                    </label>
                  ))}

                  {settings.aiProvider === "ollama" && (
                    <div className="info-box" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                      <div className="row">
                        <input className="input" style={{ flex: 1 }} value={settings.ollamaUrl} onChange={(e) => setSettings((p) => ({ ...p, ollamaUrl: e.target.value }))} />
                        <button className="btn btn-sm" onClick={handleCheckOllama}>{t("checkOllama")}</button>
                      </div>
                      {ollamaInfo?.available && ollamaInfo.models?.length > 0 ? (
                        <select className="select" value={settings.ollamaModel} onChange={(e) => setSettings((p) => ({ ...p, ollamaModel: e.target.value }))}>
                          {ollamaInfo.models.map((m) => <option key={m} value={m}>{m}</option>)}
                        </select>
                      ) : (
                        <input className="input" value={settings.ollamaModel} onChange={(e) => setSettings((p) => ({ ...p, ollamaModel: e.target.value }))} />
                      )}
                      <div style={{ fontSize: 11, color: ollamaInfo?.available ? "var(--success)" : "var(--muted)" }}>
                        {ollamaInfo?.available ? t("ollamaFound") : t("ollamaNotFound")}
                      </div>
                    </div>
                  )}

                  {(settings.aiProvider === "lmstudio" || settings.aiProvider === "openai") && (
                    <div className="info-box" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                      <input className="input" value={settings.openaiBaseUrl} onChange={(e) => setSettings((p) => ({ ...p, openaiBaseUrl: e.target.value }))} placeholder="http://localhost:1234/v1" />
                      <input className="input" value={settings.openaiModel} onChange={(e) => setSettings((p) => ({ ...p, openaiModel: e.target.value }))} placeholder="Model name" />
                      <input type="password" className="input" value={openaiKeyInput} onChange={(e) => setOpenaiKeyInput(e.target.value)} placeholder={settings.hasOpenaiKey ? "•••••••• (saved)" : "API Key (optional for LM Studio)"} />
                    </div>
                  )}

                  {settings.aiProvider === "gemini" && (
                    <div className="info-box" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                      <input className="input" value={settings.geminiModel} onChange={(e) => setSettings((p) => ({ ...p, geminiModel: e.target.value }))} />
                      <input type="password" className="input" value={geminiKeyInput} onChange={(e) => setGeminiKeyInput(e.target.value)} placeholder={settings.hasGeminiKey ? "•••••••• (saved)" : "Gemini API Key"} />
                    </div>
                  )}

                  <button className="btn btn-primary" onClick={handleSaveSettings}>
                    <Save size={13} /> {t("saveSettings")}
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Save Preset Modal */}
      {saveModalOpen && (
        <div className="modal-backdrop" onClick={() => setSaveModalOpen(false)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <h3 className="section-title" style={{ marginBottom: 14 }}>{t("saveSlotTitle")}</h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <div>
                <div className="micro-lbl">{t("slotNum")}</div>
                <input type="number" className="input" style={{ width: "100%" }} min={1} max={50} value={saveSlot} onChange={(e) => setSaveSlot(Number(e.target.value))} />
              </div>
              <div>
                <div className="micro-lbl">{t("slotName")}</div>
                <input className="input" style={{ width: "100%" }} maxLength={10} value={saveName} onChange={(e) => setSaveName(e.target.value)} />
              </div>
              <div className="row" style={{ justifyContent: "flex-end", marginTop: 6 }}>
                <button className="btn" onClick={() => setSaveModalOpen(false)}>{t("cancelBtn")}</button>
                <button className="btn btn-primary" onClick={handleSavePresetSlot}>
                  <Save size={13} /> {t("saveBtn")}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Guitar Manager Modal (Click top-right guitar pill) */}
      {guitarModalOpen && (
        <div className="modal-backdrop" onClick={() => setGuitarModalOpen(false)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <h3 className="section-title" style={{ marginBottom: 14 }}>
              <Guitar size={15} color="var(--accent)" /> {t("myGuitarsTitle")}
            </h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 8, marginBottom: 16 }}>
              {guitars.map((g) => {
                const isAct = g.id === activeGuitarId;
                return (
                  <div
                    key={g.id}
                    className={`radio-row ${isAct ? "selected" : ""}`}
                    style={{ justifyContent: "space-between" }}
                    onClick={() => handleSelectGuitar(g)}
                  >
                    <div>
                      <div style={{ fontWeight: 700, fontSize: 13 }}>{g.name}</div>
                      <div style={{ fontSize: 11, color: "var(--muted)" }}>{g.pickup} • {g.tuning}</div>
                    </div>
                    <div className="row" style={{ gap: 6 }}>
                      {isAct && <span className="badge badge-accent">{t("activeLbl")}</span>}
                      {guitars.length > 1 && (
                        <button
                          className="btn btn-ghost-danger btn-sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDeleteGuitar(g.id);
                          }}
                        >
                          <Trash2 size={12} />
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            <div style={{ borderTop: "1px solid var(--border)", paddingTop: 14, display: "flex", flexDirection: "column", gap: 10 }}>
              <div className="micro-lbl">{t("addGuitarTitle")}</div>
              <input
                className="input"
                value={newGuitarName}
                onChange={(e) => setNewGuitarName(e.target.value)}
                placeholder={t("guitarNamePh")}
              />
              <div className="grid-2" style={{ gap: 8 }}>
                <input
                  className="input"
                  value={newGuitarPickup}
                  onChange={(e) => setNewGuitarPickup(e.target.value)}
                  placeholder={t("guitarPickupPh")}
                />
                <select className="select" value={newGuitarTuning} onChange={(e) => setNewGuitarTuning(e.target.value)}>
                  <option>E Standard</option>
                  <option>Drop D</option>
                  <option>D Standard</option>
                  <option>Drop C#</option>
                  <option>Drop C</option>
                  <option>C Standard</option>
                </select>
              </div>
              <div className="row" style={{ justifyContent: "flex-end", marginTop: 4 }}>
                <button className="btn" onClick={() => setGuitarModalOpen(false)}>{t("cancelBtn")}</button>
                <button className="btn btn-primary" disabled={!newGuitarName.trim()} onClick={handleAddGuitar}>
                  <Plus size={13} /> {t("addGuitarBtn")}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Preset Editor Modal */}
      {editingPreset && (
        <div className="modal-backdrop" onClick={() => setEditingPreset(null)}>
          <div className="modal-box" onClick={(e) => e.stopPropagation()}>
            <h3 className="section-title" style={{ marginBottom: 14 }}>
              <Pencil size={15} color="var(--accent)" /> {t("editPreset")}
            </h3>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <div className="grid-2" style={{ gap: 10 }}>
                <div>
                  <div className="micro-lbl">{t("artistLbl")}</div>
                  <input className="input" style={{ width: "100%" }} value={editingPreset.artist || ""} onChange={(e) => setEditingPreset((p) => ({ ...p, artist: e.target.value }))} />
                </div>
                <div>
                  <div className="micro-lbl">{t("songLbl")}</div>
                  <input className="input" style={{ width: "100%" }} value={editingPreset.song || ""} onChange={(e) => setEditingPreset((p) => ({ ...p, song: e.target.value }))} />
                </div>
              </div>

              <div className="grid-2" style={{ gap: 10 }}>
                <div>
                  <div className="micro-lbl">{t("presetNameLbl")}</div>
                  <input className="input" style={{ width: "100%" }} maxLength={10} value={editingPreset.name || ""} onChange={(e) => setEditingPreset((p) => ({ ...p, name: e.target.value }))} />
                </div>
                <div>
                  <div className="micro-lbl">{t("pickupLabel")}</div>
                  <input className="input" style={{ width: "100%" }} value={editingPreset.guitarPickup || ""} onChange={(e) => setEditingPreset((p) => ({ ...p, guitarPickup: e.target.value }))} />
                </div>
              </div>

              <div className="row" style={{ gap: 10 }}>
                <div style={{ flex: 1 }}>
                  <div className="micro-lbl">{t("slotNum")}</div>
                  <input type="number" className="input" style={{ width: "100%" }} min={1} max={50} value={editingPreset.saveToSlot || 45} onChange={(e) => setEditingPreset((p) => ({ ...p, saveToSlot: Number(e.target.value) }))} />
                </div>
                <div style={{ flex: 1 }}>
                  <div className="micro-lbl">VOL</div>
                  <input type="number" className="input" style={{ width: "100%" }} min={0} max={100} value={editingPreset.presetVolume ?? 72} onChange={(e) => setEditingPreset((p) => ({ ...p, presetVolume: Number(e.target.value) }))} />
                </div>
                <div style={{ flex: 1 }}>
                  <div className="micro-lbl">BPM</div>
                  <input type="number" className="input" style={{ width: "100%" }} min={40} max={260} value={editingPreset.presetBpm ?? 120} onChange={(e) => setEditingPreset((p) => ({ ...p, presetBpm: Number(e.target.value) }))} />
                </div>
              </div>

              <div>
                <div className="micro-lbl">{t("notesLbl")}</div>
                <textarea className="textarea" rows={4} value={editingPreset.notes || ""} onChange={(e) => setEditingPreset((p) => ({ ...p, notes: e.target.value }))} />
              </div>

              <div className="row" style={{ justifyContent: "flex-end", marginTop: 6 }}>
                <button className="btn" onClick={() => setEditingPreset(null)}>{t("cancelBtn")}</button>
                <button className="btn btn-primary" onClick={handleSaveEditedPreset}>
                  <Save size={13} /> {t("saveBtn")}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {toast && <div className={`toast ${toast.isError ? "error" : ""}`}>{toast.msg}</div>}
    </div>
  );
}
