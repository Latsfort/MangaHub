import { useEffect, useState } from "react";
import { request } from "./api";
type Series = { title: string; edition: string; lang: string };
type Watch = Series & {
  id: number;
  provider: string;
  auto: boolean;
  quality: string;
  minutes: number;
  due: number;
  note: string;
  failures: number;
};
type Issue = Series & {
  chapter?: string;
  follow: number;
  ref: string;
  name: string;
  day: string;
  state: string;
};
type State = {
  metrics: Record<string, { stamp: number; ms: number; status: string }>;
  follows: Watch[];
  history: { stamp: number; label: string; detail: string; id: number }[];
  releases: Issue[];
  options: Record<string, string[]>;
  current: Record<string, string>;
  diagnostics: Record<string, string>;
};
type Action = (path: string, body?: object) => Promise<void>;
const clock = (stamp: number) =>
  stamp ? new Date(stamp * 1000).toLocaleString("fr-FR") : "Dès que possible";
const status: Record<string, string> = {
  running: "Création en cours",
  done: "CBZ terminé",
  cancelled: "Annulé",
  cancelling: "Annulation",
  failed: "Échec",
  queued: "En file",
};
const names: Record<string, string> = {
  met: "The Met",
  open: "Open Library",
  jikan: "Jikan",
  sketchbooks: "The Met · Hokusai",
  feed: "Flux autorisé",
  local: "Dossier inbox",
  kitsu: "Kitsu",
};
function Form({
  series,
  watch,
  run,
  provider,
}: {
  series: Series;
  watch?: Watch;
  run: Action;
  provider: string;
}) {
  const [src, set] = useState(watch?.provider || provider);
  return (
    <form
      className="filters"
      onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        run("follow", {
          ...series,
          lang: String(f.get("lang")).toLowerCase(),
          provider: src,
          quality: f.get("quality"),
          minutes: Number(f.get("minutes")),
          auto: f.has("auto"),
        });
      }}
    >
      <label>
        Langue{" "}
        <input
          name="lang"
          className="volume"
          required
          pattern="[A-Za-z]{2,3}"
          readOnly={series.lang !== "und"}
          defaultValue={watch?.lang || series.lang}
        />
      </label>
      <label>
        Source{" "}
        <select value={src} onChange={(e) => set(e.target.value)}>
          <option value="local">Dossier inbox</option>
          <option value="feed">Flux autorisé</option>
          {series.title === "Hokusai manga" &&
            series.edition === "JA - The Met CC0" && (
              <option value="sketchbooks">The Met · Hokusai</option>
            )}
        </select>
      </label>
      <label>
        Qualité{" "}
        <select
          name="quality"
          key={src}
          defaultValue={src === watch?.provider ? watch.quality : "original"}
        >
          <option value="original">Originale</option>
          {src !== "local" && <option value="compact">Compacte · Met</option>}
        </select>
      </label>
      <label>
        Fréquence{" "}
        <select name="minutes" defaultValue={watch?.minutes || 60}>
          {[15, 60, 360, 1440].map((m) => (
            <option key={m} value={m}>
              {m < 60 ? "15 min" : m / 60 + " h"}
            </option>
          ))}
        </select>
      </label>
      <label>
        <input type="checkbox" name="auto" defaultChecked={!!watch?.auto} />
        {src !== "local"
          ? " Télécharger et créer les CBZ automatiquement"
          : " Créer automatiquement les CBZ"}
      </label>
      <button className="primary">
        {watch ? "Enregistrer" : "Suivre cette édition"}
      </button>
    </form>
  );
}

export default function Tracking({
  openBook,
  view,
  title = "",
  edition = "",
  refresh,
}: {
  view: string;
  title?: string;
  edition?: string;
  refresh: () => void;
  openBook?: (key: string) => void;
}) {
  const [data, set] = useState<State>(),
    [probe, report] = useState(""),
    [error, fail] = useState(""),
    [busy, lock] = useState(false),
    [feed, list] = useState<Series[]>(),
    [query, search] = useState("");
  async function run(path: string, body: object = {}) {
    lock(true);
    fail("");
    report("");
    try {
      if (path === "feed") list(await request("feed"));
      else {
        const result = await request(path, body);
        set(result);
        if (path.startsWith("probe/")) report(result.probe);
        if (path === "endpoint") list(undefined);
        refresh();
      }
    } catch (e) {
      fail((e as Error).message);
    } finally {
      lock(false);
    }
  }
  useEffect(() => {
    let alive = true;
    function load() {
      request("automation")
        .then((d) => {
          if (alive) set(d);
        })
        .catch((e) => {
          if (alive) fail(e.message);
        });
    }
    if (!busy) load();
    const id = setInterval(() => {
      if (!busy && !document.hidden && view !== "serie") load();
    }, 10000);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, [busy, view]);
  if (!data?.follows) return error ? <p role="alert">{error}</p> : null;
  const lookup = (t: string, e: string) =>
    data.follows.find((w) => w.title === t && w.edition === e);
  const form = (s: Series, src: string) => {
    const w = lookup(s.title, s.edition);
    return (
      <Form
        key={JSON.stringify([
          s.title,
          s.edition,
          w?.id,
          w?.auto,
          w?.provider,
          w?.quality,
        ])}
        series={s}
        watch={w}
        run={run}
        provider={src}
      />
    );
  };
  const current = lookup(title, edition);
  const dates = data.releases.filter((r) => r.day);
  return (
    <fieldset className="tracking" disabled={busy}>
      {busy && <p role="status">Vérification en cours…</p>}
      {error && <p role="alert">{error}</p>}
      {view === "serie" && (
        <details className="discover">
          <summary>
            {current
              ? "Édition suivie · " + names[current.provider]
              : "Suivre les sorties"}
          </summary>
          {form(
            {
              title,
              edition,
              lang:
                edition
                  .match(/^([a-z]{2,3})(?:\s+[-·]|$)/i)?.[1]
                  .toLowerCase() || "und",
            },
            "local",
          )}
        </details>
      )}
      {view === "history" && (
        <details className="discover">
          <summary>Historique des activités</summary>
          {data.history.map((h) => (
            <p key={h.id}>
              {clock(h.stamp)} · {h.label} · {status[h.detail] || h.detail}
            </p>
          ))}
        </details>
      )}
      {view === "sources" && (
        <section>
          <h2>Diagnostic et adresses</h2>
          <p>
            Les sondes vérifient le catalogue ou le dossier. Une connexion
            réussie ne donne pas de droit de téléchargement.
          </p>
          <div className="filters">
            {["local", "feed", "met", "kitsu", "open", "jikan"].map((id) => (
              <button key={id} onClick={() => run("probe/" + id)}>
                Tester {names[id] || id}
              </button>
            ))}
          </div>
          {probe && <p role="status">{probe}</p>}
          {Object.entries(data.metrics).map(([host, m]) => (
            <p key={host}>
              {host} · {m.status} · {m.ms} ms · {clock(m.stamp)}
              {m.status.includes("403")
                ? " · Accès refusé, vérifier les permissions."
                : m.status.includes("429")
                  ? " · Limite atteinte, patienter."
                  : m.status === "Indisponible"
                    ? " · Vérifier réseau, DNS et certificat TLS."
                    : ""}
            </p>
          ))}
          <p>
            Seules les adresses approuvées sont proposées. Modifier le flux
            suspend les téléchargements automatiques.
          </p>
          {Object.entries(data.options).map(([id, urls]) => (
            <label key={id} className="row">
              {names[id]}
              <select
                disabled={urls.length < 2}
                value={data.current[id]}
                onChange={(e) =>
                  run("endpoint", { provider: id, url: e.target.value })
                }
              >
                {urls.map((u) => (
                  <option key={u} value={u}>
                    {u === "local" ? "Configuration · sorties.json" : u}
                  </option>
                ))}
              </select>
            </label>
          ))}
          <p>
            Les autres domaines sont fixes. Anime-Sama et SushiScan ne sont pas
            activés.
          </p>
        </section>
      )}
      {view === "follow" && (
        <>
          <section className="hero">
            <h2>Ajouter une édition</h2>
            <p>
              Activez le suivi sur une fiche de la bibliothèque ou choisissez
              une édition du flux autorisé.
            </p>
            <button onClick={() => run("feed")}>Explorer le flux</button>
            <p>
              {data.current.feed === "local"
                ? "Le flux local lit /config/sorties.json. Sans fichier, vous pouvez suivre la collection du Met ci-dessous."
                : "Flux sélectionné · " + data.current.feed}
            </p>
            <details className="discover">
              <summary>Collection patrimoniale · Hokusai (The Met)</summary>
              <p>
                Planches japonaises, recueils partiels. Le premier inventaire
                peut prendre une minute. En automatique, un recueil disponible
                est récupéré par vérification.
              </p>
              {form(
                {
                  title: "Hokusai manga",
                  edition: "JA - The Met CC0",
                  lang: "ja",
                },
                "sketchbooks",
              )}
            </details>
            {feed && (
              <>
                <input
                  aria-label="Filtrer le flux"
                  placeholder="Rechercher un titre"
                  value={query}
                  onChange={(e) => search(e.target.value)}
                />
                {feed
                  .filter((s) =>
                    s.title.toLowerCase().includes(query.toLowerCase()),
                  )
                  .map((s) => (
                    <details key={JSON.stringify(s)} className="discover">
                      <summary>
                        {s.title} · {s.edition}
                      </summary>
                      {form(s, "feed")}
                    </details>
                  ))}
              </>
            )}
          </section>
          <h2>Éditions suivies · {data.follows.length}</h2>
          {data.follows.map((w) => (
            <section key={w.id}>
              <h3>
                {w.title} · {w.edition}
              </h3>
              <small>
                {names[w.provider]} · {w.lang} ·{" "}
                {w.auto ? "Automatique" : "Sur demande"}
              </small>
              <p role={w.failures ? "alert" : undefined}>
                {w.note} {w.failures > 0 && " · Échecs : " + w.failures}
              </p>
              <p>Prochaine vérification · {clock(w.due)}</p>
              {w.auto && w.provider !== "local" && (
                <p>Un import automatique par vérification.</p>
              )}
              {w.provider !== "local" && (
                <p>
                  À récupérer ·{" "}
                  {
                    data.releases.filter(
                      (r) =>
                        r.follow === w.id && !r.chapter && r.state !== "Prévu",
                    ).length
                  }
                </p>
              )}
              <div className="filters">
                <button onClick={() => run("check/" + w.id)}>
                  Vérifier maintenant
                </button>
                <button onClick={() => run("unfollow/" + w.id)}>
                  Arrêter le suivi
                </button>
              </div>
              <details className="discover">
                <summary>Préférences</summary>
                {form(
                  {
                    ...w,
                    lang:
                      w.edition
                        .match(/^([a-z]{2,3})(?:\s+[-·]|$)/i)?.[1]
                        .toLowerCase() || "und",
                  } as Series,
                  w.provider,
                )}
              </details>
              {data.releases
                .filter((r) => r.follow === w.id)
                .map((r) => (
                  <div className="row" key={r.ref}>
                    {r.name} · {r.state}
                    {r.chapter && openBook && (
                      <button onClick={() => openBook(r.chapter!)}>Lire</button>
                    )}
                    {r.state === "Disponible" && (
                      <button
                        onClick={() =>
                          run(
                            "check/" +
                              w.id +
                              "?ref=" +
                              encodeURIComponent(r.ref),
                          )
                        }
                      >
                        {w.provider === "local" ? "Créer le CBZ" : "Récupérer"}
                      </button>
                    )}
                  </div>
                ))}
            </section>
          ))}
          <h2>Calendrier des sorties</h2>
          {!dates.length && <p>Aucune date communiquée.</p>}
          {dates.map((r) => (
            <div className="row" key={r.follow + ":" + r.ref}>
              <time>{r.day}</time>
              {r.title} · {r.edition} · {r.name}
            </div>
          ))}
        </>
      )}
    </fieldset>
  );
}
