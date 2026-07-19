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
} from "remotion";
import { z } from "zod";
import { loadFont } from "../load-font";
import { ChapterBar, Chapter } from "./ChapterBar";
import { KeyTakeawayLayer, KeyTakeaway } from "./KeyTakeaway";
import { NoCaptionFile } from "./NoCaptionFile";
import SubtitlePage from "./SubtitlePage";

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
// Money letter-build needs room: ~0.1s/glyph + hold.
const moneyHoldMs = (raw: string) => {
  // display lengths match Page.tsx moneySpec
  let glyphs = raw.length;
  if (raw === "1500") glyphs = "$1500".length;
  if (raw === "75") glyphs = "75M".length;
  // build (~90ms/glyph) + long hold so the finished number can be read
  return Math.max(glyphs * 90 + 900, 1700);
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

    const c = watchStaticFile(resolvedSubtitlesFile, () => {
      fetchSubtitles();
    });

    return () => {
      c.cancel();
    };
  }, [fetchSubtitles, src, resolvedSubtitlesFile]);

  const { pages } = useMemo(() => {
    const MONEY_RE = /^\d+(?:-\d+)?[%x×]?$/i;
    type Tok = { text: string; fromMs: number; toMs: number };
    type P = { text: string; startMs: number; tokens: Tok[] };
    const result: P[] = [];
    let cur: P | null = null;
    let curIsMoney = false;
    let prevEndedSentence = false;
    let segIdx = 0;
    for (const c of subtitles ?? []) {
      const clean = c.text.trim();
      const isMoney = MONEY_RE.test(clean);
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

  // Money plates own exclusive screen time (letter-build). Speech pages that
  // would start inside a money window are delayed until the plate finishes.
  const moneyWindows = useMemo(() => {
    return pages
      .filter((p) => /^\d+(?:-\d+)?[%x×]?$/i.test(p.text.trim()))
      .map((p) => {
        const start = p.startMs;
        const hold = moneyHoldMs(p.text.trim());
        return { start, end: start + hold };
      });
  }, [pages]);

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
      {pages.map((page, index) => {
        const nextPage = pages[index + 1] ?? null;
        const isMoney = /^\d+(?:-\d+)?[%x×]?$/i.test(page.text.trim());
        let startMs = page.startMs;

        if (!isMoney) {
          for (const w of moneyWindows) {
            if (startMs >= w.start && startMs < w.end) {
              startMs = w.end;
            }
          }
        }

        const subtitleStartFrame = (startMs / 1000) * fps;
        const minHoldMs = isMoney
          ? moneyHoldMs(page.text.trim())
          : SWITCH_CAPTIONS_EVERY_MS;
        let endMs = isMoney
          ? startMs + minHoldMs
          : Math.min(
              nextPage ? nextPage.startMs : startMs + minHoldMs,
              startMs + minHoldMs,
            );
        // Speech must not re-enter a later money window.
        if (!isMoney) {
          for (const w of moneyWindows) {
            if (endMs > w.start && startMs < w.start) {
              endMs = w.start;
            }
          }
        }

        const durationInFrames = Math.max(
          1,
          Math.floor(((endMs - startMs) / 1000) * fps),
        );
        if (!isMoney && startMs >= (nextPage?.startMs ?? Infinity)) {
          return null;
        }

        return (
          <Sequence
            key={index}
            from={subtitleStartFrame}
            durationInFrames={durationInFrames}
          >
            <SubtitlePage key={index} page={page} />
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
        />
      ) : null}
      {keyTakeaways.length > 0 ? (
        <KeyTakeawayLayer items={keyTakeaways} />
      ) : null}
      {getFileExists(subtitlesFile) ? null : <NoCaptionFile />}
    </AbsoluteFill>
  );
};
