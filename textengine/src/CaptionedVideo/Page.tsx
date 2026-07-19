import { makeTransform, scale, translateY } from "@remotion/animation-utils";
import { TikTokPage } from "@remotion/captions";
import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { Anton, Montserrat, MontserratBlack } from "../load-font";

const SOFT_GOLD = "#E8C84A";
const MONEY_GREEN = "#50FF50";
const WHITE = "#FFFFFF";

/** Strong readable shadow — unified edge on every role (owner law). */
const READABLE_SHADOW =
  "0 1px 0 rgba(0,0,0,0.95), " +
  "0 2px 3px rgba(0,0,0,0.9), " +
  "0 4px 12px rgba(0,0,0,0.75), " +
  "0 0 20px rgba(0,0,0,0.5)";

// IG safe: bottom 350, right 144 (button column), left 56, top 220.
// Symmetric horizontal padding = the button-column width so the caption block's
// visual centre sits at TRUE frame centre (x=540), not shifted left. With
// asymmetric padding (was 64/160) the centre landed at x=492 -> captions read
// off-centre (owner note 2026-07-17, seen on "UNI ORQA"). Right edge now lands
// at 1080-144=936 = the button-column boundary: centred AND safe at once.
const PAD_L = 144;
const PAD_R = 144;
const PAD_B = 320;
const MAX_TEXT_W = 1080 - PAD_L - PAD_R; // 792

// D-STACK (owner pick 2026-07-17): speech = quiet lead line (Montserrat) +
// big Anton punch on the payload word. Lines ending in a function word stay
// calm (no punch) so the big hit lands only on meaning — rhythm, not monotony.
const FUNCTION_WORDS = new Set(
  [
    "u", "va", "biz", "bir", "bu", "ham", "uchun", "yoki", "men", "sen",
    "ular", "shu", "esa", "ya'ni", "lekin", "ammo", "yana", "juda",
    "narsani", "narsa", "qilib",
  ].map((w) => w.toLowerCase()),
);

const cleanWord = (w: string) => w.replace(/[.,!?:;«»"'…]+$/g, "");
const isFunction = (w: string) => FUNCTION_WORDS.has(cleanWord(w).toLowerCase());

function moneySpec(raw: string): { text: string; color: string; unit?: string } {
  const n = raw.trim();
  if (n === "1500") return { text: "$1500", color: MONEY_GREEN, unit: "/ oy" };
  if (n === "75") return { text: "75M", color: SOFT_GOLD, unit: "/ oy" };
  // Honest ranges (Oson Ish 6-7 / 9-10 mln) — never collapse to one number
  if (n === "6-7") return { text: "6–7M", color: SOFT_GOLD, unit: "/ oy" };
  if (n === "9-10") return { text: "9–10M", color: SOFT_GOLD, unit: "/ oy" };
  const mx = n.match(/^(\d+)[x×]$/i); // "2x" -> "2×" escalation plate
  if (mx) return { text: mx[1] + "×", color: SOFT_GOLD };
  return { text: n, color: SOFT_GOLD };
}

const FRAMES_PER_GLYPH = 3;
const POP_SCALE = 1.22;

const MoneyLetterBuild: React.FC<{ raw: string }> = ({ raw }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const spec = moneySpec(raw);
  const chars = useMemo(() => Array.from(spec.text), [spec.text]);

  const buildDoneFrame = chars.length * FRAMES_PER_GLYPH;
  const visible = Math.min(chars.length, Math.floor(frame / FRAMES_PER_GLYPH) + 1);
  const fullyBuilt = frame >= buildDoneFrame;
  const slotFrame = frame % FRAMES_PER_GLYPH;
  const popLast = !fullyBuilt && slotFrame < 2 && visible <= chars.length && visible > 0;
  const enter = interpolate(frame, [0, 4], [0.94, 1], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill
      style={{ justifyContent: "center", alignItems: "center", top: 0, bottom: 200 }}
    >
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 65% 50% at 50% 48%, rgba(0,0,0,0.55) 0%, rgba(0,0,0,0.2) 60%, transparent 100%)",
        }}
      />
      <Sequence from={0} durationInFrames={Math.round(0.45 * fps)}>
        <Audio src={staticFile("sfx/whoosh.mp3")} volume={0.26} />
      </Sequence>
      {chars.map((_, i) => (
        <Sequence key={`clk-${i}`} from={i * FRAMES_PER_GLYPH} durationInFrames={3}>
          <Audio src={staticFile("sfx/click.mp3")} volume={0.38} />
        </Sequence>
      ))}
      <Sequence
        from={0}
        durationInFrames={Math.min(Math.round(0.9 * fps), chars.length * FRAMES_PER_GLYPH + 4)}
      >
        <Audio src={staticFile("sfx/typing.mp3")} volume={0.16} />
      </Sequence>

      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 16,
          transform: `scale(${enter})`,
          zIndex: 2,
          maxWidth: MAX_TEXT_W,
          padding: "0 24px",
        }}
      >
        <div
          style={{
            display: "flex",
            flexDirection: "row",
            alignItems: "center",
            justifyContent: "center",
            flexWrap: "nowrap",
            fontFamily: MontserratBlack,
            fontWeight: 900,
            fontSize: chars.length > 8 ? 96 : 148,
            color: spec.color,
            textShadow: READABLE_SHADOW,
            letterSpacing: chars.length > 8 ? 1 : 3,
            lineHeight: 1,
          }}
        >
          {chars.map((ch, i) => {
            if (i >= visible) {
              return (
                <span
                  key={i}
                  style={{
                    opacity: 0.12,
                    color: "#777",
                    display: "inline-block",
                    minWidth: ch === " " ? "0.28em" : undefined,
                  }}
                >
                  {ch === " " ? " " : ch}
                </span>
              );
            }
            const isLast = i === visible - 1;
            const sc = fullyBuilt || !popLast || !isLast ? 1 : POP_SCALE;
            return (
              <span
                key={i}
                style={{
                  display: "inline-block",
                  transform: `scale(${sc})`,
                  transformOrigin: "center bottom",
                  minWidth: ch === " " ? "0.28em" : undefined,
                }}
              >
                {ch === " " ? " " : ch}
              </span>
            );
          })}
        </div>
        {spec.unit ? (
          <div
            style={{
              fontFamily: Montserrat,
              fontSize: 42,
              fontWeight: 800,
              color: spec.color,
              letterSpacing: 4,
              textShadow: READABLE_SHADOW,
              opacity: fullyBuilt || visible >= chars.length ? 1 : 0.35,
            }}
          >
            {spec.unit}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

type Tok = { text: string; fromMs: number; toMs: number };

/** Split page tokens into a quiet lead line + big Anton punch (payload).
 *  Punch = trailing run of content words (skip function-word endings). */
function splitStack(tokens: Tok[]): { lead: Tok[]; punch: Tok[] } {
  const words = tokens.filter((t) => t.text.trim());
  if (words.length === 0) return { lead: [], punch: [] };
  if (words.length === 1) return { lead: [], punch: words };

  // last content word is the punch anchor; if it's a function word -> no punch
  const lastRaw = words[words.length - 1].text.trim();
  if (isFunction(lastRaw)) return { lead: words, punch: [] };

  // punch = last word, extend left by ONE if it's a short verb pair
  // (e.g. "javob | beradi") and the second-last is also content
  let punchStart = words.length - 1;
  const secondRaw = words[words.length - 2]?.text.trim() ?? "";
  const lastLen = cleanWord(lastRaw).length;
  if (
    lastLen <= 7 &&
    secondRaw &&
    !isFunction(secondRaw) &&
    cleanWord(secondRaw).length <= 8 &&
    words.length >= 3
  ) {
    punchStart = words.length - 2;
  }
  return { lead: words.slice(0, punchStart), punch: words.slice(punchStart) };
}

const punchFontSize = (text: string): number => {
  const len = text.length;
  if (len > 16) return 60;
  if (len > 12) return 74;
  if (len > 8) return 88;
  return 100;
};

export const Page: React.FC<{
  readonly enterProgress: number;
  readonly page: TikTokPage;
}> = ({ enterProgress, page }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const timeInMs = (frame / fps) * 1000;

  const raw = page.text.trim();
  if (/^\d+(?:-\d+)?[%x×]?$/i.test(raw)) {
    return <MoneyLetterBuild raw={raw} />;
  }

  const tokens = page.tokens as unknown as Tok[];
  const { lead, punch } = splitStack(tokens);

  const appeared = (t: Tok) => t.fromMs - page.startMs <= timeInMs;
  const active = (t: Tok) =>
    t.fromMs - page.startMs <= timeInMs && t.toMs - page.startMs > timeInMs;

  const enter = makeTransform([
    scale(interpolate(enterProgress, [0, 1], [0.97, 1])),
    translateY(interpolate(enterProgress, [0, 1], [12, 0])),
  ]);

  const punchText = punch.map((t) => t.text.trim()).join(" ");
  const punchLive = punch.some(appeared);
  const punchActive = punch.some(active);

  return (
    <AbsoluteFill
      style={{
        justifyContent: "flex-end",
        alignItems: "center",
        paddingBottom: PAD_B,
        paddingLeft: PAD_L,
        paddingRight: PAD_R,
      }}
    >
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 6,
          maxWidth: MAX_TEXT_W,
          transform: enter,
        }}
      >
        {lead.length > 0 ? (
          <div
            style={{
              display: "flex",
              flexDirection: "row",
              flexWrap: "wrap",
              justifyContent: "center",
              alignItems: "baseline",
              columnGap: 14,
              rowGap: 4,
              maxWidth: MAX_TEXT_W,
            }}
          >
            {lead.map((t, i) => {
              const on = appeared(t);
              const act = active(t);
              return (
                <span
                  key={`l-${i}`}
                  style={{
                    fontFamily: Montserrat,
                    fontWeight: 800,
                    fontSize: 46,
                    color: act ? SOFT_GOLD : WHITE,
                    opacity: on ? 1 : 0.28,
                    textShadow: READABLE_SHADOW,
                    lineHeight: 1.1,
                    transition: "none",
                  }}
                >
                  {t.text.trim()}
                </span>
              );
            })}
          </div>
        ) : null}

        {punch.length > 0 ? (
          <div
            style={{
              fontFamily: Anton,
              fontWeight: 400,
              fontSize: punchFontSize(punchText),
              letterSpacing: 1.5,
              color: SOFT_GOLD,
              opacity: punchLive ? 1 : 0.22,
              transform: `scale(${punchActive ? 1.0 : 0.99})`,
              textTransform: "uppercase",
              textShadow: READABLE_SHADOW,
              lineHeight: 1.02,
              textAlign: "center",
              maxWidth: MAX_TEXT_W,
            }}
          >
            {punchText}
          </div>
        ) : null}

        {/* Pure-quiet page (function-word ending): render lead words centered,
            already handled above; nothing extra. */}
      </div>
    </AbsoluteFill>
  );
};
