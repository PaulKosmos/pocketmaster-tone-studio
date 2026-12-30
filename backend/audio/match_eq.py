"""
Minimum-phase Match-EQ Impulse Response generator for Sonicake Pocket Master.

Takes a target guitar clip (from a real song) and a reference clip (e.g., our
DI guitar run through the selected NAM/Clone amp), computes the 1/6-octave
smoothed spectral delta, clamps and band-limits it to musical guitar bounds,
and synthesizes a clean 512-tap, 44.1 kHz minimum-phase WAV + int24 IR ready
to upload straight into a Pocket Master User IR slot.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import numpy as np
import soundfile as sf
from scipy.signal import oaconvolve, welch

from backend.pocketmaster.protocol import (
    IR_DEVICE_RATE,
    IR_DEVICE_TAPS,
    audio_to_device_ir_samples,
)

MATCH_NFFT = 4096
MATCH_BINS = MATCH_NFFT // 2 + 1


def _smooth_octave_db(freqs: np.ndarray, db: np.ndarray, fraction: float = 6.0) -> np.ndarray:
    out = db.copy()
    f_lo_mul = 2.0 ** (-0.5 / fraction)
    f_hi_mul = 2.0 ** (0.5 / fraction)
    for i in range(1, len(freqs)):
        f = freqs[i]
        lo = int(np.searchsorted(freqs, f * f_lo_mul))
        hi = int(np.searchsorted(freqs, f * f_hi_mul)) + 1
        lo = max(1, min(lo, len(freqs) - 1))
        hi = max(lo + 1, min(hi, len(freqs)))
        out[i] = float(np.mean(db[lo:hi]))
    return out


def _minphase_from_mag(mag: np.ndarray, n_taps: int = IR_DEVICE_TAPS) -> np.ndarray:
    nfft = (len(mag) - 1) * 2
    full_log = np.empty(nfft, dtype=np.float64)
    clamped = np.log(np.maximum(mag, 1e-6))
    full_log[: len(mag)] = clamped
    full_log[len(mag) :] = clamped[len(mag) - 2 : 0 : -1]

    cep = np.fft.ifft(full_log).real
    w = np.zeros(nfft, dtype=np.float64)
    w[0] = 1.0
    w[1 : nfft // 2] = 2.0
    w[nfft // 2] = 1.0
    spec = np.exp(np.fft.fft(cep * w))
    ir = np.fft.ifft(spec).real[:n_taps].copy()

    # Smooth cosine fade-out on the last 32 taps to eliminate truncation click
    fade = 32
    if n_taps > fade:
        taper = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade)))
        ir[-fade:] *= taper
    return ir


def build_match_eq_ir(
    target_audio: np.ndarray,
    source_audio: np.ndarray,
    sample_rate: int = IR_DEVICE_RATE,
    strength: float = 0.80,
    max_boost_db: float = 9.0,
    max_cut_db: float = 12.0,
    smoothing_oct: float = 6.0,
    highpass_hz: float = 70.0,
    lowpass_hz: float = 8500.0,
    base_cab_ir: Optional[np.ndarray] = None,
    output_wav_path: Optional[Path] = None,
) -> dict[str, Any]:
    """
    Generate a minimum-phase Match-EQ IR matching `source_audio` -> `target_audio`.
    Optionally convolves with `base_cab_ir` (useful when NAM is Amp-Only).
    """
    freqs, p_target = welch(target_audio, fs=sample_rate, nperseg=MATCH_NFFT)
    _, p_source = welch(source_audio, fs=sample_rate, nperseg=MATCH_NFFT)

    db_target = _smooth_octave_db(freqs, 10.0 * np.log10(np.maximum(p_target, 1e-16)), smoothing_oct)
    db_source = _smooth_octave_db(freqs, 10.0 * np.log10(np.maximum(p_source, 1e-16)), smoothing_oct)

    delta_db = db_target - db_source

    # Normalize median gain across core guitar range (200 Hz .. 3500 Hz) to 0 dB
    core_mask = (freqs >= 200.0) & (freqs <= 3500.0)
    if np.any(core_mask):
        delta_db = delta_db - float(np.median(delta_db[core_mask]))

    # Apply strength and clamp to musical bounds
    delta_db = np.clip(delta_db * float(strength), -abs(max_cut_db), abs(max_boost_db))

    # Gentle high-pass and low-pass rolloff to keep guitar cab focus clean
    hp_roll = np.where(
        freqs < highpass_hz,
        -18.0 * np.log2(np.maximum(highpass_hz / np.maximum(freqs, 10.0), 1.0)),
        0.0,
    )
    lp_roll = np.where(
        freqs > lowpass_hz,
        -18.0 * np.log2(np.maximum(freqs / lowpass_hz, 1.0)),
        0.0,
    )
    total_db = np.clip(delta_db + hp_roll + lp_roll, -36.0, abs(max_boost_db))
    mag = 10.0 ** (total_db / 20.0)

    ir = _minphase_from_mag(mag, n_taps=IR_DEVICE_TAPS)

    if base_cab_ir is not None and len(base_cab_ir) > 0:
        ir = oaconvolve(np.asarray(base_cab_ir, dtype=np.float64), ir, mode="full")[:IR_DEVICE_TAPS]
        fade = 32
        ir[-fade:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade)))

    # Normalize to consistent RMS energy (unity loudness across IRs) with safe peak ceiling
    energy = float(np.sqrt(np.sum(ir * ir)))
    if energy > 1e-9:
        ir = ir * (0.95 / energy)
    peak = float(np.max(np.abs(ir)))
    if peak > 0.89:
        ir = ir * (0.89 / peak)

    if output_wav_path is not None:
        output_wav_path.parent.mkdir(parents=True, exist_ok=True)
        sf.write(str(output_wav_path), ir.astype(np.float32), IR_DEVICE_RATE, subtype="PCM_24")

    samples_int24 = audio_to_device_ir_samples(ir, IR_DEVICE_RATE)

    # Compact 32-point preview curve
    log_f = np.geomspace(65.0, 10000.0, 32)
    preview_db = np.interp(log_f, freqs, total_db)

    return {
        "sampleRate": IR_DEVICE_RATE,
        "taps": IR_DEVICE_TAPS,
        "wavPath": str(output_wav_path) if output_wav_path else None,
        "samplesInt24": samples_int24,
        "irFloat": ir,
        "eqCurve": [
            {"hz": round(float(f), 1), "db": round(float(d), 2)}
            for f, d in zip(log_f, preview_db)
        ],
    }
