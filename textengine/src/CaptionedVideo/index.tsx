import { Caption, TikTokPage } from "@remotion/captions";
import { getVideoMetadata } from "@remotion/media-utils";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AbsoluteFill,
  CalculateMetadataFunction,
  cancelRender,
  getStaticFiles,
  Sequence,
  staticFile,
  useDelayRender,
  useVideoConfig,
  watchStaticFile,
  isStudio,
} from "remotion";
import { z } from "zod";
import { loadFont } from "../load-font";
import { ChapterBar, Chapter } from "./ChapterBar";
import { KeyTakeawayLayer, KeyTakeaway } from "./KeyTakeaway";
import { NoCaptionFile } from "./NoCaptionFile";
import SubtitlePage from "./SubtitlePage";
import {
  DEFAULT_STYLE,
  moneyDisplayGlyphs,
  mergeStyle,
  StyleProfile,
} from "./styleProfile";

export type SubtitleProp = {
  startInSeconds: number;
  text: string;
};

export const captionedVideoSchema = z.object({
  src: z.string(),
  subtitlesFile: z.string().optional(),
});

export const calculateCaptionedVideoMetadata: CalculateMetadataFunction<
  z.infer<typeof captionedVideoSchema>
> = async ({ props }) => {
  const fps = 30;
  const metadata = await getVideoMetadata(props.src);

  return {
    fps,
    durationInFrames: Math.floor(metadata.durationInSeconds * fps),
  };
};

const getFileExists = (file: string | undefined) => {
  if (!file) return false;
  const files = getStaticFiles();
  const fileExists = files.find((f) => {
    return f.name === file || f.src === file || f.src === "/" + file;
  });
  return Boolean(fileExists);
};

// D-Stack (owner 2026-07-17): short pages so lead+punch split reads clean.
const SWITCH_CAPTIONS_EVERY_MS = 1600;
const MAX_WORDS_PER_PAGE = 4;
// Speech may wait for a money plate, but never more than this (ENGINE-FIXME §3).
const MAX_SPEECH_PUSH_MS = 400;
// Absolute ceiling on plate hold so cascade cannot eat the rest of the cut.
const MAX_MONEY_HOLD_MS = 2200;
const MONEY_RE = /^\d+(?:-\d+)?[%x×]?$/i;

// Money letter-build needs room: ~0.1s/glyph + hold (glyphs from style.money.map).
const moneyHoldMs = (raw: string, style: StyleProfile) => {
  const glyphs = moneyDisplayGlyphs(raw, style);
  return Math.min(Math.max(glyphs * 90 + 900, 1700), MAX_MONEY_HOLD_MS);
};

const isMoneyText = (text: string) => MONEY_RE.test(text.trim());

/** Min readable plate time (letter-build + short settle) — used when we shorten hold. */
const moneyMinReadableMs = (raw: string, style: StyleProfile) => {
  const glyphs = moneyDisplayGlyphs(raw, style);
  return Math.max(glyphs * 90 + 500, 1100);
};

export const CaptionedVideo: React.FC<{
  src: string;
  subtitlesFile?: string;
}> = ({ src, subtitlesFile }) => {
  const [subtitles, setSubtitles] = useState<Caption[]>([]);
  // cut-clock start (ms) of every spliced podcast segment -> forces a page
  // break there, so two unrelated topics never share one D-Stack page.
  const [segmentStartsMs, setSegmentStartsMs] = useState<number[]>([]);
  // Longform overlays (optional; short teasers leave these empty).
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [keyTakeaways, setKeyTakeaways] = useState<KeyTakeaway[]>([]);
  const [totalSeconds, setTotalSeconds] = useState(0);
  // Podcast style (ENGINE-FIXME §5); default O·TIZIM when words.json has no style.
  const [style, setStyle] = useState<StyleProfile>(DEFAULT_STYLE);
  const { delayRender, continueRender } = useDelayRender();
  const [handle] = useState(() => delayRender());
  const { fps, durationInFrames } = useVideoConfig();

  const resolvedSubtitlesFile =
    subtitlesFile ||
    src
      .replace(/.mp4$/, ".json")
      .replace(/.mkv$/, ".json")
      .replace(/.mov$/, ".json")
      .replace(/.webm$/, ".json");

  const subtitlesUrl =
    resolvedSubtitlesFile.startsWith("http") ||
    resolvedSubtitlesFile.startsWith("/")
      ? resolvedSubtitlesFile
      : staticFile(resolvedSubtitlesFile);

  const fetchSubtitles = useCallback(async () => {
    try {
      await loadFont();
      const res = await fetch(subtitlesUrl);
      if (!res.ok) {
        throw new Error(
          `Subtitles fetch failed: ${res.status} ${subtitlesUrl}`,
        );
      }
      const data = await res.json();
      let captions: Caption[] = [];
      if (Array.isArray(data)) {
        captions = data;
      } else if (data && Array.isArray(data.words)) {
        captions = data.words.map((w: any) => ({
          text: " " + w.word,
          startMs: Math.round(w.start * 1000),
          endMs: Math.round(w.end * 1000),
          timestampMs: Math.round(((w.start + w.end) / 2) * 1000),
          confidence: 1,
        }));
      }
      if (captions.length === 0) {
        throw new Error(
          `Subtitles parsed to 0 captions (unknown format?): ${subtitlesUrl}`,
        );
      }
      setSubtitles(captions);
      setSegmentStartsMs(
        Array.isArray(data?.segment_starts_ms) ? data.segment_starts_ms : [],
      );
      setChapters(Array.isArray(data?.chapters) ? data.chapters : []);
      setKeyTakeaways(
        Array.isArray(data?.key_takeaways) ? data.key_takeaways : [],
      );
      setStyle(mergeStyle(data?.style));
      if (typeof data?.total_seconds === "number" && data.total_seconds > 0) {
        setTotalSeconds(data.total_seconds);
      } else if (captions.length > 0) {
        setTotalSeconds(captions[captions.length - 1].endMs / 1000);
      }
      continueRender(handle);
    } catch (e) {
      cancelRender(e);
    }
  }, [continueRender, handle, subtitlesUrl]);

  useEffect(() => {
    fetchSubtitles();

    if (isStudio) {
      const c = watchStaticFile(resolvedSubtitlesFile, () => {
        fetchSubtitles();
      });

      return () => {
        c.cancel();
      };
    }

    return () => {};
  }, [fetchSubtitles, src, resolvedSubtitlesFile]);

  const { pages } = useMemo(() => {
    type Tok = { text: string; fromMs: number; toMs: number };
    type P = { text: string; startMs: number; tokens: Tok[] };
    const result: P[] = [];
    let cur: P | null = null;
    let curIsMoney = false;
    let prevEndedSentence = false;
    let segIdx = 0;
    for (const c of subtitles ?? []) {
      const clean = c.text.trim();
      const isMoney = isMoneyText(clean);
      // Dense pages (3–5 words). Split on money / sentence / max words / age.
      const pageAge = cur ? c.startMs - cur.startMs : 0;
      const tooManyWords = cur ? cur.tokens.length >= MAX_WORDS_PER_PAGE : false;
      // Two spliced podcast segments can meet mid-page with no sentence-ending
      // punctuation right at the splice -> unrelated topics glue onto one
      // page. Force a break at every segment boundary.
      let crossedSegment = false;
      while (segIdx < segmentStartsMs.length && c.startMs >= segmentStartsMs[segIdx]) {
        segIdx++;
        crossedSegment = true;
      }
      const needNew =
        !cur ||
        isMoney ||
        curIsMoney ||
        prevEndedSentence ||
        tooManyWords ||
        crossedSegment ||
        pageAge > SWITCH_CAPTIONS_EVERY_MS;
      prevEndedSentence = /[.:!?]$/.test(clean);
      if (needNew) {
        cur = { text: "", startMs: c.startMs, tokens: [] };
        curIsMoney = isMoney;
        result.push(cur);
      }
      const text = cur!.tokens.length === 0 ? clean : " " + clean;
      cur!.tokens.push({ text, fromMs: c.startMs, toMs: c.endMs });
      cur!.text += text;
    }
    return { pages: result as unknown as TikTokPage[] };
  }, [subtitles, segmentStartsMs]);

  // Schedule display windows: cascade money plates (ENGINE-FIXME §4) and cap
  // how far speech may lag behind a plate (ENGINE-FIXME §3).
  // Previous bug: only speech was pushed; two nearby plates both AbsoluteFill
  // at natural times → glyphs stacked. Now each plate waits for the previous
  // plate's end; hold shortens when dense speech follows.
  const scheduled = useMemo(() => {
    type Sched = {
      page: (typeof pages)[number];
      index: number;
      startMs: number;
      endMs: number;
      isMoney: boolean;
    };
    const out: Sched[] = [];
    let moneyUntil = 0; // exclusive end of last scheduled money plate
    const moneyWins: { start: number; end: number }[] = [];

    for (let index = 0; index < pages.length; index++) {
      const page = pages[index];
      const nextPage = pages[index + 1] ?? null;
      const isMoney = isMoneyText(page.text);
      let startMs = page.startMs;

      if (isMoney) {
        // Cascade: plate that would open inside another plate waits for it.
        if (startMs < moneyUntil) {
          startMs = moneyUntil;
        }
        const raw = page.text.trim();
        let hold = moneyHoldMs(raw, style);
        // Stack of plates (50→100): keep each hold short so the chain does not
        // eat the whole cut; full hold only on the last plate before speech.
        if (nextPage && isMoneyText(nextPage.text)) {
          hold = moneyMinReadableMs(raw, style);
        } else {
          // Cap hold so the next speech page is not delayed more than MAX_SPEECH_PUSH_MS.
          let nextSpeechNatural: number | null = null;
          for (let j = index + 1; j < pages.length; j++) {
            if (!isMoneyText(pages[j].text)) {
              nextSpeechNatural = pages[j].startMs;
              break;
            }
          }
          if (nextSpeechNatural != null) {
            const maxHold =
              nextSpeechNatural - startMs + MAX_SPEECH_PUSH_MS;
            if (maxHold > 0) {
              hold = Math.min(
                hold,
                Math.max(moneyMinReadableMs(raw, style), maxHold),
              );
            }
          }
        }
        const endMs = startMs + hold;
        moneyUntil = endMs;
        moneyWins.push({ start: startMs, end: endMs });
        out.push({ page, index, startMs, endMs, isMoney: true });
        continue;
      }

      // Speech: delay only while a plate owns the screen, and never by more
      // than MAX_SPEECH_PUSH_MS (prevents systematic lag after every plate).
      if (startMs < moneyUntil) {
        startMs = Math.min(moneyUntil, page.startMs + MAX_SPEECH_PUSH_MS);
      }

      const minHoldMs = SWITCH_CAPTIONS_EVERY_MS;
      let endMs = Math.min(
        nextPage ? nextPage.startMs : startMs + minHoldMs,
        startMs + minHoldMs,
      );
      // Do not spill speech into a later scheduled money window.
      for (const w of moneyWins) {
        if (endMs > w.start && startMs < w.start) {
          endMs = w.start;
        }
      }
      // Also clip against natural start of the next money page (not yet
      // scheduled past this index — money is only scheduled when we reach it,
      // so look ahead on natural timeline).
      for (let j = index + 1; j < pages.length; j++) {
        if (isMoneyText(pages[j].text)) {
          const naturalMoneyStart = pages[j].startMs;
          if (endMs > naturalMoneyStart && startMs < naturalMoneyStart) {
            endMs = naturalMoneyStart;
          }
          break;
        }
      }

      if (endMs <= startMs) {
        continue;
      }
      // Drop speech that was fully pushed past the next page's natural start
      // (nothing useful left to show on this slot).
      if (nextPage && startMs >= nextPage.startMs) {
        continue;
      }

      out.push({ page, index, startMs, endMs, isMoney: false });
    }

    // Second pass: money plates scheduled later must still not overlap any
    // earlier plate (already enforced by moneyUntil). Speech that starts
    // after a later cascaded plate was placed can still collide if we only
    // looked at moneyWins at speech time — re-clip speech ends vs final wins.
    for (const s of out) {
      if (s.isMoney) continue;
      for (const w of moneyWins) {
        if (s.endMs > w.start && s.startMs < w.start) {
          s.endMs = w.start;
        }
        // If speech still sits inside a plate after cap-push, shorten end to
        // plate end so two AbsoluteFills do not both claim the same frames
        // for the whole hold (speech may peek in the last ≤400ms of a plate).
        if (s.startMs >= w.start && s.startMs < w.end && s.endMs > w.end) {
          // leave as-is: speech started in tail of plate by design (cap)
        }
      }
    }

    return out.filter((s) => s.endMs > s.startMs);
  }, [pages, style]);

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      {/*
        CONSTANT bottom feather — always on for full video duration.
        Does NOT toggle with captions (owner: flashing dim hurts eyes).
      */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(to top, " +
            "rgba(0,0,0,0.58) 0%, " +
            "rgba(0,0,0,0.32) 16%, " +
            "rgba(0,0,0,0.12) 32%, " +
            "rgba(0,0,0,0) 48%)",
          pointerEvents: "none",
        }}
      />
      {scheduled.map((s) => {
        const subtitleStartFrame = (s.startMs / 1000) * fps;
        const durationInFrames = Math.max(
          1,
          Math.floor(((s.endMs - s.startMs) / 1000) * fps),
        );

        return (
          <Sequence
            key={s.index}
            from={subtitleStartFrame}
            durationInFrames={durationInFrames}
          >
            <SubtitlePage key={s.index} page={s.page} style={style} />
          </Sequence>
        );
      })}
      {/* Longform retention overlays — only when config provided them */}
      {chapters.length > 0 ? (
        <ChapterBar
          chapters={chapters}
          totalSeconds={
            totalSeconds > 0 ? totalSeconds : durationInFrames / fps
          }
          accent={style.palette.accent}
        />
      ) : null}
      {keyTakeaways.length > 0 ? (
        <KeyTakeawayLayer
          items={keyTakeaways}
          accent={style.palette.accent}
          fonts={style.fonts}
          glyphFallback={style.glyph_fallback}
        />
      ) : null}
      {getFileExists(subtitlesFile) ? null : <NoCaptionFile />}
    </AbsoluteFill>
  );
};
