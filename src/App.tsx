import { useEffect, useState } from "react";
import {
  House,
  Compass,
  Library,
  Activity,
  Database,
  Settings,
  CalendarDays,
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
  "Suivi",
];
const icons = [
  House,
  Compass,
  Library,
  Activity,
  Database,
  Settings,
  CalendarDays,
];
import Tracking from "./Tracking";
import Imports from "./Imports";
import { request } from "./api";
import Reader from "./Reader";
import { Detail, Discover, Sources, type RecordData } from "./Discover";
export type Chapter = {
  page?: number;
  total?: number;
  updated?: number;
  volume?: number;
  manual?: boolean;
  bundle?: boolean;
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
type Data = {
  chapters: Chapter[];
  source: string;
  metadata?: Record<string, RecordData>;
};
const labels: Record<string, string> = {
  queued: "En attente",
  running: "En cours",
  done: "Terminé",
  failed: "Échec",
  cancelled: "Annulé",
  cancelling: "Annulation",
};
export function audit(list: Chapter[]) {
  const nums = list
    .filter((c) => !c.bundle)
    .map((c) =>
      c.name
        .replace(/\.cbz$/i, "")
        .match(
          /(?:^|[ ._-])(?:chapitre|chapter|ch|c)[ ._-]*(\d+)\b(?![.,]\d)|^(\d+)$/i,
        ),
    )
    .filter(Boolean)
    .map((m) => Number(m![1] || m![2]))
    .sort((a, b) => a - b);
  const issues: string[] = [];
  nums.forEach((n, i) => {
    const prev = nums[i - 1];
    if (n === prev) issues.push("Doublon " + n);
    if (n > prev + 1)
      issues.push(
        "Manque " + (prev + 1) + (n > prev + 2 ? " à " + (n - 1) : ""),
      );
  });
  return issues.join(" · ");
}
export default function App() {
  const [reading, read] = useState<Chapter>(),
    [filter, limit] = useState("all"),
    [sort, order] = useState("az");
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
    limit("all");
    reset();
  }
  async function update(path = "catalog", body?: object) {
    lock(true);
    fail("");
    try {
      set(await request(path, body));
      if (body) {
        reset();
        if (path === "jobs" || path === "volume") navigate(3);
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
  const meta = data?.metadata ?? {};
  const groups = new Map<string, Chapter[]>();
  for (const c of catalog) {
    if (!groups.has(c.title)) groups.set(c.title, []);
    groups.get(c.title)!.push(c);
  }
  const latest = (t: string) =>
    Math.max(0, ...groups.get(t)!.map((c) => c.updated || 0));
  const titles = Array.from(groups.keys())
    .filter((t) => {
      const m = meta[t];
      return (
        [
          t,
          m?.title,
          ...(m?.aliases || []),
          ...(m?.authors || []),
          ...(m?.genres || []),
        ].some((s) => s?.toLowerCase().includes(query.trim().toLowerCase())) &&
        (filter === "all" ||
          (filter === "started"
            ? latest(t) > 0
            : filter === "new"
              ? !latest(t)
              : groups.get(t)!.some((c) => c.bundle)))
      );
    })
    .sort((a, b) =>
      sort === "recent"
        ? latest(b) - latest(a)
        : sort === "count"
          ? groups.get(b)!.length - groups.get(a)!.length
          : a.localeCompare(b, "fr", { numeric: true }),
    );
  const resume = catalog
    .filter((c) => c.page)
    .sort((a, b) => b.updated! - a.updated!)[0];
  const series = catalog.filter((c) => c.title === title);
  const list = series.filter((c) => c.edition === edition && !c.bundle);
  const volumes = series.filter((c) => c.edition === edition && c.bundle);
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
  if (reading)
    return (
      <Reader
        book={reading}
        close={() => {
          read(undefined);
          update();
        }}
      />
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
            {page === 1 && !title && (
              <Discover title="" refresh={() => update()} />
            )}
            {page === 0 && !title && (
              <section className="hero">
                <small>COLLECTION LOCALE</small>
                {resume && (
                  <>
                    <h2>
                      {resume.title} · {resume.name}
                    </h2>
                    <button className="primary" onClick={() => read(resume)}>
                      Reprendre la lecture
                    </button>
                  </>
                )}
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
            {(page === 4 || (page === 2 && !title)) && (
              <Imports
                key={page}
                sources={page === 4}
                refresh={() => update()}
              />
            )}
            {page < 3 && !title && (
              <>
                <h2>{page === 0 ? "Mes séries" : "Catalogue local"}</h2>
                <div className="filters">
                  <input
                    type="search"
                    aria-label="Rechercher une série"
                    placeholder="Rechercher une série…"
                    value={query}
                    onChange={(e) => search(e.target.value)}
                  />
                  <select
                    aria-label="Filtrer"
                    value={filter}
                    onChange={(e) => limit(e.target.value)}
                  >
                    <option value="all">Toutes les séries</option>
                    <option value="started">Déjà ouvertes</option>
                    <option value="new">Non lues</option>
                    <option value="volumes">Avec tomes</option>
                  </select>
                  <select
                    aria-label="Trier"
                    value={sort}
                    onChange={(e) => order(e.target.value)}
                  >
                    <option value="az">Titre A–Z</option>
                    <option value="recent">Lecture récente</option>
                    <option value="count">Taille de collection</option>
                  </select>
                </div>
                {!titles.length && (
                  <p>
                    {query
                      ? "Aucune série trouvée."
                      : "Déposez vos fichiers dans inbox/Série/Édition/Chapitre.cbz ou un dossier Chapitre contenant des images, puis lancez l’import."}
                  </p>
                )}
                <div className="grid">
                  {titles.map((t) => {
                    const rows = groups.get(t)!;
                    const cover = meta[t]?.cover;
                    const first = rows.find((c) => !c.bundle || c.output);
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
                        {first && (
                          <img
                            className="cover"
                            loading="lazy"
                            alt=""
                            src={
                              cover
                                ? "/api/cover/" + cover
                                : "/api/read/" + first.id + "/1"
                            }
                            onError={(e) => (e.currentTarget.hidden = true)}
                          />
                        )}
                        <b>{t}</b>
                        <span>
                          {new Set(rows.map((c) => c.edition)).size} édition(s)
                          · {rows.filter((c) => !c.bundle).length} chapitre(s)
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
                {meta[title] && <Detail item={meta[title]} />}
                <Discover title={title} refresh={() => update()} />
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
                <Tracking
                  key={edition}
                  view="serie"
                  title={title}
                  edition={edition}
                  refresh={() => update()}
                />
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
                {audit(list) && <p role="status">{audit(list)}</p>}
                <div className="filters">
                  {Array.from(
                    new Set(list.map((c) => c.volume).filter(Boolean)),
                  ).map((v) => (
                    <button
                      key={v}
                      disabled={busy}
                      onClick={() =>
                        update("volume", {
                          id: list.find((c) => c.volume === v)!.id,
                          volume: v,
                        })
                      }
                    >
                      Créer le tome {v}
                    </button>
                  ))}
                </div>
                {volumes.map((c) => (
                  <div key={c.id} className="row">
                    {c.name} · {labels[c.status!]}{" "}
                    {c.output && (
                      <button onClick={() => read(c)}>Lire le tome</button>
                    )}
                  </div>
                ))}
                {list.map((c) => (
                  <div className="row" key={c.id}>
                    <input
                      aria-label={c.name}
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
                    <label>
                      Tome{" "}
                      <input
                        className="volume"
                        key={c.volume || 0}
                        type="number"
                        min="1"
                        max="9999"
                        defaultValue={c.volume || ""}
                        onBlur={(e) => {
                          if (
                            e.target.validity.valid &&
                            +e.target.value !== (c.volume || 0)
                          )
                            update("assign", {
                              id: c.id,
                              volume: +e.target.value || null,
                            });
                        }}
                      />
                    </label>
                    <button onClick={() => read(c)}>
                      {c.page
                        ? "Reprendre · " + c.page + "/" + c.total
                        : "Lire"}
                    </button>
                    {c.output && (
                      <details>
                        <summary>Fichier</summary>
                        <code>{c.output}</code>
                      </details>
                    )}
                  </div>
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
            {page === 6 && (
              <Tracking
                view="follow"
                refresh={() => update()}
                openBook={async (key) => {
                  try {
                    const fresh: Data = await request("catalog");
                    set(fresh);
                    const chapter = fresh.chapters.find((c) => c.id === key);
                    if (!chapter) throw Error("Fichier indisponible");
                    read(chapter);
                  } catch (e) {
                    fail((e as Error).message);
                  }
                }}
              />
            )}
            {page === 3 && <Tracking view="history" refresh={() => update()} />}
            {page === 4 && <Tracking view="sources" refresh={() => update()} />}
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
                    {c.output && <button onClick={() => read(c)}>Lire</button>}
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
            {page === 4 && <Sources />}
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
