import React, { useEffect, useRef } from "react";

function fmtTime(sec) {
  const s = Math.max(0, Number(sec || 0));
  const m = Math.floor(s / 60);
  const rem = (s % 60).toFixed(1).padStart(4, "0");
  return `${m}:${rem}`;
}

/**
 * Interactive audio waveform selector.
 * Click anywhere to move the selection window, or drag left/right handles.
 */
export default function WaveformPicker({
  peaks = [],
  durationSec = 0,
  startSec = 0,
  windowSec = 10,
  theme = "dark",
  onChangeSelection,
}) {
  const canvasRef = useRef(null);
  const dragModeRef = useRef(null);

  const endSec = Math.min(durationSec || startSec + windowSec, startSec + windowSec);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !peaks.length || durationSec <= 0) return;
    const dpr = window.devicePixelRatio || 1;
    const w = canvas.clientWidth || 560;
    const h = canvas.clientHeight || 110;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);

    const isLight = theme === "light";
    ctx.fillStyle = isLight ? "#eef2f8" : "#0e1118";
    ctx.fillRect(0, 0, w, h);

    // Selection highlight band
    const x0 = (startSec / durationSec) * w;
    const x1 = (endSec / durationSec) * w;
    ctx.fillStyle = isLight ? "rgba(230, 74, 0, 0.14)" : "rgba(255, 85, 0, 0.18)";
    ctx.fillRect(x0, 0, Math.max(4, x1 - x0), h);

    // Waveform bars
    const n = peaks.length;
    const step = w / n;
    const barW = Math.max(1.5, step - 1.2);
    const midY = h / 2;

    for (let i = 0; i < n; i++) {
      const bx = i * step;
      const t = (i / n) * durationSec;
      const inSel = t >= startSec && t <= endSec;
      const amp = Math.max(0.06, peaks[i]) * (h * 0.44);
      ctx.fillStyle = inSel
        ? isLight
          ? "#e64a00"
          : "#ff5c14"
        : isLight
          ? "#9aa6bc"
          : "#374259";
      ctx.fillRect(bx, midY - amp, barW, amp * 2);
    }

    // Draggable left & right selection handles
    ctx.strokeStyle = isLight ? "#cc3d00" : "#ff6b1a";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(x0, 0);
    ctx.lineTo(x0, h);
    ctx.moveTo(x1, 0);
    ctx.lineTo(x1, h);
    ctx.stroke();

    // Handle pills
    ctx.fillStyle = isLight ? "#e64a00" : "#ff5500";
    ctx.fillRect(Math.max(0, x0 - 3), h / 2 - 14, 6, 28);
    ctx.fillRect(Math.min(w - 6, x1 - 3), h / 2 - 14, 6, 28);
  }, [peaks, durationSec, startSec, endSec, theme]);

  function timeFromEvent(e) {
    const rect = canvasRef.current.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    return ratio * durationSec;
  }

  function handlePointerDown(e) {
    if (!durationSec) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    const t = timeFromEvent(e);
    const tol = Math.max(1.2, durationSec * 0.025);
    if (Math.abs(t - startSec) < tol) {
      dragModeRef.current = "left";
    } else if (Math.abs(t - endSec) < tol) {
      dragModeRef.current = "right";
    } else if (t > startSec && t < endSec) {
      dragModeRef.current = { mode: "move", offset: t - startSec };
    } else {
      const nextStart = Math.max(0, Math.min(durationSec - windowSec, t - windowSec / 2));
      onChangeSelection?.(Number(nextStart.toFixed(1)), Number(windowSec.toFixed(1)));
      dragModeRef.current = { mode: "move", offset: windowSec / 2 };
    }
  }

  function handlePointerMove(e) {
    if (!dragModeRef.current || !durationSec) return;
    const t = timeFromEvent(e);
    if (dragModeRef.current === "left") {
      const ns = Math.max(0, Math.min(endSec - 2.0, t));
      const nw = Math.min(30, endSec - ns);
      onChangeSelection?.(Number(ns.toFixed(1)), Number(nw.toFixed(1)));
    } else if (dragModeRef.current === "right") {
      const ne = Math.max(startSec + 2.0, Math.min(durationSec, t));
      const nw = Math.min(30, ne - startSec);
      onChangeSelection?.(Number(startSec.toFixed(1)), Number(nw.toFixed(1)));
    } else if (dragModeRef.current?.mode === "move") {
      const ns = Math.max(0, Math.min(durationSec - windowSec, t - dragModeRef.current.offset));
      onChangeSelection?.(Number(ns.toFixed(1)), Number(windowSec.toFixed(1)));
    }
  }

  function handlePointerUp() {
    dragModeRef.current = null;
  }

  return (
    <div className="waveform-picker">
      <canvas
        ref={canvasRef}
        className="waveform-canvas"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
      />
      <div className="waveform-meta">
        <span>0:00.0</span>
        <span className="waveform-sel-badge">
          {fmtTime(startSec)} — {fmtTime(endSec)} ({windowSec.toFixed(1)}s)
        </span>
        <span>{fmtTime(durationSec)}</span>
      </div>
    </div>
  );
}
