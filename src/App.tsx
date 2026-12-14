import { useEffect, useState } from "react";
import {
  House,
  Compass,
  Library,
  Activity,
  Database,
  Settings,
  BookOpen,
  RefreshCw,
} from "lucide-react";
const pages = [
  "Accueil",
  "Découvrir",
  "Bibliothèque",
  "Activité",
  "Sources",
  "Paramètres",
];
const icons = [House, Compass, Library, Activity, Database, Settings];
type Chapter = {
  id: string;
  title: string;
  edition: string;
  name: string;
  available: boolean;
  status: string | null;
  progress: number;
  error: string;
  output: string;
};
type Data = { chapters: Chapter[]; source: string };
const labels: Record<string, string> = {
  queued: "En attente",
  running: "En cours",
  done: "Terminé",
  failed: "Échec",
  cancelled: "Annulé",
  cancelling: "Annulation",
};
async function request(path: string, body?: object) {
  const response = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (!response.ok) {
    const detail = (await response.json()).detail;
    throw Error(typeof detail === "string" ? detail : "Requête refusée");
  }
  return response.json();
}
export default function App() {
  const [page, go] = useState(0),
    [data, set] = useState<Data>(),
    [error, fail] = useState(""),
    [busy, lock] = useState(false);
  const [query, search] = useState(""),
    [title, open] = useState(""),
    [edition, choose] = useState(""),
    [ids, select] = useState<string[]>([]);
  const [start, from] = useState(0),
    [end, to] = useState(0);
  function reset() {
    select([]);
    from(0);
    to(0);
  }
  function navigate(i: number) {
    go(i);
    open("");
    search("");
    reset();
  }
  async function update(path = "catalog", body?: object) {
    lock(true);
    fail("");
    try {
      set(await request(path, body));
      if (body) {
        reset();
        if (path === "jobs") navigate(3);
      }
    } catch (e) {
      fail(e instanceof Error ? e.message : "Erreur de connexion");
    } finally {
      lock(false);
    }
  }
  const chapters = data?.chapters ?? [],
    jobs = chapters.filter((c) => c.status);
  const active = jobs.some((c) =>
    ["queued", "running", "cancelling"].includes(c.status!),
  );
  useEffect(() => {
    void update();
  }, []);
  useEffect(() => {
    if (active && !busy) {
      const t = setTimeout(() => update(), 1500);
      return () => clearTimeout(t);
    }
  }, [active, busy, data]);
  const catalog = chapters.filter((c) => c.available || c.status === "done");
  const titles = Array.from(new Set(catalog.map((c) => c.title))).filter((t) =>
    t.toLowerCase().includes(query.trim().toLowerCase()),
  );
  const series = catalog.filter((c) => c.title === title);
  const list = series.filter((c) => c.edition === edition);
  const eligible = (c: Chapter) =>
    !!c.available && (!c.status || ["failed", "cancelled"].includes(c.status));
  const scan = (
    <button
      className="primary"
      disabled={busy}
      onClick={() => update("scan", {})}
    >
      <RefreshCw size={17} />
      Importer le dossier inbox
    </button>
  );
  return (
    <>
      <aside>
        <strong>
          <BookOpen /> MangaHub
        </strong>
        <nav>
          {pages.map((p, i) => {
            const Icon = icons[i];
            return (
              <button
                key={p}
                aria-current={page === i ? "page" : undefined}
                onClick={() => navigate(i)}
              >
                <Icon size={19} />
                {p}
              </button>
            );
          })}
        </nav>
      </aside>
      <main>
        <header>
          <h1>{pages[page]}</h1>
          {page < 3 && scan}
        </header>
        {busy && <p role="status">Chargement…</p>}
        {error && (
          <p role="alert">
            {error} <button onClick={() => update()}>Actualiser</button>
          </p>
        )}
        {data && (
          <>
            {page === 0 && (
              <section className="hero">
                <small>COLLECTION LOCALE</small>
                <h2>{titles.length} série(s) dans la bibliothèque</h2>
                <p>
                  {jobs.filter((c) => c.status === "done").length} CBZ créés ·{" "}
                  {jobs.length} tâches
                </p>
                <button onClick={() => navigate(2)}>
                  Ouvrir la bibliothèque →
                </button>
              </section>
            )}
            {page < 3 && !title && (
              <>
                <h2>{page === 0 ? "Mes séries" : "Catalogue local"}</h2>
                <input
                  type="search"
                  aria-label="Rechercher une série"
                  placeholder="Rechercher une série…"
                  value={query}
                  onChange={(e) => search(e.target.value)}
                />
                {!titles.length && (
                  <p>
                    {query
                      ? "Aucune série trouvée."
                      : "Déposez vos fichiers dans inbox/Série/Édition/Chapitre.cbz ou un dossier Chapitre contenant des images, puis lancez l’import."}
                  </p>
                )}
                <div className="grid">
                  {titles.map((t) => {
                    const rows = catalog.filter((c) => c.title === t);
                    return (
                      <button
                        className="tile"
                        key={t}
                        onClick={() => {
                          open(t);
                          choose(rows[0].edition);
                          reset();
                        }}
                      >
                        <b>{t}</b>
                        <span>
                          {new Set(rows.map((c) => c.edition)).size} édition(s)
                          · {rows.length} chapitre(s)
                        </span>
                      </button>
                    );
                  })}
                </div>
              </>
            )}
            {page < 3 && title && (
              <>
                <button onClick={() => open("")}>← Retour</button>
                <h2>{title}</h2>
                <label>
                  Édition et langue{" "}
                  <select
                    value={edition}
                    onChange={(e) => {
                      choose(e.target.value);
                      reset();
                    }}
                  >
                    {Array.from(new Set(series.map((c) => c.edition))).map(
                      (e) => (
                        <option key={e}>{e}</option>
                      ),
                    )}
                  </select>
                </label>
                {list.length > 0 && (
                  <div className="row">
                    {["De", "À"].map((label, i) => (
                      <label key={label}>
                        {label}{" "}
                        <select
                          value={i ? end : start}
                          onChange={(e) => (i ? to : from)(+e.target.value)}
                        >
                          {list.map((c, j) => (
                            <option key={c.id} value={j}>
                              {c.name}
                            </option>
                          ))}
                        </select>
                      </label>
                    ))}
                    <button
                      disabled={start > end}
                      onClick={() =>
                        select(
                          list
                            .slice(start, end + 1)
                            .filter(eligible)
                            .map((c) => c.id),
                        )
                      }
                    >
                      Sélectionner
                    </button>
                  </div>
                )}
                {list.map((c) => (
                  <label className="row" key={c.id}>
                    <input
                      type="checkbox"
                      disabled={!eligible(c)}
                      checked={ids.includes(c.id)}
                      onChange={(e) =>
                        select(
                          e.target.checked
                            ? [...ids, c.id]
                            : ids.filter((k) => k !== c.id),
                        )
                      }
                    />
                    {c.name} <span>{labels[c.status!]}</span>
                    {c.output && <code>{c.output}</code>}
                  </label>
                ))}
                <button
                  className="primary"
                  disabled={!ids.length || busy}
                  onClick={() => update("jobs", { ids })}
                >
                  Créer les CBZ ({ids.length})
                </button>
              </>
            )}
            {page === 3 &&
              (!jobs.length ? (
                <p>Aucune tâche pour le moment.</p>
              ) : (
                jobs.map((c) => (
                  <section key={c.id}>
                    <b>
                      {c.title} · {c.edition} · {c.name}
                    </b>
                    <p>
                      {labels[c.status!]} · {c.progress} % {c.error}
                    </p>
                    <progress
                      aria-label={c.name}
                      value={c.progress}
                      max={100}
                    />
                    {c.output && <code>{c.output}</code>}
                    {["queued", "running"].includes(c.status!) && (
                      <button
                        disabled={busy}
                        onClick={() => update("cancel", { ids: [c.id] })}
                      >
                        Annuler
                      </button>
                    )}
                    {eligible(c) && (
                      <button
                        disabled={busy}
                        onClick={() => update("jobs", { ids: [c.id] })}
                      >
                        Reprendre
                      </button>
                    )}
                  </section>
                ))
              ))}
            {page === 4 && (
              <section>
                <h2>Fichiers locaux</h2>
                <p>{data.source}</p>
                <p>Recherche et import · Téléchargement désactivé</p>
                {scan}
              </section>
            )}
            {page === 5 && (
              <section>
                <h2>Stockage</h2>
                <p>Les volumes se configurent dans .env avant le démarrage.</p>
                <p>Entrée · /library/inbox</p>
                <p>Archives · /library/cbz</p>
                <p>Base SQLite · /config</p>
              </section>
            )}
          </>
        )}
      </main>
    </>
  );
}
