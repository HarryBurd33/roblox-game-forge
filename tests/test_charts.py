import contextlib
from email.message import Message
import io
import json
from pathlib import Path
import unittest
from unittest import mock
from urllib.error import HTTPError

from scripts import charts


STAMP = "2026-12-04T21:39:57+00:00"


def sort(identifier, name, games=None):
    return {"contentType": "Games", "sortId": identifier, "sortDisplayName": name,
            "games": games if games is not None else []}


def game(universe, players):
    return {"universeId": universe, "rootPlaceId": universe + 100, "name": f"Game {universe}",
            "playerCount": players, "isSponsored": False}


class ChartTests(unittest.TestCase):
    def test_list_follows_provider_cursors_with_one_anonymous_session(self):
        pages = [
            ({"sorts": [{"contentType": "Filters"}, sort("top-playing-now", "Top Playing Now")],
              "nextSortsPageToken": "opaque+/token=="}, STAMP),
            ({"sorts": [sort("top-playing-now", "Repeated"), sort("top-trending", "Top Trending"),
                        {"contentType": "Songs"}], "nextSortsPageToken": None}, STAMP),
        ]
        with mock.patch.object(charts, "get_json", side_effect=pages) as fetch:
            result = charts.list_charts()
        first, second = fetch.call_args_list
        self.assertEqual(first.args[0], charts.SECTIONS)
        self.assertEqual(first.args[1], second.args[1])
        self.assertEqual(second.kwargs, {"sortsPageToken": "opaque+/token=="})
        self.assertEqual(result["pages_read"], 2)
        self.assertTrue(result["complete"])
        self.assertEqual(result["charts"], [{"chart_id": "top-playing-now", "name": "Top Playing Now"},
                                            {"chart_id": "top-trending", "name": "Top Trending"}])

    def test_list_reports_partial_limit_and_rejects_looping_or_invalid_cursors(self):
        page = {"sorts": [], "nextSortsPageToken": "same"}
        with mock.patch.object(charts, "get_json", return_value=(page, STAMP)) as fetch:
            result = charts.list_charts(max_pages=1)
        self.assertFalse(result["complete"])
        self.assertEqual(result["pages_read"], 1)
        fetch.assert_called_once()
        for cursor in ("same", [], "https://not-a-cursor.invalid/"):
            with self.subTest(cursor=cursor):
                second = {"sorts": [], "nextSortsPageToken": cursor}
                with mock.patch.object(charts, "get_json", side_effect=[(page, STAMP), (second, STAMP)]):
                    with self.assertRaisesRegex(charts.ChartError, "cursor"):
                        charts.list_charts()

    def test_discover_preserves_source_rank_and_distinguishes_missing_count(self):
        page = sort("top-trending", "Top Trending", [game(90, None), game(90, 8), game(6, 12), game(5, 0)])
        page["subtitle"] = "Results for all devices and locations"
        with mock.patch.object(charts, "get_json", return_value=(page, STAMP)) as fetch:
            first = charts.discover("top-trending", limit=1)
            rest = charts.discover("top-trending", offset=1, limit=2)
        self.assertEqual(fetch.call_args.kwargs, {"sortId": "top-trending"})
        self.assertTrue(first["has_more_entries"])
        self.assertEqual(first["source_entry_count"], 4)
        self.assertEqual(first["unique_entry_count"], 3)
        self.assertEqual(first["observed_utc"], STAMP)
        self.assertIsNone(first["entries"][0]["concurrent_players"])
        self.assertEqual(first["entries"][0]["game_url"], "https://www.roblox.com/games/190")
        self.assertFalse(rest["has_more_entries"])
        self.assertEqual([(r["universe_id"], r["rank"], r["concurrent_players"]) for r in rest["entries"]],
                         [(6, 3, 12), (5, 4, 0)])

    def test_rejects_invalid_inputs_or_source_schema(self):
        with mock.patch.object(charts, "get_json") as fetch:
            for args in [("../elsewhere",), ("top-trending", -1), ("top-trending", 0, 0), ("top-trending", 0, 101)]:
                with self.subTest(args=args), self.assertRaises(charts.ChartError):
                    charts.discover(*args)
            fetch.assert_not_called()
        cases = [
            (sort("different", "Other"), "different chart"),
            (sort("top-trending", "Top Trending", [game(True, 10)]), "valid name or identifier"),
            (sort("top-trending", "Top Trending", [game(8, -1)]), "invalid player count"),
            (sort("top-trending", "Top Trending", [game(8, 5)] * 501), "invalid games list"),
            ({"status": "error"}, "unrecognized experience chart"),
        ]
        for page, message in cases:
            with self.subTest(message=message), mock.patch.object(charts, "get_json", return_value=(page, STAMP)):
                with self.assertRaisesRegex(charts.ChartError, message):
                    charts.discover("top-trending")

    def test_watchlist_is_explicit_and_samples_only_the_selected_unique_universes(self):
        page = sort("top-playing-now", "Top Playing Now", [game(5, 100), game(5, 12), game(2, 20)])
        attempts = {"attempts": [{"universe_id": 2, "outcome": "failed"}]}
        with mock.patch.object(charts, "get_json", return_value=(page, STAMP)), \
                mock.patch.object(charts.market, "record", return_value=attempts) as record:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(charts.main(["discover"]), 0)
            record.assert_not_called()
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(charts.main(["discover", "--offset", "1", "--limit", "1",
                                              "--watchlist-db", "selected.sqlite3"]), 1)
            record.assert_called_once_with(Path("selected.sqlite3"), [2])
            self.assertEqual(json.loads(output.getvalue())["watchlist_sampling"], attempts)
            self.assertEqual(json.loads(output.getvalue())["entries"][0]["rank"], 3)

    def test_transport_bounds_anonymous_requests_and_handles_rate_or_chart_errors(self):
        class Response(io.BytesIO):
            headers = Message()

            def geturl(self):
                return charts.EXPLORE_URL + "get-sorts?sessionId=session"

        sample = Response(b"0123456789")
        sample.headers["Content-Type"] = "application/json; charset=utf-8"
        with mock.patch.object(charts, "build_opener") as build, mock.patch.object(charts, "MAX_BYTES", 8):
            open_ = build.return_value.open
            open_.return_value = sample
            with self.assertRaisesRegex(charts.ChartError, "exceeded"):
                charts.get_json(charts.SECTIONS, "session")
            request = open_.call_args.args[0]
            self.assertEqual(request.get_method(), "GET")
            self.assertFalse(request.has_header("Cookie"))
            self.assertFalse(request.has_header("Authorization"))
            self.assertIsInstance(build.call_args.args[1], charts.NoRedirects)
            for code, message in [(429, "rate-limited"), (404, "unavailable"), (403, "HTTP 403")]:
                with self.subTest(code=code):
                    open_.reset_mock()
                    open_.side_effect = HTTPError("", code, "", {}, None)
                    with self.assertRaisesRegex(charts.ChartError, message):
                        charts.get_json(charts.ENTRIES, "session", sortId="top-trending")
                    open_.assert_called_once()


if __name__ == "__main__":
    unittest.main()
