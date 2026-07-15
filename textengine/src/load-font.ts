import { continueRender, delayRender, staticFile } from "remotion";

export const BebasNeue = "Bebas Neue";
export const Anton = "Anton";
export const Montserrat = "Montserrat";
export const Caveat = "Caveat";

let loaded = false;

export const loadFont = async (): Promise<void> => {
  if (loaded) {
    return Promise.resolve();
  }

  const waitForFont = delayRender();
  loaded = true;

  const fontBebas = new FontFace(
    BebasNeue,
    `url('${staticFile("BebasNeue-Regular.ttf")}') format('truetype')`
  );
  
  const fontAnton = new FontFace(
    Anton,
    `url('${staticFile("Anton-Regular.ttf")}') format('truetype')`
  );

  const fontMontserrat = new FontFace(
    Montserrat,
    `url('${staticFile("Montserrat-ExtraBold.ttf")}') format('truetype')`,
    { weight: "800" }
  );

  const fontCaveat = new FontFace(
    Caveat,
    `url('${staticFile("Caveat-Bold.ttf")}') format('truetype')`,
    { weight: "bold" }
  );

  await Promise.all([
    fontBebas.load(),
    fontAnton.load(),
    fontMontserrat.load(),
    fontCaveat.load()
  ]);

  document.fonts.add(fontBebas);
  document.fonts.add(fontAnton);
  document.fonts.add(fontMontserrat);
  document.fonts.add(fontCaveat);

  continueRender(waitForFont);
};
