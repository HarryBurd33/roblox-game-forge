#!/usr/bin/env python3
"""Install editable, original gameplay kits into a Forge project's Luau source."""
import argparse
from pathlib import Path
import tempfile
import sys

if __package__:
    from .places import owned_dir
    from .studio import project_paths, StudioError
else:
    from places import owned_dir
    from studio import project_paths, StudioError


CATALOG = {
    "shop": ("server", "ForgeShop", "Session coins, an earning station, two one-time purchases and a balance HUD."),
    "world-event": ("server", "ForgeWorldEvent", "One-off or recurring UTC event windows and replicated state."),
    "effects": ("shared", "ForgeEffects", "Two temporary effects: an expanding glow and a spray of sparks."),
    "models": ("shared", "ForgeModels", "Build a lantern, pine or waypost from scaled, tinted native parts."),
}
KITS = Path(__file__).resolve().parents[1] / "kits"


def add(project, kit):
    root, records, _ = project_paths(project)
    side, name, _ = CATALOG[kit]
    parent = owned_dir(owned_dir(root / "src") / side, create=True)
    dest = parent / name
    for sibling in parent.iterdir():
        stem = sibling.name
        if sibling.is_file() and stem.endswith(".luau"):
            stem = stem[:-5]
            for suffix in (".server", ".client"):
                if stem.endswith(suffix):
                    stem = stem[:-len(suffix)]
                    break
        if sibling.name != name and stem.casefold() == name.casefold():
            raise ValueError(f"A Studio instance at {sibling} already uses the kit name.")
    sources = {f.name: f.read_bytes() for f in (KITS / name).glob("*.luau")}
    if not sources:
        raise ValueError(f"Missing packaged Luau source for {name}.")

    def verify_existing():
        owned_dir(dest)
        for filename, data in sources.items():
            path = dest / filename
            if path.is_symlink() or not path.is_file() or path.read_bytes() != data:
                raise ValueError(f"Existing kit differs at {path}. Your project source was preserved.")
        return dest

    if dest.is_symlink() or dest.exists():
        return verify_existing()
    # Stage outside src so a simultaneous compose sees either the full kit or none of it.
    with tempfile.TemporaryDirectory(dir=records) as temp:
        package = Path(temp) / name
        package.mkdir()
        for filename, data in sources.items():
            (package / filename).write_bytes(data)
        try:
            package.rename(dest)
        except OSError:
            if dest.is_dir():
                return verify_existing()
            raise
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    install = commands.add_parser("add")
    install.add_argument("--kit", required=True, choices=CATALOG)
    install.add_argument("--project", required=True)
    args = parser.parse_args(argv)
    if args.command == "list":
        for name, (_, _, description) in CATALOG.items():
            print(f"{name:12} {description}")
        return 0
    try:
        print(f"Kit source ready at {add(args.project, args.kit)}")
        return 0
    except (StudioError, ValueError, OSError) as exc:
        print(f"Kits: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
