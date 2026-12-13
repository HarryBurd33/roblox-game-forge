"""Release packet regression tests using private, synthetic pipeline observations."""
import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from scripts import monetization, pipeline, policy_sources, release, studio


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.records = self.root / "game-forge"
        self.records.mkdir()
        (self.records / "brief.md").write_text("Synthetic scope.")
        (self.records / "assets.csv").write_text(",".join(studio.inventory_header()) + "\n")
        self.place = "Build.rbxlx"
        (self.root / self.place).write_text('<roblox version="4"><Item class="Workspace"/></roblox>')
        with redirect_stdout(io.StringIO()):
            release.initialize(self.root, self.place)
        self.meta = release.read_json(self.root, release.META)
        self.review = release.read_json(self.root, release.REVIEW)
        self.meta.update(owner="Fixture group", universe_id="1001", place_id="2001", audience="16+",
                         rating="content-may-vary", regions=["all available"], name="Lantern trail",
                         description="Carry fuel to the cabin.")
        self.put(release.META, self.meta)
        self.notes = "game-forge/checks.md"
        (self.root / self.notes).write_text("Synthetic observation by the fixture reviewer.")
        for name, row in self.review["rules"].items():
            row.update(result="absent" if name in release.CONDITIONAL else "reviewed",
                       reviewer="QA fixture", observation="Inspected synthetic candidate.", evidence=[self.notes])
        self.review["policy_read_on"] = datetime.now(timezone.utc).date().isoformat()
        self.put(release.REVIEW, self.review)
        with patch.object(policy_sources, "read_policy", return_value="f" * 64):
            policy_sources.refresh_sources(self.root, release.required_source_urls(self.root))

    def put(self, path, value):
        (self.root / path).write_text(json.dumps(value))

    def qa(self, artifact=None, observed_place=None, outcome="Completed", observed_hash=None):
        def record(name, files=(), **fields):
            evidence = f"game-forge/{name}.json"
            self.put(evidence, {"summary": "Synthetic QA", "result": "pass", **fields})
            args = ["--project", str(self.root), "record", name, "--evidence", evidence]
            for file in files:
                args.extend(["--artifact", file])
            if name in pipeline.PLAYABLE_STAGES:
                args.extend(["--for-build", "2"])
            with redirect_stdout(io.StringIO()):
                self.assertEqual(pipeline.main(args), 0)
        record("brief", loop="Deliver", targets={"keyboard": "studio"}, acceptance={"A": "Deliver one"})
        record("build", [artifact or self.place], builder="Builder", edit_location="Studio", recovery_point="Source",
               asset_basis="Original fixture")
        live = {"evidence_type": "live-studio", "observer": "Fixture tester", "place": observed_place or self.place, "run_id": "QA"}
        if observed_hash:
            live["place_sha256"] = observed_hash
        record("playtest", **live, acceptance={"A": "Delivered"}, onboarding="Read sign", core_loop="Delivered",
               failure_or_invalid_input="Refused empty bag", restart_and_repeat="Repeated", client_output="Clear",
               server_output="Clear", controls={"keyboard": {"mode": "studio", "input": "E", "observed": "Worked"}})
        record("first-player", **live, tester="Separate tester", tester_kind="human", input_profile="keyboard",
               built_game=False, previously_played=False, received_hints=False, first_action="Read sign",
               input_sequence="Walk and use", confusion="Paused briefly", outcome=outcome)
        record("retest", repairs={})
        record("reopen", [artifact or self.place], **live, mode="reopen", procedure="Reopened file", observed="Delivered")
        record("review", reviewer="QA lead", scope_match="Observed completion", limitations="Synthetic", handoff=self.notes)

    def check(self):
        return release.check(self.root)

    def attest(self):
        packet = self.check()
        self.assertEqual(len(packet["issues"]), 1, packet)
        self.assertIn("attest --for", packet["issues"][0])
        latest = release.check(self.root, reviewer="Release reviewer", expected_digest=packet["packet_sha256"])
        self.assertEqual(latest["status"], "local-review-current", latest)
        return latest

    def test_blank_template_and_no_qa_are_blocked_without_network(self):
        self.assertIn("Pipeline playtest is waiting.", self.check()["issues"])
        self.review["rules"]["ratings"]["evidence"] = []
        self.put(release.REVIEW, self.review)
        self.assertTrue(any("ratings: record" in issue for issue in self.check()["issues"]))

    def asset(self, **changes):
        row = dict(asset_key="lamp", creator="Fixture", rights_basis="Original lighting texture by the team",
                   source_url_or_path="https://example.invalid/lamp", studio_target_path="Workspace/Lamp",
                   rights_checked_at=datetime.now(timezone.utc).date().isoformat(), upload_authorized="yes")
        row.update(changes)
        with (self.root / release.INVENTORY).open("w", newline="", encoding="utf-8") as stream:
            out = csv.writer(stream)
            out.writerow(studio.inventory_header())
            out.writerow([row.get(k, "") for k in studio.inventory_header()])

    def test_used_assets_require_an_explicit_upload_decision(self):
        self.qa()
        for state in ("", "unknown", "pending", "DENIED", "false", " N/A ", "no", "not required", "maybe"):
            with self.subTest(state=state):
                self.asset(upload_authorized=state)
                snapshot = self.check()
                result = release.check(self.root, reviewer="Fixture", expected_digest=snapshot["packet_sha256"])
                self.assertEqual(result["status"], "blocked")
                self.assertTrue(any("upload_authorized" in s for s in result["issues"]))
                self.assertFalse(release.receipt_path(self.root, result["packet_sha256"]).exists())

    def test_unused_candidates_and_existing_assets_with_documented_reuse(self):
        self.qa()
        self.asset(upload_authorized="pending", studio_target_path="", status="selected candidate")
        self.attest()
        self.asset(upload_authorized="Not required", notes="Existing approved reference, no new upload.",
                   roblox_asset_id="234")
        self.attest()
        self.asset(upload_authorized="not required", notes="TBD", roblox_asset_id="234")
        self.assertTrue(any("upload_authorized" in msg for msg in self.check()["issues"]))
        self.asset(upload_authorized=" Approved ")
        self.attest()

    def test_listing_cannot_reuse_placeholder_rights_basis_or_unresolved_permission(self):
        self.meta["asset_keys"] = ["lamp"]
        self.put(release.META, self.meta)
        self.asset(studio_target_path="", rights_basis="denied")
        self.assertTrue(any("rights_basis" in msg for msg in self.check()["issues"]))
        self.asset(studio_target_path="", upload_authorized="not sure")
        self.assertTrue(any("upload_authorized" in msg for msg in self.check()["issues"]))

    def test_compare_tracks_files_and_separates_missing_policy_evidence(self):
        self.qa()
        self.asset()
        original = self.attest()
        before = original["packet_sha256"]
        self.assertEqual(release.check(self.root, since=before)["changes"]["modified"], [])
        self.asset(upload_authorized="pending")
        self.meta["listing_media"] = ["lamp.png"]
        (self.root / "lamp.png").write_bytes(b"fixture")
        self.put(release.META, self.meta)
        changed = release.check(self.root, since=before)
        self.assertEqual(changed["status"], "blocked")
        delta = changed["changes"]
        self.assertEqual(delta["added"], ["lamp.png"])
        self.assertEqual(delta["modified"], sorted([release.META, release.INVENTORY]))
        self.assertEqual(delta["removed"], [])
        self.assertEqual(delta["policy_sources"], "unchanged")
        self.assertEqual(delta["pipeline"], "unchanged")
        self.assertTrue(any("upload_authorized" in s for s in changed["issues"]))
        with patch.object(policy_sources, "verify_reviewed_sources", side_effect=ValueError("offline")):
            self.assertEqual(release.check(self.root, since=before)["changes"]["policy_sources"], "unavailable")

    def test_compare_rejects_invalid_old_and_altered_receipts_without_replacement(self):
        self.qa()
        before = self.attest()["packet_sha256"]
        path = release.receipt_path(self.root, before)
        prior = json.loads(path.read_text())
        with self.assertRaises(ValueError):
            release.check(self.root, since="../elsewhere")
        for legacy in (True, False):
            with self.subTest(legacy=legacy):
                altered = json.loads(json.dumps(prior))
                if legacy:
                    altered.pop("inputs")
                else:
                    altered["inputs"]["files"][release.META] = "c" * 64
                path.write_text(json.dumps(altered))
                with self.assertRaises(ValueError):
                    release.check(self.root, since=before)
                self.assertEqual(json.loads(path.read_text()), altered)

    def test_compare_cli_prints_changes_and_preserves_blockers(self):
        self.qa()
        first = self.attest()["packet_sha256"]
        (self.root / self.notes).write_text("Revised review")
        out = io.StringIO()
        with redirect_stdout(out):
            status = release.main(["--project", str(self.root), "check", "--since", first, "--json"])
        self.assertEqual(status, 1)
        self.assertIn(self.notes, json.loads(out.getvalue())["changes"]["modified"])

    def test_used_status_alone_counts_and_originality_prompt_survives_scaffolding(self):
        self.asset(status="in use", studio_target_path="", upload_authorized="")
        self.assertTrue(any("upload_authorized" in msg for msg in self.check()["issues"]))
        brief = studio.project_files({"idea": "Grow a garden", "requirements": []})
        self.assertIn("Originality and rights check", brief[Path("game-forge/brief.md")])
        self.assertIn("originality and rights check", brief[Path("AGENTS.md")])

    def test_new_receipt_omits_review_text_and_tracks_scope_reductions(self):
        self.qa()
        self.meta["listing_media"] = ["tile.png"]
        (self.root / "tile.png").write_bytes(b"private media")
        self.put(release.META, self.meta)
        first = self.attest()["packet_sha256"]
        raw = release.receipt_path(self.root, first).read_text()
        for private in ("Inspected synthetic candidate.", "Carry fuel to the cabin.", "private media", str(self.root)):
            self.assertNotIn(private, raw)
        self.meta["listing_media"] = []
        self.put(release.META, self.meta)
        delta = release.check(self.root, since=first)["changes"]
        self.assertEqual(delta["removed"], ["tile.png"])
        self.assertTrue((self.root / "tile.png").is_file())

    def test_complete_and_every_mutable_input_invalidates(self):
        (self.root / "thumbnail.png").write_bytes(b"image fixture")
        self.meta["listing_media"] = ["thumbnail.png"]
        self.put(release.META, self.meta)
        self.qa()
        original = self.attest()
        self.assertEqual(self.check()["status"], "local-review-current")
        for relative in (self.notes, "thumbnail.png", "game-forge/brief.md", release.INVENTORY):
            with self.subTest(relative=relative):
                path = self.root / relative
                original_bytes = path.read_bytes()
                if relative == release.INVENTORY:
                    with path.open("a", newline="") as stream:
                        csv.writer(stream).writerow(["candidate", "Candidate"] + [""] * 15)
                else:
                    path.write_bytes(original_bytes + b"update")
                self.assertNotEqual(self.check()["packet_sha256"], original["packet_sha256"])
                self.assertEqual(self.check()["status"], "blocked")
                path.write_bytes(original_bytes)
        self.put(release.CATALOG, monetization.draft_for_idea("A free obstacle course"))
        self.assertEqual(self.check()["status"], "blocked")
        (self.root / release.CATALOG).unlink()
        self.meta["name"] = "New title"
        self.put(release.META, self.meta)
        self.assertEqual(release.check(self.root, reviewer="Release reviewer", expected_digest=original["packet_sha256"])["status"], "blocked")
        self.meta["name"] = "Lantern trail"
        self.put(release.META, self.meta)
        with patch.object(policy_sources, "read_policy", return_value="c" * 64):
            policy_sources.refresh_sources(self.root, release.required_source_urls(self.root))
        self.assertEqual(self.check()["status"], "blocked")

    def test_current_qa_on_other_place_or_stale_files_is_blocked(self):
        (self.root / "Other.rbxlx").write_bytes((self.root / self.place).read_bytes())
        self.qa("Other.rbxlx")
        issues = self.check()["issues"]
        self.assertTrue(any("Record build with --artifact Build.rbxlx" in s for s in issues), issues)
        self.assertTrue(any("Record reopen with --artifact Build.rbxlx" in s for s in issues), issues)
        (self.records / "playtest.json").write_text("{}")
        self.assertTrue(any("playtest is stale" in s for s in self.check()["issues"]))

    def test_observations_for_another_place_and_stale_candidate_bytes(self):
        self.qa(observed_place="A different place")
        issues = self.check()["issues"]
        for stage in ("playtest", "first-player", "reopen"):
            self.assertTrue(any(f"actual {stage} run" in line for line in issues))
        (self.root / self.place).write_text('<roblox version="4"><Item class="Part"/></roblox>')
        issues = self.check()["issues"]
        self.assertTrue(any("Pipeline build is stale" in line for line in issues))

    def test_replacing_qa_history_with_reused_revisions_invalidates_receipt(self):
        self.qa()
        original = self.attest()
        # Simulate restoring a different QA index for the same place, same revision numbers.
        (self.records / pipeline.DB_NAME).unlink()
        self.qa(outcome="Restored observation from a different run")
        new = self.check()
        self.assertEqual(new["pipeline_revisions"], original["pipeline_revisions"])
        self.assertNotEqual(new["packet_sha256"], original["packet_sha256"])
        self.assertEqual(new["status"], "blocked")

    def test_incompatible_rating_detected_asset_and_purchase_reference(self):
        (self.root / self.place).write_text('<roblox><ProtectedString name="Source">MarketplaceService</ProtectedString>'
                                            '<Content name="Texture"><url>rbxassetid://123</url></Content></roblox>')
        self.meta.update(audience="kids", rating="restricted")
        self.put(release.META, self.meta)
        issues = self.check()["issues"]
        for expected in ("compatible dashboard rating", "under-16-evaluation", "age-restricted-content",
                         "explain the detected", "rbxassetid://123"):
            self.assertTrue(any(expected in s for s in issues), (expected, issues))
        row = dict(asset_key="mesh", source_url_or_path="texture.png", creator="Fixture", roblox_asset_id="123")
        with (self.root / release.INVENTORY).open("a", newline="") as output:
            csv.writer(output).writerow(row.get(k, "") for k in studio.inventory_header())
        self.assertTrue(any("rights_basis" in s for s in self.check()["issues"]))

    def test_extra_policy_opaque_binary_and_missing_or_local_only_evidence(self):
        path = self.root / "Opaque.rbxl"
        path.write_bytes(b"<roblox!\x89\xff\r\n\x1a\n" + bytes(32))
        self.assertIsNone(release.inspect_place(path)["scripts"])
        self.review["additional_rules"] = {"AI": {**release.assessment(), "sources": [release.DOC+"generative-AI"]}}
        self.review["rules"]["privacy-and-regions"]["evidence"] = ["missing.md"]
        self.put(release.REVIEW, self.review)
        self.assertIn(release.DOC + "generative-AI", release.required_source_urls(self.root))
        issues = self.check()["issues"]
        for expected in ("AI: record", "missing.md", "Policy sources:"):
            self.assertTrue(any(expected in s for s in issues))
        self.review["additional_rules"]["AI"]["sources"] = ["https://example.org/rules"]
        self.put(release.REVIEW, self.review)
        with self.assertRaisesRegex(ValueError, "official Roblox"):
            release.required_source_urls(self.root)

    def test_paid_offer_universe_and_regional_branches(self):
        self.meta["offers"] = [dict(kind="pass", name="Synthetic", benefit="Extra paint", product_id="123",
                                     universe_id="different", paid_random=True, paid_item_trading=False)]
        self.put(release.META, self.meta)
        self.review["policy_read_on"] = "2000-01-01"
        self.put(release.REVIEW, self.review)
        issues = self.check()["issues"]
        for expected in ("owning universe", "paid-random-or-trading: record", "commerce: record", "Reread"):
            self.assertTrue(any(expected in s for s in issues))

    def test_binary_inventory_must_describe_same_place_and_feed_asset_review(self):
        binary = self.root / "Game.rbxl"
        binary.write_bytes(b"<roblox!\x89\xff\r\n\x1a\n" + bytes(32))
        digest = pipeline.read_file(binary)[0]
        name = "game-forge/studio-inspection.json"
        self.review.update(place=binary.name, place_sha256=digest, studio_inventory=name)
        self.put(release.REVIEW, self.review)
        self.put(name, {})
        with self.assertRaisesRegex(ValueError, "asset_ids"):
            self.check()
        details = dict(place=binary.name, place_sha256="0" * 64, inspector="Fixture reviewer", run_id="Fixture run",
                       script_observations="Reviewed descendants", feature_observations="Reviewed surfaces",
                       asset_ids=["123"], signals=["commerce"])
        self.put(name, details)
        issues = self.check()["issues"]
        self.assertTrue(any("different place or digest" in s for s in issues))
        self.assertTrue(any("rbxassetid://123" in s for s in issues))
        self.assertTrue(any("explain the detected" in s for s in issues))

    def test_digest_and_conflicting_path_or_descriptive_marker(self):
        digest = pipeline.read_file(self.root / self.place)[0]
        self.qa(observed_place="Different.rbxlx", observed_hash=digest)
        self.assertTrue(any("actual reopen run" in s for s in self.check()["issues"]))
        (self.records / pipeline.DB_NAME).unlink()
        self.qa(observed_place="Studio marker: Fixture", observed_hash=digest)
        self.attest()

    def test_live_offers_expand_sources_and_frozen_free_brief_blocks_purchase(self):
        base = release.required_source_urls(self.root)
        self.assertTrue(any("52986395990932" in url for url in base))
        self.put("game-forge/requirements.json", studio.intake_data("A forest delivery game.", ["No monetization."]))
        self.meta["offers"] = [dict(kind="pass", name="Fixture", benefit="Decor", product_id="10",
                                    universe_id="1001", paid_random=False, paid_item_trading=False)]
        self.put(release.META, self.meta)
        extra = release.required_source_urls(self.root) - base
        self.assertEqual(extra, {release.DOC + "production/monetization/" + slug for slug in ("passes", "regional-pricing")})
        self.assertTrue(any("free-only brief" in s for s in self.check()["issues"]))
        self.meta["offers"] = []
        self.put(release.META, self.meta)
        self.review["rules"]["commerce"]["result"] = "reviewed"
        self.put(release.REVIEW, self.review)
        self.assertTrue(any("free-only brief" in s for s in self.check()["issues"]))

    def test_script_asset_ids_and_self_generated_policy_observations(self):
        (self.root / self.place).write_text('<roblox><ProtectedString name="Source">return "rbxassetid://101"</ProtectedString>'
                                            '<Content><url>https://www.roblox.com/asset/?id=202</url></Content></roblox>')
        self.review["rules"]["ratings"]["evidence"] = ["game-forge/policy-sources.json"]
        self.put(release.REVIEW, self.review)
        issues = self.check()["issues"]
        for token in ("//101", "//202", "separate observation"):
            self.assertTrue(any(token in item for item in issues))
        self.review["unused_script_asset_ids"] = {"101": "Fixture text in a disabled script."}
        self.put(release.REVIEW, self.review)
        self.assertFalse(any("//101" in item for item in self.check()["issues"]))

    def test_failed_refresh_blocks_public_preflight_even_with_previously_current_packet(self):
        self.qa()
        self.attest()
        with patch.object(policy_sources, "read_policy", side_effect=ValueError("offline")), redirect_stdout(io.StringIO()):
            self.assertEqual(release.main(["--project", str(self.root), "preflight", "--json"]), 1)
        self.assertEqual(self.check()["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
