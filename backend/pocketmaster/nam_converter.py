"""
Fast NumPy/SciPy `.nam` -> Sonicake `.clo` Wiener-Hammerstein converter and
local NAM / CLO audio preview renderer.

Algorithm ported from Skyggedans/SonicMaster `rust/src/api/generator.rs`
(MIT License, Copyright (c) 2026 Andrii Klaptsov), vectorized in NumPy/SciPy
for fast CPU execution on Windows.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from math import gcd
from pathlib import Path
from typing import Any, Callable, Optional

import numpy as np
from scipy.signal import lfilter, oaconvolve, resample_poly

from .data import get_pm_data
from .protocol import (
    CLO_ARRAY_A_LEN,
    CLO_ARRAY_B_LEN,
    DEFAULT_CLO_BIQUAD,
    CloProfile,
)

SRC_RATE = 48000
DEVICE_RATE = 44100
FIT_LEVELS = (0.1, 0.03, 0.01, 0.003)
LOUD_LEVEL = 1.0
FIT_START = 300_000
FIT_END = 1_500_000
RUN_LEN = 1_600_000
MAX_BULK_LAG = 8192
MIN_BULK_LAG = 256
NFFT = 8192
BINS = NFFT // 2 + 1
WELCH_HOP = NFFT // 4

_FILM_KEYS = (
    "conv_pre_film",
    "conv_post_film",
    "input_mixin_pre_film",
    "input_mixin_post_film",
    "activation_pre_film",
    "activation_post_film",
    "layer1x1_post_film",
    "head1x1_post_film",
    "film_params",
)


class UnsupportedNamFormat(ValueError):
    pass


def _feature_active(v: Any) -> bool:
    if isinstance(v, dict):
        return bool(v.get("active", False))
    return v is not None and v is not False


def effective_nam_model(root: dict[str, Any]) -> tuple[dict[str, Any], np.ndarray]:
    arch = root.get("architecture")
    if arch == "SlimmableContainer":
        subs = root.get("config", {}).get("submodels") or []
        best = None
        best_val = float("-inf")
        for s in subs:
            if not isinstance(s, dict):
                continue
            model = s.get("model")
            val = float(s.get("max_value", 0.0))
            if isinstance(model, dict) and model.get("architecture") == "WaveNet" and val >= best_val:
                best = model
                best_val = val
        if best is None:
            raise UnsupportedNamFormat("SlimmableContainer has no WaveNet submodel")
        return effective_nam_model(best)

    if arch != "WaveNet":
        raise UnsupportedNamFormat(f"Unsupported NAM architecture: {arch!r}")

    config = root.get("config")
    weights = root.get("weights")
    if not isinstance(config, dict) or not isinstance(weights, list):
        raise UnsupportedNamFormat("Invalid .nam JSON: missing config or weights")

    for la in config.get("layers", []):
        gated = bool(la.get("gated", False)) or any(
            m != "none" for m in (la.get("gating_mode") or [])
        )
        if gated:
            raise UnsupportedNamFormat("Gated WaveNet is not supported")
        bn = la.get("bottleneck")
        if bn is not None and int(bn) != int(la["channels"]):
            raise UnsupportedNamFormat("WaveNet bottleneck is not supported")
        if _feature_active(la.get("head1x1")) or _feature_active(la.get("head_1x1_config")):
            raise UnsupportedNamFormat("WaveNet head 1x1 is not supported")
        if any(_feature_active(la.get(k)) for k in _FILM_KEYS):
            raise UnsupportedNamFormat("WaveNet FiLM conditioning is not supported")

    return config, np.asarray(weights, dtype=np.float64)


def inspect_nam_json(nam_json: str) -> dict[str, Any]:
    root = json.loads(nam_json)
    config, weights = effective_nam_model(root)
    layers = config.get("layers", [])
    return {
        "architecture": root.get("architecture"),
        "sampleRate": root.get("sample_rate", 48000),
        "layerArrays": len(layers),
        "channels": [int(la["channels"]) for la in layers],
        "weightCount": int(len(weights)),
        "metadata": root.get("metadata", {}),
        "supported": True,
    }


@dataclass
class _Layer:
    conv_w: np.ndarray   # (ks, cout, cin)
    conv_b: np.ndarray   # (cout,)
    mixin_w: np.ndarray  # (cout, cond)
    out_w: np.ndarray    # (cout, cout)
    out_b: np.ndarray    # (cout,)
    dil: int
    act_type: str
    act_slope: float


@dataclass
class _LayerArray:
    rech_w: np.ndarray   # (channels, input_size)
    layers: list[_Layer]
    hr_w: np.ndarray     # (head_ks, head_out, channels)
    hr_b: np.ndarray     # (head_out,)
    channels: int


class _WeightCursor:
    def __init__(self, w: np.ndarray) -> None:
        self.w = w
        self.pos = 0

    def take(self, n: int) -> np.ndarray:
        s = self.w[self.pos : self.pos + n]
        self.pos += n
        return s

    def conv1d(self, cin: int, cout: int, ks: int, bias: bool) -> tuple[np.ndarray, np.ndarray]:
        raw = self.take(cout * cin * ks).reshape(cout, cin, ks)
        # Reorder to (ks, cout, cin) for fast per-tap matmul
        kernels = np.ascontiguousarray(np.transpose(raw, (2, 0, 1)))
        b = self.take(cout).copy() if bias else np.zeros(cout, dtype=np.float64)
        return kernels, b

    def conv1x1(self, cin: int, cout: int, bias: bool) -> tuple[np.ndarray, Optional[np.ndarray]]:
        m = self.take(cout * cin).reshape(cout, cin).copy()
        b = self.take(cout).copy() if bias else None
        return m, b


def _parse_act(v: Any) -> tuple[str, float]:
    if isinstance(v, str):
        name = v
        slope = 0.01
    elif isinstance(v, dict):
        name = str(v.get("type", "Tanh"))
        slope = float(v.get("negative_slope", 0.01))
    else:
        name = "Tanh"
        slope = 0.01
    if name == "Tanh":
        return ("tanh", 0.0)
    if name == "LeakyReLU":
        return ("lrelu", slope)
    if name == "ReLU":
        return ("lrelu", 0.0)
    raise UnsupportedNamFormat(f"Unsupported activation: {name}")


def _parse_wavenet(config: dict[str, Any], weights: np.ndarray) -> tuple[list[_LayerArray], float]:
    cur = _WeightCursor(weights)
    head_scale = float(config.get("head_scale", 1.0))
    arrays: list[_LayerArray] = []

    for la in config["layers"]:
        input_size = int(la["input_size"])
        condition_size = int(la["condition_size"])
        channels = int(la["channels"])
        dilations = [int(d) for d in la["dilations"]]

        if "kernel_sizes" in la:
            kernels = [int(k) for k in la["kernel_sizes"]]
        else:
            kernels = [int(la["kernel_size"])] * len(dilations)

        head_cfg = la.get("head")
        if isinstance(head_cfg, dict):
            head_out = int(head_cfg["out_channels"])
            head_ks = int(head_cfg["kernel_size"])
            head_bias = bool(head_cfg.get("bias", True))
        else:
            head_out = int(la["head_size"])
            head_ks = 1
            head_bias = bool(la.get("head_bias", False))

        raw_act = la.get("activation")
        if isinstance(raw_act, list):
            acts = [_parse_act(a) for a in raw_act]
        elif raw_act is not None:
            acts = [_parse_act(raw_act)] * len(dilations)
        else:
            acts = [("tanh", 0.0)] * len(dilations)

        rech_w, _ = cur.conv1x1(input_size, channels, False)
        layers: list[_Layer] = []
        for dil, ks, (act_type, act_slope) in zip(dilations, kernels, acts):
            conv_w, conv_b = cur.conv1d(channels, channels, ks, True)
            mixin_w, _ = cur.conv1x1(condition_size, channels, False)
            out_w, out_b = cur.conv1x1(channels, channels, True)
            layers.append(
                _Layer(
                    conv_w=conv_w,
                    conv_b=conv_b,
                    mixin_w=mixin_w,
                    out_w=out_w,
                    out_b=out_b if out_b is not None else np.zeros(channels),
                    dil=dil,
                    act_type=act_type,
                    act_slope=act_slope,
                )
            )

        hr_w, hr_b = cur.conv1d(channels, head_out, head_ks, head_bias)
        arrays.append(
            _LayerArray(
                rech_w=rech_w,
                layers=layers,
                hr_w=hr_w,
                hr_b=hr_b,
                channels=channels,
            )
        )

    return arrays, head_scale


def _conv1d_causal_batch(
    x: np.ndarray, kernels: np.ndarray, bias: np.ndarray, dil: int
) -> np.ndarray:
    """
    x: (cin, T) float32/float64
    kernels: (ks, cout, cin)
    Returns: (cout, T)
    """
    ks, cout, _cin = kernels.shape
    t = x.shape[1]
    out = np.broadcast_to(bias[:, None], (cout, t)).copy()
    for ki in range(ks):
        shift = dil * (ks - 1 - ki)
        if shift == 0:
            out += kernels[ki] @ x
        elif shift < t:
            out[:, shift:] += kernels[ki] @ x[:, : t - shift]
    return out


def run_wavenet(
    mono: np.ndarray,
    las: list[_LayerArray],
    head_scale: float,
    chunk_size: int = 65536,
) -> np.ndarray:
    """
    Vectorized WaveNet forward pass using BLAS matmul.
    Uses float32 internally for ~2x speedup on CPU with >0.9999 correlation.
    """
    mono_f32 = np.asarray(mono, dtype=np.float32)
    t = len(mono_f32)
    cond = mono_f32[None, :]  # (1, T)
    x = cond
    head: Optional[np.ndarray] = None

    for la in las:
        rech_w = la.rech_w.astype(np.float32, copy=False)
        xx = rech_w @ x
        acc = np.zeros((la.channels, t), dtype=np.float32)
        if head is not None:
            n_copy = min(head.shape[0], acc.shape[0])
            acc[:n_copy] += head[:n_copy]

        for layer in la.layers:
            cw = layer.conv_w.astype(np.float32, copy=False)
            cb = layer.conv_b.astype(np.float32, copy=False)
            mw = layer.mixin_w.astype(np.float32, copy=False)
            ow = layer.out_w.astype(np.float32, copy=False)
            ob = layer.out_b.astype(np.float32, copy=False)

            z = _conv1d_causal_batch(xx, cw, cb, layer.dil)
            z += mw @ cond
            if layer.act_type == "tanh":
                np.tanh(z, out=z)
            else:
                if layer.act_slope == 0.0:
                    np.maximum(z, 0.0, out=z)
                else:
                    np.multiply(z, np.float32(layer.act_slope), out=z, where=(z < 0.0))
            acc += z
            xx += ow @ z + ob[:, None]

        hr_w = la.hr_w.astype(np.float32, copy=False)
        hr_b = la.hr_b.astype(np.float32, copy=False)
        head = _conv1d_causal_batch(acc, hr_w, hr_b, 1)
        x = xx

    assert head is not None
    return (head[0] * np.float32(head_scale)).astype(np.float64)


# ---------------------------------------------------------------------------
# Multi-level Wiener-Hammerstein Fit
# ---------------------------------------------------------------------------

def _hann() -> np.ndarray:
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(NFFT, dtype=np.float64) / NFFT)


def _welch_pairs(pairs: list[tuple[np.ndarray, np.ndarray]], reg: float) -> np.ndarray:
    win = _hann()
    sxy = np.zeros(BINS, dtype=np.complex128)
    sxx = np.zeros(BINS, dtype=np.float64)

    for x, y in pairs:
        n = min(len(x), len(y))
        if n < NFFT:
            continue
        n_frames = (n - NFFT) // WELCH_HOP + 1
        # Strided view of frames
        starts = np.arange(n_frames) * WELCH_HOP
        idx = starts[:, None] + np.arange(NFFT)[None, :]
        xf = x[idx] * win[None, :]
        yf = y[idx] * win[None, :]
        xspec = np.fft.rfft(xf, axis=1)
        yspec = np.fft.rfft(yf, axis=1)
        sxy += np.sum(yspec * np.conj(xspec), axis=0)
        sxx += np.sum(xspec.real**2 + xspec.imag**2, axis=0)

    eps = reg * float(np.max(sxx)) if np.max(sxx) > 0 else 1e-12
    return sxy / (sxx + eps)


def _firify(h: np.ndarray, n_taps: int) -> np.ndarray:
    ir = np.fft.irfft(h, n=NFFT)
    return ir[:n_taps].copy()


def _minphase_mag(mag: np.ndarray, n_taps: int) -> np.ndarray:
    full_log = np.empty(NFFT, dtype=np.float64)
    clamped = np.log(np.maximum(mag, 1e-9))
    full_log[:BINS] = clamped
    full_log[BINS:] = clamped[BINS - 2 : 0 : -1]

    cep = np.fft.ifft(full_log).real
    w = np.zeros(NFFT, dtype=np.float64)
    w[0] = 1.0
    w[1 : NFFT // 2] = 2.0
    w[NFFT // 2] = 1.0
    spec = np.exp(np.fft.fft(cep * w))
    ir = np.fft.ifft(spec).real
    return ir[:n_taps].copy()


def _minphase_fir(h: np.ndarray, n_taps: int) -> np.ndarray:
    mag = np.abs(h)
    mp = _minphase_mag(mag, n_taps)
    ir = np.fft.irfft(h, n=NFFT)
    dom_idx = int(np.argmax(np.abs(ir)))
    return -mp if ir[dom_idx] < 0.0 else mp


def _logsmooth(mag: np.ndarray) -> np.ndarray:
    out = mag.copy()
    factor_lo = 2.0 ** (-0.5 / 6.0)
    factor_hi = 2.0 ** (0.5 / 6.0)
    for i in range(1, BINS):
        lo = max(1, int(i * factor_lo))
        hi = min(BINS, int(i * factor_hi) + 1)
        lo = min(lo, hi - 1)
        out[i] = float(np.mean(mag[lo:hi]))
    return out


def _deconv(y: np.ndarray, b: np.ndarray, reg: float) -> np.ndarray:
    win = _hann()
    bbuf = np.zeros(NFFT, dtype=np.float64)
    bbuf[: min(len(b), NFFT)] = b[: min(len(b), NFFT)]
    hb = np.fft.rfft(bbuf)
    mag2 = hb.real**2 + hb.imag**2
    inv = np.conj(hb) / (mag2 + reg * float(np.max(mag2)))

    out = np.zeros(len(y), dtype=np.float64)
    norm = np.zeros(len(y), dtype=np.float64)
    w2 = win * win
    start = 0
    while start + NFFT <= len(y):
        yspec = np.fft.rfft(y[start : start + NFFT] * win)
        seg = np.fft.irfft(yspec * inv, n=NFFT)
        out[start : start + NFFT] += seg * win
        norm[start : start + NFFT] += w2
        start += WELCH_HOP
    return out / np.maximum(norm, 1e-3)


def _nl_fwd(v: np.ndarray, gains: tuple[float, float, float, float]) -> np.ndarray:
    posmax, negmax, pos_rate, neg_rate = gains
    pos = posmax * (1.0 - np.exp(np.maximum(-pos_rate * v, -60.0)))
    neg = -negmax * (1.0 - np.exp(np.minimum(neg_rate * v, 60.0)))
    return np.where(v > 0.0, pos, neg)


def _fit_nl(
    vs: list[np.ndarray], ts: list[np.ndarray]
) -> tuple[float, float, float, float]:
    stride = 16
    vq = np.abs(vs[-1][::stride])
    vq = vq[vq > 1e-8]
    p90 = float(np.percentile(vq, 90)) if len(vq) > 0 else 1e-3
    r_max = max(1.0 / max(p90, 1e-9), 1.0)
    r_min = 0.5
    rates = r_min * (r_max / r_min) ** (np.arange(80) / 79.0)

    def fit_side(sign: float) -> tuple[float, float]:
        pairs = []
        for v, t in zip(vs, ts):
            n = min(len(v), len(t))
            vs_s = v[:n:stride] * sign
            ts_s = t[:n:stride] * sign
            mask = vs_s > 1e-8
            xs = vs_s[mask]
            ys = ts_s[mask]
            if len(xs) == 0:
                continue
            rms = float(np.sqrt(np.mean(ys * ys)))
            w = 1.0 / max(rms, 1e-9)
            pairs.append((xs, ys, w))

        best_resid = float("inf")
        best_c, best_r = 1.0, 1.0
        for r in rates:
            num = 0.0
            den = 0.0
            es = []
            for xs, ys, w in pairs:
                e = 1.0 - np.exp(np.maximum(-r * xs, -60.0))
                es.append(e)
                num += w * float(np.dot(ys, e))
                den += w * float(np.dot(e, e))
            if den < 1e-12:
                continue
            c = num / den
            if c <= 0.0:
                continue
            resid = 0.0
            for (_xs, ys, w), e in zip(pairs, es):
                diff = ys - c * e
                resid += w * float(np.mean(diff * diff))
            if resid < best_resid:
                best_resid = resid
                best_c, best_r = c, float(r)
        return best_c, best_r

    posmax, pos_rate = fit_side(1.0)
    negmax, neg_rate = fit_side(-1.0)
    return (posmax, negmax, pos_rate, neg_rate)


def _bulk_lag(di: np.ndarray, resps: list[np.ndarray]) -> int:
    win = 1 << 18
    span = min([len(di), *(len(r) for r in resps)]) if resps else 0
    if not resps or span < win + MAX_BULK_LAG:
        return 0

    best_start = 0
    loudest = -1.0
    s = 0
    while s + win + MAX_BULK_LAG <= span:
        seg = resps[0][s : s + win]
        e = float(np.dot(seg, seg))
        if e > loudest:
            loudest = e
            best_start = s
        s += win // 2

    n = 1
    while n < win + MAX_BULK_LAG:
        n <<= 1

    dibuf = np.zeros(n, dtype=np.float64)
    dibuf[:win] = di[best_start : best_start + win]
    dispec = np.fft.rfft(dibuf)

    votes = np.zeros(MAX_BULK_LAG + 1, dtype=np.float64)
    for resp in resps:
        rbuf = np.zeros(n, dtype=np.float64)
        rbuf[:win] = resp[best_start : best_start + win]
        rspec = np.fft.rfft(rbuf)
        corr = np.fft.irfft(rspec * np.conj(dispec), n=n)[: MAX_BULK_LAG + 1]
        peak = float(np.max(np.abs(corr)))
        if peak > 0:
            votes += np.abs(corr) / peak

    lag = int(np.argmax(votes))
    return 0 if lag < MIN_BULK_LAG else lag


def _resample_audio(x: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    if src_rate == dst_rate:
        return x.copy()
    g = gcd(src_rate, dst_rate)
    return resample_poly(x, dst_rate // g, src_rate // g)


def generate_clo_from_nam(
    nam_json: str,
    reference_di_path: Optional[Path] = None,
    progress_cb: Optional[Callable[[str, float], None]] = None,
) -> CloProfile:
    """
    Convert a `.nam` JSON string into a Sonicake Pocket Master `CloProfile`.
    """
    if progress_cb:
        progress_cb("Parsing NAM WaveNet model", 0.05)

    root = json.loads(nam_json)
    config, weights = effective_nam_model(root)
    las, head_scale = _parse_wavenet(config, weights)

    di_path = reference_di_path or get_pm_data().reference_di_path()
    di44 = np.fromfile(di_path, dtype="<f4").astype(np.float64)
    di48 = _resample_audio(di44, DEVICE_RATE, SRC_RATE)[:RUN_LEN]

    levels = [*FIT_LEVELS, LOUD_LEVEL]
    resp_by_level: dict[float, np.ndarray] = {}
    for idx, lvl in enumerate(levels):
        if progress_cb:
            progress_cb(f"Probing NAM at level {lvl} ({idx + 1}/{len(levels)})", 0.1 + 0.65 * (idx / len(levels)))
        resp_by_level[lvl] = run_wavenet(di48 * lvl, las, head_scale)

    if progress_cb:
        progress_cb("Fitting Wiener-Hammerstein clone model", 0.78)

    quiet = FIT_LEVELS[-1]
    fit_resps = [resp_by_level[k] for k in FIT_LEVELS]
    lag = _bulk_lag(di48, fit_resps)

    di_seg = di48[FIT_START : min(FIT_END, len(di48))]

    def seg_resp(arr: np.ndarray) -> np.ndarray:
        lo = FIT_START + lag
        hi = min(FIT_END + lag, len(arr))
        return arr[lo:hi]

    xs_fit = [di_seg * k for k in FIT_LEVELS]
    ys_fit = [seg_resp(resp_by_level[k]) for k in FIT_LEVELS]

    h_q = _welch_pairs([(di_seg * quiet, seg_resp(resp_by_level[quiet]))], 1e-5)
    h_l = _welch_pairs([(di_seg * LOUD_LEVEL, seg_resp(resp_by_level[LOUD_LEVEL]))], 1e-5)

    ratio_raw = np.abs(h_q) / np.maximum(np.abs(h_l), 1e-9)
    ratio = _logsmooth(ratio_raw)
    bin_1k = 1000 * NFFT // SRC_RATE
    ratio /= max(float(ratio[bin_1k]), 1e-9)
    a48 = _minphase_mag(ratio, CLO_ARRAY_A_LEN)

    h_b = h_l.copy()
    b48 = _firify(h_b, CLO_ARRAY_B_LEN)
    vs = [oaconvolve(x, a48, mode="full")[: len(x)] for x in xs_fit]
    gains = (1.0, 1.0, 1.0, 1.0)

    for step in range(3):
        if progress_cb:
            progress_cb(f"Optimizing saturation & post-filter ({step + 1}/3)", 0.80 + 0.05 * step)
        ts = [_deconv(y, b48, 3e-3) for y in ys_fit]
        gains = _fit_nl(vs, ts)
        us = [_nl_fwd(v, gains) for v in vs]
        h_b = _welch_pairs(list(zip(us, ys_fit)), 1e-5)
        b48 = _firify(h_b, CLO_ARRAY_B_LEN)

    b48_mp = _minphase_fir(h_b, CLO_ARRAY_B_LEN)

    fir_a = _resample_audio(a48, SRC_RATE, DEVICE_RATE)
    fir_b = _resample_audio(b48_mp, SRC_RATE, DEVICE_RATE)

    array_a = np.zeros(CLO_ARRAY_A_LEN, dtype=np.float32)
    array_a[: min(len(fir_a), CLO_ARRAY_A_LEN)] = fir_a[:CLO_ARRAY_A_LEN]

    array_b = np.zeros(CLO_ARRAY_B_LEN, dtype=np.float32)
    array_b[: min(len(fir_b), CLO_ARRAY_B_LEN)] = fir_b[:CLO_ARRAY_B_LEN]

    if progress_cb:
        progress_cb("Done", 1.0)

    return CloProfile(
        array_a=array_a.tolist(),
        array_b=array_b.tolist(),
        gains=[float(g) for g in gains],
        biquad=list(DEFAULT_CLO_BIQUAD),
    )


def render_clo_preview(
    di_audio: np.ndarray,
    sample_rate: int,
    profile: CloProfile,
    cab_ir: Optional[np.ndarray] = None,
    input_gain: float = 0.05,
) -> np.ndarray:
    """
    Simulate how a Sonicake Pocket Master plays a `.clo` profile (using its
    exact 512-tap uploaded arrayB + DC-block biquad + optional Cab/Match-EQ IR).
    """
    x = _resample_audio(np.asarray(di_audio, dtype=np.float64), sample_rate, DEVICE_RATE)
    x = x * input_gain
    a = np.asarray(profile.array_a[:CLO_ARRAY_A_LEN], dtype=np.float64)
    b = np.asarray(profile.array_b[:512], dtype=np.float64)
    g = tuple(float(v) for v in profile.gains[:4])

    v = oaconvolve(x, a, mode="full")[: len(x)]
    u = _nl_fwd(v, g)  # type: ignore[arg-type]
    y = oaconvolve(u, b, mode="full")[: len(x)]

    bq = profile.biquad
    if len(bq) == 5:
        y = lfilter([bq[0], bq[1], bq[2]], [1.0, bq[3], bq[4]], y)

    if cab_ir is not None and len(cab_ir) > 0:
        y = oaconvolve(y, np.asarray(cab_ir, dtype=np.float64), mode="full")[: len(x)]

    peak = float(np.max(np.abs(y)))
    if peak > 0.95:
        y = y * (0.95 / peak)
    return y


def render_nam_preview(
    di_audio: np.ndarray,
    sample_rate: int,
    nam_json: str,
    input_gain: float = 0.05,
) -> np.ndarray:
    """Run raw NAM WaveNet directly on a short DI audio clip for A/B preview."""
    root = json.loads(nam_json)
    config, weights = effective_nam_model(root)
    las, head_scale = _parse_wavenet(config, weights)
    x48 = _resample_audio(np.asarray(di_audio, dtype=np.float64), sample_rate, SRC_RATE)
    y48 = run_wavenet(x48 * input_gain, las, head_scale)
    y44 = _resample_audio(y48, SRC_RATE, DEVICE_RATE)
    peak = float(np.max(np.abs(y44)))
    if peak > 0.95:
        y44 = y44 * (0.95 / peak)
    return y44
