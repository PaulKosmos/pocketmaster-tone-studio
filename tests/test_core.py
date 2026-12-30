"""Quick smoke tests for Pocket Master protocol, .clo codec, Match-EQ IR, and audio analyzer."""
from __future__ import annotations

import numpy as np

from backend.audio.analyzer import analyze_guitar_clip
from backend.audio.match_eq import build_match_eq_ir
from backend.pocketmaster.data import get_pm_data
from backend.pocketmaster.protocol import (
    CloProfile,
    build_clo_upload_chunks,
    build_ir_upload_chunks,
    build_preset_field_frame,
    build_save_preset_frame,
    crc8_smbus,
    crc16_modbus,
    decode_clo,
    encode_clo,
)


def main() -> None:
    # 1. Checksum golden checks
    assert crc16_modbus(b"123456789") == 0x4B37, f"CRC16 mismatch: {crc16_modbus(b'123456789'):#x}"
    assert crc8_smbus([0x01, 0x00, 0x02, 0x12, 0x24]) >= 0

    # 2. Data catalog check
    data = get_pm_data()
    catalog = data.build_catalog()
    assert len(catalog) == 10, f"Expected 10 modules, got {len(catalog)}"
    assert len(catalog["AMP"]["effects"]) == 22, f"Expected 22 PM amps, got {len(catalog['AMP']['effects'])}"
    assert len(catalog["IR"]["effects"]) == 20, f"Expected 20 PM IRs, got {len(catalog['IR']['effects'])}"

    # 3. Preset field & save frames
    bpm_frame = build_preset_field_frame(2, 128)
    assert bpm_frame.startswith("8080f0") and bpm_frame.endswith("f7")
    save_frame = build_save_preset_frame("MasterPop", 1, data)
    assert save_frame.startswith("8080f0") and save_frame.endswith("f7")

    # 4. .clo roundtrip + upload chunks
    prof = CloProfile(
        array_a=[0.01] * 128,
        array_b=[0.02] * 2048,
        gains=[0.5, 0.48, 4.2, 3.9],
    )
    raw_clo = encode_clo(prof)
    assert len(raw_clo) == 8840
    prof2 = decode_clo(raw_clo)
    assert abs(prof2.gains[0] - 0.5) < 1e-5
    clo_chunks = build_clo_upload_chunks(0, "TestNAM", prof)
    assert len(clo_chunks) > 100

    # 5. Audio analyzer + Match-EQ IR generation + IR upload chunks
    sr = 44100
    t = np.linspace(0, 3.0, sr * 3, endpoint=False)
    rng = np.random.default_rng(42)
    src = 0.2 * np.sin(2 * np.pi * 220 * t) + 0.05 * rng.standard_normal(len(t))
    tgt = 0.25 * np.tanh(3.0 * np.sin(2 * np.pi * 220 * t)) + 0.06 * rng.standard_normal(len(t))

    metrics = analyze_guitar_clip(tgt, sr)
    assert "estimatedGainStyle" in metrics and "bandsRelativeDb" in metrics

    ir_res = build_match_eq_ir(tgt, src, sample_rate=sr, strength=0.8)
    assert len(ir_res["samplesInt24"]) == 512
    ir_chunks = build_ir_upload_chunks(0, "MatchEQ", ir_res["samplesInt24"])
    assert len(ir_chunks) == 112

    print("ALL CORE TESTS PASSED:", {
        "modules": len(catalog),
        "pmAmps": len(catalog["AMP"]["effects"]),
        "pmIRs": len(catalog["IR"]["effects"]),
        "cloChunks": len(clo_chunks),
        "irChunks": len(ir_chunks),
        "sampleGainStyle": metrics["estimatedGainStyle"],
    })


if __name__ == "__main__":
    main()
