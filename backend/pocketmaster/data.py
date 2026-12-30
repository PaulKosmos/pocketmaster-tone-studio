"""
Loads Sonicake Pocket Master data tables (modules, effects, commands, capabilities).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from backend.paths import DATA_DIR

DEFAULT_DATA_DIR = DATA_DIR


class PocketMasterData:
    def __init__(self, data_dir: Path | str = DEFAULT_DATA_DIR) -> None:
        self.data_dir = Path(data_dir)
        self.modules: dict[int, str] = {
            int(k): v for k, v in self._load("modules.json").items()
        }
        self.module_ids_by_name: dict[str, int] = {
            v.upper(): k for k, v in self.modules.items()
        }
        self.capabilities: dict[str, Any] = self._load("device_capabilities.json")
        self.effects: dict[int, dict[str, Any]] = {
            int(k): v for k, v in self._load("effect_library.json").items()
        }
        self.commands: dict[str, Any] = self._load("command_library.json")
        self.algid_locations: dict[str, dict[str, int]] = self._load("algid_location_map.json")
        self.value_reverse_lookup: dict[str, float | int] = {
            k.upper(): v for k, v in self._load("value_reverse_lookup.json").items()
        }
        char_raw: dict[str, Optional[str]] = self._load("character_map.json")
        self.code_to_char: dict[str, Optional[str]] = {
            k.upper(): v for k, v in char_raw.items()
        }
        self.char_to_code: dict[str, str] = {
            v: k.upper() for k, v in char_raw.items() if v is not None
        }

        # Build signature -> fxId lookup per module
        name_to_id = {e["name"]: fx_id for fx_id, e in self.effects.items()}
        sig_raw = self._load("effect_signatures.json")
        self.effect_signatures: dict[int, dict[str, Any]] = {}
        for mod_str, spec in sig_raw.items():
            sig_to_id: dict[str, int] = {}
            for sig_hex, fx_name in spec["signatures"].items():
                fx_id = name_to_id.get(fx_name)
                if fx_id is not None:
                    sig_to_id[sig_hex.upper()] = fx_id
            self.effect_signatures[int(mod_str)] = {
                "offset": int(spec["offset"]),
                "length": int(spec["length"]),
                "sig_to_id": sig_to_id,
            }

        # Pocket Master allowed effect IDs per module
        pm_caps = self.capabilities["models"]["pocketMaster"]["effects"]
        self.pm_allowed_effects: dict[int, list[int]] = {}
        for mod_id in range(10):
            mod_str = str(mod_id)
            if mod_id == 0:
                self.pm_allowed_effects[0] = [1]
            elif pm_caps and mod_str in pm_caps:
                self.pm_allowed_effects[mod_id] = [int(x) for x in pm_caps[mod_str]]
            elif mod_str in self.commands.get("effectTypes", {}):
                self.pm_allowed_effects[mod_id] = sorted(
                    int(k) for k in self.commands["effectTypes"][mod_str].keys()
                )
            else:
                self.pm_allowed_effects[mod_id] = []

    def _load(self, filename: str) -> Any:
        with open(self.data_dir / filename, "r", encoding="utf-8") as f:
            return json.load(f)

    def module_id(self, module: int | str) -> int:
        if isinstance(module, int):
            return module
        key = module.strip().upper()
        if key.isdigit():
            return int(key)
        if key not in self.module_ids_by_name:
            raise KeyError(f"Unknown module: {module!r}")
        return self.module_ids_by_name[key]

    def find_effect_id(self, module_id: int, effect: int | str) -> int:
        if isinstance(effect, int):
            return effect
        if isinstance(effect, str) and effect.strip().isdigit():
            return int(effect.strip())
        needle = effect.strip().lower()
        allowed = self.pm_allowed_effects.get(module_id, [])
        for fx_id in allowed:
            fx = self.effects.get(fx_id)
            if fx and fx["name"].strip().lower() == needle:
                return fx_id
        # Substring fallback
        for fx_id in allowed:
            fx = self.effects.get(fx_id)
            if fx and needle in fx["name"].strip().lower():
                return fx_id
        raise KeyError(f"Effect {effect!r} not found in module {self.modules.get(module_id)}")

    def find_param_alg_id(self, fx_id: int, param: int | str) -> int:
        if isinstance(param, int):
            return param
        if isinstance(param, str) and param.strip().isdigit():
            return int(param.strip())
        fx = self.effects.get(fx_id)
        if not fx:
            raise KeyError(f"Unknown fx_id {fx_id}")
        needle = param.strip().lower()
        for p in fx.get("alg", []):
            if p["name"].strip().lower() == needle:
                return int(p["algId"])
        for p in fx.get("alg", []):
            if needle in p["name"].strip().lower():
                return int(p["algId"])
        raise KeyError(f"Param {param!r} not found for effect {fx['name']}")

    def frame_module_state(self, module_id: int, enabled: bool) -> str:
        return self.commands["moduleStates"][str(module_id)]["on" if enabled else "off"]

    def frame_amp_mode(self, clone_mode: bool) -> str:
        return self.commands["ampModes"]["clone" if clone_mode else "factory"]

    def frame_effect_type(self, module_id: int, fx_id: int) -> str:
        return self.commands["effectTypes"][str(module_id)][str(fx_id)]

    def frame_parameter(self, module_id: int, alg_id: int, value_key: str) -> str:
        param_table = self.commands["parameters"][str(module_id)][str(alg_id)]
        if value_key in param_table:
            return param_table[value_key]
        # Snap to nearest numeric key available in table
        try:
            target = float(value_key)
            best_k = min(param_table.keys(), key=lambda k: abs(float(k) - target))
            return param_table[best_k]
        except Exception as exc:
            raise KeyError(
                f"No parameter frame for mod={module_id} alg={alg_id} val={value_key}"
            ) from exc

    def frame_chain_order(self, chain_order: list[str] | str) -> str:
        key = "-".join(chain_order) if isinstance(chain_order, list) else chain_order
        return self.commands["chainOrderCommands"][key]

    def frame_select_preset(self, label: str) -> str:
        lbl = label.strip().upper()
        bank = "user" if lbl.startswith("P") else "factory"
        return self.commands["presetCommands"][bank][lbl]

    def reference_di_path(self) -> Path:
        return self.data_dir / "nam_reference_di_44100.f32"

    def build_catalog(self) -> dict[str, Any]:
        """Structured catalog of all Pocket Master modules, effects, and parameters."""
        out: dict[str, Any] = {}
        for mod_id in range(10):
            mod_name = self.modules[mod_id]
            fx_list = []
            for fx_id in self.pm_allowed_effects.get(mod_id, []):
                fx = self.effects.get(fx_id)
                if not fx:
                    continue
                fx_list.append({
                    "id": fx_id,
                    "name": fx["name"],
                    "description": fx.get("descriptionEn", ""),
                    "params": [
                        {
                            "algId": int(p["algId"]),
                            "name": p["name"],
                            "min": p.get("min", 0),
                            "max": p.get("max", 100),
                            "step": p.get("step", 1),
                            "default": p.get("defaultValue", 0),
                        }
                        for p in fx.get("alg", [])
                    ],
                })
            out[mod_name] = {
                "moduleId": mod_id,
                "effects": fx_list,
            }
        return out


_CACHED_DATA: Optional[PocketMasterData] = None


def get_pm_data() -> PocketMasterData:
    global _CACHED_DATA
    if _CACHED_DATA is None:
        _CACHED_DATA = PocketMasterData()
    return _CACHED_DATA
