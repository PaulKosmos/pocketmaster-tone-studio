# PocketMaster Tone Studio

**Clone & recreate any song's guitar tone directly on your Sonicake Pocket Master.**

Give it a **song name** or drop a **real audio track** — PocketMaster Tone Studio breaks down the rig, converts real **Neural Amp Modeler (`.nam`)** tube amp captures into Pocket Master clones, captures the studio EQ/cabinet imprint from the actual recording (**Studio Cab Match IR**), dials all 9 effect blocks for *your* specific guitar and pickups, and loads the finished tone onto your pedal in one click.

> *Клонируй и воссоздавай гитарный звук любой песни прямо на **Sonicake Pocket Master**: введи название трека или загрузи аудиофайл → приложение подберёт и сконвертирует живой ламповый `.nam`-захват, снимет частотный слепок гитары с реальной записи (Studio Cab Match IR), настроит все 9 блоков под твою гитару и зальёт готовый пресет в педаль за один клик.*
>
> *Unofficial open-source community project. Not affiliated with, endorsed by, or sponsored by Sonicake or TONE3000. All brand and amplifier names belong to their respective owners.*

![PocketMaster Tone Studio — Obsidian Dark](docs/screenshots/pedalboard-dark.png)

---

## How Tone Cloning Works / Как создаётся звук песни

1. **Choose a Song — by Title or Audio File (`Тон песни` / `Song Tone`)**
   - **By Name:** Enter any artist & song (e.g. *Metallica — Master of Puppets*, *High on Fire — DII*, *Disturbed — Stricken*) + pick your guitar & pickups. The built-in AI Tone Engineer (local **Ollama / LM Studio**, **Gemini / OpenAI**, or built-in offline engine) builds the full 9-block signal chain.
   - **By Audio Track:** Drop any **MP3 / M4A / WAV / FLAC**, highlight 5–15 seconds of the guitar riff on the interactive waveform, and analyze its exact gain character, BPM, and 7-band tonal balance.
2. **Clone Real Tube Amps (`.nam` → `.clo`) & Match the Studio Recording**
   - Pull real **Neural Amp Modeler (`.nam`)** captures from the **built-in free catalog (no API key)**, **TONE3000** (OAuth 2.0 PKCE), or local `.nam` files and convert them on CPU into hardware-ready Pocket Master `.clo` clones with audio preview.
   - Generate a loudness-normalized 512-tap **Studio Cab Match IR** comparing the isolated song guitar against your amp and upload it straight into `User IR 1–5`.
3. **Upload, Play & Tweak Live Over USB-MIDI**
   - Load the complete rig (NAM Clone + Cab Match IR + all 9 blocks + unified preset volume) onto your Pocket Master in one click, tweak tactile 3D knobs & 5-band Graphic EQ live, or flip on **Virtual Drop Tune (`FX2 Pitch`)** to jam down-tuned songs without retuning strings.
   - **Bonus — AI Agent Control (MCP):** Connect **Antigravity**, **Claude Code**, **Codex**, or **Cursor** via the built-in MCP server (`http://127.0.0.1:8742/mcp`) and simply ask your agent to craft, refine, and upload custom song tones live.

---

## Key Features / Основные возможности

- **Song Tone Cloning & Studio Cab Match:** Create accurate song rigs from song titles or real audio clips with interactive waveform selection and loudness-normalized User IR matching.
- **Fast `.nam` → `.clo` Converter + Free NAM Catalog + TONE3000:** Vectorized NumPy/SciPy Wiener-Hammerstein converter (classic WaveNet & v0.7 SlimmableContainer), 10+ built-in free amp captures (Soldano SLO-100, Diezel Herbert, Mesa Mark IV, Peavey 5150, Marshall JCM800/JMP, Orange OD120, Fryette), plus full TONE3000 OAuth search, picker, and URL import.
- **Minimalist Responsive Signal Chain (`Педалборд`):** Live two-way USB-MIDI control of all 9 Pocket Master blocks (`NR`, `FX1`, `DRV`, `AMP / Clone`, `IR`, `EQ`, `FX2`, `DLY`, `RVB`), Factory ↔ NAM Clone toggle, 3D knurled knobs, 5-band vertical Graphic EQ, 1-click Virtual Drop Tune, and real-world gear prototype guides for all 110+ effects.
- **Editable Preset Library & Multi-Guitar Profiles:** Unified volume calibration across presets (`Match Volumes`), inline preset editor, JSON import/export, and clickable top-bar guitar/pickup switcher.
- **Obsidian (Dark) & Ceramic (Light) Themes + RU / DE / EN UI.**

| Ceramic Light Theme | Song Tone Cloning & Studio Cab Match |
|---|---|
| ![Ceramic Light](docs/screenshots/pedalboard-light.png) | ![Song Tone](docs/screenshots/song-tone.png) |

---

## Quick Start (Windows `.exe`) / Быстрый запуск

1. Download **`PocketMasterToneStudio-v3.1-Windows.zip`** from the **[Releases](../../releases)** page and unzip it anywhere.
2. Connect your **Sonicake Pocket Master** via USB *(close official Sonicake Manager so the Windows MIDI port is free)*.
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
