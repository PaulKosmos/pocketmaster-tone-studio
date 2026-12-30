"""
Pure-Python native Windows MIDI SysEx transport via winmm.dll (ctypes).
Zero C++ compiler or third-party native wheels required — works out of the box
on Windows 10/11 (x64 and x86).
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import queue
import threading
import time
from typing import Callable, Optional

winmm = ctypes.WinDLL("winmm")

# Constants
MMSYSERR_NOERROR = 0
CALLBACK_FUNCTION = 0x00030000
MIM_OPEN = 0x3C1
MIM_CLOSE = 0x3C2
MIM_DATA = 0x3C3
MIM_LONGDATA = 0x3C4
MIM_ERROR = 0x3C5
MIM_LONGERROR = 0x3C6
MHDR_DONE = 0x00000001
MHDR_PREPARED = 0x00000002

HANDLE = ctypes.c_void_p
DWORD_PTR = ctypes.c_size_t


class MIDIINCAPSW(ctypes.Structure):
    _fields_ = [
        ("wMid", wintypes.WORD),
        ("wPid", wintypes.WORD),
        ("vDriverVersion", wintypes.DWORD),
        ("szPname", wintypes.WCHAR * 32),
        ("dwSupport", wintypes.DWORD),
    ]


class MIDIOUTCAPSW(ctypes.Structure):
    _fields_ = [
        ("wMid", wintypes.WORD),
        ("wPid", wintypes.WORD),
        ("vDriverVersion", wintypes.DWORD),
        ("szPname", wintypes.WCHAR * 32),
        ("wTechnology", wintypes.WORD),
        ("wVoices", wintypes.WORD),
        ("wNotes", wintypes.WORD),
        ("wChannelMask", wintypes.WORD),
        ("dwSupport", wintypes.DWORD),
    ]


class MIDIHDR(ctypes.Structure):
    _fields_ = [
        ("lpData", ctypes.POINTER(ctypes.c_ubyte)),
        ("dwBufferLength", wintypes.DWORD),
        ("dwBytesRecorded", wintypes.DWORD),
        ("dwUser", DWORD_PTR),
        ("dwFlags", wintypes.DWORD),
        ("lpNext", ctypes.c_void_p),
        ("reserved", DWORD_PTR),
        ("dwOffset", wintypes.DWORD),
        ("dwReserved", DWORD_PTR * 8),
    ]


MIDIINPROC = ctypes.WINFUNCTYPE(
    None,
    HANDLE,
    wintypes.UINT,
    DWORD_PTR,
    DWORD_PTR,
    DWORD_PTR,
)

# Function signatures
winmm.midiInGetNumDevs.restype = wintypes.UINT
winmm.midiOutGetNumDevs.restype = wintypes.UINT

winmm.midiInGetDevCapsW.argtypes = [DWORD_PTR, ctypes.POINTER(MIDIINCAPSW), wintypes.UINT]
winmm.midiInGetDevCapsW.restype = wintypes.UINT

winmm.midiOutGetDevCapsW.argtypes = [DWORD_PTR, ctypes.POINTER(MIDIOUTCAPSW), wintypes.UINT]
winmm.midiOutGetDevCapsW.restype = wintypes.UINT

winmm.midiInOpen.argtypes = [ctypes.POINTER(HANDLE), wintypes.UINT, DWORD_PTR, DWORD_PTR, wintypes.DWORD]
winmm.midiInOpen.restype = wintypes.UINT

winmm.midiInClose.argtypes = [HANDLE]
winmm.midiInClose.restype = wintypes.UINT

winmm.midiInStart.argtypes = [HANDLE]
winmm.midiInStart.restype = wintypes.UINT

winmm.midiInStop.argtypes = [HANDLE]
winmm.midiInStop.restype = wintypes.UINT

winmm.midiInReset.argtypes = [HANDLE]
winmm.midiInReset.restype = wintypes.UINT

winmm.midiInPrepareHeader.argtypes = [HANDLE, ctypes.POINTER(MIDIHDR), wintypes.UINT]
winmm.midiInPrepareHeader.restype = wintypes.UINT

winmm.midiInUnprepareHeader.argtypes = [HANDLE, ctypes.POINTER(MIDIHDR), wintypes.UINT]
winmm.midiInUnprepareHeader.restype = wintypes.UINT

winmm.midiInAddBuffer.argtypes = [HANDLE, ctypes.POINTER(MIDIHDR), wintypes.UINT]
winmm.midiInAddBuffer.restype = wintypes.UINT

winmm.midiOutOpen.argtypes = [ctypes.POINTER(HANDLE), wintypes.UINT, DWORD_PTR, DWORD_PTR, wintypes.DWORD]
winmm.midiOutOpen.restype = wintypes.UINT

winmm.midiOutClose.argtypes = [HANDLE]
winmm.midiOutClose.restype = wintypes.UINT

winmm.midiOutReset.argtypes = [HANDLE]
winmm.midiOutReset.restype = wintypes.UINT

winmm.midiOutPrepareHeader.argtypes = [HANDLE, ctypes.POINTER(MIDIHDR), wintypes.UINT]
winmm.midiOutPrepareHeader.restype = wintypes.UINT

winmm.midiOutUnprepareHeader.argtypes = [HANDLE, ctypes.POINTER(MIDIHDR), wintypes.UINT]
winmm.midiOutUnprepareHeader.restype = wintypes.UINT

winmm.midiOutLongMsg.argtypes = [HANDLE, ctypes.POINTER(MIDIHDR), wintypes.UINT]
winmm.midiOutLongMsg.restype = wintypes.UINT

winmm.midiOutShortMsg.argtypes = [HANDLE, wintypes.DWORD]
winmm.midiOutShortMsg.restype = wintypes.UINT


def _check(res: int, op: str) -> None:
    if res != MMSYSERR_NOERROR:
        raise OSError(f"winmm.{op} failed with MMRESULT={res}")


def list_input_ports() -> list[str]:
    count = winmm.midiInGetNumDevs()
    ports: list[str] = []
    for i in range(count):
        caps = MIDIINCAPSW()
        if winmm.midiInGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == MMSYSERR_NOERROR:
            ports.append(caps.szPname)
    return ports


def list_output_ports() -> list[str]:
    count = winmm.midiOutGetNumDevs()
    ports: list[str] = []
    for i in range(count):
        caps = MIDIOUTCAPSW()
        if winmm.midiOutGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == MMSYSERR_NOERROR:
            ports.append(caps.szPname)
    return ports


class WinMidiIn:
    """Thread-safe Windows MIDI SysEx receiver using pooled MIDIHDR buffers."""

    def __init__(self, port_index: int, on_sysex: Callable[[list[int]], None], buf_count: int = 16, buf_size: int = 4096) -> None:
        self._port_index = port_index
        self._on_sysex = on_sysex
        self._buf_count = buf_count
        self._buf_size = buf_size
        self._handle = HANDLE()
        self._closed = False
        self._done_queue: queue.Queue[Optional[int]] = queue.Queue()
        self._buffers: list[ctypes.Array[ctypes.c_ubyte]] = []
        self._headers: list[MIDIHDR] = []
        self._sysex_accum: list[int] = []

        # Keep strong reference to callback so GC cannot collect it
        self._cb_ref = MIDIINPROC(self._midi_in_proc)
        self._worker = threading.Thread(target=self._worker_loop, daemon=True, name="WinMidiInWorker")

        _check(
            winmm.midiInOpen(
                ctypes.byref(self._handle),
                port_index,
                ctypes.cast(self._cb_ref, ctypes.c_void_p).value or 0,
                0,
                CALLBACK_FUNCTION,
            ),
            "midiInOpen",
        )

        hdr_size = ctypes.sizeof(MIDIHDR)
        for idx in range(self._buf_count):
            buf = (ctypes.c_ubyte * self._buf_size)()
            hdr = MIDIHDR()
            hdr.lpData = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
            hdr.dwBufferLength = self._buf_size
            hdr.dwUser = idx
            _check(winmm.midiInPrepareHeader(self._handle, ctypes.byref(hdr), hdr_size), "midiInPrepareHeader")
            _check(winmm.midiInAddBuffer(self._handle, ctypes.byref(hdr), hdr_size), "midiInAddBuffer")
            self._buffers.append(buf)
            self._headers.append(hdr)

        self._worker.start()
        _check(winmm.midiInStart(self._handle), "midiInStart")

    def _midi_in_proc(self, _hmi: int, wmsg: int, _dw_instance: int, dw_param1: int, _dw_param2: int) -> None:
        if self._closed:
            return
        if wmsg == MIM_LONGDATA and dw_param1:
            hdr = ctypes.cast(dw_param1, ctypes.POINTER(MIDIHDR)).contents
            if hdr.dwBytesRecorded > 0:
                self._done_queue.put(int(hdr.dwUser))

    def _worker_loop(self) -> None:
        hdr_size = ctypes.sizeof(MIDIHDR)
        while not self._closed:
            try:
                idx = self._done_queue.get(timeout=0.1)
            except queue.Empty:
                continue
            if idx is None or self._closed:
                break
            hdr = self._headers[idx]
            n = int(hdr.dwBytesRecorded)
            if n > 0:
                data = list(self._buffers[idx][:n])
                self._dispatch_bytes(data)
            if not self._closed:
                hdr.dwBytesRecorded = 0
                hdr.dwFlags &= ~MHDR_DONE
                try:
                    winmm.midiInAddBuffer(self._handle, ctypes.byref(hdr), hdr_size)
                except Exception:
                    pass

    def _dispatch_bytes(self, data: list[int]) -> None:
        # Handle both single-buffer complete F0..F7 frames and multi-buffer splits
        for b in data:
            if b == 0xF0:
                self._sysex_accum = [0xF0]
            elif self._sysex_accum:
                self._sysex_accum.append(b)
                if b == 0xF7:
                    msg = self._sysex_accum
                    self._sysex_accum = []
                    try:
                        self._on_sysex(msg)
                    except Exception:
                        pass

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._done_queue.put(None)
        if self._handle:
            try:
                winmm.midiInStop(self._handle)
            except Exception:
                pass
            try:
                winmm.midiInReset(self._handle)
            except Exception:
                pass
            self._worker.join(timeout=1.0)
            hdr_size = ctypes.sizeof(MIDIHDR)
            for hdr in self._headers:
                try:
                    winmm.midiInUnprepareHeader(self._handle, ctypes.byref(hdr), hdr_size)
                except Exception:
                    pass
            try:
                winmm.midiInClose(self._handle)
            except Exception:
                pass
            self._handle = HANDLE()


class WinMidiOut:
    """Thread-safe Windows MIDI SysEx transmitter."""

    def __init__(self, port_index: int) -> None:
        self._handle = HANDLE()
        self._lock = threading.Lock()
        _check(
            winmm.midiOutOpen(ctypes.byref(self._handle), port_index, 0, 0, 0),
            "midiOutOpen",
        )

    def send_sysex(self, data: list[int] | bytes) -> None:
        raw = bytes(data)
        buf = (ctypes.c_ubyte * len(raw)).from_buffer_copy(raw)
        hdr = MIDIHDR()
        hdr.lpData = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
        hdr.dwBufferLength = len(raw)
        hdr.dwBytesRecorded = len(raw)
        hdr_size = ctypes.sizeof(MIDIHDR)

        with self._lock:
            if not self._handle:
                raise RuntimeError("MIDI output port is closed")
            _check(winmm.midiOutPrepareHeader(self._handle, ctypes.byref(hdr), hdr_size), "midiOutPrepareHeader")
            try:
                _check(winmm.midiOutLongMsg(self._handle, ctypes.byref(hdr), hdr_size), "midiOutLongMsg")
                deadline = time.monotonic() + 1.0
                while not (hdr.dwFlags & MHDR_DONE) and time.monotonic() < deadline:
                    time.sleep(0.001)
            finally:
                winmm.midiOutUnprepareHeader(self._handle, ctypes.byref(hdr), hdr_size)

    def close(self) -> None:
        with self._lock:
            if self._handle:
                try:
                    winmm.midiOutReset(self._handle)
                except Exception:
                    pass
                try:
                    winmm.midiOutClose(self._handle)
                except Exception:
                    pass
                self._handle = HANDLE()
