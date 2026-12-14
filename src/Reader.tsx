import { useEffect, useRef, useState } from "react";
import type { Chapter } from "./App";
import { request } from "./api";

export default function Reader({
  book,
  close,
}: {
  book: Chapter;
  close: () => void;
}) {
  const [mode, change] = useState(localStorage.mode || "simple"),
    [rtl, reverse] = useState(localStorage.rtl !== "false");
  const [total, set] = useState(0),
    [page, move] = useState(book.page || 1),
    [error, fail] = useState("");
  const area = useRef<HTMLDivElement>(null);
  const pending = useRef(Promise.resolve());
  const double = mode === "double",
    vertical = mode === "vertical",
    step = double ? 2 : 1;
  const next = () => move((p) => (p + step <= total ? p + step : p));
  const prev = () => move((p) => Math.max(1, p - step));
  const exit = () => pending.current.finally(close);
  useEffect(() => {
    request("read/" + book.id)
      .then((d) => {
        set(d.total);
        move((p) => Math.min(p, d.total));
      })
      .catch((e) => fail(e.message));
  }, [book.id]);
  useEffect(() => {
    if (!total) return;
    pending.current = pending.current
      .then(() => request("position", { id: book.id, page }))
      .catch(() => fail("Progression non enregistrée"));
  }, [page, total, book.id]);
  useEffect(() => {
    function keys(e: KeyboardEvent) {
      if (e.key === "Escape") exit();
      if ((e.target as HTMLElement).matches("input,select")) return;
      if (e.key === "ArrowRight") (rtl ? prev : next)();
      if (e.key === "ArrowLeft") (rtl ? next : prev)();
    }
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  });
  useEffect(() => {
    const el = area.current;
    if (!el || !total) return;
    if (!vertical) {
      el.scrollTop = 0;
      return;
    }
    el.children[page - 1]?.scrollIntoView();
    const track = () => {
      const center = el.getBoundingClientRect().top + el.clientHeight / 2;
      const i = Array.from(el.children).findIndex(
        (child) => child.getBoundingClientRect().bottom >= center,
      );
      if (i >= 0) move(i + 1);
    };
    el.addEventListener("scroll", track);
    return () => el.removeEventListener("scroll", track);
  }, [mode, total]);
  function jump(n: number) {
    move(n);
    if (vertical) area.current?.children[n - 1]?.scrollIntoView();
  }
  return (
    <div className="reader" role="dialog" aria-label="Lecteur">
      <header>
        <button onClick={exit}>← Fermer</button>
        <b>
          {book.title} · {book.name}
        </b>
        <select
          aria-label="Mode de lecture"
          value={mode}
          onChange={(e) => change((localStorage.mode = e.target.value))}
        >
          <option value="simple">Page par page</option>
          <option value="double">Double page</option>
          <option value="vertical">Défilement vertical</option>
        </select>
        <label>
          <input
            type="checkbox"
            checked={rtl}
            onChange={() => {
              localStorage.rtl = String(!rtl);
              reverse(!rtl);
            }}
          />{" "}
          De droite à gauche
        </label>
      </header>
      {error && <p role="alert">{error}</p>}
      <div
        className={vertical ? "strip" : "spread"}
        ref={area}
        dir={rtl ? "rtl" : "ltr"}
      >
        {(vertical
          ? Array.from({ length: total }, (_, i) => i + 1)
          : [page, ...(double && page < total ? [page + 1] : [])]
        ).map(
          (n) =>
            total > 0 && (
              <img
                key={n}
                loading={vertical ? "lazy" : "eager"}
                alt={"Page " + n}
                src={"/api/read/" + book.id + "/" + n}
                onError={() => fail("Page " + n + " illisible")}
              />
            ),
        )}
      </div>
      {total > 0 && (
        <footer>
          <button
            disabled={page <= 1}
            onClick={() => jump(Math.max(1, page - step))}
          >
            Précédente
          </button>
          <input
            aria-label="Page"
            type="range"
            min="1"
            max={total}
            value={page}
            onChange={(e) => jump(+e.target.value)}
          />
          {page} / {total}
          <button
            disabled={page + step > total}
            onClick={() => jump(page + step)}
          >
            Suivante
          </button>
        </footer>
      )}
    </div>
  );
}
