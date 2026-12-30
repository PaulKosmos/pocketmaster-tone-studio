import React, { useRef } from "react";

const TICKS = Array.from({ length: 11 }, (_, i) => -135 + i * 27);

/**
 * Studio-grade knurled metallic SVG rotary knob with 11 radial scale ticks,
 * glowing value arc, vertical pointer drag, scroll wheel, and double-click reset.
 */
export default function RotaryKnob({
  label,
  value,
  min = 0,
  max = 100,
  step = 1,
  color = "var(--accent)",
  disabled = false,
  onChange,
  onCommit,
}) {
  const dragRef = useRef(null);
  const clamped = Math.max(min, Math.min(max, Number(value ?? min)));
  const norm = max > min ? (clamped - min) / (max - min) : 0;

  const angle = -135 + norm * 270;
  const r = 27;
  const cx = 38;
  const cy = 38;
  const circ = 2 * Math.PI * r;
  const arcLen = circ * 0.75;
  const dashOffset = arcLen * (1 - norm);

  function snap(v) {
    const c = Math.max(min, Math.min(max, v));
    const s = Math.round((c - min) / step) * step + min;
    return step < 1 ? Number(s.toFixed(1)) : Math.round(s);
  }

  function handlePointerDown(e) {
    if (disabled) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    dragRef.current = { startY: e.clientY, startVal: clamped };
  }

  function handlePointerMove(e) {
    if (!dragRef.current || disabled) return;
    const dy = dragRef.current.startY - e.clientY;
    const next = snap(dragRef.current.startVal + (dy / 140) * (max - min));
    if (next !== clamped) onChange?.(next);
  }

  function handlePointerUp() {
    if (!dragRef.current) return;
    dragRef.current = null;
    onCommit?.(clamped);
  }

  function handleWheel(e) {
    if (disabled) return;
    e.preventDefault();
    const next = snap(clamped + (e.deltaY < 0 ? step : -step));
    onChange?.(next);
    onCommit?.(next);
  }

  function handleDoubleClick() {
    if (disabled) return;
    const mid = min < 0 && max > 0 ? 0 : Math.round((min + max) / 2);
    onChange?.(mid);
    onCommit?.(mid);
  }

  return (
    <div className={`knob-unit ${disabled ? "is-disabled" : ""}`}>
      <div
        className="knob-dial"
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onWheel={handleWheel}
        onDoubleClick={handleDoubleClick}
        title="Drag vertically, scroll wheel, or double-click to reset"
      >
        <svg viewBox="0 0 76 76" className="knob-svg">
          {/* 11 precision scale ticks */}
          {TICKS.map((deg, idx) => {
            const activeTick = idx / (TICKS.length - 1) <= norm + 0.01;
            return (
              <line
                key={deg}
                x1={cx}
                y1={4}
                x2={cx}
                y2={7.5}
                stroke={activeTick ? color : "var(--knob-tick)"}
                strokeWidth={idx === 0 || idx === 5 || idx === 10 ? "1.6" : "1.1"}
                strokeLinecap="round"
                transform={`rotate(${deg} ${cx} ${cy})`}
              />
            );
          })}

          {/* Recessed 270 deg track */}
          <circle
            cx={cx}
            cy={cy}
            r={r}
            fill="none"
            stroke="var(--knob-track)"
            strokeWidth="3.2"
            strokeLinecap="round"
            strokeDasharray={`${arcLen} ${circ}`}
            transform={`rotate(135 ${cx} ${cy})`}
          />

          {/* Illuminated value arc */}
          <circle
            cx={cx}
            cy={cy}
            r={r}
            fill="none"
            stroke={color}
            strokeWidth="3.2"
            strokeLinecap="round"
            strokeDasharray={`${arcLen} ${circ}`}
            strokeDashoffset={dashOffset}
            transform={`rotate(135 ${cx} ${cy})`}
          />

          {/* Outer machined rim */}
          <circle
            cx={cx}
            cy={cy}
            r="20.5"
            fill="var(--knob-outer)"
            stroke="var(--knob-rim)"
            strokeWidth="1.2"
          />

          {/* Inner brushed metallic cap */}
          <circle
            cx={cx}
            cy={cy}
            r="16.5"
            fill="var(--knob-cap)"
            stroke="var(--knob-inner-rim)"
            strokeWidth="0.9"
          />

          {/* Precision pointer line */}
          <g transform={`rotate(${angle} ${cx} ${cy})`}>
            <line
              x1={cx}
              y1={cy - 14.5}
              x2={cx}
              y2={cy - 5.5}
              stroke={color}
              strokeWidth="2.4"
              strokeLinecap="round"
            />
          </g>
        </svg>
      </div>
      <div className="knob-readout">{step < 1 ? clamped.toFixed(1) : clamped}</div>
      <div className="knob-name">{label}</div>
    </div>
  );
}
