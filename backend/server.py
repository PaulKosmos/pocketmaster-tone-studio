"""
FastAPI backend v2 for PocketMaster Tone Studio.
Exposes REST API for:
  - Live USB-MIDI control, 9-block editing, and 1-click Drop-Tune (FX2 Pitch)
  - Enriched 110+ Pocket Master catalog with real-world prototypes & RU/DE/EN guides
  - Built-in free open-source NAM catalog (no API key required!) + TONE3000 API
  - Interactive audio waveform loader, slice playback, analysis, and Studio Cab Match IR
  - Built-in AI Guitar Tone Engineer (Ollama / LM Studio / Gemini / OpenAI / Offline)
  - Stylish Tone Recipe library save/load/delete/apply
"""
from __future__ import annotations

import json
import threading
import time
import webbrowser
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
import numpy as np
from pydantic import BaseModel
import soundfile as sf

from backend.ai_engine import detect_ollama_models, generate_ai_recipe
from backend.audio.analyzer import analyze_guitar_clip, isolate_guitar_stem, load_audio_clip
from backend.audio.match_eq import build_match_eq_ir
from backend.effect_descriptions import enrich_catalog
from backend.mcp_server import handle_mcp_request, normalize_all_saved_recipes
from backend.nam_catalog import download_free_nam, get_free_nam_catalog
from backend.paths import DOWNLOADS_DIR, FRONTEND_DIST, PRESETS_DIR, SETTINGS_FILE
from backend.pocketmaster.data import get_pm_data
from backend.pocketmaster.nam_converter import inspect_nam_json, render_clo_preview
from backend.pocketmaster.protocol import IR_DEVICE_RATE
from backend.pocketmaster.transport import PocketMasterDevice, list_midi_ports
from backend.recipes import (
    ToneRecipe,
    apply_tone_recipe,
    convert_or_load_clo,
    list_saved_recipes,
    save_recipe_file,
)
from backend.tone3000.client import (
    Tone3000Client,
    build_oauth_authorize_url,
    create_pkce_pair,
    exchange_oauth_code,
    refresh_oauth_token,
)

UPLOADS_DIR = DOWNLOADS_DIR / "uploads"
PREVIEWS_DIR = DOWNLOADS_DIR / "previews"

for _d in (DOWNLOADS_DIR, UPLOADS_DIR, PREVIEWS_DIR, PRESETS_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def _load_settings() -> dict[str, Any]:
    if SETTINGS_FILE.exists():
        try:
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_settings(data: dict[str, Any]) -> None:
    SETTINGS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


app = FastAPI(title="PocketMaster Tone Studio", version="3.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

device = PocketMasterDevice(get_pm_data())
jobs_state: dict[str, dict[str, Any]] = {}
t3k_oauth_pending: dict[str, dict[str, Any]] = {}
t3k_last_selected_tone: dict[str, Any] = {}


# ---------------------------------------------------------------------------
# MCP (Model Context Protocol) Endpoint for External AI Agents
# (Antigravity, Claude Code, Codex, Cursor, Windsurf)
# ---------------------------------------------------------------------------

@app.post("/mcp")
async def api_mcp_endpoint(request: Request) -> dict[str, Any]:
    payload = await request.json()
    return handle_mcp_request(payload, device)


# ---------------------------------------------------------------------------
# Health, Settings & Enriched Catalog
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "version": "3.0.0",
        "connected": device.is_connected,
        "inputPort": device.connected_input,
        "outputPort": device.connected_output,
        "sessionInitialized": device.session_initialized,
    }


@app.get("/api/catalog")
def get_catalog() -> dict[str, Any]:
    return enrich_catalog(get_pm_data().build_catalog())


DEFAULT_GUITARS: list[dict[str, str]] = [
    {
        "id": "ibanez-gio-170-bridge",
        "name": "Ibanez GIO 170",
        "pickup": "Бридж хамбакер (поз. 1)",
        "tuning": "E Standard",
    },
    {
        "id": "ibanez-gio-170-neck",
        "name": "Ibanez GIO 170",
        "pickup": "Нэк / поз. 4 (Clean)",
        "tuning": "E Standard",
    },
]


class SettingsPayload(BaseModel):
    tone3000PublishableKey: Optional[str] = None
    tone3000ApiKey: Optional[str] = None
    defaultGuitarPickup: Optional[str] = None
    guitars: Optional[list[dict[str, Any]]] = None
    activeGuitarId: Optional[str] = None
    theme: Optional[str] = None
    lang: Optional[str] = None
    aiProvider: Optional[str] = None
    ollamaUrl: Optional[str] = None
    ollamaModel: Optional[str] = None
    openaiBaseUrl: Optional[str] = None
    openaiModel: Optional[str] = None
    openaiApiKey: Optional[str] = None
    geminiApiKey: Optional[str] = None
    geminiModel: Optional[str] = None


@app.get("/api/settings")
def get_settings() -> dict[str, Any]:
    s = _load_settings()
    tokens = s.get("tone3000Tokens") or {}
    guitars = s.get("guitars") or DEFAULT_GUITARS
    active_id = s.get("activeGuitarId") or (guitars[0]["id"] if guitars else "ibanez-gio-170-bridge")
    active_g = next((g for g in guitars if g.get("id") == active_id), guitars[0] if guitars else None)
    default_label = (
        f"{active_g['name']} ({active_g['pickup']})"
        if active_g
        else s.get("defaultGuitarPickup", "Ibanez GIO 170 (Бридж хамбакер)")
    )
    return {
        "hasTone3000PublishableKey": bool(s.get("tone3000PublishableKey")),
        "tone3000PublishableKey": s.get("tone3000PublishableKey", ""),
        "tone3000SignedIn": bool(tokens.get("access_token")),
        "hasTone3000Key": bool(s.get("tone3000ApiKey") or tokens.get("access_token")),
        "hasOpenaiKey": bool(s.get("openaiApiKey")),
        "hasGeminiKey": bool(s.get("geminiApiKey")),
        "defaultGuitarPickup": default_label,
        "guitars": guitars,
        "activeGuitarId": active_id,
        "theme": s.get("theme", "dark"),
        "lang": s.get("lang", "ru"),
        "aiProvider": s.get("aiProvider", "offline"),
        "ollamaUrl": s.get("ollamaUrl", "http://localhost:11434"),
        "ollamaModel": s.get("ollamaModel", "qwen2.5"),
        "openaiBaseUrl": s.get("openaiBaseUrl", "http://localhost:1234/v1"),
        "openaiModel": s.get("openaiModel", "local-model"),
        "geminiModel": s.get("geminiModel", "gemini-2.5-flash"),
    }


@app.post("/api/settings")
def update_settings(payload: SettingsPayload) -> dict[str, Any]:
    s = _load_settings()
    for field_name, val in payload.model_dump(exclude_none=True).items():
        s[field_name] = val.strip() if isinstance(val, str) else val
    _save_settings(s)
    return {"ok": True, **get_settings()}


# ---------------------------------------------------------------------------
# AI Tone Engineer (Ollama / LM Studio / Gemini / OpenAI / Offline)
# ---------------------------------------------------------------------------

@app.get("/api/ai/status")
def api_ai_status() -> dict[str, Any]:
    s = _load_settings()
    ollama = detect_ollama_models(s.get("ollamaUrl", "http://localhost:11434"))
    return {
        "provider": s.get("aiProvider", "offline"),
        "ollama": ollama,
        "hasGeminiKey": bool(s.get("geminiApiKey")),
        "hasOpenaiKey": bool(s.get("openaiApiKey")),
    }


class AiGenerateBody(BaseModel):
    query: str
    guitarPickup: str = "Ibanez GIO 170 (Bridge Humbucker)"
    tuning: str = "E Standard"
    lang: str = "ru"
    audioAnalysis: Optional[dict[str, Any]] = None
    saveRecipe: bool = True


@app.post("/api/ai/generate")
def api_ai_generate(body: AiGenerateBody) -> dict[str, Any]:
    s = _load_settings()
    res = generate_ai_recipe(
        query=body.query,
        data=get_pm_data(),
        ai_settings=s,
        guitar_pickup=body.guitarPickup,
        tuning=body.tuning,
        lang=body.lang,
        audio_analysis=body.audioAnalysis,
    )
    saved_path = None
    if body.saveRecipe:
        saved_path = str(save_recipe_file(ToneRecipe.model_validate(res["recipe"])))
    return {**res, "savedPath": saved_path}


# ---------------------------------------------------------------------------
# Device USB-MIDI Control
# ---------------------------------------------------------------------------

@app.get("/api/device/ports")
def api_list_ports() -> dict[str, Any]:
    return list_midi_ports()


class ConnectRequest(BaseModel):
    inputPort: Optional[str] = None
    outputPort: Optional[str] = None


@app.post("/api/device/connect")
def api_connect(req: ConnectRequest = ConnectRequest()) -> dict[str, Any]:
    try:
        info = device.connect(input_port=req.inputPort, output_port=req.outputPort)
        state = device.read_live_state()
        clones = device.read_user_clone_names()
        irs = device.read_user_ir_names()
        return {**info, "liveState": state, "userClones": clones, "userIRs": irs}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/device/disconnect")
def api_disconnect() -> dict[str, Any]:
    device.disconnect()
    return {"connected": False}


@app.get("/api/device/state")
def api_state() -> dict[str, Any]:
    if not device.is_connected:
        raise HTTPException(status_code=400, detail="Pocket Master is not connected")
    state = device.read_live_state()
    if state is None:
        raise HTTPException(status_code=504, detail="Timed out reading state dump from Pocket Master")
    return state


@app.get("/api/device/names")
def api_names() -> dict[str, Any]:
    if not device.is_connected:
        raise HTTPException(status_code=400, detail="Pocket Master is not connected")
    return {
        "presets": device.read_preset_names(),
        "userClones": device.read_user_clone_names(),
        "userIRs": device.read_user_ir_names(),
    }


class ToggleBody(BaseModel):
    enabled: bool


@app.post("/api/device/module/{module}/enabled")
def api_module_enabled(module: str, body: ToggleBody) -> dict[str, Any]:
    try:
        device.set_module_enabled(module, body.enabled)
        return {"ok": True, "module": module, "enabled": body.enabled}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class EffectBody(BaseModel):
    effect: int | str


@app.post("/api/device/module/{module}/effect")
def api_module_effect(module: str, body: EffectBody) -> dict[str, Any]:
    try:
        fx_id = device.set_effect_type(module, body.effect)
        return {"ok": True, "module": module, "fxId": fx_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class ParamBody(BaseModel):
    param: int | str
    value: float | int
    fxId: Optional[int] = None


@app.post("/api/device/module/{module}/param")
def api_module_param(module: str, body: ParamBody) -> dict[str, Any]:
    try:
        device.set_parameter(module, body.param, body.value, fx_id=body.fxId)
        return {"ok": True, "module": module, "param": body.param, "value": body.value}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class AmpModeBody(BaseModel):
    cloneMode: bool


@app.post("/api/device/amp-mode")
def api_amp_mode(body: AmpModeBody) -> dict[str, Any]:
    try:
        device.set_amp_mode(body.cloneMode)
        return {"ok": True, "cloneMode": body.cloneMode}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class DropTuneBody(BaseModel):
    semitones: int = 0  # 0 = off, -1..-12 = virtual drop tune via FX2 Pitch


@app.post("/api/device/drop-tune")
def api_drop_tune(body: DropTuneBody) -> dict[str, Any]:
    if not device.is_connected:
        raise HTTPException(status_code=400, detail="Pocket Master is not connected")
    try:
        st = max(-12, min(0, int(body.semitones)))
        if st == 0:
            device.set_module_enabled("FX2", False)
        else:
            device.set_effect_type("FX2", 117)  # Pitch
            device.set_parameter("FX2", "Low Pitch", st, fx_id=117)
            device.set_parameter("FX2", "Dry", 0, fx_id=117)
            device.set_parameter("FX2", "H-Vol", 0, fx_id=117)
            device.set_parameter("FX2", "L-Vol", 100, fx_id=117)
            device.set_module_enabled("FX2", True)
        state = device.read_live_state()
        return {"ok": True, "semitones": st, "liveState": state}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class NumberBody(BaseModel):
    value: int


@app.post("/api/device/volume")
def api_volume(body: NumberBody) -> dict[str, Any]:
    try:
        device.set_preset_volume(body.value)
        return {"ok": True, "presetVolume": body.value}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/device/bpm")
def api_bpm(body: NumberBody) -> dict[str, Any]:
    try:
        device.set_preset_bpm(body.value)
        return {"ok": True, "presetBpm": body.value}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class PresetSelectBody(BaseModel):
    label: str


@app.post("/api/device/preset/select")
def api_preset_select(body: PresetSelectBody) -> dict[str, Any]:
    try:
        device.select_preset(body.label)
        state = device.read_live_state()
        return {"ok": True, "label": body.label, "liveState": state}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class PresetSaveBody(BaseModel):
    slot: int
    name: str


@app.post("/api/device/preset/save")
def api_preset_save(body: PresetSaveBody) -> dict[str, Any]:
    try:
        ok = device.save_preset(body.slot, body.name)
        return {"ok": ok, "slot": body.slot, "name": body.name[:10]}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Tone Recipes (Full Song Rig Application)
# ---------------------------------------------------------------------------

@app.get("/api/recipes")
def api_list_recipes() -> dict[str, Any]:
    return {"recipes": list_saved_recipes()}


class RecipeUpdateBody(BaseModel):
    filename: Optional[str] = None
    recipe: ToneRecipe


@app.post("/api/recipes/update")
def api_update_recipe(body: RecipeUpdateBody) -> dict[str, Any]:
    if body.filename:
        target = (PRESETS_DIR / Path(body.filename).name).resolve()
        if target.parent == PRESETS_DIR.resolve():
            target.write_text(body.recipe.model_dump_json(indent=2), encoding="utf-8")
            return {"ok": True, "path": str(target), "recipes": list_saved_recipes()}
    path = save_recipe_file(body.recipe)
    return {"ok": True, "path": str(path), "recipes": list_saved_recipes()}


@app.post("/api/recipes/save")
def api_save_recipe(recipe: ToneRecipe) -> dict[str, Any]:
    path = save_recipe_file(recipe)
    return {"ok": True, "path": str(path)}


@app.delete("/api/recipes/{filename}")
def api_delete_recipe(filename: str) -> dict[str, Any]:
    p = (PRESETS_DIR / Path(filename).name).resolve()
    if not p.exists() or p.parent != PRESETS_DIR.resolve():
        raise HTTPException(status_code=404, detail="Recipe not found")
    p.unlink()
    return {"ok": True}


@app.post("/api/recipes/apply")
def api_apply_recipe(recipe: ToneRecipe) -> dict[str, Any]:
    try:
        return apply_tone_recipe(device, recipe)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class NormalizeVolumesBody(BaseModel):
    targetVolume: int = 72


@app.post("/api/recipes/normalize-volumes")
def api_normalize_volumes(body: NormalizeVolumesBody = NormalizeVolumesBody()) -> dict[str, Any]:
    updated = normalize_all_saved_recipes(body.targetVolume)
    return {"ok": True, "updated": updated, "recipes": list_saved_recipes()}


# ---------------------------------------------------------------------------
# Free Built-in NAM Catalog (No API Key!) + Local Upload / Conversion
# ---------------------------------------------------------------------------

@app.get("/api/nam/free-catalog")
def api_free_nam_catalog(query: str = "") -> dict[str, Any]:
    return {"items": get_free_nam_catalog(DOWNLOADS_DIR, query=query)}


class FreeNamDownloadBody(BaseModel):
    id: str


@app.post("/api/nam/free-download")
def api_free_nam_download(body: FreeNamDownloadBody) -> dict[str, Any]:
    try:
        entry, dest = download_free_nam(body.id, DOWNLOADS_DIR)
        info = inspect_nam_json(dest.read_text(encoding="utf-8"))
        return {"path": str(dest), "filename": dest.name, "entry": entry, "info": info}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/nam/upload-file")
async def api_upload_nam_file(file: UploadFile = File(...)) -> dict[str, Any]:
    raw = await file.read()
    text = raw.decode("utf-8", errors="replace")
    try:
        info = inspect_nam_json(text)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    dest = UPLOADS_DIR / (Path(file.filename or "model.nam").name)
    dest.write_bytes(raw)
    return {"path": str(dest), "filename": dest.name, "info": info}


class NamConvertBody(BaseModel):
    namPath: str
    uploadToSlot: Optional[int] = None
    cloneName: str = "NAM Clone"


@app.post("/api/nam/convert")
def api_convert_nam(body: NamConvertBody) -> dict[str, Any]:
    job_id = f"nam_{int(time.time() * 1000)}"
    jobs_state[job_id] = {"status": "running", "stage": "Starting", "progress": 0.0}

    def _run() -> None:
        try:
            def _cb(stage: str, prog: float) -> None:
                jobs_state[job_id] = {"status": "running", "stage": stage, "progress": prog}

            profile, clo_path = convert_or_load_clo(nam_path=body.namPath, progress_cb=_cb)

            di = np.fromfile(get_pm_data().reference_di_path(), dtype="<f4").astype(np.float64)
            di_clip = di[300_000 : 300_000 + IR_DEVICE_RATE * 6]
            rendered = render_clo_preview(di_clip, IR_DEVICE_RATE, profile)
            preview_path = PREVIEWS_DIR / f"{clo_path.stem}_preview.wav"
            sf.write(str(preview_path), rendered.astype(np.float32), IR_DEVICE_RATE)

            upload_result = None
            if body.uploadToSlot is not None and device.is_connected:
                _cb(f"Uploading clone to slot {body.uploadToSlot + 1}", 0.92)
                upload_result = device.upload_clone(
                    slot=body.uploadToSlot,
                    name=body.cloneName,
                    profile=profile,
                )

            jobs_state[job_id] = {
                "status": "done",
                "stage": "Done",
                "progress": 1.0,
                "cloPath": str(clo_path),
                "previewUrl": f"/api/previews/{preview_path.name}",
                "gains": profile.gains,
                "uploadResult": upload_result,
            }
        except Exception as exc:
            jobs_state[job_id] = {"status": "error", "error": str(exc)}

    threading.Thread(target=_run, daemon=True).start()
    return {"jobId": job_id}


@app.get("/api/jobs/{job_id}")
def api_job_status(job_id: str) -> dict[str, Any]:
    if job_id not in jobs_state:
        raise HTTPException(status_code=404, detail="Job not found")
    return jobs_state[job_id]


@app.get("/api/previews/{filename}")
def api_get_preview(filename: str) -> FileResponse:
    p = (PREVIEWS_DIR / Path(filename).name).resolve()
    if not p.exists() or p.parent != PREVIEWS_DIR.resolve():
        raise HTTPException(status_code=404, detail="Preview file not found")
    return FileResponse(str(p), media_type="audio/wav")


# ---------------------------------------------------------------------------
# TONE3000 OAuth 2.0 PKCE (Publishable Key) + Search & Download
# ---------------------------------------------------------------------------

def _get_t3k_client() -> Tone3000Client:
    s = _load_settings()
    tokens = s.get("tone3000Tokens") or {}
    pub_key = s.get("tone3000PublishableKey") or ""
    access_token = tokens.get("access_token")
    expires_at = int(tokens.get("expires_at") or 0)
    refresh_tok = tokens.get("refresh_token")

    if access_token and refresh_tok and pub_key and expires_at and time.time() > expires_at - 90:
        try:
            new_tokens = refresh_oauth_token(pub_key, refresh_tok)
            s["tone3000Tokens"] = new_tokens
            _save_settings(s)
            access_token = new_tokens["access_token"]
        except Exception:
            pass

    if not access_token:
        access_token = s.get("tone3000ApiKey")
    return Tone3000Client(access_token=access_token)


class T3kAuthStartBody(BaseModel):
    prompt: Optional[str] = None  # None = standard sign-in, "select_tone" = interactive picker
    gears: Optional[str] = None


@app.post("/api/tone3000/auth/start")
def api_t3k_auth_start(request: Request, body: T3kAuthStartBody = T3kAuthStartBody()) -> dict[str, Any]:
    s = _load_settings()
    pub_key = (s.get("tone3000PublishableKey") or "").strip()
    if not pub_key:
        raise HTTPException(
            status_code=400,
            detail="Paste your TONE3000 Publishable Key (t3k_pub_...) in AI & Settings first.",
        )
    base_origin = str(request.base_url).rstrip("/")
    redirect_uri = f"{base_origin}/api/tone3000/callback"
    pkce = create_pkce_pair()
    t3k_oauth_pending[pkce["state"]] = {
        "codeVerifier": pkce["codeVerifier"],
        "redirectUri": redirect_uri,
        "publishableKey": pub_key,
        "createdAt": time.time(),
    }
    auth_url = build_oauth_authorize_url(
        publishable_key=pub_key,
        redirect_uri=redirect_uri,
        code_challenge=pkce["codeChallenge"],
        state=pkce["state"],
        prompt=body.prompt,
        gears=body.gears,
    )
    webbrowser.open(auth_url)
    return {"ok": True, "authUrl": auth_url, "redirectUri": redirect_uri}


@app.get("/api/tone3000/callback")
def api_t3k_callback(
    code: Optional[str] = None,
    state: Optional[str] = None,
    tone_id: Optional[str] = None,
    error: Optional[str] = None,
) -> HTMLResponse:
    if error:
        return HTMLResponse(f"<h3>TONE3000 auth error: {error}</h3><p>You can close this tab.</p>", status_code=400)
    if not state or state not in t3k_oauth_pending or not code:
        return HTMLResponse("<h3>Invalid or expired OAuth state.</h3><p>Please retry from PocketMaster Tone Studio.</p>", status_code=400)

    pending = t3k_oauth_pending.pop(state)
    try:
        tokens = exchange_oauth_code(
            publishable_key=pending["publishableKey"],
            redirect_uri=pending["redirectUri"],
            code=code,
            code_verifier=pending["codeVerifier"],
        )
        s = _load_settings()
        s["tone3000Tokens"] = tokens
        _save_settings(s)
        if tone_id:
            t3k_last_selected_tone["toneId"] = tone_id
            t3k_last_selected_tone["updatedAt"] = time.time()
        return HTMLResponse(
            "<html><body style='font-family:Segoe UI,sans-serif;background:#0d0f13;color:#f1f5f9;display:flex;align-items:center;justify-content:center;height:100vh'>"
            "<div style='text-align:center'><h2 style='color:#ff5500'>TONE3000 Connected!</h2>"
            "<p>You can close this browser tab and return to PocketMaster Tone Studio.</p></div></body></html>"
        )
    except Exception as exc:
        return HTMLResponse(f"<h3>Token exchange failed: {exc}</h3>", status_code=400)


@app.get("/api/tone3000/status")
def api_t3k_status() -> dict[str, Any]:
    s = _load_settings()
    tokens = s.get("tone3000Tokens") or {}
    return {
        "hasPublishableKey": bool(s.get("tone3000PublishableKey")),
        "signedIn": bool(tokens.get("access_token")),
        "lastSelectedToneId": t3k_last_selected_tone.get("toneId"),
        "lastSelectedToneAt": t3k_last_selected_tone.get("updatedAt", 0),
    }


@app.get("/api/tone3000/tones/{tone_id}")
def api_t3k_tone_detail(tone_id: str) -> dict[str, Any]:
    client = _get_t3k_client()
    try:
        tone = client.get_tone(tone_id)
        models = client.list_models(tone_id)
        return {"tone": tone, "models": models}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TONE3000 API error: {exc}") from exc


@app.post("/api/tone3000/logout")
def api_t3k_logout() -> dict[str, Any]:
    s = _load_settings()
    s.pop("tone3000Tokens", None)
    _save_settings(s)
    return {"ok": True, "signedIn": False}


@app.get("/api/tone3000/search")
def api_t3k_search(
    query: str = "",
    gear: Optional[str] = None,
    sort: str = "trending",
    page: int = 1,
) -> dict[str, Any]:
    client = _get_t3k_client()
    try:
        return client.search_tones(query=query, gear=gear, sort=sort, page=page)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TONE3000 API error: {exc}") from exc


@app.get("/api/tone3000/tones/{tone_id}/models")
def api_t3k_models(tone_id: str, architecture: Optional[str] = None) -> dict[str, Any]:
    client = _get_t3k_client()
    try:
        return {"models": client.list_models(tone_id, architecture=architecture)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TONE3000 API error: {exc}") from exc


class T3kDownloadBody(BaseModel):
    modelUrl: str
    filename: str = "tone3000_model.nam"


@app.post("/api/tone3000/download")
def api_t3k_download(body: T3kDownloadBody) -> dict[str, Any]:
    client = _get_t3k_client()
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in body.filename)
    if not safe.endswith(".nam"):
        safe += ".nam"
    dest = DOWNLOADS_DIR / "tone3000" / safe
    try:
        client.download_model(body.modelUrl, dest)
        info = inspect_nam_json(dest.read_text(encoding="utf-8"))
        return {"path": str(dest), "filename": dest.name, "info": info}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Interactive Audio Waveform, Slice Preview, Analysis & Studio Cab Match IR
# ---------------------------------------------------------------------------

@app.post("/api/audio/waveform")
async def api_audio_waveform(file: UploadFile = File(...)) -> dict[str, Any]:
    """Decode uploaded audio (WAV/MP3/M4A/FLAC/OGG) and return waveform peaks + duration."""
    raw = await file.read()
    safe_name = Path(file.filename or "track.mp3").name
    src = UPLOADS_DIR / safe_name
    src.write_bytes(raw)
    try:
        full, sr = load_audio_clip(src, start_sec=0.0, duration_sec=0.0, target_sr=22050)
        duration = round(len(full) / sr, 2)
        n_bars = 160
        chunk = max(1, len(full) // n_bars)
        peaks = []
        for i in range(n_bars):
            seg = full[i * chunk : (i + 1) * chunk]
            peaks.append(float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0)
        max_p = max(peaks) or 1.0
        peaks_norm = [round(p / max_p, 3) for p in peaks]
        return {
            "sourcePath": str(src),
            "filename": safe_name,
            "durationSec": duration,
            "peaks": peaks_norm,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


class AnalyzePathBody(BaseModel):
    sourcePath: str
    startSec: float = 0.0
    durationSec: float = 12.0
    isolateGuitar: bool = False


@app.post("/api/audio/analyze-path")
def api_analyze_audio_path(body: AnalyzePathBody) -> dict[str, Any]:
    src = Path(body.sourcePath)
    if not src.exists():
        raise HTTPException(status_code=404, detail="Uploaded audio file not found")
    try:
        clip, sr = load_audio_clip(src, start_sec=body.startSec, duration_sec=body.durationSec)
        iso_msg = "Selected fragment analyzed"
        isolated = False
        if body.isolateGuitar:
            clip, isolated, iso_msg = isolate_guitar_stem(clip, sr)

        ts = int(time.time() * 1000)
        stem_path = PREVIEWS_DIR / f"{src.stem}_{ts}_clip.wav"
        sf.write(str(stem_path), clip.astype(np.float32), sr)
        analysis = analyze_guitar_clip(clip, sr)
        return {
            "sourcePath": str(src),
            "clipWavPath": str(stem_path),
            "clipPreviewUrl": f"/api/previews/{stem_path.name}",
            "guitarIsolated": isolated,
            "isolationNote": iso_msg,
            "analysis": analysis,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/audio/analyze")
async def api_analyze_audio(
    file: UploadFile = File(...),
    startSec: float = Form(0.0),
    durationSec: float = Form(15.0),
    isolateGuitar: bool = Form(True),
) -> dict[str, Any]:
    raw = await file.read()
    src = UPLOADS_DIR / (Path(file.filename or "song.wav").name)
    src.write_bytes(raw)
    return api_analyze_audio_path(
        AnalyzePathBody(
            sourcePath=str(src),
            startSec=startSec,
            durationSec=durationSec,
            isolateGuitar=isolateGuitar,
        )
    )


class MatchEqBody(BaseModel):
    targetClipPath: str
    cloPath: Optional[str] = None
    sourceClipPath: Optional[str] = None
    baseCabIrPath: Optional[str] = None
    strength: float = 0.72
    irName: str = "CabMatch"
    uploadToSlot: Optional[int] = None


@app.post("/api/audio/match-eq")
def api_build_match_eq(body: MatchEqBody) -> dict[str, Any]:
    try:
        target, sr = load_audio_clip(body.targetClipPath, start_sec=0.0, duration_sec=20.0)
        if body.sourceClipPath:
            source, _ = load_audio_clip(body.sourceClipPath, start_sec=0.0, duration_sec=20.0)
        elif body.cloPath:
            profile, _ = convert_or_load_clo(clo_path=body.cloPath)
            di = np.fromfile(get_pm_data().reference_di_path(), dtype="<f4").astype(np.float64)
            di_clip = di[300_000 : 300_000 + sr * 8]
            base_ir = None
            if body.baseCabIrPath:
                base_ir, _ = load_audio_clip(body.baseCabIrPath, start_sec=0.0, duration_sec=1.0)
            source = render_clo_preview(di_clip, sr, profile, cab_ir=base_ir)
        else:
            di = np.fromfile(get_pm_data().reference_di_path(), dtype="<f4").astype(np.float64)
            source = di[300_000 : 300_000 + sr * 8]

        base_cab = None
        if body.baseCabIrPath:
            base_cab, _ = load_audio_clip(body.baseCabIrPath, start_sec=0.0, duration_sec=1.0)

        safe_name = "".join(c if c.isalnum() or c in "-_" else "_" for c in body.irName) or "CabMatch"
        out_wav = PREVIEWS_DIR / f"{safe_name}_ir.wav"
        res = build_match_eq_ir(
            target_audio=target,
            source_audio=source,
            sample_rate=sr,
            strength=body.strength,
            base_cab_ir=base_cab,
            output_wav_path=out_wav,
        )

        upload_result = None
        if body.uploadToSlot is not None and device.is_connected:
            upload_result = device.upload_ir(
                slot=body.uploadToSlot,
                name=body.irName[:10],
                samples_int24=res["samplesInt24"],
            )

        return {
            "wavPath": res["wavPath"],
            "irPreviewUrl": f"/api/previews/{out_wav.name}",
            "taps": res["taps"],
            "eqCurve": res["eqCurve"],
            "uploadResult": upload_result,
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# Serve built React frontend if present
if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
