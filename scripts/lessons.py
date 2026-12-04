"""Keep small, evidence-backed lessons for future local Forge games."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

if __package__:
    from .pipeline import load_project
else:
    from pipeline import load_project


STORE = Path(__file__).resolve().parents[1] / ".forge" / "lessons.sqlite3"
SCHEMA = """CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY, learned TEXT NOT NULL, topic TEXT NOT NULL,
    lesson TEXT NOT NULL, game TEXT NOT NULL, evidence TEXT NOT NULL, digest TEXT NOT NULL,
    UNIQUE(topic, lesson, game, evidence, digest))"""


def record(conn, root, topic, lesson, evidence):
    if not topic.strip() or len(topic) > 100 or not lesson.strip() or len(lesson) > 1000:
        raise ValueError("Give a topic (1–100 characters) and a short lesson (1–1000 characters).")
    relative = Path(evidence)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Evidence must be a file inside this project.")
    path = root / relative
    if path != path.resolve() or not path.is_file() or not path.stat().st_size:
        raise ValueError("Use a nonempty, regular project file as evidence.")
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    with conn:
        conn.execute(SCHEMA)
        conn.execute("INSERT OR IGNORE INTO lessons(learned,topic,lesson,game,evidence,digest) VALUES(?,?,?,?,?,?)",
                     (datetime.now(timezone.utc).isoformat(timespec="seconds"), topic.strip(), lesson.strip(),
                      root.name, relative.as_posix(), digest.hexdigest()))


def search(conn, query):
    conn.row_factory = sqlite3.Row
    terms = query.lower().split()
    rows = conn.execute("SELECT * FROM lessons ORDER BY id DESC")
    return [dict(row) for row in rows if all(t in (row["topic"]+" "+row["lesson"]).lower() for t in terms)][:30]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    find = actions.add_parser("find")
    find.add_argument("query", nargs="?", default="")
    add = actions.add_parser("add")
    for field in ("project", "topic", "lesson", "evidence"):
        add.add_argument("--" + field, required=True)
    args = parser.parse_args(argv)
    try:
        for p in (STORE.parent, STORE, *[STORE.with_name(STORE.name + s) for s in ("-journal","-wal","-shm")]):
            if p.is_symlink() or (p.is_file() and p.stat().st_nlink != 1):
                raise ValueError("The lesson store must be local to the checkout.")
        if args.action == "find":
            if not STORE.exists():
                print("[]")
                return 0
            with closing(sqlite3.connect(STORE.as_uri() + "?mode=ro", uri=True)) as conn:
                print(json.dumps(search(conn, args.query), ensure_ascii=False, indent=2))
        else:
            root, _, _ = load_project(args.project)
            STORE.parent.mkdir(exist_ok=True)
            with closing(sqlite3.connect(STORE)) as conn:
                record(conn, root, args.topic, args.lesson, args.evidence)
            print("Lesson recorded in the local checkout.")
        return 0
    except (OSError, ValueError, RuntimeError, sqlite3.Error) as exc:
        print(f"Lessons: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
