import React, { useMemo } from "react";
import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { Montserrat } from "../load-font";

const DEFAULT_ACCENT = "#E8C84A";

export type Chapter = {
  /** Cut-clock start in seconds */
  start: number;
  /** Short label shown above the tick (uz latin, ≤12 chars) */
  label: string;
};

/**
 * Thin chapter/progress bar for longform retention (LONGFORM-FORMAT §3).
 * Non-critical chrome: sits at top, does not steal focus from face/captions.
 */
export const ChapterBar: React.FC<{
  chapters: Chapter[];
  totalSeconds: number;
  /** Style-profile accent (ENGINE-FIXME §5); default O·TIZIM soft gold */
  accent?: string;
}> = ({ chapters, totalSeconds, accent = DEFAULT_ACCENT }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const progress = totalSeconds > 0 ? Math.min(1, Math.max(0, t / totalSeconds)) : 0;

  const sorted = useMemo(
    () => [...chapters].sort((a, b) => a.start - b.start),
    [chapters],
  );

  // Active chapter = last whose start <= t
  let active = 0;
  for (let i = 0; i < sorted.length; i++) {
    if (t >= sorted[i].start) active = i;
  }

  const barW = 1080 - 144 * 2; // same horizontal safe as captions
  const left = 144;

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {/* Track */}
      <div
        style={{
          position: "absolute",
          top: 72,
          left,
          width: barW,
          height: 3,
          backgroundColor: "rgba(255,255,255,0.18)",
          borderRadius: 2,
        }}
      />
      {/* Progress fill */}
      <div
        style={{
          position: "absolute",
          top: 72,
          left,
          width: barW * progress,
          height: 3,
          backgroundColor: accent,
          borderRadius: 2,
          boxShadow: `0 0 8px ${accent}73`,
        }}
      />
      {/* Ticks always; only ACTIVE label (avoids overlap when chapters are dense) */}
      {sorted.map((ch, i) => {
        const x = left + (ch.start / Math.max(totalSeconds, 0.01)) * barW;
        const isActive = i === active;
        const isPast = i < active;
        return (
          <div
            key={`tick-${ch.start}-${ch.label}`}
            style={{
              position: "absolute",
              top: 68,
              left: x - 3,
              width: 6,
              height: 11,
              borderRadius: 2,
              backgroundColor:
                isActive || isPast ? accent : "rgba(255,255,255,0.35)",
            }}
          />
        );
      })}
      {sorted[active] ? (
        <div
          style={{
            position: "absolute",
            top: 84,
            left: 0,
            right: 0,
            textAlign: "center",
            fontFamily: Montserrat,
            fontSize: 18,
            fontWeight: 800,
            letterSpacing: 1.0,
            color: accent,
            opacity: interpolate(1, [0, 1], [0, 1]),
            textShadow:
              "0 1px 0 rgba(0,0,0,0.95), 0 2px 8px rgba(0,0,0,0.75)",
          }}
        >
          {sorted[active].label}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
