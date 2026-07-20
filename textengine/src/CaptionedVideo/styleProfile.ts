/**
 * Podcast style profiles (STYLE-PROFILES.md / ENGINE-FIXME §5).
 * Embedded in NN-words.json by make_short.gen_words; defaults = O·TIZIM.
 */

export type MoneyMapEntry = {
  text: string;
  unit?: string;
  role?: "accent" | "money_pos";
};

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
