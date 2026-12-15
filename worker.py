import errno
import os

from archive import create
from db import db


class Cancelled(Exception):
    pass


def recover():
    with db() as c:
        c.execute("update jobs set status='queued',progress=0 where status='running'")
        c.execute("update jobs set status='cancelled' where status='cancelling'")


def enqueue(ids):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        for key in dict.fromkeys(ids):
            if not c.execute(
                "select 1 from chapters where id=? and available", (key,)
            ).fetchone():
                raise ValueError
            c.execute(
                """insert into jobs(chapter) values(?) on conflict(chapter) do update set
   status='queued',progress=0,error=null,retry_at=0,attempts=0 where status in ('cancelled','failed')""",
                (key,),
            )


def cancel(ids):
    with db() as c:
        c.executemany(
            """update jobs set status=case status when 'running' then 'cancelling' else 'cancelled' end
  where chapter=? and status in ('running','queued')""",
            [(key,) for key in ids],
        )


def step():
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        job = c.execute(
            "select jobs.id,chapter,path,title,edition,name,volume,members,attempts from jobs join chapters on chapters.id=chapter where status='queued' and retry_at<=unixepoch() order by jobs.id limit 1"
        ).fetchone()
        if not job:
            return False
        key = job["id"]
        c.execute(
            "update jobs set status='running',error=null,retry_at=0 where id=?", (key,)
        )

    def progress(value):
        with db() as c:
            if not c.execute(
                "update jobs set progress=? where id=? and status='running'",
                (value, key),
            ).rowcount:
                raise Cancelled

    def publish(temp, target):
        with db() as c:
            c.execute("BEGIN IMMEDIATE")
            if not c.execute(
                "update jobs set status='done',progress=100,output=? where id=? and status='running'",
                ("cbz/" + target.name, key),
            ).rowcount:
                raise Cancelled
            # No overwrite. Recover an identical file if interrupted after link and before commit.
            try:
                if os.name != "nt" and os.getenv("EXPORT_READERS") == "1":
                    temp.chmod(0o640)
                if os.name == "nt":
                    os.rename(temp, target)  # Windows refuses existing targets
                else:
                    os.link(temp, target)
            except FileExistsError:
                from hashlib import file_digest

                from providers import safe

                if not safe(target) or not target.is_file():
                    raise
                with temp.open("rb") as a, target.open("rb") as b:
                    if (
                        file_digest(a, "sha256").digest()
                        != file_digest(b, "sha256").digest()
                    ):
                        raise

    try:
        create(job, progress, publish)
    except Exception as e:
        import logging

        logging.getLogger(__name__).debug("Job %s", key, exc_info=True)
        message = (
            "Fichier inaccessible ou espace insuffisant"
            if isinstance(e, OSError)
            else "Archive ou image invalide, vide ou hors limites"
        )
        with db() as c:
            if (
                isinstance(e, OSError)
                and e.errno
                in {errno.EBUSY, errno.EAGAIN, errno.ETIMEDOUT, errno.ENOSPC, errno.EIO}
                and job["attempts"] < 3
            ):
                delay = (60, 300, 900)[job["attempts"]]
                if c.execute(
                    "update jobs set status='queued',retry_at=unixepoch()+?,attempts=attempts+1,error=? where id=? and status='running'",
                    (
                        delay,
                        f"Erreur temporaire, nouvelle tentative dans {delay // 60} min",
                        key,
                    ),
                ).rowcount:
                    return True
            c.execute(
                """update jobs set status=case when status='cancelling' then 'cancelled' else 'failed' end,
   error=case when status='cancelling' then null else ? end where id=? and status!='done'""",
                (message, key),
            )
    else:
        from exports import refresh

        refresh(job["chapter"])
    return True


def run(stop):
    while not stop.is_set():
        if not step():
            stop.wait(0.8)
