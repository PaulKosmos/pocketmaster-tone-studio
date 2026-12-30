"""
Human-friendly effect prototypes, descriptions, and practical guitar tips
for Sonicake Pocket Master blocks and models in RU, DE, and EN.
"""
from __future__ import annotations

from typing import Any

MODULE_GUIDES: dict[str, dict[str, dict[str, str]]] = {
    "NR": {
        "ru": {
            "role": "Шумодав (Noise Gate)",
            "desc": "Убирает фон датчиков и шипение высокого гейна в паузах между риффами.",
            "tip": "Для хай-гейна ставь THRE 30–45: паузы станут мёртво-тихими, а сустейн не обрежется.",
        },
        "de": {
            "role": "Noise Gate (Rauschunterdrückung)",
            "desc": "Unterdrückt Brummen und High-Gain-Rauschen in Spielpausen automatisch.",
            "tip": "Für High-Gain THRE auf 30–45 stellen: saubere Pausen ohne Sustain-Verlust.",
        },
        "en": {
            "role": "Noise Gate",
            "desc": "Silences pickup hum and high-gain hiss during rests between riffs.",
            "tip": "Set THRE around 30–45 for metal: tight silences without choking sustain.",
        },
    },
    "FX1": {
        "ru": {
            "role": "Пре-эффекты (до перегруза)",
            "desc": "Компрессоры, квакушки (Wah), чистый бустер и модуляция перед усилителем.",
            "tip": "Для чистого перебора (Nothing Else Matters) включай COMP 1 — ноты станут ровнее и певучее.",
        },
        "de": {
            "role": "Pre-Effekte (vor dem Amp)",
            "desc": "Kompressoren, Wah-Pedale, Clean-Boost und Modulation vor dem Verstärker.",
            "tip": "Für Clean-Arpeggios (Nothing Else Matters) COMP 1 aktivieren — gleichmäßiger, singender Ton.",
        },
        "en": {
            "role": "Pre-Effects (before Amp)",
            "desc": "Compressors, wah pedals, clean boost, and pre-gain modulation.",
            "tip": "Turn on COMP 1 for clean arpeggios (Nothing Else Matters) for smooth, even sustain.",
        },
    },
    "DRV": {
        "ru": {
            "role": "Педали перегруза / Грелки",
            "desc": "Овердрайвы, дисторшны и фуззы перед усилителем — формируют атаку и плотность.",
            "tip": "Классика метала: Scream (Gain 15–25, Vol 75–85) — подбирает рыхлый низ и заостряет палм-мьюты.",
        },
        "de": {
            "role": "Overdrive / Distortion / Fuzz",
            "desc": "Zerrpedale vor dem Amp — formen Attack, Druck und Sättigung.",
            "tip": "Metal-Regel: Scream mit wenig Gain (15–25) und hohem Vol (75–85) strafft Bässe enorm.",
        },
        "en": {
            "role": "Overdrive / Distortion / Fuzz",
            "desc": "Drive pedals before the amp — shape pick attack, tightness, and saturation.",
            "tip": "Metal secret: Scream with low Gain (15–25) & high Vol (75–85) tightens palm mutes instantly.",
        },
    },
    "AMP": {
        "ru": {
            "role": "Усилитель (Factory AMP)",
            "desc": "Встроенные цифровые модели 22 легендарных гитарных и басовых усилителей.",
            "tip": "Не выкручивай Gain на 100 — лучше 65–80 + грелка DRV для читаемой атаки.",
        },
        "de": {
            "role": "Verstärker (Factory AMP)",
            "desc": "22 eingebaute digitale Modelle legendärer Gitarren- und Bassverstärker.",
            "tip": "Gain lieber bei 65–80 lassen und mit DRV anblasen — klingt deutlich definierter.",
        },
        "en": {
            "role": "Amplifier (Factory AMP)",
            "desc": "22 built-in digital models of iconic guitar and bass amplifiers.",
            "tip": "Keep Gain at 65–80 and boost with DRV instead of maxing to 100 for better definition.",
        },
    },
    "Clone": {
        "ru": {
            "role": "NAM-клон усилителя (Clone 1–5)",
            "desc": "Нейросетевой захват реального лампового усилителя (.nam → .clo) с живой динамикой.",
            "tip": "Ручки Bass/Mid/Treble стоят нейтрально на 50 — достаточно сдвигов ±10 для подгонки под гитару.",
        },
        "de": {
            "role": "NAM Amp-Klon (Clone 1–5)",
            "desc": "Neuronale Aufnahme eines echten Röhrenamps (.nam → .clo) mit echter Dynamik.",
            "tip": "Bass/Mid/Treble sind bei 50 neutral — kleine Korrekturen (±10) reichen zur Anpassung.",
        },
        "en": {
            "role": "NAM Amp Clone (Clone 1–5)",
            "desc": "Neural capture of a real tube amplifier (.nam → .clo) with authentic feel and dynamics.",
            "tip": "Bass/Mid/Treble are neutral at 50 — tweak ±10 to match your guitar pickups.",
        },
    },
    "IR": {
        "ru": {
            "role": "Кабинет / Микрофон / Cab Match",
            "desc": "Эмуляция гитарной колонки (или твой Studio Cab Match IR) — задаёт 60% финального тембра.",
            "tip": "Слоты User IR 1–5 — главный способ поднять звук Pocket Master до студийного уровня.",
        },
        "de": {
            "role": "Box / Mikrofon / Cab Match (IR)",
            "desc": "Gitarrenbox-Simulation (oder dein Studio Cab Match IR) — prägt ~60% des finalen Klangs.",
            "tip": "User IR 1–5 sind der größte Hebel, um den Pocket Master nach Studio klingen zu lassen.",
        },
        "en": {
            "role": "Cabinet / Mic / Cab Match (IR)",
            "desc": "Guitar speaker cabinet simulation (or your Studio Cab Match IR) — shapes ~60% of the tone.",
            "tip": "Loading studio or Match-EQ IRs into User IR 1–5 is the #1 tone upgrade on Pocket Master.",
        },
    },
    "EQ": {
        "ru": {
            "role": "Пост-эквалайзер (5 полос)",
            "desc": "Точная финальная коррекция частот после кабинета (как легендарный 5-полосник Mesa).",
            "tip": "Для трэша (Master of Puppets) — вырез 800Hz («галочка» V). Убирает лишний «песок» на 4kHz.",
        },
        "de": {
            "role": "Post-Equalizer (5-Band)",
            "desc": "Feinabstimmung nach der Box — ähnlich dem legendären 5-Band-EQ von Mesa/Boogie.",
            "tip": "Für Thrash (Master of Puppets) 800Hz absenken (V-Kurve) und 4kHz gegen Schärfe zähmen.",
        },
        "en": {
            "role": "Post-Equalizer (5-Band)",
            "desc": "Final frequency shaping after the cab — works just like the classic Mesa 5-band graphic EQ.",
            "tip": "For thrash (Master of Puppets), scoop 800Hz in a V-shape and tame harsh fizz at 4kHz.",
        },
    },
    "FX2": {
        "ru": {
            "role": "Модуляция и Drop-Tune (Pitch)",
            "desc": "Хорус, флэнжер, фэйзер, тремоло, а также полифонический Pitch для понижения строя!",
            "tip": "Pitch (Low Pitch -2..-4, Dry 0, L-Vol 100) позволяет играть в Drop D / C Standard без перестройки струн.",
        },
        "de": {
            "role": "Modulation & Drop-Tune (Pitch)",
            "desc": "Chorus, Flanger, Phaser, Tremolo sowie polyphoner Pitch-Shifter zum Runterstimmen!",
            "tip": "Pitch (Low Pitch -2..-4, Dry 0, L-Vol 100) simuliert tiefere Tunings ohne Umstimmen.",
        },
        "en": {
            "role": "Modulation & Drop-Tune (Pitch)",
            "desc": "Chorus, flanger, phaser, tremolo, plus polyphonic Pitch Shifter for virtual drop tuning!",
            "tip": "Use Pitch (Low Pitch -2..-4, Dry 0, L-Vol 100) to play lower tunings without retuning strings.",
        },
    },
    "DLY": {
        "ru": {
            "role": "Дилей (Эхо)",
            "desc": "Повторы сигнала с привязкой к темпу (BPM) — незаменим для соло и атмосферного клина.",
            "tip": "На плотных ритм-риффах обычно выключают, а на соло ставят Mix 15–25%.",
        },
        "de": {
            "role": "Delay (Echo)",
            "desc": "Tempo-synchronisierte Echos — ideal für Soli und atmosphärische Clean-Parts.",
            "tip": "Für straffe Rhythmus-Riffs meist aus; für Soli Mix auf 15–25% stellen.",
        },
        "en": {
            "role": "Delay (Echo)",
            "desc": "Tempo-synced echoes — essential for soaring leads and ambient cleans.",
            "tip": "Usually off for tight rhythm riffs; set Mix 15–25% for solos.",
        },
    },
    "RVB": {
        "ru": {
            "role": "Реверберация (Пространство)",
            "desc": "Имитация отражений комнаты, зала или пластины — оживляет звук в наушниках.",
            "tip": "Для метала держи Room с Mix 10–15%, для баллад (Nothing Else Matters) — Hall Mix 25–35%.",
        },
        "de": {
            "role": "Reverb (Raumhall)",
            "desc": "Simuliert Raum-, Hall- oder Plattenhall — macht Kopfhörersounds lebendig.",
            "tip": "Für Metal: Room Mix 10–15%. Für Balladen (Nothing Else Matters): Hall Mix 25–35%.",
        },
        "en": {
            "role": "Reverb (Space)",
            "desc": "Simulates room, hall, or plate reflections — brings headphone tones to life.",
            "tip": "Use Room Mix 10–15% for metal, or Hall Mix 25–35% for ballads like Nothing Else Matters.",
        },
    },
}

# Real-world gear prototype mapping + concise localized explanation for key models
EFFECT_PROTOTYPES: dict[str, dict[str, Any]] = {
    "Gate": {"proto": "ISP Decimator / Noise Gate", "ru": "Быстрый шумодав для тишины в паузах.", "de": "Schnelles Noise Gate für ruhige Pausen.", "en": "Fast noise gate for silent pauses."},
    "COMP 1": {"proto": "MXR Dyna Comp", "ru": "Мягкий винтажный компрессор — выравнивает динамику перебора.", "de": "Weicher Vintage-Kompressor — glättet Clean-Arpeggios.", "en": "Smooth vintage compressor — evens out clean picking."},
    "COMP 2": {"proto": "Ross / Studio Compressor", "ru": "Гибкий компрессор с контролем атаки и сустейна.", "de": "Flexibler Kompressor mit Attack- und Sustain-Regelung.", "en": "Flexible compressor with attack and sustain control."},
    "Boost": {"proto": "Xotic EP / Clean Boost", "ru": "Чистый бустер громкости и яркости до усилка.", "de": "Transparenter Lautstärke- und Höhen-Booster.", "en": "Clean volume and brightness booster."},
    "A-Chorus": {"proto": "Boss CE-2 Analog Chorus", "ru": "Тёплый аналоговый хорус — классика для Nothing Else Matters и 80-х.", "de": "Warmer Analog-Chorus — Klassiker für Nothing Else Matters & 80er.", "en": "Warm analog chorus — classic for Nothing Else Matters & 80s cleans."},
    "B-Chorus": {"proto": "Boss CE-1 / Ensemble", "ru": "Глубокий стерео-хорус для объёмных чистых аккордов.", "de": "Tiefer Stereo-Chorus für breite Clean-Akkorde.", "en": "Deep lush chorus for wide clean chords."},
    "Flanger": {"proto": "MXR Flanger", "ru": "Реактивный «самолётный» перелив.", "de": "Jet-Flanger für schwebende Effekte.", "en": "Classic jet-plane sweeping flanger."},
    "Phaser": {"proto": "MXR Phase 90", "ru": "Тёплая фазовая волна (Van Halen, Pink Floyd).", "de": "Warmer Vintage-Phaser (Van Halen, Pink Floyd).", "en": "Warm vintage swoosh (Van Halen, Pink Floyd)."},
    "Pitch": {"proto": "DigiTech Whammy / Drop", "ru": "Полифонический сдвиг строя (от -24 до +24 полутонов) и гармонайзер.", "de": "Polyphoner Pitch-Shifter (-24 bis +24 Halbtöne) zum Runterstimmen.", "en": "Polyphonic pitch shifter (-24 to +24 semitones) for drop tuning & harmonies."},
    "Octave": {"proto": "Electro-Harmonix POG", "ru": "Добавляет октаву ниже и выше основного тона.", "de": "Fügt eine tiefe und hohe Oktave hinzu.", "en": "Adds sub and upper octave voices."},
    "Scream": {"proto": "Ibanez TS9 Tube Screamer", "ru": "Легендарная зелёная грелка — собирает низ и добавляет середину.", "de": "Legendärer grüner Overdrive — strafft Bässe und pusht Mitten.", "en": "Legendary green overdrive — tightens lows and boosts mids."},
    "Butter OD": {"proto": "Boss BD-2 Blues Driver", "ru": "Динамичный блюз-роковый овердрайв с естественным зерном.", "de": "Dynamischer Blues-Rock-Overdrive mit natürlichem Biss.", "en": "Dynamic blues-rock overdrive with natural grit."},
    "JP Dist": {"proto": "Boss DS-1 Distortion", "ru": "Острый классический дисторшн (Nirvana, Satriani).", "de": "Bissige klassische Distortion (Nirvana, Satriani).", "en": "Classic sharp distortion (Nirvana, Satriani)."},
    "Shark": {"proto": "Suhr Riot / Modern Dist", "ru": "Плотный хай-гейн дисторшн в чистый канал.", "de": "Dichte High-Gain-Distortion für Clean-Amps.", "en": "High-gain amp-in-a-box distortion."},
    "Dark Mouse": {"proto": "ProCo RAT", "ru": "Злой шершавый дисторшн на грани фузза (Metallica Kill 'Em All, doom).", "de": "Rauhe Distortion an der Grenze zum Fuzz.", "en": "Gritty distortion bordering on fuzz (classic thrash/doom)."},
    "Grey Fuzz": {"proto": "Dunlop Fuzz Face", "ru": "Винтажный жирный фузз (Hendrix, stoner rock).", "de": "Fetter Vintage-Fuzz (Hendrix, Stoner Rock).", "en": "Thick vintage fuzz (Hendrix, stoner rock)."},
    "Red Fuzz": {"proto": "EHX Big Muff Pi", "ru": "Густой сустейновый фузз «стена звука» (Smashing Pumpkins, Pink Floyd).", "de": "Dichter Sustain-Fuzz „Wall of Sound“ (Pink Floyd, Smashing Pumpkins).", "en": "Thick sustaining wall-of-sound fuzz (Pink Floyd, Smashing Pumpkins)."},
    "TWD Deluxe": {"proto": "Fender '57 Tweed Deluxe", "ru": "Тёплый винтажный кранч для блюза и классик-рока.", "de": "Warmer Vintage-Crunch für Blues & Classic Rock.", "en": "Warm vintage tweed crunch for blues & classic rock."},
    "Dark Twin": {"proto": "Fender '65 Twin Reverb", "ru": "Кристально чистый американский клин с запасом громкости.", "de": "Kristallklarer amerikanischer Clean-Amp mit viel Headroom.", "en": "Crystal clear American clean amp with huge headroom."},
    "Voks 30N": {"proto": "Vox AC30 Normal", "ru": "Британский колокольный клин (Beatles, Queen).", "de": "Britischer glockiger Clean-Sound (Beatles, Queen).", "en": "Chimey British clean amp (Beatles, Queen)."},
    "Jazz 120": {"proto": "Roland JC-120 Jazz Chorus", "ru": "Тот самый идеально чистый усилитель из интро Metallica — Nothing Else Matters!", "de": "Genau der legendäre Clean-Amp aus dem Metallica „Nothing Else Matters“ Intro!", "en": "The exact legendary clean amp used on Metallica's Nothing Else Matters intro!"},
    "Brit 45": {"proto": "Marshall JTM45", "ru": "Ранний мягкий британский ламповый рок (AC/DC, Clapton).", "de": "Früher britischer Röhrenrock (AC/DC, Clapton).", "en": "Early warm British tube crunch (AC/DC, Clapton)."},
    "Brit 800": {"proto": "Marshall JCM800 2203", "ru": "Классика рока и хэви-метала 80-х (Slayer, Guns N' Roses, Zak Wylde).", "de": "Der Rock- & 80s-Metal-Klassiker (Slayer, Guns N' Roses).", "en": "80s rock & heavy metal icon (Slayer, Guns N' Roses)."},
    "Sol 100 OD": {"proto": "Soldano SLO-100 Crunch", "ru": "Плотный рычащий кранч Soldano — хорош для хард-рока.", "de": "Kraftvoller Soldano-Crunch für Hard Rock.", "en": "Punchy Soldano crunch channel for hard rock."},
    "Sol 100 LD": {"proto": "Soldano SLO-100 Overdrive/Lead", "ru": "Знаменитый американский ламповый хай-гейн (High on Fire, Gary Moore).", "de": "Berühmter amerikanischer Röhren-High-Gain (High on Fire, Gary Moore).", "en": "Famous American tube high-gain lead (High on Fire, Gary Moore)."},
    "Dizzy VH": {"proto": "Diezel VH4", "ru": "Сверхсобранный немецкий хай-гейн (Tool, Metallica live, Disturbed).", "de": "Extrem straffer deutscher High-Gain (Tool, Metallica live, Disturbed).", "en": "Ultra-tight German high-gain (Tool, Metallica live, Disturbed)."},
    "Halen 51": {"proto": "Peavey 5150 / EVH 5150", "ru": "Агрессивный стандарт современного метала и металкора.", "de": "Aggressiver Standard für modernen Metal & Metalcore.", "en": "Aggressive modern metal & metalcore benchmark."},
    "Calif DualV": {"proto": "Mesa/Boogie Dual Rectifier Vintage", "ru": "Массивный, густой, немного винтажный американский хай-гейн.", "de": "Massiver, dichter amerikanischer High-Gain im Vintage-Voicing.", "en": "Massive, thick American high-gain vintage voicing."},
    "Calif DualM": {"proto": "Mesa/Boogie Dual Rectifier Modern", "ru": "Злой, быстрый и пробивной хай-гейн — база для Metallica, Linkin Park, Nu-Metal.", "de": "Aggressiver, schneller High-Gain — ideal für Metallica, Nu-Metal & Thrash.", "en": "Aggressive, fast modern high-gain — great for Metallica & thrash/nu-metal."},
    "Eng Power": {"proto": "ENGL Powerball", "ru": "Плотный, компрессированный европейский метал-усилитель.", "de": "Dichter, stark komprimierter moderner Metal-Amp.", "en": "Tight, saturated European metal amp."},
    "GT EQ 1": {"proto": "5-Band Guitar EQ (125–4kHz)", "ru": "Идеален для V-выреза Metallica (800Hz вниз) и контроля верха (4kHz).", "de": "Perfekt für den Metallica V-Scoop (800Hz runter) & Höhen-Kontrolle.", "en": "Ideal for the classic Metallica V-scoop (800Hz cut) & fizz control."},
    "GT EQ 2": {"proto": "5-Band Wide Guitar EQ (100–6kHz)", "ru": "Широкополосный эквалайзер с контролем саб-низа (100Hz) и воздуха (6kHz).", "de": "Breitband-EQ mit Kontrolle über Sub-Bass (100Hz) und Air (6kHz).", "en": "Wide-range EQ with 100Hz sub and 6kHz air bands."},
    "Sol 4x12": {"proto": "Soldano 4x12 Cab", "ru": "Плотный кабинет 4x12 с выраженной серединой.", "de": "Druckvolle 4x12-Box mit starken Mitten.", "en": "Punchy 4x12 cabinet with strong midrange."},
    "Dual 4x12": {"proto": "Mesa Rectifier Oversized 4x12 (V30)", "ru": "Легендарный тяжёлый кабинет с Celestion V30 — стандарт метала.", "de": "Legendäre Oversized 4x12 mit Celestion V30 — der Metal-Standard.", "en": "Iconic oversized 4x12 with Celestion V30s — the metal standard."},
    "Dizzy 4x12": {"proto": "Diezel 4x12 Front-Loaded", "ru": "Сверхсобранный модерновый кабинет для низких строёв.", "de": "Extrem straffe moderne 4x12-Box für tiefe Tunings.", "en": "Ultra-tight modern 4x12 cab for low tunings."},
    "Jazz 2x12": {"proto": "Roland JC-120 2x12", "ru": "Открытый чистый кабинет 2x12 для кристальных переборов.", "de": "Offene 2x12-Box für glasklare Clean-Sounds.", "en": "Open-back 2x12 cabinet for shimmering cleans."},
    "Room": {"proto": "Studio Live Room", "ru": "Короткий естественный объём комнаты — оживляет метал без «мыла».", "de": "Kurzer natürlicher Raumhall — belebt Metal ohne Matsch.", "en": "Short natural studio room — enlivens metal without mud."},
    "Hall": {"proto": "Concert Hall Reverb", "ru": "Глубокий благородный объём для баллад и сольных партий.", "de": "Tiefer, edler Hall für Balladen und Soli.", "en": "Lush concert hall space for ballads and leads."},
    "Plate 1": {"proto": "EMT Studio Plate", "ru": "Классический студийный пластинчатый реверб — читаем в миксе.", "de": "Klassischer Studio-Plattenhall — bleibt transparent im Mix.", "en": "Classic studio plate reverb — stays clear in a mix."},
}


def enrich_catalog(raw_catalog: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for mod_name, mod_data in raw_catalog.items():
        enriched_effects = []
        for fx in mod_data.get("effects", []):
            meta = EFFECT_PROTOTYPES.get(fx["name"])
            fx_copy = dict(fx)
            if meta:
                fx_copy["prototype"] = meta["proto"]
                fx_copy["guide"] = {"ru": meta["ru"], "de": meta["de"], "en": meta["en"]}
            else:
                en_desc = fx.get("description") or f"{mod_name} model: {fx['name']}"
                fx_copy["prototype"] = fx["name"]
                fx_copy["guide"] = {"ru": en_desc, "de": en_desc, "en": en_desc}
            enriched_effects.append(fx_copy)
        out[mod_name] = {
            **mod_data,
            "guide": MODULE_GUIDES.get(mod_name, {}),
            "effects": enriched_effects,
        }
    return out
