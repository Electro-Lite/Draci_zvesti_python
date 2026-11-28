import { cp, mkdir } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const projectDirectory = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const sourceDirectory = resolve(projectDirectory, "src");
const outputDirectory = resolve(projectDirectory, "dist");
// The web pages use the desktop game's bundled fonts (see src/theme.css), so they
// are copied from the one place they live instead of being duplicated in src/.
const fontDirectory = resolve(projectDirectory, "..", "..", "py_game", "fonts");
const fontFiles = [
  "SourceSans3-Medium.otf",
  "EBGaramond-SemiBold.ttf",
  "OFL-SourceSans3.txt",
  "OFL-EBGaramond.txt",
];

await mkdir(outputDirectory, { recursive: true });
await cp(sourceDirectory, outputDirectory, { recursive: true, force: true });
await mkdir(resolve(outputDirectory, "fonts"), { recursive: true });
for (const file of fontFiles) {
  await cp(resolve(fontDirectory, file), resolve(outputDirectory, "fonts", file), { force: true });
}
console.log(`Copied static site sources and fonts to ${outputDirectory}`);
