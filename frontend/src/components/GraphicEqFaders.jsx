import React from "react";

/**
 * Studio 5-band vertical Graphic EQ fader bank (inspired by Mesa/Boogie Mark IIC+
 * & SteelSeries Sonar) for Pocket Master's EQ module (GT EQ 1 / GT EQ 2 / Bass EQ).
 */
export default function GraphicEqFaders({
  params = {},
  color = "#a855f7",
  disabled = false,
  onChange,
  onCommit,
}) {
  const entries = Object.entries(params);
  const bandEntries = entries.filter(([k]) => k.toLowerCase() !== "vol");
  const volEntry = entries.find(([k]) => k.toLowerCase() === "vol");

  return (
    <div className="eq-rack">
      <div className="eq-bands-bank">
        {bandEntries.map(([name, spec]) => {
          const min = spec.min ?? -50;
          const max = spec.max ?? 50;
          const val = Number(spec.value ?? 0);
          const pct = ((val - min) / (max - min)) * 100;
          const centerPct = ((0 - min) / (max - min)) * 100;
          const fillBottom = Math.min(pct, centerPct);
          const fillHeight = Math.abs(pct - centerPct);

          return (
            <div key={name} className="eq-fader-col">
              <div className="eq-fader-val" style={{ color: val === 0 ? "var(--muted)" : color }}>
                {val > 0 ? `+${val}` : val}
              </div>
              <div className="eq-track-wrap">
                <div className="eq-zero-line" style={{ bottom: `${centerPct}%` }} />
                <div className="eq-rail">
                  <div
                    className="eq-fill"
                    style={{
                      bottom: `${fillBottom}%`,
                      height: `${fillHeight}%`,
                      background: color,
                    }}
                  />
                </div>
                <input
                  type="range"
                  className="eq-vertical-input"
                  min={min}
                  max={max}
                  step={spec.step || 1}
                  value={val}
                  disabled={disabled}
                  onChange={(e) => onChange?.(name, Number(e.target.value))}
                  onMouseUp={(e) => onCommit?.(name, Number(e.target.value))}
                  onTouchEnd={(e) => onCommit?.(name, Number(e.target.value))}
                />
              </div>
              <div className="eq-band-lbl">{name}</div>
            </div>
          );
        })}
      </div>

      {volEntry && (
        <div className="eq-vol-col">
          <div className="eq-fader-val">{volEntry[1].value}</div>
          <div className="eq-track-wrap">
            <div className="eq-rail">
              <div
                className="eq-fill"
                style={{
                  bottom: "0%",
                  height: `${(Number(volEntry[1].value ?? 50) / (volEntry[1].max || 100)) * 100}%`,
                  background: "var(--accent)",
                }}
              />
            </div>
            <input
              type="range"
              className="eq-vertical-input"
              min={volEntry[1].min ?? 0}
              max={volEntry[1].max ?? 100}
              step={volEntry[1].step || 1}
              value={Number(volEntry[1].value ?? 50)}
              disabled={disabled}
              onChange={(e) => onChange?.(volEntry[0], Number(e.target.value))}
              onMouseUp={(e) => onCommit?.(volEntry[0], Number(e.target.value))}
              onTouchEnd={(e) => onCommit?.(volEntry[0], Number(e.target.value))}
            />
          </div>
          <div className="eq-band-lbl">LEVEL</div>
        </div>
      )}
    </div>
  );
}
