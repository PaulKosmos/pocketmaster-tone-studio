"""
USB-MIDI transport for Sonicake Pocket Master using native Windows winmm.dll.
Supports auto-detection, live two-way state sync, preset editing,
User-IR uploads, and NAM Clone (.clo) uploads.
"""
from __future__ import annotations

import queue
import threading
import time
from typing import Any, Callable, Optional

from .data import PocketMasterData, get_pm_data
from .winmm_midi import WinMidiIn, WinMidiOut, list_input_ports, list_output_ports
from .protocol import (
    CLONE_COMMIT_SIG,
    CLONE_NAMES_REQUEST,
    IR_COMMIT_SIG,
    IR_NAMES_REQUEST,
    PRESET_NAMES_REQUEST,
    SESSION_INIT_REQUEST,
    STATE_DUMP_REQUEST,
    CloProfile,
    MultiPacketReassembler,
    build_clo_upload_chunks,
    build_ir_upload_chunks,
    build_preset_field_frame,
    build_save_preset_frame,
    classify_inbound,
    decode_preset_dump,
    decode_preset_names,
    decode_user_names,
    format_param_value_key,
    to_wire_usb,
)


def list_midi_ports() -> dict[str, Any]:
    in_ports = list_input_ports()
    out_ports = list_output_ports()

    keywords = ("pocket master", "pocket", "smart box", "sonicake")

    def _matches(ports: list[str]) -> Optional[str]:
        for p in ports:
            low = p.lower()
            if any(k in low for k in keywords):
                return p
        return None

    return {
        "inputs": in_ports,
        "outputs": out_ports,
        "detectedInput": _matches(in_ports),
        "detectedOutput": _matches(out_ports),
    }


class PocketMasterDevice:
    def __init__(self, data: Optional[PocketMasterData] = None) -> None:
        self.data = data or get_pm_data()
        self._midi_in: Optional[WinMidiIn] = None
        self._midi_out: Optional[WinMidiOut] = None
        self._reassembler = MultiPacketReassembler()
        self._io_lock = threading.RLock()
        self._msg_queue: queue.Queue[tuple[str, str]] = queue.Queue()
        self._listeners: list[Callable[[str, str], None]] = []
        self.connected_input: Optional[str] = None
        self.connected_output: Optional[str] = None
        self.session_initialized: bool = False

    @property
    def is_connected(self) -> bool:
        return self._midi_in is not None and self._midi_out is not None

    def add_listener(self, cb: Callable[[str, str], None]) -> None:
        self._listeners.append(cb)

    def _on_midi_message(self, msg: list[int]) -> None:
        if not msg or len(msg) < 7 or msg[0] != 0xF0:
            return
        try:
            frame_hex = self._reassembler.add_packet(list(msg))
        except Exception:
            return
        if frame_hex is None:
            return
        kind, payload = classify_inbound(frame_hex)
        self._msg_queue.put((kind, payload))
        for cb in list(self._listeners):
            try:
                cb(kind, payload)
            except Exception:
                pass

    def connect(
        self,
        input_port: Optional[str] = None,
        output_port: Optional[str] = None,
    ) -> dict[str, Any]:
        with self._io_lock:
            self.disconnect()
            ports = list_midi_ports()
            in_name = input_port or ports["detectedInput"]
            out_name = output_port or ports["detectedOutput"]

            if not in_name or not out_name:
                raise RuntimeError(
                    "Pocket Master MIDI port not found. "
                    f"Available inputs={ports['inputs']}, outputs={ports['outputs']}"
                )

            in_idx = ports["inputs"].index(in_name)
            out_idx = ports["outputs"].index(out_name)

            midi_in = WinMidiIn(in_idx, self._on_midi_message)
            midi_out = WinMidiOut(out_idx)

            self._midi_in = midi_in
            self._midi_out = midi_out
            self.connected_input = in_name
            self.connected_output = out_name
            self._reassembler = MultiPacketReassembler()
            self._drain_queue()

            # Initialize edit session (required for IR/Clone flash commits!)
            init_reply = self.enter_edit_session()
            self.session_initialized = init_reply is not None

            return {
                "connected": True,
                "inputPort": in_name,
                "outputPort": out_name,
                "sessionInitialized": self.session_initialized,
            }

    def disconnect(self) -> None:
        with self._io_lock:
            if self._midi_in is not None:
                try:
                    self._midi_in.close()
                except Exception:
                    pass
                self._midi_in = None
            if self._midi_out is not None:
                try:
                    self._midi_out.close()
                except Exception:
                    pass
                self._midi_out = None
            self.connected_input = None
            self.connected_output = None
            self.session_initialized = False

    def _drain_queue(self) -> None:
        while True:
            try:
                self._msg_queue.get_nowait()
            except queue.Empty:
                break

    def send_frame(self, frame_hex: str) -> None:
        if not self._midi_out:
            raise RuntimeError("Not connected to Pocket Master")
        wire = to_wire_usb(frame_hex)
        self._midi_out.send_sysex(wire)

    def _await_message(
        self,
        predicate: Callable[[str, str], bool],
        timeout: float = 1.5,
    ) -> Optional[tuple[str, str]]:
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            try:
                item = self._msg_queue.get(timeout=remaining)
            except queue.Empty:
                return None
            if predicate(item[0], item[1]):
                return item

    def send_and_await_ack(self, frame_hex: str, timeout: float = 0.8) -> bool:
        with self._io_lock:
            self._drain_queue()
            self.send_frame(frame_hex)
            res = self._await_message(lambda k, _: k == "ack", timeout=timeout)
            return res is not None

    def _request_data(self, request_hex: str, timeout: float = 1.8) -> Optional[str]:
        with self._io_lock:
            self._drain_queue()
            self.send_frame(request_hex)
            res = self._await_message(lambda k, _: k == "data", timeout=timeout)
            return res[1] if res else None

    # ---- High-level Device Reads ----

    def enter_edit_session(self, timeout: float = 1.2) -> Optional[str]:
        return self._request_data(SESSION_INIT_REQUEST, timeout=timeout)

    def read_live_state(self, timeout: float = 1.8) -> Optional[dict[str, Any]]:
        dump = self._request_data(STATE_DUMP_REQUEST, timeout=timeout)
        if not dump:
            return None
        return decode_preset_dump(dump, self.data)

    def read_preset_names(self, timeout: float = 2.5) -> dict[str, str]:
        dump = self._request_data(PRESET_NAMES_REQUEST, timeout=timeout)
        if not dump:
            return {}
        return decode_preset_names(dump, self.data)

    def read_user_clone_names(self, timeout: float = 1.5) -> list[str]:
        dump = self._request_data(CLONE_NAMES_REQUEST, timeout=timeout)
        if not dump:
            return [f"User Clone {i+1}" for i in range(5)]
        return decode_user_names(dump, self.data, "User Clone")

    def read_user_ir_names(self, timeout: float = 1.5) -> list[str]:
        dump = self._request_data(IR_NAMES_REQUEST, timeout=timeout)
        if not dump:
            return [f"User IR {i+1}" for i in range(5)]
        return decode_user_names(dump, self.data, "User IR")

    # ---- High-level Live Editing ----

    def select_preset(self, label: str) -> None:
        with self._io_lock:
            self.send_frame(self.data.frame_select_preset(label))
            time.sleep(0.06)

    def set_module_enabled(self, module: int | str, enabled: bool) -> None:
        mod_id = self.data.module_id(module)
        with self._io_lock:
            self.send_frame(self.data.frame_module_state(mod_id, enabled))
            time.sleep(0.02)

    def set_amp_mode(self, clone_mode: bool) -> None:
        with self._io_lock:
            self.send_frame(self.data.frame_amp_mode(clone_mode))
            time.sleep(0.03)

    def set_effect_type(self, module: int | str, effect: int | str) -> int:
        mod_id = self.data.module_id(module)
        fx_id = self.data.find_effect_id(mod_id, effect)
        with self._io_lock:
            self.send_frame(self.data.frame_effect_type(mod_id, fx_id))
            time.sleep(0.03)
        return fx_id

    def set_parameter(
        self,
        module: int | str,
        param: int | str,
        value: float | int,
        fx_id: Optional[int] = None,
    ) -> None:
        mod_id = self.data.module_id(module)
        if isinstance(param, int) or (isinstance(param, str) and param.strip().isdigit()):
            alg_id = int(param)
        else:
            if fx_id is None:
                raise ValueError("fx_id is required when setting parameter by name")
            alg_id = self.data.find_param_alg_id(fx_id, param)
        val_key = format_param_value_key(value)
        frame = self.data.frame_parameter(mod_id, alg_id, val_key)
        with self._io_lock:
            self.send_frame(frame)
            time.sleep(0.015)

    def set_preset_volume(self, volume: int) -> None:
        v = max(0, min(100, int(volume)))
        with self._io_lock:
            self.send_frame(build_preset_field_frame(1, v))
            time.sleep(0.02)

    def set_preset_bpm(self, bpm: int) -> None:
        b = max(40, min(260, int(bpm)))
        with self._io_lock:
            self.send_frame(build_preset_field_frame(2, b))
            time.sleep(0.02)

    def set_chain_order(self, chain_order: list[str] | str) -> None:
        frame = self.data.frame_chain_order(chain_order)
        with self._io_lock:
            self.send_frame(frame)
            time.sleep(0.04)

    def save_preset(self, slot: int, name: str) -> bool:
        """Save current live preset to User slot 1..50 with up to 10-char name."""
        frame = build_save_preset_frame(name, slot, self.data)
        with self._io_lock:
            self._drain_queue()
            self.send_frame(frame)
            res = self._await_message(lambda k, _: k in ("saved", "ack"), timeout=2.0)
            return res is not None

    # ---- Chunked Flash Uploads (User Clone & User IR) ----

    def _upload_chunks(
        self,
        chunks: list[str],
        commit_sig: str,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        ack_timeout: float = 1.2,
        ack_retries: int = 10,
        commit_timeout: float = 6.0,
    ) -> str:
        with self._io_lock:
            if not self.session_initialized:
                self.enter_edit_session()
                self.session_initialized = True

            total = len(chunks)
            for idx, frame in enumerate(chunks):
                acked = False
                for _ in range(ack_retries):
                    if self.send_and_await_ack(frame, timeout=ack_timeout):
                        acked = True
                        break
                if not acked:
                    return "no_ack"
                if progress_cb:
                    progress_cb(idx + 1, total)

            res = self._await_message(
                lambda k, h: k == "data" and commit_sig in h.upper(),
                timeout=commit_timeout,
            )
            return "committed" if res is not None else "not_committed"

    def upload_clone(
        self,
        slot: int,
        name: str,
        profile: CloProfile,
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> str:
        chunks = build_clo_upload_chunks(slot, name, profile)
        return self._upload_chunks(chunks, CLONE_COMMIT_SIG, progress_cb=progress_cb)

    def upload_ir(
        self,
        slot: int,
        name: str,
        samples_int24: list[int],
        progress_cb: Optional[Callable[[int, int], None]] = None,
    ) -> str:
        chunks = build_ir_upload_chunks(slot, name, samples_int24)
        return self._upload_chunks(chunks, IR_COMMIT_SIG, progress_cb=progress_cb)
