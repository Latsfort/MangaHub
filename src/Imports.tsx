import { useEffect, useState } from "react";
import { request } from "./api";
import { BookOpen, FolderPlus, Upload } from "lucide-react";
type Folder = {
  folder: string;
  title: string;
  edition: string;
  id: number;
  note: string;
  checked: number;
  layout: string;
  problems: { path: string; detail: string }[];
};
type Data = { issue: string | null; choices: string[]; folders: Folder[] };
type Book = { id: string; series: string; name: string; format: string | null };
const layouts: Record<string, string> = {
  flat: "Fichiers d’une seule série",
  series: "Série / Livre · Kavita, Komga, Mihon local",
  sources: "Source / Série / Livre · Mihon, Suwayomi",
};
function identity(form: HTMLFormElement) {
  const values = new FormData(form);
  return {
    title: String(values.get("title") || "").trim(),
    edition: String(values.get("edition") || "").trim(),
  };
}
function Identity({
  title = true,
  initial = "",
}: {
  title?: boolean;
  initial?: string;
}) {
  return (
    <>
      {title && (
        <label>
          Série
          <input
            name="title"
            defaultValue={initial}
            placeholder="Titre du manga"
            required
            maxLength={100}
          />
        </label>
      )}
      <label>
        Langue et édition
        <input
          name="edition"
          required
          maxLength={80}
          placeholder="FR - Édition numérique"
        />
      </label>
    </>
  );
}
async function send(file: File, tags: { title: string; edition: string }) {
  const params = new URLSearchParams({ ...tags, name: file.name });
  const response = await fetch("/api/imports/upload?" + params, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream" },
    body: file,
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok)
    throw Error(
      typeof result.detail === "string"
        ? result.detail
        : "Échec du transfert · HTTP " + response.status,
    );
  return result.message;
}
export default function Imports({
  sources,
  refresh,
}: {
  sources: boolean;
  refresh: () => void;
}) {
  const [data, set] = useState<Data>(),
    [layout, choose] = useState("series"),
    [busy, lock] = useState(""),
    [error, fail] = useState(""),
    [message, show] = useState("");
  const [catalog, update] = useState<{ books: Book[]; pages: number }>(),
    [page, go] = useState(0),
    [filter, search] = useState(""),
    [selected, pick] = useState<Book>();
  useEffect(() => {
    if (!sources) return;
    let valid = true;
    const load = () =>
      request("imports")
        .then((d) => {
          if (valid) set(d);
        })
        .catch((e) => {
          if (valid) fail(e.message);
        });
    if (!busy) load();
    const id = setInterval(() => {
      if (!busy && !document.hidden) load();
    }, 15000);
    return () => {
      valid = false;
      clearInterval(id);
    };
  }, [sources, busy]);
  async function perform(task: () => Promise<void>) {
    lock("Traitement en cours…");
    fail("");
    show("");
    try {
      await task();
      refresh();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      lock("");
    }
  }
  function browse(n: number) {
    perform(async () => {
      update(await request("komga?page=" + n));
      go(n);
      pick(undefined);
    });
  }
  return (
    <fieldset className="tracking intake" disabled={!!busy}>
      {sources ? (
        <>
          <h2>Sources de mangas</h2>
          <p>
            Importez les livres que vous êtes autorisé à conserver. Chaque
            source garde sa langue et son édition.
          </p>
          {data?.issue && <p role="alert">{data.issue}</p>}
          {data?.folders?.map((f) => (
            <section key={f.id}>
              <small>DOSSIER SURVEILLÉ</small>
              <h3>
                {f.folder || "Racine"} · {f.edition}
              </h3>
              <p>
                {layouts[f.layout]} {f.title}
              </p>
              <p>
                {f.checked
                  ? new Date(f.checked * 1000).toLocaleString("fr-FR") +
                    " · " +
                    f.note
                  : "Première vérification en attente"}
              </p>
              {f.problems.map((p) => (
                <p key={p.path} role="alert">
                  {p.path} · {p.detail}
                </p>
              ))}
              <div className="filters">
                {["scan", "stop"].map((action) => (
                  <button
                    key={action}
                    onClick={() =>
                      perform(async () =>
                        set(
                          await request("imports/" + f.id + "/" + action, {}),
                        ),
                      )
                    }
                  >
                    {action === "scan"
                      ? "Analyser maintenant"
                      : "Arrêter la surveillance"}
                  </button>
                ))}
              </div>
            </section>
          ))}
          <details className="discover">
            <summary>
              <FolderPlus size={18} /> Ajouter un dossier surveillé
            </summary>
            <p>
              Utilisez library/drop ou le montage externe /imports. Placez les
              fichiers terminés dans un sous-dossier dédié. Deux vérifications
              stables à une minute d’intervalle sont nécessaires. L’analyse
              manuelle est immédiate.
            </p>
            {data?.choices?.length ? (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = e.currentTarget;
                  const folder = String(new FormData(form).get("folder"));
                  perform(async () => {
                    set(
                      await request("imports", {
                        folder,
                        layout,
                        ...identity(form),
                      }),
                    );
                    show("Surveillance activée.");
                  });
                }}
              >
                <label>
                  Dossier
                  <select name="folder">
                    {data.choices.map((name) => (
                      <option key={name} value={name}>
                        {name || "Racine entière"}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Organisation
                  <select
                    value={layout}
                    onChange={(e) => choose(e.target.value)}
                  >
                    {Object.entries(layouts).map(([v, l]) => (
                      <option key={v} value={v}>
                        {l}
                      </option>
                    ))}
                  </select>
                </label>
                <Identity title={layout === "flat"} />
                <button className="primary">Surveiller</button>
              </form>
            ) : (
              <p>Vérifiez le montage du dossier externe.</p>
            )}
          </details>
          <details className="discover">
            <summary>
              <BookOpen size={18} /> Bibliothèque Komga
            </summary>
            <p>
              Le serveur utilise KOMGA_URL et le secret dans
              /config/komga.secret. Le compte doit avoir le droit de
              télécharger.
            </p>
            <button onClick={() => browse(0)}>Tester et parcourir Komga</button>
            {catalog && (
              <>
                <p>
                  Connexion réussie · page {page + 1} sur{" "}
                  {Math.max(1, catalog.pages)}
                </p>
                <div className="filters">
                  <button disabled={!page} onClick={() => browse(page - 1)}>
                    Précédente
                  </button>
                  <button
                    disabled={page + 1 >= catalog.pages}
                    onClick={() => browse(page + 1)}
                  >
                    Suivante
                  </button>
                  <input
                    placeholder="Filtrer cette page"
                    aria-label="Filtrer Komga"
                    value={filter}
                    onChange={(e) => search(e.target.value)}
                  />
                </div>
                {catalog.books
                  .filter((b) =>
                    (b.name + " " + b.series)
                      .toLowerCase()
                      .includes(filter.toLowerCase()),
                  )
                  .map((b) => (
                    <div key={b.id} className="row">
                      {b.series} · {b.name}
                      {b.format ? (
                        <button onClick={() => pick(b)}>
                          Choisir · {b.format}
                        </button>
                      ) : (
                        <span>Format incompatible</span>
                      )}
                      {selected?.id === b.id && (
                        <form
                          onSubmit={(e) => {
                            e.preventDefault();
                            const args = new URLSearchParams(
                              identity(e.currentTarget),
                            );
                            perform(async () =>
                              show(
                                (
                                  await request(
                                    "komga/" +
                                      encodeURIComponent(b.id) +
                                      "?" +
                                      args,
                                    {},
                                  )
                                ).message,
                              ),
                            );
                          }}
                        >
                          <Identity initial={b.series} />
                          <button>Importer ce livre</button>
                        </form>
                      )}
                    </div>
                  ))}
              </>
            )}
          </details>
          <details className="discover">
            <summary>Où obtenir des mangas à importer ?</summary>
            <p>
              <a
                href="https://www.numilog.com/1886291/inkya-gal-revolution-t01.ebook"
                target="_blank"
                rel="noreferrer"
              >
                Inkya Gal Revolution! T01 · Mangetsu
              </a>{" "}
              · EPUB français vendu sans DRM. Vérifiez le format avant achat.
              Seuls les EPUB avec une image par page sont compatibles.
            </p>
            <p>
              <a
                href="https://arenopia.itch.io/noan-01"
                target="_blank"
                rel="noreferrer"
              >
                ARENOPIA #1 · anglais
              </a>{" "}
              · CBZ gratuit proposé par le créateur. Sélectionnez la version
              manga sur son site, puis importez le fichier.
            </p>
            <p>
              SushiScan interdit la collecte automatisée. Anime-Sama ne fournit
              pas d’autorisation vérifiée pour cet usage. Aucun test de
              connexion n’est lancé vers ces sites.
            </p>
          </details>
        </>
      ) : null}
      <details className="discover">
        <summary>
          <Upload size={18} /> Importer des CBZ ou EPUB
        </summary>
        <p>
          Une série et une édition par lot. Les fichiers d’origine sont
          conservés. EPUB sans protection et sans texte séparé uniquement.
        </p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const form = e.currentTarget;
            const tags = identity(form);
            const files = Array.from(
              (form.elements.namedItem("books") as HTMLInputElement).files ||
                [],
            );
            perform(async () => {
              const lines: string[] = [];
              for (const [i, file] of files.entries()) {
                lock(
                  "Import " +
                    (i + 1) +
                    " / " +
                    files.length +
                    " · " +
                    file.name,
                );
                try {
                  lines.push(file.name + " · " + (await send(file, tags)));
                } catch (e) {
                  lines.push(file.name + " · " + (e as Error).message);
                }
              }
              show(lines.join("\n"));
            });
          }}
        >
          <Identity />
          <label>
            Archives
            <input
              type="file"
              name="books"
              accept=".cbz,.epub"
              multiple
              required
            />
          </label>
          <button className="primary">Importer les livres</button>
        </form>
      </details>
      {error && <p role="alert">{error}</p>}
      {(busy || message) && (
        <p role="status" style={{ whiteSpace: "pre-line" }}>
          {busy || message}
        </p>
      )}
    </fieldset>
  );
}
