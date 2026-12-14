// @vitest-environment jsdom
import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { test, expect, vi } from "vitest";
import App, { audit } from "../src/App";
test("numéros en double et intervalles absents", () => {
  expect(
    audit(["Chapitre 2", "Ch 2.cbz", "6"].map((name) => ({ name }) as any)),
  ).toBe("Doublon 2 · Manque 3 à 5");
});
test("sélection par intervalle limitée à une édition", async () => {
  const fetch = vi.fn(
    async () =>
      new Response(
        JSON.stringify({
          chapters: ["FR", "FR", "EN"].map((edition, i) => ({
            edition,
            id: String(i),
            title: "Atlas",
            available: true,
            name: "Chapitre " + i,
          })),
        }),
      ),
  );
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  fireEvent.click(await screen.findByText("Atlas"));
  expect(screen.getAllByRole("checkbox")).toHaveLength(2);
  fireEvent.change(screen.getByRole("combobox", { name: "À" }), {
    target: { value: "1" },
  });
  fireEvent.click(screen.getByText("Sélectionner"));
  fireEvent.click(screen.getByText("Créer les CBZ (2)"));
  await waitFor(() =>
    expect(fetch).toHaveBeenCalledWith(
      "/api/jobs",
      expect.objectContaining({ body: JSON.stringify({ ids: ["0", "1"] }) }),
    ),
  );
});
