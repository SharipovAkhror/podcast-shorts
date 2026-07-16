import { makeTransform, scale, translateY } from "@remotion/animation-utils";
import { TikTokPage } from "@remotion/captions";
import { fitText } from "@remotion/layout-utils";
import React from "react";
import {
  AbsoluteFill,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { BebasNeue, Anton, Montserrat, Caveat } from "../load-font";

const container: React.CSSProperties = {
  justifyContent: "center",
  alignItems: "center",
  top: undefined,
  bottom: 350,
  height: 150,
};

const DESIRED_FONT_SIZE = 120;
const HIGHLIGHT_COLOR = "#E8C84A"; // soft gold

export const Page: React.FC<{
  readonly enterProgress: number;
  readonly page: TikTokPage;
}> = ({ enterProgress, page }) => {
  const frame = useCurrentFrame();
  const { width, fps } = useVideoConfig();
  const timeInMs = (frame / fps) * 1000;

  // Money plate: a page that is a pure number (50, 100, 2) becomes a huge
  // Anton figure in soft gold, vertically centered (project law).
  const isMoney = /^\d+$/.test(page.text.trim());

  // Decide font based on text content (heuristics for demo)
  // "ENG KATTA YOLG'ON" -> Bebas
  // Numbers "50", "100", "2" -> Anton
  // Normal text -> Montserrat
  let fontFamily = Montserrat;
  const lowerText = page.text.toLowerCase();
  if (lowerText.includes("yolg'on") || lowerText.includes("yolgon") || lowerText.includes("muammo") || lowerText.includes("katta")) {
    fontFamily = BebasNeue;
  }
  if (/\d/.test(lowerText) || lowerText.includes("barobar")) {
    fontFamily = Anton;
  }

  const fittedText = fitText({
    fontFamily,
    text: page.text,
    withinWidth: width * 0.9,
    textTransform: "uppercase",
  });

  const fontSize = Math.min(
    isMoney ? 420 : DESIRED_FONT_SIZE,
    fittedText.fontSize,
  );

  const moneyContainer: React.CSSProperties = {
    justifyContent: "center",
    alignItems: "center",
    top: 0,
    bottom: 250,
    height: undefined,
  };

  return (
    <AbsoluteFill style={isMoney ? moneyContainer : container}>
      <div
        style={{
          fontSize,
          color: isMoney ? HIGHLIGHT_COLOR : "white",
          WebkitTextStroke: "10px rgba(0,0,0,0.4)",
          textShadow: "0px 10px 20px rgba(0,0,0,0.8)",
          paintOrder: "stroke",
          transform: makeTransform([
            scale(interpolate(enterProgress, [0, 1], [0.8, 1])),
            translateY(interpolate(enterProgress, [0, 1], [50, 0])),
          ]),
          fontFamily,
          textTransform: "uppercase",
          fontWeight: fontFamily === Montserrat ? 800 : "normal",
        }}
      >
        <span
          style={{
            transform: makeTransform([
              scale(interpolate(enterProgress, [0, 1], [0.8, 1])),
              translateY(interpolate(enterProgress, [0, 1], [50, 0])),
            ]),
          }}
        >
          {page.tokens.map((t) => {
            const startRelativeToSequence = t.fromMs - page.startMs;
            const endRelativeToSequence = t.toMs - page.startMs;

            const active =
              startRelativeToSequence <= timeInMs &&
              endRelativeToSequence > timeInMs;

            // Optional: apply Caveat if a token is very emotional, here we just use highlight color
            // inline-block leading whitespace collapses in Chrome, so words ran
            // together ("YA'NIERPCHILAR"). Use an explicit word gap instead.
            // No per-word scale: it grew from centre into the neighbour and broke
            // the gap. Colour alone marks the active word; the page enter handles
            // motion. Keeps the "quiet premium" look.
            return (
              <span
                key={t.fromMs}
                style={{
                  display: "inline-block",
                  marginRight: "0.3em",
                  color: active ? HIGHLIGHT_COLOR : "white",
                }}
              >
                {t.text.trim()}
              </span>
            );
          })}
        </span>
      </div>
    </AbsoluteFill>
  );
};
