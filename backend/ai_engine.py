"""
Built-in AI Guitar Tone Engineer for PocketMaster Tone Studio v2.
Supports:
  - Local Ollama (http://localhost:11434) — free & offline!
  - Local LM Studio / OpenAI / OpenRouter (any OpenAI-compatible endpoint)
  - Google Gemini API (REST)
  - Built-in Offline Smart Rule Engine (no AI key or local LLM required!)
"""
from __future__ import annotations

import json
import re
from typing import Any, Optional

import httpx

from backend.pocketmaster.data import PocketMasterData
from backend.recipes import ToneRecipe


def detect_ollama_models(base_url: str = "http://localhost:11434") -> dict[str, Any]:
    url = base_url.rstrip("/")
    try:
        with httpx.Client(timeout=2.5) as client:
            resp = client.get(f"{url}/api/tags")
            resp.raise_for_status()
            data = resp.json()
        models = [m.get("name") for m in data.get("models", []) if m.get("name")]
        return {"available": True, "baseUrl": url, "models": models}
    except Exception as exc:
        return {"available": False, "baseUrl": url, "models": [], "error": str(exc)}


def _build_system_prompt(data: PocketMasterData) -> str:
    cat = data.build_catalog()
    compact_lines = []
    for m in ("NR", "FX1", "DRV", "AMP", "IR", "EQ", "FX2", "DLY", "RVB"):
        fx_list = ", ".join(f"{e['id']}:{e['name']}" for e in cat[m]["effects"][:22])
        compact_lines.append(f"- {m}: {fx_list}")
    catalog_text = "\n".join(compact_lines)

    return f"""You are a world-class studio guitar tone engineer programming a Sonicake Pocket Master pedal.
Given a song/artist/tone description, guitar pickup type, and optional tuning/audio analysis, output ONLY a valid JSON object matching this exact schema (no markdown fences, no commentary):
{{
  "name": "ShortName (<=10 chars)",
  "song": "Song Title",
  "artist": "Artist Name",
  "guitarPickup": "user pickup string",
  "notes": "2-3 sentences explaining the rig, pickup switch position, and tuning tip in the user's language",
  "ampMode": "factory",
  "presetVolume": 75,
  "presetBpm": 120,
  "modules": {{
    "NR": {{"enabled": true, "effect": 1, "params": {{"THRE": 35}}}},
    "FX1": {{"enabled": false}},
    "DRV": {{"enabled": true, "effect": 201, "params": {{"Gain": 20, "Tone": 55, "Vol": 78}}}},
    "AMP": {{"enabled": true, "effect": 317, "params": {{"Gain": 76, "Bass": 64, "Middle": 40, "Treble": 64, "Pres": 56, "Vol": 58}}}},
    "IR": {{"enabled": true, "effect": 415, "params": {{"Vol": 62}}}},
    "EQ": {{"enabled": true, "effect": 501, "params": {{"125Hz": 10, "400Hz": 0, "800Hz": -18, "1.6kHz": 6, "4kHz": -8, "Vol": 55}}}},
    "FX2": {{"enabled": false}},
    "DLY": {{"enabled": false}},
    "RVB": {{"enabled": true, "effect": 802, "params": {{"Mix": 12, "Decay": 24}}}}
  }}
}}

EXACT Pocket Master effect IDs:
{catalog_text}

Rules:
1. Only use effect IDs listed above.
2. Key parameter names:
   - Gate(1): THRE (0..100)
   - COMP 1(101): Sustain, Vol (0..100)
   - Scream(201)/Butter OD(202): Gain, Tone, Vol (0..100)
   - High-gain AMPs (308..320): Gain, Pres, Vol, Bass, Middle, Treble (0..100)
   - Jazz 120(305): Vol, Bass, Middle, Treble, Bright (0..100)
   - IR(401..420): Vol (0..100)
   - GT EQ 1(501): 125Hz, 400Hz, 800Hz, 1.6kHz, 4kHz (-50..50), Vol (0..100)
   - A-Chorus(106): Depth (0..100), Rate (0.1..10), Tone (0..100), Sync (0..100)
   - Pitch(117): High (0..24), Low Pitch (-24..0), Dry, H-Vol, L-Vol (0..100)
   - Room(802)/Hall(803)/Plate 1(805): Mix, Decay (0..100)
3. Keep high-gain mixes clean: moderate amp gain + Scream boost, gentle Room reverb (Mix 10-16), tame harsh highs above 4kHz.
4. Return ONLY valid JSON."""


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


def _offline_smart_recipe(
    query: str,
    guitar_pickup: str,
    tuning: str,
    lang: str,
    audio_analysis: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Deterministic studio-grade fallback engine when no LLM is configured."""
    q = query.lower()
    bpm = int((audio_analysis or {}).get("estimatedBpm") or 120)
    is_single = "single" in guitar_pickup.lower() or "сингл" in guitar_pickup.lower()

    # Detect style archetype
    if any(k in q for k in ("nothing else", "clean", "ballad", "jazz", "pink floyd", "shine on", "fade to black intro", "клин", "чист")):
        style = "clean"
    elif any(k in q for k in ("metallica", "master of puppets", "thrash", "megadeth", "slayer", "pantera")):
        style = "thrash"
    elif any(k in q for k in ("disturbed", "stricken", "slipknot", "korn", "rammstein", "modern", "djent", "metalcore", "meshuggah")):
        style = "modern_metal"
    elif any(k in q for k in ("high on fire", "sleep", "sabbath", "stoner", "doom", "sludge", "kyuss", "mastodon")):
        style = "sludge"
    elif any(k in q for k in ("ac/dc", "acdc", "led zeppelin", "guns", "nirvana", "rock", "blues", "jimi", "hendrix", "crunch")):
        style = "rock"
    else:
        gs = (audio_analysis or {}).get("estimatedGainStyle", "high_gain_classic")
        style = "clean" if gs == "clean" else ("rock" if gs in ("edge_of_breakup", "crunch") else "modern_metal")

    parts = [p.strip() for p in re.split(r"\s[-—–]\s", query.strip(), maxsplit=1)]
    artist = parts[0] if len(parts) == 2 else "Custom"
    song = parts[1] if len(parts) == 2 else query.strip() or "Studio Tone"
    short_name = re.sub(r"[^A-Za-z0-9 ]", "", song)[:10].strip() or "AI Tone"

    if style == "clean":
        modules = {
            "NR": {"enabled": False, "effect": 1, "params": {"THRE": 15}},
            "FX1": {"enabled": True, "effect": 101, "params": {"Sustain": 42, "Vol": 64}},
            "DRV": {"enabled": False},
            "AMP": {"enabled": True, "effect": 305, "params": {"Vol": 65, "Bass": 58, "Middle": 52, "Treble": 64, "Bright": 45}},
            "IR": {"enabled": True, "effect": 408, "params": {"Vol": 64}},
            "EQ": {"enabled": False},
            "FX2": {"enabled": True, "effect": 106, "params": {"Depth": 46, "Rate": 0.6, "Tone": 58, "Sync": 0}},
            "DLY": {"enabled": True, "effect": 701, "params": {"Mix": 16, "Time": 380, "F.Back": 22, "Sync": 0, "Trail": 1}},
            "RVB": {"enabled": True, "effect": 803, "params": {"Mix": 30, "Decay": 56}},
        }
        note_map = {
            "ru": f"Кристальный клин под «{query}» на базе Roland JC-120 (Jazz 120) + аналоговый хорус + мягкий компрессор и Hall.",
            "de": f"Kristallklarer Clean-Sound für „{query}“ auf Basis von Roland JC-120 (Jazz 120) + Analog-Chorus + Kompressor & Hall.",
            "en": f"Shimmering clean rig for '{query}' based on Roland JC-120 (Jazz 120) + analog chorus + compressor & hall reverb.",
        }
    elif style == "thrash":
        modules = {
            "NR": {"enabled": True, "effect": 1, "params": {"THRE": 42}},
            "FX1": {"enabled": False},
            "DRV": {"enabled": True, "effect": 201, "params": {"Gain": 24 if is_single else 18, "Tone": 58, "Vol": 82}},
            "AMP": {"enabled": True, "effect": 317, "params": {"Gain": 80 if is_single else 76, "Bass": 64, "Middle": 38, "Treble": 66, "Pres": 58, "Vol": 58}},
            "IR": {"enabled": True, "effect": 415, "params": {"Vol": 62}},
            "EQ": {"enabled": True, "effect": 501, "params": {"125Hz": 12, "400Hz": 2, "800Hz": -22, "1.6kHz": 8, "4kHz": -6, "Vol": 56}},
            "FX2": {"enabled": False},
            "DLY": {"enabled": False},
            "RVB": {"enabled": True, "effect": 802, "params": {"Mix": 10, "Decay": 20}},
        }
        note_map = {
            "ru": f"Злой собранный трэш-саунд под «{query}»: Calif DualM + классическая «галочка» Mesa на GT EQ 1 (-22 на 800Hz) + грелка Scream.",
            "de": f"Straffer Thrash-Sound für „{query}“: Calif DualM + klassische Mesa V-Kurve am GT EQ 1 (-22 bei 800Hz) + Scream Boost.",
            "en": f"Razor-tight thrash rig for '{query}': Calif DualM + classic Mesa V-curve on GT EQ 1 (-22 at 800Hz) + Scream boost.",
        }
    elif style == "sludge":
        modules = {
            "NR": {"enabled": True, "effect": 1, "params": {"THRE": 35}},
            "FX1": {"enabled": False},
            "DRV": {"enabled": True, "effect": 201, "params": {"Gain": 26, "Tone": 50, "Vol": 78}},
            "AMP": {"enabled": True, "effect": 315, "params": {"Gain": 78, "Bass": 68, "Middle": 64, "Treble": 52, "Pres": 44, "Vol": 58}},
            "IR": {"enabled": True, "effect": 414, "params": {"Vol": 62}},
            "EQ": {"enabled": True, "effect": 501, "params": {"125Hz": 14, "400Hz": 12, "800Hz": 4, "1.6kHz": -4, "4kHz": -14, "Vol": 55}},
            "FX2": {"enabled": False},
            "DLY": {"enabled": False},
            "RVB": {"enabled": True, "effect": 802, "params": {"Mix": 12, "Decay": 24}},
        }
        note_map = {
            "ru": f"Массивный стоунер/сладж под «{query}»: Soldano Sol 100 LD + жирная нижняя середина на EQ + тёплый срез песка на 4kHz.",
            "de": f"Massiver Stoner/Sludge-Tone für „{query}“: Soldano Sol 100 LD + fette Tiefmitten am EQ + sanfte Höhen bei 4kHz.",
            "en": f"Massive sludge/stoner tone for '{query}': Soldano Sol 100 LD + thick low-mids + smooth 4kHz rolloff.",
        }
    elif style == "rock":
        modules = {
            "NR": {"enabled": True, "effect": 1, "params": {"THRE": 25}},
            "FX1": {"enabled": False},
            "DRV": {"enabled": True, "effect": 202, "params": {"Gain": 32, "Tone": 56, "Vol": 70}},
            "AMP": {"enabled": True, "effect": 308, "params": {"Gain": 66, "Bass": 58, "Middle": 64, "Treble": 60, "Pres": 54, "Vol": 60}},
            "IR": {"enabled": True, "effect": 410, "params": {"Vol": 62}},
            "EQ": {"enabled": False},
            "FX2": {"enabled": False},
            "DLY": {"enabled": False},
            "RVB": {"enabled": True, "effect": 802, "params": {"Mix": 16, "Decay": 28}},
        }
        note_map = {
            "ru": f"Классический британский рок-кранч под «{query}»: Marshall Brit 800 + кабинет Greenback 4x12 + Butter OD.",
            "de": f"Klassischer britischer Rock-Crunch für „{query}“: Marshall Brit 800 + Greenback 4x12 + Butter OD.",
            "en": f"Classic British rock crunch for '{query}': Marshall Brit 800 + Greenback 4x12 + Butter OD.",
        }
    else:  # modern_metal
        modules = {
            "NR": {"enabled": True, "effect": 1, "params": {"THRE": 46}},
            "FX1": {"enabled": False},
            "DRV": {"enabled": True, "effect": 201, "params": {"Gain": 16, "Tone": 62, "Vol": 84}},
            "AMP": {"enabled": True, "effect": 312, "params": {"Gain": 78, "Bass": 62, "Middle": 46, "Treble": 62, "Pres": 56, "Vol": 58}},
            "IR": {"enabled": True, "effect": 412, "params": {"Vol": 62}},
            "EQ": {"enabled": True, "effect": 501, "params": {"125Hz": 10, "400Hz": -4, "800Hz": -12, "1.6kHz": 8, "4kHz": -10, "Vol": 56}},
            "FX2": {"enabled": False},
            "DLY": {"enabled": False},
            "RVB": {"enabled": True, "effect": 802, "params": {"Mix": 10, "Decay": 18}},
        }
        note_map = {
            "ru": f"Сверхсобранный модерн-метал под «{query}»: Diezel Dizzy VH + Dizzy 4x12 + агрессивная грелка Scream.",
            "de": f"Ultrastrafter Modern-Metal für „{query}“: Diezel Dizzy VH + Dizzy 4x12 + straffer Scream-Boost.",
            "en": f"Ultra-tight modern metal rig for '{query}': Diezel Dizzy VH + Dizzy 4x12 + tight Scream boost.",
        }

    return {
        "name": short_name,
        "song": song,
        "artist": artist,
        "guitarPickup": guitar_pickup,
        "notes": note_map.get(lang, note_map["en"]),
        "ampMode": "factory",
        "presetVolume": 75,
        "presetBpm": bpm,
        "modules": modules,
    }


def generate_ai_recipe(
    query: str,
    data: PocketMasterData,
    ai_settings: dict[str, Any],
    guitar_pickup: str = "Ibanez GIO 170 (bridge humbucker)",
    tuning: str = "E Standard",
    lang: str = "ru",
    audio_analysis: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """
    Generate a validated ToneRecipe using the user's configured AI provider
    (Ollama, LM Studio/OpenAI, Gemini, or built-in offline engine).
    """
    provider = (ai_settings.get("aiProvider") or "offline").lower()
    sys_prompt = _build_system_prompt(data)
    user_prompt = (
        f"Song / Tone request: {query}\n"
        f"Guitar & pickup: {guitar_pickup}\n"
        f"Guitar tuning: {tuning}\n"
        f"Output notes language: {lang}\n"
    )
    if audio_analysis:
        slim = {k: v for k, v in audio_analysis.items() if k != "spectrumCurve"}
        user_prompt += f"Measured audio spectrum of reference track: {json.dumps(slim)}\n"

    raw_dict: Optional[dict[str, Any]] = None
    used_engine = provider

    try:
        if provider == "ollama":
            base = (ai_settings.get("ollamaUrl") or "http://localhost:11434").rstrip("/")
            model = ai_settings.get("ollamaModel") or "qwen2.5"
            with httpx.Client(timeout=60.0) as client:
                r = client.post(
                    f"{base}/api/chat",
                    json={
                        "model": model,
                        "stream": False,
                        "format": "json",
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                r.raise_for_status()
                content = r.json()["message"]["content"]
            raw_dict = _extract_json(content)
            used_engine = f"ollama:{model}"

        elif provider in ("openai", "lmstudio", "openrouter"):
            default_url = (
                "http://localhost:1234/v1" if provider == "lmstudio"
                else ("https://openrouter.ai/api/v1" if provider == "openrouter" else "https://api.openai.com/v1")
            )
            base = (ai_settings.get("openaiBaseUrl") or default_url).rstrip("/")
            model = ai_settings.get("openaiModel") or ("local-model" if provider == "lmstudio" else "gpt-4o-mini")
            headers = {"Content-Type": "application/json"}
            if ai_settings.get("openaiApiKey"):
                headers["Authorization"] = f"Bearer {ai_settings['openaiApiKey']}"
            with httpx.Client(timeout=45.0) as client:
                r = client.post(
                    f"{base}/chat/completions",
                    headers=headers,
                    json={
                        "model": model,
                        "temperature": 0.4,
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                r.raise_for_status()
                content = r.json()["choices"][0]["message"]["content"]
            raw_dict = _extract_json(content)
            used_engine = f"{provider}:{model}"

        elif provider == "gemini":
            api_key = ai_settings.get("geminiApiKey") or ""
            model = ai_settings.get("geminiModel") or "gemini-2.5-flash"
            if not api_key:
                raise ValueError("Gemini API key is empty")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            with httpx.Client(timeout=45.0) as client:
                r = client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": f"{sys_prompt}\n\n{user_prompt}"}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
                    },
                )
                r.raise_for_status()
                content = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            raw_dict = _extract_json(content)
            used_engine = f"gemini:{model}"
    except Exception as exc:
        # Clean fallback to offline smart engine with clear warning
        raw_dict = _offline_smart_recipe(query, guitar_pickup, tuning, lang, audio_analysis)
        used_engine = f"offline_fallback ({exc})"

    if raw_dict is None:
        raw_dict = _offline_smart_recipe(query, guitar_pickup, tuning, lang, audio_analysis)
        used_engine = "offline"

    # Validate & sanitize through ToneRecipe Pydantic schema
    recipe = ToneRecipe.model_validate(raw_dict)
    return {"recipe": recipe.model_dump(), "engine": used_engine}
