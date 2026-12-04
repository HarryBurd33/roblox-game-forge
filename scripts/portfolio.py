"""Show the current production stage across local Forge games."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys

if __package__:
    from . import pipeline
else:
    import pipeline


def projects_at(folder):
    for project in sorted(folder.iterdir()):
        if project.is_symlink() or not project.is_dir() or not (project / "game-forge").is_dir():
            continue
        try:
            root, records, _ = pipeline.load_project(project)
            db = pipeline.load_events(records)
            if db is None:
                events = []
            else:
                with closing(db):
                    events = pipeline.all_events(db)
            stages, _ = pipeline.current_view(root, events)
            available = pipeline.next_actions(stages)
            yield {"project": project.name, "next": available[0] if available else None,
                   "accepted": [key for key, stage in stages.items() if stage["status"] == "accepted"],
                   "stale": [key for key, stage in stages.items() if stage["status"] == "stale"]}
        except (OSError, ValueError, RuntimeError, sqlite3.Error, pipeline.StudioError) as error:
            yield {"project": project.name, "error": str(error)}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--games", type=Path, default=Path(__file__).resolve().parents[1] / "games")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    if args.games.is_symlink() or not args.games.is_dir():
        p.error("Choose an existing local games directory.")
    rows = list(projects_at(args.games))
    if args.json:
        print(json.dumps(rows, indent=2))
    elif rows:
        for row in rows:
            print(f"{row['project']}: {row.get('error') or row['next'] or 'reviewed playable'}")
    else:
        print("No Forge games in this directory.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
