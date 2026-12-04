#!/usr/bin/env python3
"""Install editable, original gameplay kits into a Forge project's Luau source."""
import argparse
import os
import re
import json
from pathlib import Path
import tempfile
import sys

if __package__:
    from . import monetization
    from .places import instance_name, kit_folders, owned_dir
    from .studio import project_paths, StudioError
else:
    import monetization
    from places import instance_name, kit_folders, owned_dir
    from studio import project_paths, StudioError


CATALOG = {
    "pass-pads": ("kits", "ForgePassPads", "Inspect a selected pass at a physical pad and use its Studio test checkout."),
    "spin-wheel": ("kits", "ForgeSpinWheel", "A free weighted prize wheel with server-awarded session rewards."),
    "codes": ("kits", "ForgeCodes", "A code-entry station with server-validated, once-per-session rewards."),
    "shop": ("server", "ForgeShop", "Session coins, an earning station, two one-time purchases and a balance HUD."),
    "world-event": ("server", "ForgeWorldEvent", "One-off or recurring UTC event windows and replicated state."),
    "effects": ("shared", "ForgeEffects", "Two temporary effects: an expanding glow and a spray of sparks."),
    "models": ("shared", "ForgeModels", "Build a lantern, pine or waypost from scaled, tinted native parts."),
}
KITS = Path(__file__).resolve().parents[1] / "kits"


def check_name(parent, name, existing=False):
    if not os.path.lexists(parent):
        return
    for sibling in owned_dir(parent).iterdir():
        if sibling.is_file() and not sibling.name.endswith(".luau"):
            continue
        if existing and sibling.name == name:
            continue
        if instance_name(sibling).casefold() == name.casefold():
            raise ValueError(f"A Studio instance at {sibling} already uses the kit name.")


def add(project, kit):
    root, records, _ = project_paths(project)
    side, name, _ = CATALOG[kit]
    src = owned_dir(root / "src")
    parent = owned_dir(src / side, create=True)
    dest = parent / name
    check_name(parent, name, existing=True)
    packaged = owned_dir(KITS / name)
    sources = {}
    for path in packaged.rglob("*.luau"):
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Expected an ordinary packaged kit source: {path}")
        sources[path.relative_to(packaged)] = path.read_bytes()
    if not sources:
        raise ValueError(f"Missing packaged Luau source for {name}.")
    if side == "kits":
        for context in {relative.parts[0] for relative in sources}:
            if context not in {"server", "client", "shared"}:
                raise ValueError(f"Invalid packaged source context {context}.")
            check_name(src / context, name)
    else:
        # A project may contain a manually named cross-service kit as well.
        for cross in kit_folders(src):
            if cross.name.casefold() == name.casefold() and os.path.lexists(cross / side):
                raise ValueError(f"The cross-service kit at {cross} already uses the kit name.")

    def verify_existing():
        owned_dir(dest)
        for filename, data in sources.items():
            path = dest / filename
            if path.resolve() != path or not path.is_file() or path.read_bytes() != data:
                raise ValueError(f"Existing kit differs at {path}. Your project source was preserved.")
        return dest

    if dest.is_symlink() or dest.exists():
        return verify_existing()
    # Stage outside src so a simultaneous compose sees either the full kit or none of it.
    with tempfile.TemporaryDirectory(dir=records) as temp:
        package = Path(temp) / name
        package.mkdir()
        for filename, data in sources.items():
            target = package / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        try:
            package.rename(dest)
        except OSError:
            if dest.is_dir():
                return verify_existing()
            raise
    return dest


# These are discovery cues. The author still checks the brief and gameplay loop.
FIT = {
    "pass-pads": (r"\b(?:game[ -]?pass(?:es)?|pass(?:es)?) (?:showcases?|pads?|displays?|kiosks?|stations?)\b|"
                  r"\b(?:vip|perk) (?:showcases?|pads?|kiosks?|displays?)\b",
                  "A physical display lets players inspect a selected pass and its perk."),
    "spin-wheel": (r"\b(?:spin[ -]?(?:the[ -]?)?wheel|prize wheel|wheel of (?:prizes|fortune)|wheel spins?)s?\b",
                   "A free spin fits an optional reward or fairground activity."),
    "codes": (r"\b(?:(?:promo(?:tional)?|redeemable|reward|gift|community|event) codes?|code redemption|"
              r"redeem(?:ing)? (?:a |the )?(?:secret )?codes?|codes? (?:system|station|kiosk))\b",
              "Players can claim a named promotion or event reward once."),
}


def suggestions(idea, requirements=()):
    brief, free_only, excluded = monetization.purchase_constraints(idea, requirements)
    # A fresh request can follow "and", while a bare list can share its negation.
    clauses = re.split(r"[,;.!?\n]|\b(?:but|instead)\b|\band\s+(?=(?:a|an|add|include|offer|use)\b)", brief)
    exclusions = {
        "pass-pads": r"(?:game[ -]?pass(?:es)?|pass pads?)",
        "spin-wheel": r"(?:(?:spin|prize) wheels?|random(?:ized)? rewards?|wheels?)",
        "codes": r"(?:(?:(?:gift|promo|event|reward) )?codes?|code redemption)",
    }
    matches = []
    for name, (pattern, reason) in FIT.items():
        if name == "pass-pads" and (free_only or "pass" in excluded):
            continue
        if re.search(r"\b(?:no|without|skip|omit|exclude)\s+" + exclusions[name] + r"\b", brief):
            continue
        present, disabled = False, False
        for clause in clauses:
            for match in re.finditer(pattern, clause):
                present = True
                before = clause[:match.start()]
                if (re.search(r"\b(?:no|without|exclude|skip|avoid|omit|never|not|don't|don’t)\b(?:[- \w]{0,42})$", before)
                        or re.match(r"\s+(?:disabled|forbidden|excluded)\b", clause[match.end():])):
                    disabled = True
        if present and not disabled:
            matches.append({"kit": name, "reason": reason})
    return matches


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    recommend = commands.add_parser("suggest", help="Find optional kits that fit the wording of a brief")
    source = recommend.add_mutually_exclusive_group(required=True)
    source.add_argument("--idea")
    source.add_argument("--project")
    install = commands.add_parser("add")
    install.add_argument("--kit", required=True, choices=CATALOG)
    install.add_argument("--project", required=True)
    args = parser.parse_args(argv)
    if args.command == "list":
        for name, (_, _, description) in CATALOG.items():
            print(f"{name:12} {description}")
        return 0
    try:
        if args.command == "suggest":
            idea, requirements = args.idea, []
            if args.project:
                _, _, intake = project_paths(args.project)
                idea, requirements = intake["idea"], intake["requirements"]
            print(json.dumps(suggestions(idea, requirements), ensure_ascii=False, indent=2))
            return 0
        print(f"Kit source ready at {add(args.project, args.kit)}")
        return 0
    except (StudioError, ValueError, OSError) as exc:
        print(f"Kits: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
