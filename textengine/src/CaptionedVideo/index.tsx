import { Caption, TikTokPage } from "@remotion/captions";
import { getVideoMetadata } from "@remotion/media-utils";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AbsoluteFill,
  CalculateMetadataFunction,
  cancelRender,
  getStaticFiles,
  OffthreadVideo,
  Sequence,
  staticFile,
  useDelayRender,
  useVideoConfig,
  watchStaticFile,
} from "remotion";
import { z } from "zod";
import { loadFont } from "../load-font";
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
    return f.name === file || f.src === file || f.src === '/' + file;
  });
  return Boolean(fileExists);
};

// How many captions should be displayed at a time?
// Try out:
// - 1500 to display a lot of words at a time
// - 200 to only display 1 word at a time
const SWITCH_CAPTIONS_EVERY_MS = 1200;

export const CaptionedVideo: React.FC<{
  src: string;
  subtitlesFile?: string;
}> = ({ src, subtitlesFile }) => {
  const [subtitles, setSubtitles] = useState<Caption[]>([]);
  const { delayRender, continueRender } = useDelayRender();
  const [handle] = useState(() => delayRender());
  const { fps } = useVideoConfig();

  const resolvedSubtitlesFile = subtitlesFile || src
    .replace(/.mp4$/, ".json")
    .replace(/.mkv$/, ".json")
    .replace(/.mov$/, ".json")
    .replace(/.webm$/, ".json");

  // Bare filenames must go through staticFile(): during render the public dir
  // is served under /static-<hash>/, so a relative fetch 404s.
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
        // Leading space + timestampMs are required for
        // createTikTokStyleCaptions to split tokens into pages.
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
    // Custom paginator instead of createTikTokStyleCaptions:
    // money words (pure digits: 50, 100, 2) must live on their OWN page so
    // Page.tsx can blow them up into a huge Anton plate (project law).
    const MONEY_RE = /^\d+$/;
    type Tok = { text: string; fromMs: number; toMs: number };
    type P = { text: string; startMs: number; tokens: Tok[] };
    const result: P[] = [];
    let cur: P | null = null;
    let curIsMoney = false;
    let prevEndedSentence = false;
    for (const c of subtitles ?? []) {
      const clean = c.text.trim();
      const isMoney = MONEY_RE.test(clean);
      const needNew =
        !cur ||
        isMoney ||
        curIsMoney ||
        prevEndedSentence ||
        c.startMs - cur.startMs > SWITCH_CAPTIONS_EVERY_MS;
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
  }, [subtitles]);

  return (
    <AbsoluteFill style={{ backgroundColor: "transparent" }}>
      {pages.map((page, index) => {
        const nextPage = pages[index + 1] ?? null;
        const subtitleStartFrame = (page.startMs / 1000) * fps;
        const subtitleEndFrame = Math.min(
          nextPage ? (nextPage.startMs / 1000) * fps : Infinity,
          subtitleStartFrame + SWITCH_CAPTIONS_EVERY_MS,
        );
        const durationInFrames = subtitleEndFrame - subtitleStartFrame;
        if (durationInFrames <= 0) {
          return null;
        }

        return (
          <Sequence
            key={index}
            from={subtitleStartFrame}
            durationInFrames={durationInFrames}
          >
            <SubtitlePage key={index} page={page} />;
          </Sequence>
        );
      })}
      {getFileExists(subtitlesFile) ? null : <NoCaptionFile />}
    </AbsoluteFill>
  );
};
