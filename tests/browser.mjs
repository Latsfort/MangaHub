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
  await page.getByRole("combobox", { name: "À" }).selectOption("2");
  await click("Sélectionner");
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
  await click("Bibliothèque");
  await click("Les îles de verre");
  for (let i = 0; i < 3; i++) {
    const field = page.getByRole("spinbutton").nth(i);
    await field.fill("1");
    const saved = page.waitForResponse(
      (r) => r.url().endsWith("/assign") && r.ok(),
    );
    await field.blur();
    await saved;
  }
  await click("Créer le tome 1");
  await page
    .getByText(/Terminé · 100/)
    .nth(3)
    .waitFor();
  await click("Bibliothèque");
  await click("Les îles de verre");
  await click("Lire le tome");
  await click("Suivante");
  const mode = page.getByLabel("Mode de lecture");
  await mode.selectOption("double");
  await page.getByAltText("Page 3").waitFor();
  await mode.selectOption("vertical");
  await page.getByAltText("Page 1").waitFor();
  await mode.selectOption("simple");
  await click("← Fermer");
  await page.reload();
  await click("Reprendre la lecture");
  await page.getByAltText("Page 2").waitFor();
  await page.waitForFunction(
    () => document.querySelector(".reader img")?.naturalWidth > 0,
  );
  if (process.env.LIVE_MET === "1") {
    await click("← Fermer");
    await click("Découvrir");
    await page.getByLabel("Catalogue", { exact: true }).selectOption("met");
    await page.getByLabel("Recherche externe").fill("Hokusai manga");
    await click("Rechercher");
    await page
      .getByText("Importer les planches CC0")
      .first()
      .click({ timeout: 60000 });
    await page
      .getByText("Planches importées dans la bibliothèque.")
      .waitFor({ timeout: 90000 });
    await click("Bibliothèque");
    await page
      .getByText(/^The Met · [0-9]+$/)
      .first()
      .click();
    await click("Lire");
    await page.waitForFunction(
      () => document.querySelector(".reader img")?.naturalWidth > 100,
    );
    await page.screenshot({ path: "docs/lecture.png" });
  }
  await click("← Fermer");
  await click("Bibliothèque");
  await click("Les îles de verre");
  await click("Suivre les sorties");
  await click("Créer automatiquement les CBZ");
  await click("Suivre cette édition");
  await page.getByText(/Édition suivie/).waitFor();
  await click("Suivi");
  await click("Vérifier maintenant");
  await page.getByText(/5 chapitre\(s\) vérifié/).waitFor();
  await page.reload();
  await click("Suivi");
  await page.getByText(/Éditions suivies · 1/).waitFor();
  await page.screenshot({ path: "docs/suivi.png", fullPage: true });
  if (
    !(await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ))
  )
    throw Error("Suivi trop large");
  await page.getByText("Lire", { exact: true }).first().click();
  await page.getByAltText("Page 1").waitFor();
  await click("← Fermer");
  await page.setViewportSize({ width: 1280, height: 840 });
  await click("Sources");
  await click("Tester Dossier inbox");
  await page.getByText("local · Catalogue disponible").waitFor();
  await click("Suivi");
  await click("Arrêter le suivi");
  await page.getByText(/Éditions suivies · 0/).waitFor();
  if (
    !(await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ))
  )
    throw Error("Lecteur trop large");
  console.log("OK", url);
} finally {
  server.kill();
  await browser?.close();
}
