"""Automatic shop generation and runner controls. All Studio replies here are synthetic."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import Mock, patch
from xml.etree import ElementTree as ET

from scripts import monetization, shop_playtest as runner, studio


def catalog(build):
    root = ET.parse(build["place"])
    for item in root.iterfind(".//Item[@class='ModuleScript']"):
        if item.findtext("Properties/string[@name='Name']") == "OfferCatalog":
            source = item.findtext("Properties/ProtectedString[@name='Source']")
            match = re.fullmatch(r'.*?:JSONDecode\(\[(=*)\[(.*)\]\1\]\)', source, re.S)
            if not match or ("]" + match[1] + "]") in match[2]:
                raise AssertionError("Catalog should be one self-contained Luau string")
            return json.loads(match[2])
    return []


class OfferBuildTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve() / "Shop game"
        self.records = self.root / "game-forge"

    def cli(self, *args, expected=0):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(studio.main(list(args)), expected, err.getvalue())
        return json.loads(out.getvalue()) if expected == 0 else err.getvalue()

    def start(self, *extra):
        return self.cli("start", "--out", str(self.root), "--idea", "Race a kart", "--no-open", *extra)

    def test_build_from_start_personalized_data_and_later_revision(self):
        initial = self.start()
        draft_path = self.records / "monetization.json"
        draft = json.loads(draft_path.read_text(encoding="utf-8"))
        self.assertEqual(catalog(initial), draft["offers"])
        snapshot = Path(initial["place"]).read_bytes()
        first, second = draft["offers"][0], draft["offers"][-1]
        first["name"] = 'Café ]=] ]==] <badge> "♜"'
        first["benefit"] = "A line\nand a second line with a literal backslash: \\."
        draft_path.write_text(json.dumps(draft), encoding="utf-8")
        (self.records / "shop-selection.json").write_text(json.dumps([second["id"], first["id"]]), encoding="utf-8")
        changed = self.cli("shop", "--project", str(self.root), "build")
        self.assertEqual(catalog(changed), [second, first])
        self.assertNotEqual(initial["revision"], changed["revision"])
        self.assertEqual(Path(initial["place"]).read_bytes(), snapshot)
        self.assertEqual(self.cli("compose", "--project", str(self.root))["revision"], changed["revision"])
        self.assertEqual(list((self.root / "src" / "server").iterdir()), [])

    def test_disallowed_empty_unknown_and_duplicate_selections(self):
        initial = self.start("--require", "Game passes only")
        offers = catalog(initial)
        self.assertTrue(offers)
        self.assertEqual({v["kind"] for v in offers}, {"pass"})
        selection = self.records / "shop-selection.json"
        for invalid in ({"id": offers[0]["id"]}, ["missing"], [offers[0]["id"]] * 2):
            selection.write_text(json.dumps(invalid), encoding="utf-8")
            self.assertIn("shop-selection", self.cli("shop", "--project", str(self.root), "build", expected=2))
        selection.write_text("[]", encoding="utf-8")
        with patch.object(runner, "playtest") as play:
            result = self.cli("shop", "--project", str(self.root), "playtest")
        self.assertEqual(result["status"], "skipped")
        self.assertEqual(catalog(result), [])
        play.assert_not_called()

    def test_edited_draft_cannot_add_a_product_to_an_explicit_pass_only_brief(self):
        self.start("--require", "Game passes only")
        (self.records / "monetization.json").write_text(json.dumps(monetization.draft_for_idea("Race a kart")),
                                                      encoding="utf-8")
        self.assertIn("conflicts", self.cli("shop", "--project", str(self.root), "build", expected=2))

    def test_free_only_brief_does_not_acquire_a_shop_through_draft_edits(self):
        first = self.start("--require", "No microtransactions")
        self.assertEqual(catalog(first), [])
        draft = monetization.draft_for_idea("Race a kart")
        (self.records / "monetization.json").write_text(json.dumps(draft), encoding="utf-8")
        self.assertIn("free-only", self.cli("compose", "--project", str(self.root), expected=2))

    def test_owner_can_make_a_selected_shop_free_only_on_resume(self):
        self.start()
        selection = self.records / "shop-selection.json"
        selection.write_text('["outfit"]', encoding="utf-8")
        plan = self.records / "monetization.json"
        draft = json.loads(plan.read_text(encoding="utf-8"))
        draft.update(status="free_only", offers=[])
        plan.write_text(json.dumps(draft), encoding="utf-8")
        build = self.cli("compose", "--project", str(self.root))
        self.assertEqual(catalog(build), [])
        self.assertEqual(selection.read_text(encoding="utf-8"), '["outfit"]')

    def test_preserves_hand_authored_sources_on_collision(self):
        self.start()
        path = self.root / "src" / "client" / "ForgeOfferShop.client.luau"
        path.write_text("-- Authored source", encoding="utf-8")
        self.assertIn("collides", self.cli("shop", "--project", str(self.root), "build", expected=2))
        self.assertEqual(path.read_text(encoding="utf-8"), "-- Authored source")


class ShopRunnerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.records = self.root / "game-forge"
        self.records.mkdir()
        place = self.root / "Place.rbxlx"
        place.write_bytes(b"synthetic place")
        self.build = {"marker": "FixtureId", "revision": "v2", "place": str(place)}

    def test_target_needs_window_name_edit_and_matching_marker(self):
        def call(client, tool, **args):
            if tool == "list_roblox_studios":
                return json.dumps({"studios": [{"id": x, "name": "Place.rbxlx"} for x in ("old", "playing", "ok")]})
            return "Current Studio Mode: " + ("Client" if args["studio_id"] == "playing" else "Edit")

        with patch.object(runner, "call", side_effect=call), patch.object(runner, "matches",
                side_effect=lambda client, ident, build: ident == "ok"):
            self.assertEqual(runner.target_for(None, self.build, None), "ok")
            with self.assertRaises(runner.CheckFailed):
                runner.target_for(None, self.build, "old")
        with patch.object(runner, "call", side_effect=call), patch.object(runner, "matches", return_value=True):
            with self.assertRaises(runner.CheckFailed):
                runner.target_for(None, self.build, None)

    def test_failed_actual_input_keeps_partial_evidence_and_restores_edit(self):
        client = Mock()
        actions = []

        def call(_, name, **args):
            if name == "start_stop_play":
                actions.append(args["is_start"])
                return "acknowledged"
            if name == "get_studio_state":
                return "Client and Server" if actions[-1] else "Current Studio Mode: Edit"
            self.fail(f"Unexpected call {name}")

        def fail_after_observation(_, studio_id, offers, route, observations):
            observations.append({"action": "select", "offer": "flourish"})
            raise runner.CheckFailed("Form never showed confirmation")

        with patch.object(runner.probe_studio, "default_command", return_value=["fixture"]), \
                patch.object(runner.probe_studio, "JsonLineClient", return_value=client), \
                patch.object(runner, "target_for", return_value="exact-instance"), \
                patch.object(runner, "matches", return_value=True), \
                patch.object(runner, "call", side_effect=call), \
                patch.object(runner, "exercise", side_effect=fail_after_observation):
            result = runner.playtest(self.root, self.records, self.build, [{"id": "flourish"}], [], None)
        receipt = json.loads(Path(result["report"]).read_text(encoding="utf-8"))
        self.assertEqual(result["status"], "failed")
        self.assertEqual(len(receipt["observations"]), 1)
        self.assertTrue(receipt["returned_to_edit"])
        self.assertIn("confirmation", receipt["error"])
        self.assertEqual(actions, [True, False])
        client.close.assert_called_once()

    def test_malformed_observation_and_failed_mouse_are_failures(self):
        with patch.object(runner, "call", return_value="an unrelated Studio message"):
            with self.assertRaises(runner.CheckFailed):
                runner.observe(None, "studio", "Server", "local result = false")
        client = Mock()
        client.request.return_value = {"isError": True, "content": [{"type": "text", "text": "UI target missing"}]}
        with self.assertRaisesRegex(runner.CheckFailed, "UI target missing"):
            runner.call(client, "user_mouse_input", studio_id="example")

    def test_no_interaction_when_wrong_revision_starts(self):
        client = Mock()
        states = iter(["Client and Server", "Current Studio Mode: Edit"])
        def call(_, name, **args):
            return next(states) if name == "get_studio_state" else "acknowledged"
        with patch.object(runner.probe_studio, "default_command", return_value=["fixture"]), \
                patch.object(runner.probe_studio, "JsonLineClient", return_value=client), \
                patch.object(runner, "target_for", return_value="exact-instance"), \
                patch.object(runner, "call", side_effect=call), \
                patch.object(runner, "matches", return_value=False), patch.object(runner, "exercise") as exercise:
            result = runner.playtest(self.root, self.records, self.build, [], [], None)
        exercise.assert_not_called()
        self.assertEqual(result["status"], "failed")
        self.assertIn("revision", result["error"])


    def test_gui_and_server_must_independently_match_the_offer(self):
        offer = {"id": "trails", "kind": "pass", "sample_price_robux": 59, "name": "Firefly", "benefit": "Glow"}
        visible = {"view": "detail", "offer": "trails", "title": "Firefly", "price": "One-time pass  •  59 R$ sample",
                   "benefit": "Glow", "can_buy": True, "balance": "Pass available", "message": "", "status": ""}
        baseline = {"Owned": False, "Purchases": 0, "Credits": 0, "Uses": 0}

        def one_read(read, predicate, description, timeout=10):
            observed = read()
            if not predicate(observed):
                raise runner.CheckFailed(description)
            return observed

        cases = [({"price": "One-time pass  •  159 R$ sample"}, {}, "price"),
                 ({"can_buy": False}, {}, "purchase control"),
                 ({}, {"Owned": True}, "server state")]
        for ui_change, server_change, expected_error in cases:
            with self.subTest(expected_error=expected_error):
                observations = []
                with patch.object(runner, "screen", side_effect=[
                        {"view": "closed"}, {"view": "browse"}, {**visible, **ui_change}]), \
                        patch.object(runner, "click"), patch.object(runner, "wait_for", side_effect=one_read), \
                        patch.object(runner, "ledger", return_value={**baseline, **server_change}):
                    with self.assertRaisesRegex(runner.CheckFailed, expected_error):
                        runner.exercise(None, "exact", [offer], [], observations)
                self.assertEqual(observations, [])

    def test_initial_loading_overlay_can_intercept_first_open(self):
        reads = iter(["closed", "closed", "closed", "browse", "closed"])
        def once(read, predicate, description, timeout=10):
            value = read()
            if not predicate(value):
                raise runner.CheckFailed(description)
            return value
        with patch.object(runner, "screen", side_effect=lambda *args: {"view": next(reads)}), \
                patch.object(runner, "wait_for", side_effect=once), patch.object(runner, "click") as click:
            runner.exercise(None, "exact", [], [], [])
        self.assertEqual([call.args[-1] for call in click.call_args_list], ["OpenShop", "OpenShop", "Close"])

    def test_missing_start_acknowledgement_preserves_unknown_outcome(self):
        client = Mock()
        with patch.object(runner.probe_studio, "default_command", return_value=["fixture"]), \
                patch.object(runner.probe_studio, "JsonLineClient", return_value=client), \
                patch.object(runner, "target_for", return_value="exact-instance"), \
                patch.object(runner, "call", side_effect=runner.probe_studio.ProbeError("response_timeout")), \
                patch.object(runner, "exercise") as exercise:
            result = runner.playtest(self.root, self.records, self.build, [], [], None)
        receipt = json.loads(Path(result["report"]).read_text(encoding="utf-8"))
        exercise.assert_not_called()
        self.assertEqual(result["status"], "failed")
        self.assertIn("start_unconfirmed", receipt)
        self.assertFalse(receipt.get("returned_to_edit"))

    def test_disappearing_saved_file_invalidates_passing_run_and_preserves_receipt(self):
        client = Mock()
        states = iter(["Client and Server", "Current Studio Mode: Edit"])
        def call(_, name, **args):
            return next(states) if name == "get_studio_state" else "acknowledged"
        def remove_candidate(*args):
            Path(self.build["place"]).unlink()
        with patch.object(runner.probe_studio, "default_command", return_value=["fixture"]), \
                patch.object(runner.probe_studio, "JsonLineClient", return_value=client), \
                patch.object(runner, "target_for", return_value="exact-instance"), \
                patch.object(runner, "call", side_effect=call), patch.object(runner, "matches", return_value=True), \
                patch.object(runner, "exercise", side_effect=remove_candidate):
            result = runner.playtest(self.root, self.records, self.build, [], [], None)
        receipt = json.loads(Path(result["report"]).read_text(encoding="utf-8"))
        self.assertEqual(receipt["status"], "failed")
        self.assertIn("changed", receipt["error"])
        self.assertTrue(receipt["returned_to_edit"])
