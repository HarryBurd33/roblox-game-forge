"""Build a fresh, local Roblox place with editable Luau sources (Python 3.9+)."""

import argparse
from pathlib import Path
import sys
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent
MARKER = "CampDeliveryFixture_482f17a6"


def prop(parent, kind, name, value):
    node = ET.SubElement(parent, kind, name=name)
    node.text = str(value)
    return node


def item(parent, cls, name):
    node = ET.SubElement(parent, "Item", {"class": cls})
    props = ET.SubElement(node, "Properties")
    prop(props, "string", "Name", name)
    return node, props


def block(parent, cls, name, position, size, color):
    node, props = item(parent, cls, name)
    prop(props, "bool", "Anchored", "true")
    prop(props, "Color3uint8", "Color3uint8", 0xff000000 | color)
    frame = ET.SubElement(props, "CoordinateFrame", name="CFrame")
    dims = ET.SubElement(props, "Vector3", name="size")
    for key, center, length in zip("XYZ", position, size):
        ET.SubElement(frame, key).text = str(center)
        ET.SubElement(dims, key).text = str(length)
    for row in range(3):
        for col in range(3):
            ET.SubElement(frame, f"R{row}{col}").text = str(int(row == col))
    prop(props, "token", "TopSurface", 0)
    prop(props, "token", "BottomSurface", 0)
    return node, props


def source(parent, cls, name, path):
    _, props = item(parent, cls, name)
    prop(props, "ProtectedString", "Source", (HERE / path).read_text())


def write_place(output, fixture_only=False):
    root = ET.Element("roblox", version="4")
    workspace, _ = item(root, "Workspace", "Workspace")
    item(workspace, "Folder", MARKER)
    _, base = block(workspace, "Part", "Baseplate", (0, -0.5, 0),
                    (130, 1, 110), 0x819568)
    prop(base, "token", "Material", 1280)
    _, spawn = block(workspace, "SpawnLocation", "CampSpawn", (0, 0.2, 10),
                     (4, 0.4, 4), 0xa99875)
    prop(spawn, "bool", "Neutral", "true")
    prop(spawn, "int", "Duration", 0)
    if not fixture_only:
        storage, _ = item(root, "ServerStorage", "ServerStorage")
        source(storage, "ModuleScript", "CampScene", "scene.luau")
        server, _ = item(root, "ServerScriptService", "ServerScriptService")
        source(server, "Script", "CampGameplay", "gameplay.server.luau")
        player, _ = item(root, "StarterPlayer", "StarterPlayer")
        scripts, _ = item(player, "StarterPlayerScripts", "StarterPlayerScripts")
        source(scripts, "LocalScript", "CampHUD", "hud.client.luau")
        source(scripts, "LocalScript", "CampJugVisual", "assets/jug.client.luau")
        # Keep the fresh-place rebuild self-contained, including the licensed mesh.
        sys.dont_write_bytecode = True
        from assets.mesh_data import build_luau
        replicated, _ = item(root, "ReplicatedStorage", "ReplicatedStorage")
        _, props = item(replicated, "ModuleScript", "PolyforkMeshData")
        prop(props, "ProtectedString", "Source", build_luau())
    ET.indent(root)
    payload = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    with output.open("xb") as handle:
        handle.write(payload)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new .rbxlx file (must not exist)")
    parser.add_argument("--fixture-only", action="store_true",
                        help="write only the marked baseplate and spawn for Studio setup")
    options = parser.parse_args()
    if options.output.suffix.lower() != ".rbxlx":
        parser.error("output must end in .rbxlx")
    write_place(options.output, options.fixture_only)
