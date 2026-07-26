/**
 * Podcast style profiles (STYLE-PROFILES.md / ENGINE-FIXME §5).
 * Embedded in NN-words.json by make_short.gen_words; defaults = O·TIZIM.
 */

export type MoneyMapEntry = {
  text: string;
  unit?: string;
  role?: "accent" | "money_pos";
};

/**
 * ENGINE-FIXME §8.2 — render-layer apostrophe fallback.
 * family -> { source char: replacement char }, e.g. {"Cal Sans": {"ʻ": "‘"}}.
 * Built by scripts/style_profile.py from the REAL cmap of the .ttf that
 * load-font.ts loads (never from a list of font names) and embedded in
 * NN-words.json only when a font really lacks the glyph. Applied at DRAW time
 * only: the vtt, words.json words[] and all plans keep the correct Uzbek
 * U+02BB. Without it, Chromium swaps a system font for that single character
 * and the frame shows one letter in a foreign typeface — silently.
 */
export type GlyphFallback = Record<string, Record<string, string>>;

export type StyleProfile = {
  id: string;
  fonts: {
    heading: string;
    body: string;
    money: string;
  };
  palette: {
    accent: string;
    money_pos: string;
    text: string;
  };
  money: {
    unit_suffix: string;
    map: Record<string, MoneyMapEntry>;
  };
  sfx_set: string;
  function_words: string[];
  caption_lang?: string;
  /** Absent for fonts that cover oʻ/gʻ (otizim, osonish) — nothing changes. */
  glyph_fallback?: GlyphFallback;
};

/** Exact O·TIZIM defaults previously hardcoded in Page.tsx */
export const DEFAULT_STYLE: StyleProfile = {
  id: "otizim",
  fonts: {
    heading: "Anton",
    body: "Montserrat",
    money: "Montserrat Black",
  },
  palette: {
    accent: "#E8C84A",
    money_pos: "#50FF50",
    text: "#FFFFFF",
  },
  money: {
    unit_suffix: "/ oy",
    map: {
      "1500": { text: "$1500", unit: "/ oy", role: "money_pos" },
      "75": { text: "75M", unit: "/ oy", role: "accent" },
      "6-7": { text: "6–7M", unit: "/ oy", role: "accent" },
      "9-10": { text: "9–10M", unit: "/ oy", role: "accent" },
    },
  },
  sfx_set: "otizim",
  function_words: [
    "u", "va", "biz", "bir", "bu", "ham", "uchun", "yoki", "men", "sen",
    "ular", "shu", "esa", "ya'ni", "lekin", "ammo", "yana", "juda",
    "narsani", "narsa", "qilib",
  ],
  caption_lang: "uz-latn",
};

/** Keep only single-char -> single-char entries; anything else is ignored. */
function sanitizeGlyphFallback(raw: unknown): GlyphFallback | undefined {
  if (!raw || typeof raw !== "object") return undefined;
  const out: GlyphFallback = {};
  for (const [family, table] of Object.entries(raw as Record<string, unknown>)) {
    if (!table || typeof table !== "object") continue;
    const clean: Record<string, string> = {};
    for (const [src, dst] of Object.entries(table as Record<string, unknown>)) {
      if (typeof dst !== "string") continue;
      if (Array.from(src).length !== 1 || Array.from(dst).length !== 1) continue;
      clean[src] = dst;
    }
    if (Object.keys(clean).length > 0) out[family] = clean;
  }
  return Object.keys(out).length > 0 ? out : undefined;
}

/**
 * Substitute characters the ACTIVE font cannot draw. No-op when the font is
 * absent from the map (the normal case: Anton/Montserrat/Oswald cover oʻ/gʻ).
 * 1 codepoint in -> 1 codepoint out, so text length and layout do not shift.
 */
export function applyGlyphFallback(
  text: string,
  family: string,
  fallback?: GlyphFallback,
): string {
  if (!text || !fallback) return text;
  const table = fallback[family];
  if (!table) return text;
  let out = "";
  for (const ch of text) {
    const rep = table[ch];
    out += rep === undefined ? ch : rep;
  }
  return out;
}

/** applyGlyphFallback bound to the active style — what components call. */
export function drawText(
  text: string,
  family: string,
  style: StyleProfile,
): string {
  return applyGlyphFallback(text, family, style.glyph_fallback);
}

export function mergeStyle(raw: unknown): StyleProfile {
  if (!raw || typeof raw !== "object") {
    return DEFAULT_STYLE;
  }
  const r = raw as Partial<StyleProfile> & {
    fonts?: Partial<StyleProfile["fonts"]>;
    palette?: Partial<StyleProfile["palette"]>;
    money?: Partial<StyleProfile["money"]>;
  };
  return {
    id: r.id || DEFAULT_STYLE.id,
    fonts: {
      heading: r.fonts?.heading || DEFAULT_STYLE.fonts.heading,
      body: r.fonts?.body || DEFAULT_STYLE.fonts.body,
      money: r.fonts?.money || DEFAULT_STYLE.fonts.money,
    },
    palette: {
      accent: r.palette?.accent || DEFAULT_STYLE.palette.accent,
      money_pos: r.palette?.money_pos || DEFAULT_STYLE.palette.money_pos,
      text: r.palette?.text || DEFAULT_STYLE.palette.text,
    },
    money: {
      unit_suffix: r.money?.unit_suffix || DEFAULT_STYLE.money.unit_suffix,
      map: { ...DEFAULT_STYLE.money.map, ...(r.money?.map || {}) },
    },
    sfx_set: r.sfx_set || DEFAULT_STYLE.sfx_set,
    function_words:
      Array.isArray(r.function_words) && r.function_words.length > 0
        ? r.function_words.map((w) => String(w).toLowerCase())
        : DEFAULT_STYLE.function_words,
    caption_lang: r.caption_lang || DEFAULT_STYLE.caption_lang,
    glyph_fallback: sanitizeGlyphFallback(
      (raw as { glyph_fallback?: unknown }).glyph_fallback,
    ),
  };
}

/** SFX path under textengine/public — sets live in sfx/sets/<name>/ */
export function sfxFile(style: StyleProfile, name: "click" | "whoosh" | "typing"): string {
  const set = (style.sfx_set || "otizim").replace(/^sets\//, "");
  // Backward compat: bare files still at sfx/click.mp3 for otizim root mirror
  if (set === "otizim" || set === "default") {
    // Prefer set folder if present pattern; root still works for older public/
    return `sfx/sets/otizim/${name}.mp3`;
  }
  return `sfx/sets/${set}/${name}.mp3`;
}

export function moneySpec(
  raw: string,
  style: StyleProfile,
): { text: string; color: string; unit?: string } {
  const n = raw.trim();
  const entry = style.money.map[n];
  if (entry) {
    const color =
      entry.role === "money_pos" ? style.palette.money_pos : style.palette.accent;
    return {
      text: entry.text,
      color,
      unit: entry.unit ?? style.money.unit_suffix,
    };
  }
  const mx = n.match(/^(\d+)[x×]$/i);
  if (mx) {
    return { text: mx[1] + "×", color: style.palette.accent };
  }
  // Generic number plate: raw token + default unit suffix when it looks numeric
  if (/^\d+(?:-\d+)?%?$/i.test(n)) {
    return {
      text: n,
      color: style.palette.accent,
      unit: style.money.unit_suffix || undefined,
    };
  }
  return { text: n, color: style.palette.accent };
}

export function moneyDisplayGlyphs(raw: string, style: StyleProfile): number {
  return moneySpec(raw, style).text.length;
}
