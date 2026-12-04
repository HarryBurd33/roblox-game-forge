#!/usr/bin/env python3
"""Install the Roblox Forge Codex skill for this user and link it to this checkout."""
import argparse
from datetime import datetime, timezone
import filecmp
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from uuid import uuid4

REPO = Path(__file__).resolve().parents[1]
NAME = "roblox-game-forge"
LOCATOR = "tooling.local.json"


def files_at(root):
    entries = list(root.rglob("*"))
    if any(entry.is_symlink() for entry in entries):
        raise ValueError(f"Skill contains a symbolic link. Inspect it first: {root}")
    return {entry.relative_to(root) for entry in entries if entry.is_file()}


def same_tree(left, right):
    paths = files_at(left)
    return paths == files_at(right) and all(filecmp.cmp(left / p, right / p, shallow=False) for p in paths)


def install(home, upgrade):
    source = REPO / "skills" / NAME
    files_at(source)
    skill_root = home / "skills"
    skill_root.mkdir(parents=True, exist_ok=True)
    target = skill_root / NAME
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        raise ValueError(f"Existing skill path needs manual inspection: {target}")
    lock = home / ("." + NAME + "-install.lock")
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError(f"Another installation may be active. Inspect {lock} before retrying.") from None
    try:
        with tempfile.TemporaryDirectory(dir=home) as temp:
            staged = Path(temp) / NAME
            shutil.copytree(source, staged)
            (staged / LOCATOR).write_text(json.dumps({"repository": str(REPO)}, indent=2) + "\n", encoding="utf8")
            if target.exists() and same_tree(staged, target):
                return {"status": "already installed", "skill": str(target)}
            backup = None
            if target.exists():
                if not upgrade:
                    raise ValueError("An existing skill differs. Use --upgrade to preserve it in a backup and install this version.")
                stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                backup = home / "skill-backups" / f"{NAME}-{stamp}-{uuid4().hex[:8]}"
                backup.parent.mkdir(exist_ok=True)
                target.rename(backup)
            try:
                staged.rename(target)
            except OSError:
                if backup is not None and not target.exists():
                    backup.rename(target)
                raise
            if not json.loads((target / LOCATOR).read_text(encoding="utf8"))["repository"] == str(REPO):
                raise OSError("Installed checkout locator failed verification.")
            return {"status": "installed", "skill": str(target), "backup": str(backup) if backup else None}
    finally:
        lock.rmdir()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex-home", type=Path, default=Path(os.getenv("CODEX_HOME") or (Path.home() / ".codex")))
    parser.add_argument("--upgrade", action="store_true", help="Back up the previous user-level skill before replacement.")
    args = parser.parse_args()
    try:
        print(json.dumps(install(args.codex_home.expanduser().absolute(), args.upgrade), indent=2))
    except (OSError, ValueError) as exc:
        print(f"Install failed: {exc}", file=sys.stderr)
        sys.exit(1)
