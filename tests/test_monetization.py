from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from scripts import monetization, studio


class DraftTests(unittest.TestCase):
    def test_distinct_themed_offers_are_deterministic_and_optional(self):
        idea = "A spooky village where players investigate ghosts using a lantern."
        draft = monetization.draft_for_idea(idea)
        self.assertEqual(draft, monetization.draft_for_idea(idea))
        self.assertIs(monetization.validate_draft(draft), draft)
        self.assertEqual(draft["status"], "draft")
        self.assertEqual(draft["theme"], "Ghost hunt")
        self.assertEqual(len(draft["offers"]), 6)
        self.assertEqual(len({offer["id"] for offer in draft["offers"]}), 6)
        self.assertEqual(len({offer["benefit"] for offer in draft["offers"]}), 6)
        self.assertEqual([offer["kind"] for offer in draft["offers"]],
                         3 * [monetization.PASS] + 3 * [monetization.PRODUCT])
        self.assertTrue(any("Spirit Investigator" in offer["name"] for offer in draft["offers"]))
        self.assertTrue(all("free" in offer["free_player_access"] for offer in draft["offers"]))
        bakery = monetization.draft_for_idea("Run a café and bake pastries for a sleepy neighborhood.")
        self.assertEqual(bakery["theme"], "Cooking and cafés")
        self.assertNotEqual(draft["offers"][0]["name"], bakery["offers"][0]["name"])

    def test_unrecognized_concept_uses_its_own_words(self):
        idea = "A whisker orchestra on a tiny planet."
        fallback = monetization.draft_for_idea(idea.replace("orchestra", "dialect"))
        self.assertEqual(fallback["theme"], "A whisker dialect on a tiny planet.")
        self.assertTrue(all("Whisker Dialect" in offer["name"] for offer in fallback["offers"]))
        unicode_draft = monetization.draft_for_idea("纸飞机在云朵之间飞行。")
        self.assertEqual(unicode_draft["idea"], "纸飞机在云朵之间飞行。")
        self.assertEqual(monetization.validate_draft(unicode_draft), unicode_draft)

    def test_explicit_free_only_criteria_override_any_recommendation(self):
        cases = (
            ("Build a train journey, no monetisation.", []),
            ("A spaceflight mission", [{"criterion": "No microtransactions."}]),
            ("A quiet aquarium", ["Do not monetize or add paid items."]),
            ("A forest parkour run", ["No game passes or developer products."]),
            ("An island for gardening", ["The game must stay completely free."]),
        )
        for idea, criteria in cases:
            with self.subTest(idea=idea, criteria=criteria):
                draft = monetization.draft_for_idea(idea, criteria)
                self.assertEqual(draft["status"], "free_only")
                self.assertEqual(draft["offers"], [])
                self.assertIn("Free-only design", monetization.report(draft))

    def test_fallback_extracts_the_subject_of_a_game_instruction(self):
        cases = {
            "Guide a lost firefly home by stepping on two moonlit stones in order.": "Firefly",
            "Collect scattered glass marbles before sunset.": "Glass Marbles",
            "Untangle a silver thread between two rooftops.": "Silver Thread",
            "A tiny snow globe with a secret inside.": "Snow Globe",
            "Quiet echoes. Follow the chimes.": "Echoes",
        }
        for idea, subject in cases.items():
            with self.subTest(idea=idea):
                plan = monetization.draft_for_idea(idea)
                self.assertEqual(plan["offers"][0]["name"], f"{subject} Outfit Pass")

    def test_only_relevant_constraints_remove_offers(self):
        idea = "Free to play farm game with completely free assets."
        draft = monetization.draft_for_idea(idea, ["No repeatable purchases.", "No photo mode."])
        self.assertEqual(draft["status"], "draft")
        self.assertEqual({offer["id"] for offer in draft["offers"]}, {"outfit", "profile-card"})
        developer_only = monetization.draft_for_idea(idea, ["No game passes.", "No music."])
        self.assertEqual({offer["id"] for offer in developer_only["offers"]}, {"celebration", "wallpaper"})
        no_cosmetics = monetization.draft_for_idea(idea, ["No paid cosmetics."])
        self.assertEqual(no_cosmetics["status"], "draft")
        self.assertEqual(no_cosmetics["offers"], [])

    def test_local_draft_schema_rejects_invalid_price_and_live_id(self):
        draft = monetization.draft_for_idea("Cozy café")
        offer = draft["offers"][0]
        offer["sample_price_robux"] = True
        with self.assertRaisesRegex(ValueError, "whole-number"):
            monetization.validate_draft(draft)
        offer["sample_price_robux"] = 27
        offer["product_id"] = 1234
        with self.assertRaisesRegex(ValueError, "six local offer fields"):
            monetization.validate_draft(draft)


class PlanTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()

    def run_cli(self, project, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = monetization.main(["--project", str(project), *args])
        return code, out.getvalue(), err.getvalue()

    def test_new_project_creates_draft_and_report_reads_it(self):
        project = studio.create_project(self.root / "Cafe", "Run a cozy cat café", [])
        path = project / "game-forge" / monetization.PLAN_FILE
        self.assertTrue(path.is_file())
        code, out, err = self.run_cli(project, "report")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("One-time pass", out)
        self.assertIn("Repeatable developer product", out)
        self.assertIn("Robux (sample)", out)

    def test_legacy_backfill_honors_intake_and_preserves_manual_plan(self):
        project = studio.create_project(self.root / "Race", "Team racing", ["No game passes or developer products."])
        path = project / "game-forge" / monetization.PLAN_FILE
        path.unlink()
        self.assertEqual(self.run_cli(project, "report")[0], 2)
        self.assertFalse(path.exists())
        code, out, err = self.run_cli(project, "plan", "--json")
        self.assertEqual((code, err), (0, ""))
        draft = json.loads(out)
        self.assertEqual(draft["status"], "free_only")
        draft["review"].append("Owner decision after the playtest.")
        edited = (" " + json.dumps(draft, ensure_ascii=False) + "\n").encode("utf-8")
        path.write_bytes(edited)
        self.assertEqual(self.run_cli(project, "plan")[0], 0)
        self.assertEqual(path.read_bytes(), edited)

    def test_invalid_existing_file_is_preserved(self):
        project = studio.create_project(self.root / "Bad plan", "Train journey", [])
        path = project / "game-forge" / monetization.PLAN_FILE
        path.write_text("owner's draft in progress", encoding="utf-8")
        self.assertEqual(self.run_cli(project, "plan")[0], 2)
        self.assertEqual(path.read_text(encoding="utf-8"), "owner's draft in progress")

    def test_legacy_project_without_intake_uses_brief_and_handoff(self):
        records = self.root / "game-forge"
        records.mkdir()
        (records / "brief.md").write_text("# Spaceflight\nPilot an orbital satellite.", encoding="utf-8")
        (records / "handoff.md").write_text("Keep the game free-only.", encoding="utf-8")
        code, out, err = self.run_cli(self.root, "plan", "--json")
        self.assertEqual((code, err), (0, ""))
        data = json.loads(out)
        self.assertEqual(data["theme"], "Spaceflight")
        self.assertEqual(data["status"], "free_only")
        self.assertEqual(data["offers"], [])

    def test_invalid_frozen_intake_blocks_instead_of_falling_back_to_brief(self):
        project = studio.create_project(self.root / "Bad intake", "Train journey", [])
        records = project / "game-forge"
        path = records / monetization.PLAN_FILE
        path.unlink()
        (records / studio.INTAKE_FILE).write_text("{}", encoding="utf-8")
        self.assertEqual(self.run_cli(project, "plan")[0], 2)
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
