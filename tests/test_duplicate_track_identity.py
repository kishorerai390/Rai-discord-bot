import unittest
from types import SimpleNamespace

from voicelink.duplicate import is_duplicate_track, track_identity


def track(title, author, uri=None):
    return SimpleNamespace(title=title, author=author, uri=uri)


class DuplicateTrackTests(unittest.TestCase):
    def test_same_uri_is_duplicate(self):
        self.assertTrue(is_duplicate_track(
            track("Song", "Artist", "https://source/a"),
            [track("Different metadata", "Uploader", "https://source/a")],
        ))

    def test_normalised_title_and_artist_match_across_sources(self):
        self.assertTrue(is_duplicate_track(
            track("Kalyani!", "ARJN", "https://youtube/a"),
            [track("  kalyani ", "arjn", "https://soundcloud/b")],
        ))

    def test_different_artist_is_not_duplicate(self):
        self.assertFalse(is_duplicate_track(
            track("Song", "Artist A", "https://a"),
            [track("Song", "Artist B", "https://b")],
        ))

    def test_alternate_versions_remain_distinct(self):
        original = track("Song", "Artist")
        remix = track("Song (DJ Remix)", "Artist")
        live = track("Song Live", "Artist")
        self.assertFalse(is_duplicate_track(remix, [original]))
        self.assertFalse(is_duplicate_track(live, [original]))

    def test_unknown_metadata_does_not_create_false_match(self):
        self.assertIsNone(track_identity(track("Unknown", "Unknown")))
        self.assertFalse(is_duplicate_track(
            track("Unknown", "Unknown", "https://a"),
            [track("Unknown", "Unknown", "https://b")],
        ))


if __name__ == "__main__":
    unittest.main()
