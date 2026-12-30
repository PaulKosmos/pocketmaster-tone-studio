"""
Unified Tone Recipe schema and executor for Sonicake Pocket Master.
A Tone Recipe describes a complete song rig: optional NAM Clone (.nam -> .clo),
optional custom/Match-EQ IR (.wav), and full 9-block Pocket Master settings.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Callable, Optional

from pydantic import BaseModel, Field
import soundfile as sf

from backend.pocketmaster.nam_converter import generate_clo_from_nam
from backend.pocketmaster.protocol import (
    audio_to_device_ir_samples,
    decode_clo,
    encode_clo,
)
from backend.paths import APP_DIR, DOWNLOADS_DIR, PRESETS_DIR
from backend.pocketmaster.transport import PocketMasterDevice

PROJECT_ROOT = APP_DIR
CLO_CACHE_DIR = DOWNLOADS_DIR / "clo_cache"


class ModuleRecipe(BaseModel):
    enabled: Optional[bool] = None
    effect: Optional[int | str] = None
    params: dict[str, float | int] = Field(default_factory=dict)


class NamRecipe(BaseModel):
    namPath: Optional[str] = None
    cloPath: Optional[str] = None
    cloneSlot: int = Field(default=0, ge=0, le=4, description="0..4 = User Clone 1..5")
    cloneName: str = "AI Clone"
    isFullRig: bool = False


class IrRecipe(BaseModel):
    wavPath: str
    irSlot: int = Field(default=0, ge=0, le=4, description="0..4 = User IR 1..5")
    irName: str = "MatchEQ"


class ToneRecipe(BaseModel):
    name: str = "CustomTone"
    song: str = ""
    artist: str = ""
    guitarPickup: str = "humbucker"
    notes: str = ""
    ampMode: str = Field(default="factory", pattern="^(factory|clone)$")
    presetVolume: int = Field(default=75, ge=0, le=100)
    presetBpm: int = Field(default=120, ge=40, le=260)
    chainOrder: Optional[list[str]] = None
    nam: Optional[NamRecipe] = None
    customIr: Optional[IrRecipe] = None
    modules: dict[str, ModuleRecipe] = Field(default_factory=dict)
    saveToSlot: Optional[int] = Field(default=None, ge=1, le=50)


def _resolve_asset_path(raw_path: str) -> Path:
    p = Path(raw_path)
    if p.exists():
        return p
    # Portable fallback if moved to another machine / EXE folder
    rel_idx = raw_path.lower().find("downloads")
    if rel_idx != -1:
        cand = APP_DIR / raw_path[rel_idx:].replace("\\", "/")
        if cand.exists():
            return cand
    cand2 = APP_DIR / raw_path
    return cand2 if cand2.exists() else p


def convert_or_load_clo(
    nam_path: Optional[str] = None,
    clo_path: Optional[str] = None,
    progress_cb: Optional[Callable[[str, float], None]] = None,
) -> tuple[Any, Path]:
    if clo_path:
        p = _resolve_asset_path(clo_path)
        if p.exists():
            return decode_clo(p.read_bytes()), p
    if not nam_path:
        raise ValueError("Either namPath or cloPath must be provided")

    src = _resolve_asset_path(nam_path)
    if not src.exists():
        # Auto-download from built-in free open-source NAM catalog if referenced by filename
        from backend.nam_catalog import FREE_NAM_CATALOG, download_free_nam

        match = next((x for x in FREE_NAM_CATALOG if x["filename"] == src.name), None)
        if match:
            if progress_cb:
                progress_cb(f"Downloading {match['name']}", 0.05)
            _, src = download_free_nam(match["id"], DOWNLOADS_DIR)
    nam_text = src.read_text(encoding="utf-8")
    digest = hashlib.sha256(nam_text.encode("utf-8")).hexdigest()[:16]
    CLO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cached = CLO_CACHE_DIR / f"{src.stem}_{digest}.clo"

    if cached.exists():
        if progress_cb:
            progress_cb("Loaded cached .clo profile", 1.0)
        return decode_clo(cached.read_bytes()), cached

    profile = generate_clo_from_nam(nam_text, progress_cb=progress_cb)
    cached.write_bytes(encode_clo(profile))
    return profile, cached


def apply_tone_recipe(
    device: PocketMasterDevice,
    recipe: ToneRecipe,
    progress_cb: Optional[Callable[[str, float], None]] = None,
) -> dict[str, Any]:
    """
    Apply a complete ToneRecipe to a live connected Sonicake Pocket Master.
    """
    if not device.is_connected:
        raise RuntimeError("Pocket Master is not connected")

    report: dict[str, Any] = {
        "recipeName": recipe.name,
        "steps": [],
        "warnings": [],
    }

    # 1. Optional NAM -> .clo conversion & upload to User Clone slot
    if recipe.nam is not None:
        if progress_cb:
            progress_cb("Converting/loading NAM clone", 0.1)
        profile, clo_file = convert_or_load_clo(
            nam_path=recipe.nam.namPath,
            clo_path=recipe.nam.cloPath,
            progress_cb=progress_cb,
        )
        if progress_cb:
            progress_cb(f"Uploading clone to slot {recipe.nam.cloneSlot + 1}", 0.5)
        res = device.upload_clone(
            slot=recipe.nam.cloneSlot,
            name=recipe.nam.cloneName,
            profile=profile,
        )
        report["steps"].append({
            "action": "upload_clone",
            "slot": recipe.nam.cloneSlot + 1,
            "name": recipe.nam.cloneName,
            "cloFile": str(clo_file),
            "result": res,
        })
        if res != "committed":
            report["warnings"].append(f"Clone upload result: {res}")

    # 2. Optional Custom / Match-EQ IR upload to User IR slot
    if recipe.customIr is not None:
        if progress_cb:
            progress_cb(f"Uploading IR to User IR slot {recipe.customIr.irSlot + 1}", 0.65)
        audio, sr = sf.read(str(_resolve_asset_path(recipe.customIr.wavPath)), dtype="float64")
        samples = audio_to_device_ir_samples(audio, sr)
        res = device.upload_ir(
            slot=recipe.customIr.irSlot,
            name=recipe.customIr.irName,
            samples_int24=samples,
        )
        report["steps"].append({
            "action": "upload_ir",
            "slot": recipe.customIr.irSlot + 1,
            "name": recipe.customIr.irName,
            "result": res,
        })
        if res != "committed":
            report["warnings"].append(f"IR upload result: {res}")

    # 3. Chain order (if specified)
    if recipe.chainOrder:
        try:
            device.set_chain_order(recipe.chainOrder)
            report["steps"].append({"action": "chain_order", "order": recipe.chainOrder})
        except KeyError as exc:
            report["warnings"].append(f"Unsupported chain order: {exc}")

    # 4. Amp mode (factory vs clone)
    is_clone = recipe.ampMode == "clone"
    device.set_amp_mode(is_clone)
    report["steps"].append({"action": "amp_mode", "mode": recipe.ampMode})

    # If using NAM in clone mode, select the target Clone slot effect (901..905)
    if is_clone and recipe.nam is not None and "Clone" not in recipe.modules:
        clone_fx_id = 901 + recipe.nam.cloneSlot
        device.set_effect_type("Clone", clone_fx_id)
        report["steps"].append({"action": "select_clone_slot", "fxId": clone_fx_id})

    # If uploading custom IR and user didn't explicitly specify IR effect, select User IR slot (416..420)
    if recipe.customIr is not None and "IR" not in recipe.modules:
        ir_fx_id = 416 + recipe.customIr.irSlot
        device.set_effect_type("IR", ir_fx_id)
        device.set_module_enabled("IR", True)
        report["steps"].append({"action": "select_user_ir_slot", "fxId": ir_fx_id})

    # 5. Apply each module's effect model, parameters, and enable toggle
    for mod_name, mod_cfg in recipe.modules.items():
        try:
            mod_id = device.data.module_id(mod_name)
        except KeyError as exc:
            report["warnings"].append(str(exc))
            continue

        fx_id: Optional[int] = 1 if mod_id == 0 else None
        if mod_cfg.effect is not None and mod_id != 0:
            try:
                fx_id = device.set_effect_type(mod_id, mod_cfg.effect)
                report["steps"].append({
                    "action": "set_effect",
                    "module": mod_name,
                    "effect": mod_cfg.effect,
                    "fxId": fx_id,
                })
            except Exception as exc:
                report["warnings"].append(f"{mod_name} effect error: {exc}")

        for p_key, p_val in mod_cfg.params.items():
            try:
                device.set_parameter(mod_id, p_key, p_val, fx_id=fx_id)
            except Exception as exc:
                report["warnings"].append(f"{mod_name}.{p_key}={p_val} error: {exc}")

        if mod_cfg.enabled is not None and mod_id <= 8:
            device.set_module_enabled(mod_id, mod_cfg.enabled)

    # 6. Volume & BPM
    device.set_preset_volume(recipe.presetVolume)
    device.set_preset_bpm(recipe.presetBpm)

    # 7. Optional save to User Preset slot (1..50)
    if recipe.saveToSlot is not None:
        saved = device.save_preset(recipe.saveToSlot, recipe.name[:10])
        report["steps"].append({
            "action": "save_preset",
            "slot": recipe.saveToSlot,
            "name": recipe.name[:10],
            "ok": saved,
        })

    if progress_cb:
        progress_cb("Applied to Pocket Master", 1.0)

    report["liveState"] = device.read_live_state()
    return report


def list_saved_recipes() -> list[dict[str, Any]]:
    PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for p in sorted(PRESETS_DIR.glob("*.json")):
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
            obj["_file"] = p.name
            out.append(obj)
        except Exception:
            continue
    return out


def save_recipe_file(recipe: ToneRecipe) -> Path:
    PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in recipe.name).strip("_") or "recipe"
    path = PRESETS_DIR / f"{safe}.json"
    path.write_text(recipe.model_dump_json(indent=2), encoding="utf-8")
    return path
