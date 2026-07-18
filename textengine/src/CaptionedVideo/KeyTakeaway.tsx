import React from "react";
import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { Anton, Montserrat } from "../load-font";

const SOFT_GOLD = "#E8C84A";

export type KeyTakeaway = {
  /** Cut-clock range (seconds) where the pinned line is visible */
  start: number;
  end: number;
  text: string;
};

/**
 * Pinned key-takeaway line for longform retention (LONGFORM-FORMAT §3).
 * Sits mid-upper frame so it does not collide with D-Stack captions.
 */
export const KeyTakeawayLayer: React.FC<{ items: KeyTakeaway[] }> = ({
  items,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;

  const active = items.find((it) => t >= it.start && t < it.end);
  if (!active) return null;

  const local = t - active.start;
  const hold = active.end - active.start;
  const fadeIn = interpolate(local, [0, 0.35], [0, 1], {
    extrapolateRight: "clamp",
  });
  const fadeOut = interpolate(local, [hold - 0.4, hold], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const opacity = Math.min(fadeIn, fadeOut);
  const y = interpolate(local, [0, 0.35], [12, 0], {
    extrapolateRight: "clamp",
  });

  // Prefer Anton for short punch lines; Montserrat for longer sentences.
  const short = active.text.length <= 22;
  const font = short ? Anton : Montserrat;
  const size = short ? 44 : 32;

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          top: 280,
          left: 80,
          right: 80,
          display: "flex",
          justifyContent: "center",
          opacity,
          transform: `translateY(${y}px)`,
        }}
      >
        <div
          style={{
            maxWidth: 920,
            padding: "14px 28px",
            borderRadius: 10,
            background:
              "linear-gradient(180deg, rgba(0,0,0,0.55) 0%, rgba(0,0,0,0.42) 100%)",
            border: `1px solid rgba(232,200,74,0.35)`,
            boxShadow: "0 4px 24px rgba(0,0,0,0.45)",
          }}
        >
          <div
            style={{
              fontFamily: font,
              fontSize: size,
              fontWeight: 800,
              letterSpacing: short ? 1.2 : 0.4,
              color: SOFT_GOLD,
              textAlign: "center",
              lineHeight: 1.15,
              textShadow:
                "0 1px 0 rgba(0,0,0,0.95), 0 2px 10px rgba(0,0,0,0.8)",
            }}
          >
            {active.text}
          </div>
        </div>
      </div>
    </AbsoluteFill>
  );
};
