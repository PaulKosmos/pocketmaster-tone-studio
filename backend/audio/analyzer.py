"""
Audio clip loader, optional Demucs guitar stem isolator, and guitar tone
feature extractor (EQ bands, gain/compression character, BPM).
"""
from __future__ import annotations

import io
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Optional

import numpy as np
import soundfile as sf
from scipy.signal import butter, filtfilt, welch

from backend.pocketmaster.protocol import IR_DEVICE_RATE

FREQ_BANDS = [
    ("sub", 40, 100),
    ("low", 100, 250),
    ("lowMid", 250, 600),
    ("mid", 600, 1800),
    ("highMid", 1800, 4500),
    ("presence", 4500, 8000),
    ("air", 8000, 12000),
]


def _find_ffmpeg() -> Optional[str]:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def _strip_id3v2_bytes(path: Path) -> Optional[bytes]:
    """If file starts with an ID3v2 tag, return bytes after the tag (else None)."""
    with path.open("rb") as f:
        hdr = f.read(10)
    if len(hdr) == 10 and hdr[:3] == b"ID3":
        tag_size = (
            ((hdr[6] & 0x7F) << 21)
            | ((hdr[7] & 0x7F) << 14)
            | ((hdr[8] & 0x7F) << 7)
            | (hdr[9] & 0x7F)
        )
        offset = 10 + tag_size + (10 if (hdr[5] & 0x10) else 0)
        raw = path.read_bytes()
        if offset < len(raw):
            return raw[offset:]
    return None


def _open_soundfile_source(path: Path) -> str | io.BytesIO:
    """
    libmpg123 inside soundfile gives up if an MP3 has an ID3v2 tag (e.g. album art)
    larger than 64 KB. Skip any leading ID3v2 tag in memory when needed.
    """
    if path.suffix.lower() == ".mp3":
        stripped = _strip_id3v2_bytes(path)
        if stripped is not None and len(stripped) > 0:
            return io.BytesIO(stripped)
    return str(path)


def load_audio_clip(
    file_path: str | Path,
    start_sec: float = 0.0,
    duration_sec: float = 15.0,
    target_sr: int = IR_DEVICE_RATE,
) -> tuple[np.ndarray, int]:
    """
    Load an audio file (WAV/FLAC/OGG/MP3 via soundfile, MP4/M4A/AAC/ID3-wrapped
    tracks via ffmpeg / imageio-ffmpeg fallback), slice `[start_sec, start_sec + duration_sec]`,
    downmix to mono, and resample.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {path}")

    try:
        src = _open_soundfile_source(path)
        with sf.SoundFile(src) as f:
            sr = f.samplerate
            start_frame = max(0, int(start_sec * sr))
            if start_frame > 0:
                f.seek(start_frame)
            frames = int(duration_sec * sr) if duration_sec > 0 else -1
            audio = f.read(frames=frames, dtype="float64", always_2d=True)
        mono = audio.mean(axis=1)
    except Exception:
        # Fallback to ffmpeg (system or bundled via imageio-ffmpeg)
        ffmpeg = _find_ffmpeg()
        if not ffmpeg:
            raise RuntimeError(
                f"Cannot read {path.suffix} directly with soundfile and ffmpeg is not available. "
                "Install imageio-ffmpeg or convert to WAV/FLAC."
            )
        with tempfile.TemporaryDirectory(prefix="pm_audio_") as td:
            in_path = path
            # Handle MP4/M4A files that have an ID3v2 tag prepended and are named .mp3
            stripped = _strip_id3v2_bytes(path)
            if stripped is not None and stripped[4:8] == b"ftyp":
                in_path = Path(td) / "unwrapped.m4a"
                in_path.write_bytes(stripped)
            tmp_wav = Path(td) / "clip.wav"
            cmd = [ffmpeg, "-y"]
            if start_sec > 0:
                cmd += ["-ss", str(start_sec)]
            if duration_sec > 0:
                cmd += ["-t", str(duration_sec)]
            cmd += [
                "-i", str(in_path),
                "-vn",
                "-ac", "1",
                "-ar", str(target_sr),
                str(tmp_wav),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            mono, sr = sf.read(str(tmp_wav), dtype="float64")

    if sr != target_sr:
        from math import gcd
        from scipy.signal import resample_poly
        g = gcd(target_sr, sr)
        mono = resample_poly(mono, target_sr // g, sr // g)
        sr = target_sr

    return np.asarray(mono, dtype=np.float64), sr


def isolate_guitar_stem(
    mono_clip: np.ndarray,
    sample_rate: int,
    model: str = "htdemucs_6s",
) -> tuple[np.ndarray, bool, str]:
    """
    Optional guitar stem separation using `demucs` (`htdemucs_6s` has a dedicated
    `guitar` stem!). If demucs is not installed, gracefully falls back to the
    original clip and reports `isolated=False`.
    """
    demucs_bin = shutil.which("demucs")
    if not demucs_bin:
        return mono_clip, False, "demucs not installed — analyzed full clip (best with isolated guitar or solo section)"

    with tempfile.TemporaryDirectory(prefix="pm_stem_") as td:
        in_wav = Path(td) / "clip.wav"
        out_dir = Path(td) / "out"
        # Demucs expects stereo input
        stereo = np.stack([mono_clip, mono_clip], axis=1)
        sf.write(str(in_wav), stereo, sample_rate)
        cmd = [demucs_bin, "-n", model, "-o", str(out_dir), str(in_wav)]
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as exc:
            return mono_clip, False, f"demucs failed: {exc.stderr.decode(errors='ignore')[:200]}"

        guitar_wav = out_dir / model / "clip" / "guitar.wav"
        if not guitar_wav.exists():
            guitar_wav = out_dir / model / "clip" / "other.wav"
        if not guitar_wav.exists():
            return mono_clip, False, "demucs output stem not found"

        stem, sr = load_audio_clip(guitar_wav, start_sec=0.0, duration_sec=0.0, target_sr=sample_rate)
        return stem, True, f"Isolated guitar stem via {model}"


def estimate_bpm(mono: np.ndarray, sr: int) -> int:
    """Lightweight onset-envelope autocorrelation BPM estimator (60..200 BPM)."""
    if len(mono) < sr * 2:
        return 120
    hop = 512
    n_frames = len(mono) // hop
    frames = mono[: n_frames * hop].reshape(n_frames, hop)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    onset = np.maximum(0.0, np.diff(np.log(rms + 1e-6), prepend=np.log(rms[0] + 1e-6)))
    onset -= np.mean(onset)
    if np.std(onset) < 1e-6:
        return 120
    ac = np.correlate(onset, onset, mode="full")[len(onset) - 1 :]
    fps = sr / hop
    min_lag = max(1, int(fps * 60.0 / 200.0))
    max_lag = min(len(ac) - 1, int(fps * 60.0 / 60.0))
    if max_lag <= min_lag:
        return 120
    best_lag = min_lag + int(np.argmax(ac[min_lag:max_lag]))
    bpm = int(round(60.0 * fps / best_lag))
    return max(60, min(200, bpm))


def analyze_guitar_clip(mono: np.ndarray, sr: int) -> dict[str, Any]:
    """
    Compute acoustic tone descriptors from a guitar clip:
    - Dynamic range & crest factor -> gain/saturation estimate
    - 7-band tonal balance (dB relative to mid-band)
    - Spectral centroid & rolloff (brightness/darkness)
    - Estimated BPM
    """
    x = np.asarray(mono, dtype=np.float64)
    if len(x) == 0:
        raise ValueError("Empty audio clip")

    # Bandpass 60 Hz - 12 kHz for guitar-focused metrics
    b, a = butter(2, [60.0 / (sr * 0.5), min(12000.0, sr * 0.45) / (sr * 0.5)], btype="band")
    xg = filtfilt(b, a, x)

    rms = float(np.sqrt(np.mean(xg * xg) + 1e-12))
    peak = float(np.max(np.abs(xg)) + 1e-12)
    crest_db = 20.0 * float(np.log10(peak / rms))

    # Active frame dynamics (ignore silences)
    hop = 1024
    n_f = max(1, len(xg) // hop)
    f_rms = np.sqrt(np.mean(xg[: n_f * hop].reshape(n_f, hop) ** 2, axis=1) + 1e-12)
    active = f_rms[f_rms > rms * 0.25]
    dyn_spread_db = (
        float(20.0 * np.log10(np.percentile(active, 95) / max(np.percentile(active, 20), 1e-9)))
        if len(active) > 5
        else 6.0
    )

    # Spectral PSD via Welch
    freqs, psd = welch(xg, fs=sr, nperseg=min(4096, len(xg)))
    psd_safe = np.maximum(psd, 1e-18)

    bands_raw: dict[str, float] = {}
    for name, f_lo, f_hi in FREQ_BANDS:
        mask = (freqs >= f_lo) & (freqs < f_hi)
        energy = float(np.mean(psd_safe[mask])) if np.any(mask) else 1e-18
        bands_raw[name] = 10.0 * float(np.log10(energy))

    ref_db = bands_raw["mid"]
    bands_rel = {k: round(v - ref_db, 2) for k, v in bands_raw.items()}

    # Spectral centroid (Hz)
    mag = np.sqrt(psd_safe)
    centroid_hz = float(np.sum(freqs * mag) / np.maximum(np.sum(mag), 1e-12))

    # Estimate gain category from crest factor + active compression + high-mid density
    high_energy = bands_rel["highMid"] + 0.5 * bands_rel["presence"]
    if crest_db > 15.5 and dyn_spread_db > 9.0:
        gain_style = "clean"
    elif crest_db > 12.5:
        gain_style = "edge_of_breakup"
    elif crest_db > 9.8:
        gain_style = "crunch"
    elif bands_rel["mid"] < -3.0 or (bands_rel["low"] > 2.5 and bands_rel["presence"] > -6.0):
        gain_style = "high_gain_scooped"
    elif high_energy > -2.0:
        gain_style = "high_gain_modern"
    else:
        gain_style = "high_gain_classic"

    bpm = estimate_bpm(x, sr)

    # Compact 32-point log-frequency curve for visualization & AI prompt inspection
    log_freqs = np.geomspace(65.0, 10000.0, 32)
    curve_db = np.interp(log_freqs, freqs, 10.0 * np.log10(psd_safe))
    curve_db = curve_db - float(np.median(curve_db))

    return {
        "durationSec": round(len(x) / sr, 2),
        "sampleRate": sr,
        "crestFactorDb": round(crest_db, 2),
        "dynamicSpreadDb": round(dyn_spread_db, 2),
        "spectralCentroidHz": round(centroid_hz, 1),
        "estimatedGainStyle": gain_style,
        "estimatedBpm": bpm,
        "bandsRelativeDb": bands_rel,
        "spectrumCurve": [
            {"hz": round(float(f), 1), "db": round(float(d), 2)}
            for f, d in zip(log_freqs, curve_db)
        ],
    }
