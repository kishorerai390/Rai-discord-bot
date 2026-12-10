from cogs.listeners import _select_recovery_track


class _Track:
    def __init__(self, title, track_id="track-id", author="Artist"):
        self.title = title
        self.track_id = track_id
        self.author = author


def test_unrelated_first_result_is_not_used_as_song_recovery():
    unrelated = _Track("Empologoma", "wrong")
    assert _select_recovery_track([unrelated], "Kakubiri") is None


def test_title_substring_inside_another_word_does_not_count_as_a_match():
    assert _select_recovery_track([_Track("Disrespect")], "Respect") is None


def test_shorter_candidate_title_matches_when_its_words_are_in_the_original():
    assert _select_recovery_track(
        [_Track("Respect")], "Respect - Little Joe"
    ).title == "Respect"


def test_non_latin_titles_are_not_discarded():
    title = "தமிழ் பாடல்"
    assert _select_recovery_track([_Track(title)], title).title == title


def test_matching_result_is_preferred_over_unrelated_first_result():
    unrelated = _Track("Empologoma", "wrong")
    matching = _Track("Kakubiri (Official Video)", "right")

    selected = _select_recovery_track([unrelated, matching], "Kakubiri")

    assert selected is matching


def test_close_title_variants_and_added_video_labels_still_match():
    assert _select_recovery_track(
        [_Track("Respect - Official Audio")], "Respect"
    ).track_id == "track-id"
    assert _select_recovery_track(
        [_Track("Nkinywaamu [Lyrics]")], "Nkinywaamu"
    ).track_id == "track-id"


def test_playlist_results_are_scanned_instead_of_blindly_taking_the_container():
    class _Playlist:
        tracks = [_Track("Empologoma", "wrong"), _Track("Respect", "right")]

    selected = _select_recovery_track(_Playlist(), "Respect")

    assert selected.track_id == "right"
