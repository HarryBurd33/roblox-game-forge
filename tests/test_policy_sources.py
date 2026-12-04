from datetime import datetime, timezone
from email.message import Message
from http.client import IncompleteRead
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import policy_sources as policy


DOC = "https://create.roblox.com/docs/production/publishing/publish-games-and-places"
SUPPORT = "https://en.help.roblox.com/hc/en-us/articles/115004647846-Roblox-Terms-of-Use"
ABOUT = "https://about.roblox.com/community-standards"


def fetched(url, body, content_type):
    response = io.BytesIO(body.encode())
    response.status = 200
    response.geturl = lambda: url
    response.headers = Message()
    response.headers["Content-Type"] = content_type
    return response


class SourcesTests(unittest.TestCase):
    def test_urls_and_redirects_restricted_to_supported_public_sources(self):
        for url in (DOC, SUPPORT, ABOUT):
            self.assertTrue(policy.allowed(url))
        for url in ("https://about.roblox.com.evil.invalid/policy", "https://create.roblox.com/docs/../oauth",
                    DOC+"?next=x", "http://127.0.0.1/x", "https://user@about.roblox.com/privacy"):
            self.assertFalse(policy.allowed(url))
        with self.assertRaises(ValueError):
            policy.OfficialRedirects().redirect_request(None,None,None,None,None,"https://example.org/")

    def test_document_hash_tracks_policy_and_ignores_deploy_timestamp(self):
        def digest(date, clause):
            body = "---\ntitle: demo\nlast_updated: "+date+"\n---\n# Rules\n" + "A substantial official rule. "*7 + clause
            with patch.object(policy, "build_opener") as op:
                op.return_value.open.return_value = fetched(DOC+".md", body, "text/markdown")
                return policy.read_policy(DOC)
        self.assertEqual(digest("a","clause"), digest("b","clause"))
        self.assertNotEqual(digest("b","clause"), digest("b","other clause"))

    def test_rejects_partial_or_wrong_policy_and_preserves_markdown_structure(self):
        body = "# Policy\n" + "Read the full conditions. " * 8 + "\n- Bonuses\n  - For eligible users"
        def read(response):
            with patch.object(policy, "build_opener") as opener:
                opener.return_value.open.return_value = response
                return policy.read_policy(DOC)
        response = fetched(DOC + ".md", body, "text/markdown")
        response.status = 206
        with self.assertRaises(ValueError):
            read(response)
        with self.assertRaises(ValueError):
            read(fetched(DOC + "-other.md", body, "text/markdown"))
        self.assertNotEqual(read(fetched(DOC + ".md", body, "text/markdown")),
                            read(fetched(DOC + ".md", body.replace("  - For", "- For"), "text/markdown")))

    def test_partial_network_read_invalidates_previous_result_even_with_broken_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "game-forge").mkdir()
            cache = policy.record_path(root)
            cache.write_text('{"hashes": null}', encoding="utf-8")
            with patch.object(policy, "read_policy", side_effect=IncompleteRead(b"partial")):
                with self.assertRaisesRegex(ValueError, "Could not verify"):
                    policy.refresh_sources(root, {DOC})
            self.assertIn(DOC, json.loads(cache.read_text())["errors"])
            cache.write_text("broken", encoding="utf-8")
            with patch.object(policy, "read_policy", return_value="c" * 64):
                self.assertEqual(policy.refresh_sources(root, {DOC})["added"], [DOC])

    def test_article_identity_and_main_text(self):
        doc = {"article": {"id": 115004647846, "locale":"en-us", "title":"Terms", "body":"<p>"+"Clause. "*50+"</p>"}}
        url = "https://en.help.roblox.com/api/v2/help_center/en-us/articles/115004647846.json"
        with patch.object(policy,"build_opener") as op:
            op.return_value.open.return_value = fetched(url,json.dumps(doc),"application/json")
            self.assertEqual(len(policy.read_policy(SUPPORT)),64)
            doc["article"]["id"] = 12
            op.return_value.open.return_value = fetched(url,json.dumps(doc),"application/json")
            with self.assertRaises(ValueError):
                policy.read_policy(SUPPORT)
        def parsed(script):
            s = f"<script>{script}</script><main>Terms<script>{script}</script><a href='/policy'>Rules</a></main>Footer"
            return policy.readable_html(s,main_only=True)
        self.assertEqual(parsed("one"),parsed("two"))
        self.assertNotIn("Footer",parsed("one"))
        self.assertIn("/policy",parsed("one"))

    def test_refresh_changes_and_fails_closed_when_current_fetch_fails(self):
        now = datetime.now(timezone.utc).date().isoformat()
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve(); records=root/"game-forge"; records.mkdir()
            with patch.object(policy,"read_policy",return_value="a"*64):
                first=policy.refresh_sources(root,{DOC})
            self.assertEqual(policy.verify_reviewed_sources(root,{DOC},now),first["digest"])
            with self.assertRaises(ValueError): policy.verify_reviewed_sources(root,{DOC,ABOUT},now)
            with self.assertRaises(ValueError): policy.verify_reviewed_sources(root,{DOC},"2001-01-01")
            with patch.object(policy,"read_policy",return_value="b"*64):
                new=policy.refresh_sources(root,{DOC})
            self.assertEqual(new["changed"],[DOC])
            self.assertNotEqual(first["digest"],new["digest"])
            with patch.object(policy,"read_policy",side_effect=OSError("offline")), self.assertRaises(ValueError):
                policy.refresh_sources(root,{DOC})
            with self.assertRaises(ValueError): policy.verify_reviewed_sources(root,{DOC},now)
