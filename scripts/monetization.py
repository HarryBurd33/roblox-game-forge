"""Draft or report local, optional Robux offers for a Forge project."""

import argparse
import json
import re
import sys
from typing import NamedTuple

if __package__:
    from .places import new_file
else:
    from places import new_file


PLAN_FILE = "monetization.json"
PASS = "pass"
PRODUCT = "developer_product"
KINDS = (PASS, PRODUCT)
REFERENCES = {
    "Roblox monetization guidance": "https://create.roblox.com/docs/production/monetization",
    "Passes": "https://create.roblox.com/docs/production/monetization/passes",
    "Developer products": "https://create.roblox.com/docs/production/monetization/developer-products",
    "Player data and purchasing": "https://create.roblox.com/docs/cloud-services/data-stores/player-data-purchasing",
    "Regional pricing": "https://create.roblox.com/docs/production/monetization/regional-pricing",
    "Paid random items": "https://create.roblox.com/docs/production/monetization/paid-random-items",
}


class Theme(NamedTuple):
    name: str
    keywords: str
    outfit: str
    portraits: str
    celebration: str
    flair: str


THEMES = (
    Theme("Ghost hunt", "ghost ghosts haunt haunted paranormal exorcism spooky", "Spirit Investigator",
          "Ectoplasm Album", "Lantern Flicker", "Spectral Wallpaper"),
    Theme("Spaceflight", "space spacecraft spaceship astronaut astronauts orbital orbit lunar galaxy mars satellite rocket",
          "Mission Patch", "Orbital Postcard", "Comet Confetti", "Starfield Wallpaper"),
    Theme("Fishing and diving", "fish fishing angler underwater scuba diving ocean reef coral submarine",
          "Reef Explorer", "Tidepool Album", "Bubble Burst", "Ripple Wallpaper"),
    Theme("Delivery and travel", "delivery deliveries deliver courier couriers parcel parcels railway train trains ferry bus taxi",
          "Route Crew", "Route Postcard", "Dispatch Stamp", "Timetable Wallpaper"),
    Theme("Cooking and cafés", "cafe café coffee bakery baker baking food restaurant chef chefs cook cooking culinary pizza barista",
          "Kitchen Crew", "Tasting Menu Album", "Kitchen Bell", "Recipe Card Wallpaper"),
    Theme("Gardening and farming", "garden gardens gardening farm farming harvest crops flowers orchard beekeeping greenhouse",
          "Garden Keeper", "Field Guide Album", "Petal Shower", "Seed Packet Wallpaper"),
    Theme("Racing and motorsports", "race racing racer racers kart karts drift drifting motorsport rally car cars circuit",
          "Pit Crew", "Finish Line Album", "Checkered Confetti", "Pit Board Wallpaper"),
    Theme("Obstacle courses", "obby parkour obstacle jumping platformer climbing checkpoints",
          "Summit Scout", "Summit Album", "Peak Pennants", "Trail Map Wallpaper"),
    Theme("Mystery and puzzles", "puzzle puzzles detective mystery riddles riddle escape clues investigation clue",
          "Case Investigator", "Case File Album", "Clue Stamp", "Evidence Board Wallpaper"),
    Theme("Robots and factories", "robot robots factory factories assembly workshop machines mechs automation",
          "Workshop Crew", "Blueprint Album", "Gear Sparkle", "Blueprint Wallpaper"),
    Theme("Animals and care", "pet pets animal animals veterinary vet zoo sanctuary wildlife rescue",
          "Care Crew", "Field Journal Album", "Paw Prints", "Care Journal Wallpaper"),
    Theme("Fantasy and magic", "magic wizard wizards alchemy potion potions spell spells dragon dragons medieval kingdom",
          "Guild Apprentice", "Spellbook Album", "Rune Flourish", "Parchment Wallpaper"),
    Theme("Music and performance", "music rhythm musicians concert concerts instruments orchestra band dance singing",
          "Stage Crew", "Backstage Album", "Curtain Confetti", "Set List Wallpaper"),
    Theme("Building and decorating", "decorate decorating build builder building housing town city furniture tycoon",
          "Design Studio", "Showcase Album", "Room Reveal", "Swatch Board Wallpaper"),
    Theme("Sports and team play", "football soccer basketball baseball hockey volleyball tennis skate skating sports stadium",
          "Practice Squad", "Team Album", "Pennant Confetti", "Scorecard Wallpaper"),
)

FREE_ONLY = (
    r"\b(?:free[ -]only|moneti[sz]ation[ -]free|non[ -]?moneti[sz]ed)\b",
    r"\b(?:fully|completely|entirely|100\s*%)\s*free\b(?!\s+(?:assets?|tools?|software|resources?|models?|art|audio|music|textures?))",
    r"\b(?:no|zero|without|(?:do not|don't|don’t|never) (?:add|include|use))\s+"
    r"(?:real[ -]money\s+|in[ -]game\s+|optional\s+)*"
    r"(?:moneti[sz]ation|micro[ -]?transactions?|purchases?|payments?|paid\s+(?:features?|items?|offers?|content|extras?|options?)|"
    r"(?:robux|purchase|payment)\s+(?:prompts?|purchases?|shops?|sales?|offers?))\b",
    r"\b(?:no|zero|without)\s+robux\b(?!\s+(?:advantages?|boosts?|paywall|random))",
    r"\b(?:do not|don't|don’t|never)\s+moneti[sz]e\b|\b(?:skip|disable|avoid)\s+moneti[sz]ation\b",
    r"\b(?:must|should)\s+(?:remain|stay|be)\s+(?:entirely\s+|completely\s+|100\s*%\s*)?free\b(?![ -]to[ -]play)",
    r"\b(?:everything|all (?:content|items|features|rewards))\s+(?:(?:must|should|will)\s+be\s+|(?:is|are)\s+)free\b",
)
KIND_EXCLUSIONS = {
    PASS: (r"\b(?:no|without|zero)\s+(?:(?:paid|robux)\s+)?(?:game[ -]?)?passes?\b|\bdeveloper products? only\b|"
           r"\b(?:no|without|zero)\s+developer products?\s+(?:or|and)\s+(?:game[ -]?)?passes?\b"),
    PRODUCT: (r"\b(?:no|without|zero)\s+(?:paid\s+|robux\s+)?(?:developer products?|"
              r"(?:repeat(?:able)?|recurring|consumable) purchases?|consumables?)\b|\b(?:game[ -]?)?passes? only\b|"
              r"\b(?:no|without|zero)\s+(?:game[ -]?)?passes?\s+(?:or|and)\s+developer products?\b"),
}
FEATURE_EXCLUSIONS = {
    "outfit": r"\b(?:no|without)\s+(?:avatar|character)\s+(?:customi[sz]ation|outfits?|skins?)\b",
    "photo-frames": r"\b(?:no|without)\s+(?:photo(?:graphy)? modes?|photos?|portraits?|camera controls?)\b",
    "profile-card": r"\b(?:no|without)\s+(?:player )?(?:profiles?|profile cards?|player names?)\b",
    "celebration": r"\b(?:no|without)\s+(?:celebrations?|animations?|particles?(?: effects?)?|visual effects?|flashing)\b",
    "wallpaper": r"\b(?:no|without)\s+(?:custom (?:menus?|wallpapers?)|(?:cosmetic )?wallpapers?)\b",
    "soundtrack": r"\b(?:no|without)\s+(?:music|audio|sound(?:tracks?)?)\b",
}
NO_COSMETICS = r"\b(?:no|without)\s+(?:(?:paid|robux)\s+)?(?:cosmetics?|cosmetic (?:content|items?|offers?))\b"
FALLBACK_SKIP = set(("a an and as about at be before between by for from game games home in into is it of on or "
                     "player players roblox that the their then they this through to until where while with you your").split())
FALLBACK_LEAD_INS = set(("adventurous beautiful big build calm carry chase collect cozy create cute design discover "
                         "explore find follow forgotten gather gentle guide help hidden lead little look lost make "
                         "mysterious play quiet restore retrieve run scattered set small tiny use wander").split())

DESIGN_REVIEW = (
    "Review the brief, actual mechanics, free rewards and available assets. Replace candidate names and art with "
    "details from the playable game and drop ideas that conflict with the design. Treat these prices as samples.",
    "Keep the core loop, progression, competitive outcomes and access to friends available to free players. "
    "Preserve earned rewards and leave every proposed purchase optional.",
    "Describe the exact reward, quantity, duration and whether it can be bought again. Open a Roblox purchase "
    "prompt only from a clearly labeled player-selected shop action. Keep cancel and close available.",
    "Use fixed outcomes. Check current Roblox promotion and per-player eligibility rules before release. "
    "Avoid paid random rewards, purchase pressure and false scarcity.",
    "Get a fresh player-specific price from MarketplaceService before rendering it in the shop. Disable the "
    "purchase control if price or eligibility cannot be verified.",
    "Verify pass privileges on the server. For runtime access check active ownership when access is used. "
    "If a design needs a permanent grant, confirm actual ownership with GetPassOwnershipAsync().Owned.",
    "Grant developer products through server-side ProcessReceipt. Persist the benefit and processed PurchaseId "
    "together, acknowledge only durable success, and exercise duplicate, retry and rejoin behavior.",
)


def select_theme(idea):
    tokens = set(re.findall(r"[^\W_]+", idea.casefold()))
    best = max(THEMES, key=lambda theme: len(tokens.intersection(theme.keywords.split())))
    if tokens.intersection(best.keywords.split()):
        return best
    excerpt = " ".join(idea.split())
    if len(excerpt) > 80:
        excerpt = excerpt[:77].rsplit(" ", 1)[0] or excerpt[:77]
        excerpt += "…"
    # Keep one short phrase. Joining keywords from either side of a preposition
    # or sentence boundary can turn an instruction into an awkward item name.
    subject = []
    words = re.findall(r"[^\W\d_]+|[^\w\s]", excerpt.casefold())
    for index, word in enumerate(words):
        if word in FALLBACK_SKIP or not word.isalpha():
            if subject:
                break
            continue
        # An unfamiliar opening verb can introduce its object with an article,
        # as in "untangle a silver thread".
        introduces_object = index + 1 < len(words) and words[index + 1] in {"a", "an", "the"}
        if not subject and (word in FALLBACK_LEAD_INS or introduces_object):
            continue
        subject.append(word)
        if len(subject) == 2:
            break
    prefix = " ".join(subject)[:36].title() or "Signature"
    return Theme(excerpt, "", prefix, f"{prefix} Album", f"{prefix} Flourish", f"{prefix} Wallpaper")


def purchase_constraints(idea, requirements):
    if not isinstance(idea, str) or not idea.strip():
        raise ValueError("A nonempty game idea is required.")
    requirement_texts = [entry["criterion"] if isinstance(entry, dict) else entry for entry in requirements]
    brief = "\n".join([idea, *requirement_texts]).casefold()
    free_only = any(re.search(pattern, brief) for pattern in FREE_ONLY)
    excluded_kinds = {kind for kind, pattern in KIND_EXCLUSIONS.items() if re.search(pattern, brief)}
    free_only = free_only or len(excluded_kinds) == len(KINDS)
    return brief, free_only, excluded_kinds


def draft_for_idea(idea: str, requirements=()) -> dict:
    """Build deterministic suggestions from the idea and frozen criteria or strings."""
    brief, free_only, excluded_kinds = purchase_constraints(idea, requirements)
    no_cosmetics = bool(re.search(NO_COSMETICS, brief))
    theme = select_theme(idea)
    candidates = [
        ("outfit", PASS, f"{theme.outfit} Outfit Pass", 59,
         "Unlock one matching jacket and badge as cosmetic equip options while the pass is active.",
         "Keep the starter look and all gameplay-earned outfits available for free."),
        ("photo-frames", PASS, f"{theme.portraits} Pass", 89,
         "Unlock one daytime-themed frame and one nighttime-themed frame for optional screenshots while the pass is active.",
         "Keep the plain frame and every screenshot location available for free."),
        ("profile-card", PASS, f"{theme.outfit} Profile Pass", 39,
         "Unlock three border colors and one themed emblem for the player's in-game profile card while the pass is active.",
         "Keep the default profile card and every gameplay-earned emblem available for free."),
        ("celebration", PRODUCT, f"{theme.celebration} Token", 19,
         f"Credit one saved token per purchase. Redeem it for a three-second {theme.celebration.lower()} "
         "celebration visible only to the buyer.",
         "Keep the standard celebration and all completion rewards available for free."),
        ("wallpaper", PRODUCT, f"{theme.flair} Ticket", 25,
         f"Credit one saved ticket per purchase. Redeem it to apply the {theme.flair.lower()} to the player's "
         "own menu for one play session, starting at redemption.",
         "Keep the same menu functions and the default theme available for free."),
        ("soundtrack", PRODUCT, f"{theme.portraits} Music Ticket", 29,
         "Credit one saved ticket per purchase. Redeem it to hear one alternate ambient instrumental in a personal "
         "music player for ten minutes or until leaving the session, whichever comes first.",
         "Keep the standard soundtrack, mute control and all gameplay audio cues available for free."),
    ]
    offers = [
        {"id": offer_id, "kind": kind, "name": name, "benefit": benefit, "sample_price_robux": price,
         "free_player_access": free_access}
        for offer_id, kind, name, price, benefit, free_access in candidates
        if not free_only and not no_cosmetics and kind not in excluded_kinds
        and not re.search(FEATURE_EXCLUSIONS[offer_id], brief)
    ]
    return {
        "schema_version": 1,
        "status": "free_only" if free_only else "draft",
        "idea": idea,
        "theme": theme.name,
        "offers": offers,
        "review": list(DESIGN_REVIEW) if offers else [
            "Keep the recorded design constraints in force. Review the frozen brief before changing this plan."
        ],
        "references": dict(REFERENCES),
    }


def validate_draft(data):
    """Check the editable local draft schema and return the same data on success."""
    header = {"schema_version", "status", "idea", "theme", "offers", "review", "references"}
    if not isinstance(data, dict) or data.keys() != header:
        raise ValueError(f"Expected the fields of a local {PLAN_FILE} draft.")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Unsupported monetization draft schema version.")
    if data["status"] not in ("draft", "free_only"):
        raise ValueError("Status must be draft or free_only.")
    if not all(nonempty_text(data[field]) for field in ("idea", "theme")):
        raise ValueError("Idea and theme must contain text.")
    if not isinstance(data["review"], list) or not all(map(nonempty_text, data["review"])):
        raise ValueError("Review must be a list of text notes.")
    references = data["references"]
    if not isinstance(references, dict) or not all(
        nonempty_text(label) and nonempty_text(url) and url.startswith("https://")
        for label, url in references.items()
    ):
        raise ValueError("References must map labels to HTTPS URLs.")
    offers = data["offers"]
    if not isinstance(offers, list) or (data["status"] == "free_only" and offers):
        raise ValueError("Offers must be a list and must be empty in a free-only plan.")
    offer_fields = ("id", "kind", "name", "benefit", "sample_price_robux", "free_player_access")
    seen = set()
    for index, offer in enumerate(offers, start=1):
        if not isinstance(offer, dict) or offer.keys() != set(offer_fields):
            raise ValueError(f"Offer {index} must contain the six local offer fields.")
        if not all(nonempty_text(offer[field]) for field in ("id", "name", "benefit", "free_player_access")):
            raise ValueError(f"Offer {index} needs an ID, name, benefit and free-player alternative.")
        if not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", offer["id"]) or offer["id"] in seen:
            raise ValueError(f"Offer {index} needs a unique lowercase local ID such as photo-frames.")
        if offer["kind"] not in KINDS:
            raise ValueError(f"Offer {index} kind must be pass or developer_product.")
        if type(offer["sample_price_robux"]) is not int or offer["sample_price_robux"] < 1:
            raise ValueError(f"Offer {index} needs a positive whole-number sample price in Robux.")
        seen.add(offer["id"])
    return data


def nonempty_text(value):
    return isinstance(value, str) and bool(value.strip())


def ensure_plan(records, intake):
    """Create an absent plan atomically and preserve any existing author edits."""
    path = records / PLAN_FILE
    if not path.exists() and not path.is_symlink():
        data = validate_draft(draft_for_idea(intake["idea"], intake["requirements"]))
        new_file(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return path


def report(data):
    lines = [f"Robux recommendations for {data['theme']}"]
    if data["status"] == "free_only":
        lines.append("Free-only design. No Robux offers.")
    elif not data["offers"]:
        lines.append("No offers in the local draft.")
    else:
        lines.append("Local draft. Prices are samples.")
    for offer in data["offers"]:
        kind = "One-time pass" if offer["kind"] == PASS else "Repeatable developer product"
        lines.extend(("", f"{offer['name']} · {kind} · {offer['sample_price_robux']} Robux (sample)",
                      offer["benefit"], offer["free_player_access"]))
    return "\n".join(lines)


def main(argv=None):
    # Studio imports the pure generator when it scaffolds a game.
    if __package__:
        from . import pipeline, studio
    else:
        import pipeline
        import studio

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Forge game directory with a saved brief or intake")
    parser.add_argument("--json", action="store_true", help="Print the validated plan as JSON")
    parser.add_argument("command", choices=("plan", "report"),
                        help="Plan creates a missing draft. Report reads the saved draft.")
    args = parser.parse_args(argv)
    try:
        root, records, _ = pipeline.load_project(args.project)
        path = records / PLAN_FILE
        if args.command == "plan" and not path.exists() and not path.is_symlink():
            frozen = records / studio.INTAKE_FILE
            if frozen.exists() or frozen.is_symlink():
                _, _, intake = studio.project_paths(root)
            else:
                descriptions = []
                for brief in (records / "brief.md", records / "handoff.md"):
                    if studio.plain_file(brief):
                        _, contents, _ = pipeline.read_file(brief, retain=True, allow_empty=True)
                        descriptions.append(contents.decode("utf-8-sig").strip())
                idea = next((description[:16000] for description in descriptions if description), None)
                if idea is None:
                    raise ValueError("Record the legacy game's idea and constraints in its brief before drafting offers.")
                intake = {"idea": idea, "requirements": descriptions}
            ensure_plan(records, intake)
        if not studio.plain_file(path):
            raise ValueError(f"Expected a regular {path}. Run plan to create a missing draft.")
        data = validate_draft(json.loads(path.read_text(encoding="utf-8")))
        print(json.dumps(data, ensure_ascii=False, indent=2) if args.json else report(data))
        return 0
    except (studio.StudioError, ValueError, OSError, RecursionError) as exc:
        print(f"Monetization: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
