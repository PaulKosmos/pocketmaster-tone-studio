# PocketMaster Tone Studio

**Desktop studio controller, NAM-to-Clone converter, TONE3000 browser, Studio Cab Match IR generator, and MCP AI Agent bridge for the Sonicake Pocket Master.**

> *Unofficial open-source community project. Not affiliated with, endorsed by, or sponsored by Sonicake or TONE3000. All brand and amplifier names belong to their respective owners.*

![PocketMaster Tone Studio — Obsidian Dark](docs/screenshots/pedalboard-dark.png)

---

## Features / Возможности

- **Live USB-MIDI Signal Chain (`Педалборд`):** Real-time bidirectional control over all 9 Sonicake Pocket Master blocks (`NR`, `FX1`, `DRV`, `AMP / Clone`, `IR`, `EQ`, `FX2`, `DLY`, `RVB`), Factory AMP ↔ NAM Clone switching, tactile 3D rotary knobs, 5-band vertical Graphic EQ, 1-click **Virtual Drop Tune (`FX2 Pitch`: E → Eb / D / C# / C)**, and real-world gear prototype guides.
- **Fast `.nam` → `.clo` Converter + Free NAM Catalog:** Vectorized NumPy/SciPy Wiener-Hammerstein converter (classic WaveNet & v0.7 SlimmableContainer) with audio preview and direct upload to `Clone 1–5`. Includes 10+ curated free open-source NAM captures (no API key required!).
- **TONE3000 OAuth 2.0 PKCE Integration:** Sign in securely with your **Publishable Key (`t3k_pub_...`)** — browse, search, open the interactive TONE3000 picker, or paste any `tone3000.com/tones/...` link to convert & upload straight to your pedal. *(Your Secret Key is never needed.)*
- **Song Tone & Studio Cab Match (`Тон песни`):**
  - Generate full 9-block song rigs by song title using local **Ollama / LM Studio**, cloud **Gemini / OpenAI**, or the built-in **offline engine**.
  - Drop any MP3 / M4A / WAV / FLAC track, select 5–15 seconds of guitar riff on the interactive waveform, analyze BPM & spectrum, and synthesize a loudness-normalized 512-tap **Studio Cab Match IR** directly into `User IR 1–5`.
- **Editable Preset Library & Guitar Profiles (`Пресеты` & `Мои гитары`):** Volume-matched song presets with 1-click loudness normalization, inline editor, JSON import/export, and multi-guitar profile switcher in the top bar.
- **Built-in MCP Server for External AI Agents:** Exposes `http://127.0.0.1:8742/mcp` so **Antigravity**, **Claude Code**, **Codex**, or **Cursor** can inspect your connected Pocket Master, dial custom tones, and upload presets directly on request.
- **Themes & Languages:** **Obsidian (Dark)** & **Ceramic (Light)** themes + **RU / DE / EN** interface.

| Ceramic Light Theme | Preset Library |
|---|---|
| ![Ceramic Light](docs/screenshots/pedalboard-light.png) | ![Presets](docs/screenshots/presets.png) |

---

## Quick Start (Windows `.exe`) / Быстрый запуск

1. Download **`PocketMasterToneStudio-v3.1-Windows.zip`** from the **[Releases](../../releases)** page and unzip it anywhere.
2. Connect your **Sonicake Pocket Master** via USB *(make sure official Sonicake Manager is closed so the Windows MIDI port is free)*.
3. Run **`PocketMasterToneStudio.exe`** and click **Connect USB** (`Подключить USB`).

> **Note about Windows SmartScreen:** Because this open-source `.exe` is not signed with a paid commercial code-signing certificate, Windows Defender SmartScreen may show *"Windows protected your PC"* on first launch. Click **More info → Run anyway** (*Подробнее → Выполнить в любом случае*), or build from source below.

---

## Connecting TONE3000

1. Sign in at [tone3000.com](https://www.tone3000.com) → **Settings → API Keys**.
2. Copy **ONLY your Publishable Key** (`t3k_pub_...`). **Never enter your Secret Key (`t3k_cs_...`).**
3. If asked for a Redirect URI, add: `http://127.0.0.1:8742/api/tone3000/callback`
4. Paste `t3k_pub_...` in **NAM & FX Browser → TONE3000** (or **AI, MCP & Setup**) and click **Save Key & Sign In**.

---

## Connecting External AI Agents (MCP)

While `PocketMasterToneStudio.exe` is running, it hosts a local MCP server at `http://127.0.0.1:8742/mcp`.
Open **AI, MCP & Setup** inside the app and click **Copy Config** for **Antigravity**, **Claude Code**, **Codex**, or **Cursor**.

---

## Building From Source / Сборка из исходников

Requirements: **Python 3.11+**, **Node.js 20+**.

```powershell
# 1. Python environment
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# 2. Build React UI
cd frontend
npm install
npm run build
cd ..

# 3. Run from source
.\.venv\Scripts\python.exe desktop.py

# 4. (Optional) Package standalone Windows .exe
.\.venv\Scripts\pip.exe install pyinstaller pillow
.\.venv\Scripts\python.exe build_exe.py
```

---

## Credits & License

Released under the [MIT License](LICENSE). See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for upstream protocol credits (`Skyggedans/SonicMaster`, MIT License).
