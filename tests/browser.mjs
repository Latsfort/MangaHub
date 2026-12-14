import { chromium } from "playwright";
import { spawn } from "node:child_process";
import { mkdtempSync, mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
const root = mkdtempSync(join(tmpdir(), "hub-"));
const path = join(root, "inbox", "Les îles de verre", "FR · Édition originale");
for (let n = 1; n <= 5; n++) {
  const folder = join(path, "Chapitre " + n);
  mkdirSync(folder, { recursive: true });
  writeFileSync(
    join(folder, "1.png"),
    Buffer.from(
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
      "base64",
    ),
  );
}
const server = spawn(
  process.platform === "win32"
    ? ".venv/Scripts/python.exe"
    : ".venv/bin/python",
  ["-m", "uvicorn", "main:app", "--port", "0"],
  { env: { ...process.env, LIBRARY: root, CONFIG: join(root, "config") } },
);
let browser;
try {
  let url;
  for await (const chunk of server.stderr) {
    url = String(chunk).match(/http:\/\/127\.0\.0\.1:\d+/)?.[0];
    if (url) break;
  }
  if (!url) throw Error("Démarrage impossible");
  browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto(url);
  const click = (text) => page.getByText(text, { exact: true }).click();
  await click("Importer le dossier inbox");
  await click("Bibliothèque");
  await click("Les îles de verre");
  await page.getByRole("combobox").nth(2).selectOption("2");
  await click("Sélectionner");
  await page.screenshot({ path: "docs/serie.png", fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await click("Créer les CBZ (3)");
  await page
    .getByText(/Terminé · 100/)
    .nth(2)
    .waitFor();
  if (
    !(await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ))
  )
    throw Error("Débordement mobile");
  await page.screenshot({ path: "docs/mobile.png", fullPage: true });
  console.log("OK", url);
} finally {
  server.kill();
  await browser?.close();
}
