"""
Zero-dependency Model Context Protocol (MCP) Streamable HTTP server for
PocketMaster Tone Studio.

Allows ANY external AI coding agent (Antigravity, Claude Code, Codex, Cursor,
Windsurf, etc.) to inspect the connected Sonicake Pocket Master, browse all
110+ effects and free NAM amps, analyze reference tracks, generate Studio Cab
Match IRs, and build/upload complete guitar presets live over USB-MIDI.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.audio.analyzer import analyze_guitar_clip, load_audio_clip
from backend.effect_descriptions import enrich_catalog
from backend.nam_catalog import download_free_nam, get_free_nam_catalog
from backend.paths import DOWNLOADS_DIR, PRESETS_DIR
from backend.pocketmaster.data import get_pm_data
from backend.pocketmaster.transport import PocketMasterDevice
from backend.recipes import (
    ToneRecipe,
    apply_tone_recipe,
    list_saved_recipes,
    save_recipe_file,
)

MCP_PROTOCOL_VERSION = "2024-11-05"

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "pm_get_status",
        "description": "Connect (if needed) and read live Sonicake Pocket Master USB status, active 9-block state, User Clone names, User IR names, and preset slots.",
        "inputSchema": {"type": "object", "properties": {"autoConnect": {"type": "boolean", "default": True}}},
    },
    {
        "name": "pm_list_catalog",
        "description": "List Sonicake Pocket Master effect models, IDs, real-world prototypes, and exact parameter names/ranges (filter by module e.g. AMP, DRV, IR, EQ, FX2, DLY, RVB).",
        "inputSchema": {
            "type": "object",
            "properties": {"module": {"type": "string", "description": "Optional module name (NR, FX1, DRV, AMP, IR, EQ, FX2, DLY, RVB, Clone)"}},
        },
    },
    {
        "name": "pm_list_free_nams",
        "description": "Browse the built-in free open-source NAM amplifier catalog (Soldano SLO-100, Diezel Herbert, Mesa Mark IV, Peavey 5150, Marshall JCM800/JMP, Orange OD120, Fryette) — no API key required.",
        "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "default": ""}}},
    },
    {
        "name": "pm_list_recipes",
        "description": "List all saved Tone Recipes in presets/ (each describes a full song rig with NAM/IR/9 blocks).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "pm_save_and_apply_recipe",
        "description": "Save a complete ToneRecipe JSON to presets/ and optionally apply it live to the connected Sonicake Pocket Master (including NAM .clo upload, custom IR upload, all 9 blocks, and saving to slot P01-P50).",
        "inputSchema": {
            "type": "object",
            "required": ["recipe"],
            "properties": {
                "recipe": {"type": "object", "description": "Valid ToneRecipe JSON object"},
                "applyNow": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "pm_set_drop_tune",
        "description": "Enable or disable virtual drop tuning via FX2 Pitch (-1..-12 semitones, or 0 to turn off).",
        "inputSchema": {
            "type": "object",
            "required": ["semitones"],
            "properties": {"semitones": {"type": "integer", "minimum": -12, "maximum": 0}},
        },
    },
    {
        "name": "pm_tweak_param",
        "description": "Tweak a single module's on/off state, effect model, or knob parameter live on the connected Pocket Master.",
        "inputSchema": {
            "type": "object",
            "required": ["module"],
            "properties": {
                "module": {"type": "string"},
                "enabled": {"type": "boolean"},
                "effect": {"type": ["integer", "string"]},
                "param": {"type": ["integer", "string"]},
                "value": {"type": "number"},
            },
        },
    },
    {
        "name": "pm_normalize_preset_volumes",
        "description": "Unify presetVolume and output gain staging across all saved Tone Recipes in presets/ so switching between songs keeps consistent loudness.",
        "inputSchema": {
            "type": "object",
            "properties": {"targetVolume": {"type": "integer", "default": 72, "minimum": 40, "maximum": 95}},
        },
    },
    {
        "name": "pm_analyze_audio_file",
        "description": "Analyze a local audio file (MP3, M4A, WAV, FLAC) over [startSec, startSec+durationSec] to measure BPM, gain style, spectral centroid, and 7-band tonal balance.",
        "inputSchema": {
            "type": "object",
            "required": ["filePath"],
            "properties": {
                "filePath": {"type": "string"},
                "startSec": {"type": "number", "default": 0.0},
                "durationSec": {"type": "number", "default": 12.0},
            },
        },
    },
]


def normalize_all_saved_recipes(target_volume: int = 72) -> list[dict[str, Any]]:
    """
    Calibrate output level across all saved recipes so Factory, Clean, and NAM
    presets match a consistent target loudness (~target_volume).
    """
    updated = []
    target_volume = max(40, min(95, int(target_volume)))
    for p in sorted(PRESETS_DIR.glob("*.json")):
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            rec = ToneRecipe.model_validate(raw)
        except Exception:
            continue

        # Compensate slight inherent loudness differences between Clean, Factory High-Gain, and NAM Clones
        is_clean = any(k in f"{rec.name} {rec.song} {rec.notes}".lower() for k in ("clean", "чист", "jazz 120", "nothing"))
        if rec.ampMode == "clone":
            rec.presetVolume = min(95, target_volume + 2)
            if "Clone" in rec.modules and "Vol" in rec.modules["Clone"].params:
                rec.modules["Clone"].params["Vol"] = 62
        elif is_clean:
            rec.presetVolume = target_volume
            if "AMP" in rec.modules and "Vol" in rec.modules["AMP"].params:
                rec.modules["AMP"].params["Vol"] = 62
        else:
            rec.presetVolume = target_volume
            if "AMP" in rec.modules and "Vol" in rec.modules["AMP"].params:
                rec.modules["AMP"].params["Vol"] = 56

        if "IR" in rec.modules and "Vol" in rec.modules["IR"].params:
            rec.modules["IR"].params["Vol"] = 60
        if "EQ" in rec.modules and rec.modules["EQ"].enabled and "Vol" in rec.modules["EQ"].params:
            # Compensate mid-scoop EQ cuts gently
            scoop = float(rec.modules["EQ"].params.get("800Hz", 0))
            rec.modules["EQ"].params["Vol"] = int(max(48, min(60, 52 + max(0.0, -scoop * 0.15))))

        p.write_text(rec.model_dump_json(indent=2), encoding="utf-8")
        updated.append({"file": p.name, "name": rec.name, "presetVolume": rec.presetVolume})
    return updated


def handle_mcp_request(payload: dict[str, Any], device: PocketMasterDevice) -> dict[str, Any]:
    req_id = payload.get("id")
    method = payload.get("method", "")
    params = payload.get("params") or {}

    def ok(result: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def err(code: int, message: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok({
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "pocketmaster-tone-studio", "version": "3.0.0"},
        })

    if method in ("notifications/initialized", "ping"):
        return ok({})

    if method == "tools/list":
        return ok({"tools": TOOLS_SPEC})

    if method == "tools/call":
        tool_name = params.get("name", "")
        args = params.get("arguments") or {}
        try:
            res = _dispatch_tool(tool_name, args, device)
            return ok({
                "content": [{"type": "text", "text": json.dumps(res, indent=2, ensure_ascii=False)}],
                "isError": False,
            })
        except Exception as exc:
            return ok({
                "content": [{"type": "text", "text": f"Error: {exc}"}],
                "isError": True,
            })

    return err(-32601, f"Method not found: {method}")


def _dispatch_tool(name: str, args: dict[str, Any], device: PocketMasterDevice) -> Any:
    if name == "pm_get_status":
        if args.get("autoConnect", True) and not device.is_connected:
            try:
                device.connect()
            except Exception as exc:
                return {"connected": False, "error": str(exc)}
        if not device.is_connected:
            return {"connected": False}
        return {
            "connected": True,
            "inputPort": device.connected_input,
            "liveState": device.read_live_state(),
            "userClones": device.read_user_clone_names(),
            "userIRs": device.read_user_ir_names(),
        }

    if name == "pm_list_catalog":
        cat = enrich_catalog(get_pm_data().build_catalog())
        mod = args.get("module")
        if mod and mod in cat:
            return {mod: cat[mod]}
        return {
            m: [{"id": e["id"], "name": e["name"], "prototype": e.get("prototype"), "params": [p["name"] for p in e["params"]]} for e in v["effects"]]
            for m, v in cat.items()
        }

    if name == "pm_list_free_nams":
        return {"items": get_free_nam_catalog(DOWNLOADS_DIR, query=str(args.get("query", "")))}

    if name == "pm_list_recipes":
        return {"recipes": list_saved_recipes()}

    if name == "pm_save_and_apply_recipe":
        rec = ToneRecipe.model_validate(args["recipe"])
        saved_path = save_recipe_file(rec)
        applied = None
        if args.get("applyNow", True):
            if not device.is_connected:
                device.connect()
            applied = apply_tone_recipe(device, rec)
        return {"savedPath": str(saved_path), "applied": applied}

    if name == "pm_set_drop_tune":
        if not device.is_connected:
            device.connect()
        st = max(-12, min(0, int(args["semitones"])))
        if st == 0:
            device.set_module_enabled("FX2", False)
        else:
            device.set_effect_type("FX2", 117)
            device.set_parameter("FX2", "Low Pitch", st, fx_id=117)
            device.set_parameter("FX2", "Dry", 0, fx_id=117)
            device.set_parameter("FX2", "H-Vol", 0, fx_id=117)
            device.set_parameter("FX2", "L-Vol", 100, fx_id=117)
            device.set_module_enabled("FX2", True)
        return {"ok": True, "semitones": st}

    if name == "pm_tweak_param":
        if not device.is_connected:
            device.connect()
        mod = args["module"]
        fx_id = None
        if "effect" in args and args["effect"] is not None:
            fx_id = device.set_effect_type(mod, args["effect"])
        if "param" in args and "value" in args:
            if fx_id is None:
                st = device.read_live_state() or {}
                fx_id = st.get("modules", {}).get(mod, {}).get("effectId")
            device.set_parameter(mod, args["param"], args["value"], fx_id=fx_id)
        if "enabled" in args and args["enabled"] is not None:
            device.set_module_enabled(mod, bool(args["enabled"]))
        return {"ok": True, "module": mod}

    if name == "pm_normalize_preset_volumes":
        return {"normalized": normalize_all_saved_recipes(int(args.get("targetVolume", 72)))}

    if name == "pm_analyze_audio_file":
        clip, sr = load_audio_clip(
            Path(args["filePath"]),
            start_sec=float(args.get("startSec", 0.0)),
            duration_sec=float(args.get("durationSec", 12.0)),
        )
        return analyze_guitar_clip(clip, sr)

    raise ValueError(f"Unknown MCP tool: {name}")
