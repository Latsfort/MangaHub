import { useState, useEffect } from "react";
import { request } from "./api";
export type RecordData = {
  provider: string;
  key: string;
  title: string;
  aliases?: string[];
  cover?: string;
  summary?: string;
  authors?: string[];
  genres?: string[];
  languages?: string[];
  status?: string;
  warning?: string;
  rights?: string;
  editions?: number;
  translations?: {
    title: string;
    languages: string[];
    publisher: string;
    isbn: string;
  }[];
};
export function Detail({ item: r }: { item: RecordData }) {
  return (
    <div>
      <small>
        {r.provider} · {r.rights || r.status || "Notice"}
      </small>
      <h3>{r.title}</h3>
      <p>
        {r.authors?.join(", ")} {r.genres?.join(" · ")}
      </p>
      {r.editions && (
        <p>
          {r.editions} éditions · {r.languages?.join(", ")}
        </p>
      )}
      <p>{r.aliases?.join(" · ")}</p>
      {r.translations?.length ? (
        <details>
          <summary>Éditions et traductions</summary>
          {r.translations.map((t, i) => (
            <p key={i}>
              {t.title} · {t.languages.join(", ")} · {t.publisher} {t.isbn}
            </p>
          ))}
        </details>
      ) : null}
      <details>
        <summary>Synopsis</summary>
        {r.summary || "Non renseigné"}
      </details>
      {r.warning && <p role="alert">{r.warning}</p>}
    </div>
  );
}
export function Sources() {
  const [states, set] = useState<Record<string, string>>({});
  useEffect(() => {
    request("sources")
      .then(set)
      .catch(() => set({ API: "Indisponible" }));
  }, []);
  return (
    <section>
      <h2>Catalogues externes</h2>
      <p>Kitsu, Open Library et Jikan · notices et couvertures uniquement.</p>
      <p>
        The Met · import des planches déclarées du domaine public. Le musée peut
        ne proposer que des extraits.
      </p>
      {Object.entries(states).map(([k, v]) => (
        <p key={k}>
          {k} · {v}
        </p>
      ))}
    </section>
  );
}
export function Discover({
  title,
  refresh,
}: {
  title: string;
  refresh: () => void;
}) {
  const [query, search] = useState(title),
    [provider, choose] = useState("kitsu"),
    [results, set] = useState<RecordData[]>(),
    [msg, show] = useState(""),
    [busy, lock] = useState(false),
    [aliases, alias] = useState("");
  async function run(item?: RecordData) {
    lock(true);
    show("");
    try {
      if (!item) {
        set(undefined);
        set(
          await request(
            "discover?provider=" +
              provider +
              "&q=" +
              encodeURIComponent(query.trim()),
          ),
        );
      } else {
        const met = item.provider === "met";
        if (met && !title) await request("collect/" + item.key.slice(4), {});
        else
          await request("metadata", {
            title,
            key: item.key,
            aliases: aliases
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean),
          });
        show(
          met && !title
            ? "Planches importées dans la bibliothèque."
            : "Notice enregistrée.",
        );
        refresh();
      }
    } catch (e) {
      show((e as Error).message);
    } finally {
      lock(false);
    }
  }
  return (
    <details className="discover" open={!title}>
      <summary>
        {title
          ? "Associer une notice et une couverture"
          : "Explorer les catalogues externes"}
      </summary>
      <form
        className="row"
        onSubmit={(e) => {
          e.preventDefault();
          run();
        }}
      >
        <select
          aria-label="Catalogue"
          disabled={busy}
          value={provider}
          onChange={(e) => {
            choose(e.target.value);
            set(undefined);
            show("");
          }}
        >
          <option value="kitsu">Kitsu</option>
          <option value="open">Open Library</option>
          <option value="jikan">Jikan</option>
          <option value="met">The Met · CC0</option>
        </select>
        <input
          required
          placeholder="Titre, auteur…"
          aria-label="Recherche externe"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        <button disabled={busy || !query.trim()}>Rechercher</button>
      </form>
      {title && (
        <input
          placeholder="Autres titres FR, EN, JP…"
          aria-label="Titres séparés par des virgules"
          value={aliases}
          onChange={(e) => alias(e.target.value)}
        />
      )}
      <p role="status">
        {busy
          ? "Source contactée…"
          : msg || (results?.length === 0 && "Aucun résultat disponible.")}
      </p>
      {results?.map((r) => (
        <section key={r.key}>
          <Detail item={r} />
          {(title || r.provider === "met") && (
            <button disabled={busy} onClick={() => run(r)}>
              {title ? "Associer à cette série" : "Importer les planches CC0"}
            </button>
          )}
        </section>
      ))}
    </details>
  );
}
