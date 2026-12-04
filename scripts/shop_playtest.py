"""Build or playtest the recommended-offer shop using a local Roblox Studio session."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
from uuid import uuid4

if __package__:
    from . import places, probe_studio, studio
else:
    import places
    import probe_studio
    import studio


class CheckFailed(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise CheckFailed(message)


def call(client, name, **arguments):
    # Each Studio action has its own bounded response window.
    client.deadline = time.monotonic() + 35
    result = client.request("tools/call", {"name": name, "arguments": arguments})
    message = "\n".join(item["text"] for item in result.get("content", []) if item.get("type") == "text")
    if result.get("isError"):
        raise CheckFailed(f"{name}: {message}")
    return message


def observe(client, target, side, source):
    result = call(client, "execute_luau", studio_id=target, datamodel_type=side,
                  code=source + '\nreturn "FORGE_RESULT:" .. game:GetService("HttpService"):JSONEncode(result)')
    if not result.startswith("FORGE_RESULT:"):
        raise CheckFailed(f"Could not observe {side}: {result[:320]}")
    return json.loads(result[len("FORGE_RESULT:"):])


def matches(client, target, build, side="Edit"):
    code = 'local m = workspace:FindFirstChild(' + json.dumps(build["marker"]) + ')\nlocal result = m and m.Value or ""'
    return observe(client, target, side, code) == build["revision"]


def target_for(client, build, requested, open_missing=False):
    def listing():
        data = json.loads(call(client, "list_roblox_studios"))
        require(isinstance(data, dict) and isinstance(data.get("studios"), list), "Unavailable Studio listing.")
        candidates = data["studios"]
        require(all(isinstance(item, dict) for item in candidates), "Invalid Studio listing entry.")
        return [item for item in candidates if item.get("id") and item.get("name") == Path(build["place"]).name
                and (not requested or item["id"] == requested)]

    candidates = listing()
    if open_missing and not candidates and not requested:
        places.open_place(Path(build["place"]))
        candidates = wait_for(listing, bool, "the newly opened shop build in Studio", 60)
    exact = []
    for instance in candidates:
        ident = instance["id"]
        mode = call(client, "get_studio_state", studio_id=ident)
        if "Current Studio Mode: Edit" in mode and matches(client, ident, build):
            exact.append(ident)
    require(len(exact) == 1, "Expected one open Edit instance with the composed filename, marker and revision. "
            "Use playtest --open to open a missing file, or choose a matching Edit instance with --studio-id.")
    return exact[0]


def read_route(records):
    path = records / "shop-playtest-route.json"
    if not os.path.lexists(path):
        return []
    require(studio.plain_file(path), "Expected a regular shop-playtest-route.json.")
    route = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(route, list) and all(isinstance(v, str) and re.fullmatch(r"Workspace(?:\.[\w -]+)+", v)
                                            for v in route), "The shop playtest route must list Workspace paths.")
    return route


GUI = '''
local player = game:GetService("Players").LocalPlayer
local gui = player and player:FindFirstChildOfClass("PlayerGui")
local shop = gui and gui:FindFirstChild("ForgeOfferShopUI")
'''


def screen(client, target):
    return observe(client, target, "Client", GUI + '''
local result = {ready=false}
if shop then
    local pane = shop:FindFirstChild("DetailCopy", true)
    local buy = shop:FindFirstChild("Buy", true)
    local title = shop:FindFirstChild("Heading", true)
    local status = shop:FindFirstChild("Status", true)
    if game:IsLoaded() and player.Character and player.Character:FindFirstChild("HumanoidRootPart")
        and workspace.CurrentCamera and workspace.CurrentCamera.ViewportSize.X > 1
        and pane and buy and title and status and pane:FindFirstChild("Balance") then
        result = {ready=true, view=shop:GetAttribute("View"), offer=shop:GetAttribute("OfferId"),
                  message=shop:GetAttribute("Message"), status=status.Text, title=title.Text, buy=buy.Text,
                  can_buy=buy.Interactable, balance=pane.Balance.Text, price=pane.Price.Text,
                  benefit=pane.Benefit.Text, fulfillment=pane.Fulfillment.Text}
    end
end''')


def wait_for(read, predicate, description, timeout=10):
    end = time.monotonic() + timeout
    last = None
    while time.monotonic() < end:
        last = read()
        if predicate(last):
            return last
        time.sleep(0.15)
    raise CheckFailed(f"Expected {description}. Last observation: {last!r}")


def click(client, target, name):
    # Scroll selected rows into view before sending a real, device-level mouse click.
    where = observe(client, target, "Client", GUI + '''
local b = shop and shop:FindFirstChild(''' + json.dumps(name) + ''', true)
local result = false
if b and b:IsA("GuiButton") and b.Visible then
    local scroll = b:FindFirstAncestorOfClass("ScrollingFrame")
    if scroll then
        local delta = b.AbsolutePosition.Y - scroll.AbsolutePosition.Y
        if delta < 0 or delta + b.AbsoluteSize.Y > scroll.AbsoluteSize.Y then
            scroll.CanvasPosition = Vector2.new(scroll.CanvasPosition.X, scroll.CanvasPosition.Y + delta)
            task.wait()
        end
    end
    result = "LocalPlayer.PlayerGui." .. b:GetFullName():match("PlayerGui%.(.+)$")
end''')
    require(where, f"Could not locate visible shop button {name}.")
    call(client, "user_mouse_input", studio_id=target, datamodel_type="Client",
         actions=[{"action": "mouseButtonClick", "mouse_button": "left", "instance_path": where}])


def ledger(client, target, offer_id):
    return observe(client, target, "Server", '''
local players = game:GetService("Players"):GetPlayers()
local p = #players == 1 and players[1]
local session = p and p:FindFirstChild("ForgeShopSession")
local item = session and session:FindFirstChild(''' + json.dumps(offer_id) + ''')
local result = item and item:GetAttributes() or {ready=false}''')


def exercise(client, target, offers, route, observations):
    def view(expected, name=None, message=None):
        return wait_for(lambda: screen(client, target),
                        lambda v: v.get("view") == expected and (name is None or v.get("offer") == name)
                        and (message is None or message in (v.get("message") or "")), expected)

    view("closed")
    for path in route:
        call(client, "character_navigation", studio_id=target, datamodel_type="Client", instance_path=path)
    # Studio can display the UI while the initial loading overlay still absorbs a click.
    # Opening is idempotent. Financial actions below are observed once per distinct click.
    for attempt in range(3):
        click(client, target, "OpenShop")
        try:
            wait_for(lambda: screen(client, target), lambda v: v.get("view") == "browse", "browse", 3)
            break
        except CheckFailed:
            current = screen(client, target).get("view")
            if current == "browse":
                break
            if attempt == 2 or current != "closed":
                raise
    for offer in offers:
        name = offer["id"]
        is_pass = offer["kind"] == "pass"

        def checkpoint(action, purchases, credits, uses, visible):
            kind = "One-time pass" if is_pass else "Repeatable product"
            price = f"{kind}  •  {offer['sample_price_robux']} R$ sample"
            require(visible["title"] == offer["name"] and visible["benefit"] == offer["benefit"]
                    and visible["price"] == price,
                    f"{name}: displayed offer, benefit or price differs from the selected recommendation.")
            owned = bool(is_pass and purchases)
            if is_pass:
                expected_balance = "Pass owned this session" if owned else "Pass available"
            else:
                expected_balance = f"Credits: {credits}   •   Redeemed: {uses}"
            require(visible["balance"] == expected_balance and visible["can_buy"] == (not owned),
                    f"{name}: the displayed balance or purchase control differs from the expected state.")
            require(not visible["message"] or visible["message"] == visible["status"],
                    f"{name}: the displayed result differs from the last action.")
            expected = {"Owned": bool(is_pass and purchases), "Purchases": purchases, "Credits": credits, "Uses": uses}
            actual = wait_for(lambda: ledger(client, target, name), lambda v: all(v.get(k) == n for k,n in expected.items()),
                              f"{name} server state {expected}")
            observations.append({"offer": name, "action": action, "player": visible, "server": actual})

        click(client, target, "Offer_" + name)
        checkpoint("select", 0, 0, 0, view("detail", name))
        click(client, target, "Buy")
        view("confirm", name)
        click(client, target, "Cancel")
        checkpoint("cancel", 0, 0, 0, view("detail", name, "Canceled"))
        for count in range(1, 2 if is_pass else 3):
            click(client, target, "Buy")
            view("confirm", name)
            click(client, target, "Confirm")
            checkpoint("confirm", count, 0 if is_pass else count, 0, view("detail", name))
        click(client, target, "RetryReceipt")
        snapshot = view("detail", name, "already delivered")
        checkpoint("replay receipt", 1 if is_pass else 2, 0 if is_pass else 2, 0, snapshot)
        if not is_pass:
            click(client, target, "Redeem")
            visible = wait_for(lambda: screen(client, target), lambda v: v.get("message") != snapshot["message"],
                               "a redemption result")
            checkpoint("redeem", 2, 1, 1, visible)
        click(client, target, "Back")
        view("browse")
    click(client, target, "Close")
    view("closed")


def playtest(root, records, build, offers, route, target_id, open_missing=False):
    evidence = {"run_id": uuid4().hex, "at": datetime.now(timezone.utc).isoformat(), "status": "failed",
                "place": Path(build["place"]).relative_to(root).as_posix(), "revision": build["revision"],
                "place_sha256": hashlib.sha256(Path(build["place"]).read_bytes()).hexdigest(),
                "offers": [offer["id"] for offer in offers], "route": route, "observations": []}
    client = None
    target = None
    started = False
    start_requested = False
    try:
        client = probe_studio.JsonLineClient(probe_studio.default_command(), 20)
        client.request("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                     "clientInfo": {"name": "forge-shop-playtest", "version": "1"}})
        client.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        target = target_for(client, build, target_id, open_missing)
        evidence["studio_id"] = target
        start_requested = True
        call(client, "start_stop_play", studio_id=target, is_start=True)
        started = True
        wait_for(lambda: call(client, "get_studio_state", studio_id=target),
                 lambda v: "Client" in v and "Server" in v, "client and server Play mode", 20)
        require(matches(client, target, build, "Server"), "The playing server has a different game revision.")
        exercise(client, target, offers, route, evidence["observations"])
        evidence["status"] = "passed"
    except (ValueError, OSError, probe_studio.ProbeError) as error:
        evidence["error"] = str(error)
        if start_requested and not started:
            evidence["start_unconfirmed"] = "Inspect the named Studio instance before retrying."
    finally:
        if started:
            try:
                call(client, "start_stop_play", studio_id=target, is_start=False)
                wait_for(lambda: call(client, "get_studio_state", studio_id=target),
                         lambda v: "Current Studio Mode: Edit" in v, "return to Edit", 15)
                evidence["returned_to_edit"] = True
            except (ValueError, OSError, probe_studio.ProbeError) as error:
                evidence["status"] = "failed"
                evidence["cleanup_error"] = str(error)
        if client:
            client.close()
    try:
        saved_hash = hashlib.sha256(Path(build["place"]).read_bytes()).hexdigest()
    except OSError:
        saved_hash = None
    if saved_hash != evidence["place_sha256"]:
        evidence["status"] = "failed"
        evidence["error"] = "The saved place changed during Play. Rebuild or verify the new revision before retrying."
    folder = places.owned_dir(records / "shop-tests", create=True)
    path = folder / (evidence["run_id"] + ".json")
    require(places.new_file(path, (json.dumps(evidence, indent=2) + "\n").encode()), "Duplicate shop test receipt.")
    return {"status": evidence["status"], "report": str(path), "observations": len(evidence["observations"]),
            **{k: evidence[k] for k in ("error", "cleanup_error") if k in evidence}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    build_parser = sub.add_parser("build")
    build_parser.add_argument("--open", action="store_true", help="Open the composed local place in Studio")
    test = sub.add_parser("playtest")
    test.add_argument("--open", action="store_true", help="Open a missing local build and wait for Studio")
    test.add_argument("--studio-id", help="Choose between multiple open copies of the same build")
    args = parser.parse_args(argv)
    try:
        root, records, intake = studio.project_paths(args.project)
        offers = studio.selected_shop_offers(records, intake)
        build = places.compose(root, records, shop_offers=offers)
        if args.action == "build":
            if args.open:
                places.request_open(records, Path(build["place"]), reopen=True)
            result = build
        elif not offers:
            result = {"status": "skipped", "reason": "There are no selected offers in this game.", "place": build["place"]}
        else:
            result = playtest(root, records, build, offers, read_route(records), args.studio_id, args.open)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1 if result.get("status") == "failed" else 0
    except (ValueError, OSError, studio.StudioError) as error:
        print(f"Shop: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
