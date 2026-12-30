"""
Built-in free open-source NAM catalog (works out of the box with NO API key!).
Curated from public GitHub Neural Amp Modeler collections (guitarlum/VoLum and
pelennor2170/NAM_models) with accurate Full-Rig vs Amp-Only classification.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import httpx

FREE_NAM_CATALOG: list[dict[str, Any]] = [
    {
        "id": "volum-slo100-v30-3",
        "name": "Soldano SLO-100 (High Gain + V30)",
        "brand": "Soldano",
        "style": "Sludge / Hard Rock / Metal",
        "gear": "full-rig",
        "isFullRig": True,
        "needsPocketMasterIR": False,
        "filename": "Soldano_SLO100_V30-SLO1-3.nam",
        "url": "https://raw.githubusercontent.com/guitarlum/VoLum/main/rigs/Soldano%20SLO100/V30-SLO1-3.nam",
        "description": {
            "ru": "Легендарный ламповый хай-гейн с жирной рычащей серединой и кабинетом Celestion V30 (High on Fire, Gary Moore, Van Halen).",
            "de": "Legendärer Röhren-High-Gain mit fetten Mitten und Celestion-V30-Box (High on Fire, Hard Rock, Metal).",
            "en": "Iconic tube high-gain lead amp with thick growling mids and Celestion V30 cab (High on Fire, Hard Rock, Metal).",
        },
    },
    {
        "id": "volum-slo100-amp-3",
        "name": "Soldano SLO-100 (Head Only / DI)",
        "brand": "Soldano",
        "style": "Sludge / Metal (Amp Only)",
        "gear": "amp",
        "isFullRig": False,
        "needsPocketMasterIR": True,
        "filename": "Soldano_SLO100_AMP-SLO1-3.nam",
        "url": "https://raw.githubusercontent.com/guitarlum/VoLum/main/rigs/Soldano%20SLO100/AMP-SLO1-3.nam",
        "description": {
            "ru": "Только голова SLO-100 без кабинета — идеально для связки с любым кабинетом Pocket Master или User IR.",
            "de": "Reines SLO-100 Topteil ohne Box — ideal für Kombination mit Pocket Master Cabs oder User IRs.",
            "en": "Amp head capture without cab — ideal to pair with any Pocket Master cab or custom User IR.",
        },
    },
    {
        "id": "volum-diezel-herbert-v30-4",
        "name": "Diezel Herbert Mk1 (Ultra Tight + V30)",
        "brand": "Diezel",
        "style": "Modern Metal / Nu-Metal",
        "gear": "full-rig",
        "isFullRig": True,
        "needsPocketMasterIR": False,
        "filename": "Diezel_Herbert_V30-Herb-4.nam",
        "url": "https://raw.githubusercontent.com/guitarlum/VoLum/main/rigs/Diezel%20Herbert%20Mk1/V30-Herb-4.nam",
        "description": {
            "ru": "Немецкий монстр модерн-метала: бритвенно собранный низ и агрессивная атака (Disturbed, Tool, Rammstein).",
            "de": "Deutsches Modern-Metal-Monster: messerscharfe Bässe und aggressive Attack (Disturbed, Tool, Rammstein).",
            "en": "German modern metal powerhouse: razor-tight low end and percussive attack (Disturbed, Tool, Rammstein).",
        },
    },
    {
        "id": "pelennor-mesa-mark4",
        "name": "Mesa/Boogie Mark IV (Thrash Head / DI)",
        "brand": "Mesa/Boogie",
        "style": "Thrash / Classic Metal (Amp Only)",
        "gear": "amp",
        "isFullRig": False,
        "needsPocketMasterIR": True,
        "filename": "Mesa_MarkIV_LT_1.nam",
        "url": "https://raw.githubusercontent.com/pelennor2170/NAM_models/main/Roman%20A%20LT_MESA_MARKIV_1.nam",
        "description": {
            "ru": "Голова Mesa Mark IV без кабинета — в связке с Dual 4x12 и V-эквалайзером даёт звук Metallica — Master of Puppets!",
            "de": "Mesa Mark IV Topteil ohne Box — zusammen mit Dual 4x12 & V-EQ der klassische Metallica Master-of-Puppets-Sound!",
            "en": "Mesa Mark IV amp head capture — pair with Dual 4x12 & V-curve EQ for authentic Metallica Master of Puppets tone!",
        },
    },
    {
        "id": "pelennor-5150-boosted",
        "name": "Peavey 5150 Block Letter (Boosted)",
        "brand": "Peavey",
        "style": "Metalcore / Melodeath / Rock",
        "gear": "full-rig",
        "isFullRig": True,
        "needsPocketMasterIR": False,
        "filename": "Peavey_5150_BlockLetter_Boosted.nam",
        "url": "https://raw.githubusercontent.com/pelennor2170/NAM_models/main/Helga%20B%205150%20BlockLetter%20-%20Boosted.nam",
        "description": {
            "ru": "Стандарт современного тяжёлого метала с уже включённой грелкой перед преампом.",
            "de": "Der Standard für modernen Metal — bereits mit vorgeschaltetem Overdrive geboostet.",
            "en": "The modern metal benchmark, captured already boosted with an overdrive in front.",
        },
    },
    {
        "id": "volum-jcm800-g12-5",
        "name": "Marshall JCM800 2204 (1982 + Greenback)",
        "brand": "Marshall",
        "style": "Classic Rock / 80s Metal / Punk",
        "gear": "full-rig",
        "isFullRig": True,
        "needsPocketMasterIR": False,
        "filename": "Marshall_JCM800_1982_G12-5.nam",
        "url": "https://raw.githubusercontent.com/guitarlum/VoLum/main/rigs/Marshall%202204%201982/G12-2204-5.nam",
        "description": {
            "ru": "Настоящий британский JCM800 1982 года с динамиками Greenback — золотой стандарт хард-рока и метала 80-х.",
            "de": "Echter 1982er britischer JCM800 mit Greenback-Speakern — der Goldstandard für Hard Rock & 80s Metal.",
            "en": "Authentic 1982 British JCM800 with Greenback speakers — gold standard for hard rock and 80s metal.",
        },
    },
    {
        "id": "volum-jmp2203-v30-4",
        "name": "Marshall JMP 2203 (1976 + V30)",
        "brand": "Marshall",
        "style": "Hard Rock / Thrash / Grunge",
        "gear": "full-rig",
        "isFullRig": True,
        "needsPocketMasterIR": False,
        "filename": "Marshall_JMP2203_1976_V30-4.nam",
        "url": "https://raw.githubusercontent.com/guitarlum/VoLum/main/rigs/Marshall%20JMP%202203%201976/V30-2203-4.nam",
        "description": {
            "ru": "Сырой, пробивной винтажный Marshall JMP 1976 года — AC/DC, Slayer, Mastodon.",
            "de": "Roher, durchsetzungsstarker 1976er Marshall JMP — AC/DC, Slayer, Mastodon.",
            "en": "Raw, punchy 1976 vintage Marshall JMP — AC/DC, Slayer, Mastodon.",
        },
    },
    {
        "id": "volum-orange-od120-g12-4",
        "name": "Orange OD120 (1975 Stoner / Doom)",
        "brand": "Orange",
        "style": "Stoner / Doom / Fuzzy Rock",
        "gear": "full-rig",
        "isFullRig": True,
        "needsPocketMasterIR": False,
        "filename": "Orange_OD120_1975_G12-4.nam",
        "url": "https://raw.githubusercontent.com/guitarlum/VoLum/main/rigs/Orange%20OD120%201975/G12-OD12-4.nam",
        "description": {
            "ru": "Густой, шершавый и массивный британский перегруз 70-х — Sleep, Black Sabbath, Queens of the Stone Age.",
            "de": "Dichter, rauher 70er-Jahre britischer Overdrive — Sleep, Black Sabbath, QOTSA.",
            "en": "Thick, wooly, massive 70s British overdrive — Sleep, Black Sabbath, QOTSA.",
        },
    },
    {
        "id": "volum-fryette-deli-v30-4",
        "name": "Fryette Deliverance 120 (Articulate High Gain)",
        "brand": "Fryette",
        "style": "Prog Metal / Djent / Rock",
        "gear": "full-rig",
        "isFullRig": True,
        "needsPocketMasterIR": False,
        "filename": "Fryette_Deliverance_V30-4.nam",
        "url": "https://raw.githubusercontent.com/guitarlum/VoLum/main/rigs/Fryette%20Deliverance%20120/V30-Deli-4.nam",
        "description": {
            "ru": "Невероятно читаемый сухой хай-гейн: слышно каждую ноту даже в сложных аккордах.",
            "de": "Extrem transparenter, trockener High-Gain — jede Note bleibt selbst in komplexen Akkorden klar.",
            "en": "Ultra-articulate dry high-gain: every note cuts through clearly even in complex chords.",
        },
    },
    {
        "id": "volum-badcat-clean",
        "name": "Bad Cat Mini Cat (Boutique Clean / Edge)",
        "brand": "Bad Cat",
        "style": "Clean / Indie / Blues",
        "gear": "full-rig",
        "isFullRig": True,
        "needsPocketMasterIR": False,
        "filename": "BadCat_MiniCat_G12-1.nam",
        "url": "https://raw.githubusercontent.com/guitarlum/VoLum/main/rigs/Bad%20Cat%20mini%20Cat/G12-BCat-1.nam",
        "description": {
            "ru": "Тёплый бутиковый ламповый клин с лёгким стеклянным откликом на сильный удар медиатора.",
            "de": "Warmer Boutique-Röhren-Clean mit glasigem Anschlag bei hartem Picking.",
            "en": "Warm boutique tube clean with glassy chime and touch-sensitive breakup.",
        },
    },
]


def get_free_nam_catalog(downloads_dir: Path, query: str = "") -> list[dict[str, Any]]:
    q = query.strip().lower()
    nam_dir = downloads_dir / "nam"
    out = []
    for item in FREE_NAM_CATALOG:
        hay = f"{item['name']} {item['brand']} {item['style']} {' '.join(item['description'].values())}".lower()
        if q and q not in hay:
            continue
        local_path = nam_dir / item["filename"]
        out.append({
            **item,
            "downloaded": local_path.exists(),
            "localPath": str(local_path) if local_path.exists() else None,
        })
    return out


def download_free_nam(item_id: str, downloads_dir: Path) -> tuple[dict[str, Any], Path]:
    entry = next((x for x in FREE_NAM_CATALOG if x["id"] == item_id), None)
    if not entry:
        raise ValueError(f"Unknown free NAM catalog id: {item_id}")

    nam_dir = downloads_dir / "nam"
    nam_dir.mkdir(parents=True, exist_ok=True)
    dest = nam_dir / entry["filename"]
    if not dest.exists():
        with httpx.Client(timeout=40.0, follow_redirects=True, headers={"User-Agent": "PocketMasterToneStudio/2.0"}) as client:
            resp = client.get(entry["url"])
            resp.raise_for_status()
            dest.write_bytes(resp.content)
    return entry, dest
