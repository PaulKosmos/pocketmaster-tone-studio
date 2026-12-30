"""
Sonicake Pocket Master USB-MIDI SysEx protocol, codecs, and decoders.

Protocol constants, SysEx framing, and `.clo` container format are ported from
Skyggedans/SonicMaster (MIT License, Copyright (c) 2026 Andrii Klaptsov).
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Any, Optional

import numpy as np
from scipy.signal import resample_poly

from .data import PocketMasterData

# ---------------------------------------------------------------------------
# Constants & fixed request frames (with 8080 BLE prefix; stripped for USB)
# ---------------------------------------------------------------------------

SESSION_INIT_REQUEST = "8080F0050900010000000201020300F7"
STATE_DUMP_REQUEST = "8080F0000900010000000201020401F7"
GLOBAL_SETTINGS_REQUEST = "8080F00B0900010000000201020100F7"
PRESET_NAMES_REQUEST = "8080F0000E00010000000201020400F7"
CLONE_NAMES_REQUEST = "8080F0030500010000000201020204F7"
IR_NAMES_REQUEST = "8080F0020900010000000201020200F7"

ACK_FRAME = "8080F00B02000100000003010400080000F7"
MODIFIED_FRAME = "8080F0070A000100000003010204050001F7"
SAVED_FRAME = "8080F0070D000100000003010204050000F7"
TERMINATOR_FRAME = "8080F0030601050104000200000000F7"

IR_COMMIT_SIG = "0102010B0004"
CLONE_COMMIT_SIG = "0102010B0003"

USB_SYNTH_HEADER = "8080F00706000100000000"

# Default DC-block biquad embedded in every Sonicake .clo file
DEFAULT_CLO_BIQUAD: list[float] = [
    0.9963043928146362,
    -1.9926087856292725,
    0.9963043928146362,
    -1.9925950765609741,
    0.9926224946975708,
]


# ---------------------------------------------------------------------------
# Checksums & Hex/Nibble codecs
# ---------------------------------------------------------------------------

def crc8_smbus(data: bytes | list[int]) -> int:
    crc = 0
    for byte in data:
        crc ^= byte & 0xFF
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def crc8_smbus_hex(hex_str: str) -> str:
    raw = bytes.fromhex(hex_str)
    return f"{crc8_smbus(raw):02X}"


def crc16_modbus(data: bytes | bytearray) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte & 0xFF
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc


def expand_byte(b: int) -> str:
    return f"0{(b >> 4) & 0x0F:X}0{b & 0x0F:X}"


def nibble_pair(b: int) -> list[int]:
    return [(b >> 4) & 0x0F, b & 0x0F]


def collapse_nibbles(hex_str: str) -> str:
    h = hex_str.upper()
    out = []
    for i in range(0, len(h), 4):
        hi = int(h[i : i + 2], 16)
        lo = int(h[i + 2 : i + 4], 16)
        out.append(f"{((hi << 4) | lo):02X}")
    return "".join(out)


def to_wire_usb(frame_hex: str) -> list[int]:
    """Strip optional 8080 BLE header and convert hex string to raw MIDI SysEx bytes."""
    h = frame_hex.strip().upper()
    if h.startswith("8080"):
        h = h[4:]
    if len(h) % 2 != 0:
        raise ValueError(f"Odd-length hex frame: {len(h)}")
    return list(bytes.fromhex(h))


def format_param_value_key(value: float | int) -> str:
    d = float(value)
    r = round(d)
    if abs(d - r) < 1e-6:
        return str(int(r))
    s = f"{d:.1f}"
    return "0.0" if s == "-0.0" else s


# ---------------------------------------------------------------------------
# SysEx Write Frames (Volume, BPM, Save Preset, Chunked Uploads)
# ---------------------------------------------------------------------------

def build_sysex_write_frame(payload: list[int]) -> str:
    ll = len(payload)
    crc = crc8_smbus([0x01, 0x00, ll, *payload])
    parts = ["F0", expand_byte(crc), expand_byte(0x01), expand_byte(0x00), expand_byte(ll)]
    parts.extend(expand_byte(b) for b in payload)
    parts.append("F7")
    return "8080" + "".join(parts).lower()


def build_preset_field_frame(field_id: int, value: int) -> str:
    """field_id: 1 = Patch Volume (0..100), 2 = BPM (40..260)."""
    payload = [0x11, 0x42, field_id, 0x20, 0x01, 0x00, value & 0xFF, (value >> 8) & 0xFF]
    return build_sysex_write_frame(payload)


def encode_preset_name_for_save(name: str, data: PocketMasterData) -> str:
    out = []
    for i in range(10):
        if i >= len(name):
            out.append("0000")
        else:
            out.append(data.char_to_code.get(name[i], "0000"))
    return "".join(out)


def build_save_preset_frame(name: str, preset_number: int, data: PocketMasterData) -> str:
    """Build 040A Save Preset SysEx frame for User slot 1..50."""
    if not (1 <= preset_number <= 50):
        raise ValueError(f"preset_number must be 1..50, got {preset_number}")
    val = preset_number - 1
    preset_bytes = f"0{(val >> 4) & 0x0F:x}0{val & 0x0F:x}"
    encoded_name = encode_preset_name_for_save(name, data).lower()
    payload = f"0001000001030101040a{preset_bytes}000000000000{encoded_name}000000000000"
    crc = crc8_smbus(bytes.fromhex(collapse_nibbles(payload)))
    return f"8080f0{expand_byte(crc).lower()}{payload}f7"


def build_chunk_frame(total: int, seq: int, part: bytes | list[int]) -> str:
    part_list = list(part)
    crc = crc8_smbus([total, seq, len(part_list), *part_list])
    raw = [
        0xF0,
        *nibble_pair(crc),
        *nibble_pair(total),
        *nibble_pair(seq),
        *nibble_pair(len(part_list)),
    ]
    for b in part_list:
        raw.extend(nibble_pair(b))
    raw.append(0xF7)
    return "8080" + "".join(f"{b:02X}" for b in raw)


def build_upload_chunks(blob: bytes | bytearray, chunk_payload_bytes: int = 19) -> list[str]:
    total = (len(blob) + chunk_payload_bytes - 1) // chunk_payload_bytes
    chunks = []
    for seq in range(total):
        start = seq * chunk_payload_bytes
        part = blob[start : min(start + chunk_payload_bytes, len(blob))]
        chunks.append(build_chunk_frame(total, seq, part))
    return chunks


CLO_COMMIT_FRAME = build_chunk_frame(1, 0, [0x12, 0x24])


# ---------------------------------------------------------------------------
# .clo Container & Upload Frames
# ---------------------------------------------------------------------------

CLO_MAGIC = 0x49535456  # 'VTSI' little-endian
CLO_ARRAY_A_LEN = 128
CLO_ARRAY_B_LEN = 2048
CLO_UPLOAD_ARRAY_B_TAPS = 512


@dataclass
class CloProfile:
    array_a: list[float]  # 128 taps
    array_b: list[float]  # 2048 taps (first 512 uploaded to pedal)
    gains: list[float]    # [posmax, negmax, pos_rate, neg_rate]
    biquad: list[float] = field(default_factory=lambda: list(DEFAULT_CLO_BIQUAD))


def encode_clo(profile: CloProfile, array_b_taps: int = CLO_ARRAY_B_LEN) -> bytes:
    header_len = 136
    array_b_offset = 648
    size = array_b_offset + array_b_taps * 4
    buf = bytearray(size)

    struct.pack_into("<I", buf, 0, CLO_MAGIC)
    struct.pack_into("<I", buf, 4, size)
    struct.pack_into("<I", buf, 20, size - header_len)
    struct.pack_into("<d", buf, 24, 1.0)

    for i in range(5):
        v = profile.biquad[i] if i < len(profile.biquad) else 0.0
        struct.pack_into("<d", buf, 64 + i * 8, float(v))

    for i in range(4):
        v = profile.gains[i] if i < len(profile.gains) else 0.0
        struct.pack_into("<f", buf, 104 + i * 4, float(v))

    struct.pack_into("<I", buf, 124, CLO_ARRAY_A_LEN)
    struct.pack_into("<I", buf, 128, CLO_ARRAY_A_LEN)
    struct.pack_into("<I", buf, 132, array_b_taps)

    for i in range(CLO_ARRAY_A_LEN):
        v = profile.array_a[i] if i < len(profile.array_a) else 0.0
        struct.pack_into("<f", buf, 136 + i * 4, float(v))

    for i in range(array_b_taps):
        v = profile.array_b[i] if i < len(profile.array_b) else 0.0
        struct.pack_into("<f", buf, array_b_offset + i * 4, float(v))

    crc = crc16_modbus(buf[12:size])
    struct.pack_into(">H", buf, 8, crc)
    return bytes(buf)


def decode_clo(raw: bytes) -> CloProfile:
    if len(raw) < 648:
        raise ValueError(f"Invalid .clo size: {len(raw)}")
    magic = struct.unpack_from("<I", raw, 0)[0]
    if magic != CLO_MAGIC:
        raise ValueError("Invalid .clo magic (expected VTSI)")
    size = struct.unpack_from("<I", raw, 4)[0]
    if size != len(raw):
        raise ValueError(f".clo header size {size} != actual {len(raw)}")
    stored_crc = struct.unpack_from(">H", raw, 8)[0]
    calc_crc = crc16_modbus(raw[12:size])
    if stored_crc != calc_crc:
        raise ValueError(f".clo CRC mismatch: stored {stored_crc:#x}, calc {calc_crc:#x}")

    biquad = [struct.unpack_from("<d", raw, 64 + i * 8)[0] for i in range(5)]
    gains = [struct.unpack_from("<f", raw, 104 + i * 4)[0] for i in range(4)]
    array_a_len = struct.unpack_from("<I", raw, 124)[0]
    array_b_len = struct.unpack_from("<I", raw, 132)[0]
    array_a = [struct.unpack_from("<f", raw, 136 + i * 4)[0] for i in range(array_a_len)]
    array_b = [struct.unpack_from("<f", raw, 648 + i * 4)[0] for i in range(array_b_len)]
    return CloProfile(array_a=array_a, array_b=array_b, gains=gains, biquad=biquad)


def _ascii_bytes(name: str, max_chars: int) -> bytes:
    cleaned = [ord(c) for c in name if 0x20 <= ord(c) < 0x7F][:max_chars]
    return bytes(cleaned)


def build_clo_upload_chunks(slot: int, name: str, profile: CloProfile) -> list[str]:
    """slot: 0..4 (User Clone 1..5). Returns chunk frames + commit trailer."""
    if not (0 <= slot <= 4):
        raise ValueError(f"Clone slot must be 0..4, got {slot}")
    clo_bytes = encode_clo(profile, array_b_taps=CLO_UPLOAD_ARRAY_B_TAPS)
    name_bytes = _ascii_bytes(name, 15)
    blob = bytearray(74 + len(clo_bytes))
    blob[0] = 0x11
    blob[1] = 0x25
    blob[6] = slot
    blob[9] = 0x0F
    blob[10 : 10 + len(name_bytes)] = name_bytes
    blob[74:] = clo_bytes
    chunks = build_upload_chunks(blob)
    chunks.append(CLO_COMMIT_FRAME)
    return chunks


# ---------------------------------------------------------------------------
# User-IR Upload Frames (44.1 kHz, 512 taps, signed int24 in int32 LE)
# ---------------------------------------------------------------------------

IR_DEVICE_RATE = 44100
IR_DEVICE_TAPS = 512
IR_FULL_SCALE = (1 << 23) - 1


def audio_to_device_ir_samples(mono: np.ndarray, sample_rate: int) -> list[int]:
    """Resample mono float IR (-1..1) to 44.1 kHz, 512 taps, signed int24."""
    x = np.asarray(mono, dtype=np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sample_rate != IR_DEVICE_RATE:
        from math import gcd
        g = gcd(IR_DEVICE_RATE, int(sample_rate))
        x = resample_poly(x, IR_DEVICE_RATE // g, int(sample_rate) // g)
    fitted = np.zeros(IR_DEVICE_TAPS, dtype=np.float64)
    n = min(len(x), IR_DEVICE_TAPS)
    fitted[:n] = x[:n]
    scaled = np.rint(fitted * IR_FULL_SCALE).astype(np.int64)
    clamped = np.clip(scaled, -IR_FULL_SCALE, IR_FULL_SCALE)
    return [int(v) for v in clamped]


def build_ir_upload_chunks(slot: int, name: str, samples_int24: list[int]) -> list[str]:
    """slot: 0..4 (User IR 1..5)."""
    if not (0 <= slot <= 4):
        raise ValueError(f"IR slot must be 0..4, got {slot}")
    if len(samples_int24) != IR_DEVICE_TAPS:
        raise ValueError(f"Expected {IR_DEVICE_TAPS} samples, got {len(samples_int24)}")
    name_bytes = _ascii_bytes(name, 10)
    blob = bytearray(74 + IR_DEVICE_TAPS * 4)
    blob[0] = 0x11
    blob[1] = 0x21
    blob[6] = slot
    blob[8] = 0x10
    blob[9] = 0x0A
    blob[10 : 10 + len(name_bytes)] = name_bytes
    for i, s in enumerate(samples_int24):
        v = max(-IR_FULL_SCALE, min(IR_FULL_SCALE, int(s)))
        struct.pack_into("<i", blob, 74 + i * 4, v)
    return build_upload_chunks(blob)


# ---------------------------------------------------------------------------
# Inbound Reassembler & Classification
# ---------------------------------------------------------------------------

class MultiPacketReassembler:
    def __init__(self) -> None:
        self._responses: dict[str, dict[int, list[int]]] = {}

    def add_packet(self, sysex_bytes: list[int]) -> Optional[str]:
        if len(sysex_bytes) < 7 or sysex_bytes[0] != 0xF0:
            return None
        total = (sysex_bytes[3] << 4) | sysex_bytes[4]
        current = (sysex_bytes[5] << 4) | sysex_bytes[6]

        if total <= 1:
            return self._hex([0x80, 0x80, *sysex_bytes])

        key = f"{sysex_bytes[3]}_{sysex_bytes[4]}"
        pkts = self._responses.setdefault(key, {})
        pkts[current] = sysex_bytes

        if not all(i in pkts for i in range(total)):
            return None

        payload: list[int] = []
        for i in range(total):
            p = pkts[i]
            payload.extend(p[9:-1])

        first = pkts[0]
        del self._responses[key]
        return self._hex([
            0x80, 0x80, 0xF0,
            first[1], first[2],
            0x00, 0x01, 0x00, 0x00, 0x00, 0x00,
            *payload,
            0xF7,
        ])

    @staticmethod
    def _hex(arr: list[int]) -> str:
        return "".join(f"{b:02X}" for b in arr)


def classify_inbound(frame_hex: str) -> tuple[str, str]:
    h = frame_hex.upper()
    if h == ACK_FRAME:
        return ("ack", h)
    if h == MODIFIED_FRAME:
        return ("modified", h)
    if h == SAVED_FRAME:
        return ("saved", h)
    if h == TERMINATOR_FRAME:
        return ("terminator", h)
    if h.startswith("8080F0") and h.endswith("F7") and len(h) >= 8:
        return ("data", h)
    return ("malformed", h)


# ---------------------------------------------------------------------------
# Dump Decoders (Preset State, Effects, Params, Names)
# ---------------------------------------------------------------------------

def _to_byte_hex_list(hex_str: str) -> list[str]:
    return [hex_str[i : i + 2] for i in range(0, len(hex_str) - 1, 2)]


def _read_u16_after_marker(payload: list[str], payload_str: str, marker: str) -> Optional[int]:
    mi = payload_str.find(marker)
    if mi < 0 or mi % 2 != 0:
        return None
    b = (mi + len(marker)) // 2
    if b + 3 >= len(payload):
        return None
    lo = (int(payload[b], 16) << 4) | int(payload[b + 1], 16)
    hi = (int(payload[b + 2], 16) << 4) | int(payload[b + 3], 16)
    return (hi << 8) | lo


def decode_preset_dump(dump_hex: str, data: PocketMasterData) -> Optional[dict[str, Any]]:
    """Decode full 020401 preset dump into structured live state."""
    h = dump_hex.upper()
    if len(h) < 422:
        return None

    # 1. State & Chain Order (packet 0)
    packet0 = f"{USB_SYNTH_HEADER}{h[22:422]}F7"
    bytes0 = _to_byte_hex_list(packet0)
    payload0 = bytes0[5:-1]
    payload0_str = "".join(payload0)

    preset_volume = _read_u16_after_marker(payload0, payload0_str, "01020000040000")
    if preset_volume is None:
        preset_volume = 75
    preset_bpm = _read_u16_after_marker(payload0, payload0_str, "02020000040000")
    if preset_bpm is None:
        preset_bpm = 120

    csi = payload0_str.rfind("0A000000")
    if csi < 0:
        return None

    chain_byte_idx = csi // 2
    global_state_idx = chain_byte_idx - 10
    n1 = chain_byte_idx - 13
    n2 = chain_byte_idx - 12
    if global_state_idx < 0 or n1 < 0:
        return None

    global_state_byte = int(payload0[global_state_idx], 16)
    is_clone_mode = (global_state_byte & 2) != 0
    rvb_on = (global_state_byte & 1) != 0
    main_bitmask = int(payload0[n1][1] + payload0[n2][1], 16)

    module_states: dict[str, bool] = {}
    for mod_id in range(9):
        name = data.modules.get(mod_id)
        if not name:
            continue
        is_on = rvb_on if mod_id == 8 else ((main_bitmask & (1 << mod_id)) != 0)
        if is_clone_mode and mod_id == 4:
            is_on = True
        module_states[name] = is_on

    chain_data = payload0[chain_byte_idx + 4 :]
    chain_ids: list[int] = []
    seen: set[int] = set()
    i = 0
    while i < len(chain_data) - 1 and len(chain_ids) < 9:
        mid = int(chain_data[i], 16)
        if mid in data.modules and chain_data[i + 1] == "00" and mid not in seen:
            chain_ids.append(mid)
            seen.add(mid)
            i += 2
        else:
            i += 1
    if 0 not in seen and len(chain_ids) < 9:
        chain_ids.insert(0, 0)
    chain_order = [data.modules[mid] for mid in chain_ids]

    # 2. Selected Effects (packet 1)
    selected_effects: dict[int, int] = {0: 1}  # NR is always Gate (fxId 1)
    if len(h) >= 822:
        packet1 = _to_byte_hex_list(f"{USB_SYNTH_HEADER}{h[422:822]}F7")
        for mod_id, spec in data.effect_signatures.items():
            off = spec["offset"]
            length = spec["length"]
            if len(packet1) >= off + length:
                sig = "".join(packet1[off : off + length]).upper()
                fx_id = spec["sig_to_id"].get(sig)
                if fx_id is not None:
                    selected_effects[mod_id] = fx_id

    # 3. Parameter Values (5 split packets)
    parameters: dict[int, dict[int, float | int]] = {}
    if len(h) >= 1623:
        slices = [
            (22, 422),
            (422, 822),
            (822, 1222),
            (1222, 1622),
            (1622, len(h) - 1),
        ]
        packets = [_to_byte_hex_list(f"{USB_SYNTH_HEADER}{h[a:b]}F7") for a, b in slices]
        for mod_id, fx_id in selected_effects.items():
            fx_def = data.effects.get(fx_id)
            if not fx_def:
                continue
            mod_params: dict[int, float | int] = {}
            for p in fx_def.get("alg", []):
                alg_id = int(p["algId"])
                loc = data.algid_locations.get(f"{mod_id}_{alg_id}")
                if not loc:
                    continue
                pkt_idx, offset = loc["p"], loc["o"]
                if 0 <= pkt_idx < len(packets) and offset >= 0 and len(packets[pkt_idx]) >= offset + 6:
                    block = "".join(packets[pkt_idx][offset : offset + 6]).upper()
                    val = data.value_reverse_lookup.get(block)
                    if val is not None:
                        mod_params[alg_id] = val
            if mod_params:
                parameters[mod_id] = mod_params

    # Build rich per-module dictionary
    modules_detail: dict[str, Any] = {}
    for mod_id in range(10):
        mod_name = data.modules[mod_id]
        fx_id = selected_effects.get(mod_id)
        fx_def = data.effects.get(fx_id) if fx_id is not None else None
        raw_params = parameters.get(mod_id, {})
        named_params = {}
        if fx_def:
            for p in fx_def.get("alg", []):
                alg_id = int(p["algId"])
                named_params[p["name"]] = {
                    "algId": alg_id,
                    "value": raw_params.get(alg_id, p.get("defaultValue", 0)),
                    "min": p.get("min", 0),
                    "max": p.get("max", 100),
                    "step": p.get("step", 1),
                }
        modules_detail[mod_name] = {
            "moduleId": mod_id,
            "enabled": module_states.get(mod_name, True if mod_id == 9 and is_clone_mode else False),
            "effectId": fx_id,
            "effectName": fx_def["name"] if fx_def else None,
            "params": named_params,
        }

    return {
        "isCloneMode": is_clone_mode,
        "presetVolume": preset_volume,
        "presetBpm": preset_bpm,
        "chainOrder": chain_order,
        "moduleStates": module_states,
        "selectedEffects": {str(k): v for k, v in selected_effects.items()},
        "parameters": {str(k): {str(pk): pv for pk, pv in v.items()} for k, v in parameters.items()},
        "modules": modules_detail,
    }


def _strip_name_frame(frame_hex: str) -> str:
    h = frame_hex.upper()
    if h.startswith("8080F0"):
        h = h[6:]
    elif h.startswith("F0"):
        h = h[2:]
    if h.endswith("F7"):
        h = h[:-2]
    return h


def _decode_name_block(hex40: str, data: PocketMasterData) -> str:
    if len(hex40) != 40:
        return ""
    padding = False
    chars: list[str] = []
    for i in range(10):
        code = hex40[i * 4 : i * 4 + 4].upper()
        if padding:
            if code != "0000":
                return ""
        elif code not in data.code_to_char:
            return ""
        elif data.code_to_char[code] is None:
            padding = True
        else:
            chars.append(data.code_to_char[code])
    return "".join(chars)


def decode_preset_names(frame_hex: str, data: PocketMasterData) -> dict[str, str]:
    """Decode all 100 preset names (P01..P50, F01..F50)."""
    payload = _strip_name_frame(frame_hex)
    out: dict[str, str] = {}
    for i in range(100):
        start = (20 + 40 * i) * 2
        end = start + 40
        if end > len(payload):
            break
        name = _decode_name_block(payload[start:end], data)
        label = f"P{i + 1:02d}" if i < 50 else f"F{i - 49:02d}"
        if name:
            out[label] = name
    return out


def decode_user_names(frame_hex: str, data: PocketMasterData, fallback_prefix: str) -> list[str]:
    """Decode 5 User Clone or User IR slot names."""
    payload = _strip_name_frame(frame_hex)
    names: list[str] = []
    for i in range(5):
        start = (22 + 32 * i) * 2
        end = start + 40
        name = _decode_name_block(payload[start:end], data) if end <= len(payload) else ""
        names.append(name if name else f"{fallback_prefix} {i + 1}")
    return names
