import { continueRender, delayRender, staticFile } from "remotion";

export const BebasNeue = "Bebas Neue";
export const Anton = "Anton";
export const Montserrat = "Montserrat";
export const MontserratBlack = "Montserrat Black";
export const Caveat = "Caveat";
export const Oswald = "Oswald";
export const TheBoldFont = "TheBoldFont";
// korbor brand pair (ENGINE-FIXME §8.3). Both SIL OFL 1.1 — licence text ships
// next to the .ttf: public/CalSans-OFL.txt, public/Manrope-OFL.txt.
// NB: neither has U+02BB/U+02BC — the render-layer apostrophe fallback
// (styleProfile.applyGlyphFallback) covers that; source text stays untouched.
export const CalSans = "Cal Sans";
export const Manrope = "Manrope";

let loaded = false;

export const loadFont = async (): Promise<void> => {
  if (loaded) {
    return Promise.resolve();
  }

  const waitForFont = delayRender();
  loaded = true;

  const faces = [
    new FontFace(BebasNeue, `url('${staticFile("BebasNeue-Regular.ttf")}') format('truetype')`),
    new FontFace(Anton, `url('${staticFile("Anton-Regular.ttf")}') format('truetype')`),
    new FontFace(
      Montserrat,
      `url('${staticFile("Montserrat-ExtraBold.ttf")}') format('truetype')`,
      { weight: "800" },
    ),
    new FontFace(
      MontserratBlack,
      `url('${staticFile("Montserrat-Black.ttf")}') format('truetype')`,
      { weight: "900" },
    ),
    new FontFace(
      Caveat,
      `url('${staticFile("Caveat-Bold.ttf")}') format('truetype')`,
      { weight: "bold" },
    ),
    new FontFace(
      Oswald,
      `url('${staticFile("Oswald-Bold.ttf")}') format('truetype')`,
      { weight: "bold" },
    ),
    new FontFace(TheBoldFont, `url('${staticFile("theboldfont.ttf")}') format('truetype')`),
    new FontFace(CalSans, `url('${staticFile("CalSans-Regular.ttf")}') format('truetype')`),
    new FontFace(
      Manrope,
      `url('${staticFile("Manrope-Regular.ttf")}') format('truetype')`,
      { weight: "400" },
    ),
    new FontFace(
      Manrope,
      `url('${staticFile("Manrope-ExtraBold.ttf")}') format('truetype')`,
      { weight: "800" },
    ),
  ];

  await Promise.all(faces.map((f) => f.load()));
  for (const f of faces) {
    document.fonts.add(f);
  }

  continueRender(waitForFont);
};
