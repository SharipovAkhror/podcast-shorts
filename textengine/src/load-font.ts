import { continueRender, delayRender, staticFile } from "remotion";

export const BebasNeue = "Bebas Neue";
export const Anton = "Anton";
export const Montserrat = "Montserrat";
export const MontserratBlack = "Montserrat Black";
export const Caveat = "Caveat";
export const Oswald = "Oswald";
export const TheBoldFont = "TheBoldFont";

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
  ];

  await Promise.all(faces.map((f) => f.load()));
  for (const f of faces) {
    document.fonts.add(f);
  }

  continueRender(waitForFont);
};
