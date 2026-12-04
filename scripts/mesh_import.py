#!/usr/bin/env python3
"""Prepare an acquired Polyfork GLB for local client-side rendering in Roblox."""

import argparse
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import struct
import sys

import library
from places import new_file


MAX_TRIANGLES = 5_000
MAX_ACCESSOR_ROWS = MAX_TRIANGLES * 3
VECTOR = (0.0, 0.0, 0.0)
IDENTITY_BASIS = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
CAPABILITIES = {"POSITION", "NORMAL", "COLOR_0"}
MESH_ERROR = "This editor path supports static, opaque, vertex-colored triangle meshes with translation-only nodes."


@dataclass
class Geometry:
    positions: list
    normals: list
    colors: list
    corners: list
    center: tuple


def require(condition, message):
    if not condition:
        raise library.LibraryError(message)


def items(document, field):
    value = document.get(field)
    require(isinstance(value, list), f"GLB field {field} must be an array.")
    return value


def allowed(item, keys, field):
    require(isinstance(item, dict) and set(item) <= keys, f"Unsupported GLB {field}. {MESH_ERROR}")


def index(items_, value, field):
    require(type(value) is int and 0 <= value < len(items_), f"GLB contains an invalid {field} index.")
    return items_[value]


def bounded_integer(value, maximum, field):
    require(type(value) is int and 0 <= value <= maximum, f"GLB contains an invalid {field}.")
    return value


def vector(value, count, field):
    require(isinstance(value, (list, tuple)) and len(value) == count
            and all(type(number) in (int, float) and -100_000 <= number <= 100_000 for number in value),
            f"GLB contains an invalid {field} vector.")
    return tuple(value)


def add(first, second):
    return tuple(a + b for a, b in zip(first, second))


def translation(node):
    if "matrix" in node:
        matrix = vector(node["matrix"], 16, "node matrix")
        require("translation" not in node and list(matrix[:12]) == IDENTITY_BASIS and matrix[15] == 1,
                f"Unsupported GLB node matrix. {MESH_ERROR}")
        return matrix[12:15]
    return vector(node.get("translation", VECTOR), 3, "node translation")


def validate_material(material):
    allowed(material, {"name", "pbrMetallicRoughness", "alphaMode", "doubleSided"}, "material")
    pbr = material.get("pbrMetallicRoughness", {})
    allowed(pbr, {"baseColorFactor", "metallicFactor", "roughnessFactor"}, "material shading")
    require(pbr.get("baseColorFactor", [1, 1, 1, 1]) == [1, 1, 1, 1] and pbr.get("metallicFactor") == 0
            and pbr.get("roughnessFactor") == 0.85 and material.get("alphaMode", "OPAQUE") == "OPAQUE"
            and material.get("doubleSided", False) is False,
            "Unsupported GLB material. The local renderer uses smooth plastic for Polyfork's plain matte material.")


def decode_geometry(data):
    require(len(data) >= 28 and struct.unpack_from("<4sII", data) == (b"glTF", 2, len(data)),
            "Expected a complete GLB 2.0 file.")
    json_length, json_kind = struct.unpack_from("<I4s", data, 12)
    bin_offset = 20 + json_length
    require(json_kind == b"JSON" and json_length % 4 == 0 and 0 < json_length <= library.CATALOG_LIMIT
            and bin_offset + 8 <= len(data), "Expected one GLB JSON chunk and one binary chunk.")
    size, kind = struct.unpack_from("<I4s", data, bin_offset)
    require(kind == b"BIN\0" and size % 4 == 0 and bin_offset + 8 + size == len(data),
            "Expected one GLB JSON chunk and one binary chunk.")
    document = library.parse_json(data[20:bin_offset], "The GLB geometry")
    allowed(document, {"asset", "scene", "scenes", "nodes", "meshes", "materials", "accessors",
                       "buffers", "bufferViews"}, "features such as animation, textures, skins, or extensions")
    payload = memoryview(data)[bin_offset + 8:]
    buffers = items(document, "buffers")
    require(len(buffers) == 1, "Expected exactly one embedded GLB buffer.")
    allowed(buffers[0], {"byteLength", "name"}, "buffer")
    declared_size = bounded_integer(buffers[0].get("byteLength"), size, "buffer length")
    require(size - declared_size <= 3, "GLB buffer length differs from the binary chunk length.")
    accessors = items(document, "accessors")
    views = items(document, "bufferViews")
    meshes = items(document, "meshes")
    nodes = items(document, "nodes")
    materials = items(document, "materials")
    scenes = items(document, "scenes")

    def accessor(accessor_id, type_, formats):
        entry = index(accessors, accessor_id, "accessor")
        allowed(entry, {"bufferView", "byteOffset", "componentType", "count", "type", "min", "max", "name",
                        "normalized"}, "accessor")
        component = entry.get("componentType")
        require(entry.get("type") == type_ and type(component) is int and component in formats
                and entry.get("normalized", False) is False, "Unsupported GLB accessor format.")
        view = index(views, entry.get("bufferView"), "buffer view")
        allowed(view, {"buffer", "byteOffset", "byteLength", "byteStride", "target", "name"}, "buffer view")
        require(type(view.get("buffer")) is int and view["buffer"] == 0, "Expected an embedded GLB buffer view.")
        offset = bounded_integer(view.get("byteOffset", 0), declared_size, "buffer view offset")
        length = bounded_integer(view.get("byteLength"), declared_size - offset, "buffer view length")
        row = struct.Struct(formats[component])
        stride = bounded_integer(view.get("byteStride", row.size), 252, "buffer view stride")
        start = bounded_integer(entry.get("byteOffset", 0), length, "accessor offset")
        count = bounded_integer(entry.get("count"), MAX_ACCESSOR_ROWS, "accessor count")
        require(count > 0 and stride >= row.size and start + (count - 1) * stride + row.size <= length,
                "GLB accessor exceeds its buffer view.")
        return [row.unpack_from(payload, offset + start + number * stride) for number in range(count)]

    positions, normals, colors = {}, {}, {}
    corners = []
    visited_nodes = set()

    def primitive_corners(primitive, origin):
        allowed(primitive, {"attributes", "indices", "mode", "material"}, "mesh primitive")
        require(primitive.get("mode", 4) == 4, f"Unsupported GLB primitive mode. {MESH_ERROR}")
        validate_material(index(materials, primitive.get("material"), "material"))
        attrs = primitive.get("attributes")
        require(isinstance(attrs, dict) and set(attrs) == CAPABILITIES, f"Unsupported GLB vertex attributes. {MESH_ERROR}")
        indices = accessor(primitive.get("indices"), "SCALAR", {5121: "<B", 5123: "<H", 5125: "<I"})
        require(len(indices) % 3 == 0 and len(corners) + len(indices) <= MAX_TRIANGLES * 3,
                f"GLB requires indexed triangles and at most {MAX_TRIANGLES:,} faces.")
        channels = {name: accessor(attrs[name], "VEC3", {5126: "<fff"}) for name in CAPABILITIES}
        count = len(channels["POSITION"])
        require(all(len(values) == count for values in channels.values()), "GLB vertex attribute counts differ.")
        for number, in indices:
            require(number < count, "GLB triangle uses an out-of-range vertex index.")
            point = add(vector(channels["POSITION"][number], 3, "position"), origin)
            normal = vector(channels["NORMAL"][number], 3, "normal")
            require(0.98 <= sum(value * value for value in normal) <= 1.02, "GLB contains a non-unit vertex normal.")
            color = vector(channels["COLOR_0"][number], 3, "color")
            require(all(0 <= value <= 1 for value in color), "GLB contains a vertex color outside [0, 1].")
            corners.append((positions.setdefault(point, len(positions) + 1), normals.setdefault(normal, len(normals) + 1),
                            colors.setdefault(color, len(colors) + 1)))

    def walk(node_id, origin, depth):
        node = index(nodes, node_id, "node")
        require(depth <= 64 and node_id not in visited_nodes, "GLB scene has excessive depth or repeats a node.")
        visited_nodes.add(node_id)
        allowed(node, {"name", "mesh", "children", "matrix", "translation"}, "node transform")
        origin = add(origin, translation(node))
        if "mesh" in node:
            mesh = index(meshes, node["mesh"], "mesh")
            allowed(mesh, {"name", "primitives"}, "mesh")
            for primitive in items(mesh, "primitives"):
                primitive_corners(primitive, origin)
        if "children" in node:
            for child in items(node, "children"):
                walk(child, origin, depth + 1)

    require(len(scenes) == 1 and len(nodes) <= 2_000, "Expected a single GLB scene with at most 2,000 nodes.")
    scene = index(scenes, document.get("scene", 0), "scene")
    allowed(scene, {"name", "nodes"}, "scene")
    for root in items(scene, "nodes"):
        walk(root, VECTOR, 0)
    require(bool(corners) and len(positions) >= 3, "The GLB scene has no renderable triangles.")
    axes = list(zip(*positions))
    center = tuple((min(axis) + max(axis)) / 2 for axis in axes)
    centered = [tuple(a - b for a, b in zip(point, center)) for point in positions]
    return Geometry(centered, list(normals), list(colors), corners, center)


def build_module(geometry, receipt):
    fields = [
        f"-- {receipt['attribution']}",
        f"-- {receipt['license_url']}",
        "-- Baked the node translations and centered the vertex data. Placement restores the original origin.",
        "return {",
        f"\tsource = {json.dumps(receipt['page'])},",
        f"\tsha256 = {json.dumps(receipt['sha256'])},",
        f"\ttriangles = {len(geometry.corners) // 3},",
        "\tcenter = {" + ", ".join(f"{value:.9g}" for value in geometry.center) + "},",
    ]
    for name in ("positions", "normals", "colors", "corners"):
        fields.append(f"\t{name} = {{")
        for row in getattr(geometry, name):
            fields.append("\t\t" + ", ".join(f"{value:.9g}" for value in row) + ",")
        fields.append("\t},")
    fields.extend(("}", ""))
    return "\n".join(fields)


CLIENT = '''local AssetService = game:GetService("AssetService")
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local assetId = @ID@
local modelName = @MODULE@
local markerTag = @TAG@
local scale = @SCALE@
local source = ReplicatedStorage:WaitForChild(modelName, 10)
if not source or not source:IsA("ModuleScript") then
	warn("[ForgeMesh] Fallback " .. assetId .. ": missing geometry module " .. modelName)
	return
end
local data = require(source)

local mesh
local function buildTemplate()
	mesh = assert(AssetService:CreateEditableMesh(), "editable mesh allocation unavailable")
	local positions, normals, colors = {}, {}, {}
	for i = 1, #data.positions, 3 do
		positions[#positions + 1] = mesh:AddVertex(Vector3.new(data.positions[i], data.positions[i + 1], data.positions[i + 2]))
	end
	for i = 1, #data.normals, 3 do
		normals[#normals + 1] = mesh:AddNormal(Vector3.new(data.normals[i], data.normals[i + 1], data.normals[i + 2]))
	end
	for i = 1, #data.colors, 3 do
		colors[#colors + 1] = mesh:AddColor(Color3.new(data.colors[i], data.colors[i + 1], data.colors[i + 2]), 1)
	end
	local corners = data.corners
	for i = 1, #corners, 9 do
		local face = mesh:AddTriangle(positions[corners[i]], positions[corners[i + 3]], positions[corners[i + 6]])
		mesh:SetFaceNormals(face, {normals[corners[i + 1]], normals[corners[i + 4]], normals[corners[i + 7]]})
		mesh:SetFaceColors(face, {colors[corners[i + 2]], colors[corners[i + 5]], colors[corners[i + 8]]})
	end
	return AssetService:CreateMeshPartAsync(Content.fromObject(mesh))
end

local ready, template = pcall(buildTemplate)
if not ready then
	if mesh then
		mesh:Destroy()
	end
	warn("[ForgeMesh] Fallback " .. assetId .. ": " .. tostring(template))
	return
end

local visuals = {}
local boundsCenter = Vector3.new(table.unpack(data.center)) * scale

local function mount(marker)
	if visuals[marker] or not marker:IsDescendantOf(workspace) then
		return
	end
	local carrier, frame
	if marker:IsA("BasePart") then
		carrier, frame = marker, marker.CFrame
	elseif marker:IsA("Attachment") and marker.Parent and marker.Parent:IsA("BasePart") then
		carrier, frame = marker.Parent, marker.WorldCFrame
	else
		warn("[ForgeMesh] Fallback " .. assetId .. ": tag a BasePart or its Attachment")
		return
	end
	local visual
	local attached, reason = pcall(function()
		visual = template:Clone()
		if visual.MeshContent.Object ~= mesh then
			visual:ApplyMesh(template)
		end
		assert(visual.MeshContent.Object == mesh, "mesh clone lost local geometry")
		visual.Name = modelName
		visual.Color = Color3.new(1, 1, 1)
		visual.Material = Enum.Material.SmoothPlastic
		visual.Anchored = false
		visual.Massless = true
		visual.CanCollide = false
		visual.CanTouch = false
		visual.CanQuery = false
		visual.Size = mesh:GetSize() * scale
		visual.CFrame = frame * CFrame.new(boundsCenter)
		visual:SetAttribute("ForgeMeshSource", data.source)
		visual:SetAttribute("ForgeMeshSHA256", data.sha256)
		visual:SetAttribute("ForgeMeshTriangles", data.triangles)
		local weld = Instance.new("WeldConstraint")
		weld.Part0 = carrier
		weld.Part1 = visual
		weld.Parent = visual
		visual.Parent = marker
	end)
	if not attached then
		if visual then
			visual:Destroy()
		end
		warn("[ForgeMesh] Fallback " .. assetId .. ": " .. tostring(reason))
		return
	end
	visuals[marker] = visual
	print("[ForgeMesh] Ready " .. assetId .. " at " .. marker:GetFullName() .. " (" .. data.triangles .. " triangles)")
end

CollectionService:GetInstanceAddedSignal(markerTag):Connect(mount)
CollectionService:GetInstanceRemovedSignal(markerTag):Connect(function(marker)
	local visual = visuals[marker]
	if visual then
		visuals[marker] = nil
		visual:Destroy()
	end
end)
workspace.DescendantAdded:Connect(function(instance)
	if CollectionService:HasTag(instance, markerTag) then
		mount(instance)
	end
end)
for _, marker in CollectionService:GetTagged(markerTag) do
	mount(marker)
end
'''


def prepare(project, asset_id, tag, scale):
    require(library.valid_id(asset_id), "Use an acquired Polyfork asset ID.")
    require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", tag), "Use a 1–64 character Roblox marker tag.")
    require(math.isfinite(scale) and 0.001 <= scale <= 1_000, "Use a finite scale between 0.001 and 1,000.")
    root = library.local_dir(Path(os.path.abspath(Path(project).expanduser())))
    records = library.local_dir(root / "game-forge")
    acquired = records / "library" / "polyfork" / asset_id
    receipt = library.completed_acquisition(acquired, asset_id)
    data = library.read_file(acquired / receipt["filename"], library.GLB_LIMIT)
    require(library.file_digest(data) == receipt["sha256"], "Acquired mesh changed during preparation.")
    geometry = decode_geometry(data)
    spans = [max(axis) - min(axis) for axis in zip(*geometry.positions)]
    require(all(0.001 <= span * scale <= 2_048 for span in spans),
            "Change the scale so the mesh measures between 0.001 and 2,048 studs on each axis.")

    src = library.local_dir(root / "src")
    shared = library.local_dir(src / "shared", create=True)
    client = library.local_dir(src / "client", create=True)
    name = "ForgeMesh_" + asset_id.replace("-", "_")
    module = shared / f"{name}.luau"
    script = client / f"{name}.client.luau"
    renderer = CLIENT.replace("@ID@", json.dumps(asset_id)).replace("@MODULE@", json.dumps(name))
    renderer = renderer.replace("@TAG@", json.dumps(tag)).replace("@SCALE@", format(scale, ".9g"))
    sources = ((module, build_module(geometry, receipt).encode("utf-8")), (script, renderer.encode("utf-8")))
    lock = records / f".{name}.lock"
    try:
        lock.mkdir(mode=0o700)
    except FileExistsError:
        raise library.LibraryError(f"The mesh source is locked by another writer at {lock}.") from None
    try:
        pending = []
        for path, content in sources:
            try:
                existing = library.read_file(path, 4 * 1024 * 1024)
            except FileNotFoundError:
                pending.append((path, content))
            else:
                require(existing == content, f"Preserving existing source at {path}. Move it before regenerating.")
        created = []
        try:
            for path, content in pending:
                require(new_file(path, content), f"Preserving source created during preparation at {path}.")
                created.append(path)
        except BaseException:
            for path in reversed(created):
                path.unlink(missing_ok=True)
            raise
    finally:
        lock.rmdir()
    return {"module": str(module), "client": str(script), "tag": tag, "scale": scale,
            "triangles": len(geometry.corners) // 3, "sha256": receipt["sha256"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("prepare", help="Generate local Roblox mesh source from an acquired GLB")
    command.add_argument("--project", required=True)
    command.add_argument("--id", required=True)
    command.add_argument("--tag", required=True, help="CollectionService tag on an authored Part or Attachment")
    command.add_argument("--scale", type=float, default=1, help="Studs per original GLB unit")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(prepare(args.project, args.id, args.tag, args.scale), indent=2))
    except (library.LibraryError, OSError, RuntimeError) as error:
        print(f"Mesh import: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    sys.stderr.reconfigure(errors="backslashreplace")
    raise SystemExit(main())
