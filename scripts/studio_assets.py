"""Offline metadata for specific candidates from their original publishers."""

from typing import NamedTuple
from urllib.parse import urlencode


class Asset(NamedTuple):
    key: str
    name: str
    role: str
    creator: str
    url: str
    license_url: str
    tags: str
    license_name: str = "CC0"
    conditions: str = ""


AMBIENTCG_LICENSE = "https://docs.ambientcg.com/license/"
POLY_HAVEN_LICENSE = "https://polyhaven.com/license"

CATALOG = (
    Asset(
        "kenney-platformer", "Platformer Kit", "3D model pack", "Kenney",
        "https://kenney.nl/assets/platformer-kit", "https://kenney.nl/assets/platformer-kit",
        "3d platformer obby platform level character obstacle block low poly environment",
    ),
    Asset(
        "kenney-nature", "Nature Kit", "3D model pack", "Kenney",
        "https://kenney.nl/assets/nature-kit", "https://kenney.nl/assets/nature-kit",
        "3d nature tree trees forest rock rocks foliage grass low poly plant garden outdoor environment",
    ),
    Asset(
        "kenney-ui", "UI Pack", "2D interface pack", "Kenney",
        "https://kenney.nl/assets/ui-pack", "https://kenney.nl/assets/ui-pack",
        "2d ui gui interface menu button buttons panel slider hud icon icons",
    ),
    Asset(
        "kenney-interface-sounds", "Interface Sounds", "audio pack", "Kenney",
        "https://kenney.nl/assets/interface-sounds", "https://kenney.nl/assets/interface-sounds",
        "audio sound sounds sfx ui interface feedback click button success menu",
    ),
    Asset(
        "ambientcg-wood-floor", "Wood Floor 034", "PBR material", "ambientCG",
        "https://ambientcg.com/view?id=WoodFloor034", AMBIENTCG_LICENSE,
        "pbr texture material wood wooden floor parquet herringbone indoor deck",
    ),
    Asset(
        "ambientcg-metal", "Metal 032", "PBR material", "ambientCG",
        "https://ambientcg.com/view?id=Metal032", AMBIENTCG_LICENSE,
        "pbr texture material metal industrial smooth grey gray wall spaceship steel",
    ),
    Asset(
        "ambientcg-rock", "Rock 030", "PBR material", "ambientCG",
        "https://ambientcg.com/view?id=Rock030", AMBIENTCG_LICENSE,
        "pbr texture material rock rocks cliff stone wall mountain cave terrain",
    ),
    Asset(
        "polyhaven-wooden-crate", "Wooden Crate 01", "3D model", "James Ray Cock",
        "https://polyhaven.com/a/wooden_crate_01", POLY_HAVEN_LICENSE,
        "3d model prop wooden wood crate crates chest box container cargo dock island pirate storage",
    ),
    Asset(
        "polyfork-camp-water-jug", "Camp Water Jug", "free low-poly mesh", "Polyfork",
        "https://polyfork.dev/asset/camp-water-jug-1aba54", "https://polyfork.dev/licensing",
        "3d low poly model camping camp campground water jug delivery prop container drink blue",
        "CC BY 4.0 for the free mesh",
        "For sharing or re-upload, credit Polyfork, link the asset and the CC BY 4.0 license, "
        "and indicate changes. The generator source and HD edition have separate terms.",
    ),
)


def discovery_links(query):
    return (
        ("Roblox Creator Store (type your query and check cost and asset permissions)",
         "https://create.roblox.com/store"),
        ("ambientCG query (PBR materials)", "https://ambientcg.com/list?" + urlencode({"q": query})),
        ("Kenney catalog (game-ready art and audio)", "https://kenney.nl/assets"),
        ("Poly Haven models", "https://polyhaven.com/models"),
        ("Polyfork (check free mesh versus HD and source terms)", "https://polyfork.dev/"),
    )
