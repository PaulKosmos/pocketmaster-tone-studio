"""
CLI utility to inspect MIDI ports, connect to Sonicake Pocket Master,
dump live state, and test commands from the command line.
"""
from __future__ import annotations

import argparse
import json
import sys

from backend.pocketmaster.data import get_pm_data
from backend.pocketmaster.transport import PocketMasterDevice, list_midi_ports


def main() -> int:
    parser = argparse.ArgumentParser(description="PocketMaster Tone Studio CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("ports", help="List available Windows MIDI ports")
    sub.add_parser("status", help="Connect to Pocket Master and read live state + slots")
    sub.add_parser("catalog", help="Print all Pocket Master modules, effects, and knobs")

    args = parser.parse_args()

    if args.cmd == "ports":
        print(json.dumps(list_midi_ports(), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "catalog":
        print(json.dumps(get_pm_data().build_catalog(), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "status":
        dev = PocketMasterDevice()
        try:
            conn = dev.connect()
            state = dev.read_live_state()
            clones = dev.read_user_clone_names()
            irs = dev.read_user_ir_names()
            presets = dev.read_preset_names()
            out = {
                "connection": conn,
                "liveState": state,
                "userClones": clones,
                "userIRs": irs,
                "presetCount": len(presets),
                "samplePresets": dict(list(presets.items())[:10]),
            }
            print(json.dumps(out, indent=2, ensure_ascii=False))
            return 0
        except Exception as exc:
            print(json.dumps({"error": str(exc), "ports": list_midi_ports()}, indent=2, ensure_ascii=False))
            return 1
        finally:
            dev.disconnect()

    return 0


if __name__ == "__main__":
    sys.exit(main())
